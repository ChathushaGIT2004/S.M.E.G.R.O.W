from __future__ import annotations

from datetime import date, datetime
from sqlalchemy import or_

from app.models.business import Business
from app.models.tax import (
    BusinessTaxRegistration, Tax, TaxCalculation, TaxPaymentRecord,
    TaxRateVersion, TaxRuleVersion, TaxUpdateCandidate, TaxUpdateSource,
)
from app.domains.tax.core.seed_data import UPDATE_SOURCES


class TaxRepository:
    def create_tax(self, db, payload: dict):
        row = Tax(**payload); db.add(row); db.flush(); return row
    def list_taxes(self, db, skip=0, limit=100): return db.query(Tax).offset(skip).limit(limit).all()
    def get_tax_by_id(self, db, tax_id): return db.query(Tax).filter(Tax.tax_id == tax_id).first()
    def get_tax(self, db, tax_code): return db.query(Tax).filter(Tax.tax_code == tax_code).first()
    def update_tax(self, db, row, payload):
        for key, value in payload.items():
            if hasattr(row, key) and key != "tax_id": setattr(row, key, value)
        db.flush(); return row
    def delete_tax(self, db, row): db.delete(row); db.flush()

    def create_payment(self, db, payload):
        row = TaxPaymentRecord(**payload); db.add(row); db.flush(); return row
    def list_payments(self, db, skip=0, limit=100, business_id=None):
        q=db.query(TaxPaymentRecord)
        if business_id is not None: q=q.filter(TaxPaymentRecord.business_id==business_id)
        return q.order_by(TaxPaymentRecord.record_id.desc()).offset(skip).limit(limit).all()
    def get_payment(self, db, record_id, business_id=None):
        q=db.query(TaxPaymentRecord).filter(TaxPaymentRecord.record_id==record_id)
        if business_id is not None: q=q.filter(TaxPaymentRecord.business_id==business_id)
        return q.first()
    def update_payment(self, db, row, payload):
        for key,value in payload.items():
            if hasattr(row,key) and key!="record_id": setattr(row,key,value)
        db.flush(); return row
    def delete_payment(self,db,row): db.delete(row);db.flush()

    def rate_for_date(self,db,tax_id,on_date):
        return db.query(TaxRateVersion).filter(TaxRateVersion.tax_id==tax_id,TaxRateVersion.effective_from<=on_date,or_(TaxRateVersion.effective_to.is_(None),TaxRateVersion.effective_to>=on_date),TaxRateVersion.is_active.is_(True)).order_by(TaxRateVersion.effective_from.desc()).first()
    def rules(self,db,tax_id,rule_type,activity,on_date):
        return db.query(TaxRuleVersion).filter(TaxRuleVersion.tax_id==tax_id,TaxRuleVersion.rule_type==rule_type,TaxRuleVersion.business_activity==activity,TaxRuleVersion.is_active.is_(True),TaxRuleVersion.effective_from<=on_date,or_(TaxRuleVersion.effective_to.is_(None),TaxRuleVersion.effective_to>=on_date)).order_by(TaxRuleVersion.effective_from.desc()).first()

    @staticmethod
    def _parse_date(value):
        if value in (None, ""): return None
        if isinstance(value, date): return value
        return date.fromisoformat(str(value))

    def _profile_rows(self, db, business_id: int):
        business = db.get(Business, business_id)
        profile = dict((business.tax_profile if business else None) or {})
        raw = profile.get("registrations") or []
        rows=[]
        for x in raw:
            if not isinstance(x,dict): continue
            rows.append(BusinessTaxRegistration(
                registration_id=int(x.get("registration_id") or 0), business_id=business_id,
                tax_id=int(x.get("tax_id") or 0), registration_number=x.get("registration_number"),
                registration_date=self._parse_date(x.get("registration_date")), effective_from=self._parse_date(x.get("effective_from")),
                effective_to=self._parse_date(x.get("effective_to")), filing_frequency=x.get("filing_frequency"),
                is_voluntary_registration=bool(x.get("is_voluntary_registration",False)), status=str(x.get("status") or "ACTIVE"),
                created_at=datetime.fromisoformat(x["created_at"]) if x.get("created_at") else None,
                updated_at=datetime.fromisoformat(x["updated_at"]) if x.get("updated_at") else None,
            ))
        return business, profile, rows

    def add_registration(self, db, registration: BusinessTaxRegistration):
        business, profile, rows = self._profile_rows(db, registration.business_id)
        if not business: return registration
        next_id=max([x.registration_id for x in rows] or [0])+1
        registration.registration_id=registration.registration_id or next_id
        now=datetime.utcnow(); registration.created_at=registration.created_at or now; registration.updated_at=now
        def iso(v): return v.isoformat() if hasattr(v,"isoformat") else v
        payload=registration.to_dict(); payload={k:iso(v) for k,v in payload.items() if k!="business_id"}
        items=list(profile.get("registrations") or []); items.append(payload); profile["registrations"]=items
        business.tax_profile=profile; db.add(business); db.flush(); return registration

    def active_registration(self,db,business_id,tax_id,on_date):
        rows=self._profile_rows(db,business_id)[2]
        matches=[r for r in rows if r.tax_id==tax_id and r.status=="ACTIVE" and (r.effective_from is None or r.effective_from<=on_date) and (r.effective_to is None or r.effective_to>=on_date)]
        return sorted(matches,key=lambda r:r.effective_from or date.min,reverse=True)[0] if matches else None
    def list_registrations(self,db,business_id): return self._profile_rows(db,business_id)[2]

    def calculations(self,db,business_id,tax_id,start,end):
        return db.query(TaxCalculation).filter(TaxCalculation.business_id==business_id,TaxCalculation.tax_id==tax_id,TaxCalculation.is_assessment_only.is_(False),TaxCalculation.transaction_date>=start,TaxCalculation.transaction_date<=end).all()

    def sources(self,db):
        return [TaxUpdateSource(source_id=i+1,name=name,url=url) for i,(name,url) in enumerate(UPDATE_SOURCES)]
    def candidate_hash(self,db,content_hash): return db.query(TaxUpdateCandidate).filter(TaxUpdateCandidate.content_hash==content_hash).first()
    def candidates(self,db,status=None):
        q=db.query(TaxUpdateCandidate)
        if status:q=q.filter(TaxUpdateCandidate.status==status)
        return q.order_by(TaxUpdateCandidate.detected_at.desc()).all()


repository=TaxRepository()
