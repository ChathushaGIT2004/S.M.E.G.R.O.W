import importlib
import pkgutil

from sqlalchemy import inspect, text

from app.core.base import Base
from app.core.database import engine, SessionLocal

import app.models as models_package


def load_all_models():
    """
    Automatically import every .py model inside app/models.
    This guarantees SQLAlchemy registers every table.
    """

    print("\n" + "=" * 70)
    print("SMEGROW MODEL DISCOVERY")
    print("=" * 70)

    print("Models package:", models_package.__file__)

    imported_modules = []

    for module_info in pkgutil.iter_modules(models_package.__path__):

        module_name = module_info.name

        if module_name.startswith("_"):
            continue

        full_module_name = f"app.models.{module_name}"

        try:
            importlib.import_module(full_module_name)

            imported_modules.append(full_module_name)

            print(f"✓ imported {full_module_name}")

        except Exception as exc:
            print(f"❌ FAILED {full_module_name}")
            print(f"   ERROR: {type(exc).__name__}: {exc}")

            # IMPORTANT:
            # stop startup instead of silently creating only some tables
            raise

    print("-" * 70)
    print(f"Imported model modules: {len(imported_modules)}")

    return imported_modules



def ensure_inventory_ai_columns():
    """Add inventory planning columns to an existing PostgreSQL database.

    SQLAlchemy create_all creates new tables but does not alter an existing
    table. ADD COLUMN IF NOT EXISTS keeps startup idempotent and preserves all
    current inventory data.
    """
    statements = [
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS average_daily_demand NUMERIC(14,4)",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS predicted_daily_demand NUMERIC(14,4)",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS event_adjusted_daily_demand NUMERIC(14,4)",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS demand_variability NUMERIC(14,4)",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS dynamic_reorder_level INTEGER",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS safety_stock INTEGER",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS target_stock INTEGER",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS event_target_stock INTEGER",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS recommended_order_quantity INTEGER",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS event_stock_adjustment INTEGER",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS predicted_lead_time_days NUMERIC(10,2)",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS stock_cover_days NUMERIC(12,2)",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS movement_class VARCHAR(30)",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS inventory_ai_status VARCHAR(40)",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS ai_confidence NUMERIC(7,5)",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS next_event_name VARCHAR(255)",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS next_event_date DATE",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS suggested_order_date DATE",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS ai_metrics JSONB",
        "ALTER TABLE inventories ADD COLUMN IF NOT EXISTS ai_metrics_updated_at TIMESTAMPTZ",
        "CREATE INDEX IF NOT EXISTS ix_inventories_movement_class ON inventories (movement_class)",
        "CREATE INDEX IF NOT EXISTS ix_inventories_inventory_ai_status ON inventories (inventory_ai_status)",
    ]
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
    print("✅ Inventory AI planning columns are ready.")


def ensure_branding_invoice_columns():
    """Idempotent schema upgrade for business branding and professional invoicing."""
    statements = [
        "ALTER TABLE businesses ADD COLUMN IF NOT EXISTS legal_name VARCHAR(255)",
        "ALTER TABLE businesses ADD COLUMN IF NOT EXISTS tax_id VARCHAR(100)",
        "ALTER TABLE businesses ADD COLUMN IF NOT EXISTS currency VARCHAR(10) DEFAULT 'LKR' NOT NULL",
        "ALTER TABLE businesses ADD COLUMN IF NOT EXISTS logo_url VARCHAR(1000)",
        "ALTER TABLE businesses ADD COLUMN IF NOT EXISTS branding JSONB",
        "ALTER TABLE businesses ADD COLUMN IF NOT EXISTS invoice_settings JSONB",
        "ALTER TABLE businesses ADD COLUMN IF NOT EXISTS bank_details JSONB",
        "ALTER TABLE sales_documents ADD COLUMN IF NOT EXISTS due_date DATE",
        "ALTER TABLE sales_documents ADD COLUMN IF NOT EXISTS payment_terms TEXT",
        "ALTER TABLE sales_documents ADD COLUMN IF NOT EXISTS business_snapshot JSONB",
        "ALTER TABLE sales_documents ADD COLUMN IF NOT EXISTS invoice_settings_snapshot JSONB",
        "ALTER TABLE sales_documents ADD COLUMN IF NOT EXISTS email_history JSONB",
        "ALTER TABLE sales_document_lines ADD COLUMN IF NOT EXISTS image_snapshot JSONB",
        "CREATE INDEX IF NOT EXISTS ix_sales_documents_due_date ON sales_documents (due_date)",
    ]
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
    print("✅ Branding, product media and invoicing columns are ready.")

