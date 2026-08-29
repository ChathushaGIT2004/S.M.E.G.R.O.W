from __future__ import annotations

from typing import Any

from app.core.platform_catalog import assignable_permissions as catalog_assignable_permissions, role_profiles as catalog_role_profiles


# Personal account capabilities are always available to an active Partner/Employee.
# Owners already receive full access through the OWNER role. They are intentionally
# not assignable/removable from Business Administration permission overrides.
MEMBER_SELF_PERMISSIONS = {
    "MY_ACCOUNT_READ",
    "MY_ACCOUNT_UPDATE",
    "MY_ACCOUNT_CREATE",
    "MY_ACCOUNT_DELETE",
}

# Personal HR access inherited by every employee account.
BASIC_EMPLOYEE_PERMISSIONS = set(MEMBER_SELF_PERMISSIONS) | {
    "HR_CONFIG_READ",
    "HR_EMPLOYEES_SELF_READ",
    "HR_REQUESTS_READ",
    "HR_REQUESTS_CREATE",
    "HR_REQUESTS_UPDATE",
    "HR_REQUESTS_DELETE",
    "HR_PAYROLL_SELF_READ",
    "NOTIFICATIONS_READ",
    "NOTIFICATIONS_UPDATE",
    "REPORTS_READ",
}

EMPLOYEE_PERMISSION_PROFILES: dict[str, set[str]] = {
    "BASIC": set(BASIC_EMPLOYEE_PERMISSIONS),
    "SALES": BASIC_EMPLOYEE_PERMISSIONS | {
        "SALES_DOCUMENTS_READ", "SALES_DOCUMENTS_CREATE", "SALES_DOCUMENTS_UPDATE",
        "SALES_DOCUMENTS_ISSUE", "CUSTOMERS_READ", "CUSTOMERS_CREATE", "CUSTOMERS_UPDATE",
        "INVENTORIES_READ", "CRM_READ", "CRM_CREATE",
    },
    "INVENTORY": BASIC_EMPLOYEE_PERMISSIONS | {
        "INVENTORIES_READ", "INVENTORIES_CREATE", "INVENTORIES_UPDATE",
        "SUPPLIERS_READ", "STOCK_MOVEMENTS_READ", "STOCK_MOVEMENTS_CREATE",
    },
    "SALES_INVENTORY": BASIC_EMPLOYEE_PERMISSIONS | {
        "SALES_DOCUMENTS_READ", "SALES_DOCUMENTS_CREATE", "SALES_DOCUMENTS_UPDATE",
        "SALES_DOCUMENTS_ISSUE", "CUSTOMERS_READ", "CUSTOMERS_CREATE", "CUSTOMERS_UPDATE",
        "INVENTORIES_READ", "INVENTORIES_CREATE", "INVENTORIES_UPDATE",
        "SUPPLIERS_READ", "STOCK_MOVEMENTS_READ", "STOCK_MOVEMENTS_CREATE",
        "CRM_READ", "CRM_CREATE",
    },
    "CASHIER": BASIC_EMPLOYEE_PERMISSIONS | {
        "SALES_DOCUMENTS_READ", "SALES_DOCUMENTS_CREATE", "SALES_DOCUMENTS_UPDATE",
        "SALES_DOCUMENTS_ISSUE", "SALES_DOCUMENTS_PAYMENT",
        "CUSTOMERS_READ", "CUSTOMERS_CREATE", "INVENTORIES_READ",
    },
    "FINANCE_ASSISTANT": BASIC_EMPLOYEE_PERMISSIONS | {
        "BUSINESS_READ", "SALES_DOCUMENTS_READ", "CUSTOMERS_READ", "SUPPLIERS_READ",
        "EXPENSES_READ", "EXPENSES_CREATE", "EXPENSES_UPDATE",
        "FINANCIAL_TRANSACTIONS_READ", "ACCOUNTING_READ", "REPORTS_READ",
    },
    "ACCOUNTANT": BASIC_EMPLOYEE_PERMISSIONS | {
        "BUSINESS_READ", "CUSTOMERS_READ", "SUPPLIERS_READ", "INVENTORIES_READ",
        "SALES_DOCUMENTS_READ", "SALES_DOCUMENTS_PAYMENT",
        "EXPENSES_READ", "EXPENSES_CREATE", "EXPENSES_UPDATE", "EXPENSES_APPROVE", "EXPENSES_PAY",
        "FINANCIAL_TRANSACTIONS_READ", "FINANCIAL_TRANSACTIONS_CREATE",
        "ACCOUNTING_READ", "ACCOUNTING_CREATE", "ACCOUNTING_UPDATE", "ACCOUNTING_CONFIRM",
        "ASSETS_READ", "TAXES_READ", "TAX_PAYMENT_RECORDS_READ", "REPORTS_READ", "REPORTS_CREATE",
    },
    "MANAGER": BASIC_EMPLOYEE_PERMISSIONS | {
        "BUSINESS_READ", "BUSINESS_ADMIN_READ", "HR_EMPLOYEES_READ", "HR_REQUESTS_REVIEW",
        "SALES_DOCUMENTS_READ", "SALES_DOCUMENTS_CREATE", "SALES_DOCUMENTS_UPDATE", "SALES_DOCUMENTS_ISSUE",
        "INVENTORIES_READ", "INVENTORIES_CREATE", "INVENTORIES_UPDATE",
        "CUSTOMERS_READ", "CUSTOMERS_CREATE", "CUSTOMERS_UPDATE",
        "SUPPLIERS_READ", "SUPPLIERS_CREATE", "SUPPLIERS_UPDATE",
        "EXPENSES_READ", "EXPENSES_CREATE", "REPORTS_READ", "ANALYTICS_READ", "AI_INSIGHTS_READ",
        "CRM_READ", "CRM_CREATE", "CRM_UPDATE",
    },
    "SUPERVISOR": BASIC_EMPLOYEE_PERMISSIONS | {
        "BUSINESS_READ", "BUSINESS_ADMIN_READ", "HR_EMPLOYEES_READ", "HR_REQUESTS_REVIEW",
        "SALES_DOCUMENTS_READ", "INVENTORIES_READ", "CUSTOMERS_READ", "SUPPLIERS_READ",
        "CRM_READ", "ANALYTICS_READ",
    },
    "CUSTOM": set(BASIC_EMPLOYEE_PERMISSIONS),
}

