-- SMEGROW Smart Price Calculator / detailed stock costing
ALTER TABLE stock_movements
    ADD COLUMN IF NOT EXISTS cost_breakdown JSONB NULL,
    ADD COLUMN IF NOT EXISTS total_batch_cost NUMERIC(14,2) NULL,
    ADD COLUMN IF NOT EXISTS pricing_snapshot JSONB NULL;

COMMENT ON COLUMN stock_movements.cost_breakdown IS 'Detailed costs entered for an incoming stock batch (material, labour, utilities, transport, packaging, etc.).';
COMMENT ON COLUMN stock_movements.pricing_snapshot IS 'Cost-based pricing snapshot saved when the batch is received. Peer benchmark data is not persisted here.';
