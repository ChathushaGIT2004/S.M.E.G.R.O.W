from datetime import date, timedelta
import pandas as pd

from ml.models.supply_chain.m16_supplier_lead_time.service import SupplierLeadTimeService
from ml.models.business_intelligence.m18_inventory_movement.service import InventoryMovementService
from ml.models.recommendations.m17_dynamic_reorder.service import DynamicReorderService


class FakeAdapter:
    def __init__(self):
        self.today = date.today()

    def get_purchase_orders(self, db, business_id, days=1095):
        rows=[]
        for i in range(36):
            supplier_id = 1 if i % 2 == 0 else 2
            lead = 5 + (i % 3) if supplier_id == 1 else 10 + (i % 4)
            od = self.today - timedelta(days=300-i*5)
            rows.append({
                'purchase_order_id':i+1,'business_id':business_id,'supplier_id':supplier_id,
                'supplier_name':'Fast Supplier' if supplier_id==1 else 'Slow Supplier',
                'order_date':od,'expected_delivery_date':od+timedelta(days=7 if supplier_id==1 else 12),
                'actual_delivery_date':od+timedelta(days=lead),'status':'RECEIVED','total_amount':10000+i*500,
                'line_id':i+1,'inventory_id':101 if supplier_id==1 else 102,'inventory_name':'Item',
                'ordered_quantity':20+i%5,'received_quantity':20+i%5,'unit_cost':500,
            })
        return pd.DataFrame(rows)

    def get_inventory_items(self, db, business_id):
        today=pd.Timestamp(self.today)
        return pd.DataFrame([
            {'inventory_id':101,'business_id':business_id,'inventory_type':'PRODUCT','name':'Fast Item','current_stock':15,'reorder_level':10,'selling_price':100,'cost_price':60,'wholesale_price':80,'currency':'LKR','created_at':today-pd.Timedelta(days=400)},
            {'inventory_id':102,'business_id':business_id,'inventory_type':'PRODUCT','name':'Dead Item','current_stock':100,'reorder_level':20,'selling_price':100,'cost_price':50,'wholesale_price':80,'currency':'LKR','created_at':today-pd.Timedelta(days=400)},
            {'inventory_id':103,'business_id':business_id,'inventory_type':'PRODUCT','name':'Normal Item','current_stock':50,'reorder_level':10,'selling_price':100,'cost_price':50,'wholesale_price':80,'currency':'LKR','created_at':today-pd.Timedelta(days=180)},
        ])

    def get_business_sales_lines(self, db, business_id, days=None):
        rows=[]
        today=pd.Timestamp(self.today)
        # Fast item: repeated recent sales
        for i in range(25):
            rows.append({'inventory_id':101,'date':today-pd.Timedelta(days=i),'quantity':2,'document_id':1000+i})
        # Normal item: modest regular sales
        for i in range(0,90,10):
            rows.append({'inventory_id':103,'date':today-pd.Timedelta(days=i),'quantity':1,'document_id':2000+i})
        # Dead item last sold > 120 days ago
        rows.append({'inventory_id':102,'date':today-pd.Timedelta(days=150),'quantity':1,'document_id':3000})
        return pd.DataFrame(rows)

    def get_stock_movements(self, db, business_id, days=365):
        return pd.DataFrame([
            {'movement_id':1,'inventory_id':101,'movement_type':'IN','source_type':'PURCHASE_ORDER','stock_amount':50,'available_stock':50,'unit_cost':60,'movement_date':pd.Timestamp(self.today)-pd.Timedelta(days=20),'supplier_id':1},
            {'movement_id':2,'inventory_id':102,'movement_type':'IN','source_type':'PURCHASE_ORDER','stock_amount':100,'available_stock':100,'unit_cost':50,'movement_date':pd.Timestamp(self.today)-pd.Timedelta(days=180),'supplier_id':2},
        ])

    def get_product_daily_demand(self, db, business_id, inventory_id, days=None):
        lines=self.get_business_sales_lines(db,business_id,days)
        x=lines[lines.inventory_id==inventory_id].copy()
        if x.empty: return pd.DataFrame(columns=['date','daily_quantity','invoice_count'])
        return x.groupby('date',as_index=False).agg(daily_quantity=('quantity','sum'),invoice_count=('document_id','nunique'))


class DemandStub:
    def forecast_item(self, db, *, business_id, inventory_id, horizon_days=30, start_date=None):
        return {'available':True,'inventory':{'inventory_id':inventory_id,'name':'Fast Item','current_stock':15,'reorder_level':10,'cost_price':60},'average_daily_quantity':2.0,'total_quantity':60.0,'confidence':0.8}
    def forecast_business(self, db, *, business_id, horizon_days=30, start_date=None, max_items=25):
        return {'items':[self.forecast_item(db,business_id=business_id,inventory_id=101,horizon_days=horizon_days)]}


class LeadStub:
    def predict_for_inventory(self, db, *, business_id, inventory_id, history_days=1095):
        return {'available':True,'supplier_id':1,'supplier_name':'Fast Supplier','predicted_lead_time_days':6.0,'lead_time_uncertainty_days':1.0,'confidence':0.8,'method':'TEST'}


