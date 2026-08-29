-- ============================================================================
-- SMEGROW 2.6 OPTIMIZED - CONNECTED TEST DATA SEED
-- Target schema: 40-table optimized PostgreSQL database
-- TEST DATABASE ONLY: this script clears all existing rows in the 40 SMEGROW tables.
--
-- Known login created by this seed:
--   Email:    owner@smegrow.test
--   Password: Test@12345
--
-- Notes:
--   * 10 records are inserted into every table.
--   * journal_lines intentionally receives 20 rows (2 per journal) so all 10
--     journal entries remain valid double-entry accounting records.
--   * Main demo business = business_id 1 (SMEGROW Spice Demo).
-- ============================================================================

BEGIN;

-- --------------------------------------------------------------------------
-- RESET TEST DATA
-- --------------------------------------------------------------------------
TRUNCATE TABLE
    activity_logs,
    ai_model_runs,
    ai_insights,
    notifications,
    report_templates,
    tax_update_candidates,
    tax_calculations,
    tax_payment_records,
    tax_rule_versions,
    tax_rate_versions,
    taxes,
    journal_lines,
    journal_entries,
    general_ledgers,
    payrolls,
    request_logs,
    expenses,
    loans,
    assets,
    financial_transactions,
    customer_interactions,
    customer_segment_members,
    customer_segments,
    sales_document_lines,
    sales_documents,
    customers,
    stock_movements,
    supplier_purchase_order_lines,
    supplier_purchase_orders,
    suppliers,
    inventories,
    subscriptions,
    subscription_plans,
    otp_verifications,
    auth_sessions,
    auth_credentials,
    business_invitations,
    business_users,
    businesses,
    users
RESTART IDENTITY CASCADE;

-- --------------------------------------------------------------------------
-- 1. USERS (10)
-- --------------------------------------------------------------------------
INSERT INTO users
(user_id, name, nic, dob, email, phone, address, bank_acc_no, status)
SELECT
    i,
    CASE WHEN i = 1 THEN 'SMEGROW Demo Owner' ELSE 'Demo Employee ' || i END,
    'TESTNIC' || LPAD(i::text, 4, '0'),
    DATE '1990-01-01' + (i * 365),
    CASE WHEN i = 1 THEN 'owner@smegrow.test' ELSE 'employee' || i || '@smegrow.test' END,
    '077100' || LPAD(i::text, 4, '0'),
    i || ' Demo Road, Colombo, Sri Lanka',
    'TEST-BANK-' || LPAD(i::text, 4, '0'),
    'ACTIVE'
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 2. BUSINESSES (10)
-- --------------------------------------------------------------------------
INSERT INTO businesses
(
    business_id, name, registration_no, address, contact_number, email, website,
    industry, legal_name, tax_id, currency, branding, invoice_settings,
    bank_details, accounting_config, tax_profile, opening_financial_profile,
    opening_financial_setup_completed, opening_financial_setup_completed_at,
    status
)
SELECT
    i,
    CASE WHEN i = 1 THEN 'SMEGROW Spice Demo' ELSE 'Peer SME Business ' || i END,
    'SME-TEST-' || LPAD(i::text, 4, '0'),
    i || ' Business Street, Western Province, Sri Lanka',
    '011200' || LPAD(i::text, 4, '0'),
    'business' || i || '@smegrow.test',
    'https://example.com/business-' || i,
    CASE WHEN i = 1 THEN 'SPICE_MANUFACTURING' ELSE 'RETAIL' END,
    CASE WHEN i = 1 THEN 'SMEGROW Spice Demo (Pvt) Ltd' ELSE 'Peer SME Business ' || i END,
    'TIN-TEST-' || LPAD(i::text, 4, '0'),
    'LKR',
    jsonb_build_object('primary_color','#2468aa','tagline','Connected SMEGROW test business'),
    jsonb_build_object('prefix','INV','payment_terms_days',30,'show_logo',true),
    jsonb_build_object('bank','Demo Bank','branch','Colombo','account','000' || i::text),
    CASE WHEN i = 1 THEN jsonb_build_object(
        'cash_account_id',1,
        'bank_account_id',2,
        'accounts_receivable_account_id',3,
        'inventory_account_id',4,
        'fixed_asset_account_id',5,
        'accounts_payable_account_id',6,
        'loan_payable_account_id',7,
        'owner_capital_account_id',8,
        'sales_revenue_account_id',9,
        'operating_expense_account_id',10
    ) ELSE '{}'::jsonb END,
    CASE WHEN i = 1 THEN jsonb_build_object(
        'registrations', jsonb_build_array(jsonb_build_object('tax_id',1,'registration_number','VAT-DEMO-001','status','ACTIVE')),
        'vat_registered',true
    ) ELSE '{}'::jsonb END,
    CASE WHEN i = 1 THEN jsonb_build_object(
        'opening_date','2026-01-01',
        'cash',100000,
        'bank',400000,
        'inventory',300000,
        'assets',700000,
        'liabilities',500000,
        'owner_capital',1000000,
        'equity',1000000
    ) ELSE NULL END,
    (i = 1),
    CASE WHEN i = 1 THEN TIMESTAMPTZ '2026-01-01 09:00:00+05:30' ELSE NULL END,
    'ACTIVE'
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 3. BUSINESS USERS (10) - all attached to the main demo business
-- --------------------------------------------------------------------------
INSERT INTO business_users
(
    business_user_id, user_id, business_id, role, is_primary_owner,
    onboarding_completed, onboarding_completed_at, onboarding_version,
    employment_type, permission_profile, role_data, permission_overrides,
    joined_date, status
)
SELECT
    i,
    i,
    1,
    CASE WHEN i = 1 THEN 'OWNER' ELSE 'EMPLOYEE' END,
    (i = 1),
    true,
    TIMESTAMPTZ '2026-01-02 09:00:00+05:30',
    '1',
    CASE WHEN i = 1 THEN NULL ELSE 'FULL_TIME' END,
    CASE WHEN i = 1 THEN NULL ELSE 'STANDARD_EMPLOYEE' END,
    CASE WHEN i = 1 THEN '{}'::jsonb ELSE jsonb_build_object(
        'job_title', CASE WHEN i % 3 = 0 THEN 'Sales Assistant' WHEN i % 3 = 1 THEN 'Store Assistant' ELSE 'Production Assistant' END,
        'basic_salary', 45000 + i * 1500,
        'overtime_rate', 350,
        'working_days_per_week', 5
    ) END,
    '{}'::jsonb,
    DATE '2026-01-01' + i,
    'ACTIVE'
FROM generate_series(1,10) AS g(i);

UPDATE businesses
SET created_by = 1, updated_by = 1
WHERE business_id = 1;

