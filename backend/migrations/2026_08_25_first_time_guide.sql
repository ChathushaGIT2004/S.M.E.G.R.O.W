-- SMEGROW 3.5 Learn SMEGROW + first-time role guide
ALTER TABLE business_users
    ADD COLUMN IF NOT EXISTS onboarding_completed BOOLEAN DEFAULT FALSE NOT NULL,
    ADD COLUMN IF NOT EXISTS onboarding_completed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS onboarding_version VARCHAR(20) DEFAULT '1' NOT NULL;

CREATE INDEX IF NOT EXISTS ix_business_users_onboarding_completed
    ON business_users (onboarding_completed);
