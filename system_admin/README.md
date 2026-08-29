# SMEGROW System Administration — React

A clean React/Vite application for platform operators. This is separate from the SME/business React application.

## Run

```powershell
npm install
npm run dev
```

Open `http://127.0.0.1:5174`.

Copy `.env.example` to `.env` only if your API is not at `http://127.0.0.1:8000/api`.

## Authentication

The admin account must be provisioned from the backend with:

```powershell
python scripts/create_system_admin.py --email admin@smegrow.local --name "SMEGROW Administrator"
```

Login is password + email OTP. It cannot use a business session.

## Privacy

This UI intentionally has no screens for customer records, supplier records, sales, payroll, expenses, accounting journals, business documents, messages, or AI insight content.
