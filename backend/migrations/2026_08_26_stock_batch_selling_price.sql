-- SMEGROW V1.7 - selling price retained on every incoming stock batch
ALTER TABLE stock_movements
    ADD COLUMN IF NOT EXISTS selling_price NUMERIC(12,2) NULL;

-- Backfill where the original stock movement did not store a batch price.
-- Existing rows remain NULL if no reliable historic selling price is available.
COMMENT ON COLUMN stock_movements.selling_price IS
    'Selling price chosen for this incoming stock batch. Separate from the inventory current-price history.';
