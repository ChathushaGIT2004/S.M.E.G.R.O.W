from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.models.accounting import GeneralLedger, JournalEntry, JournalLine
from app.models.ai_insight import AIInsight
from app.models.asset import Asset
from app.models.business import Business
from app.models.business_user import BusinessUser
from app.models.customer import Customer
from app.models.expense import Expense
from app.models.financial_transaction import FinancialTransaction
from app.models.inventory import Inventory
from app.models.item import SalesDocumentLine
from app.models.loan import Loan
from app.models.payroll import Payroll
from app.models.purchase_order import SupplierPurchaseOrder
from app.models.sales_document import SalesDocument
from app.models.supplier import Supplier
from app.models.tax import TaxPaymentRecord
from app.models.user import User
from app.domains.accounting.core.reports import report_service as accounting_reports
from app.domains.accounting.core.service import accounting_service
from app.domains.reporting.reports.catalog import DOMAINS, STANDARD_REPORTS
from app.domains.reporting.reports.schema import ReportConfiguration

ZERO = Decimal("0")
CENT = Decimal("0.01")


def D(value) -> Decimal:
    if value is None:
        return ZERO
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def money(value):
    return float(D(value).quantize(CENT))


def iso(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


class ReportEngine:
    def __init__(self):
        self.standard_keys = {x[0] for x in STANDARD_REPORTS}

    # ------------------------------------------------------------
    # Common metadata / period helpers
    # ------------------------------------------------------------
    def business_meta(self, db: Session, business_id: int, business_user_id: int | None = None):
        business = db.get(Business, business_id)
        generated_by = None
        if business_user_id:
            bu = db.get(BusinessUser, business_user_id)
            if bu:
                user = db.get(User, bu.user_id)
                generated_by = user.name if user else None
        return {
            "business_id": business_id,
            "business_name": business.name if business else f"Business {business_id}",
            "legal_name": business.legal_name if business else None,
            "registration_no": business.registration_no if business else None,
            "tax_id": business.tax_id if business else None,
            "address": business.address if business else None,
            "contact_number": business.contact_number if business else None,
            "email": business.email if business else None,
            "currency": (business.currency if business else "LKR") or "LKR",
            "logo_url": business.logo_url if business else None,
            "branding": (business.branding or {}) if business else {},
            "generated_by": generated_by,
        }

    @staticmethod
    def normalize_period(config: ReportConfiguration):
        today = date.today()
        start = config.start_date or today.replace(day=1)
        end = config.end_date or today
        if end < start:
            raise HTTPException(400, "end_date cannot be earlier than start_date")
        return start, end, config.as_of_date or end

    @staticmethod
    def comparison_period(start: date, end: date, mode: str):
        mode = str(mode or "NONE").upper()
        if mode == "NONE":
            return None
        days = (end - start).days
        if mode == "PREVIOUS_PERIOD":
            prev_end = start - timedelta(days=1)
            return prev_end - timedelta(days=days), prev_end
        if mode == "PREVIOUS_MONTH":
            first = start.replace(day=1)
            prev_end_month = first - timedelta(days=1)
            prev_start = prev_end_month.replace(day=1)
            same_days = min(days, (prev_end_month - prev_start).days)
            return prev_start, prev_start + timedelta(days=same_days)
        if mode == "PREVIOUS_YEAR":
            try:
                return start.replace(year=start.year - 1), end.replace(year=end.year - 1)
            except ValueError:
                return start.replace(year=start.year - 1, day=28), end.replace(year=end.year - 1, day=28)
        return None

    @staticmethod
    def _metric(label, value, fmt="number", note=None, key=None):
        return {"key": key or label.lower().replace(" ", "_"), "label": label, "value": iso(value), "format": fmt, "note": note}

    @staticmethod
    def _column(key, label, fmt="text"):
        return {"key": key, "label": label, "format": fmt}

    @staticmethod
    def _field_catalog(domain: str):
        return {k: {"key": k, "label": label, "format": fmt} for k, label, fmt in DOMAINS[domain]["fields"]}

    @staticmethod
    def _selected_columns(domain: str, config: ReportConfiguration, defaults: list[str]):
        field_map = ReportEngine._field_catalog(domain)
        fields = [x for x in config.fields if x in field_map] or defaults
        return [field_map[x] for x in fields]

    @staticmethod
    def _user_names(db: Session, business_id: int):
        rows = db.execute(
            select(BusinessUser.business_user_id, User.name)
            .join(User, User.user_id == BusinessUser.user_id)
            .where(BusinessUser.business_id == business_id)
        ).all()
        return {row[0]: row[1] for row in rows}

    @staticmethod
    def _price(item: Inventory, key: str):
        price = item.price or {}
        current = price.get("current", price) if isinstance(price, dict) else {}
        aliases = {
            "selling_price": ["selling_price", "retail_price", "price"],
            "cost_price": ["cost_price", "cost", "purchase_price"],
            "wholesale_price": ["wholesale_price"],
        }
        for name in aliases.get(key, [key]):
            value = current.get(name) if isinstance(current, dict) else None
            if value is not None:
                try: return D(value)
                except Exception: pass
        return ZERO

    @staticmethod
    def _apply_basic_filters(rows: list[dict], filters: dict[str, Any]):
        if not filters:
            return rows
        result = []
        for row in rows:
            ok = True
            for key, wanted in filters.items():
                if wanted in (None, "", [], "ALL", "all"):
                    continue
                value = row.get(key)
                if key in {"min_amount", "max_amount"}:
                    continue
                if isinstance(wanted, list):
                    ok = str(value) in {str(x) for x in wanted}
                else:
                    ok = str(value or "").upper() == str(wanted).upper()
                if not ok: break
            amount = row.get("amount", row.get("sales_revenue", row.get("stock_value")))
            if ok and filters.get("min_amount") not in (None, "") and amount is not None:
                ok = float(amount) >= float(filters["min_amount"])
            if ok and filters.get("max_amount") not in (None, "") and amount is not None:
                ok = float(amount) <= float(filters["max_amount"])
            if ok: result.append(row)
        return result

    @staticmethod
    def _group_label(row: dict, group_by: str | None):
        if not group_by:
            return None
        if group_by in {"product", "item_name"}: return row.get("item_name") or row.get("name") or "Other"
        if group_by == "customer": return row.get("customer_name") or "Walk-in / Unassigned"
        if group_by == "employee": return row.get("employee") or "Employee"
        if group_by in row: return row.get(group_by) or "Unspecified"
        date_value = row.get("document_date") or row.get("expense_date") or row.get("transaction_date") or row.get("period_end") or row.get("purchase_date")
        if not date_value: return "Unspecified"
        if isinstance(date_value, str):
            try: date_value = date.fromisoformat(date_value[:10])
            except Exception: return str(date_value)
        if group_by == "day": return date_value.isoformat()
        if group_by == "week": return f"{date_value.isocalendar().year}-W{date_value.isocalendar().week:02d}"
        if group_by == "month": return date_value.strftime("%Y-%m")
        return str(row.get(group_by) or "Unspecified")

    def _group_summary(self, rows: list[dict], columns: list[dict], group_by: str | None):
        if not group_by or not rows:
            return {"columns": [], "rows": []}
        numeric = [c for c in columns if c.get("format") in {"money", "number"}][:4]
        buckets = {}
        for row in rows:
            label = str(self._group_label(row, group_by) or "Unspecified")
            bucket = buckets.setdefault(label, {"group": label, "count": 0})
            bucket["count"] += 1
            for col in numeric:
                key = col["key"]
                try: bucket[key] = float(bucket.get(key, 0) or 0) + float(row.get(key) or 0)
                except Exception: pass
        group_columns = [self._column("group", group_by.replace("_", " ").title()), self._column("count", "Count", "number")] + numeric
        return {"columns": group_columns, "rows": list(buckets.values())[:100]}

    def _chart_from_rows(self, rows: list[dict], config: ReportConfiguration):
        charts = []
        specs = config.charts[:4]
        for spec in specs:
            group_by = spec.group_by or config.group_by
            metric = spec.metric or "count"
            grouped = defaultdict(float)
            for row in rows:
                label = self._group_label(row, group_by) or "All"
                if metric == "count": value = 1
                else:
                    raw = row.get(metric)
                    if raw is None:
                        raw = row.get("sales_revenue" if metric in {"sales", "revenue", "total_sales"} else metric, 0)
                    try: value = float(raw or 0)
                    except Exception: value = 0
                grouped[str(label)] += value
            items = list(grouped.items())[:18]
            charts.append({
                "type": str(spec.type or "BAR").upper(),
                "title": spec.title or f"{metric.replace('_',' ').title()} by {(group_by or 'group').replace('_',' ').title()}",
                "labels": [x[0] for x in items],
                "values": [round(x[1], 2) for x in items],
                "format": "money" if metric in {"sales", "revenue", "total_sales", "sales_revenue", "gross_profit", "amount", "net_pay", "stock_value"} else "number",
            })
        return charts

    # ------------------------------------------------------------
    # Custom operational domains
    # ------------------------------------------------------------
    def _sales(self, db: Session, business_id: int, config: ReportConfiguration, start: date, end: date):
        names = self._user_names(db, business_id)
        docs = list(db.scalars(select(SalesDocument).where(
            SalesDocument.business_id == business_id,
            SalesDocument.document_type == "INVOICE",
            SalesDocument.document_status != "CANCELLED",
            SalesDocument.document_date >= start,
            SalesDocument.document_date <= end,
        ).order_by(SalesDocument.document_date.desc())).all())
        customer_ids = {d.customer_id for d in docs if d.customer_id}
        customers = {x.customer_id: x for x in db.scalars(select(Customer).where(Customer.customer_id.in_(customer_ids))).all()} if customer_ids else {}
        doc_ids = [d.document_id for d in docs]
        lines_by_doc = defaultdict(list)
        if doc_ids:
            for line in db.scalars(select(SalesDocumentLine).where(SalesDocumentLine.document_id.in_(doc_ids))).all():
                lines_by_doc[line.document_id].append(line)
        line_mode = bool(set(config.fields) & {"item_name", "quantity", "unit_price", "sales_revenue", "discount", "tax", "gross_profit"}) or config.group_by in {"product"}
        rows = []
        for d in docs:
            snapshot = d.customer_snapshot or {}
            customer_name = snapshot.get("customer_name") or snapshot.get("name") or (customers.get(d.customer_id).customer_name if d.customer_id in customers else "Walk-in / Unassigned")
            base = {
                "document_number": d.document_number or f"INV-{d.document_id}", "document_date": d.document_date,
                "customer_name": customer_name, "status": d.document_status, "sale_channel": d.sale_channel,
                "paid": money(d.paid_amount), "outstanding": money(d.remaining_amount), "due_date": d.due_date,
                "created_by": names.get(d.created_by, "—"),
            }
            if line_mode:
                for line in lines_by_doc.get(d.document_id, []):
                    rows.append({**base, "item_name": line.item_name, "quantity": float(D(line.quantity)), "unit_price": money(line.unit_price),
                                 "sales_revenue": money(line.total_amount), "discount": money(line.discount_amount), "tax": money(line.tax_amount),
                                 "gross_profit": money(line.gross_profit)})
            else:
                gp = sum((D(x.gross_profit) for x in lines_by_doc.get(d.document_id, [])), ZERO)
                qty = sum((D(x.quantity) for x in lines_by_doc.get(d.document_id, [])), ZERO)
                rows.append({**base, "item_name": None, "quantity": float(qty), "unit_price": None, "sales_revenue": money(d.gross_amount),
                             "discount": money(d.discount_amount), "tax": money(d.tax_amount), "gross_profit": money(gp)})
        rows = self._apply_basic_filters(rows, config.filters)
        total_sales = sum((D(d.gross_amount) for d in docs), ZERO)
        gp = sum((D(x.gross_profit) for lines in lines_by_doc.values() for x in lines), ZERO)
        qty = sum((D(x.quantity) for lines in lines_by_doc.values() for x in lines), ZERO)
        outstanding = sum((D(d.remaining_amount) for d in docs), ZERO)
        metrics = {
            "total_sales": self._metric("Total Sales", money(total_sales), "money"),
            "average_sale": self._metric("Average Sale", money(total_sales / len(docs) if docs else 0), "money"),
            "gross_profit": self._metric("Gross Profit", money(gp), "money"),
            "gross_margin": self._metric("Gross Margin", round(float(gp / total_sales * 100), 2) if total_sales else 0, "percent"),
            "invoice_count": self._metric("Invoices", len(docs), "number"),
            "quantity_sold": self._metric("Quantity Sold", float(qty), "number"),
            "outstanding": self._metric("Outstanding", money(outstanding), "money"),
        }
        cmp = self.comparison_period(start, end, config.comparison)
        if cmp:
            prev = db.scalar(select(func.coalesce(func.sum(SalesDocument.gross_amount), 0)).where(
                SalesDocument.business_id == business_id, SalesDocument.document_type == "INVOICE",
                SalesDocument.document_status != "CANCELLED", SalesDocument.document_date >= cmp[0], SalesDocument.document_date <= cmp[1]))
            growth = ((total_sales - D(prev)) / D(prev) * 100) if D(prev) else ZERO
            metrics["sales_growth"] = self._metric("Sales Growth", round(float(growth), 2), "percent", f"Compared with {cmp[0]} – {cmp[1]}")
        else:
            metrics["sales_growth"] = self._metric("Sales Growth", 0, "percent", "Enable comparison to calculate")
        return rows, metrics

    def _inventory(self, db, business_id, config, start, end):
        items = list(db.scalars(select(Inventory).where(Inventory.business_id == business_id).order_by(Inventory.name)).all())
        rows = []
        stock_value = ZERO; units = 0; low = 0; out = 0; suggested = 0; slow_dead = ZERO; covers = []
        for x in items:
            cost = self._price(x, "cost_price"); sell = self._price(x, "selling_price")
            value = cost * D(x.current_stock)
            effective_reorder = x.dynamic_reorder_level if x.dynamic_reorder_level is not None else x.reorder_level
            demand = x.event_adjusted_daily_demand if x.event_adjusted_daily_demand is not None else (x.predicted_daily_demand if x.predicted_daily_demand is not None else x.average_daily_demand)
            qty = max(int(x.recommended_order_quantity or 0), int(x.event_stock_adjustment or 0))
            rows.append({"inventory_id": x.inventory_id, "name": x.name, "inventory_type": x.inventory_type, "current_stock": x.current_stock,
                         "selling_price": money(sell), "cost_price": money(cost), "stock_value": money(value), "reorder_level": x.reorder_level,
                         "dynamic_reorder_level": x.dynamic_reorder_level, "recommended_order_quantity": qty,
                         "demand_per_day": float(D(demand)) if demand is not None else 0, "stock_cover_days": float(D(x.stock_cover_days)) if x.stock_cover_days is not None else None,
                         "movement_class": x.movement_class, "inventory_ai_status": x.inventory_ai_status, "status": x.status})
            stock_value += value; units += int(x.current_stock or 0); suggested += qty
            if int(x.current_stock or 0) <= 0: out += 1
            if int(x.current_stock or 0) <= int(effective_reorder or 0): low += 1
            if str(x.movement_class or "").upper() in {"SLOW_MOVING", "SLOW", "DEAD_STOCK", "DEAD"}: slow_dead += value
            if x.stock_cover_days is not None: covers.append(float(D(x.stock_cover_days)))
        rows = self._apply_basic_filters(rows, config.filters)
        metrics = {
            "stock_value": self._metric("Stock Value", money(stock_value), "money"), "stock_units": self._metric("Stock Units", units),
            "low_stock": self._metric("Need Reorder", low), "out_of_stock": self._metric("Out of Stock", out),
            "suggested_order": self._metric("Suggested Order", suggested), "slow_dead_value": self._metric("Slow / Dead Stock Value", money(slow_dead), "money"),
            "average_stock_cover": self._metric("Average Stock Cover", round(sum(covers)/len(covers), 1) if covers else 0, "number", "Days"),
        }
        return rows, metrics

    def _customers(self, db, business_id, config, start, end):
        customers = list(db.scalars(select(Customer).where(Customer.business_id == business_id).order_by(Customer.customer_name)).all())
        docs = list(db.scalars(select(SalesDocument).where(SalesDocument.business_id == business_id, SalesDocument.document_type == "INVOICE", SalesDocument.document_status != "CANCELLED")).all())
        agg = defaultdict(lambda: {"count":0,"spent":ZERO,"out":ZERO,"last":None,"period_count":0})
        for d in docs:
            if not d.customer_id: continue
            a=agg[d.customer_id]; a["count"]+=1; a["spent"]+=D(d.gross_amount); a["out"]+=D(d.remaining_amount); a["last"] = max(a["last"] or d.document_date, d.document_date)
            if start <= d.document_date <= end: a["period_count"] += 1
        rows=[]
        for c in customers:
            a=agg[c.customer_id]
            rows.append({"customer_name":c.customer_name,"contact_number":c.contact_number,"email":c.email,"status":c.status,
                         "invoice_count":a["count"],"total_spent":money(a["spent"]),"outstanding":money(a["out"]),"last_purchase":a["last"],"created_at":c.created_at.date() if c.created_at else None})
        rows=self._apply_basic_filters(rows,config.filters)
        active=sum(1 for c in customers if agg[c.customer_id]["period_count"]>0); new=sum(1 for c in customers if c.created_at and start <= c.created_at.date() <= end)
        total_spent=sum((a["spent"] for a in agg.values()),ZERO); repeat=sum(1 for c in customers if agg[c.customer_id]["count"]>=2); receivables=sum((a["out"] for a in agg.values()),ZERO)
        metrics={"customers":self._metric("Customers",len(customers)),"active_customers":self._metric("Active This Period",active),"new_customers":self._metric("New Customers",new),
                 "average_customer_spend":self._metric("Average Customer Spend",money(total_spent/len(customers) if customers else 0),"money"),
                 "repeat_rate":self._metric("Repeat Rate",round(repeat/len(customers)*100,2) if customers else 0,"percent"),"receivables":self._metric("Receivables",money(receivables),"money")}
        return rows,metrics

    def _suppliers(self, db,business_id,config,start,end):
        suppliers=list(db.scalars(select(Supplier).where(Supplier.business_id==business_id).order_by(Supplier.supplier_name)).all())
        pos=list(db.scalars(select(SupplierPurchaseOrder).where(SupplierPurchaseOrder.business_id==business_id)).all())
        agg=defaultdict(lambda:{"count":0,"purchases":ZERO,"open":0,"delivery":[]})
        for p in pos:
            a=agg[p.supplier_id]
            if start<=p.order_date<=end: a["count"]+=1;a["purchases"]+=D(p.total_amount)
            if str(p.status).upper() not in {"COMPLETED","CANCELLED","CLOSED","RECEIVED"}: a["open"]+=1
            if p.actual_delivery_date: a["delivery"].append((p.actual_delivery_date-p.order_date).days)
        rows=[]
        for s in suppliers:
            a=agg[s.supplier_id]
            rows.append({"supplier_name":s.supplier_name,"category":s.category,"contact_person":s.contact_person,"status":s.status,"purchase_orders":a["count"],
                         "purchases":money(a["purchases"]),"open_orders":a["open"],"average_delivery_days":round(sum(a["delivery"])/len(a["delivery"]),1) if a["delivery"] else None})
        rows=self._apply_basic_filters(rows,config.filters)
        period_pos=[p for p in pos if start<=p.order_date<=end]; total=sum((D(p.total_amount) for p in period_pos),ZERO); deliveries=[(p.actual_delivery_date-p.order_date).days for p in pos if p.actual_delivery_date]
        metrics={"active_suppliers":self._metric("Active Suppliers",sum(1 for s in suppliers if str(s.status).upper()=="ACTIVE")),"purchases":self._metric("Purchases",money(total),"money"),
                 "purchase_orders":self._metric("Purchase Orders",len(period_pos)),"average_po":self._metric("Average PO",money(total/len(period_pos) if period_pos else 0),"money"),
                 "open_orders":self._metric("Open Orders",sum(1 for p in pos if str(p.status).upper() not in {"COMPLETED","CANCELLED","CLOSED","RECEIVED"})),
                 "average_delivery_days":self._metric("Average Delivery Time",round(sum(deliveries)/len(deliveries),1) if deliveries else 0,"number","Days")}
        return rows,metrics

    def _expenses(self,db,business_id,config,start,end):
        names=self._user_names(db,business_id)
        items=list(db.scalars(select(Expense).where(Expense.business_id==business_id,Expense.expense_date>=start,Expense.expense_date<=end).order_by(Expense.expense_date.desc())).all())
        rows=[{"expense_date":x.expense_date,"expense_type":x.expense_type,"description":x.expense_description,"amount":money(x.expense_amount),"status":x.status,"created_by":names.get(x.created_by,"—")} for x in items]
        rows=self._apply_basic_filters(rows,config.filters); total=sum((D(x.expense_amount) for x in items),ZERO); pending=sum((D(x.expense_amount) for x in items if str(x.status).upper() in {"PENDING","APPROVED"}),ZERO); paid=sum((D(x.expense_amount) for x in items if x.paid_transaction_id),ZERO)
        metrics={"total_expenses":self._metric("Total Expenses",money(total),"money"),"average_expense":self._metric("Average Expense",money(total/len(items) if items else 0),"money"),
                 "largest_expense":self._metric("Largest Expense",money(max((D(x.expense_amount) for x in items),default=ZERO)),"money"),"pending_amount":self._metric("Pending Amount",money(pending),"money"),"paid_amount":self._metric("Paid Amount",money(paid),"money")}
        cmp=self.comparison_period(start,end,config.comparison)
        if cmp:
            prev=D(db.scalar(select(func.coalesce(func.sum(Expense.expense_amount),0)).where(Expense.business_id==business_id,Expense.expense_date>=cmp[0],Expense.expense_date<=cmp[1])))
            change=((total-prev)/prev*100) if prev else ZERO
            metrics["expense_change"]=self._metric("Expense Change",round(float(change),2),"percent",f"Compared with {cmp[0]} – {cmp[1]}")
        else: metrics["expense_change"]=self._metric("Expense Change",0,"percent","Enable comparison to calculate")
        return rows,metrics

    def _finance(self,db,business_id,config,start,end):
        items=list(db.scalars(select(FinancialTransaction).where(FinancialTransaction.business_id==business_id,FinancialTransaction.transaction_date>=start,FinancialTransaction.transaction_date<=end).order_by(FinancialTransaction.transaction_date.desc())).all())
        rows=[{"transaction_date":x.transaction_date,"transaction_type":x.transaction_type,"method":x.transaction_method,"purpose":x.transaction_purpose,"amount":money(x.transaction_amount),"reference_type":x.reference_type,"status":x.status} for x in items]
        rows=self._apply_basic_filters(rows,config.filters)
        inflow_words={"INCOME","INFLOW","RECEIPT","SALE","CAPITAL","LOAN_RECEIVED","CREDIT"}; outflow_words={"EXPENSE","OUTFLOW","PAYMENT","PURCHASE","WITHDRAWAL","DEBIT","LOAN_PAYMENT"}
        cash_in=ZERO;cash_out=ZERO
        for x in items:
            t=str(x.transaction_type or "").upper(); amt=D(x.transaction_amount)
            if any(w in t for w in inflow_words): cash_in+=amt
            elif any(w in t for w in outflow_words): cash_out+=amt
            elif amt>=0: cash_in+=amt
            else: cash_out+=abs(amt)
        return rows,{"cash_in":self._metric("Cash In",money(cash_in),"money"),"cash_out":self._metric("Cash Out",money(cash_out),"money"),"net_cash_movement":self._metric("Net Cash Movement",money(cash_in-cash_out),"money"),"transactions":self._metric("Transactions",len(items))}

    def _payroll(self,db,business_id,config,start,end):
        names=self._user_names(db,business_id)
        items=list(db.scalars(select(Payroll).where(Payroll.business_id==business_id,Payroll.payperiod_end_date>=start,Payroll.payperiod_start_date<=end).order_by(Payroll.payperiod_end_date.desc())).all())
        rows=[]
        for x in items:
            allowances=D(x.attendance_pay)+D(x.bonus_pay)+D(x.commission_pay)
            rows.append({"employee":names.get(x.business_user_id,f"Member {x.business_user_id}"),"period_start":x.payperiod_start_date,"period_end":x.payperiod_end_date,"basic_pay":money(x.basic_pay),"overtime_pay":money(x.overtime_pay),"allowances":money(allowances),"deductions":money(x.deduction_pay),"net_pay":money(x.total_pay),"payment_date":x.payment_date,"status":x.status})
        rows=self._apply_basic_filters(rows,config.filters); total=sum((D(x.total_pay) for x in items),ZERO); paid=sum((D(x.total_pay) for x in items if x.payment_date or str(x.status).upper()=="PAID"),ZERO); overtime=sum((D(x.overtime_pay) for x in items),ZERO)
        return rows,{"payroll_total":self._metric("Payroll Total",money(total),"money"),"paid_payroll":self._metric("Paid",money(paid),"money"),"upcoming_payroll":self._metric("Upcoming / Unpaid",money(total-paid),"money"),"employees":self._metric("Employees",len({x.business_user_id for x in items})),"overtime_pay":self._metric("Overtime Pay",money(overtime),"money")}

    def _assets(self,db,business_id,config,start,end):
        items=list(db.scalars(select(Asset).where(Asset.business_id==business_id).order_by(Asset.asset_name)).all())
        rows=[]; cost=ZERO;value=ZERO
        for x in items:
            dep=max(D(x.purchase_cost)-D(x.current_value),ZERO); rows.append({"asset_name":x.asset_name,"category":x.category,"purchase_date":x.purchase_date,"purchase_cost":money(x.purchase_cost),"current_value":money(x.current_value),"depreciation":money(dep),"status":x.status,"disposed_date":x.disposed_date});cost+=D(x.purchase_cost);value+=D(x.current_value)
        rows=self._apply_basic_filters(rows,config.filters)
        return rows,{"active_assets":self._metric("Active Assets",sum(1 for x in items if str(x.status).upper()=="ACTIVE")),"asset_cost":self._metric("Asset Cost",money(cost),"money"),"asset_value":self._metric("Current Value",money(value),"money"),"depreciation":self._metric("Value Reduced",money(max(cost-value,ZERO)),"money"),"disposed_assets":self._metric("Disposed",sum(1 for x in items if str(x.status).upper()=="DISPOSED"))}

    def _tax(self,db,business_id,config,start,end):
        items=list(db.scalars(select(TaxPaymentRecord).where(TaxPaymentRecord.business_id==business_id,TaxPaymentRecord.period_end>=start,TaxPaymentRecord.period_start<=end).order_by(TaxPaymentRecord.period_start.desc())).all())
        rows=[]; due=ZERO;paid=ZERO;out=ZERO;overdue=0
        for x in items:
            outstanding=max(D(x.amount_due)-D(x.amount_paid),ZERO); rows.append({"period_start":x.period_start,"period_end":x.period_end,"amount_due":money(x.amount_due),"amount_paid":money(x.amount_paid),"outstanding":money(outstanding),"due_date":x.due_date,"payment_date":x.payment_date,"status":x.status});due+=D(x.amount_due);paid+=D(x.amount_paid);out+=outstanding
            if outstanding>0 and x.due_date and x.due_date<date.today(): overdue+=1
        rows=self._apply_basic_filters(rows,config.filters)
        return rows,{"tax_due":self._metric("Tax Due",money(due),"money"),"tax_paid":self._metric("Tax Paid",money(paid),"money"),"tax_outstanding":self._metric("Outstanding",money(out),"money"),"overdue_records":self._metric("Overdue Records",overdue)}

    def _ai(self,db,business_id,config,start,end):
        items=list(db.scalars(select(AIInsight).where(AIInsight.business_id==business_id,AIInsight.prediction_date>=start,AIInsight.prediction_date<=end).order_by(AIInsight.prediction_date.desc(),AIInsight.generated_at.desc())).all())
        rows=[]; confidences=[]
        for x in items:
            confidence=float(D(x.confidence_score)*100) if x.confidence_score is not None else None
            if confidence is not None: confidences.append(confidence)
            rows.append({"prediction_date":x.prediction_date,"title":x.title or x.description or x.prediction_type,"prediction_type":x.prediction_type,"module_type":x.module_type,"predicted_value":float(D(x.predicted_value)) if x.predicted_value is not None else None,"predicted_unit":x.predicted_unit,"confidence":confidence,"risk_level":x.risk_level,"status":x.status})
        rows=self._apply_basic_filters(rows,config.filters)
        metrics={"insights":self._metric("Insights",len(items)),"high_risk":self._metric("High Risk",sum(1 for x in items if str(x.risk_level or "").upper() in {"HIGH","CRITICAL"})),"average_confidence":self._metric("Average Confidence",round(sum(confidences)/len(confidences),2) if confidences else 0,"percent"),"active_insights":self._metric("Active Insights",sum(1 for x in items if bool(x.is_active)))}
        return rows,metrics

    # ------------------------------------------------------------
    # Standard accounting / supporting reports
    # ------------------------------------------------------------
    def _statement_rows(self, data: dict, sections: list[tuple[str,str]], totals: list[tuple[str,str]], *, balance=False):
        rows=[]
        for key,label in sections:
            values=data.get(key) or {}
            rows.append({"section":label,"account":"","amount":None,"is_section":True})
            for account,amount in values.items(): rows.append({"section":"","account":account,"amount":money(amount),"is_section":False})
            total_key="total_"+key
            if total_key in data: rows.append({"section":"","account":f"Total {label}","amount":money(data[total_key]),"is_total":True})
        for key,label in totals:
            if key in data: rows.append({"section":"","account":label,"amount":money(data[key]),"is_total":True,"is_grand":key in {"net_profit","total_assets","liabilities_plus_equity"}})
        return rows

    def _standard(self,db,business_id,config,start,end,as_of):
        key=str(config.report_key or "").lower()
        warnings=[]; notes=[]; metrics=[]; rows=[]; columns=[]
        if key=="income-statement":
            data=accounting_reports.income_statement(db,business_id,start,end)
            rows=self._statement_rows(data,[("revenue","Revenue"),("cost_of_sales","Cost of Sales"),("operating_expenses","Operating Expenses"),("other_income","Other Income"),("finance_costs","Finance Costs"),("tax_expense","Tax Expense")],[("gross_profit","Gross Profit"),("operating_profit","Operating Profit"),("net_profit","Net Profit")])
            metrics=[self._metric("Revenue",money(data["total_revenue"]),"money"),self._metric("Gross Profit",money(data["gross_profit"]),"money"),self._metric("Operating Profit",money(data["operating_profit"]),"money"),self._metric("Net Profit",money(data["net_profit"]),"money")]
            cmp=self.comparison_period(start,end,config.comparison)
            if cmp:
                previous=accounting_reports.income_statement(db,business_id,cmp[0],cmp[1])
                prev_rev=D(previous["total_revenue"]); prev_profit=D(previous["net_profit"])
                rev_change=((D(data["total_revenue"])-prev_rev)/prev_rev*100) if prev_rev else ZERO
                profit_change=((D(data["net_profit"])-prev_profit)/abs(prev_profit)*100) if prev_profit else ZERO
                metrics += [self._metric("Revenue Change",round(float(rev_change),2),"percent",f"vs {cmp[0]} – {cmp[1]}"), self._metric("Net Profit Change",round(float(profit_change),2),"percent",f"vs {cmp[0]} – {cmp[1]}")]
            columns=[self._column("account","Account"),self._column("amount","Amount","money")]
        elif key=="balance-sheet":
            data=accounting_reports.balance_sheet(db,business_id,as_of)
            rows=self._statement_rows(data,[("current_assets","Current Assets"),("non_current_assets","Non-current Assets"),("contra_assets","Less: Contra Assets"),("current_liabilities","Current Liabilities"),("non_current_liabilities","Non-current Liabilities"),("equity","Equity")],[("total_assets","Total Assets"),("total_liabilities","Total Liabilities"),("current_period_profit","Current Period Profit"),("total_equity","Total Equity"),("liabilities_plus_equity","Liabilities + Equity")])
            metrics=[self._metric("Total Assets",money(data["total_assets"]),"money"),self._metric("Total Liabilities",money(data["total_liabilities"]),"money"),self._metric("Total Equity",money(data["total_equity"]),"money"),self._metric("Balance Difference",money(data["difference"]),"money", "Balanced" if data["balanced"] else "Review required")]
            if not data["balanced"]: warnings.append(f"Statement of Financial Position is not balanced. Difference: {money(data['difference'])}")
            columns=[self._column("account","Account"),self._column("amount","Amount","money")]
        elif key=="cash-flow":
            data=accounting_reports.cash_flow(db,business_id,start,end)
            for section_key,label in [("operating_activities","Operating Activities"),("investing_activities","Investing Activities"),("financing_activities","Financing Activities")]:
                rows.append({"section":label,"account":"","amount":None,"is_section":True})
                for account,amount in (data.get(section_key) or {}).items(): rows.append({"section":"","account":account,"amount":money(amount)})
            for k,label in [("net_operating_cash_flow","Net Operating Cash Flow"),("net_investing_cash_flow","Net Investing Cash Flow"),("net_financing_cash_flow","Net Financing Cash Flow"),("net_change_in_cash","Net Change in Cash"),("opening_cash_balance","Opening Cash Balance"),("closing_cash_balance","Closing Cash Balance")]: rows.append({"account":label,"amount":money(data[k]),"is_total":True})
            metrics=[self._metric("Operating Cash Flow",money(data["net_operating_cash_flow"]),"money"),self._metric("Investing Cash Flow",money(data["net_investing_cash_flow"]),"money"),self._metric("Financing Cash Flow",money(data["net_financing_cash_flow"]),"money"),self._metric("Closing Cash",money(data["closing_cash_balance"]),"money")]
            cmp=self.comparison_period(start,end,config.comparison)
            if cmp:
                previous=accounting_reports.cash_flow(db,business_id,cmp[0],cmp[1]); prev=D(previous["net_change_in_cash"]); current=D(data["net_change_in_cash"]); change=((current-prev)/abs(prev)*100) if prev else ZERO
                metrics.append(self._metric("Net Cash Change vs Comparison",round(float(change),2),"percent",f"vs {cmp[0]} – {cmp[1]}"))
            if abs(D(data["reconciliation_difference"]))>CENT: warnings.append(f"Cash-flow reconciliation difference: {money(data['reconciliation_difference'])}")
            columns=[self._column("account","Activity"),self._column("amount","Amount","money")]
        elif key=="trial-balance":
            data=accounting_service.trial_balance(db,business_id,as_of)
            rows=[{"account_code":x["account_code"],"account_name":x["account_name"],"debit":money(x["debit"]),"credit":money(x["credit"])} for x in data["lines"]]
            total_debit=data["total_debit"]; total_credit=data["total_credit"]; balanced=data["balanced"]
            metrics=[self._metric("Total Debit",money(total_debit),"money"),self._metric("Total Credit",money(total_credit),"money"),self._metric("Difference",money(D(total_debit)-D(total_credit)),"money"),self._metric("Status","Balanced" if balanced else "Out of Balance","status")]
            if not balanced: warnings.append("Trial Balance debit and credit totals do not match.")
            columns=[self._column("account_code","Code"),self._column("account_name","Account"),self._column("debit","Debit","money"),self._column("credit","Credit","money")]
        elif key in {"general-ledger","account-ledger"}:
            accounts=accounting_service.list_accounts(db,business_id)
            selected=str(config.filters.get("account_code") or "").strip()
            if key=="account-ledger" and not selected: raise HTTPException(400,"account_code is required for Account Ledger")
            targets=[a for a in accounts if not selected or a.account_code==selected]
            for a in targets:
                data=accounting_service.ledger_activity(db,business_id,a.account_code,start,end)
                lines=data["lines"]
                opening=data["opening_balance"]; closing=data["closing_balance"]
                if key=="general-ledger": rows.append({"account_code":a.account_code,"account_name":a.account_name,"date":None,"journal_id":None,"description":"Opening Balance","debit":None,"credit":None,"balance":money(opening),"is_section":True})
                for l in lines:
                    rows.append({"account_code":a.account_code,"account_name":a.account_name,"date":l["date"],"journal_id":l["journal_id"],"description":l.get("description"),"debit":money(l["debit"]),"credit":money(l["credit"]),"balance":money(l["running_balance"])})
                if key=="account-ledger": metrics=[self._metric("Opening Balance",money(opening),"money"),self._metric("Closing Balance",money(closing),"money"),self._metric("Transactions",len(lines))]
            if key=="general-ledger": metrics=[self._metric("Accounts",len(targets)),self._metric("Ledger Lines",sum(1 for r in rows if not r.get("is_section")))]
            columns=[self._column("account_code","Code"),self._column("account_name","Account"),self._column("date","Date","date"),self._column("journal_id","Journal"),self._column("description","Description"),self._column("debit","Debit","money"),self._column("credit","Credit","money"),self._column("balance","Balance","money")]
        elif key=="journal-entries":
            status=str(config.filters.get("status") or "POSTED").upper()
            stmt=select(JournalEntry,JournalLine,GeneralLedger).join(JournalLine,JournalLine.journal_id==JournalEntry.journal_id).join(GeneralLedger,GeneralLedger.account_id==JournalLine.account_id).where(JournalEntry.business_id==business_id,JournalEntry.entry_date>=start,JournalEntry.entry_date<=end)
            if status!="ALL": stmt=stmt.where(JournalEntry.status==status)
            result=db.execute(stmt.order_by(JournalEntry.entry_date,JournalEntry.journal_id,JournalLine.line_id)).all()
            rows=[{"date":j.entry_date,"journal_id":j.journal_id,"reference":j.reference_type,"description":j.description,"status":j.status,"account":f"{a.account_code} {a.account_name}","debit":money(l.debit_amount),"credit":money(l.credit_amount),"auto":j.is_auto_generated} for j,l,a in result]
            metrics=[self._metric("Journal Entries",len({r["journal_id"] for r in rows})),self._metric("Debit",round(sum(float(r["debit"]) for r in rows),2),"money"),self._metric("Credit",round(sum(float(r["credit"]) for r in rows),2),"money")]
            columns=[self._column("date","Date","date"),self._column("journal_id","Journal"),self._column("reference","Reference"),self._column("description","Description"),self._column("account","Account"),self._column("debit","Debit","money"),self._column("credit","Credit","money"),self._column("status","Status","status")]
        elif key in {"accounts-receivable","receivables-aging"}:
            docs=list(db.scalars(select(SalesDocument).where(SalesDocument.business_id==business_id,SalesDocument.document_type=="INVOICE",SalesDocument.document_status!="CANCELLED",SalesDocument.document_date<=as_of,SalesDocument.remaining_amount>0).order_by(SalesDocument.document_date)).all())
            customer_ids={d.customer_id for d in docs if d.customer_id}; customers={c.customer_id:c for c in db.scalars(select(Customer).where(Customer.customer_id.in_(customer_ids))).all()} if customer_ids else {}
            if key=="accounts-receivable":
                for d in docs:
                    snap=d.customer_snapshot or {}; name=snap.get("customer_name") or snap.get("name") or (customers.get(d.customer_id).customer_name if d.customer_id in customers else "Walk-in / Unassigned")
                    rows.append({"customer":name,"invoice":d.document_number or d.document_id,"invoice_date":d.document_date,"due_date":d.due_date,"total":money(d.gross_amount),"paid":money(d.paid_amount),"outstanding":money(d.remaining_amount),"status":d.document_status})
                columns=[self._column("customer","Customer"),self._column("invoice","Invoice"),self._column("invoice_date","Invoice Date","date"),self._column("due_date","Due Date","date"),self._column("total","Total","money"),self._column("paid","Paid","money"),self._column("outstanding","Outstanding","money"),self._column("status","Status","status")]
            else:
                agg=defaultdict(lambda:{"current":ZERO,"1_30":ZERO,"31_60":ZERO,"61_90":ZERO,"90_plus":ZERO,"total":ZERO})
                for d in docs:
                    snap=d.customer_snapshot or {}; name=snap.get("customer_name") or snap.get("name") or (customers.get(d.customer_id).customer_name if d.customer_id in customers else "Walk-in / Unassigned"); due=d.due_date or d.document_date; age=(as_of-due).days; amt=D(d.remaining_amount); a=agg[name];a["total"]+=amt
                    if age<=0:a["current"]+=amt
                    elif age<=30:a["1_30"]+=amt
                    elif age<=60:a["31_60"]+=amt
                    elif age<=90:a["61_90"]+=amt
                    else:a["90_plus"]+=amt
                rows=[{"customer":name,**{k:money(v) for k,v in a.items()}} for name,a in agg.items()]
                columns=[self._column("customer","Customer"),self._column("current","Current","money"),self._column("1_30","1–30 Days","money"),self._column("31_60","31–60 Days","money"),self._column("61_90","61–90 Days","money"),self._column("90_plus","90+ Days","money"),self._column("total","Total","money")]
            total=sum((D(d.remaining_amount) for d in docs),ZERO); overdue=sum((D(d.remaining_amount) for d in docs if (d.due_date or d.document_date)<as_of),ZERO)
            metrics=[self._metric("Total Receivables",money(total),"money"),self._metric("Overdue",money(overdue),"money"),self._metric("Invoices Outstanding",len(docs)),self._metric("Customers Outstanding",len({d.customer_id for d in docs if d.customer_id}))]
        elif key in {"accounts-payable","payables-aging"}:
            accounting_service.ensure_default_chart(db,business_id)
            settings=accounting_service.repo.get_settings(db,business_id); payable_account=db.get(GeneralLedger,settings.accounts_payable_account_id) if settings else None
            payable_balance=accounting_service.account_balance(db,business_id,payable_account,as_of) if payable_account else ZERO
            open_pos=list(db.scalars(select(SupplierPurchaseOrder).where(SupplierPurchaseOrder.business_id==business_id,SupplierPurchaseOrder.order_date<=as_of,~SupplierPurchaseOrder.status.in_(["CANCELLED","COMPLETED","RECEIVED","CLOSED"]))).all())
            supplier_ids={x.supplier_id for x in open_pos}; suppliers={s.supplier_id:s for s in db.scalars(select(Supplier).where(Supplier.supplier_id.in_(supplier_ids))).all()} if supplier_ids else {}
            if key=="accounts-payable":
                rows=[{"item":"Accounts Payable Ledger Balance","supplier":"—","reference":payable_account.account_code if payable_account else "—","date":as_of,"amount":money(payable_balance),"classification":"Posted ledger liability"}]
                for p in open_pos: rows.append({"item":"Open Supplier Purchase Commitment","supplier":suppliers.get(p.supplier_id).supplier_name if p.supplier_id in suppliers else f"Supplier {p.supplier_id}","reference":f"PO-{p.purchase_order_id}","date":p.order_date,"amount":money(p.total_amount),"classification":"Open purchase commitment"})
                columns=[self._column("item","Item"),self._column("supplier","Supplier"),self._column("reference","Reference"),self._column("date","Date","date"),self._column("amount","Amount","money"),self._column("classification","Accounting Classification")]
            else:
                agg=defaultdict(lambda:{"current":ZERO,"1_30":ZERO,"31_60":ZERO,"61_90":ZERO,"90_plus":ZERO,"total":ZERO})
                for p in open_pos:
                    name=suppliers.get(p.supplier_id).supplier_name if p.supplier_id in suppliers else f"Supplier {p.supplier_id}"; base=p.expected_delivery_date or p.order_date; age=(as_of-base).days; amt=D(p.total_amount); a=agg[name];a["total"]+=amt
                    if age<=0:a["current"]+=amt
                    elif age<=30:a["1_30"]+=amt
                    elif age<=60:a["31_60"]+=amt
                    elif age<=90:a["61_90"]+=amt
                    else:a["90_plus"]+=amt
                rows=[{"supplier":name,**{k:money(v) for k,v in a.items()}} for name,a in agg.items()]
                columns=[self._column("supplier","Supplier"),self._column("current","Current","money"),self._column("1_30","1–30 Days","money"),self._column("31_60","31–60 Days","money"),self._column("61_90","61–90 Days","money"),self._column("90_plus","90+ Days","money"),self._column("total","Open Commitments","money")]
                warnings.append("Supplier invoice due-date/payment linkage is not present in the current purchase-order schema. Aging below is based on open supplier purchase commitments and must not be treated as a formal supplier subledger aging schedule.")
            commitments=sum((D(p.total_amount) for p in open_pos),ZERO); metrics=[self._metric("Accounts Payable Ledger",money(payable_balance),"money"),self._metric("Open Purchase Commitments",money(commitments),"money"),self._metric("Open POs",len(open_pos))]
        elif key in {"revenue","expense-analysis"}:
            movement=accounting_reports._period_movement(db,business_id,start,end)
            want_type="REVENUE" if key=="revenue" else "EXPENSE"
            rows=[]; total=ZERO
            for item in movement.values():
                account=item["account"]; amount=D(item["amount"])
                if str(account.account_type).upper()!=want_type: continue
                rows.append({"account_code":account.account_code,"account_name":account.account_name,"amount":money(amount)})
                total+=amount
            rows.sort(key=lambda r:r["account_code"])
            label="Revenue" if key=="revenue" else "Accounting Expenses"
            columns=[self._column("account_code","Code"),self._column("account_name","Account"),self._column("amount","Amount","money")]
            metrics=[self._metric(f"Total {label}",money(total),"money"),self._metric("Accounts",len(rows))]
        elif key=="asset-register":
            items=list(db.scalars(select(Asset).where(Asset.business_id==business_id,Asset.purchase_date<=as_of).order_by(Asset.asset_name)).all())
            rows=[];cost=ZERO;value=ZERO
            for x in items:
                dep=max(D(x.purchase_cost)-D(x.current_value),ZERO);rows.append({"asset_name":x.asset_name,"category":x.category,"purchase_date":x.purchase_date,"purchase_cost":money(x.purchase_cost),"current_value":money(x.current_value),"depreciation":money(dep),"status":x.status,"disposed_date":x.disposed_date});cost+=D(x.purchase_cost);value+=D(x.current_value)
            columns=[self._column("asset_name","Asset"),self._column("category","Category"),self._column("purchase_date","Purchase Date","date"),self._column("purchase_cost","Cost","money"),self._column("depreciation","Value Reduced","money"),self._column("current_value","Current / Book Value","money"),self._column("status","Status","status")]
            metrics=[self._metric("Asset Cost",money(cost),"money"),self._metric("Current Value",money(value),"money"),self._metric("Value Reduced",money(max(cost-value,ZERO)),"money"),self._metric("Assets",len(items))]
            if as_of != date.today(): warnings.append("Asset current/book value is the latest recorded value. The current schema does not retain a full historical depreciation balance for every past as-at date.")
        elif key in {"tax-summary","payroll-summary"}:
            domain={"tax-summary":"tax","payroll-summary":"payroll"}[key]
            clone=config.model_copy(update={"domain":domain,"report_key":None})
            return self._operational(db,business_id,clone,start,end,as_of)
        elif key=="loan-liability":
            loans=list(db.scalars(select(Loan).where(Loan.business_id==business_id,Loan.start_date<=as_of).order_by(Loan.start_date)).all())
            rows=[{"loan":x.loan_name,"lender":x.lender,"start_date":x.start_date,"principal":money(x.principal_amount),"outstanding":money(x.outstanding_principal),"interest_rate":float(D(x.interest_rate)) if x.interest_rate is not None else None,"status":x.status} for x in loans]
            columns=[self._column("loan","Loan"),self._column("lender","Lender"),self._column("start_date","Start Date","date"),self._column("principal","Principal","money"),self._column("outstanding","Outstanding","money"),self._column("interest_rate","Interest Rate","percent"),self._column("status","Status","status")]
            total=sum((D(x.outstanding_principal) for x in loans),ZERO); metrics=[self._metric("Outstanding Loans",money(total),"money"),self._metric("Active Loans",sum(1 for x in loans if str(x.status).upper()=="ACTIVE"))]
            if as_of != date.today(): warnings.append("Loan outstanding principal is the latest recorded balance; the loan table does not store a full historical principal balance for arbitrary prior as-at dates.")
        elif key=="equity":
            data=accounting_reports.balance_sheet(db,business_id,as_of); rows=[]
            for account,amount in (data.get("equity") or {}).items(): rows.append({"item":account,"amount":money(amount)})
            rows.append({"item":"Current Period Profit","amount":money(data["current_period_profit"]),"is_total":True}); rows.append({"item":"Total Equity","amount":money(data["total_equity"]),"is_total":True,"is_grand":True})
            columns=[self._column("item","Equity Component"),self._column("amount","Amount","money")]; metrics=[self._metric("Total Equity",money(data["total_equity"]),"money"),self._metric("Current Period Profit",money(data["current_period_profit"]),"money")]
        else:
            raise HTTPException(400,f"Unsupported standard report: {key}")
        return rows, {m["key"]:m for m in metrics}, columns, warnings, notes

    def _operational(self,db,business_id,config,start,end,as_of):
        handlers={"sales":self._sales,"inventory":self._inventory,"customers":self._customers,"suppliers":self._suppliers,"expenses":self._expenses,"finance":self._finance,"payroll":self._payroll,"assets":self._assets,"tax":self._tax,"ai":self._ai}
        if config.domain not in handlers: raise HTTPException(400,f"Unsupported report domain: {config.domain}")
        rows,metrics=handlers[config.domain](db,business_id,config,start,end)
        defaults={
            "sales":["document_number","document_date","customer_name","status","sales_revenue","gross_profit","outstanding"],
            "inventory":["name","inventory_type","current_stock","stock_value","dynamic_reorder_level","recommended_order_quantity","movement_class"],
            "customers":["customer_name","status","invoice_count","total_spent","outstanding","last_purchase"],
            "suppliers":["supplier_name","category","purchase_orders","purchases","open_orders","average_delivery_days"],
            "expenses":["expense_date","expense_type","description","amount","status"],
            "finance":["transaction_date","transaction_type","method","purpose","amount","status"],
            "payroll":["employee","period_start","period_end","basic_pay","overtime_pay","allowances","deductions","net_pay","status"],
            "assets":["asset_name","category","purchase_date","purchase_cost","current_value","depreciation","status"],
            "tax":["period_start","period_end","amount_due","amount_paid","outstanding","due_date","status"],
            "ai":["prediction_date","title","prediction_type","module_type","predicted_value","confidence","risk_level","status"],
        }
        columns=self._selected_columns(config.domain,config,defaults[config.domain])
        return rows,metrics,columns,[],[]

    def build(self,db:Session,*,business_id:int,business_user_id:int,config:ReportConfiguration):
        start,end,as_of=self.normalize_period(config)
        meta=self.business_meta(db,business_id,business_user_id)
        warnings=[];notes=[]
        if config.report_key:
            rows,metrics_map,columns,warnings,notes=self._standard(db,business_id,config,start,end,as_of)
            standard=dict((x[0],x) for x in STANDARD_REPORTS).get(config.report_key)
            title=config.title or (standard[1] if standard else config.report_key.replace("-"," ").title())
            domain=standard[2] if standard else "accounting"
        else:
            rows,metrics_map,columns,warnings,notes=self._operational(db,business_id,config,start,end,as_of)
            title=config.title or f"{DOMAINS[config.domain]['label']} Report"
            domain=config.domain
        metric_order=config.metrics or list(metrics_map.keys())
        summary=[metrics_map[k] for k in metric_order if k in metrics_map]
        if config.detail_level == "SUMMARY":
            if config.report_key in {"income-statement","balance-sheet","cash-flow"}:
                rows=[r for r in rows if r.get("is_section") or r.get("is_total")]
            else:
                rows=[]
        rows=rows[:config.max_rows]
        group_summary=self._group_summary(rows,columns,config.group_by)
        charts=self._chart_from_rows(rows,config) if config.appearance.show_charts else []
        if config.report_key in {"balance-sheet","trial-balance","accounts-receivable","receivables-aging","accounts-payable","payables-aging","asset-register","loan-liability","equity"}:
            period_label=f"As at {as_of.isoformat()}"
        elif not config.report_key and config.domain=="inventory":
            period_label=f"Current inventory snapshot as at {as_of.isoformat()}"
        else:
            period_label=f"{start.isoformat()} – {end.isoformat()}"
        return {
            "title":title,"domain":domain,"report_key":config.report_key or f"custom-{config.domain}","period":{"start_date":start,"end_date":end,"as_of_date":as_of,"label":period_label,"comparison":config.comparison},
            "business":meta,"generated_at":datetime.now().astimezone(),"summary":summary,"group_summary":group_summary,"columns":columns,"rows":rows,"charts":charts,
            "warnings":warnings,"notes":notes,"appearance":config.appearance.model_dump(),"row_count":len(rows),"configuration":config.model_dump(mode="json"),
        }


engine=ReportEngine()
