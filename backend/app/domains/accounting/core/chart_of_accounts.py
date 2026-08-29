from app.domains.accounting.core.constants import AccountCode


DEFAULT_CHART_OF_ACCOUNTS = [
    # code, name, type, subtype, normal balance, cash?, description
    (AccountCode.CASH, "Cash", "ASSET", "CURRENT_ASSET", "DEBIT", True, "Cash on hand"),
    (AccountCode.BANK, "Bank", "ASSET", "CURRENT_ASSET", "DEBIT", True, "Business bank balances"),
    (AccountCode.ACCOUNTS_RECEIVABLE, "Accounts Receivable", "ASSET", "CURRENT_ASSET", "DEBIT", False, "Amounts due from customers"),
    (AccountCode.INVENTORY, "Inventory", "ASSET", "CURRENT_ASSET", "DEBIT", False, "Goods and materials held for sale/production"),
    (AccountCode.PREPAID_EXPENSES, "Prepaid Expenses", "ASSET", "CURRENT_ASSET", "DEBIT", False, "Expenses paid in advance"),
    (AccountCode.INPUT_VAT, "Input VAT / VAT Receivable", "ASSET", "CURRENT_ASSET", "DEBIT", False, "Recoverable input VAT"),
    (AccountCode.EQUIPMENT, "Equipment", "ASSET", "NON_CURRENT_ASSET", "DEBIT", False, "Business equipment"),
    (AccountCode.FURNITURE, "Furniture", "ASSET", "NON_CURRENT_ASSET", "DEBIT", False, "Furniture and fittings"),
    (AccountCode.VEHICLES, "Vehicles", "ASSET", "NON_CURRENT_ASSET", "DEBIT", False, "Business vehicles"),
    (AccountCode.ACCUMULATED_DEPRECIATION, "Accumulated Depreciation", "ASSET", "CONTRA_ASSET", "CREDIT", False, "Accumulated depreciation on non-current assets"),

    (AccountCode.ACCOUNTS_PAYABLE, "Accounts Payable", "LIABILITY", "CURRENT_LIABILITY", "CREDIT", False, "Amounts due to suppliers"),
    (AccountCode.TAX_PAYABLE, "Tax Payable", "LIABILITY", "CURRENT_LIABILITY", "CREDIT", False, "Taxes accrued and unpaid"),
    (AccountCode.ACCRUED_EXPENSES, "Accrued Expenses", "LIABILITY", "CURRENT_LIABILITY", "CREDIT", False, "Expenses incurred but unpaid"),
    (AccountCode.PAYROLL_PAYABLE, "Payroll Payable", "LIABILITY", "CURRENT_LIABILITY", "CREDIT", False, "Approved payroll awaiting payment"),
    (AccountCode.SSCL_PAYABLE, "SSCL Payable", "LIABILITY", "CURRENT_LIABILITY", "CREDIT", False, "Social Security Contribution Levy payable"),
    (AccountCode.LOAN_PAYABLE, "Loan Payable", "LIABILITY", "NON_CURRENT_LIABILITY", "CREDIT", False, "Outstanding business loan principal"),

    (AccountCode.OWNER_CAPITAL, "Owner Capital", "EQUITY", "CAPITAL", "CREDIT", False, "Owner investment in the business"),
    (AccountCode.OWNER_DRAWINGS, "Owner Drawings", "EQUITY", "DRAWINGS", "DEBIT", False, "Owner withdrawals"),
    (AccountCode.RETAINED_EARNINGS, "Retained Earnings", "EQUITY", "RETAINED_EARNINGS", "CREDIT", False, "Accumulated retained profits"),

    (AccountCode.SALES_REVENUE, "Sales Revenue", "REVENUE", "OPERATING_REVENUE", "CREDIT", False, "Revenue from product sales"),
    (AccountCode.SERVICE_REVENUE, "Service Revenue", "REVENUE", "OPERATING_REVENUE", "CREDIT", False, "Revenue from services"),
    (AccountCode.OTHER_INCOME, "Other Income", "REVENUE", "OTHER_INCOME", "CREDIT", False, "Non-core business income"),
    (AccountCode.GAIN_ON_ASSET_DISPOSAL, "Gain on Asset Disposal", "REVENUE", "OTHER_INCOME", "CREDIT", False, "Gain on disposal of non-current assets"),

    (AccountCode.COGS, "Cost of Goods Sold", "EXPENSE", "COST_OF_SALES", "DEBIT", False, "Direct cost of goods sold"),
    (AccountCode.SALARY_EXPENSE, "Salary Expense", "EXPENSE", "OPERATING_EXPENSE", "DEBIT", False, "Salary and wage expense"),
    (AccountCode.RENT_EXPENSE, "Rent Expense", "EXPENSE", "OPERATING_EXPENSE", "DEBIT", False, "Premises rental expense"),
    (AccountCode.UTILITIES_EXPENSE, "Utilities Expense", "EXPENSE", "OPERATING_EXPENSE", "DEBIT", False, "Electricity, water and utilities"),
    (AccountCode.TRANSPORT_EXPENSE, "Transport Expense", "EXPENSE", "OPERATING_EXPENSE", "DEBIT", False, "Transport expense"),
    (AccountCode.FUEL_EXPENSE, "Fuel Expense", "EXPENSE", "OPERATING_EXPENSE", "DEBIT", False, "Fuel expense"),
    (AccountCode.MAINTENANCE_EXPENSE, "Maintenance Expense", "EXPENSE", "OPERATING_EXPENSE", "DEBIT", False, "Repair and maintenance expense"),
    (AccountCode.MARKETING_EXPENSE, "Marketing Expense", "EXPENSE", "OPERATING_EXPENSE", "DEBIT", False, "Advertising and marketing expense"),
    (AccountCode.PACKAGING_EXPENSE, "Packaging Expense", "EXPENSE", "OPERATING_EXPENSE", "DEBIT", False, "Packaging expense"),
    (AccountCode.OFFICE_SUPPLIES_EXPENSE, "Office Supplies Expense", "EXPENSE", "OPERATING_EXPENSE", "DEBIT", False, "Office and stationery expense"),
    (AccountCode.BANK_CHARGES, "Bank Charges", "EXPENSE", "OPERATING_EXPENSE", "DEBIT", False, "Bank charges and fees"),
    (AccountCode.PROFESSIONAL_SERVICES, "Professional Services Expense", "EXPENSE", "OPERATING_EXPENSE", "DEBIT", False, "Professional and advisory fees"),
    (AccountCode.TAX_EXPENSE, "Tax Expense", "EXPENSE", "TAX_EXPENSE", "DEBIT", False, "Tax charged to profit or loss"),
    (AccountCode.SSCL_EXPENSE, "SSCL Expense", "EXPENSE", "TAX_EXPENSE", "DEBIT", False, "Social Security Contribution Levy expense"),
    (AccountCode.DEPRECIATION_EXPENSE, "Depreciation Expense", "EXPENSE", "OPERATING_EXPENSE", "DEBIT", False, "Depreciation for the period"),
    (AccountCode.MISC_EXPENSE, "Miscellaneous Expense", "EXPENSE", "OPERATING_EXPENSE", "DEBIT", False, "Other operating expenses"),
    (AccountCode.INTEREST_EXPENSE, "Interest Expense", "EXPENSE", "FINANCE_COST", "DEBIT", False, "Finance cost on borrowings"),
    (AccountCode.LOSS_ON_ASSET_DISPOSAL, "Loss on Asset Disposal", "EXPENSE", "OTHER_EXPENSE", "DEBIT", False, "Loss on disposal of non-current assets"),
]
