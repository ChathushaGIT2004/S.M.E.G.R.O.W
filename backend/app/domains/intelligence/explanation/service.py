from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.customer import Customer, CustomerInteraction
from app.models.expense import Expense
from app.models.financial_transaction import FinancialTransaction
from app.models.inventory import Inventory
from app.models.accounting import JournalEntry
from app.models.purchase_order import SupplierPurchaseOrder
from app.models.sales_document import SalesDocument
from app.models.supplier import Supplier
from app.domains.intelligence.analytics.service import service as analytics_service
from app.domains.intelligence.automation.repository import repository as ai_automation_repository

from .provider import provider
from .schema import AIExplanationRead, InsightMetric, InsightTable, InsightVisualization


VALID_SALE_STATUSES = {"ISSUED", "PARTIALLY_PAID", "PAID"}


def _num(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _pct_change(current: float, previous: float) -> float | None:
    if previous == 0:
        return None if current == 0 else 100.0
    return ((current - previous) / abs(previous)) * 100.0


def _round(value: Any, digits: int = 2) -> float:
    return round(_num(value), digits)


def _data(response: Any) -> Any:
    return getattr(response, "data", response)


def _dump(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if hasattr(value, "model_dump"):
        return jsonable_encoder(value.model_dump())
    if isinstance(value, dict):
        return jsonable_encoder(value)
    return jsonable_encoder(value)


class AIExplanationService:
    """Read-only explanatory facade over existing Analytics + ML services.

    This service never calls business CRUD create/update/delete methods and never commits.
    ML calls are inference-only. All database access performed here is SELECT-only.
    """

    def __init__(self) -> None:
        pass

    def status(self) -> dict[str, Any]:
        return {
            "read_only": True,
            "chat_enabled": False,
            "supported_domains": [
                "business",
                "sales",
                "inventory",
                "suppliers",
                "expenses",
                "finance",
                "accounting",
                "customers",
            ],
            "explanation_provider": provider.status(),
            "ml_source": "LATEST_SAVED_AI_INSIGHTS",
        }

    def explain(
        self,
        db: Session,
        *,
        business_id: int,
        domain: str,
        language: str = "en",
    ) -> AIExplanationRead:
        key = domain.strip().lower()
        builders = {
            "business": self._business,
            "sales": self._sales,
            "inventory": self._inventory,
            "suppliers": self._suppliers,
            "expenses": self._expenses,
            "finance": self._finance,
            "accounting": self._accounting,
            "customers": self._customers,
        }
        if key not in builders:
            raise ValueError(f"Unsupported explanation domain: {domain}")

        result = builders[key](db, business_id)
        message, provider_name = provider.explain(
            domain=key,
            context=result["raw_context"],
            fallback_text=result.pop("fallback_text"),
            language=language,
        )
        result["explanation"] = message
        result["provider"] = provider_name
        return AIExplanationRead(**result)

    def _saved_result(
        self,
        db: Session,
        *,
        business_id: int,
        prediction_type: str,
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        insight = ai_automation_repository.latest_insight(
            db,
            business_id=business_id,
            prediction_type=prediction_type,
        )
        if insight is None:
            return None, None
        return (
            insight.prediction_result or {},
            {
                "prediction_id": insight.prediction_id,
                "prediction_type": insight.prediction_type,
                "status": insight.status,
                "generated_at": insight.generated_at,
                "confidence_score": float(insight.confidence_score) if insight.confidence_score is not None else None,
                "risk_level": insight.risk_level,
                "model_name": insight.model_name,
                "model_version": insight.model_version,
            },
        )

    def _period_dashboards(self, db: Session, business_id: int) -> tuple[dict[str, Any], dict[str, Any]]:
        end = date.today()
        current_start = end - timedelta(days=29)
        previous_end = current_start - timedelta(days=1)
        previous_start = previous_end - timedelta(days=29)
        current = _dump(_data(analytics_service.dashboard(
            db, business_id=business_id, from_date=current_start, to_date=end
        )))
        previous = _dump(_data(analytics_service.dashboard(
            db, business_id=business_id, from_date=previous_start, to_date=previous_end
        )))
        return current, previous

    def _business(self, db: Session, business_id: int) -> dict[str, Any]:
        current, previous = self._period_dashboards(db, business_id)
        revenue = _num(current.get("revenue"))
        profit = _num(current.get("gross_profit"))
        growth = _pct_change(revenue, _num(previous.get("revenue")))
        profit_growth = _pct_change(profit, _num(previous.get("gross_profit")))
        perf, perf_meta = self._saved_result(db, business_id=business_id, prediction_type="BUSINESS_SCORE")

        severity = "HIGH" if _num(current.get("low_stock_count")) >= 5 else "MEDIUM" if _num(current.get("low_stock_count")) else "INFO"
        recommendations = []
        if growth is not None and growth < -5:
            recommendations.append("Review the products and customer segments contributing most to the sales decline.")
        if _num(current.get("low_stock_count")) > 0:
            recommendations.append("Review low-stock products before they affect future sales.")
        if _num(current.get("receivables")) > revenue * 0.2 and revenue > 0:
            recommendations.append("Follow up outstanding customer balances because receivables are high relative to recent sales.")
        if not recommendations:
            recommendations.append("Continue monitoring sales, stock and cash-related indicators together rather than in isolation.")

        raw = {
            "period": "last_30_days",
            "analytics": current,
            "previous_30_days": previous,
            "revenue_change_percent": growth,
            "gross_profit_change_percent": profit_growth,
            "ml_business_performance": perf,
            "saved_business_score": perf_meta,
        }
        fallback = (
            f"During the last 30 days the business recorded Rs. {revenue:,.2f} in revenue and "
            f"Rs. {profit:,.2f} in gross profit. "
            + (f"Revenue changed by {growth:+.1f}% compared with the previous 30 days. " if growth is not None else "")
            + f"There are {int(_num(current.get('low_stock_count')))} low-stock items and Rs. {_num(current.get('receivables')):,.2f} in outstanding customer balances. "
            "These figures should be reviewed together because sales growth can still create pressure if stock is insufficient or customer payments remain outstanding."
        )
        return {
            "domain": "BUSINESS",
            "title": "Business Performance Explanation",
            "severity": severity,
            "metrics": [
                InsightMetric(label="30-Day Revenue", value=_round(revenue), unit="LKR"),
                InsightMetric(label="30-Day Gross Profit", value=_round(profit), unit="LKR"),
                InsightMetric(label="Revenue Change", value=None if growth is None else round(growth, 1), unit="%"),
                InsightMetric(label="Receivables", value=_round(current.get("receivables")), unit="LKR"),
                InsightMetric(label="Low Stock Items", value=int(_num(current.get("low_stock_count")))),
            ],
            "recommendations": recommendations,
            "tables": [],
            "visualizations": [],
            "models_used": ["M12"] if perf else [],
            "sources_used": ["AnalyticsService", "PostgreSQL"] + (["Saved Business Performance Insight"] if perf else []),
            "raw_context": raw,
            "fallback_text": fallback,
        }

    def _sales(self, db: Session, business_id: int) -> dict[str, Any]:
        current, previous = self._period_dashboards(db, business_id)
        revenue = _num(current.get("revenue"))
        growth = _pct_change(revenue, _num(previous.get("revenue")))
        trend_resp = analytics_service.trend(db, business_id=business_id, group_by="week")
        trend = _dump(_data(trend_resp)).get("items", [])[-8:]
        top_resp = analytics_service.top_products(db, business_id=business_id, sort_by="revenue", limit=5)
        top = _dump(_data(top_resp)).get("items", [])
        forecast, forecast_meta = self._saved_result(db, business_id=business_id, prediction_type="SALES_FORECAST")
        final = (forecast or {}).get("final_forecast") or {}
        forecast_value = _num(final.get("total_forecast")) if final.get("available") else None
        confidence = _num(final.get("confidence")) if final.get("available") else None
        models = [str(x) for x in final.get("models_used", [])]

        severity = "MEDIUM" if growth is not None and growth < -5 else "INFO"
        recommendations = []
        if growth is not None and growth < 0:
            recommendations.append("Review the strongest and weakest products before changing prices or purchasing decisions.")
        elif growth is not None and growth > 5:
            recommendations.append("Check inventory availability for top-selling products so growth is not limited by stockouts.")
        if forecast_value is not None:
            recommendations.append("Treat the 30-day forecast as decision support and compare it with actual sales as new data arrives.")

        raw = {
            "analytics_last_30_days": current,
            "analytics_previous_30_days": previous,
            "revenue_change_percent": growth,
            "weekly_trend": trend,
            "top_products": top,
            "sales_forecast": forecast,
            "saved_sales_forecast": forecast_meta,
        }
        fallback = (
            f"Sales revenue for the last 30 days is Rs. {revenue:,.2f}. "
            + (f"This is {abs(growth):.1f}% {'higher' if growth >= 0 else 'lower'} than the previous 30 days. " if growth is not None else "")
            + (f"The current 30-day ML forecast is approximately Rs. {forecast_value:,.2f} with {confidence*100:.0f}% model confidence. " if forecast_value is not None and confidence is not None else "The sales forecast is currently unavailable, so the explanation is based on historical analytics only. ")
            + "Use the trend together with top-product performance before making inventory or pricing decisions."
        )
        return {
            "domain": "SALES",
            "title": "Sales Performance Explanation",
            "severity": severity,
            "metrics": [
                InsightMetric(label="30-Day Revenue", value=_round(revenue), unit="LKR"),
                InsightMetric(label="Revenue Change", value=None if growth is None else round(growth, 1), unit="%"),
                InsightMetric(label="Invoices", value=int(_num(current.get("invoice_count")))),
                InsightMetric(label="Average Order", value=_round(current.get("average_order_value")), unit="LKR"),
                InsightMetric(label="30-Day Forecast", value=None if forecast_value is None else round(forecast_value, 2), unit="LKR", note="ML prediction"),
            ],
            "recommendations": recommendations,
            "tables": [InsightTable(
                title="Top Products",
                columns=["Product", "Revenue", "Gross Profit"],
                rows=[[x.get("product_name"), _round(x.get("revenue")), _round(x.get("gross_profit"))] for x in top],
            )] if top else [],
            "visualizations": [InsightVisualization(
                type="line",
                title="Weekly Sales Trend",
                labels=[str(x.get("period")) for x in trend],
                values=[_round(x.get("revenue")) for x in trend],
            )] if trend else [],
            "models_used": models,
            "sources_used": ["AnalyticsService", "PostgreSQL"] + (["Saved Sales Forecast"] if forecast else []),
            "raw_context": raw,
            "fallback_text": fallback,
        }

    def _inventory(self, db: Session, business_id: int) -> dict[str, Any]:
        analytics = _dump(_data(analytics_service.inventory(db, business_id=business_id)))
        items = analytics.get("items", [])
        movement, movement_meta = self._saved_result(db, business_id=business_id, prediction_type="INVENTORY_MOVEMENT")
        reorder, reorder_meta = self._saved_result(db, business_id=business_id, prediction_type="DYNAMIC_REORDER")
        movement_items = (movement or {}).get("items") or (movement or {}).get("products") or []
        reorder_items = (reorder or {}).get("items") or (reorder or {}).get("recommendations") or []
        classes = Counter(str(x.get("movement_class") or x.get("classification") or "UNKNOWN") for x in movement_items)
        low_stock = sum(1 for x in items if _num(x.get("current_stock")) <= _num(x.get("reorder_level")))
        reorder_now = [x for x in reorder_items if str(x.get("status", "")).upper() in {"REORDER_NOW", "REORDER", "LOW_STOCK"} or _num(x.get("recommended_order_quantity")) > 0]
        dead = classes.get("DEAD_STOCK", 0) + classes.get("DEAD", 0)
        slow = classes.get("SLOW_MOVING", 0) + classes.get("SLOW", 0)
        severity = "HIGH" if low_stock >= 5 or dead >= 3 else "MEDIUM" if low_stock or dead or slow else "INFO"
        recommendations = []
        if reorder_now:
            recommendations.append(f"Review the {len(reorder_now)} products currently identified for replenishment before placing purchase orders.")
        if slow or dead:
            recommendations.append("Avoid increasing slow or dead stock until demand improves or existing units are cleared.")
        if not recommendations:
            recommendations.append("Inventory is broadly stable; continue comparing stock levels with demand and supplier lead time.")

        raw = {"analytics_inventory": analytics, "movement_model": movement, "movement_saved": movement_meta, "dynamic_reorder_model": reorder, "reorder_saved": reorder_meta}
        fallback = (
            f"The business currently has {len(items)} active inventory items and {low_stock} are at or below their fixed reorder levels. "
            + (f"M18 currently identifies {slow} slow-moving and {dead} dead-stock items. " if movement_items else "Movement-model output is not currently available. ")
            + (f"M17 has {len(reorder_now)} items with a positive or immediate reorder recommendation. " if reorder_items else "Dynamic reorder recommendations are not currently available. ")
            + "The safest ordering decisions come from combining current stock, recent demand, supplier lead time and movement class rather than relying on a fixed reorder level alone."
        )
        movement_table = [[
            x.get("product_name") or x.get("name") or x.get("inventory_id"),
            x.get("movement_class") or x.get("classification"),
            x.get("days_since_last_sale"),
            x.get("stock_cover_days"),
        ] for x in movement_items[:10]]
        return {
            "domain": "INVENTORY",
            "title": "Inventory Intelligence Explanation",
            "severity": severity,
            "metrics": [
                InsightMetric(label="Inventory Items", value=len(items)),
                InsightMetric(label="Low Stock", value=low_stock),
                InsightMetric(label="Slow Moving", value=slow),
                InsightMetric(label="Dead Stock", value=dead),
                InsightMetric(label="Reorder Candidates", value=len(reorder_now)),
            ],
            "recommendations": recommendations,
            "tables": [InsightTable(title="Movement Review", columns=["Product", "Class", "Days Since Sale", "Stock Cover"], rows=movement_table)] if movement_table else [],
            "visualizations": [InsightVisualization(
                type="bar",
                title="Inventory Movement Classes",
                labels=list(classes.keys()),
                values=[float(v) for v in classes.values()],
            )] if classes else [],
            "models_used": [x for x, ok in [("M18", bool(movement)), ("M17", bool(reorder))] if ok],
            "sources_used": ["AnalyticsService", "PostgreSQL"] + (["Saved M18 Inventory Movement"] if movement else []) + (["Saved M17 Dynamic Reorder"] if reorder else []),
            "raw_context": raw,
            "fallback_text": fallback,
        }

    def _suppliers(self, db: Session, business_id: int) -> dict[str, Any]:
        suppliers = list(db.scalars(select(Supplier).where(Supplier.business_id == business_id, Supplier.status == "ACTIVE")).all())
        pos = list(db.scalars(select(SupplierPurchaseOrder).where(SupplierPurchaseOrder.business_id == business_id)).all())
        completed = [x for x in pos if x.actual_delivery_date and x.order_date]
        lead_days = [(x.actual_delivery_date - x.order_date).days for x in completed]
        avg_lead = sum(lead_days) / len(lead_days) if lead_days else None
        late = [x for x in completed if x.expected_delivery_date and x.actual_delivery_date > x.expected_delivery_date]
        prediction, prediction_meta = self._saved_result(db, business_id=business_id, prediction_type="SUPPLIER_LEAD_TIME")
        predicted = (prediction or {}).get("suppliers") or (prediction or {}).get("items") or []
        severity = "MEDIUM" if completed and len(late) / len(completed) >= 0.25 else "INFO"
        recommendations = []
        if not completed:
            recommendations.append("Record actual delivery dates when purchase orders arrive so supplier lead-time prediction can improve.")
        elif late:
            recommendations.append("Review suppliers with repeated late deliveries before using them for time-sensitive stock replenishment.")
        else:
            recommendations.append("Continue recording expected and actual delivery dates to maintain reliable lead-time estimates.")

        raw = {
            "active_supplier_count": len(suppliers),
            "purchase_order_count": len(pos),
            "completed_purchase_orders": len(completed),
            "average_historical_lead_days": avg_lead,
            "late_completed_orders": len(late),
            "lead_time_prediction": prediction,
            "saved_lead_time": prediction_meta,
        }
        fallback = (
            f"There are {len(suppliers)} active suppliers and {len(completed)} completed purchase orders with usable delivery history. "
            + (f"The historical average lead time is {avg_lead:.1f} days, and {len(late)} completed orders arrived after their expected dates. " if avg_lead is not None else "There is not enough completed purchase-order history yet to calculate a reliable historical lead time. ")
            + "Lead time matters because slower or less predictable suppliers require earlier reorder decisions to reduce stockout risk."
        )
        rows = [[
            x.get("supplier_name") or x.get("supplier_id"),
            x.get("predicted_lead_time_days"),
            x.get("lead_time_uncertainty_days"),
            round(_num(x.get("confidence")) * 100, 1),
        ] for x in predicted[:10]]
        return {
            "domain": "SUPPLIERS",
            "title": "Supplier Performance Explanation",
            "severity": severity,
            "metrics": [
                InsightMetric(label="Active Suppliers", value=len(suppliers)),
                InsightMetric(label="Completed POs", value=len(completed)),
                InsightMetric(label="Average Lead Time", value=None if avg_lead is None else round(avg_lead, 1), unit="days"),
                InsightMetric(label="Late Completed POs", value=len(late)),
            ],
            "recommendations": recommendations,
            "tables": [InsightTable(title="Predicted Supplier Lead Times", columns=["Supplier", "Predicted Days", "Uncertainty", "Confidence %"], rows=rows)] if rows else [],
            "visualizations": [],
            "models_used": ["M16"] if prediction else [],
            "sources_used": ["PostgreSQL Purchase Orders"] + (["Saved M16 Supplier Lead-Time"] if prediction else []),
            "raw_context": raw,
            "fallback_text": fallback,
        }

    def _expenses(self, db: Session, business_id: int) -> dict[str, Any]:
        today = date.today()
        current_start = today - timedelta(days=29)
        previous_end = current_start - timedelta(days=1)
        previous_start = previous_end - timedelta(days=29)
        rows = list(db.scalars(select(Expense).where(Expense.business_id == business_id)).all())
        valid = [x for x in rows if str(x.status).upper() in {"APPROVED", "PAID"}]
        current = [x for x in valid if current_start <= x.expense_date <= today]
        previous = [x for x in valid if previous_start <= x.expense_date <= previous_end]
        total = sum((_num(x.expense_amount) for x in current), 0.0)
        prev_total = sum((_num(x.expense_amount) for x in previous), 0.0)
        change = _pct_change(total, prev_total)
        by_type = Counter()
        for x in current:
            by_type[str(x.expense_type or "UNSPECIFIED")] += _num(x.expense_amount)
        top_type, top_value = by_type.most_common(1)[0] if by_type else (None, 0.0)
        severity = "MEDIUM" if change is not None and change > 20 else "INFO"
        recommendations = []
        if change is not None and change > 10:
            recommendations.append("Review the categories responsible for the increase before reducing essential operating costs.")
        if top_type:
            recommendations.append(f"Start the review with {top_type.replace('_', ' ').title()}, the largest expense category in this 30-day period.")
        if not recommendations:
            recommendations.append("Continue comparing expense categories month to month so unusual increases are visible early.")

        raw = {
            "current_30_day_total": total,
            "previous_30_day_total": prev_total,
            "change_percent": change,
            "category_totals": dict(by_type),
            "current_expense_count": len(current),
        }
        fallback = (
            f"Approved and paid expenses total Rs. {total:,.2f} for the last 30 days. "
            + (f"This is {abs(change):.1f}% {'higher' if change >= 0 else 'lower'} than the previous 30-day period. " if change is not None else "")
            + (f"The largest category is {top_type.replace('_', ' ').title()} at Rs. {top_value:,.2f}. " if top_type else "No approved or paid expense category dominates the current period. ")
            + "Expense changes should be compared with sales and cash availability before deciding whether costs are too high."
        )
        return {
            "domain": "EXPENSES",
            "title": "Expense Explanation",
            "severity": severity,
            "metrics": [
                InsightMetric(label="30-Day Expenses", value=round(total, 2), unit="LKR"),
                InsightMetric(label="Expense Change", value=None if change is None else round(change, 1), unit="%"),
                InsightMetric(label="Transactions", value=len(current)),
                InsightMetric(label="Largest Category", value=top_type.replace("_", " ").title() if top_type else "—"),
            ],
            "recommendations": recommendations,
            "tables": [InsightTable(
                title="Expense Categories",
                columns=["Category", "Amount"],
                rows=[[k.replace("_", " ").title(), round(v, 2)] for k, v in by_type.most_common(10)],
            )] if by_type else [],
            "visualizations": [InsightVisualization(
                type="bar",
                title="Expense Distribution",
                labels=[k.replace("_", " ").title() for k, _ in by_type.most_common(8)],
                values=[round(v, 2) for _, v in by_type.most_common(8)],
            )] if by_type else [],
            "models_used": [],
            "sources_used": ["PostgreSQL Expenses"],
            "raw_context": raw,
            "fallback_text": fallback,
        }

    def _finance(self, db: Session, business_id: int) -> dict[str, Any]:
        current, _ = self._period_dashboards(db, business_id)
        anomalies, anomalies_meta = self._saved_result(db, business_id=business_id, prediction_type="FINANCIAL_ANOMALY")
        anomaly_items = (anomalies or {}).get("anomalies") or (anomalies or {}).get("items") or []
        high = sum(1 for x in anomaly_items if str(x.get("risk_level", "")).upper() == "HIGH")
        transactions = list(db.scalars(select(FinancialTransaction).where(FinancialTransaction.business_id == business_id)).all())
        completed = [x for x in transactions if str(x.status).upper() == "COMPLETED"]
        severity = "HIGH" if high else "MEDIUM" if anomaly_items else "INFO"
        recommendations = []
        if anomaly_items:
            recommendations.append("Review unusual financial transactions against invoices, expenses or supplier records; unusual does not automatically mean fraudulent.")
        if _num(current.get("receivables")) > 0:
            recommendations.append("Monitor outstanding receivables because recorded sales do not become available cash until customers pay.")
        if not recommendations:
            recommendations.append("Continue monitoring sales, expenses, receivables and financial transactions together to understand cash pressure.")

        raw = {
            "analytics_last_30_days": current,
            "completed_financial_transactions": len(completed),
            "financial_anomaly_model": anomalies,
            "saved_financial_anomaly": anomalies_meta,
        }
        fallback = (
            f"Recent analytics show Rs. {_num(current.get('revenue')):,.2f} in 30-day revenue, Rs. {_num(current.get('expenses')):,.2f} in approved or paid expenses, and Rs. {_num(current.get('receivables')):,.2f} still outstanding from customers. "
            + (f"M15 identified {len(anomaly_items)} unusual financial transaction patterns, including {high} marked high risk for review. " if anomalies else "Financial anomaly analysis is currently unavailable. ")
            + "An unusual transaction is not proof of fraud; it is a signal to compare the transaction with the underlying business record."
        )
        rows = [[
            x.get("transaction_id") or x.get("reference_id"),
            x.get("amount") or x.get("transaction_amount"),
            x.get("risk_level"),
            "; ".join(x.get("reasons", [])) if isinstance(x.get("reasons"), list) else x.get("reason"),
        ] for x in anomaly_items[:10]]
        return {
            "domain": "FINANCE",
            "title": "Financial Activity Explanation",
            "severity": severity,
            "metrics": [
                InsightMetric(label="30-Day Revenue", value=_round(current.get("revenue")), unit="LKR"),
                InsightMetric(label="30-Day Expenses", value=_round(current.get("expenses")), unit="LKR"),
                InsightMetric(label="Receivables", value=_round(current.get("receivables")), unit="LKR"),
                InsightMetric(label="Outstanding Loans", value=_round(current.get("outstanding_loan_balance")), unit="LKR"),
                InsightMetric(label="Unusual Transactions", value=len(anomaly_items)),
            ],
            "recommendations": recommendations,
            "tables": [InsightTable(title="Transactions to Review", columns=["Reference", "Amount", "Risk", "Reason"], rows=rows)] if rows else [],
            "visualizations": [],
            "models_used": ["M15"] if anomalies else [],
            "sources_used": ["AnalyticsService", "PostgreSQL Financial Transactions"] + (["Saved M15 Financial Anomaly"] if anomalies else []),
            "raw_context": raw,
            "fallback_text": fallback,
        }

    def _accounting(self, db: Session, business_id: int) -> dict[str, Any]:
        journals = list(db.scalars(select(JournalEntry).where(JournalEntry.business_id == business_id)).all())
        status_counts = Counter(str(x.status or "UNKNOWN").upper() for x in journals)
        pending = [x for x in journals if str(x.confirmation_status or "").upper() == "PENDING_CONFIRMATION"]
        auto = [x for x in journals if bool(x.is_auto_generated)]
        total_amount = sum((_num(x.amount) for x in journals), 0.0)
        severity = "MEDIUM" if pending else "INFO"
        recommendations = []
        if pending:
            recommendations.append(f"Review the {len(pending)} automatically generated journal entries waiting for confirmation.")
        recommendations.append("Use journal entries as the audit trail that connects operational transactions to financial statements.")
        raw = {
            "journal_count": len(journals),
            "automatic_journal_count": len(auto),
            "pending_confirmation_count": len(pending),
            "journal_status_counts": dict(status_counts),
            "journal_amount_total": total_amount,
        }
        fallback = (
            f"The accounting module currently contains {len(journals)} journal entries, of which {len(auto)} were generated automatically and {len(pending)} are waiting for confirmation. "
            "A journal is the detailed accounting record of each transaction using debit and credit entries. It is important because the ledger and financial statements depend on these entries being complete and correctly classified."
        )
        return {
            "domain": "ACCOUNTING",
            "title": "Accounting Explanation",
            "severity": severity,
            "metrics": [
                InsightMetric(label="Journal Entries", value=len(journals)),
                InsightMetric(label="Auto Generated", value=len(auto)),
                InsightMetric(label="Pending Confirmation", value=len(pending)),
                InsightMetric(label="Recorded Journal Amount", value=round(total_amount, 2), unit="LKR"),
            ],
            "recommendations": recommendations,
            "tables": [],
            "visualizations": [InsightVisualization(
                type="bar",
                title="Journal Status",
                labels=list(status_counts.keys()),
                values=[float(v) for v in status_counts.values()],
            )] if status_counts else [],
            "models_used": [],
            "sources_used": ["PostgreSQL Journal Entries"],
            "raw_context": raw,
            "fallback_text": fallback,
        }

    def _customers(self, db: Session, business_id: int) -> dict[str, Any]:
        customer_rows = list(db.scalars(select(Customer).where(Customer.business_id == business_id, Customer.status == "ACTIVE")).all())
        perf = _dump(_data(analytics_service.customers(db, business_id=business_id, limit=10))).get("items", [])
        sentiment, sentiment_meta = self._saved_result(db, business_id=business_id, prediction_type="FEEDBACK_SENTIMENT")
        feedback_rows = list(db.scalars(
            select(CustomerInteraction).where(
                CustomerInteraction.business_id == business_id,
                CustomerInteraction.interaction_type == "FEEDBACK",
            )
        ).all())
        feedback_count = len(feedback_rows)
        feedback_ratings = [float((x.interaction_data or {}).get("rating")) for x in feedback_rows if (x.interaction_data or {}).get("rating") is not None]
        avg_rating = (sum(feedback_ratings) / len(feedback_ratings)) if feedback_ratings else None
        top = perf[0] if perf else None
        severity = "MEDIUM" if avg_rating is not None and float(avg_rating) < 3 else "INFO"
        recommendations = []
        if avg_rating is not None and float(avg_rating) < 3.5:
            recommendations.append("Review recurring feedback themes before focusing only on increasing customer acquisition.")
        if _num((top or {}).get("outstanding")) > 0:
            recommendations.append("Keep high-value customer relationships strong while also monitoring overdue balances.")
        if not recommendations:
            recommendations.append("Use customer spending, repeat behavior and feedback together when identifying valuable or at-risk customers.")

        raw = {
            "active_customer_count": len(customer_rows),
            "customer_performance": perf,
            "feedback_count": int(feedback_count),
            "average_rating": None if avg_rating is None else float(avg_rating),
            "feedback_sentiment_model": sentiment,
            "saved_feedback_sentiment": sentiment_meta,
        }
        fallback = (
            f"The business has {len(customer_rows)} active customers. "
            + (f"There are {int(feedback_count)} feedback records with an average rating of {float(avg_rating):.2f} out of 5. " if avg_rating is not None else "There is not enough rated feedback yet to calculate an average customer rating. ")
            + (f"The highest-revenue customer in the current analytics view is {(top or {}).get('customer_name')} with Rs. {_num((top or {}).get('revenue')):,.2f} in revenue. " if top else "")
            + "Customer value should be judged using purchase activity, payment behavior and feedback together rather than using a single measure."
        )
        rows = [[x.get("customer_name"), _round(x.get("revenue")), _round(x.get("gross_profit")), _round(x.get("outstanding"))] for x in perf[:10]]
        return {
            "domain": "CUSTOMERS",
            "title": "Customer Intelligence Explanation",
            "severity": severity,
            "metrics": [
                InsightMetric(label="Active Customers", value=len(customer_rows)),
                InsightMetric(label="Feedback Records", value=int(feedback_count)),
                InsightMetric(label="Average Rating", value=None if avg_rating is None else round(float(avg_rating), 2), unit="/5"),
                InsightMetric(label="Top Customer Revenue", value=_round((top or {}).get("revenue")), unit="LKR"),
            ],
            "recommendations": recommendations,
            "tables": [InsightTable(title="Top Customers", columns=["Customer", "Revenue", "Gross Profit", "Outstanding"], rows=rows)] if rows else [],
            "visualizations": [],
            "models_used": ["M10"] if sentiment else [],
            "sources_used": ["AnalyticsService", "PostgreSQL Customers/Feedback"] + (["Saved Feedback Sentiment Insight"] if sentiment else []),
            "raw_context": raw,
            "fallback_text": fallback,
        }


service = AIExplanationService()
