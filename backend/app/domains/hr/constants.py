from __future__ import annotations

BUSINESS_ROLES = ("OWNER", "PARTNER", "EMPLOYEE")

EMPLOYMENT_TYPES = (
    "FULL_TIME",
    "PART_TIME",
    "DAILY_WAGE",
    "DAILY_WORKER",  # backward-compatible legacy value
    "HOURLY_WORKER",
    "CONTRACT",
    "TEMPORARY",
    "INTERN",
)

PAY_TYPES = ("MONTHLY", "DAILY", "HOURLY")

# Employee profiles exposed by Business Administration. Existing profiles are
# retained, while Cashier/Manager/Accountant make owner setup easier.
PERMISSION_PROFILES = (
    "BASIC",
    "SALES",
    "INVENTORY",
    "SALES_INVENTORY",
    "CASHIER",
    "FINANCE_ASSISTANT",
    "ACCOUNTANT",
    "MANAGER",
    "SUPERVISOR",
    "CUSTOM",
)

PARTNER_PERMISSION_PROFILES = (
    "OPERATIONAL_PARTNER",
    "FINANCIAL_PARTNER",
    "FULL_PARTNER",
    "CUSTOM",
)

EMPLOYEE_STATUSES = (
    "INVITED",
    "ACTIVE",
    "INACTIVE",
    "SUSPENDED",
    "RESIGNED",
    "TERMINATED",
    "REMOVED",
)

MEMBERSHIP_STATUSES = (
    "INVITED",
    "ACTIVE",
    "SUSPENDED",
    "REMOVED",
    "RESIGNED",
    "TERMINATED",
    "INACTIVE",
)

REQUEST_TYPES = (
    "LEAVE",
    "OVERTIME",
    "SALARY_ADVANCE",
    "REIMBURSEMENT",
    "SHIFT_CHANGE",
    "WORK_FROM_HOME",
    "GENERAL",
)

EMPLOYMENT_TYPE_DEFAULTS = {
    "FULL_TIME": {"pay_type": "MONTHLY", "overtime_enabled": True, "suggested_days_per_week": 5},
    "PART_TIME": {"pay_type": "HOURLY", "overtime_enabled": True, "suggested_days_per_week": None},
    "DAILY_WAGE": {"pay_type": "DAILY", "overtime_enabled": True, "suggested_days_per_week": None},
    "DAILY_WORKER": {"pay_type": "DAILY", "overtime_enabled": True, "suggested_days_per_week": None},
    "HOURLY_WORKER": {"pay_type": "HOURLY", "overtime_enabled": True, "suggested_days_per_week": None},
    "CONTRACT": {"pay_type": "MONTHLY", "overtime_enabled": False, "suggested_days_per_week": None},
    "TEMPORARY": {"pay_type": "DAILY", "overtime_enabled": True, "suggested_days_per_week": None},
    "INTERN": {"pay_type": "MONTHLY", "overtime_enabled": False, "suggested_days_per_week": 5},
}
