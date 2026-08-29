from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from math import floor

from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.core.api_response import APIResponse
from app.models.ai_insight import AIInsight
from app.domains.accounting.core.reports import report_service
from app.domains.intelligence.analytics.service import service as analytics_service
from app.core.activity import write_activity

from app.domains.hr.workforce.repository import repository
from app.domains.hr.workforce.schema import (
    HRBusinessSignal,
    HRFinancialCapacity,
    HRPayrollCapacity,
    HRRequestCapacity,
    HRSalesForecastSignal,
    HRScoreComponents,
    HRWorkforcePlanRead,
    HRWorkforcePlanRequest,
    HRWorkforcePlanSavedRead,
)


CENT = Decimal("0.01")
SCORE = Decimal("0.01")
ZERO = Decimal("0")
DAYS_PER_MONTH = Decimal("30.44")


def D(value) -> Decimal:
    return Decimal(str(value or 0))


def money(value) -> Decimal:
    return D(value).quantize(CENT, rounding=ROUND_HALF_UP)


def pct(value) -> Decimal:
    return D(value).quantize(SCORE, rounding=ROUND_HALF_UP)


def clamp(value: Decimal, low: Decimal = ZERO, high: Decimal = Decimal("100")) -> Decimal:
    return max(low, min(high, value))


