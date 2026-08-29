from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
import json
import zipfile

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.accounting import GeneralLedger, JournalEntry, JournalLine
from app.models.activity_log import ActivityLog
from app.models.business import Business
from app.models.asset import Asset
from app.models.customer import Customer, CustomerInteraction, CustomerSegment, CustomerSegmentMember
from app.models.expense import Expense
from app.models.financial_transaction import FinancialTransaction
from app.models.inventory import Inventory
from app.models.item import SalesDocumentLine
from app.models.loan import Loan
from app.models.notification import Notification
from app.models.payroll import Payroll
from app.models.reporting import ReportTemplate
from app.models.purchase_order import SupplierPurchaseOrder, SupplierPurchaseOrderLine
from app.models.ai_insight import AIInsight
from app.models.ai_model_run import AIModelRun
from app.models.sales_document import SalesDocument
from app.models.stock_movement import StockMovement
from app.models.supplier import Supplier
from app.models.tax import TaxCalculation, TaxPaymentRecord


ROOT = Path(__file__).resolve().parents[5]
BACKUP_ROOT = ROOT / "storage" / "backups"


class BusinessBackupService:
    DIRECT_MODELS = [
        Customer, CustomerInteraction, CustomerSegment, CustomerSegmentMember,
        Supplier, Inventory, SalesDocument, Expense,
        FinancialTransaction, Asset, Loan,
        TaxPaymentRecord, TaxCalculation,
        GeneralLedger, JournalEntry,
        Notification, Payroll, SupplierPurchaseOrder, AIInsight, AIModelRun, ReportTemplate, ActivityLog,
    ]

    @staticmethod
    def _value(v):
        if isinstance(v, (date, datetime)):
            return {"__type__": "datetime" if isinstance(v, datetime) else "date", "value": v.isoformat()}
        if isinstance(v, Decimal):
            return {"__type__": "decimal", "value": str(v)}
        return v

    @staticmethod
    def _restore_value(v):
        if not isinstance(v, dict) or "__type__" not in v:
            return v
        if v["__type__"] == "date": return date.fromisoformat(v["value"])
        if v["__type__"] == "datetime": return datetime.fromisoformat(v["value"])
        if v["__type__"] == "decimal": return Decimal(v["value"])
        return v

    def _row(self, obj):
        return {c.name: self._value(getattr(obj, c.name)) for c in obj.__table__.columns}

    def _rows(self, db: Session, model, business_id: int):
        return [self._row(x) for x in db.scalars(select(model).where(model.business_id == business_id)).all()]

    def create(self, db: Session, *, business_id: int):
        BACKUP_ROOT.mkdir(parents=True, exist_ok=True)
        business = db.get(Business, business_id)
        payload = {
            "format": "SMEGROW_BUSINESS_BACKUP_V2",
            "business_id": business_id,
            "created_at": datetime.utcnow().isoformat(),
            "business_config": {
                "branding": self._value(business.branding) if business else None,
                "invoice_settings": self._value(business.invoice_settings) if business else None,
                "bank_details": self._value(business.bank_details) if business else None,
                "opening_financial_profile": self._value(business.opening_financial_profile) if business else None,
                "accounting_config": self._value(business.accounting_config) if business else None,
                "tax_profile": self._value(business.tax_profile) if business else None,
            },
            "tables": {},
        }
        for model in self.DIRECT_MODELS:
            payload["tables"][model.__tablename__] = self._rows(db, model, business_id)

        inventory_ids = [r["inventory_id"] for r in payload["tables"].get("inventories", [])]
        payload["tables"][StockMovement.__tablename__] = [
            self._row(x) for x in db.scalars(select(StockMovement).where(StockMovement.inventory_id.in_(inventory_ids))).all()
        ] if inventory_ids else []

        po_ids = [r["purchase_order_id"] for r in payload["tables"].get("supplier_purchase_orders", [])]
        payload["tables"][SupplierPurchaseOrderLine.__tablename__] = [
            self._row(x) for x in db.scalars(
                select(SupplierPurchaseOrderLine).where(
                    SupplierPurchaseOrderLine.purchase_order_id.in_(po_ids)
                )
            ).all()
        ] if po_ids else []

        doc_ids = [r["document_id"] for r in payload["tables"].get("sales_documents", [])]
        payload["tables"][SalesDocumentLine.__tablename__] = [
            self._row(x) for x in db.scalars(select(SalesDocumentLine).where(SalesDocumentLine.document_id.in_(doc_ids))).all()
        ] if doc_ids else []
        journal_ids = [r["journal_id"] for r in payload["tables"].get("journal_entries", [])]
        payload["tables"][JournalLine.__tablename__] = [
            self._row(x) for x in db.scalars(select(JournalLine).where(JournalLine.journal_id.in_(journal_ids))).all()
        ] if journal_ids else []

        stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"business_{business_id}_{stamp}.smegrow.zip"
        path = BACKUP_ROOT / filename
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("backup.json", json.dumps(payload, ensure_ascii=False, indent=2))
        return {"filename": filename, "created_at": payload["created_at"], "tables": {k: len(v) for k, v in payload["tables"].items()}}

    def list(self, *, business_id: int):
        BACKUP_ROOT.mkdir(parents=True, exist_ok=True)
        prefix = f"business_{business_id}_"
        items = []
        for p in sorted(BACKUP_ROOT.glob(prefix + "*.smegrow.zip"), reverse=True):
            items.append({"filename": p.name, "size_bytes": p.stat().st_size, "modified_at": datetime.fromtimestamp(p.stat().st_mtime).isoformat()})
        return items

    def path(self, *, business_id: int, filename: str):
        if Path(filename).name != filename or not filename.startswith(f"business_{business_id}_"):
            raise HTTPException(status_code=400, detail="Invalid backup filename.")
        path = BACKUP_ROOT / filename
        if not path.exists():
            raise HTTPException(status_code=404, detail="Backup not found.")
        return path

    def restore(self, db: Session, *, business_id: int, filename: str, confirm: bool):
        if not confirm:
            raise HTTPException(status_code=400, detail="Set confirm=true to restore a backup.")
        path = self.path(business_id=business_id, filename=filename)
        with zipfile.ZipFile(path, "r") as zf:
            payload = json.loads(zf.read("backup.json").decode("utf-8"))
        if payload.get("business_id") != business_id or payload.get("format") not in {"SMEGROW_BUSINESS_BACKUP_V1", "SMEGROW_BUSINESS_BACKUP_V2"}:
            raise HTTPException(status_code=400, detail="Backup does not belong to the active business or uses an unsupported format.")

        model_by_table = {
            m.__tablename__: m
            for m in self.DIRECT_MODELS + [
                StockMovement, SalesDocumentLine, JournalLine,
                SupplierPurchaseOrderLine,
            ]
        }
        order = [
            "customers", "customer_segments", "customer_segment_members", "customer_interactions",
            "suppliers", "inventories", "supplier_purchase_orders",
            "supplier_purchase_order_lines", "stock_movements", "financial_transactions",
            "sales_documents", "sales_document_lines", "expenses", "payrolls", "assets",
            "loans", "tax_payment_records",
            "tax_calculations", "general_ledgers", "journal_entries",
            "journal_lines", "ai_insights", "ai_model_runs", "report_templates", "notifications",
        ]
        restored = {}
        try:
            for table in order:
                model = model_by_table.get(table)
                if not model:
                    continue
                rows = payload["tables"].get(table, [])
                count = 0
                for raw in rows:
                    values = {k: self._restore_value(v) for k, v in raw.items()}
                    if "business_id" in values and values["business_id"] != business_id:
                        continue
                    db.merge(model(**values))
                    count += 1
                restored[table] = count

            # Restore consolidated per-business configuration introduced by the
            # optimized schema. V1 backups simply omit this block.
            config = payload.get("business_config") or {}
            business = db.get(Business, business_id)
            if business and config:
                for field in ("branding", "invoice_settings", "bank_details", "opening_financial_profile", "accounting_config", "tax_profile"):
                    if field in config:
                        setattr(business, field, self._restore_value(config.get(field)))
                db.add(business)

            # Legacy backup compatibility: feedbacks used to be a separate table.
            # Capital contributions and loan payments already had mirrored financial
            # transactions in V1 backups, so those legacy rows are intentionally ignored.
            legacy_feedback = payload.get("tables", {}).get("feedbacks", [])
            if legacy_feedback:
                from app.models.customer import CustomerInteraction
                from app.models.sales_document import SalesDocument
                for raw in legacy_feedback:
                    document_id = raw.get("sales_document_id")
                    doc = db.get(SalesDocument, document_id) if document_id else None
                    if doc is None or doc.business_id != business_id:
                        continue
                    submitted = self._restore_value(raw.get("submitted_date"))
                    at = datetime.combine(submitted, datetime.min.time()) if isinstance(submitted, date) and not isinstance(submitted, datetime) else submitted
                    db.add(CustomerInteraction(
                        business_id=business_id,
                        customer_id=doc.customer_id,
                        interaction_type="FEEDBACK",
                        subject="Restored customer feedback",
                        notes=raw.get("comment"),
                        sales_document_id=document_id,
                        interaction_at=at or datetime.utcnow(),
                        interaction_data={
                            "rating": raw.get("rating"),
                            "comment": raw.get("comment"),
                            "submitted_date": submitted.isoformat() if hasattr(submitted, "isoformat") else str(submitted or ""),
                            "legacy_feedback_id": raw.get("feedback_id"),
                        },
                    ))
                restored["legacy_feedbacks_to_customer_interactions"] = len(legacy_feedback)
            db.commit()
        except Exception as exc:
            db.rollback()
            raise HTTPException(status_code=400, detail=f"Backup restore failed: {exc}") from exc
        return {"filename": filename, "restored": restored}


service = BusinessBackupService()