-- --------------------------------------------------------------------------
-- 4. BUSINESS INVITATIONS (10)
-- --------------------------------------------------------------------------
INSERT INTO business_invitations
(
    invitation_id, business_id, invited_by, name, email, phone, role,
    permission_profile, permission_overrides, member_data, token_hash,
    status, expires_at
)
SELECT
    i, 1, 1,
    'Prospective Staff ' || i,
    'invite' || i || '@smegrow.test',
    '071900' || LPAD(i::text,4,'0'),
    'EMPLOYEE',
    'STANDARD_EMPLOYEE',
    '{}'::jsonb,
    jsonb_build_object('employment_type','FULL_TIME','note','Seed invitation ' || i),
    md5('smegrow-invitation-' || i::text) || md5('token-' || i::text),
    CASE WHEN i <= 7 THEN 'PENDING' ELSE 'EXPIRED' END,
    TIMESTAMPTZ '2026-12-31 23:59:59+05:30'
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 5. AUTH CREDENTIALS (10)
-- Password for all users: Test@12345
-- --------------------------------------------------------------------------
INSERT INTO auth_credentials
(
    credential_id, user_id, password_hash, password_salt,
    is_primary, is_verified, failed_login_attempt
)
SELECT
    i,
    i,
    '$argon2id$v=19$m=65536,t=3,p=4$xIfwsxdVC78nVJq3Z8AF7w$EyOQlftl6ZEGWiun1qXRRhIbbXBA4MLY7kDGgIajw5Y',
    NULL,
    true,
    true,
    0
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 6. AUTH SESSIONS (10)
-- --------------------------------------------------------------------------
INSERT INTO auth_sessions
(
    session_id, user_id, selected_business_user_id, token_hash,
    login_method, session_type, is_temporary, temporary_reason,
    is_active, expires_at, last_seen_at, ip_address, device_info
)
SELECT
    i,
    i,
    i,
    md5('session-a-' || i::text) || md5('session-b-' || i::text),
    'PASSWORD',
    'BUSINESS',
    false,
    NULL,
    true,
    NOW() + INTERVAL '30 days',
    NOW(),
    '127.0.0.' || i,
    jsonb_build_object('browser','Seed Browser','device','Desktop','seed',true)
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 7. OTP VERIFICATIONS (10)
-- --------------------------------------------------------------------------
INSERT INTO otp_verifications
(
    otp_id, user_id, verification_type, destination, otp_hash,
    failed_attempts, max_attempts, is_verified, is_used,
    expires_at, verified_at
)
SELECT
    i,
    i,
    'EMAIL_VERIFICATION',
    CASE WHEN i = 1 THEN 'owner@smegrow.test' ELSE 'employee' || i || '@smegrow.test' END,
    md5('otp-' || i::text),
    0,
    5,
    true,
    true,
    NOW() + INTERVAL '1 day',
    NOW()
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 8. SUBSCRIPTION PLANS (10)
-- Realistic SMEGROW plans with feature limits, AI entitlements and pricing.
-- The first four names intentionally match ml/core/subscription_policy.py.
-- --------------------------------------------------------------------------
INSERT INTO subscription_plans
(plan_id, plan_name, plan_description, planfeatures, planpricing)
VALUES
(
  1,
  'FREE',
  'Free plan for a very small business evaluating SMEGROW.',
  '{
    "inventory": true,
    "sales": true,
    "customers": true,
    "suppliers": true,
    "accounting": true,
    "reports": true,
    "payroll": false,
    "tax": false,
    "data_import": true,
    "data_export": false,
    "max_users": 1,
    "max_inventory_items": 100,
    "max_customers": 100,
    "ai_models": ["MODEL_2"],
    "ai_insights": ["SALES_FORECAST", "BUSINESS_SCORE", "FINANCIAL_ANOMALY", "EXTERNAL_RISK"]
  }'::jsonb,
  '{"currency":"LKR","billing_cycle":"NONE","monthly_lkr":0,"annual_lkr":0,"trial_days":0,"annual_discount_percent":0}'::jsonb
),
(
  2,
  'BASIC',
  'Basic monthly plan for a small owner-managed SME.',
  '{
    "inventory": true,
    "sales": true,
    "customers": true,
    "suppliers": true,
    "accounting": true,
    "reports": true,
    "payroll": true,
    "tax": false,
    "data_import": true,
    "data_export": true,
    "max_users": 3,
    "max_inventory_items": 500,
    "max_customers": 1000,
    "ai_models": ["MODEL_2"],
    "ai_insights": ["SALES_FORECAST", "BUSINESS_SCORE", "FINANCIAL_ANOMALY", "EXTERNAL_RISK", "DEMAND_FORECAST", "FEEDBACK_SENTIMENT"]
  }'::jsonb,
  '{"currency":"LKR","billing_cycle":"MONTHLY","monthly_lkr":1500,"annual_lkr":15000,"trial_days":14,"annual_discount_percent":16.67}'::jsonb
),
(
  3,
  'STANDARD',
  'Standard monthly plan with broader operational and AI capability.',
  '{
    "inventory": true,
    "sales": true,
    "customers": true,
    "suppliers": true,
    "accounting": true,
    "reports": true,
    "payroll": true,
    "tax": true,
    "data_import": true,
    "data_export": true,
    "advanced_reports": true,
    "max_users": 8,
    "max_inventory_items": 2500,
    "max_customers": 10000,
    "ai_models": ["MODEL_2", "MODEL_3", "MODEL_4", "MODEL_6"],
    "ai_insights": ["SALES_FORECAST", "BUSINESS_SCORE", "FINANCIAL_ANOMALY", "EXTERNAL_RISK", "DEMAND_FORECAST", "FEEDBACK_SENTIMENT", "STOCK_RECOMMENDATION"]
  }'::jsonb,
  '{"currency":"LKR","billing_cycle":"MONTHLY","monthly_lkr":3000,"annual_lkr":30000,"trial_days":14,"annual_discount_percent":16.67}'::jsonb
),
(
  4,
  'PREMIUM',
  'Premium monthly plan with all SMEGROW AI forecasting capabilities.',
  '{
    "inventory": true,
    "sales": true,
    "customers": true,
    "suppliers": true,
    "accounting": true,
    "reports": true,
    "payroll": true,
    "tax": true,
    "data_import": true,
    "data_export": true,
    "advanced_reports": true,
    "priority_ai": true,
    "max_users": 25,
    "max_inventory_items": 10000,
    "max_customers": 50000,
    "ai_models": ["MODEL_2", "MODEL_3", "MODEL_4", "MODEL_5", "MODEL_6"],
    "ai_insights": ["SALES_FORECAST", "BUSINESS_SCORE", "FINANCIAL_ANOMALY", "EXTERNAL_RISK", "DEMAND_FORECAST", "FEEDBACK_SENTIMENT", "STOCK_RECOMMENDATION"]
  }'::jsonb,
  '{"currency":"LKR","billing_cycle":"MONTHLY","monthly_lkr":5000,"annual_lkr":50000,"trial_days":14,"annual_discount_percent":16.67}'::jsonb
),
(
  5,
  'BASIC Annual',
  'Annual Basic plan used to test annual pricing display.',
  '{"inventory":true,"sales":true,"customers":true,"suppliers":true,"accounting":true,"reports":true,"payroll":true,"tax":false,"data_import":true,"data_export":true,"max_users":3,"max_inventory_items":500,"max_customers":1000,"ai_models":["MODEL_2"],"ai_insights":["SALES_FORECAST","BUSINESS_SCORE","FINANCIAL_ANOMALY","EXTERNAL_RISK","DEMAND_FORECAST","FEEDBACK_SENTIMENT"]}'::jsonb,
  '{"currency":"LKR","billing_cycle":"ANNUAL","monthly_lkr":1500,"annual_lkr":15000,"trial_days":14,"annual_discount_percent":16.67}'::jsonb
),
(
  6,
  'STANDARD Annual',
  'Annual Standard plan used to test yearly subscription selection.',
  '{"inventory":true,"sales":true,"customers":true,"suppliers":true,"accounting":true,"reports":true,"payroll":true,"tax":true,"data_import":true,"data_export":true,"advanced_reports":true,"max_users":8,"max_inventory_items":2500,"max_customers":10000,"ai_models":["MODEL_2","MODEL_3","MODEL_4","MODEL_6"],"ai_insights":["SALES_FORECAST","BUSINESS_SCORE","FINANCIAL_ANOMALY","EXTERNAL_RISK","DEMAND_FORECAST","FEEDBACK_SENTIMENT","STOCK_RECOMMENDATION"]}'::jsonb,
  '{"currency":"LKR","billing_cycle":"ANNUAL","monthly_lkr":3000,"annual_lkr":30000,"trial_days":14,"annual_discount_percent":16.67}'::jsonb
),
(
  7,
  'PREMIUM Annual',
  'Annual Premium plan with full AI forecasting entitlement.',
  '{"inventory":true,"sales":true,"customers":true,"suppliers":true,"accounting":true,"reports":true,"payroll":true,"tax":true,"data_import":true,"data_export":true,"advanced_reports":true,"priority_ai":true,"max_users":25,"max_inventory_items":10000,"max_customers":50000,"ai_models":["MODEL_2","MODEL_3","MODEL_4","MODEL_5","MODEL_6"],"ai_insights":["SALES_FORECAST","BUSINESS_SCORE","FINANCIAL_ANOMALY","EXTERNAL_RISK","DEMAND_FORECAST","FEEDBACK_SENTIMENT","STOCK_RECOMMENDATION"]}'::jsonb,
  '{"currency":"LKR","billing_cycle":"ANNUAL","monthly_lkr":5000,"annual_lkr":50000,"trial_days":14,"annual_discount_percent":16.67}'::jsonb
),
(
  8,
  'PREMIUM Promotional',
  'Promotional Premium plan for pricing and campaign testing.',
  '{"inventory":true,"sales":true,"customers":true,"suppliers":true,"accounting":true,"reports":true,"payroll":true,"tax":true,"data_import":true,"data_export":true,"advanced_reports":true,"priority_ai":true,"max_users":25,"max_inventory_items":10000,"max_customers":50000,"ai_models":["MODEL_2","MODEL_3","MODEL_4","MODEL_5","MODEL_6"],"ai_insights":["SALES_FORECAST","BUSINESS_SCORE","FINANCIAL_ANOMALY","EXTERNAL_RISK","DEMAND_FORECAST","FEEDBACK_SENTIMENT","STOCK_RECOMMENDATION"]}'::jsonb,
  '{"currency":"LKR","billing_cycle":"MONTHLY","monthly_lkr":4000,"annual_lkr":40000,"trial_days":30,"annual_discount_percent":16.67,"promotion":"SEED_DEMO"}'::jsonb
),
(
  9,
  'STANDARD Academic Demo',
  'Standard-level demo plan for academic testing.',
  '{"inventory":true,"sales":true,"customers":true,"suppliers":true,"accounting":true,"reports":true,"payroll":true,"tax":true,"data_import":true,"data_export":true,"advanced_reports":true,"max_users":12,"max_inventory_items":3000,"max_customers":12000,"ai_models":["MODEL_2","MODEL_3","MODEL_4","MODEL_6"],"ai_insights":["SALES_FORECAST","BUSINESS_SCORE","FINANCIAL_ANOMALY","EXTERNAL_RISK","DEMAND_FORECAST","FEEDBACK_SENTIMENT","STOCK_RECOMMENDATION"]}'::jsonb,
  '{"currency":"LKR","billing_cycle":"MONTHLY","monthly_lkr":2500,"annual_lkr":25000,"trial_days":30,"annual_discount_percent":16.67}'::jsonb
),
(
  10,
  'PREMIUM Enterprise Demo',
  'Large test plan used for limits and feature-gating demonstrations.',
  '{"inventory":true,"sales":true,"customers":true,"suppliers":true,"accounting":true,"reports":true,"payroll":true,"tax":true,"data_import":true,"data_export":true,"advanced_reports":true,"priority_ai":true,"max_users":100,"max_inventory_items":50000,"max_customers":250000,"ai_models":["MODEL_2","MODEL_3","MODEL_4","MODEL_5","MODEL_6"],"ai_insights":["SALES_FORECAST","BUSINESS_SCORE","FINANCIAL_ANOMALY","EXTERNAL_RISK","DEMAND_FORECAST","FEEDBACK_SENTIMENT","STOCK_RECOMMENDATION"]}'::jsonb,
  '{"currency":"LKR","billing_cycle":"ANNUAL","monthly_lkr":10000,"annual_lkr":100000,"trial_days":30,"annual_discount_percent":16.67}'::jsonb
);

