-- SMEGROW V4.3 - System Administrator platform identity
-- Adds no new table and does not expose business operational data.
BEGIN;
ALTER TABLE users
    ADD COLUMN IF NOT EXISTS account_type VARCHAR(30) NOT NULL DEFAULT 'USER';
CREATE INDEX IF NOT EXISTS ix_users_account_type ON users (account_type);
UPDATE users SET account_type = 'USER' WHERE account_type IS NULL;
COMMIT;