def ensure_stock_movement_batch_columns():
    """Ensure existing stock_movements tables support full stock-batch pricing.

    SQLAlchemy create_all() does not add columns to tables that already exist.
    The Add Stock workflow persists batch pricing/costing on stock_movements,
    so upgrade those columns idempotently at application startup.
    """
    statements = [
        "ALTER TABLE stock_movements ADD COLUMN IF NOT EXISTS selling_price NUMERIC(12,2)",
        "ALTER TABLE stock_movements ADD COLUMN IF NOT EXISTS wholesale_price NUMERIC(12,2)",
        "ALTER TABLE stock_movements ADD COLUMN IF NOT EXISTS cost_breakdown JSONB",
        "ALTER TABLE stock_movements ADD COLUMN IF NOT EXISTS total_batch_cost NUMERIC(14,2)",
        "ALTER TABLE stock_movements ADD COLUMN IF NOT EXISTS pricing_snapshot JSONB",
        "CREATE INDEX IF NOT EXISTS ix_stock_movements_inventory_date ON stock_movements (inventory_id, movement_date DESC, movement_id DESC)",
    ]
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
    print("✅ Stock movement batch-cost/pricing columns are ready.")


def ensure_business_admin_columns():
    """Idempotent upgrade for Business Administration memberships."""
    statements = [
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS phone VARCHAR(60)",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS address VARCHAR(500)",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS profile_image_url VARCHAR(1000)",
        "ALTER TABLE business_users ADD COLUMN IF NOT EXISTS is_primary_owner BOOLEAN DEFAULT FALSE NOT NULL",
        "ALTER TABLE business_users ADD COLUMN IF NOT EXISTS invited_by INTEGER",
        "ALTER TABLE business_users ADD COLUMN IF NOT EXISTS invited_at TIMESTAMPTZ",
        "ALTER TABLE business_users ADD COLUMN IF NOT EXISTS accepted_at TIMESTAMPTZ",
        "ALTER TABLE business_users ADD COLUMN IF NOT EXISTS onboarding_completed BOOLEAN DEFAULT FALSE NOT NULL",
        "ALTER TABLE business_users ADD COLUMN IF NOT EXISTS onboarding_completed_at TIMESTAMPTZ",
        "ALTER TABLE business_users ADD COLUMN IF NOT EXISTS onboarding_version VARCHAR(20) DEFAULT '1' NOT NULL",
        "CREATE INDEX IF NOT EXISTS ix_business_users_is_primary_owner ON business_users (is_primary_owner)",
        "CREATE INDEX IF NOT EXISTS ix_business_users_onboarding_completed ON business_users (onboarding_completed)",
        "CREATE INDEX IF NOT EXISTS ix_business_users_invited_by ON business_users (invited_by)",
        # Backfill existing memberships without disturbing businesses that already
        # have a primary owner.
        """UPDATE business_users bu
           SET is_primary_owner = TRUE
         WHERE bu.business_user_id IN (
             SELECT MIN(o.business_user_id)
               FROM business_users o
              WHERE UPPER(o.role) = 'OWNER'
                AND NOT EXISTS (
                    SELECT 1 FROM business_users p
                     WHERE p.business_id = o.business_id
                       AND p.is_primary_owner = TRUE
                )
              GROUP BY o.business_id
         )""",
        "UPDATE business_users SET accepted_at = COALESCE(accepted_at, created_at) WHERE UPPER(status) = 'ACTIVE'",
    ]
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
    print("✅ Business Administration membership columns are ready.")



