from __future__ import annotations
from datetime import date, datetime, timezone
from math import ceil


from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.models.customer import Customer
from app.core.activity import write_activity
from .repository import repository
from .schema import (
    CustomerCreate,
    CustomerListRead,
    CustomerRead,
    CustomerUpdate,
    CustomerCRMList,
    CustomerCRMOverview,
    CustomerCRMProfile,
    CustomerFeedbackItem,
    CustomerFeedbackSummary,
    CustomerPaymentSummary,
    CustomerPurchaseHistoryItem,
    CustomerRFM,
    FavoriteItem,
)


class CustomerService:
    def _get(self, db: Session, *, customer_id: int, business_id: int) -> Customer:
        entity = repository.get_for_business(db, customer_id=customer_id, business_id=business_id)
        if entity is None:
            raise HTTPException(status_code=404, detail="Customer not found.")
        return entity

    def create(self, db: Session, *, payload: CustomerCreate, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        entity = Customer(business_id=business_id, **payload.model_dump(), status="ACTIVE", created_by=business_user_id, updated_by=business_user_id)
        db.add(entity); db.flush()
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="CUSTOMER", action_type="CUSTOMER_CREATE", description="Customer created.", entity_id=entity.customer_id, new_value={"customer_name": entity.customer_name}, ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(entity)
        return APIResponse(success=True, message="Customer created successfully.", data=CustomerRead.model_validate(entity), error=None)

    def get(self, db: Session, *, customer_id: int, business_id: int) -> APIResponse:
        return APIResponse(success=True, message="Customer retrieved successfully.", data=CustomerRead.model_validate(self._get(db, customer_id=customer_id, business_id=business_id)), error=None)

    def list(self, db: Session, *, business_id: int, skip: int, limit: int, search: str | None, status: str | None) -> APIResponse:
        items = repository.list_for_business(db, business_id=business_id, skip=skip, limit=limit, search=search, status=status)
        total = repository.count_for_business(db, business_id=business_id, search=search, status=status)
        return APIResponse(success=True, message="Customers retrieved successfully.", data=CustomerListRead(items=[CustomerRead.model_validate(x) for x in items], total=total, skip=skip, limit=limit), error=None)

    def update(self, db: Session, *, customer_id: int, payload: CustomerUpdate, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        entity = self._get(db, customer_id=customer_id, business_id=business_id)
        old = {"customer_name": entity.customer_name, "status": entity.status}
        for field, value in payload.model_dump(exclude_unset=True).items():
            if field == "status" and value: value = value.upper()
            setattr(entity, field, value)
        entity.updated_by = business_user_id
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="CUSTOMER", action_type="CUSTOMER_UPDATE", description="Customer updated.", entity_id=entity.customer_id, old_value=old, new_value=payload.model_dump(exclude_unset=True), ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(entity)
        return APIResponse(success=True, message="Customer updated successfully.", data=CustomerRead.model_validate(entity), error=None)

    def delete(self, db: Session, *, customer_id: int, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        entity = self._get(db, customer_id=customer_id, business_id=business_id)
        entity.status = "INACTIVE"; entity.updated_by = business_user_id
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="CUSTOMER", action_type="CUSTOMER_DEACTIVATE", description="Customer deactivated.", entity_id=entity.customer_id, ip_address=ip_address, device_info=device_info)
        db.commit()
        return APIResponse(success=True, message="Customer deactivated successfully.", data=None, error=None)

    # ============================================================
    # CRM / CUSTOMER INTELLIGENCE
    # No CRM tables are created. Everything is derived live.
    # ============================================================

    @staticmethod
    def _num(value) -> float:
        return float(value or 0)

    @staticmethod
    def _score_recency(days: int | None) -> int:
        if days is None:
            return 1
        if days <= 30:
            return 5
        if days <= 60:
            return 4
        if days <= 90:
            return 3
        if days <= 180:
            return 2
        return 1

    @staticmethod
    def _score_frequency(orders: int) -> int:
        if orders >= 20:
            return 5
        if orders >= 10:
            return 4
        if orders >= 5:
            return 3
        if orders >= 2:
            return 2
        return 1

    @staticmethod
    def _monetary_score(value: float, values: list[float]) -> int:
        positive = sorted(v for v in values if v > 0)
        if not positive or value <= 0:
            return 1
        rank = sum(1 for v in positive if v <= value) / len(positive)
        return min(5, max(1, ceil(rank * 5)))

    @staticmethod
    def _feedback_summary(rows) -> CustomerFeedbackSummary:
        if not rows:
            return CustomerFeedbackSummary()
        ratings = [int((x.interaction_data or {}).get("rating") or 0) for x in rows]
        positive = sum(r >= 4 for r in ratings)
        neutral = sum(r == 3 for r in ratings)
        negative = sum(r <= 2 for r in ratings)
        return CustomerFeedbackSummary(
            feedback_count=len(ratings),
            average_rating=round(sum(ratings) / len(ratings), 2),
            positive_count=positive,
            neutral_count=neutral,
            negative_count=negative,
            negative_ratio=round(negative / len(ratings), 4),
        )

    @staticmethod
    def _crm_segment(
        *,
        orders: int,
        total_spent: float,
        recency_days: int | None,
        rfm_score: int,
        outstanding_ratio: float,
        oldest_outstanding_days: int | None,
        negative_ratio: float,
        monetary_score: int,
    ) -> str:
        if orders == 0:
            return "PROSPECT"
        if (oldest_outstanding_days or 0) >= 90 or (
            outstanding_ratio >= 0.50 and total_spent > 0
        ):
            return "CREDIT_RISK"
        if recency_days is not None and recency_days > 180:
            return "INACTIVE"
        if (
            recency_days is not None
            and recency_days > 90
            and total_spent > 0
        ) or negative_ratio >= 0.40:
            return "AT_RISK"
        if rfm_score >= 13 and monetary_score >= 4 and orders >= 8:
            return "VIP"
        if orders >= 5 and rfm_score >= 10:
            return "LOYAL"
        if orders <= 2 and recency_days is not None and recency_days <= 30:
            return "NEW"
        return "ACTIVE"

    @staticmethod
    def _crm_recommendations(
        segment: str,
        *,
        outstanding: float,
        negative_ratio: float,
        recency_days: int | None,
        favorite_item: FavoriteItem | None,
    ) -> list[str]:
        result: list[str] = []

        if segment == "VIP":
            result += [
                "Prioritize retention and personalized service.",
                "Consider a loyalty or bulk-purchase benefit.",
            ]
        elif segment == "LOYAL":
            result += [
                "Encourage repeat purchases with targeted offers.",
                "Request referrals or feedback after successful purchases.",
            ]
        elif segment == "NEW":
            result += [
                "Send a welcome or follow-up message.",
                "Encourage a second purchase while the relationship is recent.",
            ]
        elif segment == "AT_RISK":
            result += [
                "Contact the customer to understand reduced activity or dissatisfaction.",
                "Review recent feedback before offering a retention incentive.",
            ]
        elif segment == "INACTIVE":
            result += [
                "Run a reactivation follow-up.",
                "Check whether the customer's needs or contact details have changed.",
            ]
        elif segment == "CREDIT_RISK":
            result += [
                "Prioritize collection of overdue balances.",
                "Review credit terms before accepting additional credit sales.",
            ]
        elif segment == "PROSPECT":
            result += [
                "No completed invoice history yet; encourage the first purchase."
            ]
        else:
            result += [
                "Maintain regular follow-up and monitor purchase frequency."
            ]

        if outstanding > 0 and segment != "CREDIT_RISK":
            result.append("Follow up on the current outstanding balance.")

        if negative_ratio >= 0.25 and segment not in {"AT_RISK", "CREDIT_RISK"}:
            result.append("Review negative feedback and resolve recurring issues.")

        if favorite_item:
            result.append(
                f"Use {favorite_item.item_name} as a relevant reorder/cross-sell reference."
            )

        if recency_days is not None and 60 < recency_days <= 90:
            result.append(
                "Purchase recency is declining; consider a timely reminder."
            )

        return result[:6]

    def _build_crm_profiles(
        self,
        db: Session,
        *,
        business_id: int,
        status: str | None = "ACTIVE",
    ) -> list[CustomerCRMProfile]:
        customers = repository.crm_list_customers(
            db,
            business_id=business_id,
            status=status,
        )

        today = date.today()
        raw = []
        monetary_values: list[float] = []

        for customer in customers:
            invoices = repository.customer_invoices(
                db,
                business_id=business_id,
                customer_id=customer.customer_id,
            )

            total_orders = len(invoices)
            total_spent = sum(self._num(x.gross_amount) for x in invoices)
            paid = sum(self._num(x.paid_amount) for x in invoices)
            outstanding = sum(self._num(x.remaining_amount) for x in invoices)

            first_purchase = min(
                (x.document_date for x in invoices),
                default=None,
            )
            last_purchase = max(
                (x.document_date for x in invoices),
                default=None,
            )
            recency_days = (
                (today - last_purchase).days
                if last_purchase
                else None
            )

            oldest_outstanding = repository.oldest_outstanding_date(
                db,
                business_id=business_id,
                customer_id=customer.customer_id,
            )
            oldest_outstanding_days = (
                (today - oldest_outstanding).days
                if oldest_outstanding
                else None
            )

            feedback_rows = repository.customer_feedback_rows(
                db,
                business_id=business_id,
                customer_id=customer.customer_id,
            )

            favorite_row = repository.favorite_item(
                db,
                business_id=business_id,
                customer_id=customer.customer_id,
            )
            favorite_item = (
                None
                if favorite_row is None
                else FavoriteItem(
                    inventory_id=favorite_row[0],
                    item_name=favorite_row[1],
                    quantity=self._num(favorite_row[2]),
                    revenue=self._num(favorite_row[3]),
                )
            )

            if first_purchase and last_purchase:
                active_months = max(
                    1.0,
                    ((last_purchase - first_purchase).days + 1) / 30.4375,
                )
            elif first_purchase:
                active_months = 1.0
            else:
                active_months = 0.0

            average_order_value = (
                total_spent / total_orders
                if total_orders
                else 0.0
            )

            estimated_annual_value = (
                average_order_value
                * (total_orders / active_months)
                * 12
                if active_months
                else 0.0
            )

            raw.append(
                (
                    customer,
                    invoices,
                    total_orders,
                    total_spent,
                    paid,
                    outstanding,
                    first_purchase,
                    last_purchase,
                    recency_days,
                    oldest_outstanding_days,
                    feedback_rows,
                    favorite_item,
                    active_months,
                    average_order_value,
                    estimated_annual_value,
                )
            )
            monetary_values.append(total_spent)

        profiles: list[CustomerCRMProfile] = []

        for (
            customer,
            invoices,
            orders,
            spent,
            paid,
            outstanding,
            first_purchase,
            last_purchase,
            recency_days,
            oldest_outstanding_days,
            feedback_rows,
            favorite_item,
            active_months,
            average_order_value,
            estimated_annual_value,
        ) in raw:
            recency_score = self._score_recency(recency_days)
            frequency_score = self._score_frequency(orders)
            monetary_score = self._monetary_score(
                spent,
                monetary_values,
            )
            rfm_score = (
                recency_score
                + frequency_score
                + monetary_score
            )

            feedback = self._feedback_summary(feedback_rows)

            outstanding_ratio = (
                outstanding / spent
                if spent > 0
                else 0.0
            )

            payment = CustomerPaymentSummary(
                invoiced_amount=round(spent, 2),
                paid_amount=round(paid, 2),
                outstanding_amount=round(outstanding, 2),
                outstanding_invoice_count=sum(
                    self._num(x.remaining_amount) > 0
                    for x in invoices
                ),
                oldest_outstanding_days=oldest_outstanding_days,
                outstanding_ratio=round(outstanding_ratio, 4),
            )

            segment = self._crm_segment(
                orders=orders,
                total_spent=spent,
                recency_days=recency_days,
                rfm_score=rfm_score,
                outstanding_ratio=outstanding_ratio,
                oldest_outstanding_days=oldest_outstanding_days,
                negative_ratio=feedback.negative_ratio,
                monetary_score=monetary_score,
            )

            feedback_score = (
                3
                if feedback.average_rating is None
                else min(5, max(1, feedback.average_rating))
            )

            payment_score = 5
            if oldest_outstanding_days and oldest_outstanding_days >= 90:
                payment_score = 1
            elif outstanding_ratio >= 0.50:
                payment_score = 2
            elif outstanding_ratio >= 0.25:
                payment_score = 3
            elif outstanding > 0:
                payment_score = 4

            crm_score = (
                (recency_score / 5) * 30
                + (frequency_score / 5) * 25
                + (monetary_score / 5) * 25
                + (feedback_score / 5) * 10
                + (payment_score / 5) * 10
            )

            risk_flags: list[str] = []

            if oldest_outstanding_days and oldest_outstanding_days >= 60:
                risk_flags.append("OVERDUE_BALANCE")
            if outstanding_ratio >= 0.50:
                risk_flags.append("HIGH_OUTSTANDING_RATIO")
            if feedback.negative_ratio >= 0.40:
                risk_flags.append("NEGATIVE_FEEDBACK")
            if recency_days is not None and recency_days > 90:
                risk_flags.append("PURCHASE_INACTIVITY")

            profiles.append(
                CustomerCRMProfile(
                    customer_id=customer.customer_id,
                    customer_name=customer.customer_name,
                    email=customer.email,
                    contact_number=customer.contact_number,
                    status=customer.status,
                    first_purchase_date=first_purchase,
                    last_purchase_date=last_purchase,
                    active_months=round(active_months, 2),
                    total_orders=orders,
                    total_spent=round(spent, 2),
                    average_order_value=round(average_order_value, 2),
                    estimated_annual_value=round(
                        estimated_annual_value,
                        2,
                    ),
                    rfm=CustomerRFM(
                        recency_days=recency_days,
                        recency_score=recency_score,
                        frequency=orders,
                        frequency_score=frequency_score,
                        monetary=round(spent, 2),
                        monetary_score=monetary_score,
                        rfm_score=rfm_score,
                    ),
                    payment=payment,
                    feedback=feedback,
                    favorite_item=favorite_item,
                    crm_score=round(crm_score, 2),
                    segment=segment,
                    risk_flags=risk_flags,
                    recommendations=self._crm_recommendations(
                        segment,
                        outstanding=outstanding,
                        negative_ratio=feedback.negative_ratio,
                        recency_days=recency_days,
                        favorite_item=favorite_item,
                    ),
                )
            )

        return profiles

    def crm_overview(
        self,
        db: Session,
        *,
        business_id: int,
    ) -> APIResponse:
        profiles = self._build_crm_profiles(
            db,
            business_id=business_id,
        )

        with_sales = [
            profile
            for profile in profiles
            if profile.total_orders > 0
        ]
        repeat_customers = [
            profile
            for profile in profiles
            if profile.total_orders > 1
        ]

        ratings = [
            profile.feedback.average_rating
            for profile in profiles
            if profile.feedback.average_rating is not None
        ]

        segments: dict[str, int] = {}
        for profile in profiles:
            segments[profile.segment] = (
                segments.get(profile.segment, 0) + 1
            )

        top_customer = max(
            profiles,
            key=lambda p: p.total_spent,
            default=None,
        )

        highest_risk = max(
            profiles,
            key=lambda p: (
                len(p.risk_flags),
                p.payment.outstanding_amount,
            ),
            default=None,
        )

        data = CustomerCRMOverview(
            total_customers=len(profiles),
            customers_with_sales=len(with_sales),
            total_customer_revenue=round(
                sum(p.total_spent for p in profiles),
                2,
            ),
            average_customer_value=(
                round(
                    sum(p.total_spent for p in profiles)
                    / len(with_sales),
                    2,
                )
                if with_sales
                else 0.0
            ),
            total_outstanding=round(
                sum(
                    p.payment.outstanding_amount
                    for p in profiles
                ),
                2,
            ),
            average_rating=(
                round(sum(ratings) / len(ratings), 2)
                if ratings
                else None
            ),
            repeat_customer_rate=(
                round(
                    (len(repeat_customers) / len(with_sales)) * 100,
                    2,
                )
                if with_sales
                else 0.0
            ),
            segments=segments,
            top_customer=top_customer,
            highest_risk_customer=(
                highest_risk
                if highest_risk and highest_risk.risk_flags
                else None
            ),
        )

        return APIResponse(
            success=True,
            message="Customer CRM overview generated successfully.",
            data=data,
            error=None,
        )

    def crm_profiles(
        self,
        db: Session,
        *,
        business_id: int,
        segment: str | None = None,
        sort_by: str = "crm_score",
        descending: bool = True,
        skip: int = 0,
        limit: int = 100,
    ) -> APIResponse:
        profiles = self._build_crm_profiles(
            db,
            business_id=business_id,
        )

        if segment:
            profiles = [
                profile
                for profile in profiles
                if profile.segment == segment.upper()
            ]

        allowed_sort_fields = {
            "crm_score",
            "total_spent",
            "total_orders",
            "estimated_annual_value",
            "outstanding_amount",
            "recency_days",
        }

        if sort_by not in allowed_sort_fields:
            sort_by = "crm_score"

        def sort_value(profile):
            if sort_by == "outstanding_amount":
                return profile.payment.outstanding_amount
            if sort_by == "recency_days":
                return (
                    profile.rfm.recency_days
                    if profile.rfm.recency_days is not None
                    else 10**9
                )
            return getattr(profile, sort_by)

        profiles.sort(
            key=sort_value,
            reverse=descending,
        )

        total = len(profiles)

        data = CustomerCRMList(
            items=profiles[skip : skip + limit],
            total=total,
            generated_at=datetime.now(timezone.utc),
        )

        return APIResponse(
            success=True,
            message="Customer CRM profiles generated successfully.",
            data=data,
            error=None,
        )

    def crm_profile(
        self,
        db: Session,
        *,
        business_id: int,
        customer_id: int,
    ) -> APIResponse:
        self._get(
            db,
            customer_id=customer_id,
            business_id=business_id,
        )

        profiles = self._build_crm_profiles(
            db,
            business_id=business_id,
            status=None,
        )

        profile = next(
            (
                item
                for item in profiles
                if item.customer_id == customer_id
            ),
            None,
        )

        return APIResponse(
            success=True,
            message="Customer 360 profile generated successfully.",
            data=profile,
            error=None,
        )

    def purchase_history(
        self,
        db: Session,
        *,
        business_id: int,
        customer_id: int,
    ) -> APIResponse:
        self._get(
            db,
            customer_id=customer_id,
            business_id=business_id,
        )

        rows = repository.customer_invoices(
            db,
            business_id=business_id,
            customer_id=customer_id,
        )

        data = [
            CustomerPurchaseHistoryItem(
                document_id=row.document_id,
                document_number=row.document_number,
                document_date=row.document_date,
                document_status=row.document_status,
                gross_amount=self._num(row.gross_amount),
                paid_amount=self._num(row.paid_amount),
                remaining_amount=self._num(row.remaining_amount),
            )
            for row in rows
        ]

        return APIResponse(
            success=True,
            message="Customer purchase history retrieved successfully.",
            data=data,
            error=None,
        )

    def feedback_history(
        self,
        db: Session,
        *,
        business_id: int,
        customer_id: int,
    ) -> APIResponse:
        self._get(
            db,
            customer_id=customer_id,
            business_id=business_id,
        )

        rows = repository.customer_feedback_rows(
            db,
            business_id=business_id,
            customer_id=customer_id,
        )

        data = [
            CustomerFeedbackItem(
                feedback_id=row.feedback_id,
                sales_document_id=row.sales_document_id,
                rating=row.rating,
                comment=row.comment,
                submitted_date=row.submitted_date,
                sentiment=(
                    "POSITIVE"
                    if row.rating >= 4
                    else "NEUTRAL"
                    if row.rating == 3
                    else "NEGATIVE"
                ),
            )
            for row in rows
        ]

        return APIResponse(
            success=True,
            message="Customer feedback history retrieved successfully.",
            data=data,
            error=None,
        )


service = CustomerService()