-- --------------------------------------------------------------------------
-- 9. SUBSCRIPTIONS (10)
-- Connected scenarios for the real subscription service:
--   business 1: BASIC -> STANDARD -> PREMIUM (current ACTIVE)
--   business 2: FREE ACTIVE
--   business 3: BASIC ACTIVE
--   business 4: STANDARD ACTIVE
--   business 5: PREMIUM CANCELLED
--   business 6: STANDARD -> PREMIUM (current ACTIVE)
--   business 7: BASIC CANCELLED
--   businesses 8-10: no subscription, useful for activation testing
-- Supported service statuses are ACTIVE, CHANGED and CANCELLED.
-- --------------------------------------------------------------------------
INSERT INTO subscriptions
(subscription_id, business_id, plan_id, start_date, end_date, status, created_by, updated_by)
VALUES
(1, 1, 2, DATE '2026-01-01', DATE '2026-03-01', 'CHANGED',   1, 1),
(2, 1, 3, DATE '2026-03-01', DATE '2026-06-01', 'CHANGED',   1, 1),
(3, 1, 4, DATE '2026-06-01', NULL,              'ACTIVE',    1, 1),
(4, 2, 1, DATE '2026-01-01', NULL,              'ACTIVE', NULL, NULL),
(5, 3, 2, DATE '2026-02-01', NULL,              'ACTIVE', NULL, NULL),
(6, 4, 3, DATE '2026-02-15', NULL,              'ACTIVE', NULL, NULL),
(7, 5, 4, DATE '2026-01-15', DATE '2026-07-15', 'CANCELLED', NULL, NULL),
(8, 6, 3, DATE '2026-01-01', DATE '2026-05-01', 'CHANGED',   NULL, NULL),
(9, 6, 4, DATE '2026-05-01', NULL,              'ACTIVE',    NULL, NULL),
(10,7, 2, DATE '2026-04-01', DATE '2026-08-05', 'CANCELLED', NULL, NULL);

-- --------------------------------------------------------------------------
-- 10. CUSTOMERS (10)
-- --------------------------------------------------------------------------
INSERT INTO customers
(customer_id, business_id, customer_name, contact_number, address, email, status, created_by, updated_by)
SELECT
    i, 1,
    'Demo Customer ' || i,
    '075500' || LPAD(i::text,4,'0'),
    i || ' Customer Lane, Colombo',
    'customer' || i || '@example.test',
    'ACTIVE', 1, 1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 11. CUSTOMER SEGMENTS (10)
-- --------------------------------------------------------------------------
INSERT INTO customer_segments
(segment_id, business_id, name, description, status, created_by, updated_by)
SELECT
    i, 1,
    CASE i
      WHEN 1 THEN 'VIP'
      WHEN 2 THEN 'Wholesale'
      WHEN 3 THEN 'Retail'
      WHEN 4 THEN 'Frequent Buyers'
      WHEN 5 THEN 'New Customers'
      ELSE 'Test Segment ' || i
    END,
    'Connected test customer segment ' || i,
    'ACTIVE', 1, 1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 12. CUSTOMER SEGMENT MEMBERS (10)
-- --------------------------------------------------------------------------
INSERT INTO customer_segment_members
(membership_id, business_id, segment_id, customer_id, created_by)
SELECT i, 1, i, i, 1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 13. SUPPLIERS (10)
-- --------------------------------------------------------------------------
INSERT INTO suppliers
(
    supplier_id, business_id, supplier_name, category, contact_person,
    contact_number, email, address, status, created_by, updated_by
)
SELECT
    i, 1,
    'Demo Supplier ' || i,
    CASE WHEN i <= 5 THEN 'RAW_MATERIAL' ELSE 'PACKAGING' END,
    'Supplier Contact ' || i,
    '076600' || LPAD(i::text,4,'0'),
    'supplier' || i || '@example.test',
    i || ' Supplier Road, Colombo',
    'ACTIVE', 1, 1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 14. INVENTORIES (10)
-- --------------------------------------------------------------------------
INSERT INTO inventories
(
    inventory_id, business_id, inventory_type, name, description, serial_number,
    current_stock, reorder_level, average_daily_demand, predicted_daily_demand,
    event_adjusted_daily_demand, demand_variability, dynamic_reorder_level,
    safety_stock, target_stock, recommended_order_quantity,
    predicted_lead_time_days, stock_cover_days, movement_class,
    inventory_ai_status, ai_confidence, price, images, ai_metrics,
    ai_metrics_updated_at, status, created_by, updated_by
)
SELECT
    i, 1,
    CASE WHEN i <= 8 THEN 'PRODUCT' ELSE 'RAW_MATERIAL' END,
    CASE i
      WHEN 1 THEN 'Chilli Powder 100g'
      WHEN 2 THEN 'Chilli Pieces 100g'
      WHEN 3 THEN 'Curry Powder 100g'
      WHEN 4 THEN 'Roasted Curry Powder 100g'
      WHEN 5 THEN 'Pepper Powder 100g'
      WHEN 6 THEN 'Turmeric Powder 100g'
      WHEN 7 THEN 'Chilli Powder 250g'
      WHEN 8 THEN 'Curry Powder 250g'
      WHEN 9 THEN 'Raw Dried Chilli'
      WHEN 10 THEN 'Packaging Pouches'
    END,
    'Connected test inventory item ' || i,
    'SKU-' || LPAD(i::text,4,'0'),
    100 + i * 10,
    20 + i,
    4.0 + i * 0.25,
    4.5 + i * 0.25,
    5.0 + i * 0.25,
    1.0 + i * 0.1,
    25 + i,
    10 + i,
    140 + i * 5,
    30 + i,
    3.0 + (i % 4),
    20.0 + i,
    CASE WHEN i <= 3 THEN 'FAST_MOVING' WHEN i <= 7 THEN 'NORMAL' ELSE 'SLOW_MOVING' END,
    CASE WHEN i IN (9,10) THEN 'NEEDS_ATTENTION' ELSE 'HEALTHY' END,
    0.80 + i * 0.01,
    jsonb_build_object(
        'current', jsonb_build_object(
            'selling_price', 350 + i * 40,
            'wholesale_price', 320 + i * 35,
            'cost_price', 220 + i * 25,
            'currency','LKR',
            'from','2026-01-01'
        ),
        'history','[]'::jsonb
    ),
    '[]'::jsonb,
    jsonb_build_object('seed',true,'model','M18','recommended_order_quantity',30+i),
    NOW(),
    'ACTIVE', 1, 1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 15. SUPPLIER PURCHASE ORDERS (10)
-- --------------------------------------------------------------------------
INSERT INTO supplier_purchase_orders
(
    purchase_order_id, business_id, supplier_id, order_date,
    expected_delivery_date, actual_delivery_date, status,
    total_amount, notes, created_by, updated_by
)
SELECT
    i, 1, i,
    DATE '2026-06-01' + i,
    DATE '2026-06-05' + i,
    DATE '2026-06-04' + i,
    'RECEIVED',
    (50 + i * 5) * (180 + i * 20),
    'Connected purchase order ' || i,
    1, 1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 16. SUPPLIER PURCHASE ORDER LINES (10)
