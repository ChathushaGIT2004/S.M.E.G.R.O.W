from decimal import Decimal

from app.domains.inventory.stock.schema import StockCostBreakdown
from app.domains.inventory.stock.service import StockMovementService


def test_detailed_batch_cost_and_minimum_price():
    costs = StockCostBreakdown(
        purchase_or_material_cost=80000, labour_cost=5000, utilities_cost=3000,
        transport_cost=2000, packaging_cost=4000, other_cost=1000,
    )
    breakdown, total, unit, current, blended, basis = StockMovementService._calculate_costs(
        quantity=100, costs=costs, current_stock=0, current_cost=None
    )
    assert total == Decimal("95000.00")
    assert unit == Decimal("950.00")
    assert basis == Decimal("950.00")
    assert breakdown["utilities_cost"] == Decimal("3000.00")
    assert StockMovementService._minimum_price(basis, Decimal("25")) == Decimal("1266.67")


def test_blended_cost_is_calculated_but_latest_higher_batch_cost_is_conservative_basis():
    costs = StockCostBreakdown(purchase_or_material_cost=12000)
    _, _, unit, current, blended, basis = StockMovementService._calculate_costs(
        quantity=10, costs=costs, current_stock=20, current_cost=Decimal("900")
    )
    assert unit == Decimal("1200.00")
    assert current == Decimal("900.00")
    assert blended == Decimal("1000.00")
    assert basis == Decimal("1200.00")


def test_similar_product_name_matching():
    svc = StockMovementService
    assert svc._name_similarity("Chilli Powder 100g", "Chili Powder - 100 G") > 0.70
    assert svc._name_similarity("Chilli Powder 100g", "Office Chair") < 0.40


def test_price_suggestions_never_drop_below_minimum():
    minimum = Decimal("1266.67")
    c, r, p = StockMovementService._suggest_prices(
        minimum=minimum, cost_basis=Decimal("950"), margin_percent=Decimal("25"),
        current_price=Decimal("1200"), own_median=Decimal("1230"),
        peer_lower=Decimal("1180"), peer_median=Decimal("1250"), peer_upper=Decimal("1300"),
    )
    assert c >= minimum
    assert r >= minimum
    assert p >= r


def test_price_scenario_reports_margin_markup_and_batch_profit():
    scenario = StockMovementService._scenario(
        price=Decimal("1500"),
        cost_basis=Decimal("1000"),
        quantity=100,
        current_price=Decimal("1400"),
        peer_median=Decimal("1450"),
    )
    assert scenario.profit_per_unit == Decimal("500.00")
    assert scenario.gross_margin_percent == Decimal("33.33")
    assert scenario.markup_percent == Decimal("50.00")
    assert scenario.estimated_batch_revenue == Decimal("150000.00")
    assert scenario.estimated_batch_gross_profit == Decimal("50000.00")
    assert scenario.price_vs_current_percent == Decimal("7.14")


def test_incoming_stock_can_store_its_own_selling_price():
    from app.domains.inventory.stock.schema import StockMovementCreate

    payload = StockMovementCreate(
        inventory_id=1,
        movement_type="IN",
        stock_amount=10,
        selling_price=Decimal("1350.00"),
        cost_breakdown=StockCostBreakdown(purchase_or_material_cost=10000),
        desired_gross_margin_percent=Decimal("20"),
    )
    assert payload.selling_price == Decimal("1350.00")
