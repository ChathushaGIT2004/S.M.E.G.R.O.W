from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from itertools import combinations
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.models.accounting import AccountingEvent
from app.models.asset import Asset
from app.models.business_user import BusinessUser
from app.models.financial_transaction import FinancialTransaction
from app.models.payroll import Payroll
from app.models.purchase_order import SupplierPurchaseOrder
from app.models.supplier import Supplier
from app.models.tax import TaxPaymentRecord
from app.models.customer import Customer, CustomerInteraction
from app.models.expense import Expense
from app.models.inventory import Inventory
from app.models.item import SalesDocumentLine
from app.models.accounting import JournalEntry
from app.models.loan import Loan
from app.models.sales_document import SalesDocument
from .schema import (
    AnalyticsDashboardRead, CustomerPerformanceItem, CustomerPerformanceRead,
    InventoryPerformanceItem, InventoryPerformanceRead, ProductCombinationItem,
    ProductCombinationRead, ProductPerformanceItem, ProductPerformanceRead,
    TrendPoint, TrendRead, ModuleMetricItem, ModuleMetricsRead,
)

MONEY=Decimal("0.01")
def money(v): return Decimal(str(v or 0)).quantize(MONEY,rounding=ROUND_HALF_UP)
def pct(v): return Decimal(str(v or 0)).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)

