-- SMEGROW subscription lifecycle and internal checkout metadata
-- Keeps the optimized schema at 40 tables: no payment table is added.

BEGIN;

ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS billing_cycle VARCHAR(20) NOT NULL DEFAULT 'MONTHLY';
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS next_billing_date DATE;
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS auto_renew BOOLEAN NOT NULL DEFAULT TRUE;
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS cancel_at_period_end BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS payment_status VARCHAR(30) NOT NULL DEFAULT 'PAID';
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS last_payment_transaction_id INTEGER;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fk_subscriptions_last_payment_transaction'
    ) THEN
        ALTER TABLE subscriptions
            ADD CONSTRAINT fk_subscriptions_last_payment_transaction
            FOREIGN KEY (last_payment_transaction_id)
            REFERENCES financial_transactions(transaction_id)
            ON DELETE SET NULL;
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS ix_subscriptions_next_billing_date ON subscriptions (next_billing_date);
CREATE INDEX IF NOT EXISTS ix_subscriptions_cancel_at_period_end ON subscriptions (cancel_at_period_end);
CREATE INDEX IF NOT EXISTS ix_subscriptions_payment_status ON subscriptions (payment_status);
CREATE INDEX IF NOT EXISTS ix_subscriptions_last_payment_transaction_id ON subscriptions (last_payment_transaction_id);

-- Give existing ACTIVE subscriptions a sensible next billing date where absent.
UPDATE subscriptions
SET next_billing_date = CASE
    WHEN billing_cycle = 'ANNUAL' THEN (start_date + INTERVAL '1 year')::date
    ELSE (start_date + INTERVAL '1 month')::date
END
WHERE status = 'ACTIVE' AND next_billing_date IS NULL;

COMMIT;