-- --------------------------------------------------------------------------
INSERT INTO supplier_purchase_order_lines
(line_id, purchase_order_id, inventory_id, ordered_quantity, received_quantity, unit_cost)
SELECT
    i, i, i,
    50 + i * 5,
    50 + i * 5,
    180 + i * 20
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 17. STOCK MOVEMENTS (10) - each movement is also a received batch
-- --------------------------------------------------------------------------
INSERT INTO stock_movements
(
    movement_id, inventory_id, movement_type, source_type, stock_amount,
    available_stock, unit_cost, selling_price, wholesale_price,
    cost_breakdown, total_batch_cost, pricing_snapshot,
    reference_type, reference_id, movement_date, supplier_id,
    remarks, created_by, updated_by
)
SELECT
    i, i,
    'IN',
    'STOCK_BATCH',
    50 + i * 5,
    50 + i * 5,
    180 + i * 20,
    350 + i * 40,
    320 + i * 35,
    jsonb_build_object(
        'purchase_raw_material', (180 + i * 20) * (50 + i * 5),
        'transport', 1500 + i * 100,
        'packaging', 1000 + i * 50,
        'labour', 2000 + i * 100
    ),
    ((180 + i * 20) * (50 + i * 5)) + (4500 + i * 250),
    jsonb_build_object(
        'retail_margin_percent',30,
        'wholesale_margin_percent',20,
        'source','SEED'
    ),
    'PURCHASE_ORDER',
    i,
    DATE '2026-06-04' + i,
    i,
    'Connected stock batch from PO ' || i,
    1, 1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 18. SALES DOCUMENTS (10)
-- --------------------------------------------------------------------------
INSERT INTO sales_documents
(
    document_id, business_id, document_number, document_type,
    document_status, document_date, customer_id, customer_snapshot,
    issued_date, due_date, payment_terms, business_snapshot,
    invoice_settings_snapshot, sale_channel, currency, notes,
    net_amount, discount_amount, tax_amount, gross_amount,
    paid_amount, remaining_amount, created_by, updated_by
)
SELECT
    i, 1,
    'INV-SEED-' || LPAD(i::text,4,'0'),
    'INVOICE',
    'PAID',
    DATE '2026-07-01' + i,
    i,
    jsonb_build_object('customer_id',i,'name','Demo Customer ' || i),
    DATE '2026-07-01' + i,
    DATE '2026-07-31' + i,
    '30 days',
    jsonb_build_object('business_id',1,'name','SMEGROW Spice Demo'),
    jsonb_build_object('prefix','INV','currency','LKR'),
    CASE WHEN i % 3 = 0 THEN 'DELIVERY' WHEN i % 3 = 1 THEN 'SHOP' ELSE 'PHONE' END,
    'LKR',
    'Connected paid test invoice ' || i,
    (2 * (350 + i * 40))::numeric(14,2),
    0,
    0,
    (2 * (350 + i * 40))::numeric(14,2),
    (2 * (350 + i * 40))::numeric(14,2),
    0,
    1, 1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 19. SALES DOCUMENT LINES (10)
-- --------------------------------------------------------------------------
INSERT INTO sales_document_lines
(
    line_id, document_id, inventory_id, line_type, item_name, item_code,
    description, quantity, unit_price, standard_unit_price, price_source,
    price_snapshot, unit_cost_snapshot, cost_amount, gross_profit,
    base_amount, discount_amount, subtotal_amount, tax_amount, total_amount
)
SELECT
    i,
    i,
    i,
    'ITEM',
    CASE i
      WHEN 1 THEN 'Chilli Powder 100g'
      WHEN 2 THEN 'Chilli Pieces 100g'
      WHEN 3 THEN 'Curry Powder 100g'
      WHEN 4 THEN 'Roasted Curry Powder 100g'
      WHEN 5 THEN 'Pepper Powder 100g'
      WHEN 6 THEN 'Turmeric Powder 100g'
      WHEN 7 THEN 'Chilli Powder 250g'
      WHEN 8 THEN 'Curry Powder 250g'
      WHEN 9 THEN 'Raw Dried Chilli'
      WHEN 10 THEN 'Packaging Pouches'
    END,
    'SKU-' || LPAD(i::text,4,'0'),
    'Seed invoice line ' || i,
    2,
    350 + i * 40,
    350 + i * 40,
    'CURRENT_PRICE',
    jsonb_build_object('retail',350 + i * 40,'cost',180 + i * 20),
    180 + i * 20,
    2 * (180 + i * 20),
    2 * ((350 + i * 40) - (180 + i * 20)),
    2 * (350 + i * 40),
    0,
    2 * (350 + i * 40),
    0,
    2 * (350 + i * 40)
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 20. CUSTOMER INTERACTIONS (10) - feedback consolidated here
-- --------------------------------------------------------------------------
INSERT INTO customer_interactions
(
    interaction_id, business_id, customer_id, interaction_type,
    subject, notes, interaction_data, sales_document_id,
    interaction_at, created_by
)
SELECT
    i, 1, i,
    'FEEDBACK',
    'Invoice feedback ' || i,
    CASE WHEN i <= 7 THEN 'Customer was satisfied with product quality.' ELSE 'Customer requested faster delivery.' END,
    jsonb_build_object(
        'rating', CASE WHEN i <= 7 THEN 5 ELSE 3 END,
        'sentiment', CASE WHEN i <= 7 THEN 'POSITIVE' ELSE 'NEUTRAL' END,
        'source','SEED'
    ),
    i,
    TIMESTAMPTZ '2026-07-15 10:00:00+05:30' + (i || ' days')::interval,
    1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 21. FINANCIAL TRANSACTIONS (10)
-- Includes a subscription payment tied to the main business's ACTIVE
-- Premium subscription (subscription_id = 3).
-- --------------------------------------------------------------------------
INSERT INTO financial_transactions
(
    transaction_id, business_id, transaction_type, transaction_date,
    transaction_method, transaction_amount, transaction_purpose,
    reference_type, reference_id, description, transaction_data,
    status, created_by, updated_by
)
VALUES
(1,1,'CAPITAL','2026-01-01','BANK',500000,'Initial capital','CAPITAL_CONTRIBUTION',1,'Owner capital introduced','{"kind":"CAPITAL_CONTRIBUTION","received_to":"BANK"}'::jsonb,'COMPLETED',1,1),
(2,1,'LOAN_RECEIPT','2026-01-05','BANK',300000,'Business loan received','LOAN',1,'Loan proceeds received','{"lender":"Demo Bank"}'::jsonb,'COMPLETED',1,1),
(3,1,'SALE_PAYMENT','2026-07-03','CASH',780,'Invoice payment','SALES_DOCUMENT',1,'Payment for invoice 1','{"document_id":1}'::jsonb,'COMPLETED',1,1),
(4,1,'SALE_PAYMENT','2026-07-04','CARD',860,'Invoice payment','SALES_DOCUMENT',2,'Payment for invoice 2','{"document_id":2}'::jsonb,'COMPLETED',1,1),
(5,1,'SUBSCRIPTION_PAYMENT','2026-08-01','BANK',5000,'SMEGROW Premium monthly subscription','SUBSCRIPTION',3,'Premium subscription payment for August 2026','{"subscription_id":3,"plan_id":4,"plan_name":"PREMIUM","billing_cycle":"MONTHLY","billing_period":"2026-08","currency":"LKR","amount":5000,"payment_reference":"SUBPAY-SEED-202608"}'::jsonb,'COMPLETED',1,1),
(6,1,'EXPENSE','2026-07-06','BANK',12000,'Rent payment','EXPENSE',1,'Monthly rent','{"category":"RENT"}'::jsonb,'COMPLETED',1,1),
(7,1,'EXPENSE','2026-07-07','CASH',6500,'Utilities payment','EXPENSE',2,'Electricity and water','{"category":"UTILITIES"}'::jsonb,'COMPLETED',1,1),
(8,1,'PAYROLL','2026-07-31','BANK',60000,'Payroll payment','PAYROLL',1,'Employee payroll','{"period":"2026-07"}'::jsonb,'COMPLETED',1,1),
(9,1,'TAX_PAYMENT','2026-08-10','BANK',15000,'Tax payment','TAX_PAYMENT',1,'VAT test payment','{"tax_id":1}'::jsonb,'COMPLETED',1,1),
(10,1,'LOAN_PAYMENT','2026-08-15','BANK',25000,'Loan repayment','LOAN',1,'Principal and interest repayment','{"loan_id":1,"principal":22000,"interest":3000}'::jsonb,'COMPLETED',1,1);

-- --------------------------------------------------------------------------
-- 22. EXPENSES (10)
-- --------------------------------------------------------------------------
INSERT INTO expenses
(
    expense_id, business_id, expense_type, expense_date, expense_amount,
    expense_description, status, approved_by, paid_transaction_id,
    created_by, updated_by
)
SELECT
    i, 1,
    CASE i
      WHEN 1 THEN 'RENT'
      WHEN 2 THEN 'UTILITIES'
      WHEN 3 THEN 'TRANSPORT'
      WHEN 4 THEN 'FUEL'
      WHEN 5 THEN 'PACKAGING'
      WHEN 6 THEN 'MARKETING'
      WHEN 7 THEN 'MAINTENANCE'
      WHEN 8 THEN 'OFFICE_SUPPLIES'
      WHEN 9 THEN 'PROFESSIONAL_SERVICES'
      ELSE 'MISCELLANEOUS'
    END,
    DATE '2026-07-01' + i,
    4000 + i * 1000,
    'Connected test expense ' || i,
    'APPROVED',
    1,
    CASE WHEN i = 1 THEN 6 WHEN i = 2 THEN 7 ELSE NULL END,
    1,1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 23. ASSETS (10)
