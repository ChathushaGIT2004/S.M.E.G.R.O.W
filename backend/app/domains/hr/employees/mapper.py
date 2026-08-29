from __future__ import annotations

from typing import Any

from app.domains.hr.employees.schema import EmployeeCreate


def build_role_data(payload: EmployeeCreate) -> dict[str, Any]:
    return {
        "employment": {
            "employee_code": None,
            "designation": payload.designation,
            "department": payload.department,
            "notes": payload.notes,
        },
        "salary": payload.salary.model_dump(mode="json"),
        "overtime": payload.overtime.model_dump(mode="json"),
        "allowances": payload.allowances.model_dump(mode="json"),
        "working": payload.working.model_dump(mode="json"),
    }


def merge_role_data(current: dict | None, section: str, value: dict) -> dict:
    data = dict(current or {})
    data[section] = value
    return data
