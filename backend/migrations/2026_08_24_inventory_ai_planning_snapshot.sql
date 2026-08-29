-- SMEGROW 2.7: latest AI planning snapshot on inventories
-- Safe to run repeatedly on PostgreSQL. current_stock is intentionally untouched.

ALTER TABLE inventories ADD COLUMN IF NOT EXISTS average_daily_demand NUMERIC(14,4);
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS predicted_daily_demand NUMERIC(14,4);
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS event_adjusted_daily_demand NUMERIC(14,4);
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS demand_variability NUMERIC(14,4);
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS dynamic_reorder_level INTEGER;
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS safety_stock INTEGER;
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS target_stock INTEGER;
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS event_target_stock INTEGER;
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS recommended_order_quantity INTEGER;
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS event_stock_adjustment INTEGER;
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS predicted_lead_time_days NUMERIC(10,2);
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS stock_cover_days NUMERIC(12,2);
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS movement_class VARCHAR(30);
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS inventory_ai_status VARCHAR(40);
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS ai_confidence NUMERIC(7,5);
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS next_event_name VARCHAR(255);
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS next_event_date DATE;
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS suggested_order_date DATE;
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS ai_metrics JSONB;
ALTER TABLE inventories ADD COLUMN IF NOT EXISTS ai_metrics_updated_at TIMESTAMPTZ;
CREATE INDEX IF NOT EXISTS ix_inventories_movement_class ON inventories (movement_class);
CREATE INDEX IF NOT EXISTS ix_inventories_inventory_ai_status ON inventories (inventory_ai_status);
