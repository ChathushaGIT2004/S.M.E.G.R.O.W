from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from app.domains.accounting.core.constants import (
    AccountCode,
    AccountingEvent,
    CashFlowCategory,
    EXPENSE_ACCOUNT_MAP,
    PAYMENT_ACCOUNT_MAP,
)
from app.domains.accounting.core.schema import AutoJournalRequest


ZERO = Decimal("0.00")


def D(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


@dataclass
class RuleLine:
    account_code: str
    debit: Decimal = ZERO
    credit: Decimal = ZERO
    description: Optional[str] = None


@dataclass
class RuleResult:
    description: str
    cash_flow_category: Optional[str]
    lines: list[RuleLine]


class AccountingRuleBuilder:
    @staticmethod
    def payment_account(method: str) -> str:
        code = PAYMENT_ACCOUNT_MAP.get((method or "").upper())
        if not code:
            raise ValueError(f"Unsupported payment method: {method}")
        return code

    @classmethod
    def build(cls, req: AutoJournalRequest) -> RuleResult:
        event = req.event_type
        amount = D(req.amount)
        payment = cls.payment_account(req.payment_method)

        if event == AccountingEvent.SALE:
            if amount <= 0:
                raise ValueError("Sale amount must be greater than zero.")
            paid = D(req.paid_amount)
            if paid < 0 or paid > amount:
                raise ValueError("paid_amount must be between 0 and amount.")
            receivable = amount - paid
            revenue_code = req.revenue_account_code or AccountCode.SALES_REVENUE
            lines = []
            if paid > 0:
                lines.append(RuleLine(payment, debit=paid, description="Payment received from customer"))
            if receivable > 0:
                lines.append(RuleLine(AccountCode.ACCOUNTS_RECEIVABLE, debit=receivable, description="Customer amount receivable"))
            lines.append(RuleLine(revenue_code, credit=amount, description="Revenue recognized"))
            cogs = D(req.cost_of_goods_sold)
            if cogs > 0:
                lines.extend([
                    RuleLine(AccountCode.COGS, debit=cogs, description="Cost of goods sold"),
                    RuleLine(AccountCode.INVENTORY, credit=cogs, description="Inventory consumed by sale"),
                ])
            return RuleResult(req.description or "Automatic sale journal", CashFlowCategory.OPERATING.value if paid > 0 else None, lines)

        if event == AccountingEvent.CUSTOMER_RECEIPT:
            if amount <= 0:
                raise ValueError("Customer receipt amount must be greater than zero.")
            return RuleResult(req.description or "Customer receivable collected", CashFlowCategory.OPERATING.value, [
                RuleLine(payment, debit=amount, description="Cash/bank received from customer"),
                RuleLine(AccountCode.ACCOUNTS_RECEIVABLE, credit=amount, description="Accounts receivable settled"),
            ])

        if event == AccountingEvent.EXPENSE:
            if amount <= 0:
                raise ValueError("Expense amount must be greater than zero.")
            category = (req.expense_category or "MISCELLANEOUS").upper()
            expense_account = EXPENSE_ACCOUNT_MAP.get(category, AccountCode.MISC_EXPENSE)
            credit_account = AccountCode.ACCOUNTS_PAYABLE if req.on_credit else payment
            return RuleResult(
                req.description or f"Automatic {category} expense journal",
                None if req.on_credit else CashFlowCategory.OPERATING.value,
                [
                    RuleLine(expense_account, debit=amount, description=req.description or category),
                    RuleLine(credit_account, credit=amount, description="Expense settlement/payable"),
                ],
            )

        if event == AccountingEvent.SUPPLIER_PAYMENT:
            if amount <= 0:
                raise ValueError("Supplier payment amount must be greater than zero.")
            return RuleResult(req.description or "Supplier/payable payment", CashFlowCategory.OPERATING.value, [
                RuleLine(AccountCode.ACCOUNTS_PAYABLE, debit=amount, description="Accounts payable settled"),
                RuleLine(payment, credit=amount, description="Cash/bank paid to supplier"),
            ])

        if event == AccountingEvent.TAX_ACCRUAL:
            if amount <= 0:
                raise ValueError("Tax accrual amount must be greater than zero.")
            return RuleResult(req.description or "Tax accrued", None, [
                RuleLine(AccountCode.TAX_EXPENSE, debit=amount, description="Tax expense recognized"),
                RuleLine(AccountCode.TAX_PAYABLE, credit=amount, description="Tax payable recognized"),
            ])

        if event == AccountingEvent.TAX_PAYMENT:
            if amount <= 0:
                raise ValueError("Tax payment amount must be greater than zero.")
            return RuleResult(req.description or "Tax payment", CashFlowCategory.OPERATING.value, [
                RuleLine(AccountCode.TAX_PAYABLE, debit=amount, description="Tax liability settled"),
                RuleLine(payment, credit=amount, description="Tax paid"),
            ])

        if event == AccountingEvent.INVENTORY_PURCHASE:
            if amount <= 0:
                raise ValueError("Inventory purchase amount must be greater than zero.")
            credit_account = AccountCode.ACCOUNTS_PAYABLE if req.on_credit else payment
            return RuleResult(
                req.description or "Inventory purchase",
                None if req.on_credit else CashFlowCategory.OPERATING.value,
                [
                    RuleLine(AccountCode.INVENTORY, debit=amount, description="Inventory purchased"),
                    RuleLine(credit_account, credit=amount, description="Inventory purchase settlement"),
                ],
            )

        if event == AccountingEvent.CAPITAL_INTRODUCED:
            if amount <= 0:
                raise ValueError("Capital amount must be greater than zero.")
            return RuleResult(req.description or "Owner capital introduced", CashFlowCategory.FINANCING.value, [
                RuleLine(payment, debit=amount, description="Funds introduced by owner"),
                RuleLine(AccountCode.OWNER_CAPITAL, credit=amount, description="Owner capital"),
            ])

        if event == AccountingEvent.OWNER_DRAWING:
            if amount <= 0:
                raise ValueError("Drawing amount must be greater than zero.")
            return RuleResult(req.description or "Owner drawing", CashFlowCategory.FINANCING.value, [
                RuleLine(AccountCode.OWNER_DRAWINGS, debit=amount, description="Owner drawing"),
                RuleLine(payment, credit=amount, description="Cash/bank withdrawn by owner"),
            ])

        if event == AccountingEvent.LOAN_RECEIVED:
            if amount <= 0:
                raise ValueError("Loan amount must be greater than zero.")
            return RuleResult(req.description or "Loan received", CashFlowCategory.FINANCING.value, [
                RuleLine(payment, debit=amount, description="Loan proceeds received"),
                RuleLine(AccountCode.LOAN_PAYABLE, credit=amount, description="Loan liability recognized"),
            ])

        if event == AccountingEvent.LOAN_REPAYMENT:
            principal = D(req.principal_amount)
            interest = D(req.interest_amount)
            total = principal + interest
            if total <= 0:
                raise ValueError("Loan repayment requires principal_amount and/or interest_amount.")
            lines = []
            if principal > 0:
                lines.append(RuleLine(AccountCode.LOAN_PAYABLE, debit=principal, description="Loan principal repaid"))
            if interest > 0:
                lines.append(RuleLine(AccountCode.INTEREST_EXPENSE, debit=interest, description="Loan interest expense"))
            lines.append(RuleLine(payment, credit=total, description="Loan repayment paid"))
            return RuleResult(req.description or "Loan repayment", CashFlowCategory.FINANCING.value, lines)

        if event == AccountingEvent.SALARY_PAYMENT:
            if amount <= 0:
                raise ValueError("Salary amount must be greater than zero.")
            return RuleResult(req.description or "Salary payment", CashFlowCategory.OPERATING.value, [
                RuleLine(AccountCode.SALARY_EXPENSE, debit=amount, description="Salary expense"),
                RuleLine(payment, credit=amount, description="Salary paid"),
            ])

        if event == AccountingEvent.ASSET_PURCHASE:
            if amount <= 0:
                raise ValueError("Asset purchase amount must be greater than zero.")
            asset_account = req.asset_account_code or AccountCode.EQUIPMENT
            credit_account = AccountCode.ACCOUNTS_PAYABLE if req.on_credit else payment
            return RuleResult(req.description or "Asset purchase", None if req.on_credit else CashFlowCategory.INVESTING.value, [
                RuleLine(asset_account, debit=amount, description="Non-current asset acquired"),
                RuleLine(credit_account, credit=amount, description="Asset purchase settlement"),
            ])

        if event == AccountingEvent.ASSET_DEPRECIATION:
            if amount <= 0:
                raise ValueError("Depreciation amount must be greater than zero.")
            return RuleResult(req.description or "Asset depreciation", None, [
                RuleLine(AccountCode.DEPRECIATION_EXPENSE, debit=amount, description="Depreciation expense"),
                RuleLine(AccountCode.ACCUMULATED_DEPRECIATION, credit=amount, description="Accumulated depreciation"),
            ])

        if event == AccountingEvent.ASSET_DISPOSAL:
            asset_account = req.asset_account_code or AccountCode.EQUIPMENT
            book = D(req.book_value)
            proceeds = D(req.proceeds)
            accum_dep = D(req.accumulated_depreciation)
            if book <= 0:
                raise ValueError("book_value must be greater than zero for disposal.")
            # Original asset cost implied by carrying amount + accumulated depreciation.
            original_cost = book + accum_dep
            lines = []
            if proceeds > 0:
                lines.append(RuleLine(payment, debit=proceeds, description="Asset disposal proceeds"))
            if accum_dep > 0:
                lines.append(RuleLine(AccountCode.ACCUMULATED_DEPRECIATION, debit=accum_dep, description="Remove accumulated depreciation"))
            if proceeds < book:
                lines.append(RuleLine(AccountCode.LOSS_ON_ASSET_DISPOSAL, debit=book - proceeds, description="Loss on asset disposal"))
            elif proceeds > book:
                lines.append(RuleLine(AccountCode.GAIN_ON_ASSET_DISPOSAL, credit=proceeds - book, description="Gain on asset disposal"))
            lines.append(RuleLine(asset_account, credit=original_cost, description="Remove disposed asset cost"))
            return RuleResult(req.description or "Asset disposal", CashFlowCategory.INVESTING.value if proceeds > 0 else None, lines)

        raise ValueError(f"Unsupported accounting event: {event}")
