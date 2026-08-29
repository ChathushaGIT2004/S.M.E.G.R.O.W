from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.inventory import Inventory
from app.models.item import SalesDocumentLine
from app.models.sales_document import SalesDocument
from app.models.financial_transaction import FinancialTransaction


class SalesDocumentRepository:

    # ========================================================
    # DOCUMENT
    # ========================================================

    def create_document(
        self,
        db: Session,
        entity: SalesDocument,
    ) -> SalesDocument:
        db.add(entity)
        db.flush()

        return entity


    def get_document_for_business(
        self,
        db: Session,
        *,
        document_id: int,
        business_id: int,
    ) -> SalesDocument | None:
        return db.scalar(
            select(SalesDocument)
            .where(
                SalesDocument.document_id
                    == document_id,

                SalesDocument.business_id
                    == business_id,
            )
        )


    def list_by_business(
        self,
        db: Session,
        *,
        business_id: int,
        skip: int = 0,
        limit: int = 100,
        document_type: str | None = None,
        document_status: str | None = None,
        customer_id: int | None = None,
    ) -> list[SalesDocument]:

        statement = (
            select(SalesDocument)
            .where(
                SalesDocument.business_id
                    == business_id
            )
        )

        if document_type:
            statement = statement.where(
                SalesDocument.document_type
                    == document_type.upper()
            )

        if document_status:
            statement = statement.where(
                SalesDocument.document_status
                    == document_status.upper()
            )

        if customer_id is not None:
            statement = statement.where(
                SalesDocument.customer_id
                    == customer_id
            )

        statement = (
            statement
            .order_by(
                SalesDocument.document_id.desc()
            )
            .offset(skip)
            .limit(limit)
        )

        return list(
            db.scalars(statement).all()
        )


    def count_by_business(
        self,
        db: Session,
        *,
        business_id: int,
        document_type: str | None = None,
        document_status: str | None = None,
        customer_id: int | None = None,
    ) -> int:

        statement = (
            select(func.count())
            .select_from(SalesDocument)
            .where(
                SalesDocument.business_id
                    == business_id
            )
        )

        if document_type:
            statement = statement.where(
                SalesDocument.document_type
                    == document_type.upper()
            )

        if document_status:
            statement = statement.where(
                SalesDocument.document_status
                    == document_status.upper()
            )

        if customer_id is not None:
            statement = statement.where(
                SalesDocument.customer_id
                    == customer_id
            )

        return int(
            db.scalar(statement)
            or 0
        )


    def delete_document(
        self,
        db: Session,
        entity: SalesDocument,
    ) -> None:
        db.delete(entity)
        db.flush()


    # ========================================================
    # LINES
    # ========================================================

    def create_line(
        self,
        db: Session,
        entity: SalesDocumentLine,
    ) -> SalesDocumentLine:
        db.add(entity)
        db.flush()

        return entity


    def list_lines(
        self,
        db: Session,
        *,
        document_id: int,
    ) -> list[SalesDocumentLine]:
        return list(
            db.scalars(
                select(SalesDocumentLine)
                .where(
                    SalesDocumentLine.document_id
                        == document_id
                )
                .order_by(
                    SalesDocumentLine.line_id
                )
            ).all()
        )


    def get_line_for_document(
        self,
        db: Session,
        *,
        line_id: int,
        document_id: int,
    ) -> SalesDocumentLine | None:
        return db.scalar(
            select(SalesDocumentLine)
            .where(
                SalesDocumentLine.line_id
                    == line_id,

                SalesDocumentLine.document_id
                    == document_id,
            )
        )


    def delete_line(
        self,
        db: Session,
        entity: SalesDocumentLine,
    ) -> None:
        db.delete(entity)
        db.flush()


    # ========================================================
    # INVENTORY
    # ========================================================

    def get_inventory_for_business(
        self,
        db: Session,
        *,
        inventory_id: int,
        business_id: int,
    ) -> Inventory | None:
        return db.scalar(
            select(Inventory)
            .where(
                Inventory.inventory_id
                    == inventory_id,

                Inventory.business_id
                    == business_id,
            )
        )


    # ========================================================
    # CUSTOMER
    # ========================================================

    def get_customer_for_business(
        self,
        db: Session,
        *,
        customer_id: int,
        business_id: int,
    ) -> Customer | None:
        return db.scalar(
            select(Customer).where(
                Customer.customer_id == customer_id,
                Customer.business_id == business_id,
                Customer.status == "ACTIVE",
            )
        )


    def list_payments(self, db: Session, *, business_id: int, document_id: int) -> list[FinancialTransaction]:
        return list(db.scalars(
            select(FinancialTransaction)
            .where(
                FinancialTransaction.business_id == business_id,
                FinancialTransaction.reference_type == "SALES_DOCUMENT",
                FinancialTransaction.reference_id == document_id,
                FinancialTransaction.transaction_type == "SALE_PAYMENT",
            )
            .order_by(FinancialTransaction.transaction_date, FinancialTransaction.transaction_id)
        ).all())


repository = SalesDocumentRepository()