-- --------------------------------------------------------------------------
INSERT INTO assets
(
    asset_id, business_id, asset_name, category, description,
    purchase_date, purchase_cost, current_value, depreciation_method,
    useful_life_years, status, funding_source, created_by, updated_by
)
SELECT
    i, 1,
    CASE i
      WHEN 1 THEN 'Spice Grinder'
      WHEN 2 THEN 'Sealing Machine'
      WHEN 3 THEN 'Digital Scale'
      WHEN 4 THEN 'Delivery Van'
      WHEN 5 THEN 'Storage Rack'
      WHEN 6 THEN 'Laptop'
      WHEN 7 THEN 'Printer'
      WHEN 8 THEN 'Display Cabinet'
      WHEN 9 THEN 'Backup Generator'
      ELSE 'Office Furniture'
    END,
    CASE WHEN i = 4 THEN 'VEHICLE' WHEN i IN (5,8,10) THEN 'FURNITURE' ELSE 'EQUIPMENT' END,
    'Connected test fixed asset ' || i,
    DATE '2025-01-01' + (i * 20),
    50000 + i * 75000,
    45000 + i * 68000,
    'STRAIGHT_LINE',
    CASE WHEN i = 4 THEN 8 ELSE 5 END,
    'ACTIVE',
    CASE WHEN i IN (1,2) THEN 'OWNER_CAPITAL' ELSE 'BANK' END,
    1,1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 24. LOANS (10)
-- --------------------------------------------------------------------------
INSERT INTO loans
(
    loan_id, business_id, loan_name, lender, principal_amount,
    outstanding_principal, interest_rate, start_date, term_months,
    received_to, notes, receipt_transaction_id, status, created_by, updated_by
)
SELECT
    i, 1,
    'Test Business Loan ' || i,
    'Demo Lender ' || i,
    100000 + i * 50000,
    80000 + i * 40000,
    8.0 + i * 0.25,
    DATE '2026-01-01' + i,
    24 + i,
    'BANK',
    'Connected loan record ' || i,
    CASE WHEN i = 1 THEN 2 ELSE NULL END,
    'ACTIVE',1,1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 25. GENERAL LEDGERS (10) - main business chart of accounts
-- --------------------------------------------------------------------------
INSERT INTO general_ledgers
(
    account_id, business_id, account_code, account_name, account_type,
    description, opening_balance, status, created_by, updated_by
)
VALUES
(1,1,'1010','Cash','ASSET','Cash on hand',100000,'ACTIVE',1,1),
(2,1,'1020','Bank','ASSET','Business bank account',400000,'ACTIVE',1,1),
(3,1,'1030','Accounts Receivable','ASSET','Customer receivables',50000,'ACTIVE',1,1),
(4,1,'1100','Inventory','ASSET','Inventory value',300000,'ACTIVE',1,1),
(5,1,'1210','Equipment','ASSET','Fixed assets and equipment',700000,'ACTIVE',1,1),
(6,1,'2010','Accounts Payable','LIABILITY','Supplier balances',200000,'ACTIVE',1,1),
(7,1,'2210','Loan Payable','LIABILITY','Business loan liability',300000,'ACTIVE',1,1),
(8,1,'3010','Owner Capital','EQUITY','Owner capital',1000000,'ACTIVE',1,1),
(9,1,'4010','Sales Revenue','REVENUE','Revenue from sales',0,'ACTIVE',1,1),
(10,1,'6190','Miscellaneous Expense','EXPENSE','Operating expense test account',0,'ACTIVE',1,1);

-- --------------------------------------------------------------------------
-- 26. JOURNAL ENTRIES (10)
-- --------------------------------------------------------------------------
INSERT INTO journal_entries
(
    journal_id, business_id, entry_date, reference_type, reference_id,
    description, amount, status, is_auto_generated, event_type,
    event_status, event_metadata, confirmation_status,
    confirmed_by, confirmed_at, created_by, updated_by, posted_by
)
SELECT
    i, 1,
    DATE '2026-07-01' + i,
    CASE WHEN i <= 5 THEN 'SALES_DOCUMENT' ELSE 'EXPENSE' END,
    i,
    CASE WHEN i <= 5 THEN 'Posted sale journal ' || i ELSE 'Posted expense journal ' || i END,
    CASE WHEN i <= 5 THEN 10000 + i * 1000 ELSE 3000 + i * 500 END,
    'POSTED',
    true,
    CASE WHEN i <= 5 THEN 'SALE' ELSE 'EXPENSE' END,
    'POSTED',
    jsonb_build_object('seed',true,'source_id',i),
    'CONFIRMED',
    1,
    NOW(),
    1,1,1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 27. JOURNAL LINES (20) - two balanced lines for each of 10 journals
-- --------------------------------------------------------------------------
INSERT INTO journal_lines
(line_id, journal_id, account_id, debit_amount, credit_amount, description)
SELECT
    (i * 2) - 1,
    i,
    CASE WHEN i <= 5 THEN 1 ELSE 10 END,
    CASE WHEN i <= 5 THEN (10000 + i * 1000) ELSE (3000 + i * 500) END,
    0,
    CASE WHEN i <= 5 THEN 'Cash debit for sale' ELSE 'Expense debit' END
FROM generate_series(1,10) AS g(i)
UNION ALL
SELECT
    i * 2,
    i,
    CASE WHEN i <= 5 THEN 9 ELSE 1 END,
    0,
    CASE WHEN i <= 5 THEN (10000 + i * 1000) ELSE (3000 + i * 500) END,
    CASE WHEN i <= 5 THEN 'Sales revenue credit' ELSE 'Cash credit for expense' END
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 28. REQUEST LOGS (10) - employee requests
-- --------------------------------------------------------------------------
INSERT INTO request_logs
(
    request_id, business_id, requested_by, requested_date, request_type,
    title, description, start_date, end_date, requested_amount,
    request_data, status, reviewed_by, reviewed_date, review_notes
)
SELECT
    i, 1,
    CASE WHEN i = 10 THEN 2 ELSE i + 1 END,
    DATE '2026-08-01' + i,
    CASE WHEN i % 2 = 0 THEN 'LEAVE' ELSE 'EXPENSE_REIMBURSEMENT' END,
    'Employee test request ' || i,
    'Connected request created for HR testing',
    DATE '2026-08-10' + i,
    DATE '2026-08-11' + i,
    CASE WHEN i % 2 = 0 THEN NULL ELSE 1000 + i * 250 END,
    jsonb_build_object('seed',true,'request_no',i),
    CASE WHEN i <= 7 THEN 'APPROVED' ELSE 'PENDING' END,
    CASE WHEN i <= 7 THEN 1 ELSE NULL END,
    CASE WHEN i <= 7 THEN DATE '2026-08-15' ELSE NULL END,
    CASE WHEN i <= 7 THEN 'Approved for testing' ELSE NULL END
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 29. PAYROLLS (10)
-- --------------------------------------------------------------------------
INSERT INTO payrolls
(
    payroll_id, business_id, business_user_id, payperiod_start_date,
    payperiod_end_date, basic_pay, overtime_pay, attendance_pay,
    bonus_pay, commission_pay, deduction_pay, total_pay, payroll_data,
    generated_by, approved_by, generated_date, payment_date,
    paid_transaction_id, status
)
SELECT
    i, 1,
    CASE WHEN i = 10 THEN 2 ELSE i + 1 END,
    DATE '2026-07-01',
    DATE '2026-07-31',
    45000 + i * 1000,
    2000 + i * 100,
    1000,
    CASE WHEN i % 3 = 0 THEN 3000 ELSE 0 END,
    CASE WHEN i % 4 = 0 THEN 2500 ELSE 0 END,
    500,
    (45000 + i * 1000) + (2000 + i * 100) + 1000 +
      CASE WHEN i % 3 = 0 THEN 3000 ELSE 0 END +
      CASE WHEN i % 4 = 0 THEN 2500 ELSE 0 END - 500,
    jsonb_build_object('seed',true,'period','2026-07','employee_business_user_id',CASE WHEN i = 10 THEN 2 ELSE i + 1 END),
    1,1,
    DATE '2026-07-31',
    DATE '2026-08-01',
    CASE WHEN i = 1 THEN 8 ELSE NULL END,
    'PAID'
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 30. TAXES (10)
-- --------------------------------------------------------------------------
INSERT INTO taxes
(tax_id, tax_name, tax_code, tax_type, description, applicable_to, is_active, created_by)
SELECT
    i,
    CASE i
      WHEN 1 THEN 'Value Added Tax'
      WHEN 2 THEN 'Social Security Contribution Levy'
      WHEN 3 THEN 'Income Tax'
      ELSE 'Test Tax ' || i
    END,
    CASE i WHEN 1 THEN 'VAT' WHEN 2 THEN 'SSCL' WHEN 3 THEN 'INCOME_TAX' ELSE 'TEST_TAX_' || i END,
    CASE WHEN i IN (1,2) THEN 'INDIRECT' ELSE 'DIRECT' END,
    'Testing tax definition ' || i,
    'SME_BUSINESS',
    true,
    1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 31. TAX RATE VERSIONS (10)
