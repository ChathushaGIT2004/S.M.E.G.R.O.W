from datetime import date
from types import MethodType

from app.domains.business.admin.data_import import BusinessDataExportService


def _stub_rows(self, db, **kwargs):
    return "CUSTOMERS", [
        {"Customer ID": 1, "Customer Name": "Alpha", "Created At": "2026-08-01T10:00:00+00:00"},
        {"Customer ID": 2, "Customer Name": "Beta", "Created At": "2026-08-02T10:00:00+00:00"},
    ]


def test_csv_export_bytes():
    service = BusinessDataExportService()
    service.rows = MethodType(_stub_rows, service)
    payload, filename, media_type, count = service.file_bytes(
        None,
        export_type="CUSTOMERS",
        file_format="csv",
        business_id=1,
        actor_id=1,
    )
    text = payload.decode("utf-8-sig")
    assert "Customer Name" in text
    assert "Alpha" in text
    assert count == 2
    assert filename.endswith(".csv")
    assert media_type.startswith("text/csv")


def test_xlsx_export_bytes():
    service = BusinessDataExportService()
    service.rows = MethodType(_stub_rows, service)
    payload, filename, media_type, count = service.file_bytes(
        None,
        export_type="CUSTOMERS",
        file_format="xlsx",
        business_id=1,
        actor_id=1,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )
    assert payload[:2] == b"PK"
    assert count == 2
    assert filename.endswith(".xlsx")
    assert "spreadsheetml" in media_type


def _stub_full_tables(self, db, **kwargs):
    return {
        "businesses": [{"business_id": 1, "name": "Demo Business"}],
        "sales_documents": [{"document_id": 10, "business_id": 1, "document_number": "INV-001"}],
        "sales_document_lines": [{"line_id": 20, "document_id": 10, "item_name": "Item A"}],
    }


def test_all_business_export_xlsx_has_multiple_sheets():
    from io import BytesIO
    from openpyxl import load_workbook

    service = BusinessDataExportService()
    service.full_business_tables = MethodType(_stub_full_tables, service)
    payload, filename, media_type, count = service.file_bytes(
        None,
        export_type="ALL",
        file_format="xlsx",
        business_id=1,
        actor_id=1,
    )
    workbook = load_workbook(BytesIO(payload), read_only=True)
    assert "Export Manifest" in workbook.sheetnames
    assert "businesses" in workbook.sheetnames
    assert "sales_documents" in workbook.sheetnames
    assert "sales_document_lines" in workbook.sheetnames
    assert count == 3
    assert filename.endswith(".xlsx")
    assert "spreadsheetml" in media_type


def test_all_business_export_csv_is_zip_package():
    from io import BytesIO
    from zipfile import ZipFile

    service = BusinessDataExportService()
    service.full_business_tables = MethodType(_stub_full_tables, service)
    payload, filename, media_type, count = service.file_bytes(
        None,
        export_type="ALL",
        file_format="csv",
        business_id=1,
        actor_id=1,
    )
    with ZipFile(BytesIO(payload)) as archive:
        names = archive.namelist()
        assert "00_export_manifest.csv" in names
        assert "README.txt" in names
        assert any(name.endswith("_businesses.csv") for name in names)
        assert any(name.endswith("_sales_documents.csv") for name in names)
        assert any(name.endswith("_sales_document_lines.csv") for name in names)
    assert count == 3
    assert filename.endswith(".zip")
    assert media_type == "application/zip"
