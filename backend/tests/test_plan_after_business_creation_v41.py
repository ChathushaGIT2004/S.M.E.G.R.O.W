from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AUTH = ROOT / "frontend 2" / "public" / "legacy" / "js" / "auth.js"
HOST = ROOT / "frontend 2" / "src" / "components" / "LegacyFeatureHost.jsx"


def test_create_business_does_not_require_plan_before_post():
    text = AUTH.read_text(encoding="utf-8")
    create = text[text.index("async function createBusiness()"):]
    create = create[:create.index("function openingNumber") if "function openingNumber" in create else len(create)]
    before_post = create[:create.index('rawRequest("/business"')]
    assert "selectedSignupPlan" not in before_post
    assert "signupPlanSelection" not in before_post
    assert "Choose a plan before creating the business" not in text
    assert "renderBusinessSelectedPlan" not in text


def test_plan_step_opens_after_successful_business_create():
    text = AUTH.read_text(encoding="utf-8")
    create = text[text.index("async function createBusiness()"):]
    create = create[:create.index("function openingNumber") if "function openingNumber" in create else len(create)]
    assert 'rawRequest("/business"' in create
    assert 'openSignupPlanStep("POST_BUSINESS"' in create
    assert create.index('rawRequest("/business"') < create.index('openSignupPlanStep("POST_BUSINESS"')


def test_legacy_auth_script_is_cache_busted():
    text = HOST.read_text(encoding="utf-8")
    assert "LEGACY_ASSET_VERSION = '4.1.0'" in text
    assert "?v=${LEGACY_ASSET_VERSION}" in text
