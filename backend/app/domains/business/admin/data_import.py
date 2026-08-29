from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from difflib import SequenceMatcher
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import HTTPException, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.base import Base
import app.models  # noqa: F401 - load all SQLAlchemy tables into Base.metadata

from app.core.api_response import APIResponse
from app.models.business import Business
from app.models.business_user import BusinessUser
from app.models.customer import Customer
from app.models.expense import Expense
from app.models.inventory import Inventory
from app.models.item import SalesDocumentLine
from app.models.sales_document import SalesDocument
from app.models.supplier import Supplier
from app.domains.business.businesses.branding import business_snapshot, merged_invoice_settings
from app.core.activity import write_activity


MONEY = Decimal("0.01")
QTY = Decimal("0.001")
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_ROWS = 25_000
PREVIEW_ROWS = 12


def _f(label: str, aliases: list[str], *, required: bool = False, kind: str = "text") -> dict[str, Any]:
    return {"label": label, "aliases": aliases, "required": required, "kind": kind}


IMPORT_DEFINITIONS: dict[str, dict[str, Any]] = {
    "CUSTOMERS": {
        "label": "Customers",
        "description": "Import an existing customer list.",
        "fields": {
            "customer_name": _f("Customer name", ["customer", "customer name", "name", "cus name", "client", "client name"], required=True),
            "contact_number": _f("Phone", ["phone", "phone no", "phone number", "contact", "contact no", "mobile", "telephone"]),
            "email": _f("Email", ["email", "email address", "customer email"]),
            "address": _f("Address", ["address", "customer address", "location"]),
            "status": _f("Status", ["status", "customer status"]),
        },
    },
    "SUPPLIERS": {
        "label": "Suppliers",
        "description": "Import supplier and contact information.",
        "fields": {
            "supplier_name": _f("Supplier name", ["supplier", "supplier name", "name", "vendor", "vendor name"], required=True),
            "category": _f("Category", ["category", "supplier category", "type"]),
            "contact_person": _f("Contact person", ["contact person", "contact name", "representative"]),
            "contact_number": _f("Phone", ["phone", "phone no", "phone number", "contact", "contact no", "mobile", "telephone"]),
            "email": _f("Email", ["email", "email address", "supplier email"]),
            "address": _f("Address", ["address", "supplier address", "location"]),
            "status": _f("Status", ["status", "supplier status"]),
        },
    },
    "INVENTORY": {
        "label": "Products & Inventory",
        "description": "Import products and current stock without changing historical stock movements.",
        "fields": {
            "name": _f("Product name", ["product", "product name", "item", "item name", "name"], required=True),
            "inventory_type": _f("Inventory type", ["inventory type", "type", "item type", "product type"]),
            "serial_number": _f("SKU / serial", ["sku", "serial", "serial number", "item code", "product code", "code"]),
            "description": _f("Description", ["description", "product description", "details"]),
            "current_stock": _f("Current stock", ["current stock", "stock", "quantity", "qty", "on hand", "stock quantity"], kind="number"),
            "reorder_level": _f("Reorder level", ["reorder level", "reorder", "minimum stock", "min stock", "reorder point"], kind="number"),
            "selling_price": _f("Selling price", ["selling price", "sale price", "retail price", "price", "unit price"], kind="money"),
            "wholesale_price": _f("Wholesale price", ["wholesale price", "wholesale", "trade price"], kind="money"),
            "cost_price": _f("Cost price", ["cost price", "cost", "purchase price", "unit cost"], kind="money"),
            "currency": _f("Currency", ["currency", "currency code"]),
            "status": _f("Status", ["status", "product status", "inventory status"]),
        },
    },
    "EXPENSES": {
        "label": "Expenses",
        "description": "Import historical expense records. Confirmation marks imported rows as approved operational records; accounting is not auto-posted.",
        "fields": {
            "expense_date": _f("Expense date", ["expense date", "date", "transaction date", "paid date"], required=True, kind="date"),
            "expense_type": _f("Expense category", ["expense type", "expense category", "category", "type"]),
            "expense_amount": _f("Amount", ["amount", "expense amount", "total", "value", "cost"], required=True, kind="money"),
            "expense_description": _f("Description", ["description", "expense description", "details", "note", "notes", "purpose"]),
        },
    },
    "SALES": {
        "label": "Sales History",
        "description": "Import historical invoice/sale rows for analytics. Imported historical sales do not reduce current stock or auto-post accounting entries.",
        "fields": {
            "document_number": _f("Invoice / sale number", ["invoice no", "invoice number", "invoice", "sale id", "sale no", "receipt no", "document number", "reference"]),
            "document_date": _f("Sale date", ["sale date", "invoice date", "date", "transaction date"], required=True, kind="date"),
            "customer_name": _f("Customer name", ["customer", "customer name", "client", "client name"]),
            "customer_email": _f("Customer email", ["customer email", "email", "client email"]),
            "customer_phone": _f("Customer phone", ["customer phone", "phone", "mobile", "contact no", "contact number"]),
            "customer_address": _f("Customer address", ["customer address", "address", "client address"]),
            "item_name": _f("Item / product", ["item", "item name", "product", "product name", "description"], required=True),
            "item_code": _f("Item code", ["item code", "product code", "code", "sku"]),
            "inventory_sku": _f("Inventory SKU", ["inventory sku", "sku", "serial number", "stock code"]),
            "quantity": _f("Quantity", ["quantity", "qty", "units", "units sold"], required=True, kind="number"),
            "unit_price": _f("Unit price", ["unit price", "price", "selling price", "rate"], required=True, kind="money"),
            "unit_cost": _f("Unit cost", ["unit cost", "cost", "cost price"], kind="money"),
            "discount_amount": _f("Discount", ["discount", "discount amount"], kind="money"),
            "tax_amount": _f("Tax", ["tax", "tax amount", "vat", "vat amount"], kind="money"),
            "paid_amount": _f("Paid amount", ["paid", "paid amount", "amount paid", "payment"], kind="money"),
            "sale_channel": _f("Sales channel", ["channel", "sale channel", "sales channel", "method"]),
            "currency": _f("Currency", ["currency", "currency code"]),
            "status": _f("Status", ["status", "payment status", "invoice status"]),
            "notes": _f("Notes", ["notes", "note", "remarks", "comment"]),
        },
    },
}


