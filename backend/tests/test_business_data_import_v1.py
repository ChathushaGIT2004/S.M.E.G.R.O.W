from io import BytesIO

from starlette.datastructures import UploadFile

from app.domains.business.admin.data_import import service


def _upload(name: str, content: bytes) -> UploadFile:
    return UploadFile(filename=name, file=BytesIO(content))


def test_sales_csv_column_mapping_and_iso_date():
    file = _upload(
        "sales.csv",
        b"Date,Item,Qty,Price,Customer,Invoice No\n2026-01-02,Chilli Powder,2,1500,Shop A,INV001\n",
    )
    frame, _, _ = service._read_file(file)
    key, definition = service._definition("sales")
    mapping = service._suggest_mapping(list(frame.columns), definition)
    analyzed, stats = service._analyze(frame, key, mapping)

    assert mapping["document_date"] == "Date"
    assert mapping["item_name"] == "Item"
    assert mapping["quantity"] == "Qty"
    assert mapping["unit_price"] == "Price"
    assert stats == {"ready": 1, "errors": 0, "warnings": 0}
    assert analyzed[0]["data"]["document_date"].isoformat() == "2026-01-02"


def test_expense_missing_category_is_warning_not_error():
    file = _upload(
        "expenses.csv",
        b"Date,Amount,Description\n25/08/2026,8450,Electricity bill\n",
    )
    frame, _, _ = service._read_file(file)
    key, definition = service._definition("expenses")
    mapping = service._suggest_mapping(list(frame.columns), definition)
    analyzed, stats = service._analyze(frame, key, mapping)

    assert stats["ready"] == 1
    assert stats["errors"] == 0
    assert stats["warnings"] == 1
    assert analyzed[0]["data"]["expense_type"] == "UNCLASSIFIED"


def test_inventory_invalid_negative_stock_is_rejected():
    file = _upload(
        "inventory.csv",
        b"Product Name,Stock,Selling Price\nPepper Powder,-4,1800\n",
    )
    frame, _, _ = service._read_file(file)
    key, definition = service._definition("inventory")
    mapping = service._suggest_mapping(list(frame.columns), definition)
    _, stats = service._analyze(frame, key, mapping)

    assert stats["ready"] == 0
    assert stats["errors"] == 1


def test_supported_import_types_are_the_v1_business_records():
    config = service.config().data
    assert {x["type"] for x in config["types"]} == {
        "CUSTOMERS",
        "SUPPLIERS",
        "INVENTORY",
        "EXPENSES",
        "SALES",
    }
    assert config["formats"] == [".csv", ".xlsx"]