# Partner profiles intentionally exclude owner-only security operations such as
# deleting/deactivating the business, subscriptions, backup restore, primary
# ownership transfer and owner membership administration.
PARTNER_PERMISSION_PROFILES: dict[str, set[str]] = {
    "OPERATIONAL_PARTNER": {
        "BUSINESS_READ", "BUSINESS_ADMIN_READ",
        "SALES_DOCUMENTS_READ", "SALES_DOCUMENTS_CREATE", "SALES_DOCUMENTS_UPDATE",
        "SALES_DOCUMENTS_DELETE", "SALES_DOCUMENTS_ISSUE", "SALES_DOCUMENTS_CANCEL", "SALES_DOCUMENTS_PAYMENT",
        "INVENTORIES_READ", "INVENTORIES_CREATE", "INVENTORIES_UPDATE", "INVENTORIES_DELETE",
        "CUSTOMERS_READ", "CUSTOMERS_CREATE", "CUSTOMERS_UPDATE", "CUSTOMERS_DELETE",
        "SUPPLIERS_READ", "SUPPLIERS_CREATE", "SUPPLIERS_UPDATE",
        "STOCK_MOVEMENTS_READ", "STOCK_MOVEMENTS_CREATE", "CRM_READ", "CRM_CREATE", "CRM_UPDATE",
        "EXPENSES_READ", "EXPENSES_CREATE", "REPORTS_READ", "ANALYTICS_READ", "AI_INSIGHTS_READ",
        "NOTIFICATIONS_READ", "NOTIFICATIONS_UPDATE", "HR_EMPLOYEES_READ",
    },
    "FINANCIAL_PARTNER": {
        "BUSINESS_READ", "BUSINESS_ADMIN_READ", "SALES_DOCUMENTS_READ", "SALES_DOCUMENTS_PAYMENT",
        "CUSTOMERS_READ", "SUPPLIERS_READ", "INVENTORIES_READ",
        "EXPENSES_READ", "EXPENSES_CREATE", "EXPENSES_UPDATE", "EXPENSES_APPROVE", "EXPENSES_PAY",
        "FINANCIAL_TRANSACTIONS_READ", "FINANCIAL_TRANSACTIONS_CREATE", "FINANCIAL_TRANSACTIONS_REVERSE",
        "ACCOUNTING_READ", "ACCOUNTING_CREATE", "ACCOUNTING_UPDATE", "ACCOUNTING_CONFIRM", "ACCOUNTING_REJECT",
        "ASSETS_READ", "ASSETS_CREATE", "ASSETS_UPDATE", "ASSETS_DEPRECIATE", "ASSETS_DISPOSE",
        "TAXES_READ", "TAXES_CREATE", "TAXES_UPDATE", "TAX_PAYMENT_RECORDS_READ", "TAX_PAYMENT_RECORDS_PAY",
        "CAPITAL_READ", "LOANS_READ", "REPORTS_READ", "REPORTS_CREATE", "ANALYTICS_READ", "AI_INSIGHTS_READ",
        "PAYROLLS_READ", "HR_EMPLOYEES_READ", "NOTIFICATIONS_READ", "NOTIFICATIONS_UPDATE",
    },
    "FULL_PARTNER": {
        "BUSINESS_READ", "BUSINESS_UPDATE", "BUSINESS_ADMIN_READ",
        "INVENTORIES_READ", "INVENTORIES_CREATE", "INVENTORIES_UPDATE", "INVENTORIES_DELETE",
        "CUSTOMERS_READ", "CUSTOMERS_CREATE", "CUSTOMERS_UPDATE", "CUSTOMERS_DELETE",
        "SUPPLIERS_READ", "SUPPLIERS_CREATE", "SUPPLIERS_UPDATE",
        "STOCK_MOVEMENTS_READ", "STOCK_MOVEMENTS_CREATE",
        "SALES_DOCUMENTS_READ", "SALES_DOCUMENTS_CREATE", "SALES_DOCUMENTS_UPDATE", "SALES_DOCUMENTS_DELETE",
        "SALES_DOCUMENTS_ISSUE", "SALES_DOCUMENTS_CANCEL", "SALES_DOCUMENTS_PAYMENT",
        "EXPENSES_READ", "EXPENSES_CREATE", "EXPENSES_UPDATE", "EXPENSES_DELETE", "EXPENSES_APPROVE", "EXPENSES_PAY",
        "FINANCIAL_TRANSACTIONS_READ", "FINANCIAL_TRANSACTIONS_CREATE", "FINANCIAL_TRANSACTIONS_REVERSE",
        "ACCOUNTING_READ", "ACCOUNTING_CREATE", "ACCOUNTING_UPDATE", "ACCOUNTING_CONFIRM", "ACCOUNTING_REJECT",
        "PAYROLLS_READ", "PAYROLLS_CREATE", "PAYROLLS_APPROVE", "PAYROLLS_PAY",
        "EMPLOYEE_REQUESTS_READ", "EMPLOYEE_REQUESTS_REVIEW", "HR_EMPLOYEES_READ", "HR_PAYROLL_READ",
        "ASSETS_READ", "ASSETS_CREATE", "ASSETS_UPDATE", "ASSETS_DEPRECIATE", "ASSETS_DISPOSE",
        "TAXES_READ", "TAXES_CREATE", "TAXES_UPDATE", "TAXES_DELETE", "TAX_PAYMENT_RECORDS_READ", "TAX_PAYMENT_RECORDS_PAY",
        "FEEDBACKS_READ", "AI_INSIGHTS_READ", "AI_FORECASTING_CREATE", "ANALYTICS_READ",
        "CAPITAL_READ", "CAPITAL_CREATE", "LOANS_READ", "LOANS_CREATE", "LOANS_PAY",
        "CRM_READ", "CRM_CREATE", "CRM_UPDATE", "NOTIFICATIONS_READ", "NOTIFICATIONS_UPDATE",
        "REPORTS_READ", "REPORTS_CREATE", "ACTIVITY_LOGS_READ",
    },
    "CUSTOM": {"BUSINESS_READ", "BUSINESS_ADMIN_READ", "NOTIFICATIONS_READ"},
}

