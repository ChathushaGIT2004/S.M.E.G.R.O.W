-- SMEGROW V2.5: preserve both retail and wholesale selling prices per stock batch.
ALTER TABLE stock_movements
    ADD COLUMN IF NOT EXISTS wholesale_price NUMERIC(12,2);

CREATE INDEX IF NOT EXISTS ix_stock_movements_inventory_date
    ON stock_movements (inventory_id, movement_date DESC, movement_id DESC);
