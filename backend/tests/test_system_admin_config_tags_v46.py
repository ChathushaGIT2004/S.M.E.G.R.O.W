from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_platform_catalog_exists_and_has_expected_sections():
    path = ROOT / "app/config/platform_catalog.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for key in ["feature_tags", "permission_tags", "role_tags", "role_profiles", "ai_tags"]:
        assert key in data
        assert isinstance(data[key], list)
    assert any(x["key"] == "inventory" for x in data["feature_tags"])
    assert any(x["key"] == "OWNER" and x.get("locked") for x in data["role_tags"])


def test_system_admin_configuration_routes_are_registered():
    router = read("app/domains/system_admin/router.py")
    assert '"/configuration/catalog"' in router
    assert '"/configuration/tags/{kind}"' in router
    assert '"/configuration/tags/{kind}/{key}"' in router


def test_role_profiles_are_runtime_catalog_driven():
    permissions = read("app/domains/hr/permissions.py")
    business_schema = read("app/domains/business/admin/schema.py")
    assert "catalog_role_profiles" in permissions
    assert "catalog_assignable_permissions" in permissions
    assert "role_profile_names" in business_schema


def test_system_admin_react_has_contextual_tag_json_builder():
    app = (PROJECT / "system-admin/src/App.jsx").read_text(encoding="utf-8")
    assert "Plan features" in app
    assert "Role profiles" in app
    assert "Permission tags" in app
    assert "Advanced planfeatures JSON" in app
    assert "/system-admin/configuration/catalog" in app
    # Catalog is contextual: plan tags under Subscriptions and authorization tags under Security.
    assert "Plan feature catalog" in app
    assert "Roles & access profiles" in app


def test_no_new_database_table_for_platform_catalog():
    models_text = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in (ROOT / "app/models").glob("*.py"))
    assert '__tablename__ = "platform_tags"' not in models_text
    assert '__tablename__ = "platform_config"' not in models_text
