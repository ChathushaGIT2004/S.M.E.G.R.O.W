-- SMEGROW 3.3 - My Account + Business Administration restructure
-- Safe/idempotent additions. Existing user/business/payroll/request data is preserved.
ALTER TABLE users ADD COLUMN IF NOT EXISTS address VARCHAR(500);
ALTER TABLE users ADD COLUMN IF NOT EXISTS profile_image_url VARCHAR(1000);
