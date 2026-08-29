from fastapi import APIRouter

from app.domains.identity.authentication.router import router as authentication_router
from app.security.router import router as security_router
from app.domains.identity.users.router import router as user_router
from app.domains.business.businesses.router import router as business_router
from app.domains.business.memberships.router import router as business_user_router
from app.domains.business.admin.router import router as business_admin_router
from app.domains.identity.account.router import router as my_account_router
from app.domains.inventory.items.router import router as inventory_router
from app.domains.crm.customers.router import router as customer_router
from app.domains.procurement.suppliers.router import router as supplier_router
from app.domains.procurement.purchase_orders.router import router as purchase_order_router
from app.domains.inventory.stock.router import router as stock_movement_router
from app.domains.sales.documents.router import router as sales_document_router
from app.domains.finance.expenses.router import router as expense_router
from app.domains.finance.transactions.router import router as financial_transaction_router
from app.domains.hr.payroll.legacy_router import router as payroll_router
from app.domains.hr.requests.legacy_router import router as employee_request_router
from app.domains.finance.assets.router import router as asset_router
from app.domains.crm.feedback.router import router as feedback_router
from app.domains.intelligence.insights.router import router as ai_insight_router
from app.domains.intelligence.forecasting.router import router as ai_forecasting_router
from app.domains.business.activity_logs.router import router as activity_log_router
from app.domains.subscriptions.plans.router import router as subscription_plan_router
from app.domains.subscriptions.core.router import router as subscription_router
from app.domains.intelligence.analytics.router import router as analytics_router
from app.domains.intelligence.explanation.router import router as ai_explanation_router
from app.domains.intelligence.automation.router import router as ai_automation_router
from app.domains.accounting.core.router import router as accounting_router
from app.domains.finance.capital.router import router as capital_router
from app.domains.finance.loans.router import router as loans_router
from app.domains.tax.core.router import router as tax_router
from app.domains.crm.core.router import router as crm_router
from app.domains.reporting.notifications.router import router as notification_router
from app.domains.reporting.reports.router import router as report_router
from app.domains.reporting.backups.router import router as backup_router
from app.domains.hr.router import router as hr_router
from app.domains.system_admin.router import router as system_admin_router

api_router = APIRouter()

for child in [
    authentication_router, security_router, user_router, business_router, business_user_router,
    business_admin_router, my_account_router, inventory_router, customer_router, supplier_router,
    purchase_order_router, stock_movement_router, sales_document_router, expense_router,
    financial_transaction_router, payroll_router, employee_request_router, asset_router, feedback_router,
    ai_insight_router, ai_forecasting_router, activity_log_router, subscription_plan_router,
    subscription_router, analytics_router, ai_explanation_router, ai_automation_router,
    accounting_router, capital_router, loans_router, tax_router, crm_router, notification_router,
    report_router, backup_router, hr_router, system_admin_router,
]:
    api_router.include_router(child)
