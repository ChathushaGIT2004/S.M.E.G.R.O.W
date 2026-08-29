from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.models.supplier import Supplier
from app.core.activity import write_activity
from .repository import repository
from .schema import SupplierCreate, SupplierListRead, SupplierRead, SupplierUpdate


class SupplierService:
    def _get(self, db: Session, *, supplier_id: int, business_id: int) -> Supplier:
        entity = repository.get_for_business(db, supplier_id=supplier_id, business_id=business_id)
        if entity is None: raise HTTPException(status_code=404, detail="Supplier not found.")
        return entity

    def create(self, db: Session, *, payload: SupplierCreate, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        entity = Supplier(business_id=business_id, **payload.model_dump(), status="ACTIVE", created_by=business_user_id, updated_by=business_user_id)
        db.add(entity); db.flush()
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="SUPPLIER", action_type="SUPPLIER_CREATE", description="Supplier created.", entity_id=entity.supplier_id, new_value={"supplier_name": entity.supplier_name}, ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(entity)
        return APIResponse(success=True, message="Supplier created successfully.", data=SupplierRead.model_validate(entity), error=None)

    def get(self, db: Session, *, supplier_id: int, business_id: int) -> APIResponse:
        return APIResponse(success=True, message="Supplier retrieved successfully.", data=SupplierRead.model_validate(self._get(db, supplier_id=supplier_id, business_id=business_id)), error=None)

    def list(self, db: Session, *, business_id: int, skip: int, limit: int, search: str | None, category: str | None, status: str | None) -> APIResponse:
        items = repository.list_for_business(db, business_id=business_id, skip=skip, limit=limit, search=search, category=category, status=status)
        total = repository.count_for_business(db, business_id=business_id, search=search, category=category, status=status)
        return APIResponse(success=True, message="Suppliers retrieved successfully.", data=SupplierListRead(items=[SupplierRead.model_validate(x) for x in items], total=total, skip=skip, limit=limit), error=None)

    def update(self, db: Session, *, supplier_id: int, payload: SupplierUpdate, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        entity = self._get(db, supplier_id=supplier_id, business_id=business_id)
        old = {"supplier_name": entity.supplier_name, "status": entity.status}
        for field, value in payload.model_dump(exclude_unset=True).items():
            if field == "status" and value: value = value.upper()
            setattr(entity, field, value)
        entity.updated_by = business_user_id
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="SUPPLIER", action_type="SUPPLIER_UPDATE", description="Supplier updated.", entity_id=entity.supplier_id, old_value=old, new_value=payload.model_dump(exclude_unset=True), ip_address=ip_address, device_info=device_info)
        db.commit(); db.refresh(entity)
        return APIResponse(success=True, message="Supplier updated successfully.", data=SupplierRead.model_validate(entity), error=None)

    def delete(self, db: Session, *, supplier_id: int, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        entity = self._get(db, supplier_id=supplier_id, business_id=business_id)
        entity.status = "INACTIVE"; entity.updated_by = business_user_id
        write_activity(db, business_id=business_id, business_user_id=business_user_id, module_type="SUPPLIER", action_type="SUPPLIER_DEACTIVATE", description="Supplier deactivated.", entity_id=entity.supplier_id, ip_address=ip_address, device_info=device_info)
        db.commit()
        return APIResponse(success=True, message="Supplier deactivated successfully.", data=None, error=None)

service = SupplierService()