class AnalyticsService:
    valid_statuses={"ISSUED","PARTIALLY_PAID","PAID"}
    def _docs(self,db:Session,*,business_id:int,from_date:date|None,to_date:date|None):
        stmt=select(SalesDocument).where(SalesDocument.business_id==business_id,SalesDocument.document_type=="INVOICE",SalesDocument.document_status.in_(self.valid_statuses))
        if from_date: stmt=stmt.where(SalesDocument.document_date>=from_date)
        if to_date: stmt=stmt.where(SalesDocument.document_date<=to_date)
        return list(db.scalars(stmt.order_by(SalesDocument.document_date,SalesDocument.document_id)).all())
    def _rows(self,db,docs):
        if not docs:return []
        ids=[d.document_id for d in docs]
        lines=list(db.scalars(select(SalesDocumentLine).where(SalesDocumentLine.document_id.in_(ids))).all())
        by_doc={d.document_id:d for d in docs}
        return [(by_doc[l.document_id],l) for l in lines]
    def _product_items(self,rows):
        agg={}
        docs_by_key=defaultdict(set)
        for doc,line in rows:
            key=(line.inventory_id,line.item_name)
            a=agg.setdefault(key,{"qty":Decimal("0"),"revenue":Decimal("0"),"cost":Decimal("0"),"profit":Decimal("0")})
            a["qty"]+=Decimal(str(line.quantity));a["revenue"]+=Decimal(str(line.subtotal_amount));a["cost"]+=Decimal(str(line.cost_amount or 0));a["profit"]+=Decimal(str(line.gross_profit or 0));docs_by_key[key].add(doc.document_id)
        out=[]
        for (inventory_id,name),a in agg.items():
            margin=(a["profit"]/a["revenue"]*100) if a["revenue"] else Decimal("0")
            out.append(ProductPerformanceItem(inventory_id=inventory_id,product_name=name,quantity_sold=a["qty"],order_count=len(docs_by_key[(inventory_id,name)]),revenue=money(a["revenue"]),cost=money(a["cost"]),gross_profit=money(a["profit"]),margin_percent=pct(margin)))
        max_qty=max((x.quantity_sold for x in out),default=Decimal("0"));max_rev=max((x.revenue for x in out),default=Decimal("0"));max_profit=max((x.gross_profit for x in out),default=Decimal("0"))
        for x in out:
            q=(x.quantity_sold/max_qty) if max_qty>0 else Decimal("0");r=(x.revenue/max_rev) if max_rev>0 else Decimal("0");p=max(Decimal("0"),x.gross_profit/max_profit) if max_profit>0 else Decimal("0")
            x.performance_score=pct((q*Decimal("0.35")+p*Decimal("0.45")+r*Decimal("0.20"))*100)
        return out
    def product_performance(self,db,*,business_id,from_date=None,to_date=None,sort_by="gross_profit",limit=100):
        items=self._product_items(self._rows(db,self._docs(db,business_id=business_id,from_date=from_date,to_date=to_date)))
        key_map={"quantity":"quantity_sold","revenue":"revenue","profit":"gross_profit","gross_profit":"gross_profit","margin":"margin_percent","orders":"order_count","score":"performance_score"}
        field=key_map.get(sort_by.lower(),"gross_profit");items.sort(key=lambda x:getattr(x,field),reverse=True)
        return APIResponse(success=True,message="Product performance analytics retrieved successfully.",data=ProductPerformanceRead(items=items[:limit],total=len(items)),error=None)
    def top_products(self,db,*,business_id,from_date=None,to_date=None,sort_by="quantity",limit=10):
        return self.product_performance(db,business_id=business_id,from_date=from_date,to_date=to_date,sort_by=sort_by,limit=limit)
    def profitable_products(self,db,*,business_id,from_date=None,to_date=None,limit=10):
        return self.product_performance(db,business_id=business_id,from_date=from_date,to_date=to_date,sort_by="gross_profit",limit=limit)
    def best_products(self,db,*,business_id,from_date=None,to_date=None,limit=10):
        return self.product_performance(db,business_id=business_id,from_date=from_date,to_date=to_date,sort_by="score",limit=limit)
    def combinations(self,db,*,business_id,from_date=None,to_date=None,limit=10):
        docs=self._docs(db,business_id=business_id,from_date=from_date,to_date=to_date);rows=self._rows(db,docs)
        by_doc=defaultdict(list)
        item_orders=defaultdict(set);pair_orders=defaultdict(set);pair_rev=defaultdict(Decimal);pair_profit=defaultdict(Decimal)
        for doc,line in rows:
            key=(line.inventory_id,line.item_name);by_doc[doc.document_id].append((key,line));item_orders[key].add(doc.document_id)
        for doc_id,entries in by_doc.items():
            unique={k:l for k,l in entries}
            keys=sorted(unique.keys(),key=lambda x:(str(x[0]),x[1]))
            for a,b in combinations(keys,2):
                pair=(a,b);pair_orders[pair].add(doc_id)
                pair_rev[pair]+=Decimal(str(unique[a].subtotal_amount))+Decimal(str(unique[b].subtotal_amount))
                pair_profit[pair]+=Decimal(str(unique[a].gross_profit or 0))+Decimal(str(unique[b].gross_profit or 0))
        total_orders=len(docs);out=[]
        if total_orders:
            for (a,b),orders in pair_orders.items():
                together=len(orders);support=Decimal(together)/Decimal(total_orders)
                conf_ab=Decimal(together)/Decimal(len(item_orders[a]));conf_ba=Decimal(together)/Decimal(len(item_orders[b]))
                prob_b=Decimal(len(item_orders[b]))/Decimal(total_orders);lift=(conf_ab/prob_b) if prob_b else Decimal("0")
                out.append(ProductCombinationItem(product_a=a[1],product_b=b[1],orders_together=together,support_percent=pct(support*100),confidence_a_to_b_percent=pct(conf_ab*100),confidence_b_to_a_percent=pct(conf_ba*100),lift=lift.quantize(Decimal("0.01")),combined_revenue=money(pair_rev[(a,b)]),combined_profit=money(pair_profit[(a,b)])))
        out.sort(key=lambda x:(x.orders_together,x.lift,x.combined_profit),reverse=True)
        return APIResponse(success=True,message="Product combination analytics retrieved successfully.",data=ProductCombinationRead(items=out[:limit],total_orders=total_orders),error=None)
    def trend(self,db,*,business_id,from_date=None,to_date=None,group_by="month"):
        docs=self._docs(db,business_id=business_id,from_date=from_date,to_date=to_date);rows=self._rows(db,docs);profit_by_doc=defaultdict(Decimal)
        for d,l in rows:profit_by_doc[d.document_id]+=Decimal(str(l.gross_profit or 0))
        agg=defaultdict(lambda:{"revenue":Decimal("0"),"profit":Decimal("0"),"count":0})
        for d in docs:
            if group_by=="day": key=d.document_date.isoformat()
            elif group_by=="week":
                y,w,_=d.document_date.isocalendar();key=f"{y}-W{w:02d}"
            else:key=f"{d.document_date.year}-{d.document_date.month:02d}"
            agg[key]["revenue"]+=Decimal(str(d.gross_amount or 0))-Decimal(str(d.tax_amount or 0));agg[key]["profit"]+=profit_by_doc[d.document_id];agg[key]["count"]+=1
        items=[TrendPoint(period=k,revenue=money(v["revenue"]),gross_profit=money(v["profit"]),invoice_count=v["count"]) for k,v in sorted(agg.items())]
        return APIResponse(success=True,message="Sales and profit trend retrieved successfully.",data=TrendRead(items=items),error=None)
    def customers(self,db,*,business_id,from_date=None,to_date=None,limit=20):
        docs=self._docs(db,business_id=business_id,from_date=from_date,to_date=to_date);rows=self._rows(db,docs);profit=defaultdict(Decimal)
        for d,l in rows:profit[d.document_id]+=Decimal(str(l.gross_profit or 0))
        agg={}
        for d in docs:
            cid=d.customer_id;name=(d.customer_snapshot or {}).get("name") or "Walk-in / Unspecified";key=(cid,name);a=agg.setdefault(key,{"orders":0,"revenue":Decimal("0"),"profit":Decimal("0"),"out":Decimal("0")});a["orders"]+=1;a["revenue"]+=Decimal(str(d.gross_amount or 0))-Decimal(str(d.tax_amount or 0));a["profit"]+=profit[d.document_id];a["out"]+=Decimal(str(d.remaining_amount or 0))
        items=[CustomerPerformanceItem(customer_id=k[0],customer_name=k[1],order_count=v["orders"],revenue=money(v["revenue"]),gross_profit=money(v["profit"]),outstanding=money(v["out"])) for k,v in agg.items()];items.sort(key=lambda x:x.revenue,reverse=True)
        return APIResponse(success=True,message="Customer performance analytics retrieved successfully.",data=CustomerPerformanceRead(items=items[:limit]),error=None)
    def inventory(self,db,*,business_id,from_date=None,to_date=None):
        products=list(db.scalars(select(Inventory).where(Inventory.business_id==business_id,Inventory.status=="ACTIVE")).all());perf=self._product_items(self._rows(db,self._docs(db,business_id=business_id,from_date=from_date,to_date=to_date)));by_id={x.inventory_id:x for x in perf if x.inventory_id is not None};items=[]
        for p in products:
            x=by_id.get(p.inventory_id);qty=x.quantity_sold if x else Decimal("0");movement="NO_SALES" if qty==0 else ("FAST" if qty>=Decimal(str(max(p.current_stock,1))) else "NORMAL")
            if p.current_stock<=p.reorder_level:movement="LOW_STOCK"
            items.append(InventoryPerformanceItem(inventory_id=p.inventory_id,product_name=p.name,current_stock=p.current_stock,reorder_level=p.reorder_level,quantity_sold=qty,revenue=x.revenue if x else Decimal("0"),gross_profit=x.gross_profit if x else Decimal("0"),movement_class=movement))
        items.sort(key=lambda x:(x.movement_class=="LOW_STOCK",x.quantity_sold),reverse=True)
        return APIResponse(success=True,message="Inventory performance analytics retrieved successfully.",data=InventoryPerformanceRead(items=items),error=None)
    def dashboard(self,db,*,business_id,from_date=None,to_date=None):
        docs=self._docs(db,business_id=business_id,from_date=from_date,to_date=to_date);rows=self._rows(db,docs);products=self._product_items(rows)
        revenue=sum((Decimal(str(d.gross_amount or 0))-Decimal(str(d.tax_amount or 0)) for d in docs),Decimal("0"));profit=sum((Decimal(str(l.gross_profit or 0)) for _,l in rows),Decimal("0"));margin=(profit/revenue*100) if revenue else 0
        top_sell=max(products,key=lambda x:x.quantity_sold,default=None);top_profit=max(products,key=lambda x:x.gross_profit,default=None)
        cust_resp=self.customers(db,business_id=business_id,from_date=from_date,to_date=to_date,limit=1);top_customer=cust_resp.data.items[0] if cust_resp.data.items else None
        low_stock=db.scalar(select(func.count()).select_from(Inventory).where(Inventory.business_id==business_id,Inventory.status=="ACTIVE",Inventory.current_stock<=Inventory.reorder_level)) or 0
        receivables=sum((Decimal(str(d.remaining_amount or 0)) for d in docs),Decimal("0"))
        exp_stmt=select(func.coalesce(func.sum(Expense.expense_amount),0)).where(Expense.business_id==business_id,Expense.status.in_(["APPROVED","PAID"]))
        if from_date:exp_stmt=exp_stmt.where(Expense.expense_date>=from_date)
        if to_date:exp_stmt=exp_stmt.where(Expense.expense_date<=to_date)
        expenses=Decimal(str(db.scalar(exp_stmt) or 0))
        assets=Decimal(str(db.scalar(select(func.coalesce(func.sum(Asset.current_value),0)).where(Asset.business_id==business_id,Asset.status=="ACTIVE")) or 0))
        loans=Decimal(str(db.scalar(select(func.coalesce(func.sum(Loan.outstanding_principal),0)).where(Loan.business_id==business_id,Loan.status=="ACTIVE")) or 0))
        pending=db.scalar(select(func.count()).select_from(JournalEntry).where(JournalEntry.business_id==business_id,JournalEntry.is_auto_generated.is_(True),JournalEntry.confirmation_status=="PENDING_CONFIRMATION")) or 0
        data=AnalyticsDashboardRead(revenue=money(revenue),gross_profit=money(profit),profit_margin_percent=pct(margin),invoice_count=len(docs),average_order_value=money(revenue/len(docs) if docs else 0),top_selling_product=top_sell,most_profitable_product=top_profit,top_customer=top_customer,low_stock_count=int(low_stock),receivables=money(receivables),expenses=money(expenses),current_asset_value=money(assets),outstanding_loan_balance=money(loans),pending_accounting_count=int(pending))
        return APIResponse(success=True,message="Business analytics dashboard retrieved successfully.",data=data,error=None)
    def _metric_periods(self, as_of: date | None = None):
        end = as_of or date.today()
        start = end.replace(day=1)
        previous_month_end = start - timedelta(days=1)
        previous_start = previous_month_end.replace(day=1)
        compare_days = min(end.day, previous_month_end.day)
        previous_end = previous_start + timedelta(days=compare_days - 1)
        return start, end, previous_start, previous_end

    @staticmethod
    def _growth(current, previous):
        current = Decimal(str(current or 0))
        previous = Decimal(str(previous or 0))
        if previous == 0:
            return Decimal("100") if current > 0 else Decimal("0")
        return ((current - previous) / previous * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @staticmethod
    def _current_price_value(product: Inventory, key: str):
        price = product.price or {}
        current = price.get("current") if isinstance(price, dict) else None
        if not isinstance(current, dict):
            current = price if isinstance(price, dict) else {}
        try:
            return Decimal(str(current.get(key) or 0))
        except Exception:
            return Decimal("0")

    def module_metrics(self, db: Session, *, business_id: int, domain: str, as_of: date | None = None):
        domain = str(domain or "").strip().lower()
        allowed = {"dashboard","sales","inventory","customers","suppliers","expenses","finance","accounting","assets","tax","team"}
        if domain not in allowed:
            raise ValueError(f"Unsupported analytics metric domain: {domain}")

        start, end, prev_start, prev_end = self._metric_periods(as_of)
        compare_note = f"vs {prev_start.strftime('%b %d')}–{prev_end.strftime('%b %d')}"
        month_note = f"{start.strftime('%b %d')}–{end.strftime('%b %d')}"
        metrics: list[ModuleMetricItem] = []

        current = self.dashboard(db, business_id=business_id, from_date=start, to_date=end).data
        previous = self.dashboard(db, business_id=business_id, from_date=prev_start, to_date=prev_end).data

        if domain in {"dashboard", "sales"}:
            all_time = self.dashboard(db, business_id=business_id, from_date=None, to_date=end).data
            if domain == "dashboard":
                active_customers = db.scalar(select(func.count()).select_from(Customer).where(Customer.business_id==business_id, Customer.status=="ACTIVE")) or 0
                metrics = [
                    # Preserve the original dashboard KPI row.
                    ModuleMetricItem(key="overview_sales", label="Sales", value=all_time.revenue, format="money", note="All recorded sales", section="Business Overview"),
                    ModuleMetricItem(key="overview_gross_profit", label="Gross Profit", value=all_time.gross_profit, format="money", note="All recorded invoice profit", section="Business Overview"),
                    ModuleMetricItem(key="overview_customers", label="Customers", value=int(active_customers), format="number", note="Active customer base", section="Business Overview"),
                    ModuleMetricItem(key="overview_low_stock", label="Low Stock", value=all_time.low_stock_count, format="number", note="Products at/below base reorder", tone="warn" if all_time.low_stock_count else "good", section="Business Overview"),
                    # Add current-month performance without removing the original row.
                    ModuleMetricItem(key="month_sales", label="This Month Sales", value=current.revenue, format="money", note=month_note, section="This Month"),
                    ModuleMetricItem(key="average_sale", label="Average Sale", value=current.average_order_value, format="money", note=f"{current.invoice_count} invoice(s) this month", section="This Month"),
                    ModuleMetricItem(key="sales_change", label="Sales Change", value=self._growth(current.revenue, previous.revenue), format="percent", note=compare_note, section="This Month"),
                    ModuleMetricItem(key="month_gross_profit", label="This Month Gross Profit", value=current.gross_profit, format="money", note=f"Margin {current.profit_margin_percent}%", section="This Month"),
                    ModuleMetricItem(key="month_expenses", label="This Month Expenses", value=current.expenses, format="money", note=month_note, section="This Month"),
                ]
            else:
                all_docs = list(db.scalars(select(SalesDocument).where(SalesDocument.business_id==business_id)).all())
                total_invoices = sum(1 for d in all_docs if str(d.document_type or '').upper()=="INVOICE")
                total_quotations = sum(1 for d in all_docs if str(d.document_type or '').upper()=="QUOTATION")
                metrics = [
                    # Preserve the original Sales KPI row.
                    ModuleMetricItem(key="documents", label="Documents", value=len(all_docs), format="number", note="Invoices & quotations", section="Sales Overview"),
                    ModuleMetricItem(key="total_invoices", label="Invoices", value=total_invoices, format="number", note="All invoice documents", section="Sales Overview"),
                    ModuleMetricItem(key="quotations", label="Quotations", value=total_quotations, format="number", note="All quotation documents", section="Sales Overview"),
                    ModuleMetricItem(key="outstanding", label="Outstanding", value=all_time.receivables, format="money", note="All open invoice balances", tone="warn" if all_time.receivables > 0 else "good", section="Sales Overview"),
                    # New monthly sales metrics.
                    ModuleMetricItem(key="month_sales", label="This Month Sales", value=current.revenue, format="money", note=month_note, section="This Month Performance"),
                    ModuleMetricItem(key="average_sale", label="Average Sale", value=current.average_order_value, format="money", note=f"{current.invoice_count} invoice(s) this month", section="This Month Performance"),
                    ModuleMetricItem(key="sales_change", label="Sales Change", value=self._growth(current.revenue, previous.revenue), format="percent", note=compare_note, section="This Month Performance"),
                    ModuleMetricItem(key="gross_profit", label="Gross Profit", value=current.gross_profit, format="money", note=f"Margin {current.profit_margin_percent}%", section="This Month Performance"),
                    ModuleMetricItem(key="month_invoice_count", label="Invoices This Month", value=current.invoice_count, format="number", note="Issued / paid this month", section="This Month Performance"),
                ]

        elif domain == "inventory":
            products = list(db.scalars(select(Inventory).where(Inventory.business_id==business_id, Inventory.status=="ACTIVE")).all())
            stock_units = sum(int(p.current_stock or 0) for p in products)
            stock_value = sum(Decimal(str(p.current_stock or 0)) * self._current_price_value(p, "cost_price") for p in products)
            demand_day = sum(Decimal(str(p.event_adjusted_daily_demand or p.predicted_daily_demand or p.average_daily_demand or 0)) for p in products)
            reorder_items = [p for p in products if int(p.recommended_order_quantity or 0) > 0 or int(p.current_stock or 0) <= int(p.dynamic_reorder_level if p.dynamic_reorder_level is not None else p.reorder_level or 0)]
            order_units = sum(max(0, int(p.recommended_order_quantity or 0)) for p in products)
            event_units = sum(max(0, int(p.event_stock_adjustment or 0)) for p in products)
            covers = [Decimal(str(p.stock_cover_days)) for p in products if p.stock_cover_days is not None and Decimal(str(p.stock_cover_days)) >= 0]
            avg_cover = (sum(covers, Decimal("0")) / len(covers)) if covers else Decimal("0")
            metrics = [
                # Preserve the previous Inventory KPI row.
                ModuleMetricItem(key="items", label="Items", value=len(products), format="number", note="Total active inventory", section="Inventory Overview"),
                ModuleMetricItem(key="ai_reorder_alerts", label="AI Reorder Alerts", value=len(reorder_items), format="number", note="Needs replenishment", tone="warn" if reorder_items else "good", tag="AI", section="Inventory Overview"),
                ModuleMetricItem(key="stock_units", label="Stock Units", value=stock_units, format="number", note="Physical stock", section="Inventory Overview"),
                ModuleMetricItem(key="suggested_order", label="Suggested Order", value=order_units, format="number", note="Latest planning quantity", tag="AI", section="Inventory Overview"),
                # Additional value and planning metrics.
                ModuleMetricItem(key="stock_value", label="Stock Value", value=money(stock_value), format="money", note="Current stock at recorded cost", section="Planning & Value"),
                ModuleMetricItem(key="daily_demand", label="Demand / Day", value=pct(demand_day), format="number2", note="Latest product planning", tag="AI", section="Planning & Value"),
                ModuleMetricItem(key="reorder_attention", label="Need Reorder", value=len(reorder_items), format="number", note="Dynamic planning attention", tone="warn" if reorder_items else "good", tag="AI", section="Planning & Value"),
                ModuleMetricItem(key="stock_cover", label="Avg Stock Cover", value=pct(avg_cover), format="days", note=f"Event adjustment +{event_units} unit(s)" if event_units else "Across planned products", tag="AI", section="Planning & Value"),
            ]

        elif domain == "customers":
            customers = list(db.scalars(select(Customer).where(Customer.business_id==business_id, Customer.status=="ACTIVE")).all())
            docs = self._docs(db, business_id=business_id, from_date=start, to_date=end)
            known_docs = [d for d in docs if d.customer_id is not None]
            customer_ids = {d.customer_id for d in known_docs}
            customer_sales = sum((Decimal(str(d.gross_amount or 0))-Decimal(str(d.tax_amount or 0)) for d in known_docs), Decimal("0"))
            new_count = sum(1 for c in customers if c.created_at and start <= c.created_at.date() <= end)
            all_docs = self._docs(db, business_id=business_id, from_date=None, to_date=end)
            counts = defaultdict(int)
            for d in all_docs:
                if d.customer_id is not None: counts[d.customer_id] += 1
            repeat_customers = sum(1 for v in counts.values() if v >= 2)
            repeat_rate = (Decimal(repeat_customers) / Decimal(len(counts)) * 100) if counts else Decimal("0")
            receivables = sum((Decimal(str(d.remaining_amount or 0)) for d in all_docs if d.customer_id is not None), Decimal("0"))
            avg_spend = customer_sales / len(customer_ids) if customer_ids else Decimal("0")
            feedback_rows = list(db.scalars(
                select(CustomerInteraction).where(
                    CustomerInteraction.business_id == business_id,
                    CustomerInteraction.interaction_type == "FEEDBACK",
                )
            ).all())
            feedback_ratings = [float((x.interaction_data or {}).get("rating")) for x in feedback_rows if (x.interaction_data or {}).get("rating") is not None]
            avg_rating = (sum(feedback_ratings) / len(feedback_ratings)) if feedback_ratings else None
            metrics = [
                # Preserve the previous Customer KPI row.
                ModuleMetricItem(key="total_customers", label="Customers", value=len(customers), format="number", note="Active customer records", section="Customer Overview"),
                ModuleMetricItem(key="repeat_rate", label="Repeat Rate", value=pct(repeat_rate), format="percent", note="Returning customers", section="Customer Overview"),
                ModuleMetricItem(key="outstanding", label="Outstanding", value=money(receivables), format="money", note="Customer receivables", tone="warn" if receivables > 0 else "good", section="Customer Overview"),
                ModuleMetricItem(key="average_rating", label="Average Rating", value=pct(avg_rating or 0), format="number2", note="Rated feedback / 5", section="Customer Overview"),
                # New monthly customer activity metrics.
                ModuleMetricItem(key="active_this_month", label="Active This Month", value=len(customer_ids), format="number", note="Customers with invoice activity", section="This Month Activity"),
                ModuleMetricItem(key="new_customers", label="New This Month", value=new_count, format="number", note=month_note, section="This Month Activity"),
                ModuleMetricItem(key="avg_customer_spend", label="Avg Customer Spend", value=money(avg_spend), format="money", note="Among active customers", section="This Month Activity"),
                ModuleMetricItem(key="customer_sales", label="Customer Sales", value=money(customer_sales), format="money", note="Known-customer sales this month", section="This Month Activity"),
            ]

        elif domain == "suppliers":
            suppliers = list(db.scalars(select(Supplier).where(Supplier.business_id==business_id, Supplier.status=="ACTIVE")).all())
            pos = list(db.scalars(select(SupplierPurchaseOrder).where(SupplierPurchaseOrder.business_id==business_id)).all())
            month_pos = [p for p in pos if p.order_date and start <= p.order_date <= end]
            month_value = sum((Decimal(str(p.total_amount or 0)) for p in month_pos), Decimal("0"))
            avg_po = month_value / len(month_pos) if month_pos else Decimal("0")
            open_pos = [p for p in pos if str(p.status or "").upper() not in {"RECEIVED","CANCELLED","COMPLETED"}]
            lead_times = [(p.actual_delivery_date - p.order_date).days for p in pos if p.actual_delivery_date and p.order_date and p.actual_delivery_date >= p.order_date]
            avg_lead = Decimal(str(sum(lead_times) / len(lead_times))) if lead_times else Decimal("0")
            metrics = [
                ModuleMetricItem(key="suppliers", label="Active Suppliers", value=len(suppliers), format="number", note="Available supplier records"),
                ModuleMetricItem(key="month_purchases", label="This Month Purchases", value=money(month_value), format="money", note=month_note),
                ModuleMetricItem(key="purchase_orders", label="Purchase Orders", value=len(month_pos), format="number", note="Created this month"),
                ModuleMetricItem(key="average_po", label="Average PO", value=money(avg_po), format="money", note="This month average"),
                ModuleMetricItem(key="open_orders", label="Open Orders", value=len(open_pos), format="number", note="Awaiting completion", tone="warn" if open_pos else "good"),
                ModuleMetricItem(key="avg_lead_time", label="Avg Delivery Time", value=pct(avg_lead), format="days", note="Based on received orders"),
            ]

        elif domain == "expenses":
            all_expenses = list(db.scalars(select(Expense).where(Expense.business_id==business_id)).all())
            recognized = lambda x: str(x.status or "").upper() in {"APPROVED","PAID"}
            cur = [x for x in all_expenses if x.expense_date and start <= x.expense_date <= end and recognized(x)]
            prev = [x for x in all_expenses if x.expense_date and prev_start <= x.expense_date <= prev_end and recognized(x)]
            cur_total = sum((Decimal(str(x.expense_amount or 0)) for x in cur), Decimal("0"))
            prev_total = sum((Decimal(str(x.expense_amount or 0)) for x in prev), Decimal("0"))
            avg_exp = cur_total / len(cur) if cur else Decimal("0")
            pending = [x for x in all_expenses if str(x.status or "").upper()=="PENDING"]
            pending_amount = sum((Decimal(str(x.expense_amount or 0)) for x in pending), Decimal("0"))
            paid_cur = sum((Decimal(str(x.expense_amount or 0)) for x in all_expenses if x.expense_date and start <= x.expense_date <= end and str(x.status or "").upper()=="PAID"), Decimal("0"))
            pending_count = sum(1 for x in all_expenses if str(x.status or "").upper()=="PENDING")
            approved_count = sum(1 for x in all_expenses if str(x.status or "").upper()=="APPROVED")
            paid_count = sum(1 for x in all_expenses if str(x.status or "").upper()=="PAID")
            metrics = [
                # Preserve the previous Expense KPI row.
                ModuleMetricItem(key="expense_records", label="Total", value=len(all_expenses), format="number", note="Expense records", section="Expense Register"),
                ModuleMetricItem(key="pending_records", label="Pending", value=pending_count, format="number", note="Awaiting review", tone="warn" if pending_count else "good", section="Expense Register"),
                ModuleMetricItem(key="approved_records", label="Approved", value=approved_count, format="number", note="Ready to pay", section="Expense Register"),
                ModuleMetricItem(key="paid_records", label="Paid", value=paid_count, format="number", note="Completed", section="Expense Register"),
                # New current-month spending metrics.
                ModuleMetricItem(key="month_expenses", label="This Month Expenses", value=money(cur_total), format="money", note=month_note, section="This Month Performance"),
                ModuleMetricItem(key="average_expense", label="Average Expense", value=money(avg_exp), format="money", note=f"{len(cur)} approved/paid expense(s)", section="This Month Performance"),
                ModuleMetricItem(key="expense_change", label="Expense Change", value=self._growth(cur_total, prev_total), format="percent", note=compare_note, section="This Month Performance"),
                ModuleMetricItem(key="paid_expenses", label="Paid This Month", value=money(paid_cur), format="money", note="Completed expense payments", section="This Month Performance"),
                ModuleMetricItem(key="pending_amount", label="Pending Amount", value=money(pending_amount), format="money", note="Not yet approved/paid", tone="warn" if pending_amount > 0 else "good", section="This Month Performance"),
            ]

        elif domain == "finance":
            txs = list(db.scalars(select(FinancialTransaction).where(FinancialTransaction.business_id==business_id, FinancialTransaction.transaction_date>=start, FinancialTransaction.transaction_date<=end, FinancialTransaction.status=="COMPLETED")).all())
            inflow_types={"SALE_PAYMENT","CAPITAL","LOAN_RECEIPT"};outflow_types={"EXPENSE","PAYROLL","TAX_PAYMENT","LOAN_PAYMENT"}
            cash_in=sum((Decimal(str(t.transaction_amount or 0)) for t in txs if str(t.transaction_type or "").upper() in inflow_types),Decimal("0"))
            cash_out=sum((Decimal(str(t.transaction_amount or 0)) for t in txs if str(t.transaction_type or "").upper() in outflow_types),Decimal("0"))
            loans=Decimal(str(db.scalar(select(func.coalesce(func.sum(Loan.outstanding_principal),0)).where(Loan.business_id==business_id,Loan.status=="ACTIVE")) or 0))
            capital=sum((Decimal(str(t.transaction_amount or 0)) for t in txs if str(t.transaction_type or "").upper()=="CAPITAL"),Decimal("0"))
            metrics=[
                ModuleMetricItem(key="cash_in",label="Cash In",value=money(cash_in),format="money",note=month_note),
                ModuleMetricItem(key="cash_out",label="Cash Out",value=money(cash_out),format="money",note=month_note),
                ModuleMetricItem(key="net_cash",label="Net Cash Movement",value=money(cash_in-cash_out),format="money",note="Cash in minus cash out",tone="good" if cash_in>=cash_out else "warn"),
                ModuleMetricItem(key="transactions",label="Transactions",value=len(txs),format="number",note="Completed this month"),
                ModuleMetricItem(key="capital",label="Capital Added",value=money(capital),format="money",note="Owner capital this month"),
                ModuleMetricItem(key="loan_balance",label="Loan Balance",value=money(loans),format="money",note="Outstanding principal",tone="warn" if loans>0 else "good"),
            ]

        elif domain == "accounting":
            net_result=Decimal(str(current.gross_profit or 0))-Decimal(str(current.expenses or 0))
            metrics=[
                ModuleMetricItem(key="revenue",label="This Month Revenue",value=current.revenue,format="money",note=month_note),
                ModuleMetricItem(key="gross_profit",label="Gross Profit",value=current.gross_profit,format="money",note="Sales less recorded product cost"),
                ModuleMetricItem(key="expenses",label="Operating Expenses",value=current.expenses,format="money",note="Approved / paid expenses"),
                ModuleMetricItem(key="net_result",label="Operating Result",value=money(net_result),format="money",note="Gross profit less recorded expenses",tone="good" if net_result>=0 else "warn"),
                ModuleMetricItem(key="margin",label="Gross Margin",value=current.profit_margin_percent,format="percent",note="Current month margin"),
                ModuleMetricItem(key="pending_journals",label="Pending Journals",value=current.pending_accounting_count,format="number",note="Automatic journals awaiting review",tone="warn" if current.pending_accounting_count else "good"),
            ]

        elif domain == "assets":
            assets=list(db.scalars(select(Asset).where(Asset.business_id==business_id)).all())
            active=[a for a in assets if str(a.status or "").upper()=="ACTIVE"]
            additions=[a for a in assets if a.purchase_date and start<=a.purchase_date<=end]
            total_value=sum((Decimal(str(a.current_value or 0)) for a in active),Decimal("0"))
            purchase_total=sum((Decimal(str(a.purchase_cost or 0)) for a in active),Decimal("0"))
            additions_value=sum((Decimal(str(a.purchase_cost or 0)) for a in additions),Decimal("0"))
            depreciation=max(Decimal("0"),purchase_total-total_value)
            disposed=[a for a in assets if a.disposed_date and start<=a.disposed_date<=end]
            metrics=[
                ModuleMetricItem(key="active_assets",label="Active Assets",value=len(active),format="number",note="Currently held assets"),
                ModuleMetricItem(key="asset_value",label="Current Asset Value",value=money(total_value),format="money",note="Current recorded value"),
                ModuleMetricItem(key="additions",label="Added This Month",value=len(additions),format="number",note=month_note),
                ModuleMetricItem(key="additions_value",label="Asset Purchases",value=money(additions_value),format="money",note="Purchase cost this month"),
                ModuleMetricItem(key="depreciation",label="Value Reduced",value=money(depreciation),format="money",note="Purchase cost less current value"),
                ModuleMetricItem(key="disposed",label="Disposed This Month",value=len(disposed),format="number",note="Asset disposals"),
            ]

        elif domain == "tax":
            records=list(db.scalars(select(TaxPaymentRecord).where(TaxPaymentRecord.business_id==business_id)).all())
            due=sum((max(Decimal("0"),Decimal(str(r.amount_due or 0))-Decimal(str(r.amount_paid or 0))) for r in records if str(r.status or "").upper() not in {"PAID","CANCELLED"}),Decimal("0"))
            paid_month=sum((Decimal(str(r.amount_paid or 0)) for r in records if r.payment_date and start<=r.payment_date<=end),Decimal("0"))
            due_soon=[r for r in records if r.due_date and end<=r.due_date<=end+timedelta(days=30) and Decimal(str(r.amount_due or 0))>Decimal(str(r.amount_paid or 0))]
            overdue=[r for r in records if r.due_date and r.due_date<end and Decimal(str(r.amount_due or 0))>Decimal(str(r.amount_paid or 0))]
            metrics=[
                ModuleMetricItem(key="tax_due",label="Tax Outstanding",value=money(due),format="money",note="Across open tax records",tone="warn" if due>0 else "good"),
                ModuleMetricItem(key="paid_month",label="Paid This Month",value=money(paid_month),format="money",note=month_note),
                ModuleMetricItem(key="due_soon",label="Due Next 30 Days",value=len(due_soon),format="number",note="Upcoming tax obligations",tone="warn" if due_soon else "good"),
                ModuleMetricItem(key="overdue",label="Overdue",value=len(overdue),format="number",note="Past due and unpaid",tone="bad" if overdue else "good"),
                ModuleMetricItem(key="records",label="Tax Records",value=len(records),format="number",note="Business payment records"),
            ]

        elif domain == "team":
            members=list(db.scalars(select(BusinessUser).where(BusinessUser.business_id==business_id,BusinessUser.status=="ACTIVE")).all())
            employees=[m for m in members if str(m.role or "").upper()=="EMPLOYEE"]
            payrolls=list(db.scalars(select(Payroll).where(Payroll.business_id==business_id,Payroll.payperiod_end_date>=start,Payroll.payperiod_end_date<=end)).all())
            payroll_total=sum((Decimal(str(p.total_pay or 0)) for p in payrolls),Decimal("0"))
            avg_pay=payroll_total/len(payrolls) if payrolls else Decimal("0")
            paid=sum((Decimal(str(p.total_pay or 0)) for p in payrolls if str(p.status or "").upper()=="PAID"),Decimal("0"))
            pending=[p for p in payrolls if str(p.status or "").upper() not in {"PAID","CANCELLED"}]
            overtime=sum((Decimal(str(p.overtime_pay or 0)) for p in payrolls),Decimal("0"))
            metrics=[
                ModuleMetricItem(key="team_members",label="Team Members",value=len(members),format="number",note="Active business users"),
                ModuleMetricItem(key="employees",label="Employees",value=len(employees),format="number",note="Active employee roles"),
                ModuleMetricItem(key="payroll",label="This Month Payroll",value=money(payroll_total),format="money",note=month_note),
                ModuleMetricItem(key="average_pay",label="Average Payroll",value=money(avg_pay),format="money",note=f"Across {len(payrolls)} payroll record(s)"),
                ModuleMetricItem(key="paid_payroll",label="Payroll Paid",value=money(paid),format="money",note="Paid this month"),
                ModuleMetricItem(key="overtime",label="Overtime Pay",value=money(overtime),format="money",note=f"{len(pending)} payroll record(s) still open" if pending else "No open payroll records"),
            ]

        data=ModuleMetricsRead(domain=domain,period_start=start.isoformat(),period_end=end.isoformat(),comparison_start=prev_start.isoformat(),comparison_end=prev_end.isoformat(),metrics=metrics)
        return APIResponse(success=True,message=f"{domain.title()} module metrics retrieved successfully.",data=data,error=None)

service=AnalyticsService()
