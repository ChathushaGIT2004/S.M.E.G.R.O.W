from datetime import datetime, timezone
from decimal import Decimal
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse

from app.models.auth_session import AuthSession
from app.models.asset import Asset
from app.models.loan import Loan
from app.models.business import Business
from app.models.business_user import BusinessUser
from app.models.accounting import JournalEntry

from app.domains.business.businesses.activity_service import business_activity_service
from app.domains.accounting.core.constants import AccountCode
from app.domains.accounting.core.service import accounting_service
from app.core.activity import write_activity
from app.domains.business.businesses.branding import merged_branding, merged_invoice_settings
from app.core.media_storage import remove_media_url
from app.domains.business.businesses.repository import repository
from app.domains.business.businesses.schema import (
    BusinessCreate,
    BusinessCreateResult,
    BusinessOwnerRead,
    BusinessRead,
    BusinessUpdate,
    BusinessListRead,
    BusinessOpeningFinancialSetup,
    BusinessOpeningFinancialResult,
)
from app.security.session_security import session_security


CREATOR_ROLE = "OWNER"


class BusinessService:

    def create(
        self,
        db: Session,
        payload: BusinessCreate,
        auth_session_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        current_session = db.get(
            AuthSession,
            auth_session_id,
        )

        if current_session is None:
            raise HTTPException(
                status_code=401,
                detail="Security session no longer exists.",
            )

        if not current_session.is_active:
            raise HTTPException(
                status_code=401,
                detail="Security session is inactive.",
            )

        # Business creation is allowed from:
        # - TEMPORARY/CREATE_BUSINESS for a user's first business,
        # - TEMPORARY/SELECT_BUSINESS when an existing user chooses
        #   "Create new business" from the business chooser, or
        # - a normal BUSINESS session.
        session_security.require_business_creation_session(
            current_session
        )

        user_id = current_session.user_id
        login_method = current_session.login_method

        if payload.registration_no:
            existing = repository.get_by_registration_no(
                db,
                payload.registration_no,
            )

            if existing is not None:
                return APIResponse(
                    success=False,
                    message=(
                        "Business registration "
                        "number already exists."
                    ),
                    data=None,
                    error="duplicate_registration_number",
                )

        # Business.created_by references BusinessUser,
        # so create business first with NULL creator.
        business = Business(
            name=payload.name,
            registration_no=
                payload.registration_no,
            address=payload.address,
            contact_number=
                payload.contact_number,
            email=payload.email,
            website=payload.website,
            industry=payload.industry,
            legal_name=payload.legal_name,
            tax_id=payload.tax_id,
            currency=(payload.currency or "LKR").upper(),
            branding=merged_branding(None),
            invoice_settings=merged_invoice_settings(None),
            bank_details={},
            status=payload.status,
            created_by=None,
            updated_by=None,
        )

        business = repository.create_business(
            db,
            business,
        )

        business_user = BusinessUser(
            user_id=user_id,
            business_id=business.business_id,
            role=CREATOR_ROLE,
            is_primary_owner=True,
            accepted_at=datetime.now(timezone.utc),
            status="ACTIVE",
        )

        business_user = (
            repository.create_business_user(
                db,
                business_user,
            )
        )

        business.created_by = (
            business_user.business_user_id
        )
        business.updated_by = (
            business_user.business_user_id
        )

        db.flush()

        # Log against old temporary/current session before revocation.
        business_activity_service.created(
            db,
            auth_session=current_session,
            business=business,
            business_user=business_user,
            ip_address=ip_address,
            device_info=device_info,
        )

        # IMPORTANT:
        # Do not mutate the temporary session into a business session.
        # Revoke it and create a NEW session + NEW token.
        new_session, raw_token = (
            session_security.create_business_session(
                db,
                user_id=user_id,
                business_user_id=
                    business_user.business_user_id,
                login_method=login_method,
                ip_address=ip_address,
                device_info=device_info,
                revoke_reason="BUSINESS_CREATED",
            )
        )

        db.commit()

        db.refresh(business)
        db.refresh(business_user)
        db.refresh(new_session)

        return APIResponse(
            success=True,
            message=(
                "Business created successfully. "
                "Creator assigned as OWNER and "
                "a new business session was created."
            ),
            data=BusinessCreateResult(
                business=
                    BusinessRead.model_validate(
                        business
                    ),
                owner=
                    BusinessOwnerRead(
                        business_user_id=
                            business_user.business_user_id,
                        business_id=
                            business_user.business_id,
                        user_id=
                            business_user.user_id,
                        role=
                            business_user.role,
                        status=
                            business_user.status,
                    ),
                session_token=raw_token,
                session_type="BUSINESS",
                expires_at=
                    new_session.expires_at,
                next_action="OPENING_FINANCIAL_SETUP",
            ),
            error=None,
        )


    def setup_opening_financial_position(
        self,
        db: Session,
        *,
        payload: BusinessOpeningFinancialSetup,
        business_id: int,
        business_user_id: int,
        role: str,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:
        if str(role).upper() != "OWNER":
            raise HTTPException(status_code=403, detail="Only a business owner can confirm the opening financial position.")

        business = repository.get_by_id(db, business_id)
        if business is None:
            raise HTTPException(status_code=404, detail="Business not found.")
        if business.opening_financial_setup_completed:
            raise HTTPException(status_code=409, detail="Opening financial setup has already been completed for this business.")

        existing_posted_journal = (
            db.query(JournalEntry)
            .filter(
                JournalEntry.business_id == business_id,
                JournalEntry.status == "POSTED",
            )
            .first()
        )
        if existing_posted_journal is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    "This business already has posted accounting activity. "
                    "Opening financial setup can only be posted before normal accounting begins."
                ),
            )

        D = lambda value: Decimal(str(value or 0)).quantize(Decimal("0.01"))
        cash = D(payload.cash_on_hand)
        bank = D(payload.bank_balance)
        inventory = D(payload.inventory_value)
        receivables = D(payload.accounts_receivable)
        owner_capital = D(payload.owner_capital)
        asset_total = sum((D(x.current_value) for x in payload.assets), Decimal("0.00"))
        liability_total = sum((D(x.outstanding_amount) for x in payload.liabilities), Decimal("0.00"))
        total_assets = cash + bank + inventory + receivables + asset_total
        owner_equity = total_assets - liability_total
        retained = owner_equity - owner_capital

        if total_assets < 0 or liability_total < 0:
            raise HTTPException(status_code=400, detail="Opening balances cannot be negative.")

        # Persist the fixed-asset list without generating purchase journals. These
        # existed before SMEGROW onboarding; the single opening journal below is
        # the accounting source of truth for their starting value.
        category_account = {
            "EQUIPMENT": AccountCode.EQUIPMENT,
            "FURNITURE": AccountCode.FURNITURE,
            "VEHICLE": AccountCode.VEHICLES,
            "OTHER": AccountCode.EQUIPMENT,
        }
        created_assets = []
        asset_account_totals: dict[str, Decimal] = {}
        for item in payload.assets:
            value = D(item.current_value)
            category = str(item.category).upper()
            entity = Asset(
                business_id=business_id,
                asset_name=item.name.strip(),
                category=category,
                description=item.description or "Opening asset recorded during business setup.",
                purchase_date=payload.opening_date,
                purchase_cost=value,
                current_value=value,
                depreciation_method=None,
                useful_life_years=None,
                funding_source="OPENING_BALANCE",
                status="ACTIVE",
                created_by=business_user_id,
                updated_by=business_user_id,
            )
            db.add(entity); db.flush()
            created_assets.append(entity.asset_id)
            code = category_account.get(category, AccountCode.EQUIPMENT)
            asset_account_totals[code] = asset_account_totals.get(code, Decimal("0.00")) + value

        # Preserve existing loan balances in the Loans workspace without
        # recording a new receipt transaction. The opening journal carries the
        # accounting liability; this row simply represents the outstanding loan.
        created_loans = []
        for item in payload.liabilities:
            if str(item.liability_type).upper() != "LOAN":
                continue
            amount = D(item.outstanding_amount)
            loan = Loan(
                business_id=business_id,
                loan_name=item.name.strip(),
                lender=item.lender_or_payee,
                principal_amount=amount,
                outstanding_principal=amount,
                interest_rate=item.interest_rate,
                start_date=payload.opening_date,
                term_months=None,
                received_to="OPENING_BALANCE",
                notes=item.description or "Outstanding loan imported during opening financial setup; no new cash receipt recorded.",
                receipt_transaction_id=None,
                status="ACTIVE",
                created_by=business_user_id,
                updated_by=business_user_id,
            )
            db.add(loan); db.flush()
            created_loans.append(loan.loan_id)

        lines = []
        def add_line(code, debit=0, credit=0, description=None):
            debit, credit = D(debit), D(credit)
            if debit == 0 and credit == 0:
                return
            lines.append({"account_code": code, "debit": debit, "credit": credit, "description": description})

        add_line(AccountCode.CASH, debit=cash, description="Opening cash on hand")
        add_line(AccountCode.BANK, debit=bank, description="Opening bank balance")
        add_line(AccountCode.INVENTORY, debit=inventory, description="Opening inventory value")
        add_line(AccountCode.ACCOUNTS_RECEIVABLE, debit=receivables, description="Opening customer receivables")
        for code, amount in asset_account_totals.items():
            add_line(code, debit=amount, description="Opening fixed assets")

        liability_account = {
            "LOAN": AccountCode.LOAN_PAYABLE,
            "SUPPLIER_PAYABLE": AccountCode.ACCOUNTS_PAYABLE,
            "TAX_PAYABLE": AccountCode.TAX_PAYABLE,
            "OTHER": AccountCode.ACCRUED_EXPENSES,
        }
        grouped_liabilities: dict[str, Decimal] = {}
        for item in payload.liabilities:
            code = liability_account[str(item.liability_type).upper()]
            grouped_liabilities[code] = grouped_liabilities.get(code, Decimal("0.00")) + D(item.outstanding_amount)
        for code, amount in grouped_liabilities.items():
            add_line(code, credit=amount, description="Opening liability")

        add_line(AccountCode.OWNER_CAPITAL, credit=owner_capital, description="Opening owner capital")
        if retained >= 0:
            add_line(AccountCode.RETAINED_EARNINGS, credit=retained, description="Opening retained earnings")
        else:
            add_line(AccountCode.RETAINED_EARNINGS, debit=abs(retained), description="Opening accumulated loss")

        journal = accounting_service.create_opening_balance_journal(
            db,
            business_id=business_id,
            business_user_id=business_user_id,
            entry_date=payload.opening_date,
            reference_id=business_id,
            lines=lines,
            description=f"Opening financial position for {business.name}",
        )

        now = datetime.now(timezone.utc)
        profile = {
            "version": 1,
            "business_stage": payload.business_stage,
            "opening_date": payload.opening_date.isoformat(),
            "cash_on_hand": float(cash),
            "bank_balance": float(bank),
            "inventory_value": float(inventory),
            "accounts_receivable": float(receivables),
            "owner_capital": float(owner_capital),
            "assets": [x.model_dump(mode="json") for x in payload.assets],
            "liabilities": [x.model_dump(mode="json") for x in payload.liabilities],
            "total_assets": float(total_assets),
            "total_liabilities": float(liability_total),
            "calculated_owner_equity": float(owner_equity),
            "retained_earnings_or_loss": float(retained),
            "opening_journal_id": journal.journal_id if journal else None,
            "completed_by": business_user_id,
            "completed_at": now.isoformat(),
        }
        business.opening_financial_profile = profile
        business.opening_financial_setup_completed = True
        business.opening_financial_setup_completed_at = now
        business.updated_by = business_user_id

        write_activity(
            db, business_id=business_id, business_user_id=business_user_id,
            module_type="BUSINESS", action_type="OPENING_FINANCIAL_SETUP",
            description="Opening financial position completed during business onboarding.",
            entity_id=business_id,
            new_value={
                "total_assets": float(total_assets),
                "total_liabilities": float(liability_total),
                "owner_equity": float(owner_equity),
                "journal_id": journal.journal_id if journal else None,
            },
            ip_address=ip_address, device_info=device_info,
        )
        db.commit(); db.refresh(business)

        return APIResponse(
            success=True,
            message="Opening financial position saved and posted to accounting.",
            data=BusinessOpeningFinancialResult(
                opening_date=payload.opening_date,
                total_assets=total_assets,
                total_liabilities=liability_total,
                owner_capital=owner_capital,
                calculated_owner_equity=owner_equity,
                retained_earnings_or_loss=retained,
                opening_journal_id=journal.journal_id if journal else None,
                created_asset_ids=created_assets,
                created_loan_ids=created_loans,
                setup_completed=True,
            ),
            error=None,
        )


    def get_current(self, db: Session, *, business_id: int) -> APIResponse:
        business = repository.get_by_id(db, business_id)
        if business is None:
            raise HTTPException(status_code=404, detail="Business not found.")
        return APIResponse(success=True, message="Business retrieved successfully.", data=BusinessRead.model_validate(business), error=None)

    def list_for_user(self, db: Session, *, user_id: int) -> APIResponse:
        items = repository.list_for_user(db, user_id)
        return APIResponse(success=True, message="Businesses retrieved successfully.", data=BusinessListRead(items=[BusinessRead.model_validate(x) for x in items], total=len(items)), error=None)

    def update_current(self, db: Session, *, business_id: int, business_user_id: int, payload: BusinessUpdate) -> APIResponse:
        business = repository.get_by_id(db, business_id)
        if business is None:
            raise HTTPException(status_code=404, detail="Business not found.")
        values = payload.model_dump(exclude_unset=True)
        registration_no = values.get("registration_no")
        if registration_no and registration_no != business.registration_no:
            existing = repository.get_by_registration_no(db, registration_no)
            if existing is not None and existing.business_id != business_id:
                raise HTTPException(status_code=409, detail="Business registration number already exists.")
        for field, value in values.items():
            if field == "currency" and value:
                value = str(value).upper()
            if field == "branding":
                value = merged_branding(value)
            if field == "invoice_settings":
                value = merged_invoice_settings(value)
            setattr(business, field, value)
        business.updated_by = business_user_id
        db.commit(); db.refresh(business)
        return APIResponse(success=True, message="Business updated successfully.", data=BusinessRead.model_validate(business), error=None)

    def set_logo(self, db: Session, *, business_id: int, business_user_id: int, logo_url: str) -> APIResponse:
        business = repository.get_by_id(db, business_id)
        if business is None:
            raise HTTPException(status_code=404, detail="Business not found.")
        old = business.logo_url
        business.logo_url = logo_url
        business.updated_by = business_user_id
        db.commit(); db.refresh(business)
        if old and old != logo_url:
            remove_media_url(old)
        return APIResponse(success=True, message="Business logo updated successfully.", data=BusinessRead.model_validate(business), error=None)

    def remove_logo(self, db: Session, *, business_id: int, business_user_id: int) -> APIResponse:
        business = repository.get_by_id(db, business_id)
        if business is None:
            raise HTTPException(status_code=404, detail="Business not found.")
        old = business.logo_url
        business.logo_url = None
        business.updated_by = business_user_id
        db.commit(); db.refresh(business)
        remove_media_url(old)
        return APIResponse(success=True, message="Business logo removed successfully.", data=BusinessRead.model_validate(business), error=None)

    def deactivate_current(self, db: Session, *, business_id: int, business_user_id: int) -> APIResponse:
        business = repository.get_by_id(db, business_id)
        if business is None:
            raise HTTPException(status_code=404, detail="Business not found.")
        business.status = "INACTIVE"
        business.updated_by = business_user_id
        db.commit(); db.refresh(business)
        return APIResponse(success=True, message="Business deactivated successfully.", data=BusinessRead.model_validate(business), error=None)


service = BusinessService()
