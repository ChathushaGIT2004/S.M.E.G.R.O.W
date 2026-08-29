-- SMEGROW simulated subscription gateway demo data
-- Run AFTER the connected 40-table seed, or on a database that already has
-- business_id=1, business_user_id=1 and subscription plans.

BEGIN;

-- Make current active subscriptions compatible with the new lifecycle fields.
UPDATE subscriptions
SET billing_cycle = COALESCE(NULLIF(billing_cycle,''),'MONTHLY'),
    next_billing_date = COALESCE(next_billing_date, (CURRENT_DATE + INTERVAL '1 month')::date),
    auto_renew = CASE WHEN status='ACTIVE' THEN TRUE ELSE FALSE END,
    cancel_at_period_end = FALSE,
    payment_status = CASE WHEN status='ACTIVE' THEN 'PAID' ELSE COALESCE(payment_status,'ENDED') END
WHERE business_id = 1;

-- Historical successful subscription payment.
INSERT INTO financial_transactions
(business_id, transaction_type, transaction_date, transaction_method, transaction_amount,
 transaction_purpose, reference_type, reference_id, description, transaction_data, status,
 created_by, updated_by)
SELECT 1, 'SUBSCRIPTION_PAYMENT', CURRENT_DATE - 10, 'SIMULATED_GATEWAY',
       COALESCE((sp.planpricing->>'monthly_lkr')::numeric,0),
       'Subscription payment gateway demo', 'SUBSCRIPTION', s.subscription_id,
       'Successful simulated payment',
       jsonb_build_object(
         'checkout_id','SGW-DEMO-SUCCESS-001','gateway','SMEGROW_SIMULATED_GATEWAY',
         'gateway_state','PAID','action','RENEW','target_plan_id',sp.plan_id,
         'target_plan_name',sp.plan_name,'billing_cycle','MONTHLY','currency','LKR',
         'receipt_number','SGR-DEMO-000001','payment_method','VISA •••• 4242',
         'subscription_id',s.subscription_id,'paid_at',(CURRENT_TIMESTAMP - INTERVAL '10 days')::text
       ),
       'COMPLETED', 1, 1
FROM subscriptions s
JOIN subscription_plans sp ON sp.plan_id=s.plan_id
WHERE s.business_id=1 AND s.status='ACTIVE'
ORDER BY s.subscription_id DESC
LIMIT 1;

-- Historical declined attempt: no subscription change.
INSERT INTO financial_transactions
(business_id, transaction_type, transaction_date, transaction_method, transaction_amount,
 transaction_purpose, reference_type, reference_id, description, transaction_data, status,
 created_by, updated_by)
SELECT 1, 'SUBSCRIPTION_PAYMENT', CURRENT_DATE - 5, 'SIMULATED_GATEWAY',
       COALESCE((sp.planpricing->>'monthly_lkr')::numeric,0),
       'Subscription payment gateway demo', 'SUBSCRIPTION_CHECKOUT', s.subscription_id,
       'Declined simulated payment',
       jsonb_build_object(
         'checkout_id','SGW-DEMO-FAILED-001','gateway','SMEGROW_SIMULATED_GATEWAY',
         'gateway_state','FAILED','action','CHANGE','target_plan_id',sp.plan_id,
         'target_plan_name',sp.plan_name,'billing_cycle','MONTHLY','currency','LKR',
         'payment_method','VISA •••• 4242','failure_code','CARD_DECLINED',
         'failure_message','Simulated payment was declined.'
       ),
       'FAILED', 1, 1
FROM subscriptions s
JOIN subscription_plans sp ON sp.plan_id=s.plan_id
WHERE s.business_id=1 AND s.status='ACTIVE'
ORDER BY s.subscription_id DESC
LIMIT 1;

-- Pending checkout for testing the checkout-status UI/API.
INSERT INTO financial_transactions
(business_id, transaction_type, transaction_date, transaction_method, transaction_amount,
 transaction_purpose, reference_type, reference_id, description, transaction_data, status,
 created_by, updated_by)
SELECT 1, 'SUBSCRIPTION_PAYMENT', CURRENT_DATE, 'SIMULATED_GATEWAY',
       COALESCE((sp.planpricing->>'monthly_lkr')::numeric,0),
       'Subscription payment gateway demo', 'SUBSCRIPTION_CHECKOUT', s.subscription_id,
       'Pending simulated payment',
       jsonb_build_object(
         'checkout_id','SGW-DEMO-PENDING-001','gateway','SMEGROW_SIMULATED_GATEWAY',
         'gateway_state','CREATED','action','RENEW','target_plan_id',sp.plan_id,
         'target_plan_name',sp.plan_name,'billing_cycle','MONTHLY','currency','LKR'
       ),
       'PENDING', 1, 1
FROM subscriptions s
JOIN subscription_plans sp ON sp.plan_id=s.plan_id
WHERE s.business_id=1 AND s.status='ACTIVE'
ORDER BY s.subscription_id DESC
LIMIT 1;

COMMIT;
