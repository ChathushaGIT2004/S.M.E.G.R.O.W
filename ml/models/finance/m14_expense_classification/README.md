# M14 - Expense Classification

M14 classifies an SME expense description into a controlled SMEGROW expense category.

## Input
- `description` (required)
- `amount` (optional)
- `business_category` (optional)

## Output
- category
- confidence
- requires_confirmation
- method
- model_name / model_version
- class probabilities

## Training data
Put labelled CSV/XLSX/JSON files under `storage/datasets/M14/raw/` and add them to `storage/datasets/M14/datasets.json`.
The minimum required columns are a text description and a labelled category. Common aliases are detected automatically.

Allowed categories:
`INVENTORY_PURCHASE`, `TRANSPORTATION`, `UTILITIES`, `RENT`, `SALARY_PAYROLL`, `MAINTENANCE_REPAIR`, `MARKETING_ADVERTISING`, `OFFICE_ADMIN`, `PROFESSIONAL_SERVICES`, `BANK_FINANCE_CHARGES`, `TAX_GOVERNMENT_FEES`, `INSURANCE`, `EQUIPMENT_ASSET`, `COMMUNICATION_INTERNET`, `OTHER_OPERATING_EXPENSE`.

No synthetic training records are bundled. Until a real labelled dataset is trained, the API uses a transparent `DOMAIN_RULE_FALLBACK` and asks the user to confirm low-confidence results.
