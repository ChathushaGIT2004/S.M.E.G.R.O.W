-- SMEGROW 2.9 - Business branding, professional invoicing and product media
-- Safe/idempotent PostgreSQL migration. Existing data is preserved.

ALTER TABLE businesses ADD COLUMN IF NOT EXISTS legal_name VARCHAR(255);
ALTER TABLE businesses ADD COLUMN IF NOT EXISTS tax_id VARCHAR(100);
ALTER TABLE businesses ADD COLUMN IF NOT EXISTS currency VARCHAR(10) DEFAULT 'LKR';
ALTER TABLE businesses ADD COLUMN IF NOT EXISTS logo_url TEXT;
ALTER TABLE businesses ADD COLUMN IF NOT EXISTS branding JSONB;
ALTER TABLE businesses ADD COLUMN IF NOT EXISTS invoice_settings JSONB;
ALTER TABLE businesses ADD COLUMN IF NOT EXISTS bank_details JSONB;

ALTER TABLE sales_documents ADD COLUMN IF NOT EXISTS due_date DATE;
ALTER TABLE sales_documents ADD COLUMN IF NOT EXISTS payment_terms TEXT;
ALTER TABLE sales_documents ADD COLUMN IF NOT EXISTS business_snapshot JSONB;
ALTER TABLE sales_documents ADD COLUMN IF NOT EXISTS invoice_settings_snapshot JSONB;
ALTER TABLE sales_documents ADD COLUMN IF NOT EXISTS email_history JSONB;

ALTER TABLE sales_document_lines ADD COLUMN IF NOT EXISTS image_snapshot JSONB;

CREATE INDEX IF NOT EXISTS ix_sales_documents_due_date ON sales_documents(due_date);
