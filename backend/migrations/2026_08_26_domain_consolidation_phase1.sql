-- SMEGROW 2.6 -> Optimized Domain Architecture
-- Phase 1 table consolidation: 48 application tables -> 45.
--
-- Consolidates:
--   capital_contributions -> financial_transactions.transaction_data
--   loan_payments         -> financial_transactions.transaction_data
--   feedbacks             -> customer_interactions.interaction_data
--
-- Run this ONCE on an existing PostgreSQL database after taking a backup.
-- It is designed to be repeatable where practical.

BEGIN;

-- ---------------------------------------------------------------------------
-- 1. Generic detail payloads used by the consolidated domain records
-- ---------------------------------------------------------------------------
ALTER TABLE financial_transactions
    ADD COLUMN IF NOT EXISTS transaction_data JSONB NOT NULL DEFAULT '{}'::jsonb;

ALTER TABLE customer_interactions
    ADD COLUMN IF NOT EXISTS interaction_data JSONB NOT NULL DEFAULT '{}'::jsonb;

-- Feedback may belong to a walk-in invoice without a saved Customer row.
ALTER TABLE customer_interactions
    ALTER COLUMN customer_id DROP NOT NULL;

-- ---------------------------------------------------------------------------
-- 2. Capital contributions -> financial_transactions
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    IF to_regclass('public.capital_contributions') IS NOT NULL THEN
        -- Enrich transactions that were already mirrored by the old service.
        UPDATE financial_transactions ft
           SET reference_type = 'CAPITAL_CONTRIBUTION',
               reference_id = ft.transaction_id,
               transaction_data = COALESCE(ft.transaction_data, '{}'::jsonb) ||
                   jsonb_build_object(
                       'kind', 'CAPITAL_CONTRIBUTION',
                       'legacy_contribution_id', cc.contribution_id,
                       'received_to', cc.received_to
                   )
          FROM capital_contributions cc
         WHERE cc.transaction_id = ft.transaction_id;

        -- Preserve any legacy capital row that, for whatever reason, had no
        -- mirrored transaction.
        INSERT INTO financial_transactions (
            business_id, transaction_type, transaction_date,
            transaction_method, transaction_amount, transaction_purpose,
            description, status, created_at, created_by, updated_at, updated_by,
            transaction_data
        )
        SELECT
            cc.business_id,
            'CAPITAL',
            cc.contribution_date,
            UPPER(cc.received_to),
            cc.amount,
            'Owner capital contribution',
            cc.description,
            CASE WHEN UPPER(cc.status) = 'RECORDED' THEN 'COMPLETED' ELSE UPPER(cc.status) END,
            cc.created_at,
            cc.created_by,
            cc.created_at,
            cc.created_by,
            jsonb_build_object(
                'kind', 'CAPITAL_CONTRIBUTION',
                'legacy_contribution_id', cc.contribution_id,
                'received_to', cc.received_to
            )
        FROM capital_contributions cc
        WHERE cc.transaction_id IS NULL
          AND NOT EXISTS (
              SELECT 1
                FROM financial_transactions ft
               WHERE ft.business_id = cc.business_id
                 AND ft.transaction_type = 'CAPITAL'
                 AND ft.transaction_data ->> 'legacy_contribution_id' = cc.contribution_id::text
          );

        -- Give newly inserted capital transactions the same self-reference
        -- convention used by the optimized service.
        UPDATE financial_transactions
           SET reference_type = 'CAPITAL_CONTRIBUTION',
               reference_id = transaction_id
         WHERE transaction_type = 'CAPITAL'
           AND (transaction_data ->> 'kind') = 'CAPITAL_CONTRIBUTION'
           AND reference_id IS NULL;
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- 3. Loan payments -> financial_transactions
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    IF to_regclass('public.loan_payments') IS NOT NULL THEN
        UPDATE financial_transactions ft
           SET reference_type = 'LOAN',
               reference_id = lp.loan_id,
               transaction_data = COALESCE(ft.transaction_data, '{}'::jsonb) ||
                   jsonb_build_object(
                       'kind', 'LOAN_PAYMENT',
                       'legacy_payment_id', lp.payment_id,
                       'loan_id', lp.loan_id,
                       'principal_amount', lp.principal_amount,
                       'interest_amount', lp.interest_amount
                   )
          FROM loan_payments lp
         WHERE lp.transaction_id = ft.transaction_id;

        INSERT INTO financial_transactions (
            business_id, transaction_type, transaction_date,
            transaction_method, transaction_amount, transaction_purpose,
            reference_type, reference_id, description, status,
            created_at, created_by, updated_at, updated_by, transaction_data
        )
        SELECT
            lp.business_id,
            'LOAN_PAYMENT',
            lp.payment_date,
            UPPER(lp.paid_from),
            lp.total_amount,
            'Loan payment',
            'LOAN',
            lp.loan_id,
            lp.notes,
            'COMPLETED',
            lp.created_at,
            lp.created_by,
            lp.created_at,
            lp.created_by,
            jsonb_build_object(
                'kind', 'LOAN_PAYMENT',
                'legacy_payment_id', lp.payment_id,
                'loan_id', lp.loan_id,
                'principal_amount', lp.principal_amount,
                'interest_amount', lp.interest_amount
            )
        FROM loan_payments lp
        WHERE lp.transaction_id IS NULL
          AND NOT EXISTS (
              SELECT 1
                FROM financial_transactions ft
               WHERE ft.business_id = lp.business_id
                 AND ft.transaction_type = 'LOAN_PAYMENT'
                 AND ft.transaction_data ->> 'legacy_payment_id' = lp.payment_id::text
          );
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- 4. Feedback -> CRM customer_interactions
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    IF to_regclass('public.feedbacks') IS NOT NULL THEN
        INSERT INTO customer_interactions (
            business_id, customer_id, interaction_type, subject, notes,
            interaction_data, sales_document_id, interaction_at, created_at,
            created_by
        )
        SELECT
            sd.business_id,
            sd.customer_id,
            'FEEDBACK',
            'Customer feedback',
            f.comment,
            jsonb_build_object(
                'rating', f.rating,
                'comment', f.comment,
                'submitted_date', f.submitted_date,
                'legacy_feedback_id', f.feedback_id
            ),
            f.sales_document_id,
            f.submitted_date::timestamp,
            f.submitted_date::timestamp,
            NULL
        FROM feedbacks f
        JOIN sales_documents sd ON sd.document_id = f.sales_document_id
        WHERE NOT EXISTS (
            SELECT 1
              FROM customer_interactions ci
             WHERE ci.business_id = sd.business_id
               AND ci.interaction_type = 'FEEDBACK'
               AND ci.interaction_data ->> 'legacy_feedback_id' = f.feedback_id::text
        );
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- 5. Remove the redundant physical tables only after data is copied.
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS feedbacks;
DROP TABLE IF EXISTS capital_contributions;
DROP TABLE IF EXISTS loan_payments;

-- Helpful indexes for consolidated lookups.
CREATE INDEX IF NOT EXISTS ix_financial_transactions_reference
    ON financial_transactions (business_id, reference_type, reference_id, transaction_type);

CREATE INDEX IF NOT EXISTS ix_customer_interactions_feedback
    ON customer_interactions (business_id, interaction_type, sales_document_id, interaction_at DESC);

COMMIT;
