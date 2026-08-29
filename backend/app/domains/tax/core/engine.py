from decimal import Decimal, ROUND_HALF_UP

from app.domains.tax.core.constants import BusinessActivity, SupplyTaxStatus
from app.domains.tax.core.repository import TaxRepository

CENT=Decimal("0.01")
HUNDRED=Decimal("100")


def D(v): return Decimal(str(v or 0)).quantize(CENT, rounding=ROUND_HALF_UP)


class TaxEngine:
    def __init__(self): self.repo=TaxRepository()

    def eligibility(self, db, business_id, tax_code, on_date, quarterly=0, rolling=0):
        tax=self.repo.get_tax(db,tax_code.upper())
        if not tax: raise ValueError(f"Tax {tax_code} not configured")
        reg=self.repo.active_registration(db,business_id,tax.tax_id,on_date)
        rule=self.repo.rules(db,tax.tax_id,"REGISTRATION_THRESHOLD","GENERAL",on_date)
        eligible=False
        if rule:
            q=Decimal(str(quarterly or 0)); r=Decimal(str(rolling or 0))
            eligible=(rule.threshold_quarterly is not None and q>=Decimal(rule.threshold_quarterly)) or (rule.threshold_rolling_period is not None and r>=Decimal(rule.threshold_rolling_period))
        return tax,reg,rule,bool(eligible)

    def rate(self, db, tax, on_date, activity="GENERAL"):
        override=self.repo.rules(db,tax.tax_id,"RATE_OVERRIDE",activity,on_date)
        if override and override.rate_override_percentage is not None:
            return None, Decimal(override.rate_override_percentage), override
        row=self.repo.rate_for_date(db,tax.tax_id,on_date)
        if not row: raise ValueError(f"No active {tax.tax_code} rate for {on_date}")
        return row, Decimal(row.rate_percentage), None

    def calculate_vat(self,db,data):
        tax,reg,threshold,eligible=self.eligibility(db,data.business_id,"VAT",data.transaction_date,data.quarterly_turnover,data.rolling_period_turnover)
        if not data.assessment_only and not reg:
            raise ValueError("VAT calculation requires an active VAT registration; use assessment_only=true for eligibility/what-if checks.")
        rate_row,rate,override=self.rate(db,tax,data.transaction_date,data.business_activity.value)
        amount=D(data.amount)
        if data.tax_status in {SupplyTaxStatus.EXEMPT,SupplyTaxStatus.OUT_OF_SCOPE,SupplyTaxStatus.ZERO_RATED}:
            taxable=amount if data.tax_status==SupplyTaxStatus.ZERO_RATED else Decimal("0")
            tax_amount=Decimal("0"); total=amount
        elif data.is_tax_inclusive:
            taxable=(amount/(Decimal("1")+rate/HUNDRED)).quantize(CENT,rounding=ROUND_HALF_UP)
            tax_amount=(amount-taxable).quantize(CENT); total=amount
        else:
            taxable=amount; tax_amount=(taxable*rate/HUNDRED).quantize(CENT); total=taxable+tax_amount
        return dict(tax=tax,registration=reg,threshold_rule=threshold,eligible=eligible,rate_row=rate_row,rate_override_rule=override,rate=rate,taxable=taxable,tax_amount=tax_amount,total=total,taxable_pct=Decimal("100"))

    def calculate_sscl(self,db,data):
        tax,reg,threshold,eligible=self.eligibility(db,data.business_id,"SSCL",data.transaction_date,data.quarterly_turnover,data.rolling_period_turnover)
        if data.business_activity==BusinessActivity.FINANCIAL_SERVICE:
            exemption=self.repo.rules(db,tax.tax_id,"EXEMPT_ACTIVITY","FINANCIAL_SERVICE",data.transaction_date)
            if exemption:
                return dict(tax=tax,registration=reg,threshold_rule=threshold,eligible=eligible,rate_row=None,rate_override_rule=None,rate=Decimal("0"),taxable=Decimal("0"),tax_amount=Decimal("0"),total=D(data.amount),taxable_pct=Decimal("0"),rule=exemption)
        if not data.assessment_only and not reg and not eligible:
            raise ValueError("Business is neither registered nor above the SSCL threshold for this date.")
        rule=self.repo.rules(db,tax.tax_id,"LIABLE_TURNOVER",data.business_activity.value,data.transaction_date)
        if not rule: raise ValueError(f"No SSCL liable-turnover rule for {data.business_activity.value}")
        rate_row,rate,_=self.rate(db,tax,data.transaction_date)
        pct=Decimal(rule.taxable_percentage or 0)
        taxable=(D(data.amount)*pct/HUNDRED).quantize(CENT)
        tax_amount=(taxable*rate/HUNDRED).quantize(CENT)
        return dict(tax=tax,registration=reg,threshold_rule=threshold,eligible=eligible,rate_row=rate_row,rate_override_rule=None,rate=rate,taxable=taxable,tax_amount=tax_amount,total=D(data.amount),taxable_pct=pct,rule=rule)
