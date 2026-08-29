-- Optional explicit seed for the built-in SMEGROW subscription plans.
-- Startup also inserts any missing plan names idempotently.

INSERT INTO subscription_plans (plan_name, plan_description, planfeatures, planpricing)
SELECT 'FREE', 'Start with core SMEGROW records and basic insight access.',
       '{"inventory":true,"sales":true,"customers":true,"suppliers":true,"accounting":false,"reports":true,"payroll":false,"tax":false,"max_users":2,"ai_insights":["SALES_FORECAST","BUSINESS_SCORE"]}'::jsonb,
       '{"currency":"LKR","monthly_lkr":0,"annual_lkr":0}'::jsonb
WHERE NOT EXISTS (SELECT 1 FROM subscription_plans WHERE UPPER(plan_name)='FREE');

INSERT INTO subscription_plans (plan_name, plan_description, planfeatures, planpricing)
SELECT 'BASIC', 'Core operations for a growing small business.',
       '{"inventory":true,"sales":true,"customers":true,"suppliers":true,"accounting":true,"reports":true,"payroll":false,"tax":false,"max_users":5,"ai_insights":["SALES_FORECAST","BUSINESS_SCORE","FINANCIAL_ANOMALY","EXTERNAL_RISK"]}'::jsonb,
       '{"currency":"LKR","monthly_lkr":1500,"annual_lkr":15000}'::jsonb
WHERE NOT EXISTS (SELECT 1 FROM subscription_plans WHERE UPPER(plan_name)='BASIC');

INSERT INTO subscription_plans (plan_name, plan_description, planfeatures, planpricing)
SELECT 'STANDARD', 'Accounting, HR and broader AI support for established SMEs.',
       '{"inventory":true,"sales":true,"customers":true,"suppliers":true,"accounting":true,"reports":true,"payroll":true,"tax":true,"max_users":12,"ai_insights":["SALES_FORECAST","BUSINESS_SCORE","FINANCIAL_ANOMALY","EXTERNAL_RISK","DEMAND_FORECAST"]}'::jsonb,
       '{"currency":"LKR","monthly_lkr":3000,"annual_lkr":30000}'::jsonb
WHERE NOT EXISTS (SELECT 1 FROM subscription_plans WHERE UPPER(plan_name)='STANDARD');

INSERT INTO subscription_plans (plan_name, plan_description, planfeatures, planpricing)
SELECT 'PREMIUM', 'Full SMEGROW operational and AI decision-support access.',
       '{"inventory":true,"sales":true,"customers":true,"suppliers":true,"accounting":true,"reports":true,"payroll":true,"tax":true,"max_users":25,"ai_models":["MODEL_2","MODEL_3","MODEL_4","MODEL_5","MODEL_6"],"ai_insights":["SALES_FORECAST","BUSINESS_SCORE","FINANCIAL_ANOMALY","EXTERNAL_RISK","DEMAND_FORECAST","FEEDBACK_SENTIMENT","STOCK_RECOMMENDATION"],"on_demand_ai":true}'::jsonb,
       '{"currency":"LKR","monthly_lkr":5000,"annual_lkr":50000}'::jsonb
WHERE NOT EXISTS (SELECT 1 FROM subscription_plans WHERE UPPER(plan_name)='PREMIUM');
