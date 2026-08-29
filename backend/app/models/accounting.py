"""Canonical accounting persistence for SMEGROW.

The accounting domain intentionally keeps the auditable relational core:
GeneralLedger -> JournalEntry -> JournalLine.

One-row-per-business accounting settings are stored on Business.accounting_config,
and accounting event metadata is stored on the JournalEntry that the event created.
Compatibility helper classes below preserve the service API without creating extra
database tables.
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from typing import Any

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from app.core.base import Base


class GeneralLedger(Base):
    __tablename__ = "general_ledgers"
    __table_args__ = (UniqueConstraint("business_id", "account_code", name="uq_ledger_business_code"),)

    account_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False, index=True)
    account_code = Column(String(20), nullable=False, index=True)
    account_name = Column(String(100), nullable=False, index=True)
    account_type = Column(String(50), nullable=False, index=True)
    description = Column(Text, nullable=True)
    opening_balance = Column(Numeric(15, 2), default=0, nullable=False)
    status = Column(String(30), default="ACTIVE", nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
    updated_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)


class JournalEntry(Base):
    __tablename__ = "journal_entries"
    __table_args__ = (
        UniqueConstraint(
            "business_id", "reference_type", "reference_id", "event_type",
            name="uq_journal_event_source",
        ),
    )

    journal_id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.business_id", ondelete="CASCADE"), nullable=False, index=True)
    entry_date = Column(Date, nullable=False, index=True)
    reference_type = Column(String(100), nullable=True, index=True)
    reference_id = Column(Integer, nullable=True, index=True)
    description = Column(Text, nullable=True)
    amount = Column(Numeric(15, 2), default=0, nullable=False)
    status = Column(String(30), default="DRAFT", nullable=False, index=True)
    is_auto_generated = Column(Boolean, default=False, nullable=False)

    # Accounting-event fields consolidated from accounting_events.
    event_type = Column(String(80), nullable=True, index=True)
    event_status = Column(String(30), nullable=True, index=True)
    event_metadata = Column(JSONB, nullable=False, default=dict, server_default="{}")

    confirmation_status = Column(String(30), default="NOT_REQUIRED", nullable=False, index=True)
    confirmed_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    rejected_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
    rejected_at = Column(DateTime(timezone=True), nullable=True)
    rejection_reason = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    created_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
    updated_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)
    posted_by = Column(Integer, ForeignKey("business_users.business_user_id", ondelete="SET NULL"), nullable=True)


class JournalLine(Base):
    __tablename__ = "journal_lines"

    line_id = Column(Integer, primary_key=True, index=True)
    journal_id = Column(Integer, ForeignKey("journal_entries.journal_id", ondelete="CASCADE"), nullable=False, index=True)
    account_id = Column(Integer, ForeignKey("general_ledgers.account_id", ondelete="RESTRICT"), nullable=False, index=True)
    debit_amount = Column(Numeric(15, 2), default=0, nullable=False)
    credit_amount = Column(Numeric(15, 2), default=0, nullable=False)
    description = Column(Text, nullable=True)


@dataclass
class AccountingSettings:
    """Compatibility value object backed by businesses.accounting_config."""

    business_id: int
    cash_account_id: int
    bank_account_id: int
    accounts_receivable_account_id: int
    inventory_account_id: int
    fixed_asset_account_id: int
    accumulated_depreciation_account_id: int
    accounts_payable_account_id: int
    loan_payable_account_id: int
    tax_payable_account_id: int
    payroll_payable_account_id: int
    owner_capital_account_id: int
    owner_drawings_account_id: int
    sales_revenue_account_id: int
    cogs_account_id: int
    operating_expense_account_id: int
    payroll_expense_account_id: int
    depreciation_expense_account_id: int
    interest_expense_account_id: int
    gain_on_asset_disposal_account_id: int
    loss_on_asset_disposal_account_id: int
    settings_id: int | None = None
    created_by: int | None = None
    updated_by: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {f.name: getattr(self, f.name) for f in fields(self) if f.name != "settings_id"}

    @classmethod
    def from_dict(cls, business_id: int, payload: dict[str, Any] | None):
        payload = dict(payload or {})
        if not payload:
            return None
        names = {f.name for f in fields(cls)}
        data = {k: v for k, v in payload.items() if k in names}
        data["business_id"] = business_id
        data.setdefault("settings_id", business_id)
        try:
            return cls(**data)
        except TypeError:
            return None


class AccountingEvent:
    """Compatibility event view backed by a JournalEntry.

    This is deliberately not a SQLAlchemy model. The event and its journal are one
    accounting fact, so event metadata/status now live on journal_entries.
    """

    def __init__(
        self,
        *,
        business_id: int,
        source_type: str,
        source_id: int,
        event_type: str,
        journal_id: int | None = None,
        status: str = "GENERATED",
        event_metadata: dict | None = None,
        _journal: JournalEntry | None = None,
        **_: Any,
    ):
        self.business_id = business_id
        self.source_type = source_type
        self.source_id = source_id
        self.event_type = event_type
        self.journal_id = journal_id
        self._status = status
        self._event_metadata = dict(event_metadata or {})
        self._journal = _journal

    @property
    def accounting_event_id(self):
        return self.journal_id

    @property
    def status(self):
        return self._journal.event_status if self._journal is not None else self._status

    @status.setter
    def status(self, value):
        if self._journal is not None:
            self._journal.event_status = value
        self._status = value

    @property
    def event_metadata(self):
        if self._journal is not None:
            return dict(self._journal.event_metadata or {})
        return dict(self._event_metadata or {})

    @event_metadata.setter
    def event_metadata(self, value):
        value = dict(value or {})
        if self._journal is not None:
            self._journal.event_metadata = value
        self._event_metadata = value

    @classmethod
    def from_journal(cls, journal: JournalEntry):
        if journal is None:
            return None
        return cls(
            business_id=journal.business_id,
            source_type=journal.reference_type or "",
            source_id=journal.reference_id or 0,
            event_type=journal.event_type or "",
            journal_id=journal.journal_id,
            status=journal.event_status or journal.status,
            event_metadata=journal.event_metadata or {},
            _journal=journal,
        )


__all__ = ["GeneralLedger", "JournalEntry", "JournalLine", "AccountingSettings", "AccountingEvent"]
