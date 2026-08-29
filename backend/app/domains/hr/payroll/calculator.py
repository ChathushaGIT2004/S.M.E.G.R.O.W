from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
ZERO = Decimal("0")


def D(value) -> Decimal:
    return Decimal(str(value or 0))


def money(value) -> Decimal:
    return D(value).quantize(CENT, rounding=ROUND_HALF_UP)


def _other_allowances(allowances: dict) -> Decimal:
    total = ZERO
    for item in allowances.get("other") or []:
        if isinstance(item, dict):
            total += D(item.get("amount"))
    return total


def calculate_payroll(
    *,
    role_data: dict,
    units_worked: Decimal | None,
    overtime_hours: Decimal,
    manual_bonus_pay: Decimal,
    commission_pay: Decimal,
    deduction_pay: Decimal,
) -> dict:
    salary = dict(role_data.get("salary") or {})
    overtime = dict(role_data.get("overtime") or {})
    allowances = dict(role_data.get("allowances") or {})

    pay_type = str(salary.get("pay_type") or "").upper()
    if pay_type not in {"MONTHLY", "DAILY", "HOURLY"}:
        raise ValueError("Employee salary configuration has an invalid pay_type.")

    if pay_type == "MONTHLY":
        basic_pay = D(salary.get("basic_salary"))
        effective_units = None
    elif pay_type == "DAILY":
        if units_worked is None:
            raise ValueError("units_worked (days) is required for DAILY employees.")
        basic_pay = D(salary.get("daily_rate")) * D(units_worked)
        effective_units = D(units_worked)
    else:
        if units_worked is None:
            raise ValueError("units_worked (hours) is required for HOURLY employees.")
        basic_pay = D(salary.get("hourly_rate")) * D(units_worked)
        effective_units = D(units_worked)

    overtime_enabled = bool(overtime.get("enabled", False))
    overtime_rate = D(overtime.get("hourly_rate")) if overtime_enabled else ZERO
    overtime_pay = D(overtime_hours) * overtime_rate

    attendance_pay = D(allowances.get("attendance"))
    non_attendance_allowances = (
        D(allowances.get("transport"))
        + D(allowances.get("meal"))
        + _other_allowances(allowances)
    )

    # Existing Payroll has one bonus column. Non-attendance recurring allowances
    # are grouped there while payroll_data keeps their detailed breakdown.
    combined_bonus = non_attendance_allowances + D(manual_bonus_pay)
    gross = (
        basic_pay
        + overtime_pay
        + attendance_pay
        + combined_bonus
        + D(commission_pay)
    )
    total = gross - D(deduction_pay)
    if total < ZERO:
        raise ValueError("Payroll deductions cannot exceed gross pay.")

    return {
        "pay_type": pay_type,
        "units_worked": effective_units,
        "overtime_hours": money(overtime_hours),
        "basic_pay": money(basic_pay),
        "overtime_pay": money(overtime_pay),
        "attendance_pay": money(attendance_pay),
        "allowance_pay": money(non_attendance_allowances),
        "manual_bonus_pay": money(manual_bonus_pay),
        "combined_bonus_pay": money(combined_bonus),
        "commission_pay": money(commission_pay),
        "deduction_pay": money(deduction_pay),
        "gross_pay": money(gross),
        "total_pay": money(total),
        "source": {
            "salary": salary,
            "overtime": overtime,
            "allowances": allowances,
        },
    }
