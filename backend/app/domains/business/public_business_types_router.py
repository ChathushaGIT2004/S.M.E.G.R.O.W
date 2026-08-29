from fastapi import APIRouter

from app.core.api_response import APIResponse
from app.core.business_types import public_business_type_catalog, business_type_rows

router = APIRouter(prefix="/public/business-types", tags=["Public Business Types"])


@router.get("")
def list_business_types():
    return APIResponse(
        success=True,
        message="SMEGROW trained business types retrieved.",
        data=public_business_type_catalog(),
        error=None,
    )


@router.get("/{code}")
def get_business_type(code: str):
    code = str(code or "").upper().strip()
    item = next((x for x in business_type_rows() if str(x.get("code", "")).upper() == code), None)
    if item is None:
        return APIResponse(success=False, message="Business type not found.", data=None, error="not_found")
    return APIResponse(success=True, message="Business type retrieved.", data=item, error=None)