class MovementStub:
    def analyze(self, db, *, business_id, lookback_days=365, inventory_id=None, max_items=100):
        return {'available':True,'items':[{'inventory_id':101,'movement_class':'FAST_MOVING'}]}


def test_m16_predicts_faster_supplier():
    service=SupplierLeadTimeService(adapter=FakeAdapter())
    fast=service.predict_supplier(None,business_id=1,supplier_id=1)
    slow=service.predict_supplier(None,business_id=1,supplier_id=2)
    assert fast['predicted_lead_time_days'] < slow['predicted_lead_time_days']
    assert fast['method'] == 'TRAINED_RANDOM_FOREST'


def test_m18_detects_fast_and_dead_stock():
    result=InventoryMovementService(adapter=FakeAdapter()).analyze(None,business_id=1,lookback_days=365)
    classes={x['inventory_id']:x['movement_class'] for x in result['items']}
    assert classes[101] == 'FAST_MOVING'
    assert classes[102] == 'DEAD_STOCK'


def test_m17_uses_lead_time_and_returns_dynamic_reorder_point():
    adapter=FakeAdapter()
    result=DynamicReorderService(adapter=adapter,demand_service=DemandStub(),lead_time_service=LeadStub(),movement_service=MovementStub()).recommend(None,business_id=1,horizon_days=30,service_level=0.95,inventory_id=101)
    row=result['recommendations'][0]
    assert row['dynamic_reorder_point'] > 0
    assert row['predicted_lead_time_days'] == 6.0
    assert row['recommended_order_quantity'] > 0
    assert result['available'] is True


class MixedTimezoneAdapter(FakeAdapter):
    """Adapter intentionally mixing naive and aware timestamps."""

    def get_inventory_items(self, db, business_id):
        return pd.DataFrame([
            {
                'inventory_id': 201,
                'business_id': business_id,
                'inventory_type': 'PRODUCT',
                'name': 'Timezone Test Item',
                'current_stock': 25,
                'reorder_level': 5,
                'selling_price': 100,
                'cost_price': 50,
                'wholesale_price': 80,
                'currency': 'LKR',
                # aware timestamp
                'created_at': pd.Timestamp.now(tz='UTC') - pd.Timedelta(days=120),
            }
        ])

    def get_business_sales_lines(self, db, business_id, days=None):
        return pd.DataFrame([
            {
                'inventory_id': 201,
                # naive timestamp
                'date': pd.Timestamp.now().tz_localize(None) - pd.Timedelta(days=2),
                'quantity': 3,
                'document_id': 9001,
            },
            {
                'inventory_id': 201,
                # aware timestamp with an offset
                'date': pd.Timestamp.now(tz='Asia/Colombo') - pd.Timedelta(days=5),
                'quantity': 2,
                'document_id': 9002,
            },
        ])

    def get_stock_movements(self, db, business_id, days=365):
        return pd.DataFrame([
            {
                'movement_id': 1,
                'inventory_id': 201,
                'movement_type': 'IN',
                'source_type': 'PURCHASE_ORDER',
                'stock_amount': 30,
                'available_stock': 25,
                'unit_cost': 50,
                # aware timestamp in Sri Lanka timezone
                'movement_date': pd.Timestamp.now(tz='Asia/Colombo') - pd.Timedelta(days=10),
                'supplier_id': 1,
            }
        ])


def test_m18_handles_mixed_timezone_datetimes():
    result = InventoryMovementService(
        adapter=MixedTimezoneAdapter()
    ).analyze(
        None,
        business_id=1,
        lookback_days=365,
    )

    assert result['available'] is True
    assert result['datetime_policy'] == 'UTC_NORMALIZED'
    assert len(result['items']) == 1
    assert result['items'][0]['days_since_last_sale'] >= 0
    assert result['items'][0]['inventory_age_days'] >= 0
    assert result['items'][0]['days_since_last_stock_in'] >= 0


class MixedTimezoneDemandAdapter(FakeAdapter):
    def get_product_daily_demand(self, db, business_id, inventory_id, days=None):
        return pd.DataFrame([
            {
                "date": pd.Timestamp.now().tz_localize(None) - pd.Timedelta(days=2),
                "daily_quantity": 2.0,
                "invoice_count": 1,
            },
            {
                "date": pd.Timestamp.now(tz="Asia/Colombo") - pd.Timedelta(days=4),
                "daily_quantity": 3.0,
                "invoice_count": 1,
            },
        ])


def test_m17_handles_mixed_timezone_demand_history():
    service = DynamicReorderService(
        adapter=MixedTimezoneDemandAdapter(),
        demand_service=DemandStub(),
        lead_time_service=LeadStub(),
        movement_service=MovementStub(),
    )
    result = service.recommend(
        None,
        business_id=1,
        horizon_days=30,
        service_level=0.95,
        inventory_id=101,
    )
    assert result["available"] is True
    assert result["recommendations"][0]["dynamic_reorder_point"] > 0
