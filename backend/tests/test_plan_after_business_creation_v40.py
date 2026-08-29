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
    match = re.search(rf'<section[^>]+id="{re.escape(section_id)}".*?</section>', html, re.S)
    assert match, f"missing section {section_id}"
    return match.group(0)


def test_visual_order_is_signup_password_business_plan():
    html = login_html()
    assert html.index('id="signup"') < html.index('id="createPassword"')
    assert html.index('id="createPassword"') < html.index('id="createBusiness"')
    assert html.index('id="createBusiness"') < html.index('id="chooseSignupPlan"')


def test_business_page_has_no_plan_selection_or_summary():
    business = section(login_html(), "createBusiness")
    assert 'id="signupPlanGrid"' not in business
    assert 'businessSelectedPlanSummary' not in business
    assert 'businessSelectedPlanName' not in business
    assert 'Business name' in business


def test_business_is_created_before_plan_step_opens():
    auth = read("frontend 2/public/legacy/js/auth.js")
    create_pos = auth.index('async function createBusiness()')
    plan_pos = auth.index('await openSignupPlanStep("POST_BUSINESS",{reset:true});', create_pos)
    post_pos = auth.index('rawRequest("/business",{method:"POST"', create_pos)
    assert post_pos < plan_pos
    assert 'Choose a subscription plan before creating the business.' not in auth[create_pos:create_pos+2200]


def test_signup_goes_account_then_password_without_plan():
    auth = read("frontend 2/public/legacy/js/auth.js")
    user_block = auth[auth.index('async function createUser()'):auth.index('async function createCredential()')]
    assert 'showAuth("createPassword",2)' in user_block
    assert 'openSignupPlanStep("POST_SIGNUP"' not in user_block


def test_plan_catalogue_remains_database_backed():
    auth = read("frontend 2/public/legacy/js/auth.js")
    repo = read("backend/app/domains/subscriptions/plans/repository.py")
    model = read("backend/app/models/subscription_plan.py")
    assert 'rawRequest("/subscription-plans")' in auth
    assert 'signupPlans.map(plan=>' in auth
    assert 'select(SubscriptionPlan)' in repo
    assert '__tablename__ = "subscription_plans"' in model
    assert 'const signupPlans = [' not in auth


def test_owner_cannot_enter_workspace_without_active_subscription():
    auth = read("frontend 2/public/legacy/js/auth.js")
    flow = auth[auth.index('async function maybeRunOpeningFinancialSetup'):auth.index('async function selectBusiness')]
    assert 'rawRequest("/subscriptions/current"' in flow
    assert 'if(!currentSubscription?.subscription)' in flow
    assert 'openSignupPlanStep("POST_BUSINESS"' in flow


def test_checkout_cancel_returns_to_plan_not_dashboard():
    auth = read("frontend 2/public/legacy/js/auth.js")
    block = auth[auth.index('async function finishSubscriptionLater()'):auth.index('async function createBusiness()')]
    assert 'openSignupPlanStep("POST_BUSINESS"' in block
    assert 'maybeRunOpeningFinancialSetup' not in block
