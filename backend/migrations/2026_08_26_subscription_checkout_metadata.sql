-- SMEGROW subscription checkout provider metadata (idempotent)
BEGIN;
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS gateway_provider VARCHAR(30);
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS gateway_subscription_id VARCHAR(100);
ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS gateway_status VARCHAR(40);
CREATE INDEX IF NOT EXISTS ix_subscriptions_gateway_provider ON subscriptions (gateway_provider);
CREATE UNIQUE INDEX IF NOT EXISTS ux_subscriptions_gateway_subscription_id ON subscriptions (gateway_subscription_id) WHERE gateway_subscription_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_subscriptions_gateway_status ON subscriptions (gateway_status);
COMMIT;
