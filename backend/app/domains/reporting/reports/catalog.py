from __future__ import annotations

DOMAIN_PERMISSIONS = {
    "sales": "SALES_DOCUMENTS_READ",
    "inventory": "INVENTORIES_READ",
    "customers": "CUSTOMERS_READ",
    "suppliers": "SUPPLIERS_READ",
    "expenses": "EXPENSES_READ",
    "finance": "FINANCIAL_TRANSACTIONS_READ",
    "payroll": "PAYROLLS_READ",
    "assets": "ASSETS_READ",
    "tax": "TAX_PAYMENT_RECORDS_READ",
    "accounting": "ACCOUNTING_READ",
    "ai": "AI_INSIGHTS_READ",
}

DOMAINS = {
    "sales": {
        "label": "Sales",
        "description": "Invoices, customers, products, revenue, profit and receivables.",
        "fields": [
            ("document_number", "Invoice Number", "text"), ("document_date", "Date", "date"),
            ("customer_name", "Customer", "text"), ("status", "Status", "status"),
            ("sale_channel", "Sales Channel", "text"), ("item_name", "Product / Service", "text"),
            ("quantity", "Quantity", "number"), ("unit_price", "Unit Price", "money"),
            ("sales_revenue", "Sales Revenue", "money"), ("discount", "Discount", "money"),
            ("tax", "Tax", "money"), ("gross_profit", "Gross Profit", "money"),
            ("paid", "Paid", "money"), ("outstanding", "Outstanding", "money"),
            ("due_date", "Due Date", "date"), ("created_by", "Created By", "text"),
        ],
        "metrics": ["total_sales", "average_sale", "gross_profit", "gross_margin", "invoice_count", "quantity_sold", "outstanding", "sales_growth"],
        "group_by": ["day", "week", "month", "product", "customer", "sales_channel", "status"],
    },
    "inventory": {
        "label": "Inventory",
        "description": "Stock levels, value, reorder planning, movement and AI planning snapshot.",
        "fields": [
            ("inventory_id", "ID", "number"), ("name", "Item", "text"), ("inventory_type", "Type", "text"),
            ("current_stock", "Current Stock", "number"), ("selling_price", "Selling Price", "money"),
            ("cost_price", "Cost Price", "money"), ("stock_value", "Stock Value", "money"),
            ("reorder_level", "Base Reorder", "number"), ("dynamic_reorder_level", "Dynamic Reorder", "number"),
            ("recommended_order_quantity", "Suggested Order", "number"), ("demand_per_day", "Demand / Day", "number"),
            ("stock_cover_days", "Stock Cover Days", "number"), ("movement_class", "Movement", "status"),
            ("inventory_ai_status", "Planning Status", "status"), ("status", "Item Status", "status"),
        ],
        "metrics": ["stock_value", "stock_units", "low_stock", "out_of_stock", "suggested_order", "slow_dead_value", "average_stock_cover"],
        "group_by": ["inventory_type", "movement_class", "status"],
    },
    "customers": {
        "label": "Customers",
        "description": "Customer activity, spending, invoices, repeat rate and receivables.",
        "fields": [
            ("customer_name", "Customer", "text"), ("contact_number", "Phone", "text"), ("email", "Email", "text"),
            ("status", "Status", "status"), ("invoice_count", "Invoices", "number"), ("total_spent", "Total Spent", "money"),
            ("outstanding", "Outstanding", "money"), ("last_purchase", "Last Purchase", "date"), ("created_at", "Customer Since", "date"),
        ],
        "metrics": ["customers", "active_customers", "new_customers", "average_customer_spend", "repeat_rate", "receivables"],
        "group_by": ["status"],
    },
    "suppliers": {
        "label": "Suppliers",
        "description": "Supplier directory, purchase orders, open commitments and delivery performance.",
        "fields": [
            ("supplier_name", "Supplier", "text"), ("category", "Category", "text"), ("contact_person", "Contact Person", "text"),
            ("status", "Status", "status"), ("purchase_orders", "Purchase Orders", "number"), ("purchases", "Purchases", "money"),
            ("open_orders", "Open Orders", "number"), ("average_delivery_days", "Avg Delivery Days", "number"),
        ],
        "metrics": ["active_suppliers", "purchases", "purchase_orders", "average_po", "open_orders", "average_delivery_days"],
        "group_by": ["category", "status"],
    },
    "expenses": {
        "label": "Expenses",
        "description": "Expense transactions, categories, status and period movement.",
        "fields": [
            ("expense_date", "Date", "date"), ("expense_type", "Category", "text"), ("description", "Description", "text"),
            ("amount", "Amount", "money"), ("status", "Status", "status"), ("created_by", "Created By", "text"),
        ],
        "metrics": ["total_expenses", "average_expense", "largest_expense", "expense_change", "pending_amount", "paid_amount"],
        "group_by": ["day", "week", "month", "expense_type", "status"],
    },
    "finance": {
        "label": "Finance",
        "description": "Cash movements and financial transactions recorded by the business.",
        "fields": [
            ("transaction_date", "Date", "date"), ("transaction_type", "Type", "text"), ("method", "Method", "text"),
            ("purpose", "Purpose", "text"), ("amount", "Amount", "money"), ("reference_type", "Reference Type", "text"),
            ("status", "Status", "status"),
        ],
        "metrics": ["cash_in", "cash_out", "net_cash_movement", "transactions"],
        "group_by": ["day", "week", "month", "transaction_type", "method", "status"],
    },
    "payroll": {
        "label": "Payroll",
        "description": "Employee payroll, overtime, deductions, net pay and payment state.",
        "fields": [
            ("employee", "Employee", "text"), ("period_start", "Period Start", "date"), ("period_end", "Period End", "date"),
            ("basic_pay", "Basic Pay", "money"), ("overtime_pay", "Overtime", "money"), ("allowances", "Allowances", "money"),
            ("deductions", "Deductions", "money"), ("net_pay", "Net Pay", "money"), ("payment_date", "Payment Date", "date"),
            ("status", "Status", "status"),
        ],
        "metrics": ["payroll_total", "paid_payroll", "upcoming_payroll", "employees", "overtime_pay"],
        "group_by": ["month", "status", "employee"],
    },
    "assets": {
        "label": "Assets",
        "description": "Asset register, acquisition cost, current value and depreciation movement.",
        "fields": [
            ("asset_name", "Asset", "text"), ("category", "Category", "text"), ("purchase_date", "Purchase Date", "date"),
            ("purchase_cost", "Purchase Cost", "money"), ("current_value", "Current Value", "money"),
            ("depreciation", "Value Reduced", "money"), ("status", "Status", "status"), ("disposed_date", "Disposed Date", "date"),
        ],
        "metrics": ["active_assets", "asset_cost", "asset_value", "depreciation", "disposed_assets"],
        "group_by": ["category", "status"],
    },
    "ai": {
        "label": "AI Insights",
        "description": "Saved business insights, forecasts, risks and recommendations generated by SMEGROW.",
        "fields": [
            ("prediction_date", "Date", "date"), ("title", "Insight", "text"), ("prediction_type", "Type", "text"),
            ("module_type", "Module", "text"), ("predicted_value", "Predicted Value", "number"), ("predicted_unit", "Unit", "text"),
            ("confidence", "Confidence", "percent"), ("risk_level", "Risk Level", "status"), ("status", "Status", "status"),
        ],
        "metrics": ["insights", "high_risk", "average_confidence", "active_insights"],
        "group_by": ["prediction_type", "module_type", "risk_level", "status", "month"],
    },
    "tax": {
        "label": "Tax",
        "description": "Tax obligations, payments, due dates and outstanding balances.",
        "fields": [
            ("period_start", "Period Start", "date"), ("period_end", "Period End", "date"), ("amount_due", "Amount Due", "money"),
            ("amount_paid", "Amount Paid", "money"), ("outstanding", "Outstanding", "money"), ("due_date", "Due Date", "date"),
            ("payment_date", "Payment Date", "date"), ("status", "Status", "status"),
        ],
        "metrics": ["tax_due", "tax_paid", "tax_outstanding", "overdue_records"],
        "group_by": ["status", "month"],
    },
}

