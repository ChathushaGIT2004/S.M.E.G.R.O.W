-- SMEGROW domain consolidation phase 2
-- Target: 45 -> 40 application tables while preserving API behavior/history.
-- Run after phase1 and after deploying code that understands the new columns.
BEGIN;

ALTER TABLE businesses ADD COLUMN IF NOT EXISTS accounting_config JSONB NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE businesses ADD COLUMN IF NOT EXISTS tax_profile JSONB NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE journal_entries ADD COLUMN IF NOT EXISTS event_type VARCHAR(80);
ALTER TABLE journal_entries ADD COLUMN IF NOT EXISTS event_status VARCHAR(30);
ALTER TABLE journal_entries ADD COLUMN IF NOT EXISTS event_metadata JSONB NOT NULL DEFAULT '{}'::jsonb;

-- 1) accounting_settings -> businesses.accounting_config
UPDATE businesses b
SET accounting_config = jsonb_strip_nulls(jsonb_build_object(
    'business_id', s.business_id,
    'cash_account_id', s.cash_account_id,
    'bank_account_id', s.bank_account_id,
    'accounts_receivable_account_id', s.accounts_receivable_account_id,
    'inventory_account_id', s.inventory_account_id,
    'fixed_asset_account_id', s.fixed_asset_account_id,
    'accumulated_depreciation_account_id', s.accumulated_depreciation_account_id,
    'accounts_payable_account_id', s.accounts_payable_account_id,
    'loan_payable_account_id', s.loan_payable_account_id,
    'tax_payable_account_id', s.tax_payable_account_id,
    'payroll_payable_account_id', s.payroll_payable_account_id,
    'owner_capital_account_id', s.owner_capital_account_id,
    'owner_drawings_account_id', s.owner_drawings_account_id,
    'sales_revenue_account_id', s.sales_revenue_account_id,
    'cogs_account_id', s.cogs_account_id,
    'operating_expense_account_id', s.operating_expense_account_id,
    'payroll_expense_account_id', s.payroll_expense_account_id,
    'depreciation_expense_account_id', s.depreciation_expense_account_id,
    'interest_expense_account_id', s.interest_expense_account_id,
    'gain_on_asset_disposal_account_id', s.gain_on_asset_disposal_account_id,
    'loss_on_asset_disposal_account_id', s.loss_on_asset_disposal_account_id,
    'created_by', s.created_by,
    'updated_by', s.updated_by
))
FROM accounting_settings s
WHERE b.business_id = s.business_id
  AND (b.accounting_config = '{}'::jsonb OR b.accounting_config IS NULL);

-- 2) accounting_events -> journal_entries event fields
UPDATE journal_entries j
SET event_type = COALESCE(j.event_type, e.event_type),
    event_status = COALESCE(j.event_status, e.status),
    event_metadata = CASE
        WHEN j.event_metadata IS NULL OR j.event_metadata = '{}'::jsonb
            THEN COALESCE(e.event_metadata, '{}'::jsonb)
        ELSE j.event_metadata
    END
FROM accounting_events e
WHERE e.journal_id = j.journal_id;

-- 3) report_runs -> activity_logs. Preserve old run id in payload for traceability.
INSERT INTO activity_logs (
    business_id, business_user_id, action_type, module_type, action_description,
    entity_id, entity_type, new_value, action_status, failure_reason, created_at
)
SELECT
    r.business_id, r.generated_by, 'REPORT_GENERATED', 'REPORTING',
    'Generated report: ' || r.report_name,
    r.template_id, CASE WHEN r.template_id IS NULL THEN 'REPORT' ELSE 'REPORT_TEMPLATE' END,
    jsonb_build_object(
        'legacy_run_id', r.run_id,
        'template_id', r.template_id,
        'report_name', r.report_name,
        'report_key', r.report_key,
        'configuration_snapshot', COALESCE(r.configuration_snapshot, '{}'::jsonb),
        'export_format', r.export_format,
        'status', r.status,
        'row_count', r.row_count,
        'error_message', r.error_message
    ),
    r.status, r.error_message, r.generated_at
FROM report_runs r
WHERE NOT EXISTS (
    SELECT 1 FROM activity_logs a
    WHERE a.action_type='REPORT_GENERATED'
      AND a.module_type='REPORTING'
      AND a.business_id=r.business_id
      AND (a.new_value->>'legacy_run_id')::int = r.run_id
);

-- 4) business_tax_registrations -> businesses.tax_profile.registrations
WITH grouped AS (
    SELECT business_id,
           jsonb_agg(jsonb_strip_nulls(jsonb_build_object(
                'registration_id', registration_id,
                'tax_id', tax_id,
                'registration_number', registration_number,
                'registration_date', registration_date,
                'effective_from', effective_from,
                'effective_to', effective_to,
                'filing_frequency', filing_frequency,
                'is_voluntary_registration', is_voluntary_registration,
                'status', status,
                'created_at', created_at,
                'updated_at', updated_at
           )) ORDER BY registration_id) AS registrations
    FROM business_tax_registrations
    GROUP BY business_id
)
UPDATE businesses b
SET tax_profile = jsonb_set(COALESCE(b.tax_profile, '{}'::jsonb), '{registrations}', g.registrations, true)
FROM grouped g
WHERE b.business_id = g.business_id;

CREATE INDEX IF NOT EXISTS ix_journal_entries_event_type ON journal_entries(event_type);
CREATE INDEX IF NOT EXISTS ix_journal_entries_event_status ON journal_entries(event_status);
CREATE UNIQUE INDEX IF NOT EXISTS uq_journal_event_source_idx
    ON journal_entries (business_id, reference_type, reference_id, event_type);

-- Drop only after all data above has been copied.
DROP TABLE IF EXISTS accounting_events;
DROP TABLE IF EXISTS accounting_settings;
DROP TABLE IF EXISTS report_runs;
DROP TABLE IF EXISTS business_tax_registrations;
DROP TABLE IF EXISTS tax_update_sources;

COMMIT;