def ensure_business_opening_financial_columns():
    """Idempotent upgrade for guided opening financial setup."""
    statements = [
        "ALTER TABLE businesses ADD COLUMN IF NOT EXISTS opening_financial_profile JSONB",
        "ALTER TABLE businesses ADD COLUMN IF NOT EXISTS opening_financial_setup_completed BOOLEAN DEFAULT FALSE NOT NULL",
        "ALTER TABLE businesses ADD COLUMN IF NOT EXISTS opening_financial_setup_completed_at TIMESTAMPTZ",
        "CREATE INDEX IF NOT EXISTS ix_businesses_opening_setup_completed ON businesses (opening_financial_setup_completed)",
    ]
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
    print("✅ Business opening financial setup columns are ready.")


def ensure_domain_consolidation_columns():
    """Non-destructive compatibility upgrade for the optimized domain schema.

    Destructive table removal is intentionally kept in the explicit migration
    2026_08_26_domain_consolidation_phase1.sql so production startup never
    drops historical data automatically.
    """
    statements = [
        "ALTER TABLE financial_transactions ADD COLUMN IF NOT EXISTS transaction_data JSONB NOT NULL DEFAULT '{}'::jsonb",
        "ALTER TABLE customer_interactions ADD COLUMN IF NOT EXISTS interaction_data JSONB NOT NULL DEFAULT '{}'::jsonb",
        "ALTER TABLE customer_interactions ALTER COLUMN customer_id DROP NOT NULL",
        "CREATE INDEX IF NOT EXISTS ix_financial_transactions_reference ON financial_transactions (business_id, reference_type, reference_id, transaction_type)",
        "CREATE INDEX IF NOT EXISTS ix_customer_interactions_feedback ON customer_interactions (business_id, interaction_type, sales_document_id, interaction_at DESC)",
    ]
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
    print("✅ Optimized finance/CRM consolidation columns are ready.")


def ensure_domain_consolidation_phase2_columns():
    """Non-destructive columns for the 40-table optimized schema.

    Historical table migration/drop is intentionally explicit in
    2026_08_26_domain_consolidation_phase2.sql. Startup only adds the new
    destinations so an existing database can be migrated safely.
    """
    statements = [
        "ALTER TABLE businesses ADD COLUMN IF NOT EXISTS accounting_config JSONB NOT NULL DEFAULT '{}'::jsonb",
        "ALTER TABLE businesses ADD COLUMN IF NOT EXISTS tax_profile JSONB NOT NULL DEFAULT '{}'::jsonb",
        "ALTER TABLE journal_entries ADD COLUMN IF NOT EXISTS event_type VARCHAR(80)",
        "ALTER TABLE journal_entries ADD COLUMN IF NOT EXISTS event_status VARCHAR(30)",
        "ALTER TABLE journal_entries ADD COLUMN IF NOT EXISTS event_metadata JSONB NOT NULL DEFAULT '{}'::jsonb",
        "CREATE INDEX IF NOT EXISTS ix_journal_entries_event_type ON journal_entries (event_type)",
        "CREATE INDEX IF NOT EXISTS ix_journal_entries_event_status ON journal_entries (event_status)",
    ]
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
    print("✅ Optimized accounting/report/tax consolidation columns are ready.")