class BusinessDataImportService:
    def require_owner(self, db: Session, *, business_id: int, actor_id: int) -> BusinessUser:
        actor = db.scalar(
            select(BusinessUser).where(
                BusinessUser.business_user_id == actor_id,
                BusinessUser.business_id == business_id,
            )
        )
        if actor is None or str(actor.status).upper() != "ACTIVE":
            raise HTTPException(status_code=403, detail="Active business membership required.")
        if str(actor.role).upper() != "OWNER":
            raise HTTPException(status_code=403, detail="Business owner access is required for data import.")
        return actor

    @staticmethod
    def _normalize(value: Any) -> str:
        text = str(value or "").strip().lower()
        text = re.sub(r"[^a-z0-9]+", " ", text)
        return " ".join(text.split())

    @staticmethod
    def _text(value: Any) -> str | None:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return None
        text = str(value).strip()
        return text if text and text.lower() not in {"nan", "none", "null"} else None

    @staticmethod
    def _money(value: Any, *, default: Decimal | None = None) -> Decimal | None:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return default
        if isinstance(value, Decimal):
            return value.quantize(MONEY, rounding=ROUND_HALF_UP)
        text = str(value).strip()
        if not text:
            return default
        text = re.sub(r"(?i)\b(lkr|rs\.?|rupees?)\b", "", text).replace(",", "").strip()
        try:
            return Decimal(text).quantize(MONEY, rounding=ROUND_HALF_UP)
        except (InvalidOperation, ValueError):
            raise ValueError(f"'{value}' is not a valid amount")

    @staticmethod
    def _qty(value: Any, *, default: Decimal | None = None) -> Decimal | None:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return default
        text = str(value).strip().replace(",", "")
        if not text:
            return default
        try:
            return Decimal(text).quantize(QTY, rounding=ROUND_HALF_UP)
        except (InvalidOperation, ValueError):
            raise ValueError(f"'{value}' is not a valid number")

    @staticmethod
    def _date(value: Any) -> date | None:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return None
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, (int, float)) and 20_000 <= float(value) <= 80_000:
            parsed = pd.to_datetime(float(value), unit="D", origin="1899-12-30", errors="coerce")
        else:
            text = str(value).strip()
            if re.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:\s|$)", text):
                parsed = pd.to_datetime(value, errors="coerce", yearfirst=True)
            else:
                parsed = pd.to_datetime(value, errors="coerce", dayfirst=True)
        if pd.isna(parsed):
            raise ValueError(f"'{value}' is not a valid date")
        return parsed.date()

    @staticmethod
    def _safe_json(value: Any) -> Any:
        if isinstance(value, Decimal):
            return float(value)
        if isinstance(value, (date, datetime)):
            return value.isoformat()
        if value is None:
            return None
        if isinstance(value, float) and pd.isna(value):
            return None
        return value

    def _read_file(self, file: UploadFile) -> tuple[pd.DataFrame, bytes, str]:
        raw = file.file.read()
        if not raw:
            raise HTTPException(status_code=400, detail="The uploaded file is empty.")
        if len(raw) > MAX_FILE_BYTES:
            raise HTTPException(status_code=413, detail="Import files are limited to 20 MB.")

        name = str(file.filename or "import.csv")
        suffix = Path(name).suffix.lower()
        try:
            if suffix == ".csv":
                try:
                    df = pd.read_csv(BytesIO(raw), sep=None, engine="python", encoding="utf-8-sig")
                except UnicodeDecodeError:
                    df = pd.read_csv(BytesIO(raw), sep=None, engine="python", encoding="latin-1")
            elif suffix == ".xlsx":
                df = pd.read_excel(BytesIO(raw), engine="openpyxl")
            else:
                raise HTTPException(status_code=400, detail="Version 1 supports CSV (.csv) and Excel (.xlsx) files only.")
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Could not read the spreadsheet: {exc}") from exc

        if df.empty:
            raise HTTPException(status_code=400, detail="The spreadsheet does not contain any data rows.")
        if len(df.index) > MAX_ROWS:
            raise HTTPException(status_code=400, detail=f"A single import can contain at most {MAX_ROWS:,} rows.")

        df.columns = [str(c).strip() for c in df.columns]
        df = df.where(pd.notnull(df), None)
        return df, raw, suffix

    def _definition(self, import_type: str) -> tuple[str, dict[str, Any]]:
        key = str(import_type or "").strip().upper()
        definition = IMPORT_DEFINITIONS.get(key)
        if definition is None:
            raise HTTPException(status_code=400, detail=f"Unsupported import type. Use one of: {', '.join(IMPORT_DEFINITIONS)}")
        return key, definition

    def _suggest_mapping(self, columns: list[str], definition: dict[str, Any]) -> dict[str, str | None]:
        normalized_columns = {column: self._normalize(column) for column in columns}
        used: set[str] = set()
        mapping: dict[str, str | None] = {}
        for target, meta in definition["fields"].items():
            candidates = [target.replace("_", " "), meta["label"], *meta.get("aliases", [])]
            candidate_norms = {self._normalize(x) for x in candidates if x}
            exact = next((column for column, norm in normalized_columns.items() if column not in used and norm in candidate_norms), None)
            if exact:
                mapping[target] = exact
                used.add(exact)
                continue
            best_column = None
            best_score = 0.0
            for column, norm in normalized_columns.items():
                if column in used or not norm:
                    continue
                score = max((SequenceMatcher(None, norm, alias).ratio() for alias in candidate_norms), default=0.0)
                if score > best_score:
                    best_score, best_column = score, column
            if best_column and best_score >= 0.84:
                mapping[target] = best_column
                used.add(best_column)
            else:
                mapping[target] = None
        return mapping

    def _parse_mapping(self, mapping_json: str | None, suggested: dict[str, str | None], columns: list[str], definition: dict[str, Any]) -> dict[str, str | None]:
        if not mapping_json:
            return suggested
        try:
            supplied = json.loads(mapping_json)
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail="mapping must be valid JSON.") from exc
        if not isinstance(supplied, dict):
            raise HTTPException(status_code=400, detail="mapping must be a JSON object.")
        allowed_targets = set(definition["fields"])
        unknown = set(supplied) - allowed_targets
        if unknown:
            raise HTTPException(status_code=400, detail=f"Unknown target fields in mapping: {', '.join(sorted(unknown))}")
        out = {target: None for target in allowed_targets}
        for target, source in supplied.items():
            if source in {None, "", "__IGNORE__"}:
                out[target] = None
            elif source not in columns:
                raise HTTPException(status_code=400, detail=f"Mapped source column '{source}' does not exist in the uploaded file.")
            else:
                out[target] = source
        return out

    def _mapped_row(self, raw: dict[str, Any], mapping: dict[str, str | None]) -> dict[str, Any]:
        return {target: raw.get(source) if source else None for target, source in mapping.items()}

    def _validate_row(self, import_type: str, row: dict[str, Any], row_number: int) -> tuple[dict[str, Any], list[str], list[str]]:
        errors: list[str] = []
        warnings: list[str] = []
        clean: dict[str, Any] = {}

        def capture(field: str, fn, *, default=None):
            try:
                value = fn(row.get(field))
            except ValueError as exc:
                errors.append(f"{field}: {exc}")
                value = default
            clean[field] = value
            return value

        if import_type == "CUSTOMERS":
            name = capture("customer_name", self._text)
            if not name:
                errors.append("customer_name is required")
            for field in ["contact_number", "email", "address", "status"]:
                clean[field] = self._text(row.get(field))
            clean["status"] = (clean["status"] or "ACTIVE").upper()

        elif import_type == "SUPPLIERS":
            name = capture("supplier_name", self._text)
            if not name:
                errors.append("supplier_name is required")
            for field in ["category", "contact_person", "contact_number", "email", "address", "status"]:
                clean[field] = self._text(row.get(field))
            clean["status"] = (clean["status"] or "ACTIVE").upper()

        elif import_type == "INVENTORY":
            name = capture("name", self._text)
            if not name:
                errors.append("name is required")
            for field in ["inventory_type", "serial_number", "description", "currency", "status"]:
                clean[field] = self._text(row.get(field))
            stock = capture("current_stock", lambda v: self._qty(v, default=Decimal("0")), default=Decimal("0"))
            reorder = capture("reorder_level", lambda v: self._qty(v, default=Decimal("0")), default=Decimal("0"))
            for field in ["selling_price", "wholesale_price", "cost_price"]:
                capture(field, lambda v: self._money(v, default=None))
            if stock is not None and stock < 0:
                errors.append("current_stock cannot be negative")
            if reorder is not None and reorder < 0:
                errors.append("reorder_level cannot be negative")
            if stock is not None and stock != stock.to_integral_value():
                errors.append("current_stock must be a whole number")
            if reorder is not None and reorder != reorder.to_integral_value():
                errors.append("reorder_level must be a whole number")
            if any(clean.get(x) is not None and clean[x] < 0 for x in ["selling_price", "wholesale_price", "cost_price"]):
                errors.append("prices cannot be negative")
            clean["inventory_type"] = (clean["inventory_type"] or "PRODUCT").upper()
            clean["currency"] = (clean["currency"] or "LKR").upper()
            clean["status"] = (clean["status"] or "ACTIVE").upper()

        elif import_type == "EXPENSES":
            capture("expense_date", self._date)
            amount = capture("expense_amount", lambda v: self._money(v, default=None))
            clean["expense_type"] = (self._text(row.get("expense_type")) or "UNCLASSIFIED").upper()
            clean["expense_description"] = self._text(row.get("expense_description"))
            if clean.get("expense_date") is None:
                errors.append("expense_date is required")
            if amount is None:
                errors.append("expense_amount is required")
            elif amount <= 0:
                errors.append("expense_amount must be greater than zero")
            if clean["expense_type"] == "UNCLASSIFIED":
                warnings.append("No expense category was provided; it will be imported as UNCLASSIFIED.")

        elif import_type == "SALES":
            for field in ["document_number", "customer_name", "customer_email", "customer_phone", "customer_address", "item_name", "item_code", "inventory_sku", "sale_channel", "currency", "status", "notes"]:
                clean[field] = self._text(row.get(field))
            capture("document_date", self._date)
            qty = capture("quantity", lambda v: self._qty(v, default=None))
            unit_price = capture("unit_price", lambda v: self._money(v, default=None))
            capture("unit_cost", lambda v: self._money(v, default=None))
            capture("discount_amount", lambda v: self._money(v, default=Decimal("0")), default=Decimal("0"))
            capture("tax_amount", lambda v: self._money(v, default=Decimal("0")), default=Decimal("0"))
            capture("paid_amount", lambda v: self._money(v, default=Decimal("0")), default=Decimal("0"))
            if clean.get("document_date") is None:
                errors.append("document_date is required")
            if not clean.get("item_name"):
                errors.append("item_name is required")
            if qty is None:
                errors.append("quantity is required")
            elif qty <= 0:
                errors.append("quantity must be greater than zero")
            if unit_price is None:
                errors.append("unit_price is required")
            elif unit_price < 0:
                errors.append("unit_price cannot be negative")
            if clean.get("discount_amount", Decimal("0")) < 0 or clean.get("tax_amount", Decimal("0")) < 0:
                errors.append("discount and tax cannot be negative")
            if clean.get("paid_amount", Decimal("0")) < 0:
                errors.append("paid_amount cannot be negative")
            clean["currency"] = (clean.get("currency") or "LKR").upper()
            if clean.get("status"):
                clean["status"] = clean["status"].upper().replace(" ", "_")
        else:
            errors.append("Unsupported import type")

        clean["_row_number"] = row_number
        return clean, errors, warnings

    def _analyze(self, df: pd.DataFrame, import_type: str, mapping: dict[str, str | None]) -> tuple[list[dict[str, Any]], dict[str, int]]:
        analyzed: list[dict[str, Any]] = []
        stats = {"ready": 0, "errors": 0, "warnings": 0}
        for idx, raw in enumerate(df.to_dict(orient="records"), start=2):
            mapped = self._mapped_row(raw, mapping)
            clean, errors, warnings = self._validate_row(import_type, mapped, idx)
            if errors:
                stats["errors"] += 1
            else:
                stats["ready"] += 1
            if warnings:
                stats["warnings"] += 1
            analyzed.append({"row_number": idx, "data": clean, "errors": errors, "warnings": warnings})
        return analyzed, stats

    def config(self) -> APIResponse:
        payload = []
        for key, definition in IMPORT_DEFINITIONS.items():
            payload.append({
                "type": key,
                "label": definition["label"],
                "description": definition["description"],
                "fields": [
                    {"key": field, "label": meta["label"], "required": bool(meta.get("required")), "kind": meta.get("kind", "text")}
                    for field, meta in definition["fields"].items()
                ],
            })
        return APIResponse(success=True, message="Business data import configuration retrieved.", data={"types": payload, "formats": [".csv", ".xlsx"], "max_rows": MAX_ROWS}, error=None)

    def preview(self, db: Session, *, file: UploadFile, import_type: str, business_id: int, actor_id: int, mapping_json: str | None = None) -> APIResponse:
        self.require_owner(db, business_id=business_id, actor_id=actor_id)
        key, definition = self._definition(import_type)
        df, raw, suffix = self._read_file(file)
        columns = list(df.columns)
        suggested = self._suggest_mapping(columns, definition)
        mapping = self._parse_mapping(mapping_json, suggested, columns, definition)
        missing_required = [field for field, meta in definition["fields"].items() if meta.get("required") and not mapping.get(field)]
        analyzed, stats = self._analyze(df, key, mapping)
        return APIResponse(
            success=True,
            message="Spreadsheet analyzed. Review the field mapping before importing.",
            data={
                "import_type": key,
                "file_name": file.filename,
                "file_format": suffix,
                "file_hash": hashlib.sha256(raw).hexdigest(),
                "total_rows": len(df.index),
                "source_columns": columns,
                "fields": [
                    {"key": field, "label": meta["label"], "required": bool(meta.get("required")), "kind": meta.get("kind", "text")}
                    for field, meta in definition["fields"].items()
                ],
                "suggested_mapping": mapping,
                "missing_required_mapping": missing_required,
                "stats": stats,
                "preview_rows": [
                    {
                        "row_number": item["row_number"],
                        "status": "ERROR" if item["errors"] else ("WARNING" if item["warnings"] else "READY"),
                        "errors": item["errors"],
                        "warnings": item["warnings"],
                        "data": {k: self._safe_json(v) for k, v in item["data"].items() if not k.startswith("_")},
                    }
                    for item in analyzed[:PREVIEW_ROWS]
                ],
                "notes": self._type_notes(key),
            },
            error=None,
        )

    @staticmethod
    def _type_notes(import_type: str) -> list[str]:
        if import_type == "SALES":
            return [
                "Rows with the same invoice/sale number are grouped into one imported invoice.",
                "Historical sales do not reduce current inventory stock.",
                "Historical sales do not auto-post accounting entries in Version 1.",
            ]
        if import_type == "EXPENSES":
            return [
                "The final Import button is treated as the owner's bulk confirmation of these historical expense records.",
                "Historical imported expenses do not auto-post accounting entries in Version 1.",
            ]
        if import_type == "INVENTORY":
            return ["Existing products with the same SKU, or the same normalized name when no SKU exists, are skipped rather than overwritten."]
        return ["Existing matching records are skipped to reduce accidental duplicates."]

    def confirm(
        self,
        db: Session,
        *,
        file: UploadFile,
        import_type: str,
        mapping_json: str,
        business_id: int,
        actor_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:
        self.require_owner(db, business_id=business_id, actor_id=actor_id)
        key, definition = self._definition(import_type)
        df, raw, suffix = self._read_file(file)
        columns = list(df.columns)
        suggested = self._suggest_mapping(columns, definition)
        mapping = self._parse_mapping(mapping_json, suggested, columns, definition)
        missing_required = [field for field, meta in definition["fields"].items() if meta.get("required") and not mapping.get(field)]
        if missing_required:
            raise HTTPException(status_code=400, detail=f"Required fields are not mapped: {', '.join(missing_required)}")
        analyzed, stats = self._analyze(df, key, mapping)
        valid = [item["data"] for item in analyzed if not item["errors"]]
        invalid = [item for item in analyzed if item["errors"]]
        if not valid:
            raise HTTPException(status_code=400, detail="No valid rows are available to import. Review the field mapping and row errors first.")

        file_hash = hashlib.sha256(raw).hexdigest()
        try:
            result = {
                "CUSTOMERS": self._import_customers,
                "SUPPLIERS": self._import_suppliers,
                "INVENTORY": self._import_inventory,
                "EXPENSES": self._import_expenses,
                "SALES": self._import_sales,
            }[key](db, rows=valid, business_id=business_id, actor_id=actor_id, file_hash=file_hash)

            result["invalid_rows"] = len(invalid)
            result["invalid_preview"] = [
                {"row_number": item["row_number"], "errors": item["errors"]}
                for item in invalid[:20]
            ]
            result["file_name"] = file.filename
            result["file_hash"] = file_hash
            result["import_type"] = key
            result["total_rows"] = len(df.index)
            result["notes"] = self._type_notes(key)

            write_activity(
                db,
                business_id=business_id,
                business_user_id=actor_id,
                module_type="BUSINESS_ADMIN",
                action_type="BUSINESS_DATA_IMPORT",
                description=f"{definition['label']} imported from {file.filename or suffix}.",
                entity_type="DATA_IMPORT",
                new_value={
                    "import_type": key,
                    "file_name": file.filename,
                    "file_hash": file_hash,
                    "total_rows": len(df.index),
                    "imported": result.get("imported", 0),
                    "skipped_duplicates": result.get("skipped_duplicates", 0),
                    "invalid_rows": len(invalid),
                },
                ip_address=ip_address,
                device_info=device_info,
            )
            db.commit()
            return APIResponse(success=True, message=f"{definition['label']} import completed.", data=result, error=None)
        except HTTPException:
            db.rollback()
            raise
        except Exception as exc:
            db.rollback()
            raise HTTPException(status_code=400, detail=f"Import failed and no rows were committed: {exc}") from exc

    def _import_customers(self, db: Session, *, rows: list[dict[str, Any]], business_id: int, actor_id: int, file_hash: str) -> dict[str, Any]:
        existing = list(db.scalars(select(Customer).where(Customer.business_id == business_id)).all())
        email_keys = {self._normalize(x.email) for x in existing if x.email}
        phone_keys = {self._normalize(x.contact_number) for x in existing if x.contact_number}
        name_keys = {self._normalize(x.customer_name) for x in existing if x.customer_name}
        imported = skipped = 0
        for row in rows:
            email, phone, name = self._normalize(row.get("email")), self._normalize(row.get("contact_number")), self._normalize(row.get("customer_name"))
            duplicate = (email and email in email_keys) or (phone and phone in phone_keys) or (not email and not phone and name in name_keys)
            if duplicate:
                skipped += 1
                continue
            entity = Customer(
                business_id=business_id,
                customer_name=row["customer_name"],
                contact_number=row.get("contact_number"),
                address=row.get("address"),
                email=row.get("email"),
                status=row.get("status") or "ACTIVE",
                created_by=actor_id,
                updated_by=actor_id,
            )
            db.add(entity)
            imported += 1
            if email: email_keys.add(email)
            if phone: phone_keys.add(phone)
            if name: name_keys.add(name)
        db.flush()
        return {"imported": imported, "skipped_duplicates": skipped, "created_customers": imported}

    def _import_suppliers(self, db: Session, *, rows: list[dict[str, Any]], business_id: int, actor_id: int, file_hash: str) -> dict[str, Any]:
        existing = list(db.scalars(select(Supplier).where(Supplier.business_id == business_id)).all())
        email_keys = {self._normalize(x.email) for x in existing if x.email}
        phone_keys = {self._normalize(x.contact_number) for x in existing if x.contact_number}
        name_keys = {self._normalize(x.supplier_name) for x in existing if x.supplier_name}
        imported = skipped = 0
        for row in rows:
            email, phone, name = self._normalize(row.get("email")), self._normalize(row.get("contact_number")), self._normalize(row.get("supplier_name"))
            duplicate = (email and email in email_keys) or (phone and phone in phone_keys) or (not email and not phone and name in name_keys)
            if duplicate:
                skipped += 1
                continue
            db.add(Supplier(
                business_id=business_id,
                supplier_name=row["supplier_name"],
                category=row.get("category"),
                contact_person=row.get("contact_person"),
                contact_number=row.get("contact_number"),
                email=row.get("email"),
                address=row.get("address"),
                status=row.get("status") or "ACTIVE",
                created_by=actor_id,
                updated_by=actor_id,
            ))
            imported += 1
            if email: email_keys.add(email)
            if phone: phone_keys.add(phone)
            if name: name_keys.add(name)
        db.flush()
        return {"imported": imported, "skipped_duplicates": skipped, "created_suppliers": imported}

    def _import_inventory(self, db: Session, *, rows: list[dict[str, Any]], business_id: int, actor_id: int, file_hash: str) -> dict[str, Any]:
        existing = list(db.scalars(select(Inventory).where(Inventory.business_id == business_id)).all())
        sku_keys = {self._normalize(x.serial_number) for x in existing if x.serial_number}
        name_keys = {self._normalize(x.name) for x in existing if x.name}
        imported = skipped = 0
        now = datetime.now(timezone.utc).isoformat()
        for row in rows:
            sku, name = self._normalize(row.get("serial_number")), self._normalize(row.get("name"))
            duplicate = (sku and sku in sku_keys) or (not sku and name in name_keys)
            if duplicate:
                skipped += 1
                continue
            price_values = {
                "selling_price": float(row["selling_price"]) if row.get("selling_price") is not None else None,
                "cost_price": float(row["cost_price"]) if row.get("cost_price") is not None else None,
                "wholesale_price": float(row["wholesale_price"]) if row.get("wholesale_price") is not None else None,
                "currency": row.get("currency") or "LKR",
                "from": now,
            }
            has_price = any(price_values[x] is not None for x in ["selling_price", "cost_price", "wholesale_price"])
            db.add(Inventory(
                business_id=business_id,
                inventory_type=row.get("inventory_type") or "PRODUCT",
                name=row["name"],
                description=row.get("description"),
                serial_number=row.get("serial_number"),
                current_stock=int(row.get("current_stock") or 0),
                reorder_level=int(row.get("reorder_level") or 0),
                price={"current": price_values, "history": []} if has_price else None,
                images=[],
                production_recipe=None,
                status=row.get("status") or "ACTIVE",
                created_by=actor_id,
                updated_by=actor_id,
            ))
            imported += 1
            if sku: sku_keys.add(sku)
            if name: name_keys.add(name)
        db.flush()
        return {"imported": imported, "skipped_duplicates": skipped, "created_inventory_items": imported}

    def _import_expenses(self, db: Session, *, rows: list[dict[str, Any]], business_id: int, actor_id: int, file_hash: str) -> dict[str, Any]:
        existing = list(db.scalars(select(Expense).where(Expense.business_id == business_id)).all())
        keys = {
            (
                x.expense_date.isoformat() if x.expense_date else "",
                str(Decimal(str(x.expense_amount or 0)).quantize(MONEY)),
                self._normalize(x.expense_description),
            )
            for x in existing
        }
        imported = skipped = 0
        for row in rows:
            key = (row["expense_date"].isoformat(), str(row["expense_amount"].quantize(MONEY)), self._normalize(row.get("expense_description")))
            if key in keys:
                skipped += 1
                continue
            db.add(Expense(
                business_id=business_id,
                expense_type=row.get("expense_type") or "UNCLASSIFIED",
                expense_date=row["expense_date"],
                expense_amount=row["expense_amount"],
                expense_description=row.get("expense_description"),
                status="APPROVED",
                approved_by=actor_id,
                created_by=actor_id,
                updated_by=actor_id,
            ))
            imported += 1
            keys.add(key)
        db.flush()
        return {"imported": imported, "skipped_duplicates": skipped, "created_expenses": imported, "accounting_entries_created": 0}

    def _import_sales(self, db: Session, *, rows: list[dict[str, Any]], business_id: int, actor_id: int, file_hash: str) -> dict[str, Any]:
        business = db.get(Business, business_id)
        if business is None:
            raise HTTPException(status_code=404, detail="Business not found.")

        existing_documents = set(db.scalars(select(SalesDocument.document_number).where(SalesDocument.business_id == business_id)).all())
        inventory = list(db.scalars(select(Inventory).where(Inventory.business_id == business_id)).all())
        inv_by_sku = {self._normalize(x.serial_number): x for x in inventory if x.serial_number}
        inv_by_name = {self._normalize(x.name): x for x in inventory if x.name}
        customers = list(db.scalars(select(Customer).where(Customer.business_id == business_id)).all())
        customer_by_email = {self._normalize(x.email): x for x in customers if x.email}
        customer_by_phone = {self._normalize(x.contact_number): x for x in customers if x.contact_number}
        customer_by_name = {self._normalize(x.customer_name): x for x in customers if x.customer_name}

        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            source_no = self._text(row.get("document_number"))
            group_key = f"DOC::{self._normalize(source_no)}" if source_no else f"ROW::{row['_row_number']}"
            grouped[group_key].append(row)

        imported_docs = imported_lines = skipped = created_customers = 0
        for seq, group_rows in enumerate(grouped.values(), start=1):
            first = group_rows[0]
            source_no = self._text(first.get("document_number"))
            if source_no:
                safe_source = re.sub(r"[^A-Za-z0-9._-]+", "-", source_no).strip("-") or "SALE"
                document_number = f"IMP-{business_id}-{safe_source}"[:80]
            else:
                document_number = f"IMP-{business_id}-{file_hash[:8]}-{seq:05d}"[:80]
            if document_number in existing_documents:
                skipped += 1
                continue

            customer = None
            email_key = self._normalize(first.get("customer_email"))
            phone_key = self._normalize(first.get("customer_phone"))
            name_key = self._normalize(first.get("customer_name"))
            if email_key: customer = customer_by_email.get(email_key)
            if customer is None and phone_key: customer = customer_by_phone.get(phone_key)
            if customer is None and name_key: customer = customer_by_name.get(name_key)
            if customer is None and first.get("customer_name"):
                customer = Customer(
                    business_id=business_id,
                    customer_name=first["customer_name"],
                    contact_number=first.get("customer_phone"),
                    address=first.get("customer_address"),
                    email=first.get("customer_email"),
                    status="ACTIVE",
                    created_by=actor_id,
                    updated_by=actor_id,
                )
                db.add(customer)
                db.flush()
                created_customers += 1
                if email_key: customer_by_email[email_key] = customer
                if phone_key: customer_by_phone[phone_key] = customer
                if name_key: customer_by_name[name_key] = customer

            customer_snapshot = None
            if customer is not None:
                customer_snapshot = {"name": customer.customer_name, "contact_number": customer.contact_number, "email": customer.email, "address": customer.address}
            elif any(first.get(x) for x in ["customer_name", "customer_email", "customer_phone", "customer_address"]):
                customer_snapshot = {"name": first.get("customer_name"), "contact_number": first.get("customer_phone"), "email": first.get("customer_email"), "address": first.get("customer_address")}

            document = SalesDocument(
                business_id=business_id,
                document_number=document_number,
                document_type="INVOICE",
                document_status="ISSUED",
                document_date=first["document_date"],
                customer_id=customer.customer_id if customer else None,
                customer_snapshot=customer_snapshot,
                issued_date=first["document_date"],
                due_date=first["document_date"],
                payment_terms="Historical data import",
                business_snapshot=business_snapshot(business),
                invoice_settings_snapshot=merged_invoice_settings(business.invoice_settings),
                email_history=[],
                sale_channel=(first.get("sale_channel") or "IMPORTED")[:30],
                currency=(first.get("currency") or business.currency or "LKR")[:10],
                notes=(f"Imported historical sale. Original reference: {source_no}.\n" if source_no else "Imported historical sale.\n") + (first.get("notes") or ""),
                net_amount=Decimal("0.00"),
                discount_amount=Decimal("0.00"),
                tax_amount=Decimal("0.00"),
                gross_amount=Decimal("0.00"),
                paid_amount=Decimal("0.00"),
                remaining_amount=Decimal("0.00"),
                created_by=actor_id,
                updated_by=actor_id,
            )
            db.add(document)
            db.flush()

            net = discount_total = tax_total = gross = Decimal("0.00")
            for row in group_rows:
                qty = row["quantity"]
                unit_price = row["unit_price"]
                discount = row.get("discount_amount") or Decimal("0.00")
                tax = row.get("tax_amount") or Decimal("0.00")
                base = (qty * unit_price).quantize(MONEY, rounding=ROUND_HALF_UP)
                if discount > base:
                    raise HTTPException(status_code=400, detail=f"Row {row['_row_number']}: discount cannot exceed the line base amount.")
                subtotal = (base - discount).quantize(MONEY, rounding=ROUND_HALF_UP)
                total = (subtotal + tax).quantize(MONEY, rounding=ROUND_HALF_UP)
                sku_key = self._normalize(row.get("inventory_sku") or row.get("item_code"))
                name_key_item = self._normalize(row.get("item_name"))
                inv = inv_by_sku.get(sku_key) if sku_key else None
                if inv is None and name_key_item:
                    inv = inv_by_name.get(name_key_item)
                current_price = dict((inv.price or {}).get("current") or {}) if inv else {}
                raw_cost = row.get("unit_cost")
                if raw_cost is None and current_price.get("cost_price") is not None:
                    raw_cost = Decimal(str(current_price["cost_price"])).quantize(MONEY)
                unit_cost = (raw_cost or Decimal("0.00")).quantize(MONEY)
                cost_amount = (qty * unit_cost).quantize(MONEY, rounding=ROUND_HALF_UP)
                gross_profit = (subtotal - cost_amount).quantize(MONEY, rounding=ROUND_HALF_UP)
                images = list(inv.images or []) if inv else []
                primary_image = next((x for x in images if x.get("is_primary")), images[0] if images else None)
                db.add(SalesDocumentLine(
                    document_id=document.document_id,
                    inventory_id=inv.inventory_id if inv else None,
                    line_type="INVENTORY" if inv else "MANUAL",
                    item_name=row.get("item_name") or (inv.name if inv else "Imported item"),
                    item_code=row.get("item_code") or (inv.serial_number if inv else None),
                    description=None,
                    quantity=qty,
                    unit_price=unit_price,
                    standard_unit_price=(Decimal(str(current_price.get("selling_price"))).quantize(MONEY) if current_price.get("selling_price") is not None else None),
                    price_source="CUSTOM_OVERRIDE" if inv else "MANUAL",
                    price_snapshot=current_price or None,
                    image_snapshot=primary_image,
                    unit_cost_snapshot=unit_cost,
                    cost_amount=cost_amount,
                    gross_profit=gross_profit,
                    base_amount=base,
                    discount_amount=discount,
                    subtotal_amount=subtotal,
                    tax_amount=tax,
                    total_amount=total,
                ))
                imported_lines += 1
                net += base
                discount_total += discount
                tax_total += tax
                gross += total

            paid_candidates = [row.get("paid_amount") or Decimal("0.00") for row in group_rows]
            paid = max(paid_candidates) if paid_candidates else Decimal("0.00")
            if paid > gross:
                paid = gross
            requested_status = str(first.get("status") or "").upper().replace(" ", "_")
            if requested_status in {"PAID", "COMPLETED", "COMPLETE", "SETTLED"} and gross > 0:
                paid = gross
                status = "PAID"
            elif requested_status in {"CANCELLED", "DRAFT"}:
                status = requested_status
                if status == "DRAFT":
                    paid = Decimal("0.00")
            elif paid >= gross and gross > 0:
                status = "PAID"
            elif paid > 0:
                status = "PARTIALLY_PAID"
            else:
                status = "ISSUED"
            document.net_amount = net.quantize(MONEY)
            document.discount_amount = discount_total.quantize(MONEY)
            document.tax_amount = tax_total.quantize(MONEY)
            document.gross_amount = gross.quantize(MONEY)
            document.paid_amount = paid.quantize(MONEY)
            document.remaining_amount = max(Decimal("0.00"), gross - paid).quantize(MONEY)
            document.document_status = status
            existing_documents.add(document_number)
            imported_docs += 1

        db.flush()
        return {
            "imported": imported_docs,
            "skipped_duplicates": skipped,
            "created_sales_documents": imported_docs,
            "created_sales_lines": imported_lines,
            "created_customers_from_sales": created_customers,
            "stock_movements_created": 0,
            "accounting_entries_created": 0,
        }


service = BusinessDataImportService()


# ============================================================
# BUSINESS DATA EXPORT - VERSION 1
# Lives in the same Business Administration data-transfer file.
# No additional database model/table is required.
# ============================================================

EXPORT_DEFINITIONS: dict[str, dict[str, Any]] = {
    "ALL": {"label": "All Business Data", "dated": False},
    "SALES": {"label": "Sales", "dated": True},
    "EXPENSES": {"label": "Expenses", "dated": True},
    "INVENTORY": {"label": "Products & Inventory", "dated": False},
    "CUSTOMERS": {"label": "Customers", "dated": False},
    "SUPPLIERS": {"label": "Suppliers", "dated": False},
}


class BusinessDataExportService:
    """Read-only exports for one business.

    ``ALL`` exports the complete business-owned data graph as a multi-sheet
    workbook (XLSX) or a ZIP of CSV files. Authentication secrets and records
    belonging to other businesses are intentionally never included.
    """

    # Never expose credentials/tokens/OTP material through a business export.
    SENSITIVE_TABLES = {
        "auth_credentials",
        "auth_sessions",
        "otp_verifications",
    }

    # Global/system tables are not dumped wholesale. Referenced plan/tax rows
    # are added separately when the active business actually uses them.
    GLOBAL_TABLES = {
        "subscription_plans",
        "taxes",
        "tax_rate_versions",
        "tax_rule_versions",
        "tax_update_candidates",
        "users",
    }

    def _definition(self, export_type: str) -> tuple[str, dict[str, Any]]:
        key = str(export_type or "").strip().upper()
        definition = EXPORT_DEFINITIONS.get(key)
        if definition is None:
            raise HTTPException(status_code=400, detail=f"Unsupported export type. Use one of: {', '.join(EXPORT_DEFINITIONS)}")
        return key, definition

    @staticmethod
    def _price_value(price: Any, key: str) -> Any:
        if not isinstance(price, dict):
            return None
        current = price.get("current")
        if not isinstance(current, dict):
            return None
        return current.get(key)

    @staticmethod
    def _iso(value: Any) -> Any:
        if isinstance(value, (date, datetime)):
            return value.isoformat()
        if isinstance(value, Decimal):
            return float(value)
        return value

    @staticmethod
    def _cell_value(value: Any) -> Any:
        """Convert database values into portable spreadsheet/CSV cells."""
        if isinstance(value, Decimal):
            return float(value)
        if isinstance(value, (date, datetime)):
            return value.isoformat()
        if isinstance(value, (dict, list, tuple, set)):
            return json.dumps(value, ensure_ascii=False, default=str, sort_keys=True)
        if isinstance(value, (bytes, bytearray, memoryview)):
            return bytes(value).hex()
        return value

    def _table_rows(self, db: Session, table, condition) -> list[dict[str, Any]]:
        records = db.execute(select(table).where(condition)).mappings().all()
        return [
            {column.name: self._cell_value(record.get(column.name)) for column in table.columns}
            for record in records
        ]

    @staticmethod
    def _primary_key_name(table) -> str | None:
        columns = list(table.primary_key.columns)
        return columns[0].name if len(columns) == 1 else None

    def full_business_tables(self, db: Session, *, business_id: int, actor_id: int) -> dict[str, list[dict[str, Any]]]:
        """Return every safe row belonging to the active business.

        Direct business tables are discovered from SQLAlchemy metadata. Child
        tables without a ``business_id`` (for example journal lines and invoice
        lines) are then discovered through foreign keys. This keeps the export
        complete as the schema grows without exposing another business.
        """
        service.require_owner(db, business_id=business_id, actor_id=actor_id)
        metadata = Base.metadata
        tables: dict[str, list[dict[str, Any]]] = {}

        # Business identity/configuration itself.
        business_table = metadata.tables.get("businesses")
        if business_table is not None:
            tables["businesses"] = self._table_rows(db, business_table, business_table.c.business_id == business_id)

        # Every table directly scoped by business_id.
        for table_name, table in sorted(metadata.tables.items()):
            if table_name in self.SENSITIVE_TABLES or table_name in self.GLOBAL_TABLES or table_name == "businesses":
                continue
            if "business_id" in table.c:
                tables[table_name] = self._table_rows(db, table, table.c.business_id == business_id)

        # Include non-business_id child tables whose parents are already scoped.
        # Repeat because a child can itself have children.
        changed = True
        while changed:
            changed = False
            for table_name, table in sorted(metadata.tables.items()):
                if table_name in tables or table_name in self.SENSITIVE_TABLES or table_name in self.GLOBAL_TABLES:
                    continue
                conditions = []
                for fk in table.foreign_keys:
                    parent_name = fk.column.table.name
                    if parent_name not in tables:
                        continue
                    parent_pk = self._primary_key_name(fk.column.table)
                    if not parent_pk:
                        continue
                    parent_ids = [row.get(parent_pk) for row in tables[parent_name] if row.get(parent_pk) is not None]
                    if parent_ids:
                        conditions.append(table.c[fk.parent.name].in_(parent_ids))
                # If the table is structurally a child of an already scoped
                # business table, include it even when the parent currently has
                # zero rows so the complete workbook still exposes the schema.
                linked_parent = any(fk.column.table.name in tables for fk in table.foreign_keys)
                if conditions:
                    tables[table_name] = self._table_rows(db, table, or_(*conditions))
                    changed = True
                elif linked_parent:
                    tables[table_name] = []
                    changed = True

        # User profiles for people who belong to this business. Credentials are
        # explicitly excluded above.
        user_table = metadata.tables.get("users")
        member_rows = tables.get("business_users", [])
        user_ids = sorted({row.get("user_id") for row in member_rows if row.get("user_id") is not None})
        if user_table is not None and user_ids:
            tables["users"] = self._table_rows(db, user_table, user_table.c.user_id.in_(user_ids))

        # Referenced subscription plans only (not every system plan).
        plan_table = metadata.tables.get("subscription_plans")
        subscriptions = tables.get("subscriptions", [])
        plan_ids = sorted({row.get("plan_id") for row in subscriptions if row.get("plan_id") is not None})
        if plan_table is not None and plan_ids:
            tables["subscription_plans"] = self._table_rows(db, plan_table, plan_table.c.plan_id.in_(plan_ids))

        # Referenced tax definitions/rates only. These are needed to understand
        # historical tax records but unrelated global tax admin data is omitted.
        tax_ids: set[int] = set()
        rate_ids: set[int] = set()
        rule_ids: set[int] = set()
        for name in ("tax_payment_records", "tax_calculations"):
            for row in tables.get(name, []):
                if row.get("tax_id") is not None:
                    tax_ids.add(row["tax_id"])
                if row.get("tax_rate_id") is not None:
                    rate_ids.add(row["tax_rate_id"])
                if row.get("rule_id") is not None:
                    rule_ids.add(row["rule_id"])
        tax_table = metadata.tables.get("taxes")
        rate_table = metadata.tables.get("tax_rate_versions")
        rule_table = metadata.tables.get("tax_rule_versions")
        if tax_table is not None:
            tables["taxes"] = self._table_rows(db, tax_table, tax_table.c.tax_id.in_(sorted(tax_ids))) if tax_ids else []
        if rate_table is not None:
            tables["tax_rate_versions"] = self._table_rows(db, rate_table, rate_table.c.tax_rate_id.in_(sorted(rate_ids))) if rate_ids else []
        if rule_table is not None:
            tables["tax_rule_versions"] = self._table_rows(db, rule_table, rule_table.c.rule_id.in_(sorted(rule_ids))) if rule_ids else []

        return dict(sorted(tables.items()))

    def rows(
        self,
        db: Session,
        *,
        export_type: str,
        business_id: int,
        actor_id: int,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> tuple[str, list[dict[str, Any]]]:
        service.require_owner(db, business_id=business_id, actor_id=actor_id)
        key, definition = self._definition(export_type)
        if key == "ALL":
            raise HTTPException(status_code=400, detail="ALL is a multi-table export and must be downloaded as a workbook or CSV package.")

        if start_date and end_date and start_date > end_date:
            raise HTTPException(status_code=400, detail="start_date cannot be after end_date.")
        if not definition["dated"]:
            start_date = None
            end_date = None

        if key == "CUSTOMERS":
            records = db.scalars(
                select(Customer).where(Customer.business_id == business_id).order_by(Customer.customer_name, Customer.customer_id)
            ).all()
            rows = [
                {
                    "Customer ID": r.customer_id,
                    "Customer Name": r.customer_name,
                    "Phone": r.contact_number,
                    "Email": r.email,
                    "Address": r.address,
                    "Status": r.status,
                    "Created At": self._iso(r.created_at),
                }
                for r in records
            ]
        elif key == "SUPPLIERS":
            records = db.scalars(
                select(Supplier).where(Supplier.business_id == business_id).order_by(Supplier.supplier_name, Supplier.supplier_id)
            ).all()
            rows = [
                {
                    "Supplier ID": r.supplier_id,
                    "Supplier Name": r.supplier_name,
                    "Category": r.category,
                    "Contact Person": r.contact_person,
                    "Phone": r.contact_number,
                    "Email": r.email,
                    "Address": r.address,
                    "Status": r.status,
                    "Created At": self._iso(r.created_at),
                }
                for r in records
            ]
        elif key == "INVENTORY":
            records = db.scalars(
                select(Inventory).where(Inventory.business_id == business_id).order_by(Inventory.name, Inventory.inventory_id)
            ).all()
            rows = [
                {
                    "Inventory ID": r.inventory_id,
                    "Name": r.name,
                    "Description": r.description,
                    "Inventory Type": r.inventory_type,
                    "SKU / Serial Number": r.serial_number,
                    "Current Stock": r.current_stock,
                    "Reorder Level": r.reorder_level,
                    "Selling Price": self._price_value(r.price, "selling_price"),
                    "Cost Price": self._price_value(r.price, "cost_price"),
                    "Wholesale Price": self._price_value(r.price, "wholesale_price"),
                    "Currency": self._price_value(r.price, "currency"),
                    "Movement Class": r.movement_class,
                    "Dynamic Reorder Level": r.dynamic_reorder_level,
                    "Recommended Order Quantity": r.recommended_order_quantity,
                    "Status": r.status,
                    "Created At": self._iso(r.created_at),
                    "Updated At": self._iso(r.updated_at),
                }
                for r in records
            ]
        elif key == "EXPENSES":
            stmt = select(Expense).where(Expense.business_id == business_id)
            if start_date:
                stmt = stmt.where(Expense.expense_date >= start_date)
            if end_date:
                stmt = stmt.where(Expense.expense_date <= end_date)
            records = db.scalars(stmt.order_by(Expense.expense_date, Expense.expense_id)).all()
            rows = [
                {
                    "Expense ID": r.expense_id,
                    "Expense Date": self._iso(r.expense_date),
                    "Category": r.expense_type,
                    "Amount": self._iso(r.expense_amount),
                    "Description": r.expense_description,
                    "Status": r.status,
                    "Created At": self._iso(r.created_at),
                }
                for r in records
            ]
        else:  # SALES
            stmt = (
                select(SalesDocument, SalesDocumentLine, Customer)
                .join(SalesDocumentLine, SalesDocumentLine.document_id == SalesDocument.document_id)
                .outerjoin(Customer, Customer.customer_id == SalesDocument.customer_id)
                .where(
                    SalesDocument.business_id == business_id,
                    SalesDocument.document_type == "INVOICE",
                )
            )
            if start_date:
                stmt = stmt.where(SalesDocument.document_date >= start_date)
            if end_date:
                stmt = stmt.where(SalesDocument.document_date <= end_date)
            records = db.execute(
                stmt.order_by(SalesDocument.document_date, SalesDocument.document_id, SalesDocumentLine.line_id)
            ).all()
            rows = []
            for document, line, customer in records:
                snapshot = document.customer_snapshot if isinstance(document.customer_snapshot, dict) else {}
                rows.append(
                    {
                        "Invoice Number": document.document_number,
                        "Sale Date": self._iso(document.document_date),
                        "Invoice Status": document.document_status,
                        "Customer Name": (customer.customer_name if customer else None) or snapshot.get("customer_name") or snapshot.get("name"),
                        "Customer Email": (customer.email if customer else None) or snapshot.get("email"),
                        "Customer Phone": (customer.contact_number if customer else None) or snapshot.get("contact_number") or snapshot.get("phone"),
                        "Item": line.item_name,
                        "Item Code": line.item_code,
                        "Quantity": self._iso(line.quantity),
                        "Unit Price": self._iso(line.unit_price),
                        "Unit Cost": self._iso(line.unit_cost_snapshot),
                        "Line Discount": self._iso(line.discount_amount),
                        "Line Tax": self._iso(line.tax_amount),
                        "Line Total": self._iso(line.total_amount),
                        "Invoice Net": self._iso(document.net_amount),
                        "Invoice Discount": self._iso(document.discount_amount),
                        "Invoice Tax": self._iso(document.tax_amount),
                        "Invoice Total": self._iso(document.gross_amount),
                        "Paid Amount": self._iso(document.paid_amount),
                        "Remaining Amount": self._iso(document.remaining_amount),
                        "Sales Channel": document.sale_channel,
                        "Currency": document.currency,
                        "Notes": document.notes,
                    }
                )

        return key, rows

    @staticmethod
    def _sheet_name(table_name: str, used: set[str]) -> str:
        base = re.sub(r"[\\/*?:\[\]]", "_", table_name)[:31] or "Data"
        candidate = base
        counter = 2
        while candidate.lower() in used:
            suffix = f"_{counter}"
            candidate = f"{base[:31-len(suffix)]}{suffix}"
            counter += 1
        used.add(candidate.lower())
        return candidate

    def _full_xlsx(self, tables: dict[str, list[dict[str, Any]]], *, business_id: int) -> bytes:
        buffer = BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            manifest_rows = [
                {"Table": name, "Rows": len(rows)}
                for name, rows in tables.items()
            ]
            manifest = pd.DataFrame(manifest_rows)
            manifest.to_excel(writer, index=False, sheet_name="Export Manifest", startrow=5)
            ws = writer.book["Export Manifest"]
            ws["A1"] = "SMEGROW Complete Business Data Export"
            ws["A2"] = "Business ID"
            ws["B2"] = business_id
            ws["A3"] = "Generated At (UTC)"
            ws["B3"] = datetime.now(timezone.utc).isoformat()
            ws["A4"] = "Security"
            ws["B4"] = "Authentication credentials, sessions and OTP secrets are excluded."
            used = {"export manifest"}
            for table_name, rows in tables.items():
                frame = pd.DataFrame(rows)
                sheet = self._sheet_name(table_name, used)
                frame.to_excel(writer, index=False, sheet_name=sheet)
                sheet_ws = writer.book[sheet]
                sheet_ws.freeze_panes = "A2"
                for column_cells in sheet_ws.columns:
                    values = [str(cell.value or "") for cell in column_cells[:200]]
                    width = min(max([len(v) for v in values] + [10]) + 2, 45)
                    sheet_ws.column_dimensions[column_cells[0].column_letter].width = width
        return buffer.getvalue()

    def _full_csv_zip(self, tables: dict[str, list[dict[str, Any]]], *, business_id: int) -> bytes:
        buffer = BytesIO()
        with ZipFile(buffer, mode="w", compression=ZIP_DEFLATED) as archive:
            manifest = pd.DataFrame([{"Table": name, "Rows": len(rows)} for name, rows in tables.items()])
            archive.writestr("00_export_manifest.csv", manifest.to_csv(index=False).encode("utf-8-sig"))
            archive.writestr(
                "README.txt",
                (
                    "SMEGROW Complete Business Data Export\n"
                    f"Business ID: {business_id}\n"
                    f"Generated At (UTC): {datetime.now(timezone.utc).isoformat()}\n\n"
                    "Each CSV represents one database table related to this business.\n"
                    "Authentication credentials, sessions and OTP secrets are intentionally excluded.\n"
                ).encode("utf-8"),
            )
            for index, (table_name, rows) in enumerate(tables.items(), start=1):
                frame = pd.DataFrame(rows)
                archive.writestr(f"{index:02d}_{table_name}.csv", frame.to_csv(index=False).encode("utf-8-sig"))
        return buffer.getvalue()

    def file_bytes(
        self,
        db: Session,
        *,
        export_type: str,
        file_format: str,
        business_id: int,
        actor_id: int,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> tuple[bytes, str, str, int]:
        key, definition = self._definition(export_type)
        fmt = str(file_format or "xlsx").strip().lower()
        if fmt not in {"csv", "xlsx"}:
            raise HTTPException(status_code=400, detail="Export format must be csv or xlsx.")
        stamp = datetime.now(timezone.utc).date().isoformat()

        if key == "ALL":
            tables = self.full_business_tables(db, business_id=business_id, actor_id=actor_id)
            total_rows = sum(len(rows) for rows in tables.values())
            if fmt == "xlsx":
                return (
                    self._full_xlsx(tables, business_id=business_id),
                    f"smegrow_all_business_data_{stamp}.xlsx",
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    total_rows,
                )
            return (
                self._full_csv_zip(tables, business_id=business_id),
                f"smegrow_all_business_data_{stamp}.zip",
                "application/zip",
                total_rows,
            )

        key, rows = self.rows(
            db,
            export_type=key,
            business_id=business_id,
            actor_id=actor_id,
            start_date=start_date,
            end_date=end_date,
        )
        frame = pd.DataFrame(rows)
        base = f"smegrow_{key.lower()}_{stamp}"
        if fmt == "csv":
            payload = frame.to_csv(index=False).encode("utf-8-sig")
            return payload, f"{base}.csv", "text/csv; charset=utf-8", len(rows)

        buffer = BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            frame.to_excel(writer, index=False, sheet_name=key.title()[:31])
            worksheet = writer.book[key.title()[:31]]
            worksheet.freeze_panes = "A2"
            for column_cells in worksheet.columns:
                values = [str(cell.value or "") for cell in column_cells[:200]]
                width = min(max([len(v) for v in values] + [10]) + 2, 45)
                worksheet.column_dimensions[column_cells[0].column_letter].width = width
        return (
            buffer.getvalue(),
            f"{base}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            len(rows),
        )


export_service = BusinessDataExportService()
