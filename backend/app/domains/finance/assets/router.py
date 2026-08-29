from fastapi import APIRouter,Depends,Query,Request
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.core.session import get_db
from app.core.business_context import business_context, request_meta
from app.domains.finance.assets.schema import AssetCreate,AssetDepreciateRequest,AssetDisposeRequest,AssetListRead,AssetRead,AssetUpdate
from app.domains.finance.assets.service import service
router=APIRouter(prefix="/assets",tags=["Assets"])
def c(r): b,u,_=business_context(r);ip,d=request_meta(r);return b,u,ip,d
@router.post("",response_model=APIResponse[AssetRead])
def create_asset(payload:AssetCreate,request:Request,db:Session=Depends(get_db)): b,u,ip,d=c(request);return service.create(db,payload=payload,business_id=b,business_user_id=u,ip_address=ip,device_info=d)
@router.get("",response_model=APIResponse[AssetListRead])
def list_assets(request:Request,skip:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=500),status:str|None=None,category:str|None=None,db:Session=Depends(get_db)): b,_,_,_=c(request);return service.list(db,business_id=b,skip=skip,limit=limit,status=status,category=category)
@router.get("/{asset_id}",response_model=APIResponse[AssetRead])
def get_asset(asset_id:int,request:Request,db:Session=Depends(get_db)): b,_,_,_=c(request);return service.get(db,asset_id=asset_id,business_id=b)
@router.patch("/{asset_id}",response_model=APIResponse[AssetRead])
def update_asset(asset_id:int,payload:AssetUpdate,request:Request,db:Session=Depends(get_db)): b,u,ip,d=c(request);return service.update(db,asset_id=asset_id,payload=payload,business_id=b,business_user_id=u,ip_address=ip,device_info=d)
@router.post("/{asset_id}/depreciate",response_model=APIResponse[AssetRead])
def depreciate_asset(asset_id:int,payload:AssetDepreciateRequest,request:Request,db:Session=Depends(get_db)): b,u,ip,d=c(request);return service.depreciate(db,asset_id=asset_id,payload=payload,business_id=b,business_user_id=u,ip_address=ip,device_info=d)
@router.post("/{asset_id}/dispose",response_model=APIResponse[AssetRead])
def dispose_asset(asset_id:int,payload:AssetDisposeRequest,request:Request,db:Session=Depends(get_db)): b,u,ip,d=c(request);return service.dispose(db,asset_id=asset_id,payload=payload,business_id=b,business_user_id=u,ip_address=ip,device_info=d)
@router.delete("/{asset_id}",response_model=APIResponse[None])
def delete_asset(asset_id:int,request:Request,db:Session=Depends(get_db)): b,u,ip,d=c(request);return service.delete(db,asset_id=asset_id,business_id=b,business_user_id=u,ip_address=ip,device_info=d)