# Every Partner also keeps access to their own account, payments, requests and messages.
for _profile_permissions in PARTNER_PERMISSION_PROFILES.values():
    _profile_permissions.update(MEMBER_SELF_PERMISSIONS)

# Explicitly owner-only capabilities. They are never accepted as partner or
# employee overrides, even if a caller attempts to submit them manually.
OWNER_ONLY_PERMISSIONS = {
    "BUSINESS_DELETE", "BUSINESS_ADMIN_CREATE", "BUSINESS_ADMIN_UPDATE", "BUSINESS_ADMIN_DELETE",
    "SUBSCRIPTIONS_CREATE", "SUBSCRIPTIONS_UPDATE", "SUBSCRIPTIONS_CANCEL",
    "BACKUP_CREATE", "BACKUP_UPDATE", "BACKUP_DELETE",
    "SECURITY_CREATE", "SECURITY_UPDATE", "SECURITY_DELETE",
}

ASSIGNABLE_EMPLOYEE_PERMISSIONS = set().union(*EMPLOYEE_PERMISSION_PROFILES.values()) | {
    "INVENTORIES_DELETE", "SUPPLIERS_CREATE", "SUPPLIERS_UPDATE", "CUSTOMERS_DELETE",
    "SALES_DOCUMENTS_DELETE", "SALES_DOCUMENTS_CANCEL", "FEEDBACKS_READ", "FEEDBACKS_CREATE",
    "EXPENSES_DELETE", "REPORTS_CREATE", "AI_FORECASTING_CREATE", "HR_WORKFORCE_READ",
}
ASSIGNABLE_EMPLOYEE_PERMISSIONS -= OWNER_ONLY_PERMISSIONS
ASSIGNABLE_EMPLOYEE_PERMISSIONS -= MEMBER_SELF_PERMISSIONS

