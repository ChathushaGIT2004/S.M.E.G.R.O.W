from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from difflib import SequenceMatcher
import re
from statistics import median

from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.core.api_response import APIResponse
from app.models.stock_movement import StockMovement
from app.core.activity import write_activity
from .repository import repository
from .schema import (
    PeerPriceBenchmarkRead,
    PriceCalculatorRead,
    PriceScenarioRead,
    PriceCalculatorRequest,
    StockMovementCreate,
    StockMovementListRead,
    StockMovementRead,
)


MONEY = Decimal("0.01")


def qmoney(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(MONEY, rounding=ROUND_HALF_UP)


def percentile(values: list[Decimal], fraction: Decimal) -> Decimal | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return qmoney(ordered[0])
    pos = (Decimal(len(ordered) - 1) * fraction)
    lower = int(pos)
    upper = min(lower + 1, len(ordered) - 1)
    weight = pos - Decimal(lower)
    return qmoney(ordered[lower] * (Decimal(1) - weight) + ordered[upper] * weight)


class StockMovementService:
    PEER_NAME_THRESHOLD = 0.62
    MIN_PEER_BUSINESSES = 3
    MIN_PEER_TRANSACTIONS = 5

    @staticmethod
    def _normalise_name(value: str) -> str:
        value = re.sub(r"[^a-z0-9]+", " ", str(value or "").lower()).strip()
        stop = {"the", "and", "product", "item", "pack", "packet"}
        return " ".join(x for x in value.split() if x not in stop)

    @classmethod
    def _name_similarity(cls, left: str, right: str) -> float:
        a, b = cls._normalise_name(left), cls._normalise_name(right)
        if not a or not b:
            return 0.0
        if a == b:
            return 1.0
        a_tokens, b_tokens = set(a.split()), set(b.split())
        overlap = len(a_tokens & b_tokens) / max(1, len(a_tokens | b_tokens))
        seq = SequenceMatcher(None, a, b).ratio()
        return max(seq, overlap)

    @staticmethod
    def _cost_dict(costs) -> dict[str, Decimal]:
        data = costs.model_dump() if hasattr(costs, "model_dump") else dict(costs or {})
        return {k: qmoney(v) for k, v in data.items()}

    @classmethod
    def _calculate_costs(cls, *, quantity: int, costs, current_stock: int = 0, current_cost=None):
        breakdown = cls._cost_dict(costs)
        total = qmoney(sum(breakdown.values(), Decimal("0")))
        if total <= 0:
            raise HTTPException(status_code=400, detail="Enter at least one stock cost before calculating a price.")
        batch_unit = qmoney(total / Decimal(quantity))
        current_cost_d = qmoney(current_cost) if current_cost is not None else None
        if current_cost_d is not None and current_stock > 0:
            blended = qmoney((current_cost_d * Decimal(current_stock) + total) / Decimal(current_stock + quantity))
        else:
            blended = batch_unit
        cost_basis = max(batch_unit, blended)
        return breakdown, total, batch_unit, current_cost_d, blended, cost_basis

    @staticmethod
    def _minimum_price(cost_basis: Decimal, margin_percent: Decimal) -> Decimal:
        margin = Decimal(str(margin_percent)) / Decimal("100")
        if margin >= Decimal("0.95"):
            raise HTTPException(status_code=400, detail="Gross margin must be below 95%.")
        return qmoney(cost_basis / (Decimal("1") - margin))

    @staticmethod
    def _scenario(*, price: Decimal, cost_basis: Decimal, quantity: int, current_price: Decimal | None, peer_median: Decimal | None) -> PriceScenarioRead:
        price = qmoney(price)
        cost_basis = qmoney(cost_basis)
        profit = qmoney(price - cost_basis)
        gross_margin = qmoney((profit / price) * Decimal("100")) if price > 0 else Decimal("0.00")
        markup = qmoney((profit / cost_basis) * Decimal("100")) if cost_basis > 0 else Decimal("0.00")
        revenue = qmoney(price * Decimal(quantity))
        batch_profit = qmoney(profit * Decimal(quantity))

        def pct_change(value: Decimal | None) -> Decimal | None:
            if value is None or value <= 0:
                return None
            return qmoney(((price / value) - Decimal("1")) * Decimal("100"))

        return PriceScenarioRead(
            price=price,
            profit_per_unit=profit,
            gross_margin_percent=gross_margin,
            markup_percent=markup,
            estimated_batch_revenue=revenue,
            estimated_batch_gross_profit=batch_profit,
            price_vs_current_percent=pct_change(current_price),
            price_vs_peer_median_percent=pct_change(peer_median),
        )

    @classmethod
    def _suggest_prices(
        cls, *, minimum: Decimal, cost_basis: Decimal, margin_percent: Decimal,
        current_price: Decimal | None, own_median: Decimal | None,
        peer_lower: Decimal | None, peer_median: Decimal | None, peer_upper: Decimal | None,
    ) -> tuple[Decimal, Decimal, Decimal]:
        competitive_anchor = peer_lower or own_median or current_price or (minimum * Decimal("1.02"))
        competitive = qmoney(max(minimum, competitive_anchor))

        anchors = [minimum * Decimal("1.03")]
        if current_price and current_price > 0:
            anchors.append(current_price)
        if own_median and own_median > 0:
            anchors.append(own_median)
        if peer_median and peer_median > 0:
            anchors.append(peer_median)
        recommended = qmoney(max(minimum, Decimal(str(median(anchors)))))

        higher_margin = min(Decimal("90"), Decimal(str(margin_percent)) + Decimal("5"))
        higher_floor = cls._minimum_price(cost_basis, higher_margin)
        profit_anchor = peer_upper or (recommended * Decimal("1.05"))
        profit_focused = qmoney(max(recommended, higher_floor, profit_anchor))
        return competitive, recommended, profit_focused

    def _peer_benchmark(self, db: Session, *, inventory, business_id: int, window_days: int) -> PeerPriceBenchmarkRead:
        since = date.today() - timedelta(days=window_days)
        candidates = repository.peer_inventory_candidates(
            db, inventory_type=inventory.inventory_type, business_id=business_id
        )
        similar = []
        for row in candidates:
            score = self._name_similarity(inventory.name, row.name)
            if score >= self.PEER_NAME_THRESHOLD:
                similar.append((int(row.inventory_id), int(row.business_id), score))
        ids = [x[0] for x in similar]
        sales = repository.recent_peer_sales(db, inventory_ids=ids, business_id=business_id, since=since)
        prices = [qmoney(r.unit_price) for r in sales if r.unit_price is not None and Decimal(str(r.unit_price)) > 0]
        businesses = {int(r.business_id) for r in sales}
        products = {int(r.inventory_id) for r in sales}
        latest = max((r.document_date for r in sales), default=None)
        if len(businesses) < self.MIN_PEER_BUSINESSES or len(prices) < self.MIN_PEER_TRANSACTIONS:
            return PeerPriceBenchmarkRead(
                available=False,
                reason=(
                    f"Not enough recent comparable SMEGROW data. At least {self.MIN_PEER_BUSINESSES} businesses "
                    f"and {self.MIN_PEER_TRANSACTIONS} recent sales are required before peer prices are shown."
                ),
                window_days=window_days,
                similar_product_count=len(products),
                business_count=len(businesses),
                transaction_count=len(prices),
                latest_sale_date=latest,
            )
        return PeerPriceBenchmarkRead(
            available=True,
            reason=None,
            window_days=window_days,
            similar_product_count=len(products),
            business_count=len(businesses),
            transaction_count=len(prices),
            lower_typical_price=percentile(prices, Decimal("0.25")),
            median_price=qmoney(median(prices)),
            upper_typical_price=percentile(prices, Decimal("0.75")),
            latest_sale_date=latest,
        )

    def calculate_price(self, db: Session, *, payload: PriceCalculatorRequest, business_id: int) -> APIResponse:
        inventory = repository.get_inventory(db, inventory_id=payload.inventory_id, business_id=business_id)
        if inventory is None:
            raise HTTPException(status_code=404, detail="Inventory item not found.")
        if str(inventory.inventory_type).upper() == "SERVICE":
            raise HTTPException(status_code=400, detail="The stock price calculator is for physical inventory items.")

        current = (inventory.price or {}).get("current") or {}
        current_cost = current.get("cost_price")
        current_price = qmoney(current.get("selling_price")) if current.get("selling_price") is not None else None
        current_wholesale_price = qmoney(current.get("wholesale_price")) if current.get("wholesale_price") is not None else None
        currency = str(current.get("currency") or "LKR").upper()
        breakdown, total, batch_unit, current_cost_d, blended, cost_basis = self._calculate_costs(
            quantity=payload.quantity, costs=payload.costs, current_stock=int(inventory.current_stock or 0), current_cost=current_cost
        )
        minimum = self._minimum_price(cost_basis, payload.desired_gross_margin_percent)
        minimum_wholesale = self._minimum_price(cost_basis, payload.desired_wholesale_gross_margin_percent)

        since = date.today() - timedelta(days=payload.peer_window_days)
        own_rows = repository.recent_sales_for_inventory(
            db, inventory_id=inventory.inventory_id, business_id=business_id, since=since
        )
        own_prices = [qmoney(r.unit_price) for r in own_rows if r.unit_price is not None and Decimal(str(r.unit_price)) > 0]
        own_median = qmoney(median(own_prices)) if own_prices else None

        peer = (
            self._peer_benchmark(db, inventory=inventory, business_id=business_id, window_days=payload.peer_window_days)
            if payload.include_peer_benchmark
            else PeerPriceBenchmarkRead(
                available=False, reason="Peer comparison was turned off for this calculation.", window_days=payload.peer_window_days
            )
        )
        competitive, recommended, profit = self._suggest_prices(
            minimum=minimum, cost_basis=cost_basis, margin_percent=payload.desired_gross_margin_percent,
            current_price=current_price, own_median=own_median,
            peer_lower=peer.lower_typical_price if peer.available else None,
            peer_median=peer.median_price if peer.available else None,
            peer_upper=peer.upper_typical_price if peer.available else None,
        )

        peer_median = peer.median_price if peer.available else None
        minimum_scenario = self._scenario(
            price=minimum, cost_basis=cost_basis, quantity=payload.quantity, current_price=current_price, peer_median=peer_median
        )
        competitive_scenario = self._scenario(
            price=competitive, cost_basis=cost_basis, quantity=payload.quantity, current_price=current_price, peer_median=peer_median
        )
        recommended_scenario = self._scenario(
            price=recommended, cost_basis=cost_basis, quantity=payload.quantity, current_price=current_price, peer_median=peer_median
        )
        profit_scenario = self._scenario(
            price=profit, cost_basis=cost_basis, quantity=payload.quantity, current_price=current_price, peer_median=peer_median
        )

        explanation = [
            f"The batch costs {total:.2f} in total, or {batch_unit:.2f} per incoming unit.",
            f"The conservative pricing cost basis is {cost_basis:.2f} per unit.",
            f"A {payload.desired_gross_margin_percent}% gross margin requires a minimum selling price of {minimum:.2f}.",
        ]
        if current_price is not None:
            explanation.append(f"The current selling price is {current_price:.2f}.")
        if own_median is not None:
            explanation.append(f"Your own recent median selling price is {own_median:.2f}.")
        if peer.available:
            explanation.append(
                f"An anonymized benchmark from {peer.business_count} other businesses and {peer.transaction_count} recent sales "
                f"has a typical range of {peer.lower_typical_price:.2f}–{peer.upper_typical_price:.2f}, with a median of {peer.median_price:.2f}."
            )
        else:
            explanation.append(peer.reason or "No peer benchmark is available.")

        data = PriceCalculatorRead(
            inventory_id=inventory.inventory_id, product_name=inventory.name, quantity=payload.quantity, currency=currency,
            cost_breakdown=breakdown, total_batch_cost=total, batch_cost_per_unit=batch_unit,
            current_cost_per_unit=current_cost_d, blended_cost_per_unit=blended, pricing_cost_basis=cost_basis,
            desired_gross_margin_percent=qmoney(payload.desired_gross_margin_percent), minimum_safe_price=minimum,
            minimum_wholesale_safe_price=minimum_wholesale,
            competitive_price=competitive, recommended_price=recommended, profit_focused_price=profit,
            current_selling_price=current_price, current_wholesale_price=current_wholesale_price, own_recent_median_price=own_median, peer_benchmark=peer,
            minimum_scenario=minimum_scenario, competitive_scenario=competitive_scenario,
            recommended_scenario=recommended_scenario, profit_focused_scenario=profit_scenario,
            explanation=explanation,
        )
        return APIResponse(success=True, message="Price calculation completed.", data=data, error=None)

    def create(self, db: Session, *, payload: StockMovementCreate, business_id: int, business_user_id: int, ip_address=None, device_info=None) -> APIResponse:
        inventory = repository.get_inventory(db, inventory_id=payload.inventory_id, business_id=business_id, lock=True)
        if inventory is None: raise HTTPException(status_code=404, detail="Inventory item not found.")
        if payload.supplier_id is not None and repository.get_supplier(db, supplier_id=payload.supplier_id, business_id=business_id) is None:
            raise HTTPException(status_code=400, detail="Supplier does not belong to the active business.")

        before = int(inventory.current_stock or 0)
        movement_type = payload.movement_type.upper()
        source_type = payload.source_type.upper()

        # The inventory UI does not create a separate StockBatch entity. A manually
        # added stock batch is persisted as one IN row in stock_movements. Require
        # its batch economics so the row remains a complete historical snapshot.
        if movement_type == "IN" and source_type == "STOCK_BATCH":
            if payload.cost_breakdown is None:
                raise HTTPException(status_code=400, detail="A stock batch requires its detailed cost breakdown.")
            if payload.selling_price is None:
                raise HTTPException(status_code=400, detail="A stock batch requires its selling price.")
        if movement_type == "IN":
            delta = int(payload.stock_amount or 0); after = before + delta
        elif movement_type == "OUT":
            delta = -int(payload.stock_amount or 0); after = before + delta
            if after < 0: raise HTTPException(status_code=400, detail="Insufficient stock for this movement.")
        else:
            after = int(payload.adjusted_stock or 0); delta = after - before
            if delta == 0: raise HTTPException(status_code=400, detail="Adjustment does not change current stock.")

        cost_breakdown = None
        total_batch_cost = None
        pricing_snapshot = None
        unit_cost = payload.unit_cost
        current = (inventory.price or {}).get("current") or {}
        # Every incoming batch keeps the price used for that batch. For legacy/system
        # callers that do not send it explicitly, snapshot the current product price.
        batch_selling_price = (
            qmoney(payload.selling_price)
            if payload.selling_price is not None
            else (qmoney(current.get("selling_price")) if movement_type == "IN" and current.get("selling_price") is not None else None)
        )
        batch_wholesale_price = (
            qmoney(payload.wholesale_price)
            if payload.wholesale_price is not None
            else (qmoney(current.get("wholesale_price")) if movement_type == "IN" and current.get("wholesale_price") is not None else None)
        )
        if movement_type == "IN" and payload.cost_breakdown is not None:
            breakdown, total, batch_unit, current_cost, blended, cost_basis = self._calculate_costs(
                quantity=int(payload.stock_amount or 0), costs=payload.cost_breakdown, current_stock=before, current_cost=current.get("cost_price")
            )
            unit_cost = batch_unit
            cost_breakdown = {k: float(v) for k, v in breakdown.items()}
            total_batch_cost = total
            margin = payload.desired_gross_margin_percent if payload.desired_gross_margin_percent is not None else Decimal("25")
            minimum = self._minimum_price(cost_basis, margin)
            pricing_snapshot = {
                "batch_cost_per_unit": float(batch_unit),
                "blended_cost_per_unit": float(blended),
                "pricing_cost_basis": float(cost_basis),
                "desired_gross_margin_percent": float(margin),
                "minimum_safe_price": float(minimum),
                "selling_price": float(batch_selling_price) if batch_selling_price is not None else None,
                "retail_price": float(batch_selling_price) if batch_selling_price is not None else None,
                "wholesale_price": float(batch_wholesale_price) if batch_wholesale_price is not None else None,
                "desired_wholesale_gross_margin_percent": float(payload.desired_wholesale_gross_margin_percent) if payload.desired_wholesale_gross_margin_percent is not None else None,
                "minimum_wholesale_safe_price": float(self._minimum_price(cost_basis, payload.desired_wholesale_gross_margin_percent)) if payload.desired_wholesale_gross_margin_percent is not None else None,
                "calculated_at": date.today().isoformat(),
                "storage": "stock_movements",
                "source_type": source_type,
            }
            if batch_selling_price is not None:
                scenario = self._scenario(
                    price=batch_selling_price, cost_basis=cost_basis, quantity=int(payload.stock_amount or 0),
                    current_price=qmoney(current.get("selling_price")) if current.get("selling_price") is not None else None,
                    peer_median=None,
                )
                pricing_snapshot.update({
                    "profit_per_unit": float(scenario.profit_per_unit),
                    "gross_margin_percent": float(scenario.gross_margin_percent),
                    "markup_percent": float(scenario.markup_percent),
                    "estimated_batch_revenue": float(scenario.estimated_batch_revenue),
                    "estimated_batch_gross_profit": float(scenario.estimated_batch_gross_profit),
                })
            if batch_wholesale_price is not None:
                wholesale_scenario = self._scenario(
                    price=batch_wholesale_price, cost_basis=cost_basis, quantity=int(payload.stock_amount or 0),
                    current_price=qmoney(current.get("wholesale_price")) if current.get("wholesale_price") is not None else None,
                    peer_median=None,
                )
                pricing_snapshot.update({
                    "wholesale_profit_per_unit": float(wholesale_scenario.profit_per_unit),
                    "wholesale_gross_margin_percent": float(wholesale_scenario.gross_margin_percent),
                    "wholesale_markup_percent": float(wholesale_scenario.markup_percent),
                    "estimated_wholesale_batch_revenue": float(wholesale_scenario.estimated_batch_revenue),
                    "estimated_wholesale_batch_gross_profit": float(wholesale_scenario.estimated_batch_gross_profit),
                })

        inventory.current_stock = after
        inventory.updated_by = business_user_id
        entity = StockMovement(
            inventory_id=inventory.inventory_id, movement_type=movement_type, source_type=source_type,
            stock_amount=delta if movement_type == "ADJUSTMENT" else abs(delta), available_stock=after, unit_cost=unit_cost,
            selling_price=batch_selling_price, wholesale_price=batch_wholesale_price, cost_breakdown=cost_breakdown, total_batch_cost=total_batch_cost, pricing_snapshot=pricing_snapshot,
            reference_type=payload.reference_type.upper() if payload.reference_type else None, reference_id=payload.reference_id,
            movement_date=payload.movement_date, supplier_id=payload.supplier_id, remarks=payload.remarks,
            created_by=business_user_id, updated_by=business_user_id,
        )
        db.add(entity); db.flush()
        write_activity(
            db, business_id=business_id, business_user_id=business_user_id, module_type="STOCK_MOVEMENT",
            action_type=f"STOCK_{movement_type}", description="Stock movement recorded.", entity_id=entity.movement_id,
            new_value={
                "inventory_id": inventory.inventory_id, "before": before, "delta": delta, "after": after,
                "unit_cost": float(unit_cost) if unit_cost is not None else None,
                "selling_price": float(batch_selling_price) if batch_selling_price is not None else None,
                "wholesale_price": float(batch_wholesale_price) if batch_wholesale_price is not None else None,
                "total_batch_cost": float(total_batch_cost) if total_batch_cost is not None else None,
            }, ip_address=ip_address, device_info=device_info
        )
        db.commit(); db.refresh(entity)
        return APIResponse(success=True, message="Stock movement recorded successfully.", data=StockMovementRead.model_validate(entity), error=None)

    def get(self, db: Session, *, movement_id: int, business_id: int) -> APIResponse:
        entity = repository.get_for_business(db, movement_id=movement_id, business_id=business_id)
        if entity is None: raise HTTPException(status_code=404, detail="Stock movement not found.")
        return APIResponse(success=True, message="Stock movement retrieved successfully.", data=StockMovementRead.model_validate(entity), error=None)

    def list(self, db: Session, *, business_id: int, skip: int, limit: int, inventory_id: int | None, movement_type: str | None) -> APIResponse:
        items = repository.list_for_business(db, business_id=business_id, skip=skip, limit=limit, inventory_id=inventory_id, movement_type=movement_type)
        total = repository.count_for_business(db, business_id=business_id, inventory_id=inventory_id, movement_type=movement_type)
        return APIResponse(success=True, message="Stock movements retrieved successfully.", data=StockMovementListRead(items=[StockMovementRead.model_validate(x) for x in items], total=total, skip=skip, limit=limit), error=None)

service = StockMovementService()
