-- SMEGROW V1.9 - Ensure every inventory stock batch is stored on stock_movements.
-- Safe to run even if the V1.6/V1.7 migrations were already applied.

ALTER TABLE stock_movements
    ADD COLUMN IF NOT EXISTS selling_price NUMERIC(12,2) NULL,
    ADD COLUMN IF NOT EXISTS cost_breakdown JSONB NULL,
    ADD COLUMN IF NOT EXISTS total_batch_cost NUMERIC(14,2) NULL,
    ADD COLUMN IF NOT EXISTS pricing_snapshot JSONB NULL;

CREATE INDEX IF NOT EXISTS ix_stock_movements_inventory_date
    ON stock_movements (inventory_id, movement_date DESC, movement_id DESC);

COMMENT ON COLUMN stock_movements.selling_price IS
    'Selling price snapshot for this stock movement/batch.';
COMMENT ON COLUMN stock_movements.cost_breakdown IS
    'Detailed landed or production costs for an incoming stock batch.';
COMMENT ON COLUMN stock_movements.total_batch_cost IS
    'Total cost of the incoming stock batch.';
COMMENT ON COLUMN stock_movements.pricing_snapshot IS
    'Pricing calculator snapshot captured when the stock movement was saved.';
