from decimal import Decimal
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.models.asset import Asset
from app.domains.accounting.core.service import accounting_service
from app.core.activity import write_activity
from .repository import repository
from .schema import AssetCreate,AssetDepreciateRequest,AssetDisposeRequest,AssetListRead,AssetRead,AssetUpdate

class AssetService:
    def _get(self,db,*,asset_id,business_id,lock=False):
        e=repository.get_for_business(db,asset_id=asset_id,business_id=business_id,lock=lock)
        if e is None: raise HTTPException(status_code=404,detail="Asset not found.")
        return e
    def _funding_account(self,settings,source):
        return {
            "CASH":settings.cash_account_id,"BANK":settings.bank_account_id,
            "ACCOUNTS_PAYABLE":settings.accounts_payable_account_id,
            "LOAN_PAYABLE":settings.loan_payable_account_id,
            "OWNER_CAPITAL":settings.owner_capital_account_id,
        }[source]
    def create(self,db:Session,*,payload:AssetCreate,business_id:int,business_user_id:int,ip_address=None,device_info=None)->APIResponse:
        data=payload.model_dump(); current=data.pop("current_value")
        e=Asset(business_id=business_id,**data,current_value=current if current is not None else payload.purchase_cost,status="ACTIVE",created_by=business_user_id,updated_by=business_user_id)
        db.add(e);db.flush()
        settings=accounting_service.ensure_defaults(db,business_id=business_id,business_user_id=business_user_id)
        _,journal=accounting_service.generate_event(db,business_id=business_id,business_user_id=business_user_id,source_type="ASSET",source_id=e.asset_id,event_type="ASSET_PURCHASE",entry_date=e.purchase_date,description=f"Asset purchase: {e.asset_name}",lines=[
            {"account_id":settings.fixed_asset_account_id,"debit_amount":e.purchase_cost,"credit_amount":0,"description":e.asset_name},
            {"account_id":self._funding_account(settings,e.funding_source),"debit_amount":0,"credit_amount":e.purchase_cost,"description":f"Asset funding via {e.funding_source}"},
        ],metadata={"asset_name":e.asset_name,"funding_source":e.funding_source})
        write_activity(db,business_id=business_id,business_user_id=business_user_id,module_type="ASSET",action_type="ASSET_CREATE",description="Asset registered and accounting draft generated.",entity_id=e.asset_id,new_value={"name":e.asset_name,"value":float(e.current_value),"journal_id":journal.journal_id},ip_address=ip_address,device_info=device_info)
        db.commit();db.refresh(e)
        return APIResponse(success=True,message="Asset created. Accounting draft is awaiting confirmation.",data=AssetRead.model_validate(e),error=None)
    def get(self,db,*,asset_id,business_id): return APIResponse(success=True,message="Asset retrieved successfully.",data=AssetRead.model_validate(self._get(db,asset_id=asset_id,business_id=business_id)),error=None)
    def list(self,db,*,business_id,skip,limit,status,category):
        items=repository.list_for_business(db,business_id=business_id,skip=skip,limit=limit,status=status,category=category);total=repository.count_for_business(db,business_id=business_id,status=status,category=category)
        return APIResponse(success=True,message="Assets retrieved successfully.",data=AssetListRead(items=[AssetRead.model_validate(x) for x in items],total=total,skip=skip,limit=limit),error=None)
    def update(self,db,*,asset_id,payload,business_id,business_user_id,ip_address=None,device_info=None):
        e=self._get(db,asset_id=asset_id,business_id=business_id)
        if e.status!="ACTIVE": raise HTTPException(status_code=400,detail="Disposed assets cannot be edited.")
        data=payload.model_dump(exclude_unset=True)
        for f,v in data.items(): setattr(e,f,v)
        e.updated_by=business_user_id;write_activity(db,business_id=business_id,business_user_id=business_user_id,module_type="ASSET",action_type="ASSET_UPDATE",description="Asset updated.",entity_id=e.asset_id,new_value=data,ip_address=ip_address,device_info=device_info);db.commit();db.refresh(e)
        return APIResponse(success=True,message="Asset updated successfully.",data=AssetRead.model_validate(e),error=None)
    def depreciate(self,db,*,asset_id,payload:AssetDepreciateRequest,business_id,business_user_id,ip_address=None,device_info=None):
        e=self._get(db,asset_id=asset_id,business_id=business_id,lock=True)
        if e.status!="ACTIVE": raise HTTPException(status_code=400,detail="Only ACTIVE assets can be depreciated.")
        amount=Decimal(str(payload.depreciation_amount));before=Decimal(str(e.current_value))
        if amount>before: raise HTTPException(status_code=400,detail="Depreciation cannot reduce current value below zero.")
        e.current_value=before-amount;e.updated_by=business_user_id
        settings=accounting_service.ensure_defaults(db,business_id=business_id,business_user_id=business_user_id)
        # Each depreciation action needs a unique source id. Use the activity-independent accounting source id derived from asset + current cents is unsafe,
        # so event_type includes the resulting value and date. This blocks accidental duplicate clicks for the same depreciation state.
        event_type=f"ASSET_DEPRECIATION_{payload.depreciation_date.isoformat()}_{str(e.current_value).replace('.','_')}"
        _,journal=accounting_service.generate_event(db,business_id=business_id,business_user_id=business_user_id,source_type="ASSET",source_id=e.asset_id,event_type=event_type,entry_date=payload.depreciation_date,description=f"Depreciation: {e.asset_name}",lines=[
            {"account_id":settings.depreciation_expense_account_id,"debit_amount":amount,"credit_amount":0,"description":payload.note or e.asset_name},
            {"account_id":settings.accumulated_depreciation_account_id,"debit_amount":0,"credit_amount":amount,"description":payload.note or e.asset_name},
        ],metadata={"asset_id":e.asset_id,"depreciation_amount":float(amount)})
        write_activity(db,business_id=business_id,business_user_id=business_user_id,module_type="ASSET",action_type="ASSET_DEPRECIATE",description="Asset depreciation applied and accounting draft generated.",entity_id=e.asset_id,old_value={"current_value":float(before)},new_value={"current_value":float(e.current_value),"amount":float(amount),"journal_id":journal.journal_id},ip_address=ip_address,device_info=device_info);db.commit();db.refresh(e)
        return APIResponse(success=True,message="Depreciation applied. Accounting draft is awaiting confirmation.",data=AssetRead.model_validate(e),error=None)
    def dispose(self,db,*,asset_id,payload:AssetDisposeRequest,business_id,business_user_id,ip_address=None,device_info=None):
        e=self._get(db,asset_id=asset_id,business_id=business_id,lock=True)
        if e.status!="ACTIVE": raise HTTPException(status_code=400,detail="Asset is already disposed or inactive.")
        if payload.disposed_date<e.purchase_date: raise HTTPException(status_code=400,detail="Disposal date cannot be before purchase date.")
        book_value=Decimal(str(e.current_value));cost=Decimal(str(e.purchase_cost));accumulated=max(Decimal("0"),cost-book_value);proceeds=Decimal(str(payload.disposal_amount));gain=proceeds-book_value
        e.status="DISPOSED";e.disposed_date=payload.disposed_date;e.disposal_amount=proceeds;e.disposal_received_to=payload.received_to;e.updated_by=business_user_id
        settings=accounting_service.ensure_defaults(db,business_id=business_id,business_user_id=business_user_id);cash_account=accounting_service.account_for_method(settings,payload.received_to)
        lines=[]
        if proceeds>0: lines.append({"account_id":cash_account,"debit_amount":proceeds,"credit_amount":0,"description":"Asset disposal proceeds"})
        if accumulated>0: lines.append({"account_id":settings.accumulated_depreciation_account_id,"debit_amount":accumulated,"credit_amount":0,"description":"Remove accumulated depreciation"})
        if gain<0: lines.append({"account_id":settings.loss_on_asset_disposal_account_id,"debit_amount":abs(gain),"credit_amount":0,"description":"Loss on asset disposal"})
        lines.append({"account_id":settings.fixed_asset_account_id,"debit_amount":0,"credit_amount":cost,"description":"Remove disposed asset cost"})
        if gain>0: lines.append({"account_id":settings.gain_on_asset_disposal_account_id,"debit_amount":0,"credit_amount":gain,"description":"Gain on asset disposal"})
        _,journal=accounting_service.generate_event(db,business_id=business_id,business_user_id=business_user_id,source_type="ASSET",source_id=e.asset_id,event_type="ASSET_DISPOSAL",entry_date=payload.disposed_date,description=f"Asset disposal: {e.asset_name}",lines=lines,metadata={"book_value":float(book_value),"proceeds":float(proceeds),"gain_or_loss":float(gain)})
        write_activity(db,business_id=business_id,business_user_id=business_user_id,module_type="ASSET",action_type="ASSET_DISPOSE",description="Asset disposed and accounting draft generated.",entity_id=e.asset_id,new_value={"disposed_date":str(payload.disposed_date),"disposal_amount":float(proceeds),"journal_id":journal.journal_id},ip_address=ip_address,device_info=device_info);db.commit();db.refresh(e)
        return APIResponse(success=True,message="Asset disposed. Accounting draft is awaiting confirmation.",data=AssetRead.model_validate(e),error=None)
    def delete(self,db,*,asset_id,business_id,business_user_id,ip_address=None,device_info=None):
        e=self._get(db,asset_id=asset_id,business_id=business_id)
        if e.status!="ACTIVE" or Decimal(str(e.current_value))!=Decimal(str(e.purchase_cost)): raise HTTPException(status_code=400,detail="Only a new, non-depreciated ACTIVE asset can be deleted.")
        raise HTTPException(status_code=400,detail="Assets with automatic accounting history should be cancelled/reversed rather than hard-deleted.")
service=AssetService()