-- --------------------------------------------------------------------------
INSERT INTO tax_rate_versions
(
    tax_rate_id, tax_id, rate_percentage, effective_from,
    effective_to, is_active, is_current, created_by
)
SELECT
    i, i,
    CASE i WHEN 1 THEN 18.0000 WHEN 2 THEN 2.5000 WHEN 3 THEN 30.0000 ELSE (5 + i)::numeric(10,4) END,
    DATE '2026-01-01',
    NULL,
    true,
    true,
    1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 32. TAX RULE VERSIONS (10)
-- --------------------------------------------------------------------------
INSERT INTO tax_rule_versions
(
    rule_id, tax_id, rule_type, business_activity, entity_type,
    threshold_quarterly, threshold_rolling_period, taxable_percentage,
    rate_override_percentage, effective_from, effective_to, is_active,
    notes, source_url, source_title, source_reference, created_at
)
SELECT
    i, i,
    'STANDARD_RATE',
    'GENERAL',
    'BUSINESS',
    15000000 + i * 100000,
    60000000 + i * 100000,
    100.0000,
    NULL,
    DATE '2026-01-01',
    NULL,
    true,
    'Connected test tax rule ' || i,
    'https://example.test/tax/' || i,
    'Test Tax Rule Source ' || i,
    'TEST-REF-' || i,
    NOW()
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 33. TAX CALCULATIONS (10)
-- --------------------------------------------------------------------------
INSERT INTO tax_calculations
(
    calculation_id, business_id, tax_id, tax_rate_id, rule_id,
    reference_type, reference_id, transaction_date, tax_direction,
    tax_status, business_activity, gross_amount, taxable_amount,
    taxable_percentage, rate_percentage, tax_amount, status,
    is_assessment_only, created_at
)
SELECT
    i, 1, i, i, i,
    'SALES_DOCUMENT', i,
    DATE '2026-07-01' + i,
    'OUTPUT',
    'STANDARD',
    'GENERAL',
    10000 + i * 1000,
    10000 + i * 1000,
    100.0000,
    CASE i WHEN 1 THEN 18.0000 WHEN 2 THEN 2.5000 WHEN 3 THEN 30.0000 ELSE (5 + i)::numeric(10,4) END,
    ROUND((10000 + i * 1000) * (CASE i WHEN 1 THEN 18.0 WHEN 2 THEN 2.5 WHEN 3 THEN 30.0 ELSE 5 + i END) / 100.0, 2),
    'CALCULATED',
    false,
    NOW()
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 34. TAX PAYMENT RECORDS (10)
-- --------------------------------------------------------------------------
INSERT INTO tax_payment_records
(
    record_id, business_id, tax_id, tax_rate_id, period_start,
    period_end, amount_due, amount_paid, due_date, payment_date,
    status, auto_generated, paid_transaction_id, created_by, updated_by
)
SELECT
    i, 1, i, i,
    DATE '2026-07-01',
    DATE '2026-07-31',
    5000 + i * 1000,
    CASE WHEN i <= 5 THEN 5000 + i * 1000 ELSE 0 END,
    DATE '2026-08-20',
    CASE WHEN i <= 5 THEN DATE '2026-08-10' + i ELSE NULL END,
    CASE WHEN i <= 5 THEN 'PAID' ELSE 'DUE' END,
    true,
    CASE WHEN i = 1 THEN 9 ELSE NULL END,
    1,1
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 35. TAX UPDATE CANDIDATES (10)
-- --------------------------------------------------------------------------
INSERT INTO tax_update_candidates
(
    candidate_id, source_id, tax_code, source_url, document_title,
    published_date, content_hash, extracted_payload, status,
    detected_at, reviewed_at, reviewed_by, review_notes
)
SELECT
    i,
    i,
    CASE i WHEN 1 THEN 'VAT' WHEN 2 THEN 'SSCL' WHEN 3 THEN 'INCOME_TAX' ELSE 'TEST_TAX_' || i END,
    'https://example.test/tax-update/' || i,
    'Test Tax Update Document ' || i,
    DATE '2026-08-01' + i,
    md5('tax-update-a-' || i::text) || md5('tax-update-b-' || i::text),
    json_build_object('rate_candidate', i + 5, 'seed', true),
    CASE WHEN i <= 3 THEN 'APPROVED' ELSE 'PENDING_REVIEW' END,
    NOW(),
    CASE WHEN i <= 3 THEN NOW() ELSE NULL END,
    CASE WHEN i <= 3 THEN 1 ELSE NULL END,
    CASE WHEN i <= 3 THEN 'Approved seed candidate' ELSE NULL END
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 36. AI INSIGHTS (10)
-- --------------------------------------------------------------------------
INSERT INTO ai_insights
(
    prediction_id, business_id, requested_by, prediction_type, module_type,
    entity_type, entity_id, title, description, prediction_date,
    period_start, period_end, forecast_period, predicted_value,
    predicted_unit, input_data, prediction_result, explanation,
    recommendations, confidence_score, risk_level, model_name,
    model_version, algorithm, model_metrics, status, is_active, expires_at
)
SELECT
    i, 1, 1,
    CASE i
      WHEN 1 THEN 'SALES_FORECAST'
      WHEN 2 THEN 'DEMAND_FORECAST'
      WHEN 3 THEN 'STOCK_RECOMMENDATION'
      WHEN 4 THEN 'BUSINESS_SCORE'
      WHEN 5 THEN 'FEEDBACK_SENTIMENT'
      WHEN 6 THEN 'EXPENSE_CLASSIFICATION'
      WHEN 7 THEN 'FINANCIAL_ANOMALY'
      WHEN 8 THEN 'SUPPLIER_LEAD_TIME'
      WHEN 9 THEN 'REORDER_POINT'
      ELSE 'INVENTORY_MOVEMENT'
    END,
    CASE WHEN i IN (2,3,8,9,10) THEN 'INVENTORY' WHEN i IN (5) THEN 'CRM' WHEN i IN (6,7) THEN 'FINANCE' ELSE 'ANALYTICS' END,
    CASE WHEN i IN (2,3,8,9,10) THEN 'INVENTORY' ELSE 'BUSINESS' END,
    CASE WHEN i IN (2,3,8,9,10) THEN LEAST(i,10) ELSE 1 END,
    'AI Seed Insight ' || i,
    'Connected AI result for testing dashboards and explanations',
    DATE '2026-08-20' + i,
    DATE '2026-08-01',
    DATE '2026-08-31',
    '30_DAYS',
    1000 + i * 250,
    CASE WHEN i IN (2,3,9,10) THEN 'UNITS' ELSE 'LKR' END,
    jsonb_build_object('seed',true,'business_id',1,'entity_id',i),
    jsonb_build_object('value',1000 + i * 250,'trend','UP','seed',true),
    jsonb_build_object('summary','Generated test explanation ' || i,'drivers',jsonb_build_array('sales','seasonality','stock')),
    jsonb_build_array('Review this recommendation','Compare with recent business data'),
    0.80 + i * 0.01,
    CASE WHEN i IN (7,10) THEN 'MEDIUM' ELSE 'LOW' END,
    'SMEGROW-M' || LPAD(i::text,2,'0'),
    '1.0.0',
    'TEST_PIPELINE',
    jsonb_build_object('accuracy',0.75 + i * 0.01),
    'completed',
    true,
    NOW() + INTERVAL '90 days'
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 37. AI MODEL RUNS (10)
-- --------------------------------------------------------------------------
INSERT INTO ai_model_runs
(
    run_id, business_id, prediction_type, domain, run_type, request_id,
    triggered_by, insight_id, status, started_at, completed_at,
    duration_ms, model_name, model_version, run_metadata
)
SELECT
    i, 1,
    CASE i
      WHEN 1 THEN 'SALES_FORECAST'
      WHEN 2 THEN 'DEMAND_FORECAST'
      WHEN 3 THEN 'STOCK_RECOMMENDATION'
      WHEN 4 THEN 'BUSINESS_SCORE'
      WHEN 5 THEN 'FEEDBACK_SENTIMENT'
      WHEN 6 THEN 'EXPENSE_CLASSIFICATION'
      WHEN 7 THEN 'FINANCIAL_ANOMALY'
      WHEN 8 THEN 'SUPPLIER_LEAD_TIME'
      WHEN 9 THEN 'REORDER_POINT'
      ELSE 'INVENTORY_MOVEMENT'
    END,
    CASE WHEN i IN (2,3,8,9,10) THEN 'INVENTORY' ELSE 'BUSINESS' END,
    'MANUAL_TEST',
    '00000000-0000-0000-0000-' || LPAD(i::text,12,'0'),
    1,
    i,
    'COMPLETED',
    NOW() - INTERVAL '5 minutes',
    NOW() - INTERVAL '4 minutes',
    60000 + i * 100,
    'SMEGROW-M' || LPAD(i::text,2,'0'),
    '1.0.0',
    jsonb_build_object('seed',true,'run_number',i)
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 38. NOTIFICATIONS (10)
-- Includes subscription lifecycle notifications for the signed-in demo owner.
-- --------------------------------------------------------------------------
INSERT INTO notifications
(
    notification_id, business_id, business_user_id, notification_type,
    title, message, severity, entity_type, entity_id,
    is_read, status, read_at
)
VALUES
(1,1,1,'LOW_STOCK','Low stock: Raw Dried Chilli','Raw Dried Chilli is approaching its reorder level.','WARNING','INVENTORY',9,false,'OPEN',NULL),
(2,1,1,'LOW_STOCK','Low stock: Packaging Pouches','Packaging Pouches require replenishment soon.','WARNING','INVENTORY',10,false,'OPEN',NULL),
(3,1,1,'PAYMENT_DUE','Customer payment follow-up','A customer invoice requires payment follow-up.','INFO','SALES_DOCUMENT',8,true,'OPEN',NOW()),
(4,1,1,'PAYMENT_DUE','Supplier payment reminder','A supplier-related payment should be reviewed.','INFO','SUPPLIER_PURCHASE_ORDER',4,true,'OPEN',NOW()),
(5,1,1,'AI_INSIGHT','Sales forecast updated','A new sales forecast is available for review.','INFO','AI_INSIGHT',1,false,'OPEN',NULL),
(6,1,1,'AI_INSIGHT','Stock recommendation available','AI has generated a stock recommendation.','INFO','AI_INSIGHT',2,false,'OPEN',NULL),
(7,1,1,'SUBSCRIPTION_PLAN_CHANGED','Plan upgraded to PREMIUM','Your SMEGROW subscription history shows BASIC → STANDARD → PREMIUM.','INFO','SUBSCRIPTION',3,true,'OPEN',NOW()),
(8,1,1,'SUBSCRIPTION_ACTIVE','PREMIUM subscription active','Your PREMIUM subscription is currently active.','INFO','SUBSCRIPTION',3,false,'OPEN',NULL),
(9,1,1,'SUBSCRIPTION_PAYMENT','Subscription payment recorded','LKR 5,000 Premium subscription payment was recorded for August 2026.','INFO','SUBSCRIPTION',3,false,'OPEN',NULL),
(10,1,1,'SUBSCRIPTION_FEATURES','Premium AI features enabled','Premium AI models and insight features are available for this business.','INFO','SUBSCRIPTION',3,false,'OPEN',NULL);

