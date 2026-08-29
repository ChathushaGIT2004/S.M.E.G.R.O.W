-- SMEGROW V4.2 Subscription Schema Repair
-- Safe to run multiple times on PostgreSQL.
-- Adds only missing columns/indexes/constraint; preserves existing data.

BEGIN;

ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS billing_cycle VARCHAR(20) NOT NULL DEFAULT 'MONTHLY';
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS next_billing_date DATE;
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS auto_renew BOOLEAN NOT NULL DEFAULT TRUE;
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS cancel_at_period_end BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS payment_status VARCHAR(30) NOT NULL DEFAULT 'PAID';
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS last_payment_transaction_id INTEGER;

-- Internal SMEGROW checkout metadata. These do not mean a real external gateway is enabled.
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS gateway_provider VARCHAR(30);
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS gateway_subscription_id VARCHAR(100);
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS gateway_status VARCHAR(40);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'fk_subscriptions_last_payment_transaction'
    ) THEN
        ALTER TABLE subscriptions
            ADD CONSTRAINT fk_subscriptions_last_payment_transaction
            FOREIGN KEY (last_payment_transaction_id)
            REFERENCES financial_transactions(transaction_id)
            ON DELETE SET NULL;
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS ix_subscriptions_next_billing_date
    ON subscriptions (next_billing_date);
CREATE INDEX IF NOT EXISTS ix_subscriptions_cancel_at_period_end
    ON subscriptions (cancel_at_period_end);
CREATE INDEX IF NOT EXISTS ix_subscriptions_payment_status
    ON subscriptions (payment_status);
CREATE INDEX IF NOT EXISTS ix_subscriptions_last_payment_transaction_id
    ON subscriptions (last_payment_transaction_id);
CREATE INDEX IF NOT EXISTS ix_subscriptions_gateway_provider
    ON subscriptions (gateway_provider);
CREATE UNIQUE INDEX IF NOT EXISTS ux_subscriptions_gateway_subscription_id
    ON subscriptions (gateway_subscription_id)
    WHERE gateway_subscription_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_subscriptions_gateway_status
    ON subscriptions (gateway_status);

UPDATE subscriptions
SET next_billing_date = CASE
    WHEN UPPER(COALESCE(billing_cycle, 'MONTHLY')) = 'ANNUAL'
        THEN (start_date + INTERVAL '1 year')::date
    ELSE (start_date + INTERVAL '1 month')::date
END
WHERE status = 'ACTIVE'
  AND next_billing_date IS NULL;

COMMIT;

-- Verification
SELECT column_name, data_type, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'subscriptions'
ORDER BY ordinal_position;
