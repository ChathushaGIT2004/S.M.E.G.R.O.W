from __future__ import annotations
from datetime import date, datetime, timedelta
import pandas as pd
from sqlalchemy import or_
from sqlalchemy.orm import Session
from .features import aggregate_daily_sales
from .categories import normalize_business_category

VALID_STATUSES=("ISSUED","PARTIALLY_PAID","PAID")

class MLDataService:
    """Only this file knows SMEGROW SQLAlchemy table names. ML services receive DataFrames."""

    def get_business_profile(self, db: Session, business_id: int) -> dict:
        from app.models.business import Business
        b=db.get(Business,business_id)
        if b is None: raise ValueError(f'Business {business_id} not found.')
        return {'business_id':b.business_id,'business_name':b.name,
                'industry':b.industry,'business_category':normalize_business_category(b.industry)}

    def get_business_sales_lines(self, db: Session, business_id: int, days: int|None=None) -> pd.DataFrame:
        return self._sales_lines(db,business_id=business_id,days=days)

    def get_all_recent_sales_lines(self, db: Session, days: int=240) -> pd.DataFrame:
        return self._sales_lines(db,business_id=None,days=days)

    def _sales_lines(self, db: Session, business_id: int|None, days: int|None):
        from app.models.business import Business
        from app.models.sales_document import SalesDocument
        from app.models.item import SalesDocumentLine
        from app.models.inventory import Inventory
        q=(db.query(Business,SalesDocument,SalesDocumentLine,Inventory)
           .join(SalesDocument,SalesDocument.business_id==Business.business_id)
           .join(SalesDocumentLine,SalesDocumentLine.document_id==SalesDocument.document_id)
           .outerjoin(Inventory,Inventory.inventory_id==SalesDocumentLine.inventory_id)
           .filter(SalesDocument.document_type=="INVOICE")
           .filter(SalesDocument.document_status.in_(VALID_STATUSES)))
        if business_id is not None: q=q.filter(SalesDocument.business_id==business_id)
        if days is not None:
            cutoff=date.today()-timedelta(days=int(days)); q=q.filter(SalesDocument.document_date>=cutoff)
        rows=[]
        for b,d,l,inv in q.all():
            rows.append({
                'business_id':b.business_id,'business_name':b.name,'business_category':normalize_business_category(b.industry),
                'date':d.document_date,'document_id':d.document_id,'customer_id':d.customer_id,'sale_channel':d.sale_channel,
                'line_id':l.line_id,'inventory_id':l.inventory_id,'inventory_type':getattr(inv,'inventory_type',None),
                'item_name':l.item_name,'item_code':l.item_code,'quantity':float(l.quantity or 0),
                'unit_price':float(l.unit_price or 0),'sales_revenue':float(l.subtotal_amount or 0),
                'cost_amount':float(l.cost_amount or 0),'gross_profit':float(l.gross_profit or 0),
            })
        return pd.DataFrame(rows)

    def get_business_daily_sales(self, db: Session, business_id: int, days: int|None=None):
        return aggregate_daily_sales(self.get_business_sales_lines(db,business_id,days))

    def get_all_recent_daily_sales(self, db: Session, days: int=240):
        return aggregate_daily_sales(self.get_all_recent_sales_lines(db,days))

    def get_subscription(self, db: Session, business_id: int) -> dict:
        from app.models.subscription import Subscription
        from app.models.subscription_plan import SubscriptionPlan
        q=(db.query(Subscription,SubscriptionPlan)
           .join(SubscriptionPlan,SubscriptionPlan.plan_id==Subscription.plan_id)
           .filter(Subscription.business_id==business_id)
           .filter(Subscription.status.in_(["ACTIVE","TRIAL"]))
           .filter(or_(Subscription.cancel_at_period_end.is_(False), Subscription.next_billing_date.is_(None), Subscription.next_billing_date > date.today()))
           .order_by(Subscription.start_date.desc()))
        row=q.first()
        if row is None: return {'plan_name':'FREE','planfeatures':{}}
        s,p=row
        return {'subscription_id':s.subscription_id,'plan_name':p.plan_name,'planfeatures':p.planfeatures or {}}

    def get_inventory_items(self, db: Session, business_id: int) -> pd.DataFrame:
        from app.models.inventory import Inventory
        rows=[]
        q=(db.query(Inventory)
           .filter(Inventory.business_id==business_id)
           .filter(Inventory.status.in_(["ACTIVE","active"])))
        for inv in q.all():
            price=inv.price or {}
            current=price.get('current') if isinstance(price,dict) else {}
            current=current or {}
            rows.append({
                'inventory_id':inv.inventory_id,
                'business_id':inv.business_id,
                'inventory_type':inv.inventory_type,
                'name':inv.name,
                'current_stock':int(inv.current_stock or 0),
                'reorder_level':int(inv.reorder_level or 0),
                'selling_price':float(current.get('selling_price') or 0),
                'cost_price':float(current.get('cost_price') or 0),
                'wholesale_price':float(current.get('wholesale_price') or 0),
                'currency':current.get('currency') or 'LKR',
                'created_at':inv.created_at,
            })
        return pd.DataFrame(rows)

    def get_product_daily_demand(self, db: Session, business_id: int, inventory_id: int, days: int|None=None) -> pd.DataFrame:
        lines=self.get_business_sales_lines(db,business_id,days)
        if lines is None or lines.empty:
            return pd.DataFrame(columns=['date','daily_quantity','invoice_count'])
        x=lines[lines['inventory_id']==inventory_id].copy()
        if x.empty:
            return pd.DataFrame(columns=['date','daily_quantity','invoice_count'])
        x['date']=pd.to_datetime(x['date'],errors='coerce').dt.normalize(); x=x.dropna(subset=['date'])
        out=(x.groupby('date',as_index=False)
             .agg(daily_quantity=('quantity','sum'), invoice_count=('document_id','nunique'))
             .sort_values('date').reset_index(drop=True))
        return out

    def get_feedbacks(self, db: Session, business_id: int, days: int|None=None) -> pd.DataFrame:
        from app.models.customer import CustomerInteraction
        q=(db.query(CustomerInteraction)
           .filter(CustomerInteraction.business_id==business_id)
           .filter(CustomerInteraction.interaction_type=="FEEDBACK"))
        if days is not None:
            cutoff_dt=datetime.combine(date.today()-timedelta(days=int(days)), datetime.min.time())
            q=q.filter(CustomerInteraction.interaction_at>=cutoff_dt)
        rows=[]
        for f in q.all():
            meta=dict(f.interaction_data or {})
            rows.append({
                'feedback_id':f.interaction_id,'sales_document_id':f.sales_document_id,
                'rating':int(meta.get('rating') or 0),'comment':meta.get('comment') or f.notes or '',
                'submitted_date':f.interaction_at.date(),'customer_id':f.customer_id,
            })
        return pd.DataFrame(rows)


    def get_financial_events(self, db: Session, business_id: int, days: int=365) -> pd.DataFrame:
        from app.models.financial_transaction import FinancialTransaction
        from app.models.expense import Expense

        cutoff=date.today()-timedelta(days=int(days))
        rows=[]

        tx_q=(db.query(FinancialTransaction)
              .filter(FinancialTransaction.business_id==business_id)
              .filter(FinancialTransaction.transaction_date>=cutoff)
              .filter(FinancialTransaction.status.in_(["COMPLETED","PAID","POSTED","APPROVED"])))
        for tx in tx_q.all():
            direction=str(tx.transaction_type or "UNKNOWN").upper()
            rows.append({
                "event_id":f"TX_{tx.transaction_id}",
                "source_id":tx.transaction_id,
                "event_kind":"FINANCIAL_TRANSACTION",
                "event_date":tx.transaction_date,
                "amount":float(tx.transaction_amount or 0),
                "direction":direction,
                "method":str(tx.transaction_method or "UNKNOWN"),
                "category":str(tx.transaction_purpose or "OTHER"),
                "reference_type":str(tx.reference_type or "NONE"),
                "description":tx.description or tx.transaction_purpose or "",
            })

        # Include approved/unpaid expense records that do not yet have a linked
        # FinancialTransaction. Paid expenses are omitted here to avoid duplicate
        # representation of the same financial event.
        exp_q=(db.query(Expense)
               .filter(Expense.business_id==business_id)
               .filter(Expense.expense_date>=cutoff)
               .filter(Expense.paid_transaction_id.is_(None))
               .filter(Expense.status.in_(["APPROVED","PAID","COMPLETED"])))
        for exp in exp_q.all():
            rows.append({
                "event_id":f"EXP_{exp.expense_id}",
                "source_id":exp.expense_id,
                "event_kind":"EXPENSE",
                "event_date":exp.expense_date,
                "amount":float(exp.expense_amount or 0),
                "direction":"DEBIT",
                "method":"UNPAID_OR_UNLINKED",
                "category":str(exp.expense_type or "OTHER"),
                "reference_type":"EXPENSE",
                "description":exp.expense_description or "",
            })

        return pd.DataFrame(rows)

    def get_business_financial_snapshot(self, db: Session, business_id: int, lookback_days: int=90) -> dict:
        from app.models.expense import Expense
        from app.models.payroll import Payroll
        from app.models.loan import Loan
        from app.models.asset import Asset
        cutoff=date.today()-timedelta(days=int(lookback_days))
        expenses=float(sum(float(x[0] or 0) for x in db.query(Expense.expense_amount)
            .filter(Expense.business_id==business_id)
            .filter(Expense.expense_date>=cutoff)
            .filter(Expense.status.in_(['APPROVED','PAID','COMPLETED'])).all()))
        payroll=float(sum(float(x[0] or 0) for x in db.query(Payroll.total_pay)
            .filter(Payroll.business_id==business_id)
            .filter(Payroll.generated_date>=cutoff)
            .filter(Payroll.status.in_(['APPROVED','PAID','COMPLETED'])).all()))
        outstanding_loans=float(sum(float(x[0] or 0) for x in db.query(Loan.outstanding_principal)
            .filter(Loan.business_id==business_id)
            .filter(Loan.status.in_(['ACTIVE','active'])).all()))
        asset_value=float(sum(float(x[0] or 0) for x in db.query(Asset.current_value)
            .filter(Asset.business_id==business_id)
            .filter(Asset.status.in_(['ACTIVE','active'])).all()))
        return {
            'lookback_days':int(lookback_days),'expenses':expenses,'payroll':payroll,
            'outstanding_loans':outstanding_loans,'asset_value':asset_value,
        }

    def get_purchase_orders(self, db: Session, business_id: int, days: int=1095) -> pd.DataFrame:
        from app.models.purchase_order import SupplierPurchaseOrder, SupplierPurchaseOrderLine
        from app.models.supplier import Supplier
        from app.models.inventory import Inventory
        cutoff=date.today()-timedelta(days=int(days))
        q=(db.query(SupplierPurchaseOrder,SupplierPurchaseOrderLine,Supplier,Inventory)
           .join(SupplierPurchaseOrderLine,SupplierPurchaseOrderLine.purchase_order_id==SupplierPurchaseOrder.purchase_order_id)
           .join(Supplier,Supplier.supplier_id==SupplierPurchaseOrder.supplier_id)
           .join(Inventory,Inventory.inventory_id==SupplierPurchaseOrderLine.inventory_id)
           .filter(SupplierPurchaseOrder.business_id==business_id)
           .filter(SupplierPurchaseOrder.order_date>=cutoff))
        rows=[]
        for po,line,supplier,inv in q.all():
            rows.append({
                'purchase_order_id':po.purchase_order_id,'business_id':po.business_id,
                'supplier_id':po.supplier_id,'supplier_name':supplier.supplier_name,
                'order_date':po.order_date,'expected_delivery_date':po.expected_delivery_date,
                'actual_delivery_date':po.actual_delivery_date,'status':po.status,
                'total_amount':float(po.total_amount or 0),'line_id':line.line_id,
                'inventory_id':line.inventory_id,'inventory_name':inv.name,
                'ordered_quantity':int(line.ordered_quantity or 0),'received_quantity':int(line.received_quantity or 0),
                'unit_cost':float(line.unit_cost or 0),
            })
        return pd.DataFrame(rows)

    def get_stock_movements(self, db: Session, business_id: int, days: int=365) -> pd.DataFrame:
        from app.models.stock_movement import StockMovement
        from app.models.inventory import Inventory
        cutoff=date.today()-timedelta(days=int(days))
        q=(db.query(StockMovement,Inventory)
           .join(Inventory,Inventory.inventory_id==StockMovement.inventory_id)
           .filter(Inventory.business_id==business_id)
           .filter(StockMovement.movement_date>=cutoff))
        rows=[]
        for m,inv in q.all():
            rows.append({
                'movement_id':m.movement_id,'inventory_id':m.inventory_id,'inventory_name':inv.name,
                'movement_type':m.movement_type,'source_type':m.source_type,'stock_amount':int(m.stock_amount or 0),
                'available_stock':int(m.available_stock or 0),'unit_cost':float(m.unit_cost or 0),
                'reference_type':m.reference_type,'reference_id':m.reference_id,'movement_date':m.movement_date,
                'supplier_id':m.supplier_id,
            })
        return pd.DataFrame(rows)

