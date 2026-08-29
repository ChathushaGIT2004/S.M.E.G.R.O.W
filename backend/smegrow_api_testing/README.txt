SMEGROW MODEL-BASED API TEST MANAGER

This tester was generated from the SQLAlchemy models supplied in your SMEGROW model RAR.
The supplied RAR contains 27 .py model files; their file sizes exactly match the model
files from the SMEGROW 2.0 project archive used to read the source definitions.

SUCCESS RULE
For API operations a PASS requires BOTH:
1. HTTP 2xx
2. Response JSON contains:
   "success": true

So:
{"success": false, "message": "Validation failed", ...}
is always FAIL.

INTERFACES
1. GUI:
   double-click run_gui.bat

2. CMD:
   double-click run_cmd.bat

TEST MODES
- Entire API
- One module
- Selected modules

OPERATIONS
Select any combination:
- GET
- POST
- PATCH
- DELETE

POST BEHAVIOUR
POST testing creates TWO retained successful records per tested module so you can inspect
them later in pgAdmin.

DELETE BEHAVIOUR
DELETE never deletes those two retained POST test records. It creates a separate TEMP record
and deletes only that record.

DEPENDENCIES
The manager resolves required foreign keys by:
1. Using records created earlier in the same run.
2. Otherwise looking for an existing record through the related API.
3. Otherwise asking you for an existing ID.
For journal_lines, general_ledgers.account_id is external because the current API does not
register a general-ledger router. Default is 1 and the GUI/CMD can ask you to supply another ID.

MODEL FIELD EXAMPLES USED
- users.bank_acc_no
- auth_credentials.business_user_id
- inventories.serial_number
- stock_movements.stock_amount
- feedbacks.submitted_date
- payrolls.payperiod_start_date / payperiod_end_date
- transactions.transaction_method / transaction_amount
- sales_document_lines.item_id / sales_document_id / discount / subtotal / tax
- taxes.tax_version
- subscription_plans.planfeatures / planpricing

RUN
Start the backend first:
  python -m uvicorn app.main:app --reload

Then run:
  run_gui.bat
or
  run_cmd.bat

REPORTS
Generated under:
  reports/

Each run creates HTML, JSON and CSV reports.