-- --------------------------------------------------------------------------
-- 39. REPORT TEMPLATES (10)
-- --------------------------------------------------------------------------
INSERT INTO report_templates
(
    template_id, business_id, created_by, name, description,
    domain, configuration, is_shared, status
)
SELECT
    i, 1, 1,
    CASE i
      WHEN 1 THEN 'Monthly Income Statement'
      WHEN 2 THEN 'Balance Sheet'
      WHEN 3 THEN 'Cash Flow Summary'
      WHEN 4 THEN 'Sales Performance'
      WHEN 5 THEN 'Inventory Movement'
      WHEN 6 THEN 'Expense Analysis'
      WHEN 7 THEN 'Customer Performance'
      WHEN 8 THEN 'Supplier Performance'
      WHEN 9 THEN 'Payroll Summary'
      ELSE 'AI Insight Summary'
    END,
    'Connected report template for testing ' || i,
    CASE
      WHEN i <= 3 THEN 'ACCOUNTING'
      WHEN i = 4 THEN 'SALES'
      WHEN i = 5 THEN 'INVENTORY'
      WHEN i = 6 THEN 'FINANCE'
      WHEN i = 7 THEN 'CRM'
      WHEN i = 8 THEN 'PROCUREMENT'
      WHEN i = 9 THEN 'HR'
      ELSE 'AI'
    END,
    jsonb_build_object('format','TABLE','date_range','MONTH','seed',true,'template_number',i),
    (i <= 3),
    'ACTIVE'
FROM generate_series(1,10) AS g(i);

-- --------------------------------------------------------------------------
-- 40. ACTIVITY LOGS (10)
-- The first five rows demonstrate subscription lifecycle auditing.
-- The remaining five preserve consolidated report-run history testing.
-- --------------------------------------------------------------------------
INSERT INTO activity_logs
(
    log_id, business_id, business_user_id, action_type, module_type,
    action_description, entity_id, entity_type, old_value, new_value,
    action_status, device_info, ip_address
)
VALUES
(1,1,1,'SUBSCRIPTION_CREATE','SUBSCRIPTION','BASIC subscription activated.',1,'SUBSCRIPTION',NULL,'{"plan_id":2,"plan_name":"BASIC","status":"ACTIVE"}'::jsonb,'SUCCESS','{"browser":"Seed Browser","device":"Desktop"}'::jsonb,'127.0.0.1'),
(2,1,1,'SUBSCRIPTION_CHANGE_PLAN','SUBSCRIPTION','Subscription changed from BASIC to STANDARD.',2,'SUBSCRIPTION','{"subscription_id":1,"plan_id":2,"status":"ACTIVE"}'::jsonb,'{"old_subscription_id":1,"plan_id":3,"plan_name":"STANDARD","status":"ACTIVE"}'::jsonb,'SUCCESS','{"browser":"Seed Browser","device":"Desktop"}'::jsonb,'127.0.0.1'),
(3,1,1,'SUBSCRIPTION_CHANGE_PLAN','SUBSCRIPTION','Subscription changed from STANDARD to PREMIUM.',3,'SUBSCRIPTION','{"subscription_id":2,"plan_id":3,"status":"ACTIVE"}'::jsonb,'{"old_subscription_id":2,"plan_id":4,"plan_name":"PREMIUM","status":"ACTIVE"}'::jsonb,'SUCCESS','{"browser":"Seed Browser","device":"Desktop"}'::jsonb,'127.0.0.1'),
(4,1,1,'SUBSCRIPTION_PAYMENT_RECORDED','SUBSCRIPTION','Premium subscription payment recorded.',3,'SUBSCRIPTION',NULL,'{"transaction_id":5,"plan_id":4,"amount":5000,"currency":"LKR","billing_period":"2026-08"}'::jsonb,'SUCCESS','{"browser":"Seed Browser","device":"Desktop"}'::jsonb,'127.0.0.1'),
(5,5,NULL,'SUBSCRIPTION_CANCEL','SUBSCRIPTION','Premium subscription cancelled for test business 5.',7,'SUBSCRIPTION','{"plan_id":4,"status":"ACTIVE"}'::jsonb,'{"plan_id":4,"status":"CANCELLED","end_date":"2026-07-15"}'::jsonb,'SUCCESS','{"source":"SEED"}'::jsonb,'127.0.0.1'),
(6,1,1,'REPORT_GENERATED','REPORTING','Monthly Income Statement generated.',1,'REPORT_TEMPLATE',NULL,'{"report_run":true,"template_id":1,"report_key":"SEED_REPORT_1","export_format":"PDF","row_count":16}'::jsonb,'SUCCESS','{"browser":"Seed Browser","device":"Desktop"}'::jsonb,'127.0.0.1'),
(7,1,1,'REPORT_GENERATED','REPORTING','Balance Sheet generated.',2,'REPORT_TEMPLATE',NULL,'{"report_run":true,"template_id":2,"report_key":"SEED_REPORT_2","export_format":"XLSX","row_count":17}'::jsonb,'SUCCESS','{"browser":"Seed Browser","device":"Desktop"}'::jsonb,'127.0.0.1'),
(8,1,1,'REPORT_GENERATED','REPORTING','Sales Performance report generated.',4,'REPORT_TEMPLATE',NULL,'{"report_run":true,"template_id":4,"report_key":"SEED_REPORT_4","export_format":"PDF","row_count":18}'::jsonb,'SUCCESS','{"browser":"Seed Browser","device":"Desktop"}'::jsonb,'127.0.0.1'),
(9,1,1,'REPORT_GENERATED','REPORTING','Inventory Movement report generated.',5,'REPORT_TEMPLATE',NULL,'{"report_run":true,"template_id":5,"report_key":"SEED_REPORT_5","export_format":"XLSX","row_count":19}'::jsonb,'SUCCESS','{"browser":"Seed Browser","device":"Desktop"}'::jsonb,'127.0.0.1'),
(10,1,1,'REPORT_GENERATED','REPORTING','AI Insight Summary generated.',10,'REPORT_TEMPLATE',NULL,'{"report_run":true,"template_id":10,"report_key":"SEED_REPORT_10","export_format":"PDF","row_count":20}'::jsonb,'SUCCESS','{"browser":"Seed Browser","device":"Desktop"}'::jsonb,'127.0.0.1');

