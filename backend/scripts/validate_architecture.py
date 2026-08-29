"""Static validation for the optimized SMEGROW domain-first backend.

Run from backend/:
    python scripts/validate_architecture.py

No PostgreSQL connection is required.
"""
from __future__ import annotations

import ast
import os
import sys
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "architecture-check-only")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def fail(message: str) -> None:
    raise SystemExit(f"FAILED: {message}")


def check_domain_layout() -> None:
    required = {
        "identity", "business", "inventory", "procurement", "sales", "crm",
        "finance", "accounting", "hr", "tax", "subscriptions", "reporting",
        "intelligence",
    }
    domain_root = ROOT / "app/domains"
    actual = {p.name for p in domain_root.iterdir() if p.is_dir() and not p.name.startswith("_")}
    missing = required - actual
    if missing:
        fail(f"missing canonical domains: {sorted(missing)}")
    for removed in [ROOT / "app/modules", ROOT / "app/routers"]:
        if removed.exists():
            fail(f"legacy layer still exists: {removed.relative_to(ROOT)}")
    print("OK: canonical domain-first layout exists; legacy modules/routers removed")


def check_internal_imports() -> None:
    missing: list[tuple[str, str]] = []
    for file in ROOT.rglob("*.py"):
        try:
            tree = ast.parse(file.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError as exc:
            fail(f"syntax error in {file.relative_to(ROOT)}: {exc}")
        for node in ast.walk(tree):
            modules: list[str] = []
            if isinstance(node, ast.ImportFrom) and node.module:
                modules = [node.module]
            elif isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            for module in modules:
                if not module.startswith("app."):
                    continue
                path = ROOT / Path(*module.split("."))
                if not (path.with_suffix(".py").exists() or (path / "__init__.py").exists()):
                    missing.append((str(file.relative_to(ROOT)), module))
    if missing:
        fail(f"broken internal imports: {missing[:10]}")
    print("OK: all app.* imports resolve to source modules")


def check_models() -> None:
    import importlib
    import pkgutil
    import app.models as models_package
    from app.core.base import Base
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateTable

    for info in pkgutil.iter_modules(models_package.__path__):
        if not info.name.startswith("_"):
            importlib.import_module(f"app.models.{info.name}")

    tables = list(Base.metadata.sorted_tables)
    for table in tables:
        str(CreateTable(table).compile(dialect=postgresql.dialect()))
    if len(tables) != 40:
        fail(f"expected 40 optimized tables, found {len(tables)}")
    removed = {"capital_contributions", "loan_payments", "feedbacks", "accounting_settings", "accounting_events", "report_runs", "business_tax_registrations", "tax_update_sources"}
    if removed & set(Base.metadata.tables):
        fail(f"redundant tables still registered: {sorted(removed & set(Base.metadata.tables))}")
    print("OK: 40 SQLAlchemy tables register; 8 redundant tables consolidated")


def check_router_aggregation() -> None:
    source = (ROOT / "app/api/router.py").read_text(encoding="utf-8")
    if "app.routers" in source or "app.modules" in source:
        fail("API router still references legacy layers")
    if "app.domains" not in source:
        fail("API router does not aggregate domain routers")
    print("OK: API aggregation imports canonical domain routers")


def check_accounting_contract() -> None:
    file = ROOT / "app/domains/accounting/core/service.py"
    tree = ast.parse(file.read_text(encoding="utf-8"))
    methods: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "AccountingService":
            methods = {item.name for item in node.body if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))}

    called: set[str] = set()
    for path in (ROOT / "app").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "accounting_service"
            ):
                called.add(node.func.attr)
    missing = called - methods
    if missing:
        fail(f"AccountingService compatibility methods missing: {sorted(missing)}")
    print("OK: domain services call methods implemented by AccountingService")


def main() -> None:
    check_domain_layout()
    check_internal_imports()
    check_models()
    check_router_aggregation()
    check_accounting_contract()
    print("ARCHITECTURE VALIDATION PASSED")


if __name__ == "__main__":
    main()
