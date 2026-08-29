from __future__ import annotations

from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import Iterable

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.expense import Expense
from app.models.inventory import Inventory
from app.models.sales_document import SalesDocument
from app.models.tax import TaxPaymentRecord
from app.domains.accounting.core.reports import report_service


class ReportExportService:
    def _operational_rows(self, db: Session, *, business_id: int, report_type: str, start_date: date | None, end_date: date | None):
        if report_type == "sales":
            stmt = select(SalesDocument).where(
                SalesDocument.business_id == business_id,
                SalesDocument.document_type == "INVOICE",
                SalesDocument.document_status != "CANCELLED",
            )
            if start_date: stmt = stmt.where(SalesDocument.document_date >= start_date)
            if end_date: stmt = stmt.where(SalesDocument.document_date <= end_date)
            items = list(db.scalars(stmt.order_by(SalesDocument.document_date)).all())
            headers = ["Date", "Document", "Status", "Gross", "Paid", "Remaining"]
            rows = [[x.document_date, x.document_number or x.document_id, x.document_status, x.gross_amount, x.paid_amount, x.remaining_amount] for x in items]
            return "Sales Report", headers, rows
        if report_type == "inventory":
            items = list(db.scalars(select(Inventory).where(Inventory.business_id == business_id).order_by(Inventory.name)).all())
            headers = ["ID", "Name", "Type", "Current Stock", "Reorder Level", "Status"]
            rows = [[x.inventory_id, x.name, x.inventory_type, x.current_stock, x.reorder_level, x.status] for x in items]
            return "Inventory Report", headers, rows
        if report_type == "expenses":
            stmt = select(Expense).where(Expense.business_id == business_id)
            if start_date: stmt = stmt.where(Expense.expense_date >= start_date)
            if end_date: stmt = stmt.where(Expense.expense_date <= end_date)
            items = list(db.scalars(stmt.order_by(Expense.expense_date)).all())
            headers = ["Date", "Type", "Description", "Amount", "Status"]
            rows = [[x.expense_date, x.expense_type, x.expense_description or "", x.expense_amount, x.status] for x in items]
            return "Expense Report", headers, rows
        if report_type == "tax":
            stmt = select(TaxPaymentRecord).where(TaxPaymentRecord.business_id == business_id)
            if start_date: stmt = stmt.where(TaxPaymentRecord.period_end >= start_date)
            if end_date: stmt = stmt.where(TaxPaymentRecord.period_start <= end_date)
            items = list(db.scalars(stmt.order_by(TaxPaymentRecord.period_start)).all())
            headers = ["Period Start", "Period End", "Amount Due", "Amount Paid", "Due Date", "Status"]
            rows = [[x.period_start, x.period_end, x.amount_due, x.amount_paid, x.due_date, x.status] for x in items]
            return "Tax Report", headers, rows
        raise HTTPException(status_code=400, detail="Unsupported operational report type.")

    @staticmethod
    def _flatten_financial(title: str, data: dict):
        rows = []
        skip = {"business_id", "start_date", "end_date", "as_of_date", "balanced", "difference", "reconciliation_difference"}
        for key, value in data.items():
            if key in skip:
                continue
            label = key.replace("_", " ").title()
            if isinstance(value, dict):
                rows.append([label, ""])
                for k, v in value.items():
                    rows.append([f"  {k}", v])
            elif isinstance(value, (int, float, Decimal)):
                rows.append([label, value])
        return title, ["Item", "Amount"], rows

    def data(self, db: Session, *, business_id: int, report_type: str, start_date: date | None = None, end_date: date | None = None, as_of_date: date | None = None):
        report_type = report_type.lower().replace("_", "-")
        if report_type == "income-statement":
            if not start_date or not end_date: raise HTTPException(400, "start_date and end_date are required")
            return self._flatten_financial("Income Statement", report_service.income_statement(db, business_id, start_date, end_date))
        if report_type == "balance-sheet":
            return self._flatten_financial("Statement of Financial Position", report_service.balance_sheet(db, business_id, as_of_date or date.today()))
        if report_type == "cash-flow":
            if not start_date or not end_date: raise HTTPException(400, "start_date and end_date are required")
            return self._flatten_financial("Cash Flow Statement", report_service.cash_flow(db, business_id, start_date, end_date))
        return self._operational_rows(db, business_id=business_id, report_type=report_type, start_date=start_date, end_date=end_date)

    def xlsx(self, db: Session, **kwargs):
        from openpyxl import Workbook
        from openpyxl.styles import Font

        title, headers, rows = self.data(db, **kwargs)
        wb = Workbook(); ws = wb.active; ws.title = title[:31]
        ws.append([title]); ws["A1"].font = Font(bold=True, size=14)
        ws.append(headers)
        for cell in ws[2]: cell.font = Font(bold=True)
        for row in rows: ws.append([self._serializable(x) for x in row])
        for col in ws.columns:
            width = min(45, max(12, max(len(str(c.value or "")) for c in col) + 2))
            ws.column_dimensions[col[0].column_letter].width = width
        stream = BytesIO(); wb.save(stream); stream.seek(0)
        return title, stream

    def pdf(self, db: Session, **kwargs):
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        except ImportError as exc:
            raise HTTPException(status_code=500, detail="reportlab is required for PDF export") from exc

        title, headers, rows = self.data(db, **kwargs)
        stream = BytesIO()
        doc = SimpleDocTemplate(stream, pagesize=landscape(A4), rightMargin=28, leftMargin=28, topMargin=28, bottomMargin=28)
        styles = getSampleStyleSheet()
        elements = [Paragraph(title, styles["Title"]), Spacer(1, 12)]
        table_data = [headers] + [[self._serializable(x) for x in row] for row in rows]
        table = Table(table_data, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#e8eef8")),
            ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
            ("GRID", (0,0), (-1,-1), 0.4, colors.grey),
            ("VALIGN", (0,0), (-1,-1), "TOP"),
            ("FONTSIZE", (0,0), (-1,-1), 8),
            ("BOTTOMPADDING", (0,0), (-1,0), 7),
        ]))
        elements.append(table); doc.build(elements); stream.seek(0)
        return title, stream

    @staticmethod
    def _serializable(value):
        if isinstance(value, Decimal): return float(value)
        if isinstance(value, date): return value.isoformat()
        return value


service = ReportExportService()
