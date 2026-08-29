-- SMEGROW 3.2 Business Administration
-- Safe upgrade for an existing PostgreSQL database.

ALTER TABLE users ADD COLUMN IF NOT EXISTS phone VARCHAR(60);

ALTER TABLE business_users ADD COLUMN IF NOT EXISTS is_primary_owner BOOLEAN DEFAULT FALSE NOT NULL;
ALTER TABLE business_users ADD COLUMN IF NOT EXISTS invited_by INTEGER;
ALTER TABLE business_users ADD COLUMN IF NOT EXISTS invited_at TIMESTAMPTZ;
ALTER TABLE business_users ADD COLUMN IF NOT EXISTS accepted_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS ix_business_users_is_primary_owner ON business_users (is_primary_owner);
CREATE INDEX IF NOT EXISTS ix_business_users_invited_by ON business_users (invited_by);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fk_business_users_invited_by'
    ) THEN
        ALTER TABLE business_users
        ADD CONSTRAINT fk_business_users_invited_by
        FOREIGN KEY (invited_by) REFERENCES business_users(business_user_id) ON DELETE SET NULL;
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS business_invitations (
    invitation_id SERIAL PRIMARY KEY,
    business_id INTEGER NOT NULL REFERENCES businesses(business_id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    business_user_id INTEGER REFERENCES business_users(business_user_id) ON DELETE SET NULL,
    invited_by INTEGER REFERENCES business_users(business_user_id) ON DELETE SET NULL,
    name VARCHAR(200) NOT NULL,
    email VARCHAR(320) NOT NULL,
    phone VARCHAR(60),
    role VARCHAR(30) NOT NULL,
    permission_profile VARCHAR(60),
    permission_overrides JSONB NOT NULL DEFAULT '{}'::jsonb,
    member_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    token_hash VARCHAR(64) NOT NULL UNIQUE,
    status VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    expires_at TIMESTAMPTZ NOT NULL,
    accepted_at TIMESTAMPTZ,
    cancelled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_business_invitations_business_id ON business_invitations (business_id);
CREATE INDEX IF NOT EXISTS ix_business_invitations_email ON business_invitations (email);
CREATE INDEX IF NOT EXISTS ix_business_invitations_status ON business_invitations (status);
CREATE INDEX IF NOT EXISTS ix_business_invitations_token_hash ON business_invitations (token_hash);

-- Existing OWNER memberships: if a business has no primary owner yet, mark the
-- earliest owner as primary.
UPDATE business_users bu
SET is_primary_owner = TRUE
WHERE bu.business_user_id IN (
    SELECT MIN(o.business_user_id)
    FROM business_users o
    WHERE UPPER(o.role) = 'OWNER'
      AND NOT EXISTS (
          SELECT 1
          FROM business_users p
          WHERE p.business_id = o.business_id
            AND p.is_primary_owner = TRUE
      )
    GROUP BY o.business_id
);

UPDATE business_users
SET accepted_at = COALESCE(accepted_at, created_at)
WHERE UPPER(status) = 'ACTIVE';