def ensure_subscription_gateway_columns():
    """Idempotent subscription lifecycle and checkout metadata upgrade."""
    statements = [
        "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS billing_cycle VARCHAR(20) NOT NULL DEFAULT 'MONTHLY'",
        "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS next_billing_date DATE",
        "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS auto_renew BOOLEAN NOT NULL DEFAULT TRUE",
        "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS cancel_at_period_end BOOLEAN NOT NULL DEFAULT FALSE",
        "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS payment_status VARCHAR(30) NOT NULL DEFAULT 'PAID'",
        "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS last_payment_transaction_id INTEGER",
        "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS gateway_provider VARCHAR(30)",
        "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS gateway_subscription_id VARCHAR(100)",
        "ALTER TABLE subscriptions ADD COLUMN IF NOT EXISTS gateway_status VARCHAR(40)",
        """DO $$ BEGIN
             IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_subscriptions_last_payment_transaction') THEN
               ALTER TABLE subscriptions ADD CONSTRAINT fk_subscriptions_last_payment_transaction
               FOREIGN KEY (last_payment_transaction_id) REFERENCES financial_transactions(transaction_id) ON DELETE SET NULL;
             END IF;
           END $$""",
        "UPDATE subscriptions SET next_billing_date = CASE WHEN billing_cycle = 'ANNUAL' THEN (start_date + INTERVAL '1 year')::date ELSE (start_date + INTERVAL '1 month')::date END WHERE status = 'ACTIVE' AND next_billing_date IS NULL",
        "CREATE INDEX IF NOT EXISTS ix_subscriptions_next_billing_date ON subscriptions (next_billing_date)",
        "CREATE INDEX IF NOT EXISTS ix_subscriptions_cancel_at_period_end ON subscriptions (cancel_at_period_end)",
        "CREATE INDEX IF NOT EXISTS ix_subscriptions_payment_status ON subscriptions (payment_status)",
        "CREATE INDEX IF NOT EXISTS ix_subscriptions_last_payment_transaction_id ON subscriptions (last_payment_transaction_id)",
        "CREATE INDEX IF NOT EXISTS ix_subscriptions_gateway_provider ON subscriptions (gateway_provider)",
        "CREATE UNIQUE INDEX IF NOT EXISTS ux_subscriptions_gateway_subscription_id ON subscriptions (gateway_subscription_id) WHERE gateway_subscription_id IS NOT NULL",
        "CREATE INDEX IF NOT EXISTS ix_subscriptions_gateway_status ON subscriptions (gateway_status)",
    ]
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
    print("✅ Subscription checkout/lifecycle columns are ready.")


def ensure_default_subscription_plans():
    """Seed the four built-in plans only when each plan name is missing."""
    from sqlalchemy import select
    from app.models.subscription_plan import SubscriptionPlan

    defaults = [
        ("FREE", "Start with core SMEGROW records and basic insight access.",
         {"inventory": True, "sales": True, "customers": True, "suppliers": True, "accounting": False, "reports": True, "payroll": False, "tax": False, "max_users": 2, "ai_insights": ["SALES_FORECAST", "BUSINESS_SCORE"]},
         {"currency": "LKR", "monthly_lkr": 0, "annual_lkr": 0}),
        ("BASIC", "Core operations for a growing small business.",
         {"inventory": True, "sales": True, "customers": True, "suppliers": True, "accounting": True, "reports": True, "payroll": False, "tax": False, "max_users": 5, "ai_insights": ["SALES_FORECAST", "BUSINESS_SCORE", "FINANCIAL_ANOMALY", "EXTERNAL_RISK"]},
         {"currency": "LKR", "monthly_lkr": 1500, "annual_lkr": 15000}),
        ("STANDARD", "Accounting, HR and broader AI support for established SMEs.",
         {"inventory": True, "sales": True, "customers": True, "suppliers": True, "accounting": True, "reports": True, "payroll": True, "tax": True, "max_users": 12, "ai_insights": ["SALES_FORECAST", "BUSINESS_SCORE", "FINANCIAL_ANOMALY", "EXTERNAL_RISK", "DEMAND_FORECAST"]},
         {"currency": "LKR", "monthly_lkr": 3000, "annual_lkr": 30000}),
        ("PREMIUM", "Full SMEGROW operational and AI decision-support access.",
         {"inventory": True, "sales": True, "customers": True, "suppliers": True, "accounting": True, "reports": True, "payroll": True, "tax": True, "max_users": 25, "ai_models": ["MODEL_2", "MODEL_3", "MODEL_4", "MODEL_5", "MODEL_6"], "ai_insights": ["SALES_FORECAST", "BUSINESS_SCORE", "FINANCIAL_ANOMALY", "EXTERNAL_RISK", "DEMAND_FORECAST", "FEEDBACK_SENTIMENT", "STOCK_RECOMMENDATION"], "on_demand_ai": True},
         {"currency": "LKR", "monthly_lkr": 5000, "annual_lkr": 50000}),
    ]
    with SessionLocal() as db:
        existing = {str(x).upper() for x in db.scalars(select(SubscriptionPlan.plan_name)).all()}
        changed = False
        for name, description, features, pricing in defaults:
            if name in existing:
                continue
            db.add(SubscriptionPlan(plan_name=name, plan_description=description, planfeatures=features, planpricing=pricing))
            changed = True
        if changed:
            db.commit()
    print("✅ Default subscription plans are ready.")


