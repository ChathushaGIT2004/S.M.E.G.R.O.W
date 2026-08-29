from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.core.session import get_db

from app.domains.inventory.items.schema import (
    InventoryCreate,
    InventoryCurrentPriceRead,
    InventoryImagesUpdate,
    InventoryListRead,
    InventoryPriceHistoryRead,
    InventoryPriceUpdate,
    InventoryRead,
    InventoryUpdate,
)
from app.domains.inventory.items.service import service
from app.core.media_storage import save_image_upload


router = APIRouter(
    prefix="/inventories",
    tags=["Inventory"],
)


def request_meta(
    request: Request,
) -> tuple[str | None, dict]:

    ip_address = (
        request.client.host
        if request.client
        else None
    )

    device_info = {
        "user_agent": request.headers.get(
            "user-agent"
        )
    }

    return ip_address, device_info


def current_business_context(
    request: Request,
) -> tuple[int, int]:

    business_user = (
        request.state.business_user
    )

    if business_user is None:
        raise HTTPException(
            status_code=403,
            detail="Active business context required.",
        )

    return (
        business_user.business_id,
        business_user.business_user_id,
    )


@router.post(
    "",
    response_model=APIResponse[InventoryRead],
)
def create_inventory(
    payload: InventoryCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id = (
        current_business_context(request)
    )

    ip_address, device_info = (
        request_meta(request)
    )

    return service.create(
        db,
        payload=payload,
        business_id=business_id,
        business_user_id=business_user_id,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.get(
    "",
    response_model=APIResponse[InventoryListRead],
)
def get_all_inventory(
    request: Request,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    search: str | None = Query(None),
    inventory_type: str | None = Query(None),
    status: str | None = Query(None),
    db: Session = Depends(get_db),
):
    business_id, _ = (
        current_business_context(request)
    )

    return service.get_all(
        db,
        business_id=business_id,
        skip=skip,
        limit=limit,
        search=search,
        inventory_type=inventory_type,
        status=status,
    )


@router.get(
    "/{inventory_id}/price",
    response_model=APIResponse[InventoryCurrentPriceRead],
)
def get_current_price(
    inventory_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, _ = (
        current_business_context(request)
    )

    return service.get_current_price(
        db,
        inventory_id=inventory_id,
        business_id=business_id,
    )


@router.get(
    "/{inventory_id}/price-history",
    response_model=APIResponse[InventoryPriceHistoryRead],
)
def get_price_history(
    inventory_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, _ = (
        current_business_context(request)
    )

    return service.get_price_history(
        db,
        inventory_id=inventory_id,
        business_id=business_id,
    )


@router.patch(
    "/{inventory_id}/price",
    response_model=APIResponse[InventoryCurrentPriceRead],
)
def update_price(
    inventory_id: int,
    payload: InventoryPriceUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id = (
        current_business_context(request)
    )

    ip_address, device_info = (
        request_meta(request)
    )

    return service.update_price(
        db,
        inventory_id=inventory_id,
        payload=payload,
        business_id=business_id,
        business_user_id=business_user_id,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.patch(
    "/{inventory_id}/images",
    response_model=APIResponse[InventoryRead],
)
def update_images(
    inventory_id: int,
    payload: InventoryImagesUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id = (
        current_business_context(request)
    )

    ip_address, device_info = (
        request_meta(request)
    )

    return service.update_images(
        db,
        inventory_id=inventory_id,
        payload=payload,
        business_id=business_id,
        business_user_id=business_user_id,
        ip_address=ip_address,
        device_info=device_info,
    )



@router.post("/{inventory_id}/images/upload", response_model=APIResponse[InventoryRead])
async def upload_inventory_image(
    inventory_id: int,
    request: Request,
    file: UploadFile = File(...),
    alt: str | None = Form(default=None),
    is_primary: bool = Form(default=False),
    db: Session = Depends(get_db),
):
    business_id, business_user_id = current_business_context(request)
    ip_address, device_info = request_meta(request)
    url = await save_image_upload(
        file,
        relative_dir=f"businesses/{business_id}/products/{inventory_id}",
        stem="product",
    )
    return service.add_uploaded_image(
        db,
        inventory_id=inventory_id,
        url=url,
        alt=alt,
        is_primary=is_primary,
        business_id=business_id,
        business_user_id=business_user_id,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.delete("/{inventory_id}/images/{image_id}", response_model=APIResponse[InventoryRead])
def delete_inventory_image(
    inventory_id: int,
    image_id: str,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id = current_business_context(request)
    ip_address, device_info = request_meta(request)
    return service.remove_uploaded_image(
        db,
        inventory_id=inventory_id,
        image_id=image_id,
        business_id=business_id,
        business_user_id=business_user_id,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.post("/{inventory_id}/images/{image_id}/primary", response_model=APIResponse[InventoryRead])
def set_primary_inventory_image(
    inventory_id: int,
    image_id: str,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id = current_business_context(request)
    return service.set_primary_image(
        db,
        inventory_id=inventory_id,
        image_id=image_id,
        business_id=business_id,
        business_user_id=business_user_id,
    )


@router.get(
    "/{inventory_id}",
    response_model=APIResponse[InventoryRead],
)
def get_inventory(
    inventory_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, _ = (
        current_business_context(request)
    )

    return service.get(
        db,
        inventory_id=inventory_id,
        business_id=business_id,
    )


@router.patch(
    "/{inventory_id}",
    response_model=APIResponse[InventoryRead],
)
def update_inventory(
    inventory_id: int,
    payload: InventoryUpdate,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id = (
        current_business_context(request)
    )

    ip_address, device_info = (
        request_meta(request)
    )

    return service.update(
        db,
        inventory_id=inventory_id,
        payload=payload,
        business_id=business_id,
        business_user_id=business_user_id,
        ip_address=ip_address,
        device_info=device_info,
    )


@router.delete(
    "/{inventory_id}",
    response_model=APIResponse[None],
)
def delete_inventory(
    inventory_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    business_id, business_user_id = (
        current_business_context(request)
    )

    ip_address, device_info = (
        request_meta(request)
    )

    return service.delete(
        db,
        inventory_id=inventory_id,
        business_id=business_id,
        business_user_id=business_user_id,
        ip_address=ip_address,
        device_info=device_info,
    )