STANDARD_REPORTS = [
    ("income-statement", "Income Statement / Profit & Loss", "accounting", "period", "Formal financial statement from posted ledger movements."),
    ("balance-sheet", "Statement of Financial Position", "accounting", "as_of", "Assets, liabilities and equity as at a selected date."),
    ("cash-flow", "Cash Flow Statement", "accounting", "period", "Operating, investing and financing cash movements."),
    ("trial-balance", "Trial Balance", "accounting", "as_of", "Debit and credit balances with balance validation."),
    ("general-ledger", "General Ledger", "accounting", "period", "Detailed posted ledger activity across all accounts."),
    ("journal-entries", "Journal Entry Report", "accounting", "period", "Posted/manual/auto journal entries and debit-credit lines."),
    ("account-ledger", "Account Ledger", "accounting", "period", "Running activity for a selected ledger account."),
    ("accounts-receivable", "Accounts Receivable", "sales", "as_of", "Outstanding customer invoice balances."),
    ("receivables-aging", "Receivables Aging", "sales", "as_of", "Current and overdue customer balances by age bucket."),
    ("accounts-payable", "Accounts Payable", "accounting", "as_of", "Ledger accounts-payable balance plus open supplier commitments."),
    ("payables-aging", "Payables / Supplier Commitments Aging", "suppliers", "as_of", "Supplier commitment aging; clearly marked where supplier invoice due-date linkage is unavailable."),
    ("revenue", "Revenue Report", "accounting", "period", "Posted revenue-account movement from the accounting ledger."),
    ("expense-analysis", "Accounting Expense Report", "accounting", "period", "Posted expense-account movement from the accounting ledger."),
    ("asset-register", "Asset & Depreciation Report", "assets", "as_of", "Asset cost, current value and accumulated value reduction."),
    ("loan-liability", "Loan / Liability Report", "accounting", "as_of", "Outstanding loans and liability balances."),
    ("equity", "Owner Capital / Equity Report", "accounting", "as_of", "Owner capital, drawings, retained/current-period results."),
    ("tax-summary", "Tax Summary", "tax", "period", "Tax due, paid, outstanding and overdue obligations."),
    ("payroll-summary", "Payroll Report", "payroll", "period", "Payroll cost, overtime, deductions, status and payment history."),
]


def catalog_payload():
    return {
        "domains": {
            key: {
                "key": key,
                "label": value["label"],
                "description": value["description"],
                "fields": [{"key": k, "label": l, "format": f} for k, l, f in value["fields"]],
                "metrics": value["metrics"],
                "group_by": value["group_by"],
            }
            for key, value in DOMAINS.items()
        },
        "standard_reports": [
            {"key": key, "label": label, "domain": domain, "date_mode": date_mode, "description": description}
            for key, label, domain, date_mode, description in STANDARD_REPORTS
        ],
        "comparison_options": ["NONE", "PREVIOUS_PERIOD", "PREVIOUS_MONTH", "PREVIOUS_YEAR"],
        "chart_types": ["BAR", "LINE", "PIE", "AREA"],
        "export_formats": ["PDF", "XLSX", "CSV", "PRINT"],
        "detail_levels": ["SUMMARY", "DETAILED"],
    }
