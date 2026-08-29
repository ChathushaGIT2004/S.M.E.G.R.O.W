from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from app.core.api_response import APIResponse
from app.models.tax import (
    BusinessTaxRegistration,
    Tax,
    TaxCalculation,
    TaxRateVersion,
    TaxRuleVersion,
)
from app.domains.tax.core.constants import VersionAction
from app.domains.tax.core.engine import D, TaxEngine
from app.domains.tax.core.repository import TaxRepository
from app.domains.tax.core.seed_data import GENERAL_RATE_SEEDS, RULE_SEEDS, TAX_MASTERS, UPDATE_SOURCES


class TaxService:
    """Single service entry point for the complete tax domain."""

    def __init__(self):
        self.repo = TaxRepository()
        self.engine = TaxEngine()

    # ------------------------------------------------------------------
    # Shared helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _row_dict(row) -> dict[str, Any]:
        return {column.name: getattr(row, column.name) for column in row.__table__.columns}

    @staticmethod
    def _ok(message: str, data=None):
        return APIResponse(success=True, message=message, data=data, error=None)

    @staticmethod
    def _fail(message: str, error=None):
        return APIResponse(success=False, message=message, data=None, error=error)

    # ------------------------------------------------------------------
    # Tax master CRUD (legacy /taxes API, now owned by this module)
    # ------------------------------------------------------------------
    def create_tax(self, db, payload: dict[str, Any]):
        try:
            row = self.repo.create_tax(db, payload)
            db.commit()
            db.refresh(row)
            return self._ok("Tax created successfully.", self._row_dict(row))
        except SQLAlchemyError as exc:
            db.rollback()
            return self._fail("Failed to create tax.", str(exc))

    def list_taxes(self, db, skip: int = 0, limit: int = 100):
        rows = self.repo.list_taxes(db, skip, limit)
        return self._ok("Taxes retrieved successfully.", [self._row_dict(row) for row in rows])

    def get_tax_by_id(self, db, tax_id: int):
        row = self.repo.get_tax_by_id(db, tax_id)
        if not row:
            return self._fail("Tax not found.", "not_found")
        return self._ok("Tax retrieved successfully.", self._row_dict(row))

    def update_tax(self, db, tax_id: int, payload: dict[str, Any]):
        row = self.repo.get_tax_by_id(db, tax_id)
        if not row:
            return self._fail("Tax not found.", "not_found")
        try:
            self.repo.update_tax(db, row, payload)
            db.commit()
            db.refresh(row)
            return self._ok("Tax updated successfully.", self._row_dict(row))
        except SQLAlchemyError as exc:
            db.rollback()
            return self._fail("Failed to update tax.", str(exc))

    def delete_tax(self, db, tax_id: int):
        row = self.repo.get_tax_by_id(db, tax_id)
        if not row:
            return self._fail("Tax not found.", "not_found")
        try:
            data = self._row_dict(row)
            self.repo.delete_tax(db, row)
            db.commit()
            return self._ok("Tax deleted successfully.", data)
        except SQLAlchemyError as exc:
            db.rollback()
            return self._fail("Failed to delete tax.", str(exc))

    # ------------------------------------------------------------------
    # Tax payment CRUD (legacy /tax-payment-records API)
    # ------------------------------------------------------------------
    def create_payment(self, db, payload: dict[str, Any]):
        try:
            row = self.repo.create_payment(db, payload)
            db.commit()
            db.refresh(row)
            return self._ok("Tax payment record created successfully.", self._row_dict(row))
        except SQLAlchemyError as exc:
            db.rollback()
            return self._fail("Failed to create tax payment record.", str(exc))

    def list_payments(self, db, skip: int = 0, limit: int = 100, business_id: int | None = None):
        rows = self.repo.list_payments(db, skip, limit, business_id)
        return self._ok(
            "Tax payment records retrieved successfully.",
            [self._row_dict(row) for row in rows],
        )

    def get_payment(self, db, record_id: int, business_id: int | None = None):
        row = self.repo.get_payment(db, record_id, business_id)
        if not row:
            return self._fail("Tax payment record not found.", "not_found")
        return self._ok("Tax payment record retrieved successfully.", self._row_dict(row))

    def update_payment(self, db, record_id: int, payload: dict[str, Any], business_id: int | None = None):
        row = self.repo.get_payment(db, record_id, business_id)
        if not row:
            return self._fail("Tax payment record not found.", "not_found")
        try:
            self.repo.update_payment(db, row, payload)
            db.commit()
            db.refresh(row)
            return self._ok("Tax payment record updated successfully.", self._row_dict(row))
        except SQLAlchemyError as exc:
            db.rollback()
            return self._fail("Failed to update tax payment record.", str(exc))

    def delete_payment(self, db, record_id: int, business_id: int | None = None):
        row = self.repo.get_payment(db, record_id, business_id)
        if not row:
            return self._fail("Tax payment record not found.", "not_found")
        try:
            data = self._row_dict(row)
            self.repo.delete_payment(db, row)
            db.commit()
            return self._ok("Tax payment record deleted successfully.", data)
        except SQLAlchemyError as exc:
            db.rollback()
            return self._fail("Failed to delete tax payment record.", str(exc))

    def pay_payment(self, db, *, record_id: int, business_id: int, business_user_id: int, amount, payment_date, payment_method: str, description: str | None = None):
        from decimal import Decimal
        from app.domains.finance.transactions.service import service as transaction_service
        from app.domains.accounting.core.service import accounting_service

        row = self.repo.get_payment(db, record_id, business_id)
        if not row:
            raise HTTPException(404, "Tax payment record not found")
        due = Decimal(str(row.amount_due or 0))
        already = Decimal(str(row.amount_paid or 0))
        payment = Decimal(str(amount))
        outstanding = max(Decimal("0"), due - already)
        if outstanding <= 0:
            raise HTTPException(400, "Tax liability is already fully paid")
        if payment > outstanding:
            raise HTTPException(400, f"Payment exceeds outstanding tax liability ({outstanding})")

        try:
            tx = transaction_service.create_entity(
                db, business_id=business_id, business_user_id=business_user_id,
                transaction_type="TAX_PAYMENT", transaction_date=payment_date,
                transaction_method=payment_method, transaction_amount=payment,
                transaction_purpose="Tax payment", reference_type="TAX_PAYMENT",
                reference_id=record_id, description=description or f"Tax payment record {record_id}",
            )
            settings = accounting_service.ensure_defaults(db, business_id=business_id, business_user_id=business_user_id)
            cash_account = accounting_service.account_for_method(settings, payment_method)
            _, journal = accounting_service.generate_event(
                db, business_id=business_id, business_user_id=business_user_id,
                source_type="FINANCIAL_TRANSACTION", source_id=tx.transaction_id, event_type="TAX_PAYMENT",
                entry_date=payment_date, description=description or f"Tax payment record {record_id}",
                lines=[
                    {"account_id": settings.tax_payable_account_id, "debit_amount": payment, "credit_amount": 0, "description": "Tax liability settled"},
                    {"account_id": cash_account, "debit_amount": 0, "credit_amount": payment, "description": "Tax paid"},
                ],
                metadata={"tax_payment_record_id": record_id, "transaction_id": tx.transaction_id},
            )
            new_paid = already + payment
            row.amount_paid = new_paid
            row.payment_date = payment_date
            row.status = "PAID" if new_paid >= due else "PARTIALLY_PAID"
            row.paid_transaction_id = tx.transaction_id
            row.updated_by = business_user_id
            db.commit(); db.refresh(row)
            return self._ok("Tax payment recorded successfully.", {**self._row_dict(row), "transaction_id": tx.transaction_id, "journal_id": getattr(journal, "journal_id", None)})
        except HTTPException:
            db.rollback(); raise
        except Exception as exc:
            db.rollback(); raise HTTPException(400, f"Tax payment failed: {exc}") from exc

    # ------------------------------------------------------------------
    # Tax engine
    # ------------------------------------------------------------------
    def seed(self, db):
        result = {"taxes": 0, "rates": 0, "rules": 0, "sources": 0}

        for name, code, tax_type, description in TAX_MASTERS:
            if self.repo.get_tax(db, code):
                continue
            db.add(
                Tax(
                    tax_name=name,
                    tax_code=code,
                    tax_type=tax_type,
                    description=description,
                    applicable_to="Sri Lanka",
                    is_active=True,
                    created_by=None,
                )
            )
            db.flush()
            result["taxes"] += 1

        for code, rate, start, end in GENERAL_RATE_SEEDS:
            tax = self.repo.get_tax(db, code)
            if self.repo.rate_for_date(db, tax.tax_id, start):
                continue
            db.add(
                TaxRateVersion(
                    tax_id=tax.tax_id,
                    rate_percentage=rate,
                    effective_from=start,
                    effective_to=end,
                    is_active=True,
                    is_current=end is None,
                    created_by=None,
                )
            )
            db.flush()
            result["rates"] += 1

        for code, rule_type, activity, quarterly, rolling, percentage, override, start, end, url, notes in RULE_SEEDS:
            tax = self.repo.get_tax(db, code)
            if self.repo.rules(db, tax.tax_id, rule_type, activity, start):
                continue
            db.add(
                TaxRuleVersion(
                    tax_id=tax.tax_id,
                    rule_type=rule_type,
                    business_activity=activity,
                    threshold_quarterly=quarterly,
                    threshold_rolling_period=rolling,
                    taxable_percentage=percentage,
                    rate_override_percentage=override,
                    effective_from=start,
                    effective_to=end,
                    is_active=True,
                    source_url=url,
                    notes=notes,
                )
            )
            db.flush()
            result["rules"] += 1

        # Official monitoring sources are application configuration, not business
        # records. Keep the public seed response count for API compatibility.
        result["sources"] = len(UPDATE_SOURCES)

        db.commit()
        return result

    def register(self, db, data):
        self.seed(db)
        tax = self.repo.get_tax(db, data.tax_code.upper())
        if not tax:
            raise HTTPException(404, "Tax not found")

        row = BusinessTaxRegistration(
            registration_id=0,
            business_id=data.business_id,
            tax_id=tax.tax_id,
            registration_number=data.registration_number,
            registration_date=data.registration_date,
            effective_from=data.effective_from,
            effective_to=data.effective_to,
            filing_frequency=data.filing_frequency,
            is_voluntary_registration=data.is_voluntary_registration,
            status="ACTIVE",
        )
        row = self.repo.add_registration(db, row)
        db.commit()
        return row

    def eligibility(self, db, data):
        self.seed(db)
        tax, registration, rule, eligible = self.engine.eligibility(
            db,
            data.business_id,
            data.tax_code,
            data.on_date,
            data.quarterly_turnover,
            data.rolling_period_turnover,
        )
        return {
            "tax_code": tax.tax_code,
            "registered": bool(registration),
            "eligible_by_threshold": eligible,
            "threshold_quarterly": rule.threshold_quarterly if rule else None,
            "threshold_rolling_period": rule.threshold_rolling_period if rule else None,
            "source_url": rule.source_url if rule else None,
        }

    def calculate(self, db, data):
        self.seed(db)
        try:
            code = data.tax_code.upper()
            if code == "VAT":
                result = self.engine.calculate_vat(db, data)
            elif code == "SSCL":
                result = self.engine.calculate_sscl(db, data)
            else:
                raise ValueError(
                    f"{code} is version-ready but has no approved transaction calculator yet."
                )

            calculation = None
            if not data.assessment_only:
                calculation = TaxCalculation(
                    business_id=data.business_id,
                    tax_id=result["tax"].tax_id,
                    tax_rate_id=getattr(result.get("rate_row"), "tax_rate_id", None),
                    rule_id=getattr(
                        result.get("rule")
                        or result.get("rate_override_rule")
                        or result.get("threshold_rule"),
                        "rule_id",
                        None,
                    ),
                    reference_type=data.reference_type,
                    reference_id=data.reference_id,
                    transaction_date=data.transaction_date,
                    tax_direction=data.tax_direction.value,
                    tax_status=data.tax_status.value,
                    business_activity=data.business_activity.value,
                    gross_amount=D(data.amount),
                    taxable_amount=D(result["taxable"]),
                    taxable_percentage=result["taxable_pct"],
                    rate_percentage=result["rate"],
                    tax_amount=D(result["tax_amount"]),
                    status="CALCULATED",
                    is_assessment_only=False,
                )
                db.add(calculation)
                db.commit()
                db.refresh(calculation)

            return {
                "calculation_id": getattr(calculation, "calculation_id", None),
                "business_id": data.business_id,
                "tax_code": result["tax"].tax_code,
                "tax_status": data.tax_status.value,
                "tax_direction": data.tax_direction.value,
                "transaction_date": data.transaction_date,
                "gross_amount": D(data.amount),
                "taxable_amount": D(result["taxable"]),
                "taxable_percentage": result["taxable_pct"],
                "rate_percentage": result["rate"],
                "tax_amount": D(result["tax_amount"]),
                "total_with_tax": D(result["total"]),
                "registered": bool(result["registration"]),
                "eligible_by_threshold": result["eligible"],
                "accounting_hint": self.accounting_hint(code, data.tax_direction.value),
            }
        except Exception as exc:
            db.rollback()
            raise HTTPException(400, str(exc))

    @staticmethod
    def accounting_hint(code, direction):
        if code == "VAT":
            return {
                "input_account": "1160",
                "output_account": "2020",
                "instruction": (
                    "Add the VAT line to the same sale/purchase journal; "
                    "do not create duplicate revenue/purchase entries."
                ),
            }
        if code == "SSCL":
            return {
                "expense_account": "6125",
                "payable_account": "2050",
                "instruction": "Accrue SSCL by period, then settle the payable on payment.",
            }
        return {}

    def summary(self, db, business_id, tax_code, start, end):
        self.seed(db)
        tax = self.repo.get_tax(db, tax_code.upper())
        if not tax:
            raise HTTPException(404, "Tax not found")

        rows = self.repo.calculations(db, business_id, tax.tax_id, start, end)
        output = sum(
            (Decimal(row.tax_amount) for row in rows if row.tax_direction == "OUTPUT"),
            Decimal("0"),
        )
        input_tax = sum(
            (Decimal(row.tax_amount) for row in rows if row.tax_direction == "INPUT"),
            Decimal("0"),
        )
        liability = sum(
            (Decimal(row.tax_amount) for row in rows if row.tax_direction == "LIABILITY"),
            Decimal("0"),
        )
        net = output - input_tax if tax.tax_code == "VAT" else liability + output

        return {
            "business_id": business_id,
            "tax_code": tax.tax_code,
            "period_start": start,
            "period_end": end,
            "output_tax": D(output),
            "input_tax": D(input_tax),
            "tax_liability": D(max(net, Decimal("0"))),
            "recoverable_tax": D(max(-net, Decimal("0"))),
        }

    def approve(self, db, candidate, data):
        if candidate.status != "PENDING_REVIEW":
            raise HTTPException(400, "Already reviewed")

        code = (data.tax_code or candidate.tax_code or "").upper()
        tax = self.repo.get_tax(db, code)
        if data.action != VersionAction.REFERENCE_ONLY and not tax:
            raise HTTPException(400, "tax_code required")

        version_id = None

        if data.action == VersionAction.RATE:
            if data.rate_percentage is None or data.effective_from is None:
                raise HTTPException(400, "rate_percentage and effective_from required")

            current_rows = (
                db.query(TaxRateVersion)
                .filter(
                    TaxRateVersion.tax_id == tax.tax_id,
                    TaxRateVersion.effective_to.is_(None),
                    TaxRateVersion.is_active.is_(True),
                )
                .all()
            )

            for row in current_rows:
                if row.effective_from < data.effective_from:
                    row.effective_to = data.effective_from - timedelta(days=1)
                    row.is_current = False

            new_rate = TaxRateVersion(
                tax_id=tax.tax_id,
                rate_percentage=data.rate_percentage,
                effective_from=data.effective_from,
                effective_to=data.effective_to,
                is_active=True,
                is_current=data.effective_to is None,
                created_by=data.reviewed_by,
            )
            db.add(new_rate)
            db.flush()
            version_id = new_rate.tax_rate_id

        elif data.action == VersionAction.RULE:
            if not data.rule_type or data.effective_from is None:
                raise HTTPException(400, "rule_type and effective_from required")

            current_rules = (
                db.query(TaxRuleVersion)
                .filter(
                    TaxRuleVersion.tax_id == tax.tax_id,
                    TaxRuleVersion.rule_type == data.rule_type,
                    TaxRuleVersion.business_activity == data.business_activity,
                    TaxRuleVersion.effective_to.is_(None),
                )
                .all()
            )
            for row in current_rules:
                if row.effective_from < data.effective_from:
                    row.effective_to = data.effective_from - timedelta(days=1)

            new_rule = TaxRuleVersion(
                tax_id=tax.tax_id,
                rule_type=data.rule_type,
                business_activity=data.business_activity,
                threshold_quarterly=data.threshold_quarterly,
                threshold_rolling_period=data.threshold_rolling_period,
                taxable_percentage=data.taxable_percentage,
                rate_override_percentage=data.rate_override_percentage,
                effective_from=data.effective_from,
                effective_to=data.effective_to,
                is_active=True,
                source_url=candidate.source_url,
                source_title=candidate.document_title,
                notes=data.notes,
            )
            db.add(new_rule)
            db.flush()
            version_id = new_rule.rule_id

        candidate.status = "APPROVED"
        candidate.reviewed_at = datetime.utcnow()
        candidate.reviewed_by = data.reviewed_by
        candidate.review_notes = data.notes
        db.commit()

        return {
            "candidate_id": candidate.candidate_id,
            "status": candidate.status,
            "version_id": version_id,
        }


service = TaxService()
# Compatibility aliases for code that still imports a more specific service name.
tax_service = service
tax_payment_record_service = service
tax_engine_service = service
