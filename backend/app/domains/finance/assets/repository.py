from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.asset import Asset

class AssetRepository:
    def get_for_business(self,db:Session,*,asset_id:int,business_id:int,lock:bool=False)->Asset|None:
        stmt=select(Asset).where(Asset.asset_id==asset_id,Asset.business_id==business_id)
        if lock: stmt=stmt.with_for_update()
        return db.scalar(stmt)
    def list_for_business(self,db:Session,*,business_id:int,skip:int,limit:int,status:str|None,category:str|None)->list[Asset]:
        stmt=select(Asset).where(Asset.business_id==business_id)
        if status: stmt=stmt.where(Asset.status==status.upper())
        if category: stmt=stmt.where(Asset.category==category)
        return list(db.scalars(stmt.order_by(Asset.asset_id.desc()).offset(skip).limit(limit)).all())
    def count_for_business(self,db:Session,*,business_id:int,status:str|None,category:str|None)->int:
        stmt=select(func.count()).select_from(Asset).where(Asset.business_id==business_id)
        if status: stmt=stmt.where(Asset.status==status.upper())
        if category: stmt=stmt.where(Asset.category==category)
        return int(db.scalar(stmt) or 0)
repository=AssetRepository()
