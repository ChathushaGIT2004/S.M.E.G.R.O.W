from fastapi import APIRouter
from app.domains.hr.dashboard.router import router as dashboard_router
from app.domains.hr.employees.router import router as employee_router
from app.domains.hr.payroll.router import router as payroll_router
from app.domains.hr.requests.router import router as request_router
from app.domains.hr.workforce.router import router as workforce_router

router = APIRouter(prefix="/hr", tags=["HR Management"])
for child in [employee_router, request_router, payroll_router, workforce_router, dashboard_router]:
    router.include_router(child)