ASSIGNABLE_PARTNER_PERMISSIONS = set().union(*PARTNER_PERMISSION_PROFILES.values())
ASSIGNABLE_PARTNER_PERMISSIONS -= OWNER_ONLY_PERMISSIONS
ASSIGNABLE_PARTNER_PERMISSIONS -= MEMBER_SELF_PERMISSIONS


def normalize_overrides(overrides: dict[str, Any] | None, *, role: str = "EMPLOYEE") -> dict[str, bool]:
    if not overrides:
        return {}
    role = str(role or "EMPLOYEE").upper()
    dynamic_allowed = catalog_assignable_permissions(role)
    allowed = dynamic_allowed or (ASSIGNABLE_PARTNER_PERMISSIONS if role == "PARTNER" else ASSIGNABLE_EMPLOYEE_PERMISSIONS)
    normalized: dict[str, bool] = {}
    invalid: list[str] = []
    for key, value in overrides.items():
        permission = str(key).upper().strip()
        if permission not in allowed:
            invalid.append(permission)
            continue
        normalized[permission] = bool(value)
    if invalid:
        raise ValueError("Unsupported permission override(s): " + ", ".join(sorted(invalid)))
    return normalized


def resolve_employee_permissions(profile: str | None, overrides: dict[str, Any] | None = None) -> set[str]:
    profile_name = str(profile or "BASIC").upper()
    profiles = catalog_role_profiles("EMPLOYEE") or EMPLOYEE_PERMISSION_PROFILES
    base = set(profiles.get(profile_name, profiles.get("BASIC", BASIC_EMPLOYEE_PERMISSIONS)))
    for permission, allowed in normalize_overrides(overrides, role="EMPLOYEE").items():
        if allowed: base.add(permission)
        else: base.discard(permission)
    return base


def resolve_partner_permissions(profile: str | None, overrides: dict[str, Any] | None = None) -> set[str]:
    profile_name = str(profile or "OPERATIONAL_PARTNER").upper()
    profiles = catalog_role_profiles("PARTNER") or PARTNER_PERMISSION_PROFILES
    base = set(profiles.get(profile_name, profiles.get("OPERATIONAL_PARTNER", set())))
    for permission, allowed in normalize_overrides(overrides, role="PARTNER").items():
        if allowed: base.add(permission)
        else: base.discard(permission)
    return base


def resolve_member_permissions(role: str | None, profile: str | None, overrides: dict[str, Any] | None = None) -> set[str]:
    role_name = str(role or "").upper()
    if role_name == "OWNER":
        return {"*"}
    if role_name == "PARTNER":
        return resolve_partner_permissions(profile, overrides)
    if role_name == "EMPLOYEE":
        return resolve_employee_permissions(profile, overrides)
    return set()


def permission_profile_catalog(role: str = "EMPLOYEE") -> dict[str, list[str]]:
    role_name = str(role).upper()
    fallback = PARTNER_PERMISSION_PROFILES if role_name == "PARTNER" else EMPLOYEE_PERMISSION_PROFILES
    source = catalog_role_profiles(role_name) or fallback
    return {name: sorted(values) for name, values in source.items()}


def assignable_permission_catalog(role: str = "EMPLOYEE") -> set[str]:
    role_name = str(role).upper()
    dynamic = catalog_assignable_permissions(role_name)
    if dynamic:
        return dynamic
    return set(ASSIGNABLE_PARTNER_PERMISSIONS if role_name == "PARTNER" else ASSIGNABLE_EMPLOYEE_PERMISSIONS)
