-- SMEGROW 3.4 professional reporting engine

CREATE TABLE IF NOT EXISTS report_templates (
    template_id SERIAL PRIMARY KEY,
    business_id INTEGER NOT NULL REFERENCES businesses(business_id) ON DELETE CASCADE,
    created_by INTEGER REFERENCES business_users(business_user_id) ON DELETE SET NULL,
    name VARCHAR(180) NOT NULL,
    description TEXT,
    domain VARCHAR(50) NOT NULL,
    configuration JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_shared BOOLEAN NOT NULL DEFAULT FALSE,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_report_templates_business_id ON report_templates(business_id);
CREATE INDEX IF NOT EXISTS ix_report_templates_created_by ON report_templates(created_by);
CREATE INDEX IF NOT EXISTS ix_report_templates_domain ON report_templates(domain);
CREATE INDEX IF NOT EXISTS ix_report_templates_status ON report_templates(status);

CREATE TABLE IF NOT EXISTS report_runs (
    run_id SERIAL PRIMARY KEY,
    business_id INTEGER NOT NULL REFERENCES businesses(business_id) ON DELETE CASCADE,
    template_id INTEGER REFERENCES report_templates(template_id) ON DELETE SET NULL,
    generated_by INTEGER REFERENCES business_users(business_user_id) ON DELETE SET NULL,
    report_name VARCHAR(180) NOT NULL,
    report_key VARCHAR(80) NOT NULL,
    configuration_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
    export_format VARCHAR(20) NOT NULL DEFAULT 'PREVIEW',
    status VARCHAR(20) NOT NULL DEFAULT 'SUCCESS',
    row_count INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_report_runs_business_id ON report_runs(business_id);
CREATE INDEX IF NOT EXISTS ix_report_runs_template_id ON report_runs(template_id);
CREATE INDEX IF NOT EXISTS ix_report_runs_generated_by ON report_runs(generated_by);
CREATE INDEX IF NOT EXISTS ix_report_runs_report_key ON report_runs(report_key);
CREATE INDEX IF NOT EXISTS ix_report_runs_status ON report_runs(status);
CREATE INDEX IF NOT EXISTS ix_report_runs_generated_at ON report_runs(generated_at);
