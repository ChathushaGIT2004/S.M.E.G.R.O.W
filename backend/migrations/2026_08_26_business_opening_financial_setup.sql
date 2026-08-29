-- SMEGROW V3.1 - guided business opening financial position
ALTER TABLE businesses ADD COLUMN IF NOT EXISTS opening_financial_profile JSONB;
ALTER TABLE businesses ADD COLUMN IF NOT EXISTS opening_financial_setup_completed BOOLEAN DEFAULT FALSE NOT NULL;
ALTER TABLE businesses ADD COLUMN IF NOT EXISTS opening_financial_setup_completed_at TIMESTAMPTZ;
CREATE INDEX IF NOT EXISTS ix_businesses_opening_setup_completed
    ON businesses (opening_financial_setup_completed);