def ensure_system_admin_columns():
    """Idempotent platform-admin identity upgrade; adds no new table."""
    statements = [
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS account_type VARCHAR(30) NOT NULL DEFAULT 'USER'",
        "CREATE INDEX IF NOT EXISTS ix_users_account_type ON users (account_type)",
    ]
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
    print("✅ System administrator identity columns are ready.")


def create_tables():

    # --------------------------------------------------------
    # 1. Import EVERY model
    # --------------------------------------------------------

    load_all_models()

    # --------------------------------------------------------
    # 2. Show what SQLAlchemy knows
    # --------------------------------------------------------

    registered_tables = sorted(Base.metadata.tables.keys())

    print("\n" + "=" * 70)
    print("SQLALCHEMY REGISTERED TABLES")
    print("=" * 70)

    for table in registered_tables:
        print(f"✓ {table}")

    print("-" * 70)
    print(f"SQLAlchemy table count: {len(registered_tables)}")

    # --------------------------------------------------------
    # 3. Create missing tables
    # --------------------------------------------------------

    print("\nCreating missing database tables...")

    Base.metadata.create_all(bind=engine)
    ensure_inventory_ai_columns()
    ensure_branding_invoice_columns()
    ensure_business_admin_columns()
    ensure_stock_movement_batch_columns()
    ensure_business_opening_financial_columns()
    ensure_domain_consolidation_columns()
    ensure_domain_consolidation_phase2_columns()
    ensure_subscription_gateway_columns()
    ensure_system_admin_columns()
    ensure_default_subscription_plans()

    # --------------------------------------------------------
    # 4. Check actual PostgreSQL tables
    # --------------------------------------------------------

    inspector = inspect(engine)

    actual_tables = sorted(
        inspector.get_table_names(schema="public")
    )

    print("\n" + "=" * 70)
    print("POSTGRESQL TABLES")
    print("=" * 70)

    for table in actual_tables:
        print(f"✓ {table}")

    print("-" * 70)
    print(f"PostgreSQL table count: {len(actual_tables)}")

    # --------------------------------------------------------
    # 5. Find missing tables
    # --------------------------------------------------------

    missing_tables = sorted(
        set(registered_tables) - set(actual_tables)
    )

    extra_tables = sorted(
        set(actual_tables) - set(registered_tables)
    )

    if missing_tables:

        print("\n❌ MISSING DATABASE TABLES")

        for table in missing_tables:
            print(f"   ❌ {table}")

    else:
        print("\n✅ Every SQLAlchemy table exists in PostgreSQL.")

    if extra_tables:

        print("\n⚠️ Tables existing in PostgreSQL but not SQLAlchemy:")

        for table in extra_tables:
            print(f"   ⚠️ {table}")

    print("=" * 70)


def reset_database():
    """
    DEVELOPMENT ONLY.

    Do not call this automatically from FastAPI startup.
    """

    from sqlalchemy import text

    load_all_models()

    print("⚠️ Resetting SMEGROW development database...")

    with engine.begin() as connection:

        connection.execute(
            text("DROP SCHEMA IF EXISTS public CASCADE")
        )

        connection.execute(
            text("CREATE SCHEMA public")
        )

    Base.metadata.create_all(bind=engine)

    print("✅ SMEGROW database recreated.")