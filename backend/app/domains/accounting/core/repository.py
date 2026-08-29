from datetime import date
from typing import Optional

from sqlalchemy.orm import Session

from app.models.business import Business
from app.models.accounting import (
    AccountingEvent,
    AccountingSettings,
    GeneralLedger,
    JournalEntry,
    JournalLine,
)


class AccountingRepository:
    # ---------------- Chart of accounts ----------------
    def get_account_by_code(self, db: Session, business_id: int, account_code: str):
        return (
            db.query(GeneralLedger)
            .filter(
                GeneralLedger.business_id == business_id,
                GeneralLedger.account_code == account_code,
                GeneralLedger.status == "ACTIVE",
            )
            .first()
        )

    def get_account(self, db: Session, business_id: int, account_id: int):
        return (
            db.query(GeneralLedger)
            .filter(
                GeneralLedger.business_id == business_id,
                GeneralLedger.account_id == account_id,
            )
            .first()
        )

    def list_accounts(self, db: Session, business_id: int):
        return (
            db.query(GeneralLedger)
            .filter(GeneralLedger.business_id == business_id)
            .order_by(GeneralLedger.account_code)
            .all()
        )

    def add_account(self, db: Session, account: GeneralLedger):
        db.add(account)
        db.flush()
        return account

    # ---------------- Settings ----------------
    def get_settings(self, db: Session, business_id: int):
        business = db.get(Business, business_id)
        if not business:
            return None
        return AccountingSettings.from_dict(business_id, business.accounting_config)

    def add_settings(self, db: Session, settings: AccountingSettings):
        business = db.get(Business, settings.business_id)
        if not business:
            return None
        business.accounting_config = settings.to_dict()
        db.add(business)
        db.flush()
        settings.settings_id = settings.business_id
        return settings

    # ---------------- Events / journals ----------------
    def find_event(self, db: Session, business_id: int, source_type: str, source_id: int, event_type: str):
        journal = (
            db.query(JournalEntry)
            .filter(
                JournalEntry.business_id == business_id,
                JournalEntry.reference_type == source_type,
                JournalEntry.reference_id == source_id,
                JournalEntry.event_type == event_type,
            )
            .order_by(JournalEntry.journal_id.desc())
            .first()
        )
        return AccountingEvent.from_journal(journal) if journal else None

    def find_event_by_journal(self, db: Session, journal_id: int):
        journal = db.query(JournalEntry).filter(JournalEntry.journal_id == journal_id).first()
        if not journal or not journal.event_type:
            return None
        return AccountingEvent.from_journal(journal)

    def add_event(self, db: Session, event: AccountingEvent):
        journal = db.query(JournalEntry).filter(JournalEntry.journal_id == event.journal_id).first()
        if not journal:
            return event
        journal.event_type = event.event_type
        journal.event_status = event.status
        journal.event_metadata = event.event_metadata
        db.flush()
        return AccountingEvent.from_journal(journal)

    def add_journal(self, db: Session, journal: JournalEntry):
        db.add(journal)
        db.flush()
        return journal

    def add_line(self, db: Session, line: JournalLine):
        db.add(line)
        db.flush()
        return line

    def get_journal(self, db: Session, journal_id: int, business_id: int | None = None):
        q = db.query(JournalEntry).filter(JournalEntry.journal_id == journal_id)
        if business_id is not None:
            q = q.filter(JournalEntry.business_id == business_id)
        return q.first()

    def get_lines(self, db: Session, journal_id: int):
        return (
            db.query(JournalLine)
            .filter(JournalLine.journal_id == journal_id)
            .order_by(JournalLine.line_id)
            .all()
        )

    def list_pending_journals(self, db: Session, business_id: int, skip: int = 0, limit: int = 100):
        return (
            db.query(JournalEntry)
            .filter(
                JournalEntry.business_id == business_id,
                JournalEntry.confirmation_status == "PENDING_CONFIRMATION",
            )
            .order_by(JournalEntry.entry_date.desc(), JournalEntry.journal_id.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def posted_lines_query(
        self,
        db: Session,
        business_id: int,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        account_id: Optional[int] = None,
    ):
        q = (
            db.query(JournalLine, JournalEntry, GeneralLedger)
            .join(JournalEntry, JournalEntry.journal_id == JournalLine.journal_id)
            .join(GeneralLedger, GeneralLedger.account_id == JournalLine.account_id)
            .filter(
                JournalEntry.business_id == business_id,
                GeneralLedger.business_id == business_id,
                JournalEntry.status == "POSTED",
            )
        )
        if start_date is not None:
            q = q.filter(JournalEntry.entry_date >= start_date)
        if end_date is not None:
            q = q.filter(JournalEntry.entry_date <= end_date)
        if account_id is not None:
            q = q.filter(JournalLine.account_id == account_id)
        return q


repository = AccountingRepository()
