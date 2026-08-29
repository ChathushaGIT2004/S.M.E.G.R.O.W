from copy import deepcopy
from uuid import uuid4
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.models.inventory import Inventory
from app.core.media_storage import remove_media_url

from app.domains.inventory.items.activity_service import (
    inventory_activity_service,
)
from app.domains.inventory.items.repository import repository
ALLOWED_INVENTORY_STATUSES = {"ACTIVE", "INACTIVE", "ARCHIVED"}

from app.domains.inventory.items.schema import (
    CurrentPriceRead,
    InventoryCreate,
    InventoryCurrentPriceRead,
    InventoryImagesUpdate,
    InventoryListItemRead,
    InventoryListRead,
    InventoryPriceHistoryRead,
    InventoryPriceUpdate,
    InventoryRead,
    InventoryUpdate,
    PriceHistoryRecord,
)


class InventoryService:

    def _normalize_status(self, value: str | None) -> str:
        status = str(value or "").strip().upper()
        if status not in ALLOWED_INVENTORY_STATUSES:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Inventory status must be ACTIVE, INACTIVE or ARCHIVED."
                ),
            )
        return status


    def _get_or_404(
        self,
        db: Session,
        *,
        inventory_id: int,
        business_id: int,
    ) -> Inventory:

        entity = repository.get_by_id_for_business(
            db,
            inventory_id=inventory_id,
            business_id=business_id,
        )

        if entity is None:
            raise HTTPException(
                status_code=404,
                detail="Inventory item not found.",
            )

        return entity


    def _price_input_to_dict(self, price_input) -> dict:
        return {
            "selling_price": (
                float(price_input.selling_price)
                if price_input.selling_price is not None
                else None
            ),
            "cost_price": (
                float(price_input.cost_price)
                if price_input.cost_price is not None
                else None
            ),
            "wholesale_price": (
                float(price_input.wholesale_price)
                if price_input.wholesale_price is not None
                else None
            ),
            "currency": price_input.currency.upper(),
        }


    def _create_initial_price(
        self,
        price_input,
    ) -> dict | None:

        if price_input is None:
            return None

        now = datetime.now(
            timezone.utc
        ).isoformat()

        current = self._price_input_to_dict(
            price_input
        )

        current["from"] = now

        return {
            "current": current,
            "history": [],
        }


    def _build_new_price_history(
        self,
        existing_price: dict | None,
        new_price_input,
    ) -> dict:

        now = datetime.now(
            timezone.utc
        ).isoformat()

        price_data = deepcopy(
            existing_price
            or {
                "current": None,
                "history": [],
            }
        )

        history = list(
            price_data.get("history")
            or []
        )

        current = price_data.get(
            "current"
        )

        if current:
            old_price = deepcopy(
                current
            )

            old_price["to"] = now

            history.append(
                old_price
            )

        new_current = (
            self._price_input_to_dict(
                new_price_input
            )
        )

        new_current["from"] = now

        return {
            "current": new_current,
            "history": history,
        }


    def _images_to_json(
        self,
        images,
    ) -> list[dict]:

        return [
            image.model_dump(
                mode="json"
            )
            for image in images
        ]


    def _current_price_schema(
        self,
        entity: Inventory,
    ) -> CurrentPriceRead | None:

        price_data = (
            entity.price or {}
        )

        current = price_data.get(
            "current"
        )

        if not current:
            return None

        return CurrentPriceRead.model_validate(
            current
        )


    # ========================================================
    # CREATE
    # ========================================================

    def create(
        self,
        db: Session,
        *,
        payload: InventoryCreate,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        if payload.serial_number:
            duplicate = repository.get_by_serial_for_business(
                db,
                business_id=business_id,
                serial_number=payload.serial_number,
            )

            if duplicate is not None:
                return APIResponse(
                    success=False,
                    message=(
                        "Serial/SKU number "
                        "already exists in this business."
                    ),
                    data=None,
                    error="duplicate_serial_number",
                )

        entity = Inventory(
            business_id=business_id,
            inventory_type=payload.inventory_type.upper(),
            name=payload.name,
            description=payload.description,
            serial_number=payload.serial_number,
            current_stock=payload.current_stock,
            reorder_level=payload.reorder_level,
            price=self._create_initial_price(
                payload.price
            ),
            images=self._images_to_json(
                payload.images
            ),
            production_recipe=payload.production_recipe,
            status=self._normalize_status(payload.status),
            created_by=business_user_id,
            updated_by=business_user_id,
        )

        entity = repository.create(
            db,
            entity,
        )

        inventory_activity_service.write(
            db,
            business_user_id=business_user_id,
            inventory=entity,
            action_type="INVENTORY_CREATE",
            description="Inventory item created.",
            new_value={
                "name": entity.name,
                "inventory_type": entity.inventory_type,
                "current_stock": entity.current_stock,
                "price": entity.price,
                "images": entity.images,
            },
            ip_address=ip_address,
            device_info=device_info,
        )

        db.commit()
        db.refresh(entity)

        return APIResponse(
            success=True,
            message="Inventory item created successfully.",
            data=InventoryRead.model_validate(
                entity
            ),
            error=None,
        )


    # ========================================================
    # GET ONE
    # ========================================================

    def get(
        self,
        db: Session,
        *,
        inventory_id: int,
        business_id: int,
    ) -> APIResponse:

        entity = self._get_or_404(
            db,
            inventory_id=inventory_id,
            business_id=business_id,
        )

        return APIResponse(
            success=True,
            message="Inventory item retrieved successfully.",
            data=InventoryRead.model_validate(
                entity
            ),
            error=None,
        )


    # ========================================================
    # GET ALL
    # CURRENT PRICE ONLY
    # ========================================================

    def get_all(
        self,
        db: Session,
        *,
        business_id: int,
        skip: int = 0,
        limit: int = 100,
        search: str | None = None,
        inventory_type: str | None = None,
        status: str | None = None,
    ) -> APIResponse:

        items = repository.list_by_business(
            db,
            business_id=business_id,
            skip=skip,
            limit=limit,
            search=search,
            inventory_type=inventory_type,
            status=status,
        )

        total = repository.count_by_business(
            db,
            business_id=business_id,
            search=search,
            inventory_type=inventory_type,
            status=status,
        )

        response_items = []

        for item in items:
            response_items.append(
                InventoryListItemRead(
                    inventory_id=item.inventory_id,
                    inventory_type=item.inventory_type,
                    name=item.name,
                    description=item.description,
                    serial_number=item.serial_number,
                    current_stock=item.current_stock,
                    reorder_level=item.reorder_level,
                    average_daily_demand=item.average_daily_demand,
                    predicted_daily_demand=item.predicted_daily_demand,
                    event_adjusted_daily_demand=item.event_adjusted_daily_demand,
                    dynamic_reorder_level=item.dynamic_reorder_level,
                    safety_stock=item.safety_stock,
                    target_stock=item.target_stock,
                    event_target_stock=item.event_target_stock,
                    recommended_order_quantity=item.recommended_order_quantity,
                    event_stock_adjustment=item.event_stock_adjustment,
                    predicted_lead_time_days=item.predicted_lead_time_days,
                    stock_cover_days=item.stock_cover_days,
                    movement_class=item.movement_class,
                    inventory_ai_status=item.inventory_ai_status,
                    next_event_name=item.next_event_name,
                    next_event_date=item.next_event_date,
                    suggested_order_date=item.suggested_order_date,
                    ai_metrics_updated_at=item.ai_metrics_updated_at,
                    current_price=self._current_price_schema(
                        item
                    ),
                    images=item.images or [],
                    status=item.status,
                )
            )

        return APIResponse(
            success=True,
            message="Business inventory retrieved successfully.",
            data=InventoryListRead(
                items=response_items,
                total=total,
                skip=skip,
                limit=limit,
            ),
            error=None,
        )


    # ========================================================
    # GET CURRENT PRICE
    # ========================================================

    def get_current_price(
        self,
        db: Session,
        *,
        inventory_id: int,
        business_id: int,
    ) -> APIResponse:

        entity = self._get_or_404(
            db,
            inventory_id=inventory_id,
            business_id=business_id,
        )

        return APIResponse(
            success=True,
            message="Current price retrieved successfully.",
            data=InventoryCurrentPriceRead(
                inventory_id=entity.inventory_id,
                name=entity.name,
                current_price=self._current_price_schema(
                    entity
                ),
            ),
            error=None,
        )


    # ========================================================
    # GET PRICE HISTORY
    # ========================================================

    def get_price_history(
        self,
        db: Session,
        *,
        inventory_id: int,
        business_id: int,
    ) -> APIResponse:

        entity = self._get_or_404(
            db,
            inventory_id=inventory_id,
            business_id=business_id,
        )

        price_data = (
            entity.price or {}
        )

        history_data = (
            price_data.get("history")
            or []
        )

        history = [
            PriceHistoryRecord.model_validate(
                record
            )
            for record in history_data
        ]

        return APIResponse(
            success=True,
            message="Price history retrieved successfully.",
            data=InventoryPriceHistoryRead(
                inventory_id=entity.inventory_id,
                name=entity.name,
                current_price=self._current_price_schema(
                    entity
                ),
                history=history,
            ),
            error=None,
        )


    # ========================================================
    # UPDATE PRODUCT
    # ========================================================

    def update(
        self,
        db: Session,
        *,
        inventory_id: int,
        payload: InventoryUpdate,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        entity = self._get_or_404(
            db,
            inventory_id=inventory_id,
            business_id=business_id,
        )

        if payload.serial_number:
            duplicate = repository.get_by_serial_for_business(
                db,
                business_id=business_id,
                serial_number=payload.serial_number,
                exclude_inventory_id=entity.inventory_id,
            )

            if duplicate is not None:
                return APIResponse(
                    success=False,
                    message="Serial/SKU already exists.",
                    data=None,
                    error="duplicate_serial_number",
                )

        old_value = {
            "name": entity.name,
            "inventory_type": entity.inventory_type,
            "serial_number": entity.serial_number,
            "reorder_level": entity.reorder_level,
            "images": entity.images,
            "status": entity.status,
        }

        update_data = payload.model_dump(
            exclude_unset=True
        )

        if "images" in update_data:
            if payload.images is None:
                update_data["images"] = []
            else:
                update_data["images"] = self._images_to_json(
                    payload.images
                )

        for field, value in update_data.items():
            if field == "status" and value is not None:
                value = self._normalize_status(value)
            elif field == "inventory_type" and value:
                value = value.upper()

            setattr(
                entity,
                field,
                value,
            )

        entity.updated_by = (
            business_user_id
        )

        repository.update(
            db,
            entity,
        )

        inventory_activity_service.write(
            db,
            business_user_id=business_user_id,
            inventory=entity,
            action_type="INVENTORY_UPDATE",
            description="Inventory item updated.",
            old_value=old_value,
            new_value={
                "name": entity.name,
                "inventory_type": entity.inventory_type,
                "serial_number": entity.serial_number,
                "reorder_level": entity.reorder_level,
                "images": entity.images,
                "status": entity.status,
            },
            ip_address=ip_address,
            device_info=device_info,
        )

        db.commit()
        db.refresh(entity)

        return APIResponse(
            success=True,
            message="Inventory item updated successfully.",
            data=InventoryRead.model_validate(
                entity
            ),
            error=None,
        )


    # ========================================================
    # UPDATE PRICE + ARCHIVE OLD PRICE
    # ========================================================

    def update_price(
        self,
        db: Session,
        *,
        inventory_id: int,
        payload: InventoryPriceUpdate,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        entity = self._get_or_404(
            db,
            inventory_id=inventory_id,
            business_id=business_id,
        )

        old_price = deepcopy(
            entity.price
        )

        entity.price = self._build_new_price_history(
            entity.price,
            payload.price,
        )

        entity.updated_by = (
            business_user_id
        )

        repository.update(
            db,
            entity,
        )

        inventory_activity_service.write(
            db,
            business_user_id=business_user_id,
            inventory=entity,
            action_type="INVENTORY_PRICE_UPDATE",
            description=(
                "Inventory price updated and "
                "previous price archived."
            ),
            old_value={
                "price": old_price
            },
            new_value={
                "price": entity.price
            },
            ip_address=ip_address,
            device_info=device_info,
        )

        db.commit()
        db.refresh(entity)

        return APIResponse(
            success=True,
            message=(
                "Price updated successfully "
                "and previous price archived."
            ),
            data=InventoryCurrentPriceRead(
                inventory_id=entity.inventory_id,
                name=entity.name,
                current_price=self._current_price_schema(
                    entity
                ),
            ),
            error=None,
        )


    # ========================================================
    # UPDATE IMAGES
    # ========================================================

    def update_images(
        self,
        db: Session,
        *,
        inventory_id: int,
        payload: InventoryImagesUpdate,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        entity = self._get_or_404(
            db,
            inventory_id=inventory_id,
            business_id=business_id,
        )

        old_images = deepcopy(
            entity.images
        )

        entity.images = self._images_to_json(
            payload.images
        )

        entity.updated_by = (
            business_user_id
        )

        repository.update(
            db,
            entity,
        )

        inventory_activity_service.write(
            db,
            business_user_id=business_user_id,
            inventory=entity,
            action_type="INVENTORY_IMAGES_UPDATE",
            description="Inventory images updated.",
            old_value={
                "images": old_images
            },
            new_value={
                "images": entity.images
            },
            ip_address=ip_address,
            device_info=device_info,
        )

        db.commit()
        db.refresh(entity)

        return APIResponse(
            success=True,
            message="Images updated successfully.",
            data=InventoryRead.model_validate(
                entity
            ),
            error=None,
        )



    # ========================================================
    # UPLOADED PRODUCT IMAGES
    # ========================================================

    def add_uploaded_image(
        self,
        db: Session,
        *,
        inventory_id: int,
        url: str,
        alt: str | None,
        is_primary: bool,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:
        entity = self._get_or_404(db, inventory_id=inventory_id, business_id=business_id)
        images = list(entity.images or [])
        if len(images) >= 6:
            remove_media_url(url)
            raise HTTPException(status_code=400, detail="A product can have up to 6 images.")

        if is_primary or not any(bool(x.get("is_primary")) for x in images):
            for image in images:
                image["is_primary"] = False
            is_primary = True

        image = {
            "image_id": uuid4().hex,
            "url": url,
            "alt": alt or entity.name,
            "is_primary": bool(is_primary),
        }
        images.append(image)
        entity.images = images
        entity.updated_by = business_user_id
        repository.update(db, entity)
        inventory_activity_service.write(
            db,
            business_user_id=business_user_id,
            inventory=entity,
            action_type="INVENTORY_IMAGE_UPLOAD",
            description="Product image uploaded.",
            new_value={"image": image},
            ip_address=ip_address,
            device_info=device_info,
        )
        db.commit(); db.refresh(entity)
        return APIResponse(
            success=True,
            message="Product image uploaded successfully.",
            data=InventoryRead.model_validate(entity),
            error=None,
        )

    def remove_uploaded_image(
        self,
        db: Session,
        *,
        inventory_id: int,
        image_id: str,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:
        entity = self._get_or_404(db, inventory_id=inventory_id, business_id=business_id)
        images = list(entity.images or [])
        removed = next((x for x in images if str(x.get("image_id")) == str(image_id)), None)
        if removed is None:
            raise HTTPException(status_code=404, detail="Product image not found.")
        images = [x for x in images if str(x.get("image_id")) != str(image_id)]
        if removed.get("is_primary") and images:
            images[0]["is_primary"] = True
        entity.images = images
        entity.updated_by = business_user_id
        repository.update(db, entity)
        inventory_activity_service.write(
            db,
            business_user_id=business_user_id,
            inventory=entity,
            action_type="INVENTORY_IMAGE_DELETE",
            description="Product image removed.",
            old_value={"image": removed},
            ip_address=ip_address,
            device_info=device_info,
        )
        db.commit(); db.refresh(entity)
        remove_media_url(removed.get("url"))
        return APIResponse(
            success=True,
            message="Product image removed successfully.",
            data=InventoryRead.model_validate(entity),
            error=None,
        )

    def set_primary_image(
        self,
        db: Session,
        *,
        inventory_id: int,
        image_id: str,
        business_id: int,
        business_user_id: int,
    ) -> APIResponse:
        entity = self._get_or_404(db, inventory_id=inventory_id, business_id=business_id)
        images = list(entity.images or [])
        found = False
        for image in images:
            selected = str(image.get("image_id")) == str(image_id)
            image["is_primary"] = selected
            found = found or selected
        if not found:
            raise HTTPException(status_code=404, detail="Product image not found.")
        entity.images = images
        entity.updated_by = business_user_id
        db.commit(); db.refresh(entity)
        return APIResponse(success=True, message="Primary product image updated.", data=InventoryRead.model_validate(entity), error=None)

    # ========================================================
    # DELETE
    # ========================================================

    def delete(
        self,
        db: Session,
        *,
        inventory_id: int,
        business_id: int,
        business_user_id: int,
        ip_address: str | None = None,
        device_info: dict | None = None,
    ) -> APIResponse:

        entity = self._get_or_404(
            db,
            inventory_id=inventory_id,
            business_id=business_id,
        )

        inventory_activity_service.write(
            db,
            business_user_id=business_user_id,
            inventory=entity,
            action_type="INVENTORY_DELETE",
            description="Inventory item deleted.",
            old_value={
                "inventory_id": entity.inventory_id,
                "name": entity.name,
                "current_stock": entity.current_stock,
                "price": entity.price,
                "images": entity.images,
            },
            ip_address=ip_address,
            device_info=device_info,
        )

        image_urls = [image.get("url") for image in (entity.images or []) if image.get("url")]

        repository.delete(
            db,
            entity,
        )

        db.commit()
        for image_url in image_urls:
            remove_media_url(image_url)

        return APIResponse(
            success=True,
            message="Inventory item deleted successfully.",
            data=None,
            error=None,
        )


service = InventoryService()
