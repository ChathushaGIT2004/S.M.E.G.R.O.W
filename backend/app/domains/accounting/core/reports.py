from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.accounting import JournalEntry, JournalLine
from app.domains.accounting.core.service import accounting_service, D, ZERO, CENT, _as_date


class AccountingReportService:
    def __init__(self):
        self.accounting = accounting_service

    def _period_movement(self, db: Session, business_id: int, start, end):
        totals = {}
        q = self.accounting.repo.posted_lines_query(
            db, business_id, start_date=_as_date(start), end_date=_as_date(end)
        )
        for line, _journal, account in q.all():
            debit = D(line.debit_amount)
            credit = D(line.credit_amount)
            movement = self.accounting._account_effect(account, debit, credit)
            totals.setdefault(account.account_id, {"account": account, "amount": ZERO})
            totals[account.account_id]["amount"] += movement
        return totals

    @staticmethod
    def _add(bucket: dict, account, amount: Decimal):
        if amount == 0:
            return
        bucket[f"{account.account_code} {account.account_name}"] = amount.quantize(CENT)

    def income_statement(self, db: Session, business_id: int, start_date, end_date):
        self.accounting.ensure_default_chart(db, business_id)
        totals = self._period_movement(db, business_id, start_date, end_date)

        revenue, cost_of_sales, operating_expenses = {}, {}, {}
        other_income, finance_costs, tax_expense = {}, {}, {}

        for item in totals.values():
            account = item["account"]
            amount = item["amount"]
            meta = self.accounting._account_meta_for(account)
            st = meta["subtype"]
            if st == "OPERATING_REVENUE":
                self._add(revenue, account, amount)
            elif st == "OTHER_INCOME":
                self._add(other_income, account, amount)
            elif st == "COST_OF_SALES":
                self._add(cost_of_sales, account, amount)
            elif st in {"OPERATING_EXPENSE", "OTHER_EXPENSE"}:
                self._add(operating_expenses, account, amount)
            elif st == "FINANCE_COST":
                self._add(finance_costs, account, amount)
            elif st == "TAX_EXPENSE":
                self._add(tax_expense, account, amount)
            elif account.account_type == "REVENUE":
                self._add(revenue, account, amount)
            elif account.account_type == "EXPENSE":
                self._add(operating_expenses, account, amount)

        total_revenue = sum(revenue.values(), ZERO)
        total_cogs = sum(cost_of_sales.values(), ZERO)
        gross_profit = total_revenue - total_cogs
        total_opex = sum(operating_expenses.values(), ZERO)
        operating_profit = gross_profit - total_opex
        total_other_income = sum(other_income.values(), ZERO)
        total_finance = sum(finance_costs.values(), ZERO)
        total_tax = sum(tax_expense.values(), ZERO)
        net_profit = operating_profit + total_other_income - total_finance - total_tax

        return {
            "business_id": business_id,
            "start_date": _as_date(start_date),
            "end_date": _as_date(end_date),
            "revenue": revenue,
            "total_revenue": total_revenue.quantize(CENT),
            "cost_of_sales": cost_of_sales,
            "total_cost_of_sales": total_cogs.quantize(CENT),
            "gross_profit": gross_profit.quantize(CENT),
            "operating_expenses": operating_expenses,
            "total_operating_expenses": total_opex.quantize(CENT),
            "operating_profit": operating_profit.quantize(CENT),
            "other_income": other_income,
            "finance_costs": finance_costs,
            "tax_expense": tax_expense,
            "net_profit": net_profit.quantize(CENT),
        }

    def balance_sheet(self, db: Session, business_id: int, as_of_date):
        as_of = _as_date(as_of_date)
        self.accounting.ensure_default_chart(db, business_id)
        current_assets, non_current_assets, contra_assets = {}, {}, {}
        current_liabilities, non_current_liabilities, equity = {}, {}, {}

        for account in self.accounting.repo.list_accounts(db, business_id):
            if account.status != "ACTIVE":
                continue
            balance = self.accounting.account_balance(db, business_id, account, as_of)
            meta = self.accounting._account_meta_for(account)
            st = meta["subtype"]
            if st == "CURRENT_ASSET":
                self._add(current_assets, account, balance)
            elif st == "NON_CURRENT_ASSET":
                self._add(non_current_assets, account, balance)
            elif st == "CONTRA_ASSET":
                self._add(contra_assets, account, balance)
            elif st == "CURRENT_LIABILITY":
                self._add(current_liabilities, account, balance)
            elif st == "NON_CURRENT_LIABILITY":
                self._add(non_current_liabilities, account, balance)
            elif account.account_type == "ASSET":
                self._add(current_assets, account, balance)
            elif account.account_type == "LIABILITY":
                self._add(current_liabilities, account, balance)
            elif account.account_type == "EQUITY":
                self._add(equity, account, -balance if st == "DRAWINGS" else balance)

        period_start = date(as_of.year, 1, 1)
        current_profit = self.income_statement(db, business_id, period_start, as_of)["net_profit"]

        total_current_assets = sum(current_assets.values(), ZERO)
        total_non_current = sum(non_current_assets.values(), ZERO)
        total_contra = sum(contra_assets.values(), ZERO)
        total_assets = total_current_assets + total_non_current - total_contra
        total_liabilities = sum(current_liabilities.values(), ZERO) + sum(non_current_liabilities.values(), ZERO)
        total_equity = sum(equity.values(), ZERO) + current_profit
        rhs = total_liabilities + total_equity
        difference = total_assets - rhs

        return {
            "business_id": business_id,
            "as_of_date": as_of,
            "current_assets": current_assets,
            "non_current_assets": non_current_assets,
            "contra_assets": contra_assets,
            "total_assets": total_assets.quantize(CENT),
            "current_liabilities": current_liabilities,
            "non_current_liabilities": non_current_liabilities,
            "total_liabilities": total_liabilities.quantize(CENT),
            "equity": equity,
            "current_period_profit": current_profit,
            "total_equity": total_equity.quantize(CENT),
            "liabilities_plus_equity": rhs.quantize(CENT),
            "balanced": abs(difference) <= CENT,
            "difference": difference.quantize(CENT),
        }

    def _cash_balance(self, db: Session, business_id: int, as_of):
        total = ZERO
        for account in self.accounting.repo.list_accounts(db, business_id):
            if self.accounting._account_meta_for(account)["is_cash"]:
                total += self.accounting.account_balance(db, business_id, account, as_of)
        return total.quantize(CENT)

    @staticmethod
    def _cash_category(event_type: str | None, metadata: dict | None):
        if metadata and metadata.get("cash_flow_category") in {"OPERATING", "INVESTING", "FINANCING"}:
            return metadata["cash_flow_category"]
        key = str(event_type or "").upper()
        if key in {"ASSET_PURCHASE", "ASSET_DISPOSAL", "ASSET_DISPOSAL_REVERSAL"}:
            return "INVESTING"
        if key in {"CAPITAL_INTRODUCED", "CAPITAL_CONTRIBUTION", "LOAN_RECEIVED", "LOAN_REPAYMENT", "OWNER_DRAWING"}:
            return "FINANCING"
        if key:
            return "OPERATING"
        return None

    def cash_flow(self, db: Session, business_id: int, start_date, end_date):
        start = _as_date(start_date); end = _as_date(end_date)
        self.accounting.ensure_default_chart(db, business_id)
        activity = {"OPERATING": {}, "INVESTING": {}, "FINANCING": {}}
        totals = {"OPERATING": ZERO, "INVESTING": ZERO, "FINANCING": ZERO}

        cash_accounts = {
            a.account_id: a
            for a in self.accounting.repo.list_accounts(db, business_id)
            if self.accounting._account_meta_for(a)["is_cash"]
        }
        q = self.accounting.repo.posted_lines_query(db, business_id, start_date=start, end_date=end)
        for line, journal, account in q.order_by(JournalEntry.entry_date, JournalLine.line_id).all():
            if account.account_id not in cash_accounts:
                continue
            event = self.accounting.repo.find_event_by_journal(db, journal.journal_id)
            metadata = event.event_metadata if event and isinstance(event.event_metadata, dict) else {}
            category = self._cash_category(event.event_type if event else journal.reference_type, metadata)
            if category not in activity:
                continue
            cash_change = D(line.debit_amount) - D(line.credit_amount)
            label = journal.description or (event.event_type if event else journal.reference_type) or f"Journal {journal.journal_id}"
            key = f"J{journal.journal_id} {label}"
            activity[category][key] = activity[category].get(key, ZERO) + cash_change
            totals[category] += cash_change

        opening_date = date.fromordinal(start.toordinal() - 1)
        opening = self._cash_balance(db, business_id, opening_date)
        net_change = sum(totals.values(), ZERO)
        calculated_closing = opening + net_change
        actual_closing = self._cash_balance(db, business_id, end)

        return {
            "business_id": business_id,
            "start_date": start,
            "end_date": end,
            "operating_activities": activity["OPERATING"],
            "investing_activities": activity["INVESTING"],
            "financing_activities": activity["FINANCING"],
            "net_operating_cash_flow": totals["OPERATING"].quantize(CENT),
            "net_investing_cash_flow": totals["INVESTING"].quantize(CENT),
            "net_financing_cash_flow": totals["FINANCING"].quantize(CENT),
            "net_change_in_cash": net_change.quantize(CENT),
            "opening_cash_balance": opening,
            "closing_cash_balance": actual_closing,
            "reconciliation_difference": (actual_closing - calculated_closing).quantize(CENT),
        }


report_service = AccountingReportService()
