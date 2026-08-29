from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.models.item import SalesDocumentLine
from app.models.inventory import Inventory
from app.models.stock_movement import StockMovement
from app.models.sales_document import SalesDocument
from app.models.business import Business

from app.domains.sales.documents.activity_service import (
    sales_activity_service,
)
from app.domains.sales.documents.repository import (
    repository,
)
from app.domains.finance.transactions.service import service as transaction_service
from app.domains.accounting.core.service import accounting_service
from app.domains.business.businesses.branding import business_snapshot, merged_invoice_settings
from app.domains.sales.documents.schema import (
    ConvertQuotationRequest,
    CustomerSnapshotInput,
    SalesDocumentCreate,
    SalesDocumentListRead,
    SalesDocumentRead,
    SalesDocumentSummaryRead,
    SalesDocumentUpdate,
    SalesLineCreate,
    SalesLineRead,
    SalesLineUpdate,
    SalesPaymentRequest,
    SalesPaymentRead,
    SalesCancelRequest,
)


MONEY = Decimal("0.01")
QTY = Decimal("0.001")


class SalesDocumentService:

    # ========================================================
    # MONEY
    # ========================================================

    def _money(
        self,
        value,
    ) -> Decimal:
        return Decimal(str(value)).quantize(
            MONEY,
            rounding=ROUND_HALF_UP,
        )


    def _quantity(
        self,
        value,
    ) -> Decimal:
        return Decimal(str(value)).quantize(
            QTY,
            rounding=ROUND_HALF_UP,
        )


    # ========================================================
    # SECURITY-SCOPED DOCUMENT LOOKUP
    # ========================================================

    def _get_or_404(
        self,
        db: Session,
        *,
        document_id: int,
        business_id: int,
    ) -> SalesDocument:

        document = (
            repository.get_document_for_business(
                db,
                document_id=
                    document_id,
                business_id=
                    business_id,
            )
        )

        if document is None:
            raise HTTPException(
                status_code=404,
                detail="Sales document not found.",
            )

        return document


    # ========================================================
    # CUSTOMER SNAPSHOT
    # ========================================================

    def _customer_snapshot(
        self,
        db: Session,
        *,
        business_id: int,
        customer_id: int | None,
        manual_customer: CustomerSnapshotInput | None,
    ) -> tuple[int | None, dict | None]:

        snapshot = None

        if customer_id is not None:
            customer = (
                repository.get_customer_for_business(
                    db,
                    customer_id=
                        customer_id,
                    business_id=
                        business_id,
                )
            )

            if customer is None:
                raise HTTPException(
                    status_code=404,
                    detail=(
                        "Customer was not found "
                        "inside the active business."
                    ),
                )

            snapshot = {
                "name":
                    customer.customer_name,
                "contact_number":
                    customer.contact_number,
                "email":
                    customer.email,
                "address":
                    customer.address,
            }

        if manual_customer is not None:
            manual = manual_customer.model_dump(
                exclude_none=True
            )

            if snapshot is None:
                snapshot = {}

            snapshot.update(
                manual
            )

        if snapshot == {}:
            snapshot = None

        return (
            customer_id,
            snapshot,
        )


    # ========================================================
    # INVENTORY STANDARD PRICE
    # ========================================================

    def _inventory_price(
        self,
        inventory,
        *,
        price_type: str,
    ) -> tuple[Decimal | None, dict | None]:

        price_data = (
            inventory.price
            or {}
        )

        current = price_data.get(
            "current"
        )

        if not current:
            return (
                None,
                None,
            )

        raw_price = current.get(
            price_type
        )

        if raw_price is None:
            return (
                None,
                deepcopy(current),
            )

        return (
            self._money(raw_price),
            deepcopy(current),
        )


    # ========================================================
    # BUILD LINE
    # ========================================================

    def _build_line(
        self,
        db: Session,
        *,
        document_id: int,
        business_id: int,
        payload: SalesLineCreate,
    ) -> SalesDocumentLine:

        quantity = self._quantity(
            payload.quantity
        )

        discount = self._money(
            payload.discount_amount
        )

        tax = self._money(
            payload.tax_amount
        )

        # ----------------------------------------------------
        # INVENTORY LINE
        # ----------------------------------------------------

        if payload.inventory_id is not None:

            inventory = (
                repository.get_inventory_for_business(
                    db,
                    inventory_id=
                        payload.inventory_id,
                    business_id=
                        business_id,
                )
            )

            if inventory is None:
                raise HTTPException(
                    status_code=404,
                    detail=(
                        f"Inventory item "
                        f"{payload.inventory_id} "
                        "was not found in the active business."
                    ),
                )

            standard_price, price_snapshot = (
                self._inventory_price(
                    inventory,
                    price_type=
                        payload.price_type,
                )
            )

            raw_cost = (price_snapshot or {}).get("cost_price")
            unit_cost_snapshot = self._money(raw_cost) if raw_cost is not None else Decimal("0.00")

            if payload.unit_price is None:
                if standard_price is None:
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"Inventory item "
                            f"'{inventory.name}' "
                            "does not have the requested "
                            "current price. Supply unit_price "
                            "to use a custom price."
                        ),
                    )

                unit_price = standard_price
                price_source = "INVENTORY_CURRENT"

            else:
                unit_price = self._money(
                    payload.unit_price
                )

                if (
                    standard_price is not None
                    and unit_price == standard_price
                ):
                    price_source = "INVENTORY_CURRENT"
                else:
                    price_source = "CUSTOM_OVERRIDE"

            item_name = inventory.name

            item_code = (
                inventory.serial_number
                or payload.item_code
            )

            description = (
                payload.description
                if payload.description is not None
                else inventory.description
            )

            line_type = "INVENTORY"
            images = list(inventory.images or [])
            primary = next((x for x in images if x.get("is_primary")), images[0] if images else None)
            image_snapshot = deepcopy(primary) if primary else None

        # ----------------------------------------------------
        # MANUAL LINE
        # ----------------------------------------------------

        else:

            standard_price = None
            price_snapshot = None
            unit_cost_snapshot = self._money(payload.unit_cost or 0)

            unit_price = self._money(
                payload.unit_price
            )

            item_name = payload.item_name
            item_code = payload.item_code
            description = payload.description

            line_type = "MANUAL"
            price_source = "MANUAL"
            image_snapshot = None


        base_amount = self._money(
            quantity * unit_price
        )

        if discount > base_amount:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Discount for '{item_name}' "
                    "cannot be greater than its base amount."
                ),
            )

        subtotal_amount = self._money(
            base_amount - discount
        )

        total_amount = self._money(
            subtotal_amount + tax
        )

        cost_amount = self._money(quantity * unit_cost_snapshot)
        gross_profit = self._money(subtotal_amount - cost_amount)

        return SalesDocumentLine(
            document_id=
                document_id,

            inventory_id=
                payload.inventory_id,

            line_type=
                line_type,

            item_name=
                item_name,

            item_code=
                item_code,

            description=
                description,

            quantity=
                quantity,

            unit_price=
                unit_price,

            standard_unit_price=
                standard_price,

            unit_cost_snapshot=
                unit_cost_snapshot,

            cost_amount=
                cost_amount,

            gross_profit=
                gross_profit,

            price_source=
                price_source,

            price_snapshot=
                price_snapshot,

            image_snapshot=
                image_snapshot,

            base_amount=
                base_amount,

            discount_amount=
                discount,

            subtotal_amount=
                subtotal_amount,

            tax_amount=
                tax,

            total_amount=
                total_amount,
        )


    # ========================================================
    # RECALCULATE DOCUMENT
    # ========================================================

    def _recalculate(
        self,
        db: Session,
        *,
        document: SalesDocument,
    ) -> None:

        lines = repository.list_lines(
            db,
            document_id=
                document.document_id,
        )

        net = sum(
            (
                Decimal(str(line.base_amount))
                for line in lines
            ),
            Decimal("0"),
        )

        discount = sum(
            (
                Decimal(str(line.discount_amount))
                for line in lines
            ),
            Decimal("0"),
        )

        tax = sum(
            (
                Decimal(str(line.tax_amount))
                for line in lines
            ),
            Decimal("0"),
        )

        gross = (
            net
            - discount
            + tax
        )

        paid = Decimal(
            str(document.paid_amount or 0)
        )

        if document.document_type == "QUOTATION":
            paid = Decimal("0")
            document.paid_amount = self._money(0)

        if paid > gross:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Paid amount cannot exceed "
                    "the document gross amount."
                ),
            )

        document.net_amount = self._money(
            net
        )

        document.discount_amount = self._money(
            discount
        )

        document.tax_amount = self._money(
            tax
        )

        document.gross_amount = self._money(
            gross
        )

        document.remaining_amount = self._money(
            gross - paid
        )


    def _business_document_context(self, db: Session, business_id: int):
        business = db.get(Business, business_id)
        if business is None:
            raise HTTPException(status_code=404, detail="Business not found.")
        invoice_settings = merged_invoice_settings(business.invoice_settings)
        return business, invoice_settings

    def _document_is_overdue(self, document: SalesDocument) -> bool:
        return bool(
            document.document_type == "INVOICE"
            and document.due_date
            and document.due_date < date.today()
            and Decimal(str(document.remaining_amount or 0)) > 0
            and document.document_status not in {"PAID", "CANCELLED"}
        )

    def _display_status(self, document: SalesDocument) -> str:
        return "OVERDUE" if self._document_is_overdue(document) else document.document_status

    def _payment_history(self, db: Session, document: SalesDocument) -> list[SalesPaymentRead]:
        rows = repository.list_payments(
            db, business_id=document.business_id, document_id=document.document_id
        )
        out = []
        for tx in rows:
            reference_number = None
            notes = tx.description
            if notes and notes.startswith("REF:"):
                first, _, rest = notes.partition("\n")
                reference_number = first[4:] or None
                notes = rest or None
            out.append(SalesPaymentRead(
                transaction_id=tx.transaction_id,
                payment_date=tx.transaction_date,
                transaction_method=tx.transaction_method,
                amount=tx.transaction_amount,
                reference_number=reference_number,
                notes=notes,
                status=tx.status,
            ))
        return out

    # ========================================================
    # NUMBER
    # ========================================================

    def _assign_document_number(
        self,
        db: Session,
        *,
        document: SalesDocument,
    ) -> None:
        business, invoice_settings = self._business_document_context(db, document.business_id)
        key = "quotation_prefix" if document.document_type == "QUOTATION" else "invoice_prefix"
        prefix = str(invoice_settings.get(key) or ("QUO" if document.document_type == "QUOTATION" else "INV")).upper().strip()[:20]
        # business_id keeps the existing globally-unique DB constraint safe while
        # still allowing each business to configure its visible prefix.
        document.document_number = f"{prefix}-{document.business_id}-{document.document_date:%Y}-{document.document_id:06d}"
        db.flush()


    # ========================================================
    # RESPONSE BUILDERS
    # ========================================================

    def _line_read(
        self,
        line: SalesDocumentLine,
    ) -> SalesLineRead:
        return SalesLineRead.model_validate(
            line
        )


    def _document_read(
        self,
        db: Session,
        document: SalesDocument,
    ) -> SalesDocumentRead:
        lines = repository.list_lines(db, document_id=document.document_id)
        return SalesDocumentRead(
            document_id=document.document_id, business_id=document.business_id,
            document_number=document.document_number, document_type=document.document_type,
            document_status=document.document_status, display_status=self._display_status(document),
            document_date=document.document_date, customer_id=document.customer_id,
            customer_snapshot=document.customer_snapshot, issued_date=document.issued_date,
            expiry_date=document.expiry_date, due_date=document.due_date,
            is_overdue=self._document_is_overdue(document), payment_terms=document.payment_terms,
            sale_channel=document.sale_channel, currency=document.currency, notes=document.notes,
            net_amount=document.net_amount, discount_amount=document.discount_amount,
            tax_amount=document.tax_amount, gross_amount=document.gross_amount,
            paid_amount=document.paid_amount, remaining_amount=document.remaining_amount,
            source_document_id=document.source_document_id,
            business_snapshot=document.business_snapshot,
            invoice_settings_snapshot=document.invoice_settings_snapshot,
            email_history=list(document.email_history or []),
            created_at=document.created_at, updated_at=document.updated_at,
            created_by=document.created_by, updated_by=document.updated_by,
            lines=[self._line_read(line) for line in lines],
            payment_history=self._payment_history(db, document),
        )


    def _summary(self, document: SalesDocument) -> SalesDocumentSummaryRead:
        return SalesDocumentSummaryRead(
            document_id=document.document_id, document_number=document.document_number,
            document_type=document.document_type, document_status=document.document_status,
            display_status=self._display_status(document), document_date=document.document_date,
            due_date=document.due_date, is_overdue=self._document_is_overdue(document),
            customer_id=document.customer_id, customer_snapshot=document.customer_snapshot,
            currency=document.currency, net_amount=document.net_amount,
            discount_amount=document.discount_amount, tax_amount=document.tax_amount,
            gross_amount=document.gross_amount, paid_amount=document.paid_amount,
            remaining_amount=document.remaining_amount, source_document_id=document.source_document_id,
            created_at=document.created_at, created_by=document.created_by,
        )


    # ========================================================
    # CREATE QUOTATION OR INVOICE
    # ========================================================

    def create(
        self,
        db: Session,
        *,
        payload: SalesDocumentCreate,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        document_type = (
            payload.document_type.upper()
        )

        if document_type not in {
            "QUOTATION",
            "INVOICE",
        }:
            raise HTTPException(
                status_code=400,
                detail=(
                    "document_type must be "
                    "QUOTATION or INVOICE."
                ),
            )

        customer_id, customer_snapshot = (
            self._customer_snapshot(
                db,
                business_id=
                    business_id,
                customer_id=
                    payload.customer_id,
                manual_customer=
                    payload.customer,
            )
        )

        # Financial state is server-controlled. New documents always start unpaid.
        paid_amount = Decimal("0")
        business, invoice_settings = self._business_document_context(db, business_id)
        due_date = payload.due_date
        if document_type == "INVOICE" and due_date is None:
            due_date = payload.document_date + timedelta(days=int(invoice_settings.get("default_due_days", 7) or 7))
        payment_terms = payload.payment_terms or invoice_settings.get("default_payment_terms")

        document = SalesDocument(
            business_id=
                business_id,
            document_number=
                None,
            document_type=
                document_type,
            document_status=
                "DRAFT",
            document_date=
                payload.document_date,
            customer_id=
                customer_id,
            customer_snapshot=
                customer_snapshot,
            issued_date=
                payload.issued_date,
            expiry_date=
                payload.expiry_date,
            due_date=due_date,
            payment_terms=payment_terms,
            business_snapshot=business_snapshot(business),
            invoice_settings_snapshot=invoice_settings,
            email_history=[],
            sale_channel=
                payload.sale_channel,
            currency=
                payload.currency.upper(),
            notes=
                payload.notes,
            net_amount=
                self._money(0),
            discount_amount=
                self._money(0),
            tax_amount=
                self._money(0),
            gross_amount=
                self._money(0),
            paid_amount=
                paid_amount,
            remaining_amount=
                self._money(0),
            source_document_id=
                None,
            created_by=
                business_user_id,
            updated_by=
                business_user_id,
        )

        repository.create_document(
            db,
            document,
        )

        self._assign_document_number(
            db,
            document=
                document,
        )

        for line_payload in payload.lines:
            line = self._build_line(
                db,
                document_id=
                    document.document_id,
                business_id=
                    business_id,
                payload=
                    line_payload,
            )

            repository.create_line(
                db,
                line,
            )

        self._recalculate(
            db,
            document=
                document,
        )

        sales_activity_service.write(
            db,
            business_user_id=
                business_user_id,
            document=
                document,
            action_type=
                f"{document_type}_CREATE",
            description=(
                f"{document_type.title()} "
                "created successfully."
            ),
            new_value={
                "document_number":
                    document.document_number,
                "document_type":
                    document.document_type,
                "gross_amount":
                    float(document.gross_amount),
                "line_count":
                    len(payload.lines),
            },
            ip_address=
                ip_address,
            device_info=
                device_info,
        )

        db.commit()
        db.refresh(document)

        return APIResponse(
            success=True,
            message=(
                f"{document_type.title()} "
                "created successfully."
            ),
            data=
                self._document_read(
                    db,
                    document,
                ),
            error=None,
        )


    # ========================================================
    # GET ONE
    # ========================================================

    def get(
        self,
        db: Session,
        *,
        document_id: int,
        business_id: int,
    ) -> APIResponse:

        document = self._get_or_404(
            db,
            document_id=
                document_id,
            business_id=
                business_id,
        )

        return APIResponse(
            success=True,
            message=(
                "Sales document retrieved successfully."
            ),
            data=
                self._document_read(
                    db,
                    document,
                ),
            error=None,
        )


    # ========================================================
    # GET ALL
    # ========================================================

    def get_all(
        self,
        db: Session,
        *,
        business_id: int,
        skip: int = 0,
        limit: int = 100,
        document_type: str | None = None,
        document_status: str | None = None,
        customer_id: int | None = None,
    ) -> APIResponse:

        documents = repository.list_by_business(
            db,
            business_id=
                business_id,
            skip=
                skip,
            limit=
                limit,
            document_type=
                document_type,
            document_status=
                document_status,
            customer_id=
                customer_id,
        )

        total = repository.count_by_business(
            db,
            business_id=
                business_id,
            document_type=
                document_type,
            document_status=
                document_status,
            customer_id=
                customer_id,
        )

        return APIResponse(
            success=True,
            message=(
                "Sales documents retrieved successfully."
            ),
            data=
                SalesDocumentListRead(
                    items=[
                        self._summary(document)
                        for document in documents
                    ],
                    total=
                        total,
                    skip=
                        skip,
                    limit=
                        limit,
                ),
            error=None,
        )


    # ========================================================
    # UPDATE DOCUMENT HEADER / STATUS / PAYMENT
    # ========================================================

    def update(
        self,
        db: Session,
        *,
        document_id: int,
        payload: SalesDocumentUpdate,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        document = self._get_or_404(
            db,
            document_id=
                document_id,
            business_id=
                business_id,
        )

        old_value = {
            "document_status":
                document.document_status,
            "paid_amount":
                float(document.paid_amount),
            "customer_id":
                document.customer_id,
        }

        update_data = payload.model_dump(
            exclude_unset=True,
            exclude={
                "customer",
                "customer_id",
                "paid_amount",
                "document_status",
            },
        )

        for field, value in update_data.items():
            if (
                field in {
                    "document_status",
                    "currency",
                }
                and value
            ):
                value = value.upper()

            setattr(
                document,
                field,
                value,
            )

        if (
            "customer_id"
            in payload.model_fields_set
            or payload.customer is not None
        ):
            customer_id, snapshot = (
                self._customer_snapshot(
                    db,
                    business_id=
                        business_id,
                    customer_id=
                        payload.customer_id,
                    manual_customer=
                        payload.customer,
                )
            )

            document.customer_id = customer_id
            document.customer_snapshot = snapshot

        if False and payload.paid_amount is not None:
            if document.document_type == "QUOTATION":
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "A quotation cannot receive payment."
                    ),
                )

            document.paid_amount = self._money(
                payload.paid_amount
            )

        document.updated_by = (
            business_user_id
        )

        self._recalculate(
            db,
            document=
                document,
        )

        # Optional automatic payment status for invoices.
        if document.document_type == "INVOICE":
            if (
                Decimal(str(document.gross_amount)) > 0
                and Decimal(str(document.remaining_amount)) == 0
            ):
                document.document_status = "PAID"
            elif (
                Decimal(str(document.paid_amount)) > 0
                and document.document_status
                not in {
                    "CANCELLED",
                    "PAID",
                }
            ):
                document.document_status = "PARTIALLY_PAID"

        sales_activity_service.write(
            db,
            business_user_id=
                business_user_id,
            document=
                document,
            action_type=
                "SALES_DOCUMENT_UPDATE",
            description=
                "Sales document updated.",
            old_value=
                old_value,
            new_value={
                "document_status":
                    document.document_status,
                "paid_amount":
                    float(document.paid_amount),
                "remaining_amount":
                    float(document.remaining_amount),
                "customer_id":
                    document.customer_id,
            },
            ip_address=
                ip_address,
            device_info=
                device_info,
        )

        db.commit()
        db.refresh(document)

        return APIResponse(
            success=True,
            message=(
                "Sales document updated successfully."
            ),
            data=
                self._document_read(
                    db,
                    document,
                ),
            error=None,
        )


    # ========================================================
    # ADD LINE
    # ========================================================

    def add_line(
        self,
        db: Session,
        *,
        document_id: int,
        payload: SalesLineCreate,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        document = self._get_or_404(
            db,
            document_id=
                document_id,
            business_id=
                business_id,
        )

        self._require_lines_editable(
            document
        )

        line = self._build_line(
            db,
            document_id=
                document.document_id,
            business_id=
                business_id,
            payload=
                payload,
        )

        repository.create_line(
            db,
            line,
        )

        document.updated_by = (
            business_user_id
        )

        self._recalculate(
            db,
            document=
                document,
        )

        sales_activity_service.write(
            db,
            business_user_id=
                business_user_id,
            document=
                document,
            action_type=
                "SALES_LINE_CREATE",
            description=
                "Sales document line added.",
            new_value={
                "line_id":
                    line.line_id,
                "item_name":
                    line.item_name,
                "unit_price":
                    float(line.unit_price),
            },
            ip_address=
                ip_address,
            device_info=
                device_info,
        )

        db.commit()
        db.refresh(document)

        return APIResponse(
            success=True,
            message=
                "Line added successfully.",
            data=
                self._document_read(
                    db,
                    document,
                ),
            error=None,
        )


    # ========================================================
    # UPDATE LINE
    # ========================================================

    def update_line(
        self,
        db: Session,
        *,
        document_id: int,
        line_id: int,
        payload: SalesLineUpdate,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        document = self._get_or_404(
            db,
            document_id=
                document_id,
            business_id=
                business_id,
        )

        self._require_lines_editable(
            document
        )

        line = repository.get_line_for_document(
            db,
            line_id=
                line_id,
            document_id=
                document.document_id,
        )

        if line is None:
            raise HTTPException(
                status_code=404,
                detail="Sales document line not found.",
            )

        old_value = {
            "quantity":
                float(line.quantity),
            "unit_price":
                float(line.unit_price),
            "discount_amount":
                float(line.discount_amount),
            "tax_amount":
                float(line.tax_amount),
        }

        update_data = payload.model_dump(
            exclude_unset=True
        )

        for field in {
            "item_name",
            "item_code",
            "description",
        }:
            if field in update_data:
                setattr(
                    line,
                    field,
                    update_data[field],
                )

        if payload.quantity is not None:
            line.quantity = self._quantity(
                payload.quantity
            )

        if payload.unit_price is not None:
            line.unit_price = self._money(
                payload.unit_price
            )

            if line.line_type == "MANUAL":
                line.price_source = "MANUAL"
            else:
                standard = (
                    self._money(
                        line.standard_unit_price
                    )
                    if line.standard_unit_price
                    is not None
                    else None
                )

                if (
                    standard is not None
                    and self._money(
                        payload.unit_price
                    ) == standard
                ):
                    line.price_source = "INVENTORY_CURRENT"
                else:
                    line.price_source = "CUSTOM_OVERRIDE"


        if payload.unit_cost is not None:
            if line.line_type != "MANUAL":
                raise HTTPException(status_code=400, detail="Inventory cost snapshots are server-controlled and cannot be edited.")
            line.unit_cost_snapshot = self._money(payload.unit_cost)

        if payload.discount_amount is not None:
            line.discount_amount = self._money(
                payload.discount_amount
            )

        if payload.tax_amount is not None:
            line.tax_amount = self._money(
                payload.tax_amount
            )

        base = self._money(
            Decimal(str(line.quantity))
            * Decimal(str(line.unit_price))
        )

        discount = self._money(
            line.discount_amount
        )

        if discount > base:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Discount cannot be greater "
                    "than line base amount."
                ),
            )

        line.base_amount = base
        line.subtotal_amount = self._money(
            base - discount
        )
        line.total_amount = self._money(
            Decimal(str(line.subtotal_amount))
            + Decimal(str(line.tax_amount))
        )
        unit_cost = Decimal(str(line.unit_cost_snapshot or 0))
        line.cost_amount = self._money(Decimal(str(line.quantity)) * unit_cost)
        line.gross_profit = self._money(Decimal(str(line.subtotal_amount)) - Decimal(str(line.cost_amount)))

        document.updated_by = (
            business_user_id
        )

        self._recalculate(
            db,
            document=
                document,
        )

        sales_activity_service.write(
            db,
            business_user_id=
                business_user_id,
            document=
                document,
            action_type=
                "SALES_LINE_UPDATE",
            description=
                "Sales document line updated.",
            old_value=
                old_value,
            new_value={
                "line_id":
                    line.line_id,
                "quantity":
                    float(line.quantity),
                "unit_price":
                    float(line.unit_price),
                "price_source":
                    line.price_source,
            },
            ip_address=
                ip_address,
            device_info=
                device_info,
        )

        db.commit()
        db.refresh(document)

        return APIResponse(
            success=True,
            message=
                "Line updated successfully.",
            data=
                self._document_read(
                    db,
                    document,
                ),
            error=None,
        )


    # ========================================================
    # DELETE LINE
    # ========================================================

    def delete_line(
        self,
        db: Session,
        *,
        document_id: int,
        line_id: int,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        document = self._get_or_404(
            db,
            document_id=
                document_id,
            business_id=
                business_id,
        )

        self._require_lines_editable(
            document
        )

        line = repository.get_line_for_document(
            db,
            line_id=
                line_id,
            document_id=
                document.document_id,
        )

        if line is None:
            raise HTTPException(
                status_code=404,
                detail="Sales document line not found.",
            )

        repository.delete_line(
            db,
            line,
        )

        document.updated_by = (
            business_user_id
        )

        self._recalculate(
            db,
            document=
                document,
        )

        sales_activity_service.write(
            db,
            business_user_id=
                business_user_id,
            document=
                document,
            action_type=
                "SALES_LINE_DELETE",
            description=
                "Sales document line deleted.",
            old_value={
                "line_id":
                    line_id,
            },
            ip_address=
                ip_address,
            device_info=
                device_info,
        )

        db.commit()
        db.refresh(document)

        return APIResponse(
            success=True,
            message=
                "Line deleted successfully.",
            data=
                self._document_read(
                    db,
                    document,
                ),
            error=None,
        )


    # ========================================================
    # CONVERT QUOTATION -> INVOICE
    # ========================================================

    def convert_quotation_to_invoice(
        self,
        db: Session,
        *,
        quotation_id: int,
        payload: ConvertQuotationRequest,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        quotation = self._get_or_404(
            db,
            document_id=
                quotation_id,
            business_id=
                business_id,
        )

        if quotation.document_type != "QUOTATION":
            raise HTTPException(
                status_code=400,
                detail=(
                    "Only a quotation can be "
                    "converted to an invoice."
                ),
            )

        source_lines = repository.list_lines(
            db,
            document_id=
                quotation.document_id,
        )

        if not source_lines:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Quotation has no lines."
                ),
            )

        business, invoice_settings = self._business_document_context(db, business_id)
        due_date = payload.due_date or (payload.document_date + timedelta(days=int(invoice_settings.get("default_due_days", 7) or 7)))
        payment_terms = payload.payment_terms or invoice_settings.get("default_payment_terms")

        invoice = SalesDocument(
            business_id=
                business_id,
            document_number=
                None,
            document_type=
                "INVOICE",
            document_status=
                "DRAFT",
            document_date=
                payload.document_date,
            customer_id=
                quotation.customer_id,
            customer_snapshot=
                deepcopy(
                    quotation.customer_snapshot
                ),
            issued_date=
                payload.issued_date,
            expiry_date=
                None,
            due_date=due_date,
            payment_terms=payment_terms,
            business_snapshot=business_snapshot(business),
            invoice_settings_snapshot=invoice_settings,
            email_history=[],
            sale_channel=(
                payload.sale_channel
                or quotation.sale_channel
            ),
            currency=
                quotation.currency,
            notes=(
                f"Created from quotation "
                f"{quotation.document_number}."
            ),
            net_amount=
                self._money(0),
            discount_amount=
                self._money(0),
            tax_amount=
                self._money(0),
            gross_amount=
                self._money(0),
            paid_amount=
                self._money(0),
            remaining_amount=
                self._money(0),
            source_document_id=
                quotation.document_id,
            created_by=
                business_user_id,
            updated_by=
                business_user_id,
        )

        repository.create_document(
            db,
            invoice,
        )

        self._assign_document_number(
            db,
            document=
                invoice,
        )

        # Copy exactly what was quoted.
        # This intentionally does NOT use today's inventory price.
        for source in source_lines:
            copied = SalesDocumentLine(
                document_id=
                    invoice.document_id,
                inventory_id=
                    source.inventory_id,
                line_type=
                    source.line_type,
                item_name=
                    source.item_name,
                item_code=
                    source.item_code,
                description=
                    source.description,
                quantity=
                    source.quantity,
                unit_price=
                    source.unit_price,
                standard_unit_price=
                    source.standard_unit_price,
                unit_cost_snapshot=
                    source.unit_cost_snapshot,
                cost_amount=
                    source.cost_amount,
                gross_profit=
                    source.gross_profit,
                price_source=
                    source.price_source,
                price_snapshot=
                    deepcopy(
                        source.price_snapshot
                    ),
                image_snapshot=
                    deepcopy(
                        source.image_snapshot
                    ),
                base_amount=
                    source.base_amount,
                discount_amount=
                    source.discount_amount,
                subtotal_amount=
                    source.subtotal_amount,
                tax_amount=
                    source.tax_amount,
                total_amount=
                    source.total_amount,
            )

            repository.create_line(
                db,
                copied,
            )

        self._recalculate(
            db,
            document=
                invoice,
        )

        quotation.document_status = "ACCEPTED"
        quotation.updated_by = business_user_id

        sales_activity_service.write(
            db,
            business_user_id=
                business_user_id,
            document=
                invoice,
            action_type=
                "QUOTATION_TO_INVOICE",
            description=(
                "Quotation converted to invoice."
            ),
            new_value={
                "source_quotation_id":
                    quotation.document_id,
                "source_quotation_number":
                    quotation.document_number,
                "invoice_number":
                    invoice.document_number,
            },
            ip_address=
                ip_address,
            device_info=
                device_info,
        )

        db.commit()
        db.refresh(invoice)

        return APIResponse(
            success=True,
            message=(
                "Quotation converted to invoice successfully."
            ),
            data=
                self._document_read(
                    db,
                    invoice,
                ),
            error=None,
        )


    # ========================================================
    # DELETE DOCUMENT
    # ========================================================

    def delete(
        self,
        db: Session,
        *,
        document_id: int,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        document = self._get_or_404(
            db,
            document_id=
                document_id,
            business_id=
                business_id,
        )

        if document.document_status != "DRAFT":
            raise HTTPException(
                status_code=400,
                detail=(
                    "Only DRAFT sales documents "
                    "can be deleted. Cancel a finalized "
                    "document instead of deleting it."
                ),
            )

        sales_activity_service.write(
            db,
            business_user_id=
                business_user_id,
            document=
                document,
            action_type=
                "SALES_DOCUMENT_DELETE",
            description=
                "Draft sales document deleted.",
            old_value={
                "document_id":
                    document.document_id,
                "document_number":
                    document.document_number,
                "document_type":
                    document.document_type,
            },
            ip_address=
                ip_address,
            device_info=
                device_info,
        )

        repository.delete_document(
            db,
            document,
        )

        db.commit()

        return APIResponse(
            success=True,
            message=(
                "Draft sales document deleted successfully."
            ),
            data=None,
            error=None,
        )


    # ========================================================
    # LINE EDITABILITY
    # ========================================================

    def _require_lines_editable(
        self,
        document: SalesDocument,
    ) -> None:

        if document.document_status != "DRAFT":
            raise HTTPException(
                status_code=400,
                detail=(
                    "Document lines can only be changed "
                    "while the document is DRAFT."
                ),
            )


    # ========================================================
    # ISSUE DOCUMENT
    # QUOTATION: marks it ISSUED.
    # INVOICE: atomically deducts inventory stock then marks ISSUED.
    # ========================================================

    def issue(
        self,
        db: Session,
        *,
        document_id: int,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        document = self._get_or_404(
            db,
            document_id=document_id,
            business_id=business_id,
        )

        if document.document_status != "DRAFT":
            raise HTTPException(
                status_code=400,
                detail="Only DRAFT sales documents can be issued.",
            )

        lines = repository.list_lines(
            db,
            document_id=document.document_id,
        )

        if not lines:
            raise HTTPException(
                status_code=400,
                detail="Sales document must contain at least one line before issuing.",
            )

        if document.document_type == "INVOICE":
            required: dict[int, int] = {}

            for line in lines:
                if line.inventory_id is None:
                    continue

                quantity = Decimal(str(line.quantity))
                if quantity != quantity.to_integral_value():
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            "Inventory-backed invoice quantities must be whole numbers "
                            "because inventory.current_stock is stored as an integer."
                        ),
                    )

                required[line.inventory_id] = (
                    required.get(line.inventory_id, 0) + int(quantity)
                )

            locked_inventory: dict[int, Inventory] = {}
            for inventory_id, qty in required.items():
                inventory = db.scalar(
                    select(Inventory)
                    .where(
                        Inventory.inventory_id == inventory_id,
                        Inventory.business_id == business_id,
                    )
                    .with_for_update()
                )

                if inventory is None:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Inventory item {inventory_id} is not available for this business.",
                    )

                if int(inventory.current_stock or 0) < qty:
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"Insufficient stock for '{inventory.name}'. "
                            f"Required {qty}, available {inventory.current_stock}."
                        ),
                    )

                locked_inventory[inventory_id] = inventory

            for inventory_id, qty in required.items():
                inventory = locked_inventory[inventory_id]
                inventory.current_stock = int(inventory.current_stock or 0) - qty
                inventory.updated_by = business_user_id

                db.add(
                    StockMovement(
                        inventory_id=inventory.inventory_id,
                        movement_type="OUT",
                        source_type="SALE",
                        stock_amount=qty,
                        available_stock=inventory.current_stock,
                        unit_cost=None,
                        reference_type="SALES_DOCUMENT",
                        reference_id=document.document_id,
                        movement_date=document.document_date,
                        supplier_id=None,
                        remarks=f"Stock issued for invoice {document.document_number}.",
                        created_by=business_user_id,
                        updated_by=business_user_id,
                    )
                )

        business, invoice_settings = self._business_document_context(db, business_id)
        document.business_snapshot = business_snapshot(business)
        document.invoice_settings_snapshot = invoice_settings
        if document.document_type == "INVOICE" and document.due_date is None:
            document.due_date = (document.issued_date or date.today()) + timedelta(days=int(invoice_settings.get("default_due_days", 7) or 7))
        if not document.payment_terms:
            document.payment_terms = invoice_settings.get("default_payment_terms")
        document.document_status = "ISSUED"
        document.issued_date = document.issued_date or date.today()
        document.updated_by = business_user_id

        accounting_journal_id = None
        if document.document_type == "INVOICE":
            settings = accounting_service.ensure_defaults(db, business_id=business_id, business_user_id=business_user_id)
            revenue_amount = self._money(Decimal(str(document.gross_amount)) - Decimal(str(document.tax_amount)))
            tax_amount = self._money(document.tax_amount)
            inventory_cogs = self._money(sum((Decimal(str(line.cost_amount or 0)) for line in lines if line.inventory_id is not None), Decimal("0")))
            journal_lines = []
            gross_amount = self._money(document.gross_amount)
            if gross_amount > 0:
                journal_lines.append({"account_id": settings.accounts_receivable_account_id, "debit_amount": gross_amount, "credit_amount": 0, "description": f"Invoice receivable {document.document_number}"})
            if revenue_amount > 0:
                journal_lines.append({"account_id": settings.sales_revenue_account_id, "debit_amount": 0, "credit_amount": revenue_amount, "description": "Sales revenue"})
            if tax_amount > 0:
                journal_lines.append({"account_id": settings.tax_payable_account_id, "debit_amount": 0, "credit_amount": tax_amount, "description": "Sales tax payable"})
            if inventory_cogs > 0:
                journal_lines.append({"account_id": settings.cogs_account_id, "debit_amount": inventory_cogs, "credit_amount": 0, "description": "Cost of goods sold"})
                journal_lines.append({"account_id": settings.inventory_account_id, "debit_amount": 0, "credit_amount": inventory_cogs, "description": "Inventory issued"})
            if journal_lines:
                _, accounting_journal = accounting_service.generate_event(
                    db, business_id=business_id, business_user_id=business_user_id,
                    source_type="SALES_DOCUMENT", source_id=document.document_id, event_type="INVOICE_ISSUED",
                    entry_date=document.issued_date, description=f"Invoice issued: {document.document_number}",
                    lines=journal_lines, metadata={"document_number": document.document_number, "gross_amount": float(gross_amount), "cogs": float(inventory_cogs)},
                )
                accounting_journal_id = accounting_journal.journal_id

        sales_activity_service.write(
            db,
            business_user_id=business_user_id,
            document=document,
            action_type="SALES_DOCUMENT_ISSUE",
            description=f"{document.document_type.title()} issued.",
            new_value={"status": "ISSUED", "accounting_journal_id": accounting_journal_id},
            ip_address=ip_address,
            device_info=device_info,
        )

        db.commit()
        db.refresh(document)

        return APIResponse(
            success=True,
            message=(f"{document.document_type.title()} issued successfully." + (" Accounting draft is awaiting confirmation." if accounting_journal_id else "")),
            data=self._document_read(db, document),
            error=None,
        )


    # ========================================================
    # RECORD INVOICE PAYMENT
    # ========================================================

    def record_payment(
        self,
        db: Session,
        *,
        document_id: int,
        payload: SalesPaymentRequest,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        document = self._get_or_404(
            db,
            document_id=document_id,
            business_id=business_id,
        )

        if document.document_type != "INVOICE":
            raise HTTPException(status_code=400, detail="Payments can only be recorded against invoices.")

        if document.document_status not in {"ISSUED", "PARTIALLY_PAID"}:
            raise HTTPException(
                status_code=400,
                detail="Only ISSUED or PARTIALLY_PAID invoices can receive payments.",
            )

        amount = self._money(payload.amount)
        remaining = self._money(document.remaining_amount)
        if amount > remaining:
            raise HTTPException(
                status_code=400,
                detail=f"Payment exceeds the remaining invoice amount ({remaining}).",
            )

        transaction = transaction_service.create_entity(
            db,
            business_id=business_id,
            business_user_id=business_user_id,
            transaction_type="SALE_PAYMENT",
            transaction_date=payload.payment_date,
            transaction_method=payload.transaction_method,
            transaction_amount=amount,
            transaction_purpose=f"Payment for {document.document_number}",
            reference_type="SALES_DOCUMENT",
            reference_id=document.document_id,
            description=(
                ((f"REF:{payload.reference_number}\n" if payload.reference_number else "") + (payload.notes or "")) or None
            ),
        )

        document.paid_amount = self._money(Decimal(str(document.paid_amount)) + amount)
        document.updated_by = business_user_id
        self._recalculate(db, document=document)

        document.document_status = (
            "PAID"
            if self._money(document.remaining_amount) == Decimal("0.00")
            else "PARTIALLY_PAID"
        )

        settings = accounting_service.ensure_defaults(db, business_id=business_id, business_user_id=business_user_id)
        debit_account = accounting_service.account_for_method(settings, payload.transaction_method)
        _, payment_journal = accounting_service.generate_event(
            db, business_id=business_id, business_user_id=business_user_id,
            source_type="FINANCIAL_TRANSACTION", source_id=transaction.transaction_id, event_type="INVOICE_PAYMENT",
            entry_date=payload.payment_date, description=f"Invoice payment: {document.document_number}",
            lines=[
                {"account_id": debit_account, "debit_amount": amount, "credit_amount": 0, "description": f"Payment received via {payload.transaction_method}"},
                {"account_id": settings.accounts_receivable_account_id, "debit_amount": 0, "credit_amount": amount, "description": f"Reduce receivable {document.document_number}"},
            ], metadata={"document_id": document.document_id, "transaction_id": transaction.transaction_id},
        )

        sales_activity_service.write(
            db,
            business_user_id=business_user_id,
            document=document,
            action_type="SALES_PAYMENT",
            description="Invoice payment recorded.",
            new_value={
                "payment_amount": float(amount),
                "transaction_id": transaction.transaction_id,
                "status": document.document_status,
                "remaining_amount": float(document.remaining_amount),
                "accounting_journal_id": payment_journal.journal_id,
            },
            ip_address=ip_address,
            device_info=device_info,
        )

        db.commit()
        db.refresh(document)

        return APIResponse(
            success=True,
            message="Invoice payment recorded. Accounting draft is awaiting confirmation.",
            data=self._document_read(db, document),
            error=None,
        )


    # ========================================================
    # CANCEL DOCUMENT
    # ========================================================

    def cancel(
        self,
        db: Session,
        *,
        document_id: int,
        payload: SalesCancelRequest,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        document = self._get_or_404(
            db,
            document_id=document_id,
            business_id=business_id,
        )

        if document.document_status in {"CANCELLED", "PAID"}:
            raise HTTPException(
                status_code=400,
                detail=f"A {document.document_status} document cannot be cancelled.",
            )

        if Decimal(str(document.paid_amount or 0)) > 0:
            raise HTTPException(
                status_code=400,
                detail=(
                    "This invoice has payments. Reverse/refund the related financial "
                    "transactions before cancellation."
                ),
            )

        if document.document_type == "INVOICE" and document.document_status == "ISSUED":
            lines = repository.list_lines(db, document_id=document.document_id)
            restore: dict[int, int] = {}
            for line in lines:
                if line.inventory_id is None:
                    continue
                quantity = Decimal(str(line.quantity))
                if quantity != quantity.to_integral_value():
                    raise HTTPException(
                        status_code=400,
                        detail="Cannot safely restore a non-integer inventory quantity.",
                    )
                restore[line.inventory_id] = restore.get(line.inventory_id, 0) + int(quantity)

            for inventory_id, qty in restore.items():
                inventory = db.scalar(
                    select(Inventory)
                    .where(
                        Inventory.inventory_id == inventory_id,
                        Inventory.business_id == business_id,
                    )
                    .with_for_update()
                )
                if inventory is None:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Inventory item {inventory_id} no longer exists; cancellation cannot restore stock safely.",
                    )

                inventory.current_stock = int(inventory.current_stock or 0) + qty
                inventory.updated_by = business_user_id

                db.add(
                    StockMovement(
                        inventory_id=inventory.inventory_id,
                        movement_type="IN",
                        source_type="CANCELLATION",
                        stock_amount=qty,
                        available_stock=inventory.current_stock,
                        unit_cost=None,
                        selling_price=(((inventory.price or {}).get("current") or {}).get("selling_price")),
                        reference_type="SALES_DOCUMENT",
                        reference_id=document.document_id,
                        movement_date=date.today(),
                        supplier_id=None,
                        remarks=f"Stock restored after cancelling {document.document_number}.",
                        created_by=business_user_id,
                        updated_by=business_user_id,
                    )
                )

        old_status = document.document_status
        document.document_status = "CANCELLED"
        document.updated_by = business_user_id

        cancellation_accounting = None
        if document.document_type == "INVOICE" and old_status == "ISSUED":
            cancellation_accounting = accounting_service.reverse_source_event(
                db, business_id=business_id, business_user_id=business_user_id,
                source_type="SALES_DOCUMENT", source_id=document.document_id,
                original_event_type="INVOICE_ISSUED", reversal_event_type="INVOICE_CANCELLED_REVERSAL",
                entry_date=date.today(), reason=f"Cancellation of invoice {document.document_number}: {payload.reason}",
            )

        sales_activity_service.write(
            db,
            business_user_id=business_user_id,
            document=document,
            action_type="SALES_DOCUMENT_CANCEL",
            description="Sales document cancelled.",
            old_value={"status": old_status},
            new_value={"status": "CANCELLED", "reason": payload.reason, "accounting_journal_id": getattr(cancellation_accounting, "journal_id", None)},
            ip_address=ip_address,
            device_info=device_info,
        )

        db.commit()
        db.refresh(document)

        return APIResponse(
            success=True,
            message="Sales document cancelled successfully. Related accounting was rejected or a reversal draft was generated.",
            data=self._document_read(db, document),
            error=None,
        )


service = SalesDocumentService()