-- --------------------------------------------------------------------------
-- Synchronize all SERIAL / IDENTITY sequences after explicit seed IDs.
-- This avoids primary-key collisions when the application creates new rows.
-- --------------------------------------------------------------------------
DO $$
DECLARE
    r RECORD;
    seq_name TEXT;
    max_value BIGINT;
BEGIN
    FOR r IN
        SELECT tc.table_name, kcu.column_name
        FROM information_schema.table_constraints tc
        JOIN information_schema.key_column_usage kcu
          ON tc.constraint_name = kcu.constraint_name
         AND tc.table_schema = kcu.table_schema
        WHERE tc.constraint_type = 'PRIMARY KEY'
          AND tc.table_schema = 'public'
    LOOP
        seq_name := pg_get_serial_sequence(format('%I.%I','public',r.table_name), r.column_name);
        IF seq_name IS NOT NULL THEN
            EXECUTE format('SELECT COALESCE(MAX(%I),0) FROM public.%I', r.column_name, r.table_name)
            INTO max_value;
            IF max_value > 0 THEN
                PERFORM setval(seq_name, max_value, true);
            ELSE
                PERFORM setval(seq_name, 1, false);
            END IF;
        END IF;
    END LOOP;
END $$;

COMMIT;

-- --------------------------------------------------------------------------
-- VERIFICATION: expected 10 rows per table, except journal_lines = 20.
-- --------------------------------------------------------------------------
SELECT * FROM (
    SELECT 'users' AS table_name, COUNT(*) AS row_count FROM users
    UNION ALL SELECT 'businesses', COUNT(*) FROM businesses
    UNION ALL SELECT 'business_users', COUNT(*) FROM business_users
    UNION ALL SELECT 'business_invitations', COUNT(*) FROM business_invitations
    UNION ALL SELECT 'auth_credentials', COUNT(*) FROM auth_credentials
    UNION ALL SELECT 'auth_sessions', COUNT(*) FROM auth_sessions
    UNION ALL SELECT 'otp_verifications', COUNT(*) FROM otp_verifications
    UNION ALL SELECT 'subscription_plans', COUNT(*) FROM subscription_plans
    UNION ALL SELECT 'subscriptions', COUNT(*) FROM subscriptions
    UNION ALL SELECT 'customers', COUNT(*) FROM customers
    UNION ALL SELECT 'customer_segments', COUNT(*) FROM customer_segments
    UNION ALL SELECT 'customer_segment_members', COUNT(*) FROM customer_segment_members
    UNION ALL SELECT 'suppliers', COUNT(*) FROM suppliers
    UNION ALL SELECT 'inventories', COUNT(*) FROM inventories
    UNION ALL SELECT 'supplier_purchase_orders', COUNT(*) FROM supplier_purchase_orders
    UNION ALL SELECT 'supplier_purchase_order_lines', COUNT(*) FROM supplier_purchase_order_lines
    UNION ALL SELECT 'stock_movements', COUNT(*) FROM stock_movements
    UNION ALL SELECT 'sales_documents', COUNT(*) FROM sales_documents
    UNION ALL SELECT 'sales_document_lines', COUNT(*) FROM sales_document_lines
    UNION ALL SELECT 'customer_interactions', COUNT(*) FROM customer_interactions
    UNION ALL SELECT 'financial_transactions', COUNT(*) FROM financial_transactions
    UNION ALL SELECT 'expenses', COUNT(*) FROM expenses
    UNION ALL SELECT 'assets', COUNT(*) FROM assets
    UNION ALL SELECT 'loans', COUNT(*) FROM loans
    UNION ALL SELECT 'general_ledgers', COUNT(*) FROM general_ledgers
    UNION ALL SELECT 'journal_entries', COUNT(*) FROM journal_entries
    UNION ALL SELECT 'journal_lines', COUNT(*) FROM journal_lines
    UNION ALL SELECT 'request_logs', COUNT(*) FROM request_logs
    UNION ALL SELECT 'payrolls', COUNT(*) FROM payrolls
    UNION ALL SELECT 'taxes', COUNT(*) FROM taxes
    UNION ALL SELECT 'tax_rate_versions', COUNT(*) FROM tax_rate_versions
    UNION ALL SELECT 'tax_rule_versions', COUNT(*) FROM tax_rule_versions
    UNION ALL SELECT 'tax_calculations', COUNT(*) FROM tax_calculations
    UNION ALL SELECT 'tax_payment_records', COUNT(*) FROM tax_payment_records
    UNION ALL SELECT 'tax_update_candidates', COUNT(*) FROM tax_update_candidates
    UNION ALL SELECT 'ai_insights', COUNT(*) FROM ai_insights
    UNION ALL SELECT 'ai_model_runs', COUNT(*) FROM ai_model_runs
    UNION ALL SELECT 'notifications', COUNT(*) FROM notifications
    UNION ALL SELECT 'report_templates', COUNT(*) FROM report_templates
    UNION ALL SELECT 'activity_logs', COUNT(*) FROM activity_logs
) counts
ORDER BY table_name;

-- Useful test queries:
-- SELECT * FROM users WHERE email = 'owner@smegrow.test';
-- SELECT * FROM businesses WHERE business_id = 1;
-- SELECT * FROM sales_documents WHERE business_id = 1 ORDER BY document_date;
-- SELECT * FROM inventories WHERE business_id = 1 ORDER BY inventory_id;
-- SELECT * FROM journal_entries WHERE business_id = 1 ORDER BY journal_id;
-- SELECT journal_id, SUM(debit_amount) debit, SUM(credit_amount) credit
-- FROM journal_lines GROUP BY journal_id ORDER BY journal_id;

-- --------------------------------------------------------------------------
-- SUBSCRIPTION FLOW TEST QUERIES
-- --------------------------------------------------------------------------
-- 1) Plans and pricing / feature entitlements
-- SELECT plan_id, plan_name,
--        planpricing->>'billing_cycle' AS billing_cycle,
--        planpricing->>'monthly_lkr' AS monthly_lkr,
--        planpricing->>'annual_lkr' AS annual_lkr,
--        planfeatures->'ai_models' AS ai_models,
--        planfeatures->'ai_insights' AS ai_insights
-- FROM subscription_plans
-- ORDER BY plan_id;
--
-- 2) Main demo business subscription history (BASIC -> STANDARD -> PREMIUM)
-- SELECT s.subscription_id, s.business_id, p.plan_name,
--        s.start_date, s.end_date, s.status
-- FROM subscriptions s
-- JOIN subscription_plans p ON p.plan_id = s.plan_id
-- WHERE s.business_id = 1
-- ORDER BY s.subscription_id;
--
-- 3) Current subscription using the same rule as the backend repository
-- SELECT s.*, p.plan_name, p.planfeatures, p.planpricing
-- FROM subscriptions s
-- JOIN subscription_plans p ON p.plan_id = s.plan_id
-- WHERE s.business_id = 1 AND s.status = 'ACTIVE'
-- ORDER BY s.subscription_id DESC
-- LIMIT 1;
--
-- 4) Businesses with no ACTIVE subscription (activation-flow testing)
-- SELECT b.business_id, b.name
-- FROM businesses b
-- LEFT JOIN subscriptions s
--   ON s.business_id = b.business_id AND s.status = 'ACTIVE'
-- WHERE s.subscription_id IS NULL
-- ORDER BY b.business_id;
--
-- 5) Subscription payment linked through financial_transactions
-- SELECT transaction_id, business_id, transaction_date, transaction_amount,
--        reference_id AS subscription_id, transaction_data
-- FROM financial_transactions
-- WHERE transaction_type = 'SUBSCRIPTION_PAYMENT';
--
-- 6) Subscription audit trail
-- SELECT log_id, business_id, action_type, action_description,
--        entity_id AS subscription_id, old_value, new_value, created_at
-- FROM activity_logs
-- WHERE module_type = 'SUBSCRIPTION'
-- ORDER BY log_id;
--
-- 7) Subscription notifications shown to the main demo owner
-- SELECT notification_id, notification_type, title, message, is_read, status
-- FROM notifications
-- WHERE entity_type = 'SUBSCRIPTION'
-- ORDER BY notification_id;

-- ============================================================
-- V3.4 subscription lifecycle backfill for the checkout flow
-- ============================================================
UPDATE subscriptions
SET billing_cycle = COALESCE(NULLIF(billing_cycle,''),'MONTHLY'),
    next_billing_date = COALESCE(next_billing_date,
        CASE WHEN COALESCE(NULLIF(billing_cycle,''),'MONTHLY')='ANNUAL'
             THEN (start_date + INTERVAL '1 year')::date
             ELSE (start_date + INTERVAL '1 month')::date END),
    auto_renew = CASE WHEN status='ACTIVE' THEN TRUE ELSE FALSE END,
    cancel_at_period_end = FALSE,
    payment_status = CASE WHEN status='ACTIVE' THEN 'PAID' ELSE 'ENDED' END;