class HRWorkforceService:
    """Financially-aware workforce planning for SME owners.

    This engine intentionally works at business/workforce level. It does not rank
    individual employees, infer protected characteristics, or automatically make
    hiring, firing, promotion or disciplinary decisions.
    """

    def _fallback_business_signal(self, dashboard) -> HRBusinessSignal:
        margin = D(dashboard.profit_margin_percent)
        margin_score = clamp(margin * Decimal("2.5"))
        if D(dashboard.revenue) > 0:
            receivable_ratio = D(dashboard.receivables) / D(dashboard.revenue) * 100
        else:
            receivable_ratio = Decimal("100") if D(dashboard.receivables) > 0 else ZERO
        receivable_penalty = min(Decimal("35"), receivable_ratio * Decimal("0.35"))
        stock_penalty = min(Decimal("20"), D(dashboard.low_stock_count) * Decimal("3"))
        accounting_penalty = min(
            Decimal("15"), D(dashboard.pending_accounting_count) * Decimal("1.5")
        )
        score = clamp(
            margin_score + Decimal("35") - receivable_penalty - stock_penalty - accounting_penalty
        )
        risk = "LOW" if score >= 70 else "MEDIUM" if score >= 40 else "HIGH"
        confidence = Decimal("0.65") if dashboard.invoice_count >= 10 else Decimal("0.50")
        return HRBusinessSignal(
            score=pct(score),
            risk_level=risk,
            confidence=confidence,
            source="HR_FALLBACK_FROM_ANALYTICS",
        )

    def _business_signal(self, db: Session, *, business_id: int, dashboard) -> HRBusinessSignal:
        insight = repository.latest_business_signal(db, business_id=business_id)
        if insight and insight.status == "COMPLETED" and insight.predicted_value is not None:
            return HRBusinessSignal(
                score=pct(clamp(D(insight.predicted_value))),
                risk_level=str(insight.risk_level or "MEDIUM").upper(),
                confidence=pct(clamp(D(insight.confidence_score), ZERO, Decimal("1"))),
                source=str(insight.prediction_type),
            )
        return self._fallback_business_signal(dashboard)

    def _sales_signal(
        self,
        db: Session,
        *,
        business_id: int,
        include: bool,
    ) -> HRSalesForecastSignal:
        if not include:
            return HRSalesForecastSignal(available=False, status="DISABLED")
        insight = repository.latest_sales_forecast(db, business_id=business_id)
        if not insight:
            return HRSalesForecastSignal(available=False, status="NOT_AVAILABLE")
        available = insight.status == "COMPLETED" and insight.predicted_value is not None
        return HRSalesForecastSignal(
            available=available,
            total_forecast=money(insight.predicted_value) if available else None,
            confidence=pct(D(insight.confidence_score)) if insight.confidence_score is not None else None,
            period_start=insight.period_start,
            period_end=insight.period_end,
            status=insight.status,
        )

    def _financials(
        self,
        db: Session,
        *,
        business_id: int,
        start_date: date,
        end_date: date,
        dashboard,
    ) -> HRFinancialCapacity:
        income = report_service.income_statement(db, business_id, start_date, end_date)
        balance = report_service.balance_sheet(db, business_id, end_date)
        cash = report_service.cash_flow(db, business_id, start_date, end_date)
        return HRFinancialCapacity(
            revenue=money(dashboard.revenue),
            gross_profit=money(dashboard.gross_profit),
            profit_margin_percent=pct(dashboard.profit_margin_percent),
            accounting_net_profit=money(income.get("net_profit")),
            closing_cash_balance=money(cash.get("closing_cash_balance")),
            total_assets=money(balance.get("total_assets")),
            total_liabilities=money(balance.get("total_liabilities")),
            total_equity=money(balance.get("total_equity")),
            recorded_owner_capital=money(
                repository.recorded_owner_capital(db, business_id=business_id)
            ),
            outstanding_loan_balance=money(dashboard.outstanding_loan_balance),
            receivables=money(dashboard.receivables),
        )

    def _payroll_capacity(
        self,
        db: Session,
        *,
        business_id: int,
        start_date: date,
        end_date: date,
        lookback_days: int,
        financials: HRFinancialCapacity,
        employer_buffer_percent: Decimal,
    ) -> HRPayrollCapacity:
        workforce = repository.active_workforce(db, business_id=business_id)
        employees = [x for x in workforce if str(x.role).upper() == "EMPLOYEE"]
        active_headcount = len(employees)

        summary = repository.payroll_summary(
            db,
            business_id=business_id,
            start_date=start_date,
            end_date=end_date,
        )
        payroll_total = D(summary["total"])
        overtime_total = D(summary["overtime"])
        paid_headcount = int(summary["paid_headcount"])

        period_months = max(Decimal(str(lookback_days)) / DAYS_PER_MONTH, Decimal("1"))
        payroll_source = "APPROVED_OR_PAID_PAYROLL"
        monthly_payroll = payroll_total / period_months

        # If approved/paid payroll does not exist yet, estimate only from
        # employee configurations that have a directly monthly-comparable amount.
        # DAILY/HOURLY employees are not guessed because worked units are unknown.
        if monthly_payroll <= 0:
            salary_rows = []
            for employee in employees:
                if str(employee.role).upper() != "EMPLOYEE":
                    continue
                role_data = employee.role_data if isinstance(employee.role_data, dict) else {}
                salary = role_data.get("salary") if isinstance(role_data.get("salary"), dict) else {}
                if str(salary.get("pay_type") or "").upper() == "MONTHLY":
                    value = D(salary.get("basic_salary"))
                    if value > 0:
                        salary_rows.append(value)
            if salary_rows:
                monthly_payroll = sum(salary_rows, ZERO)
                paid_headcount = len(salary_rows)
                payroll_source = "BUSINESS_USER_ROLE_DATA_FALLBACK"

        monthly_payroll = money(monthly_payroll)
        employer_multiplier = Decimal("1") + employer_buffer_percent / Decimal("100")
        monthly_employer_cost = money(monthly_payroll * employer_multiplier)

        monthly_revenue = D(financials.revenue) / period_months
        monthly_gross_profit = D(financials.gross_profit) / period_months

        payroll_to_revenue = (
            monthly_employer_cost / monthly_revenue * 100 if monthly_revenue > 0 else (Decimal("100") if monthly_employer_cost > 0 else ZERO)
        )
        payroll_to_gp = (
            monthly_employer_cost / monthly_gross_profit * 100 if monthly_gross_profit > 0 else (Decimal("100") if monthly_employer_cost > 0 else ZERO)
        )
        overtime_share = overtime_total / payroll_total * 100 if payroll_total > 0 else ZERO

        cash_runway = (
            D(financials.closing_cash_balance) / monthly_employer_cost
            if monthly_employer_cost > 0
            else None
        )
        equity_coverage = (
            D(financials.total_equity) / monthly_employer_cost
            if monthly_employer_cost > 0
            else None
        )
        average_cost = (
            monthly_employer_cost / Decimal(paid_headcount)
            if paid_headcount > 0 and monthly_employer_cost > 0
            else None
        )

        return HRPayrollCapacity(
            active_headcount=active_headcount,
            paid_headcount=paid_headcount,
            payroll_total=money(payroll_total),
            overtime_pay_total=money(overtime_total),
            monthly_payroll_run_rate=monthly_payroll,
            employer_cost_buffer_percent=pct(employer_buffer_percent),
            monthly_employer_cost_run_rate=monthly_employer_cost,
            payroll_to_revenue_percent=pct(payroll_to_revenue),
            payroll_to_gross_profit_percent=pct(payroll_to_gp),
            overtime_share_percent=pct(overtime_share),
            cash_runway_months=pct(cash_runway) if cash_runway is not None else None,
            equity_coverage_months=pct(equity_coverage) if equity_coverage is not None else None,
            average_monthly_cost_per_paid_employee=money(average_cost) if average_cost is not None else None,
            payroll_source=payroll_source,
        )

    def _score_components(
        self,
        *,
        business_signal: HRBusinessSignal,
        financials: HRFinancialCapacity,
        payroll: HRPayrollCapacity,
        target_cash_runway: Decimal,
        max_payroll_to_revenue: Decimal,
    ) -> HRScoreComponents:
        business_health = clamp(D(business_signal.score))

        if payroll.monthly_employer_cost_run_rate <= 0:
            cash_runway_score = Decimal("75") if financials.closing_cash_balance >= 0 else ZERO
        elif payroll.cash_runway_months is None:
            cash_runway_score = ZERO
        else:
            cash_runway_score = clamp(
                D(payroll.cash_runway_months) / max(target_cash_runway, Decimal("1")) * 100
            )

        burden = D(payroll.payroll_to_revenue_percent)
        if payroll.monthly_employer_cost_run_rate <= 0:
            payroll_burden_score = Decimal("75")
        elif max_payroll_to_revenue <= 0:
            payroll_burden_score = ZERO
        else:
            payroll_burden_score = clamp(
                Decimal("100") - (burden / max_payroll_to_revenue * Decimal("100"))
            )
            # Staying materially below the configured ceiling should still earn a
            # healthy score rather than requiring near-zero payroll.
            payroll_burden_score = clamp(payroll_burden_score + Decimal("50"))

        if financials.revenue > 0:
            margin = D(financials.profit_margin_percent)
            profitability_score = clamp(margin / Decimal("30") * Decimal("100"))
            if financials.accounting_net_profit < 0:
                profitability_score = min(profitability_score, Decimal("35"))
        else:
            profitability_score = ZERO

        # Capital is treated as a stability signal, not as spendable cash. A
        # stronger equity ratio supports resilience, while liquidity decisions
        # remain governed by the cash-runway component.
        if financials.total_equity < 0:
            capital_score = ZERO
        elif financials.total_assets > 0:
            equity_ratio = D(financials.total_equity) / D(financials.total_assets) * 100
            capital_score = clamp(equity_ratio / Decimal("50") * 100)
        elif financials.recorded_owner_capital > 0:
            capital_score = Decimal("60")
        else:
            capital_score = Decimal("40")

        overtime = D(payroll.overtime_share_percent)
        if overtime <= 10:
            overtime_score = Decimal("100")
        elif overtime >= 30:
            overtime_score = ZERO
        else:
            overtime_score = Decimal("100") - ((overtime - 10) / 20 * 100)

        return HRScoreComponents(
            business_health=pct(business_health),
            cash_runway=pct(cash_runway_score),
            payroll_burden=pct(payroll_burden_score),
            profitability=pct(profitability_score),
            capital_stability=pct(capital_score),
            overtime_sustainability=pct(overtime_score),
        )

    @staticmethod
    def _overall_score(c: HRScoreComponents) -> Decimal:
        return pct(
            D(c.business_health) * Decimal("0.30")
            + D(c.cash_runway) * Decimal("0.20")
            + D(c.payroll_burden) * Decimal("0.20")
            + D(c.profitability) * Decimal("0.15")
            + D(c.capital_stability) * Decimal("0.10")
            + D(c.overtime_sustainability) * Decimal("0.05")
        )

    def _additional_budget(
        self,
        *,
        financials: HRFinancialCapacity,
        payroll: HRPayrollCapacity,
        lookback_days: int,
        target_cash_runway: Decimal,
        max_payroll_to_revenue_percent: Decimal,
        score: Decimal,
    ) -> Decimal:
        if score < 60:
            return ZERO

        period_months = max(Decimal(str(lookback_days)) / DAYS_PER_MONTH, Decimal("1"))
        monthly_revenue = D(financials.revenue) / period_months
        monthly_gp = D(financials.gross_profit) / period_months
        current = D(payroll.monthly_employer_cost_run_rate)

        revenue_ceiling = monthly_revenue * max_payroll_to_revenue_percent / 100
        revenue_room = max(ZERO, revenue_ceiling - current)

        # Maintain the requested cash runway after adding recurring workforce cost.
        safe_total_cost_from_cash = (
            D(financials.closing_cash_balance) / max(target_cash_runway, Decimal("1"))
        )
        cash_room = max(ZERO, safe_total_cost_from_cash - current)

        # Do not recommend consuming more than 20% of monthly gross profit for new
        # recurring workforce capacity even if cash/equity is currently strong.
        profit_room = max(ZERO, monthly_gp * Decimal("0.20"))

        return money(min(revenue_room, cash_room, profit_room))

    def _signal(
        self,
        *,
        score: Decimal,
        payroll: HRPayrollCapacity,
        minimum_runway: Decimal,
    ) -> str:
        runway = D(payroll.cash_runway_months) if payroll.cash_runway_months is not None else Decimal("999")
        overtime = D(payroll.overtime_share_percent)
        if score < 40 or (payroll.monthly_employer_cost_run_rate > 0 and runway < Decimal("1.5")):
            return "COST_CONTROL"
        if score < 60 or (payroll.monthly_employer_cost_run_rate > 0 and runway < minimum_runway):
            return "HOLD_AND_OPTIMIZE"
        if overtime >= 15 and score >= 60:
            return "CAPACITY_PRESSURE"
        if score >= 75 and (payroll.monthly_employer_cost_run_rate <= 0 or runway >= 6):
            return "CAPACITY_AVAILABLE"
        return "CAUTIOUS_CAPACITY"

    def _recommendations(
        self,
        *,
        financials: HRFinancialCapacity,
        payroll: HRPayrollCapacity,
        requests: HRRequestCapacity,
        business_signal: HRBusinessSignal,
        forecast: HRSalesForecastSignal,
        score: Decimal,
        signal: str,
        additional_budget: Decimal,
        max_payroll_to_revenue_percent: Decimal,
        minimum_runway: Decimal,
        pending_accounting_count: int,
    ) -> tuple[list[str], list[str]]:
        actions: list[str] = []
        warnings: list[str] = []

        if payroll.payroll_source == "BUSINESS_USER_ROLE_DATA_FALLBACK":
            warnings.append(
                "No approved/paid payroll history was available for the period; monthly payroll was estimated from employee role_data salary configurations."
            )
        elif payroll.monthly_employer_cost_run_rate <= 0:
            warnings.append(
                "No usable payroll cost baseline is available. Record payroll before relying on headcount affordability estimates."
            )

        if pending_accounting_count:
            warnings.append(
                f"{pending_accounting_count} accounting draft(s) are still pending confirmation; net-profit and cash-based HR capacity can change after posting."
            )

        if D(payroll.payroll_to_revenue_percent) > max_payroll_to_revenue_percent:
            actions.append(
                "Payroll cost is above the configured revenue ceiling. Prioritize scheduling, pricing, sales growth and role utilization before adding recurring payroll."
            )

        if payroll.cash_runway_months is not None and D(payroll.cash_runway_months) < minimum_runway:
            actions.append(
                "Cash runway is below the minimum workforce-planning threshold. Preserve liquidity and avoid increasing fixed payroll until runway improves."
            )

        if D(payroll.overtime_share_percent) >= 15:
            actions.append(
                "Overtime is a meaningful share of payroll. Check whether workload peaks, shift design or a genuine role-capacity gap is causing repeated overtime."
            )

        if requests.pending_leave_requests > 0:
            actions.append(
                f"There are {requests.pending_leave_requests} pending leave request(s). Include approved leave coverage in workforce scheduling before assessing understaffing."
            )

        if business_signal.confidence < Decimal("0.60"):
            warnings.append(
                "Business-score confidence is limited; treat workforce recommendations as conservative decision support."
            )

        if forecast.available:
            if forecast.confidence is not None and forecast.confidence < Decimal("0.60"):
                warnings.append(
                    "The latest sales forecast has limited confidence and should not be used alone to increase permanent headcount."
                )
            else:
                actions.append(
                    "Use the latest sales forecast together with product-demand and overtime patterns to identify which role or shift needs capacity, rather than adding generic headcount."
                )
        else:
            warnings.append(
                "No completed sales forecast is available to support forward-looking workforce demand."
            )

        if signal in {"CAPACITY_AVAILABLE", "CAPACITY_PRESSURE", "CAUTIOUS_CAPACITY"} and additional_budget > 0:
            actions.append(
                f"Financial capacity exists for up to approximately LKR {additional_budget:,.2f} of additional recurring monthly employer cost under the current planning thresholds. Validate the actual role need before recruitment."
            )
        elif signal == "COST_CONTROL":
            actions.append(
                "Focus on cash preservation and workforce utilization. Do not use this engine to select individuals for termination or disciplinary action."
            )
        elif signal == "HOLD_AND_OPTIMIZE":
            actions.append(
                "Hold headcount broadly stable while improving cash runway, payroll efficiency and operating margin."
            )

        if financials.accounting_net_profit < 0:
            actions.append(
                "Posted accounting shows a net loss for the period. Investigate operating expenses and margin before expanding fixed workforce cost."
            )

        if not actions:
            actions.append(
                "Continue recording payroll, sales, accounting and employee-request data. Re-run the workforce plan after the next complete payroll/sales cycle."
            )

        return actions, warnings

    def build_plan(
        self,
        db: Session,
        *,
        business_id: int,
        payload: HRWorkforcePlanRequest,
    ) -> HRWorkforcePlanRead:
        end_date = date.today()
        start_date = end_date - timedelta(days=payload.lookback_days - 1)

        dashboard = analytics_service.dashboard(
            db,
            business_id=business_id,
            from_date=start_date,
            to_date=end_date,
        ).data
        business_signal = self._business_signal(
            db, business_id=business_id, dashboard=dashboard
        )
        financials = self._financials(
            db,
            business_id=business_id,
            start_date=start_date,
            end_date=end_date,
            dashboard=dashboard,
        )
        payroll = self._payroll_capacity(
            db,
            business_id=business_id,
            start_date=start_date,
            end_date=end_date,
            lookback_days=payload.lookback_days,
            financials=financials,
            employer_buffer_percent=D(payload.employer_cost_buffer_percent),
        )
        request_counts = repository.pending_request_counts(db, business_id=business_id)
        requests = HRRequestCapacity(
            pending_employee_requests=request_counts["pending"],
            pending_leave_requests=request_counts["leave"],
        )
        forecast = self._sales_signal(
            db,
            business_id=business_id,
            include=payload.include_sales_forecast,
        )
        components = self._score_components(
            business_signal=business_signal,
            financials=financials,
            payroll=payroll,
            target_cash_runway=D(payload.target_cash_runway_months),
            max_payroll_to_revenue=D(payload.max_payroll_to_revenue_percent),
        )
        overall = self._overall_score(components)
        signal = self._signal(
            score=overall,
            payroll=payroll,
            minimum_runway=D(payload.minimum_cash_runway_months),
        )
        additional_budget = self._additional_budget(
            financials=financials,
            payroll=payroll,
            lookback_days=payload.lookback_days,
            target_cash_runway=D(payload.target_cash_runway_months),
            max_payroll_to_revenue_percent=D(payload.max_payroll_to_revenue_percent),
            score=overall,
        )
        avg_cost = payroll.average_monthly_cost_per_paid_employee
        budget_headcount = (
            max(0, floor(D(additional_budget) / D(avg_cost)))
            if avg_cost is not None and D(avg_cost) > 0
            else None
        )

        actions, warnings = self._recommendations(
            financials=financials,
            payroll=payroll,
            requests=requests,
            business_signal=business_signal,
            forecast=forecast,
            score=overall,
            signal=signal,
            additional_budget=additional_budget,
            max_payroll_to_revenue_percent=D(payload.max_payroll_to_revenue_percent),
            minimum_runway=D(payload.minimum_cash_runway_months),
            pending_accounting_count=dashboard.pending_accounting_count,
        )

        evidence_confidence = D(business_signal.confidence)
        if forecast.available and forecast.confidence is not None:
            evidence_confidence = (evidence_confidence + D(forecast.confidence)) / 2
        if payroll.monthly_employer_cost_run_rate <= 0:
            evidence_confidence *= Decimal("0.70")
        if dashboard.invoice_count < 10:
            evidence_confidence *= Decimal("0.85")
        evidence_confidence = clamp(evidence_confidence, ZERO, Decimal("1"))

        return HRWorkforcePlanRead(
            business_id=business_id,
            period_start=start_date,
            period_end=end_date,
            lookback_days=payload.lookback_days,
            business_signal=business_signal,
            financial_capacity=financials,
            payroll_capacity=payroll,
            request_capacity=requests,
            sales_forecast=forecast,
            score_components=components,
            workforce_affordability_score=overall,
            workforce_signal=signal,
            suggested_additional_monthly_payroll_budget=additional_budget,
            budget_equivalent_additional_headcount=budget_headcount,
            evidence_confidence=pct(evidence_confidence),
            recommendations=actions,
            warnings=warnings,
            decision_guardrails=[
                "This is business-level workforce planning support, not an automated employment decision.",
                "Do not use protected or sensitive personal attributes (for example religion, ethnicity, sex, disability or health) to score employees or make employment decisions.",
                "Do not automatically hire, reject, dismiss, discipline, promote or reduce pay based on this score.",
                "Use role requirements, documented workload and human review before any individual employment action.",
                "The employer-cost buffer is a planning assumption, not a statutory payroll filing calculation.",
            ],
        )

    def dashboard(
        self,
        db: Session,
        *,
        business_id: int,
        payload: HRWorkforcePlanRequest,
    ) -> APIResponse:
        plan = self.build_plan(db, business_id=business_id, payload=payload)
        return APIResponse(
            success=True,
            message="HR workforce intelligence generated successfully.",
            data=plan,
            error=None,
        )

    def generate_plan(
        self,
        db: Session,
        *,
        business_id: int,
        business_user_id: int,
        payload: HRWorkforcePlanRequest,
        ip_address=None,
        device_info=None,
    ) -> APIResponse:
        plan = self.build_plan(db, business_id=business_id, payload=payload)

        insight = AIInsight(
            business_id=business_id,
            requested_by=business_user_id,
            prediction_type="HR_WORKFORCE_PLAN",
            module_type="HR",
            entity_type="BUSINESS",
            entity_id=business_id,
            title="HR Workforce Capacity Plan",
            description=(
                "Business-level workforce planning using financial capacity, business health, payroll burden, employee requests and available sales forecast evidence."
            ),
            prediction_date=date.today(),
            period_start=plan.period_start,
            period_end=plan.period_end,
            forecast_period=f"{plan.lookback_days}_DAY_LOOKBACK",
            predicted_value=plan.workforce_affordability_score,
            predicted_unit="workforce_affordability_score_0_100",
            input_data=jsonable_encoder(payload.model_dump()),
            prediction_result=jsonable_encoder(plan.model_dump()),
            explanation={
                "method": "Transparent rule-based workforce capacity model.",
                "weights": {
                    "business_health": 0.30,
                    "cash_runway": 0.20,
                    "payroll_burden": 0.20,
                    "profitability": 0.15,
                    "capital_stability": 0.10,
                    "overtime_sustainability": 0.05,
                },
                "scope": "Business/workforce-level planning only; no individual employee ranking.",
            },
            recommendations={"actions": plan.recommendations, "warnings": plan.warnings},
            confidence_score=plan.evidence_confidence,
            risk_level=(
                "HIGH"
                if plan.workforce_signal == "COST_CONTROL"
                else "MEDIUM"
                if plan.workforce_signal in {"HOLD_AND_OPTIMIZE", "CAUTIOUS_CAPACITY"}
                else "LOW"
            ),
            model_name="SMEGROW HR Workforce Intelligence",
            model_version="1.0",
            algorithm="RULE_BASED_FINANCIAL_WORKFORCE_CAPACITY",
            model_metrics=jsonable_encoder(
                {
                    "score_components": plan.score_components.model_dump(),
                    "business_score_source": plan.business_signal.source,
                    "payroll_source": plan.payroll_capacity.payroll_source,
                }
            ),
            status="COMPLETED",
            failure_reason=None,
            is_active=True,
        )
        db.add(insight)
        db.flush()
        write_activity(
            db,
            business_id=business_id,
            business_user_id=business_user_id,
            module_type="HR",
            action_type="HR_WORKFORCE_PLAN_GENERATE",
            description="HR workforce capacity plan generated.",
            entity_id=insight.prediction_id,
            new_value={
                "score": float(plan.workforce_affordability_score),
                "signal": plan.workforce_signal,
                "additional_monthly_budget": float(plan.suggested_additional_monthly_payroll_budget),
            },
            ip_address=ip_address,
            device_info=device_info,
        )
        db.commit()
        db.refresh(insight)

        return APIResponse(
            success=True,
            message="HR workforce plan generated and saved to AI insights.",
            data=HRWorkforcePlanSavedRead(prediction_id=insight.prediction_id, plan=plan),
            error=None,
        )

    def latest_plan(self, db: Session, *, business_id: int) -> APIResponse:
        insight = repository.latest_insight(
            db, business_id=business_id, prediction_type="HR_WORKFORCE_PLAN"
        )
        if not insight:
            return APIResponse(
                success=False,
                message="No saved HR workforce plan is available for the active business.",
                data=None,
                error="hr_workforce_plan_not_found",
            )
        plan = HRWorkforcePlanRead.model_validate(insight.prediction_result)
        return APIResponse(
            success=True,
            message="Latest HR workforce plan retrieved successfully.",
            data=HRWorkforcePlanSavedRead(prediction_id=insight.prediction_id, plan=plan),
            error=None,
        )


service = HRWorkforceService()
