from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable, Optional

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.accounting import (
    AccountingEvent as AccountingEventModel,
    AccountingSettings,
    GeneralLedger,
    JournalEntry,
    JournalLine,
)
from app.domains.accounting.core.chart_of_accounts import DEFAULT_CHART_OF_ACCOUNTS
from app.domains.accounting.core.constants import (
    AccountCode,
    JournalStatus,
    PAYMENT_ACCOUNT_MAP,
)
from app.domains.accounting.core.repository import AccountingRepository
from app.domains.accounting.core.rules import AccountingRuleBuilder, D, RuleLine
from app.domains.accounting.core.schema import AutoJournalRequest, ManualJournalCreate


ZERO = Decimal("0.00")
CENT = Decimal("0.01")


def _money(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(CENT, rounding=ROUND_HALF_UP)


def _as_date(value) -> date:
    if value is None:
        return date.today()
    if isinstance(value, datetime):
        return value.date()
    return value


class AccountingService:
    """Single accounting service used by every SMEGROW business module.

    Two workflows intentionally coexist behind this one service:
    1. Operational modules generate DRAFT automatic journals which require
       confirmation.
    2. The accounting workspace can post validated manual/automatic journals
       directly when an accountant explicitly creates them.

    No duplicate accounting table set is used.
    """

    def __init__(self):
        self.repo = AccountingRepository()
        self._chart_meta = {
            str(code): {
                "name": name,
                "type": acc_type,
                "subtype": subtype,
                "normal": normal,
                "is_cash": bool(is_cash),
                "description": description,
            }
            for code, name, acc_type, subtype, normal, is_cash, description
            in DEFAULT_CHART_OF_ACCOUNTS
        }

    # ------------------------------------------------------------------
    # Chart of accounts + settings
    # ------------------------------------------------------------------
    def ensure_default_chart(self, db: Session, business_id: int, business_user_id: int | None = None):
        existing = {a.account_code for a in self.repo.list_accounts(db, business_id)}
        created = 0
        for code, name, acc_type, _subtype, _normal, _is_cash, description in DEFAULT_CHART_OF_ACCOUNTS:
            code = str(code)
            if code in existing:
                continue
            self.repo.add_account(
                db,
                GeneralLedger(
                    business_id=business_id,
                    account_code=code,
                    account_name=name,
                    account_type=acc_type,
                    description=description,
                    opening_balance=ZERO,
                    status="ACTIVE",
                    created_by=business_user_id,
                    updated_by=business_user_id,
                ),
            )
            created += 1
        return created

    def ensure_defaults(self, db: Session, *, business_id: int, business_user_id: int | None = None) -> AccountingSettings:
        """Compatibility API used by Sales, Expenses, Payroll, Assets, Capital and Loans."""
        self.ensure_default_chart(db, business_id, business_user_id)
        settings = self.repo.get_settings(db, business_id)
        if settings:
            return settings

        def aid(code: str) -> int:
            account = self.repo.get_account_by_code(db, business_id, code)
            if not account:
                raise HTTPException(status_code=500, detail=f"Accounting account {code} is missing.")
            return account.account_id

        settings = AccountingSettings(
            business_id=business_id,
            cash_account_id=aid(AccountCode.CASH),
            bank_account_id=aid(AccountCode.BANK),
            accounts_receivable_account_id=aid(AccountCode.ACCOUNTS_RECEIVABLE),
            inventory_account_id=aid(AccountCode.INVENTORY),
            fixed_asset_account_id=aid(AccountCode.EQUIPMENT),
            accumulated_depreciation_account_id=aid(AccountCode.ACCUMULATED_DEPRECIATION),
            accounts_payable_account_id=aid(AccountCode.ACCOUNTS_PAYABLE),
            loan_payable_account_id=aid(AccountCode.LOAN_PAYABLE),
            tax_payable_account_id=aid(AccountCode.TAX_PAYABLE),
            payroll_payable_account_id=aid(AccountCode.PAYROLL_PAYABLE),
            owner_capital_account_id=aid(AccountCode.OWNER_CAPITAL),
            owner_drawings_account_id=aid(AccountCode.OWNER_DRAWINGS),
            sales_revenue_account_id=aid(AccountCode.SALES_REVENUE),
            cogs_account_id=aid(AccountCode.COGS),
            operating_expense_account_id=aid(AccountCode.MISC_EXPENSE),
            payroll_expense_account_id=aid(AccountCode.SALARY_EXPENSE),
            depreciation_expense_account_id=aid(AccountCode.DEPRECIATION_EXPENSE),
            interest_expense_account_id=aid(AccountCode.INTEREST_EXPENSE),
            gain_on_asset_disposal_account_id=aid(AccountCode.GAIN_ON_ASSET_DISPOSAL),
            loss_on_asset_disposal_account_id=aid(AccountCode.LOSS_ON_ASSET_DISPOSAL),
            created_by=business_user_id,
            updated_by=business_user_id,
        )
        return self.repo.add_settings(db, settings)

    def list_accounts(self, db: Session, business_id: int):
        return self.repo.list_accounts(db, business_id)

    def create_account(self, db: Session, *, business_id: int, business_user_id: int | None, data: dict):
        code = str(data.get("account_code", "")).strip()
        name = str(data.get("account_name", "")).strip()
        acc_type = str(data.get("account_type", "")).upper().strip()
        if not code or not name or acc_type not in {"ASSET", "LIABILITY", "EQUITY", "REVENUE", "EXPENSE"}:
            raise HTTPException(status_code=400, detail="Valid account_code, account_name and account_type are required.")
        if self.repo.get_account_by_code(db, business_id, code):
            raise HTTPException(status_code=409, detail="Account code already exists for this business.")
        row = self.repo.add_account(db, GeneralLedger(
            business_id=business_id,
            account_code=code,
            account_name=name,
            account_type=acc_type,
            description=data.get("description"),
            opening_balance=_money(data.get("opening_balance", 0)),
            status="ACTIVE" if data.get("is_active", True) else "INACTIVE",
            created_by=business_user_id,
            updated_by=business_user_id,
        ))
        db.commit(); db.refresh(row)
        return row

    def update_account(self, db: Session, *, business_id: int, account_id: int, business_user_id: int | None, data: dict):
        row = self.repo.get_account(db, business_id, account_id)
        if not row:
            raise HTTPException(status_code=404, detail="Account not found.")
        used = db.query(JournalLine).filter(JournalLine.account_id == account_id).first() is not None
        if "account_code" in data and data["account_code"] and data["account_code"] != row.account_code:
            other = self.repo.get_account_by_code(db, business_id, str(data["account_code"]))
            if other and other.account_id != account_id:
                raise HTTPException(status_code=409, detail="Account code already exists.")
            if used and row.account_code in self._chart_meta:
                raise HTTPException(status_code=400, detail="A used system account code cannot be changed.")
            row.account_code = str(data["account_code"])
        if data.get("account_name") is not None:
            row.account_name = str(data["account_name"]).strip()
        if data.get("description") is not None:
            row.description = data["description"]
        if data.get("account_type") is not None:
            new_type = str(data["account_type"]).upper()
            if used and new_type != row.account_type:
                raise HTTPException(status_code=400, detail="Account type cannot be changed after journal activity exists.")
            row.account_type = new_type
        if data.get("opening_balance") is not None:
            if used:
                raise HTTPException(status_code=400, detail="Opening balance cannot be changed after journal activity exists.")
            row.opening_balance = _money(data["opening_balance"])
        if data.get("is_active") is not None:
            row.status = "ACTIVE" if bool(data["is_active"]) else "INACTIVE"
        row.updated_by = business_user_id
        db.commit(); db.refresh(row)
        return row

    def account_for_method(self, settings: AccountingSettings, method: str) -> int:
        method = str(method or "CASH").upper()
        return settings.cash_account_id if method == "CASH" else settings.bank_account_id

    # ------------------------------------------------------------------
    # Validation / helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _validate_amount_lines(lines: Iterable[dict]):
        rows = list(lines)
        if len(rows) < 2:
            raise HTTPException(status_code=400, detail="A journal requires at least two lines.")
        debit_total = ZERO
        credit_total = ZERO
        for row in rows:
            debit = _money(row.get("debit_amount", 0))
            credit = _money(row.get("credit_amount", 0))
            if debit < 0 or credit < 0:
                raise HTTPException(status_code=400, detail="Debit and credit cannot be negative.")
            if debit > 0 and credit > 0:
                raise HTTPException(status_code=400, detail="A journal line cannot contain both debit and credit.")
            if debit == 0 and credit == 0:
                raise HTTPException(status_code=400, detail="A journal line must contain a debit or credit amount.")
            debit_total += debit
            credit_total += credit
        if debit_total <= 0 or credit_total <= 0 or debit_total.quantize(CENT) != credit_total.quantize(CENT):
            raise HTTPException(status_code=400, detail=f"Unbalanced journal: debits={debit_total}, credits={credit_total}.")
        return debit_total.quantize(CENT), credit_total.quantize(CENT)

    def _account_meta_for(self, account: GeneralLedger) -> dict:
        meta = dict(self._chart_meta.get(str(account.account_code), {}))
        meta.setdefault("type", account.account_type)
        if "normal" not in meta:
            meta["normal"] = "DEBIT" if account.account_type in {"ASSET", "EXPENSE"} else "CREDIT"
        meta.setdefault("subtype", account.account_type)
        meta.setdefault("is_cash", str(account.account_code) in {AccountCode.CASH, AccountCode.BANK})
        return meta

    def _account_effect(self, account: GeneralLedger, debit: Decimal, credit: Decimal) -> Decimal:
        meta = self._account_meta_for(account)
        return debit - credit if meta["normal"] == "DEBIT" else credit - debit

    # ------------------------------------------------------------------
    # Operational automatic accounting (draft + confirmation)
    # ------------------------------------------------------------------
    def generate_event(
        self,
        db: Session,
        *,
        business_id: int,
        business_user_id: int,
        source_type: str,
        source_id: int,
        event_type: str,
        entry_date,
        description: str,
        lines: list[dict],
        metadata: dict | None = None,
    ):
        self.ensure_defaults(db, business_id=business_id, business_user_id=business_user_id)
        existing = self.repo.find_event(db, business_id, source_type, source_id, event_type)
        if existing and existing.journal_id:
            journal = self.repo.get_journal(db, existing.journal_id, business_id)
            return existing, journal

        total_debit, _ = self._validate_amount_lines(lines)
        for row in lines:
            account = self.repo.get_account(db, business_id, int(row["account_id"]))
            if not account or account.status != "ACTIVE":
                raise HTTPException(status_code=400, detail=f"Invalid accounting account {row.get('account_id')}.")

        journal = self.repo.add_journal(db, JournalEntry(
            business_id=business_id,
            entry_date=_as_date(entry_date),
            reference_type=source_type,
            reference_id=source_id,
            description=description,
            amount=total_debit,
            status="DRAFT",
            is_auto_generated=True,
            confirmation_status="PENDING_CONFIRMATION",
            created_by=business_user_id,
            updated_by=business_user_id,
        ))
        for row in lines:
            self.repo.add_line(db, JournalLine(
                journal_id=journal.journal_id,
                account_id=int(row["account_id"]),
                debit_amount=_money(row.get("debit_amount", 0)),
                credit_amount=_money(row.get("credit_amount", 0)),
                description=row.get("description"),
            ))
        event = self.repo.add_event(db, AccountingEventModel(
            business_id=business_id,
            source_type=source_type,
            source_id=source_id,
            event_type=event_type,
            journal_id=journal.journal_id,
            status="GENERATED",
            event_metadata=metadata or {},
        ))
        db.flush()
        return event, journal

    def reverse_source_event(
        self,
        db: Session,
        *,
        business_id: int,
        business_user_id: int,
        source_type: str,
        source_id: int,
        original_event_type: str,
        reversal_event_type: str,
        entry_date,
        reason: str,
    ):
        event = self.repo.find_event(db, business_id, source_type, source_id, original_event_type)
        if not event or not event.journal_id:
            return None
        original = self.repo.get_journal(db, event.journal_id, business_id)
        if not original:
            return None

        # If the original entry has not been posted yet, rejecting it is the
        # correct audit action; there is nothing posted to reverse.
        if original.status != "POSTED":
            original.status = "REJECTED"
            original.confirmation_status = "REJECTED"
            original.rejected_by = business_user_id
            original.rejected_at = datetime.utcnow()
            original.rejection_reason = reason
            event.status = "REJECTED"
            db.flush()
            return original

        reverse_lines = []
        for line in self.repo.get_lines(db, original.journal_id):
            reverse_lines.append({
                "account_id": line.account_id,
                "debit_amount": line.credit_amount,
                "credit_amount": line.debit_amount,
                "description": f"Reversal: {line.description or reason}",
            })
        _, reversal = self.generate_event(
            db,
            business_id=business_id,
            business_user_id=business_user_id,
            source_type=source_type,
            source_id=source_id,
            event_type=reversal_event_type,
            entry_date=entry_date,
            description=reason,
            lines=reverse_lines,
            metadata={"reversal_of_journal_id": original.journal_id},
        )
        return reversal

    def list_inbox(self, db: Session, *, business_id: int, skip: int = 0, limit: int = 100):
        return [self.get_journal_response(db, j.journal_id) for j in self.repo.list_pending_journals(db, business_id, skip, limit)]

    def confirm_journal(self, db: Session, *, business_id: int, journal_id: int, business_user_id: int):
        journal = self.repo.get_journal(db, journal_id, business_id)
        if not journal:
            raise HTTPException(status_code=404, detail="Journal not found.")
        if journal.confirmation_status != "PENDING_CONFIRMATION":
            raise HTTPException(status_code=400, detail="Journal is not awaiting confirmation.")
        self._validate_amount_lines([
            {"debit_amount": x.debit_amount, "credit_amount": x.credit_amount}
            for x in self.repo.get_lines(db, journal_id)
        ])
        journal.status = "POSTED"
        journal.confirmation_status = "CONFIRMED"
        journal.confirmed_by = business_user_id
        journal.confirmed_at = datetime.utcnow()
        journal.posted_by = business_user_id
        journal.updated_by = business_user_id
        event = self.repo.find_event_by_journal(db, journal_id)
        if event:
            event.status = "POSTED"
        db.commit(); db.refresh(journal)
        return self.get_journal_response(db, journal_id)

    def reject_journal(self, db: Session, *, business_id: int, journal_id: int, business_user_id: int, reason: str | None = None):
        journal = self.repo.get_journal(db, journal_id, business_id)
        if not journal:
            raise HTTPException(status_code=404, detail="Journal not found.")
        if journal.confirmation_status != "PENDING_CONFIRMATION":
            raise HTTPException(status_code=400, detail="Journal is not awaiting confirmation.")
        journal.status = "REJECTED"
        journal.confirmation_status = "REJECTED"
        journal.rejected_by = business_user_id
        journal.rejected_at = datetime.utcnow()
        journal.rejection_reason = reason
        journal.updated_by = business_user_id
        event = self.repo.find_event_by_journal(db, journal_id)
        if event:
            event.status = "REJECTED"
        db.commit(); db.refresh(journal)
        return self.get_journal_response(db, journal_id)

    # ------------------------------------------------------------------
    # Accounting workspace manual / direct automatic journals
    # ------------------------------------------------------------------
    def _create_code_journal(
        self,
        db: Session,
        *,
        business_id: int,
        lines: list[RuleLine],
        description: str | None,
        entry_date,
        reference_type: str | None,
        reference_id: int | None,
        status: str,
        is_auto_generated: bool,
        created_by: int | None,
    ) -> JournalEntry:
        self.ensure_default_chart(db, business_id, created_by)
        materialized = []
        for source in lines:
            account = self.repo.get_account_by_code(db, business_id, source.account_code)
            if not account:
                raise HTTPException(status_code=400, detail=f"Account {source.account_code} is not configured.")
            materialized.append({
                "account_id": account.account_id,
                "debit_amount": D(source.debit),
                "credit_amount": D(source.credit),
                "description": source.description,
            })
        total, _ = self._validate_amount_lines(materialized)
        journal = self.repo.add_journal(db, JournalEntry(
            business_id=business_id,
            entry_date=_as_date(entry_date),
            reference_type=reference_type,
            reference_id=reference_id,
            description=description,
            amount=total,
            status=status,
            is_auto_generated=is_auto_generated,
            confirmation_status="NOT_REQUIRED" if status == "POSTED" else "PENDING_CONFIRMATION",
            created_by=created_by,
            updated_by=created_by,
            posted_by=created_by if status == "POSTED" else None,
        ))
        for row in materialized:
            self.repo.add_line(db, JournalLine(journal_id=journal.journal_id, **row))
        db.flush()
        return journal

    def create_opening_balance_journal(
        self,
        db: Session,
        *,
        business_id: int,
        business_user_id: int,
        entry_date,
        reference_id: int,
        lines: list[dict],
        description: str = "Opening financial position",
    ):
        """Post a user-reviewed opening balance journal.

        Unlike operational automation drafts, onboarding is an explicit owner
        confirmation of opening balances, so the journal is posted immediately.
        """
        self.ensure_default_chart(db, business_id, business_user_id)
        rule_lines = [
            RuleLine(
                str(row["account_code"]),
                D(row.get("debit", 0)),
                D(row.get("credit", 0)),
                row.get("description"),
            )
            for row in lines
            if D(row.get("debit", 0)) != 0 or D(row.get("credit", 0)) != 0
        ]
        if not rule_lines:
            return None
        journal = self._create_code_journal(
            db,
            business_id=business_id,
            lines=rule_lines,
            description=description,
            entry_date=entry_date,
            reference_type="BUSINESS_OPENING_POSITION",
            reference_id=reference_id,
            status="POSTED",
            is_auto_generated=False,
            created_by=business_user_id,
        )
        return journal

    def create_manual_journal(self, db: Session, data: ManualJournalCreate):
        try:
            lines = [RuleLine(x.account_code, D(x.debit), D(x.credit), x.description) for x in data.lines]
            journal = self._create_code_journal(
                db,
                business_id=data.business_id,
                lines=lines,
                description=data.description,
                entry_date=data.entry_date,
                reference_type=data.reference_type or "MANUAL",
                reference_id=data.reference_id,
                status=data.status.value,
                is_auto_generated=False,
                created_by=data.created_by,
            )
            db.commit()
            return self.get_journal_response(db, journal.journal_id)
        except HTTPException:
            db.rollback(); raise
        except Exception as exc:
            db.rollback(); raise HTTPException(status_code=400, detail=str(exc))

    def auto_post(self, db: Session, data: AutoJournalRequest):
        try:
            if data.reference_id is not None:
                existing_event = self.repo.find_event(db, data.business_id, data.event_type.value, data.reference_id, data.event_type.value)
                if existing_event and existing_event.journal_id:
                    return self.get_journal_response(db, existing_event.journal_id)
            rule = AccountingRuleBuilder.build(data)
            journal = self._create_code_journal(
                db,
                business_id=data.business_id,
                lines=rule.lines,
                description=rule.description,
                entry_date=data.event_date,
                reference_type=data.event_type.value,
                reference_id=data.reference_id,
                status="POSTED",
                is_auto_generated=True,
                created_by=data.created_by,
            )
            if data.reference_id is not None:
                self.repo.add_event(db, AccountingEventModel(
                    business_id=data.business_id,
                    source_type=data.event_type.value,
                    source_id=data.reference_id,
                    event_type=data.event_type.value,
                    journal_id=journal.journal_id,
                    status="POSTED",
                    event_metadata={"workspace_auto_post": True, "cash_flow_category": rule.cash_flow_category},
                ))
            db.commit()
            return self.get_journal_response(db, journal.journal_id)
        except HTTPException:
            db.rollback(); raise
        except Exception as exc:
            db.rollback(); raise HTTPException(status_code=400, detail=str(exc))

    def reverse_journal(self, db: Session, journal_id: int, created_by: Optional[int] = None, reason: Optional[str] = None, business_id: int | None = None):
        original = self.repo.get_journal(db, journal_id, business_id)
        if not original:
            raise HTTPException(status_code=404, detail="Journal not found.")
        if original.status != "POSTED":
            raise HTTPException(status_code=400, detail="Only POSTED journals can be reversed.")
        reverse_lines = []
        for line in self.repo.get_lines(db, journal_id):
            account = self.repo.get_account(db, original.business_id, line.account_id)
            reverse_lines.append(RuleLine(account.account_code, D(line.credit_amount), D(line.debit_amount), f"Reversal: {line.description or ''}".strip()))
        reversal = self._create_code_journal(
            db,
            business_id=original.business_id,
            lines=reverse_lines,
            description=reason or f"Reversal of journal #{journal_id}",
            entry_date=date.today(),
            reference_type="REVERSAL",
            reference_id=journal_id,
            status="POSTED",
            is_auto_generated=True,
            created_by=created_by,
        )
        original.status = "REVERSED"
        original.updated_by = created_by
        db.commit()
        return self.get_journal_response(db, reversal.journal_id)

    # ------------------------------------------------------------------
    # Reads / ledger / trial balance
    # ------------------------------------------------------------------
    def get_journal_response(self, db: Session, journal_id: int, business_id: int | None = None):
        journal = self.repo.get_journal(db, journal_id, business_id)
        if not journal:
            raise HTTPException(status_code=404, detail="Journal not found.")
        event = self.repo.find_event_by_journal(db, journal_id)
        lines = []
        td = ZERO; tc = ZERO
        for line in self.repo.get_lines(db, journal_id):
            account = self.repo.get_account(db, journal.business_id, line.account_id)
            debit = _money(line.debit_amount); credit = _money(line.credit_amount)
            td += debit; tc += credit
            lines.append({
                "line_id": line.line_id,
                "account_id": line.account_id,
                "account_code": account.account_code if account else "",
                "account_name": account.account_name if account else "Unknown",
                "debit": debit,
                "credit": credit,
                "description": line.description,
            })
        metadata = event.event_metadata if event and isinstance(event.event_metadata, dict) else {}
        return {
            "journal_id": journal.journal_id,
            "business_id": journal.business_id,
            "entry_date": journal.entry_date,
            "description": journal.description,
            "reference_type": journal.reference_type,
            "reference_id": journal.reference_id,
            "event_type": event.event_type if event else journal.reference_type,
            "status": journal.status,
            "confirmation_status": journal.confirmation_status,
            "is_auto_generated": journal.is_auto_generated,
            "cash_flow_category": metadata.get("cash_flow_category"),
            "total_debit": td.quantize(CENT),
            "total_credit": tc.quantize(CENT),
            "balanced": td.quantize(CENT) == tc.quantize(CENT),
            "lines": lines,
        }

    def account_response(self, account: GeneralLedger) -> dict:
        meta = self._account_meta_for(account)
        return {
            "account_id": account.account_id,
            "business_id": account.business_id,
            "account_code": account.account_code,
            "account_name": account.account_name,
            "account_type": account.account_type,
            "account_subtype": meta["subtype"],
            "normal_balance": meta["normal"],
            "opening_balance": _money(account.opening_balance),
            "is_cash_account": bool(meta["is_cash"]),
            "is_active": account.status == "ACTIVE",
            "description": account.description,
        }

    def account_balance(self, db: Session, business_id: int, account: GeneralLedger, as_of_date) -> Decimal:
        result = _money(account.opening_balance)
        q = self.repo.posted_lines_query(db, business_id, end_date=_as_date(as_of_date), account_id=account.account_id)
        for line, _journal, _account in q.all():
            result += self._account_effect(account, _money(line.debit_amount), _money(line.credit_amount))
        return result.quantize(CENT)

    def ledger_activity(self, db: Session, business_id: int, account_code: str, start_date=None, end_date=None):
        account = self.repo.get_account_by_code(db, business_id, account_code)
        if not account:
            raise HTTPException(status_code=404, detail="Account not found.")
        start = _as_date(start_date) if start_date else None
        end = _as_date(end_date) if end_date else None
        opening = _money(account.opening_balance)
        if start:
            q_before = self.repo.posted_lines_query(db, business_id, end_date=date.fromordinal(start.toordinal() - 1), account_id=account.account_id)
            for line, _j, _a in q_before.all():
                opening += self._account_effect(account, _money(line.debit_amount), _money(line.credit_amount))
        running = opening
        rows = []
        q = self.repo.posted_lines_query(db, business_id, start_date=start, end_date=end, account_id=account.account_id)
        for line, journal, _ in q.order_by(JournalEntry.entry_date, JournalLine.line_id).all():
            debit = _money(line.debit_amount); credit = _money(line.credit_amount)
            running += self._account_effect(account, debit, credit)
            rows.append({
                "date": journal.entry_date,
                "journal_id": journal.journal_id,
                "reference_type": journal.reference_type,
                "reference_id": journal.reference_id,
                "description": line.description or journal.description,
                "debit": debit,
                "credit": credit,
                "running_balance": running.quantize(CENT),
            })
        return {
            "business_id": business_id,
            "account_code": account.account_code,
            "account_name": account.account_name,
            "opening_balance": opening.quantize(CENT),
            "closing_balance": running.quantize(CENT),
            "lines": rows,
        }

    def trial_balance(self, db: Session, business_id: int, as_of_date):
        self.ensure_default_chart(db, business_id)
        rows = []
        td = ZERO; tc = ZERO
        for account in self.repo.list_accounts(db, business_id):
            if account.status != "ACTIVE":
                continue
            balance = self.account_balance(db, business_id, account, as_of_date)
            meta = self._account_meta_for(account)
            debit = balance if meta["normal"] == "DEBIT" and balance >= 0 else ZERO
            credit = balance if meta["normal"] == "CREDIT" and balance >= 0 else ZERO
            if balance < 0:
                if meta["normal"] == "DEBIT": credit = -balance
                else: debit = -balance
            td += debit; tc += credit
            rows.append({"account_code": account.account_code, "account_name": account.account_name, "debit": debit, "credit": credit})
        return {
            "business_id": business_id,
            "as_of_date": _as_date(as_of_date),
            "lines": rows,
            "total_debit": td.quantize(CENT),
            "total_credit": tc.quantize(CENT),
            "balanced": abs(td - tc) <= CENT,
        }


accounting_service = AccountingService()
service = accounting_service
