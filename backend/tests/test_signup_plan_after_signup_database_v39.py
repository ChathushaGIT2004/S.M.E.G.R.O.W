from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[2]


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def login_html() -> str:
    src = read("frontend 2/src/pageData.js")
    prefix = "const BASE_PAGE_DATA = "
    start = src.index(prefix) + len(prefix)
    end = src.index(";\n\nexport const PAGE_DATA", start)
    pages = json.loads(src[start:end])
    return pages["/login"]["html"]


def section(html: str, section_id: str) -> str:
    match = re.search(
        rf'<section[^>]+id="{re.escape(section_id)}".*?</section>',
        html,
        re.S,
    )
    assert match, f"missing section {section_id}"
    return match.group(0)


def test_choose_plan_is_dedicated_step_after_business_creation():
    html = login_html()
    assert html.index('id="signup"') < html.index('id="createPassword"')
    assert html.index('id="createPassword"') < html.index('id="createBusiness"')
    assert html.index('id="createBusiness"') < html.index('id="chooseSignupPlan"')
    assert 'id="signupPlanGrid"' in section(html, "chooseSignupPlan")


def test_create_business_page_no_longer_embeds_plan_catalogue():
    html = login_html()
    business = section(html, "createBusiness")
    assert 'id="signupPlanGrid"' not in business
    assert 'id="businessSelectedPlanName"' not in business
    assert "Change plan" not in business


def test_business_creation_moves_to_database_backed_plan_step():
    auth = read("frontend 2/public/legacy/js/auth.js")
    assert 'await openSignupPlanStep("POST_BUSINESS",{reset:true})' in auth
    assert 'rawRequest("/subscription-plans")' in auth
    assert 'loadSignupPlans({force=false}' in auth
    assert 'sessionStorage.setItem("smegrow_signup_plan"' in auth


def test_frontend_has_no_fixed_signup_plan_catalogue():
    auth = read("frontend 2/public/legacy/js/auth.js")
    # Plan names may appear elsewhere in the application, but signup does not
    # define a hard-coded plan array. It renders whatever the API returns.
    assert "signupPlans = [];" in auth
    assert "signupPlans.map(plan=>" in auth
    assert "const signupPlans = [" not in auth
    assert "signupPlans=[{" not in auth


def test_subscription_plan_api_reads_postgresql_model_rows():
    router = read("backend/app/domains/subscriptions/plans/router.py")
    repo = read("backend/app/domains/subscriptions/plans/repository.py")
    model = read("backend/app/models/subscription_plan.py")
    public = read("backend/app/security/public_security.py")
    assert 'prefix="/subscription-plans"' in router
    assert "select(SubscriptionPlan)" in repo
    assert '__tablename__ = "subscription_plans"' in model
    assert '("GET", "/api/subscription-plans")' in public


def test_selected_database_plan_is_used_after_business_creation():
    auth = read("frontend 2/public/legacy/js/auth.js")
    assert 'pendingSignupContext=createdContext' in auth
    assert 'await openSignupPlanStep("POST_BUSINESS",{reset:true});' in auth
    assert 'await startNewBusinessSubscription(pendingSignupContext);' in auth
