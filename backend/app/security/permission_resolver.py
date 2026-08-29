import re


class PermissionResolver:
    """Resolve both CRUD permissions and domain-action permissions.

    Middleware runs before FastAPI route matching, so action routes are
    recognized from the URL path here rather than from endpoint metadata.
    """

    ACTION_OVERRIDES = [
        # Report generation/export are read operations even though the
        # builder submits a POST body. Template writes remain REPORTS_CREATE.
        ("reports", "POST", r"^/api/reports/(?:generate|preview|export/(?:pdf|xlsx|csv))$", "READ"),
        ("reports", "POST", r"^/api/reports/templates/\d+/run$", "READ"),
        ("reports", "PATCH", r"^/api/reports/templates/\d+$", "CREATE"),
        ("reports", "DELETE", r"^/api/reports/templates/\d+$", "CREATE"),
        # HR routes are nested under /api/hr; resolve them to their domain
        # permissions instead of the generic HR_READ/CREATE strings.
        ("hr", "GET", r"^/api/hr/config$", "CONFIG_READ"),
        ("hr", "GET", r"^/api/hr/employees/me$", "EMPLOYEES_SELF_READ"),
        ("hr", "GET", r"^/api/hr/employees(?:/\d+)?$", "EMPLOYEES_READ"),
        ("hr", "POST", r"^/api/hr/employees$", "EMPLOYEES_CREATE"),
        ("hr", "PATCH", r"^/api/hr/employees/\d+(?:/.*)?$", "EMPLOYEES_UPDATE"),
        ("hr", "POST", r"^/api/hr/employees/\d+/(?:resign|deactivate|reactivate)$", "EMPLOYEES_UPDATE"),
        ("hr", "GET", r"^/api/hr/requests(?:/\d+)?$", "REQUESTS_READ"),
        ("hr", "POST", r"^/api/hr/requests$", "REQUESTS_CREATE"),
        ("hr", "PATCH", r"^/api/hr/requests/\d+$", "REQUESTS_UPDATE"),
        ("hr", "DELETE", r"^/api/hr/requests/\d+$", "REQUESTS_DELETE"),
        ("hr", "POST", r"^/api/hr/requests/\d+/(?:approve|reject)$", "REQUESTS_REVIEW"),
        ("hr", "GET", r"^/api/hr/payroll(?:/\d+)?$", "PAYROLL_READ"),
        ("hr", "POST", r"^/api/hr/payroll(?:/preview|/generate)?$", "PAYROLL_CREATE"),
        ("hr", "POST", r"^/api/hr/payroll/\d+/(?:approve|pay)$", "PAYROLL_UPDATE"),
        # Branding/media management changes an existing business/product.
        ("business", "POST", r"^/api/business/current/logo$", "UPDATE"),
        ("inventories", "POST", r"^/api/inventories/\d+/images/upload$", "UPDATE"),
        ("inventories", "POST", r"^/api/inventories/\d+/images/[^/]+/primary$", "UPDATE"),
        ("inventories", "DELETE", r"^/api/inventories/\d+/images/[^/]+$", "UPDATE"),
        ("sales-documents", "POST", r"^/api/sales-documents/\d+/issue$", "ISSUE"),
        ("sales-documents", "POST", r"^/api/sales-documents/\d+/payments$", "PAYMENT"),
        ("sales-documents", "POST", r"^/api/sales-documents/\d+/cancel$", "CANCEL"),
        ("expenses", "POST", r"^/api/expenses/\d+/(approve|reject)$", "APPROVE"),
        ("expenses", "POST", r"^/api/expenses/\d+/pay$", "PAY"),
        ("financial-transactions", "POST", r"^/api/financial-transactions/\d+/reverse$", "REVERSE"),
        ("journal-entries", "POST", r"^/api/journal-entries/\d+/post$", "POST"),
        ("journal-entries", "POST", r"^/api/journal-entries/\d+/void$", "VOID"),
        ("payrolls", "POST", r"^/api/payrolls/\d+/approve$", "APPROVE"),
        ("payrolls", "POST", r"^/api/payrolls/\d+/pay$", "PAY"),
        ("employee-requests", "POST", r"^/api/employee-requests/\d+/(approve|reject)$", "REVIEW"),
        ("assets", "POST", r"^/api/assets/\d+/depreciate$", "DEPRECIATE"),
        ("assets", "POST", r"^/api/assets/\d+/dispose$", "DISPOSE"),
        ("tax-payment-records", "POST", r"^/api/tax-payment-records/\d+/pay$", "PAY"),
        ("subscriptions", "POST", r"^/api/subscriptions/checkout/[^/]+/(?:complete|cancel)$", "UPDATE"),
        ("subscriptions", "POST", r"^/api/subscriptions/\d+/change-plan(?:/(?:checkout|free))?$", "UPDATE"),
        ("subscriptions", "POST", r"^/api/subscriptions/\d+/renew/checkout$", "UPDATE"),
        ("subscriptions", "POST", r"^/api/subscriptions/\d+/resume$", "UPDATE"),
        ("subscriptions", "POST", r"^/api/subscriptions/\d+/retry-payment$", "UPDATE"),
        ("subscriptions", "POST", r"^/api/subscriptions/\d+/cancel$", "CANCEL"),
        ("loans", "POST", r"^/api/loans/\d+/payments$", "PAY"),
        ("tax-engine", "POST", r"^/api/tax-engine/(seed|updates/.*)$", "ADMIN"),
        ("accounting", "POST", r"^/api/accounting/inbox/\d+/confirm$", "CONFIRM"),
        ("accounting", "POST", r"^/api/accounting/inbox/\d+/reject$", "REJECT"),
        ("accounting", "POST", r"^/api/accounting/journal-interpretation$", "READ"),
    ]

    def resolve(self, module: str | None, method: str, path: str | None = None) -> str | None:
        if not module:
            return None

        method = method.upper()
        path = path or ""

        # Session/workspace switching is authenticated at the session layer and
        # the switch service verifies that the target BusinessUser belongs to
        # the same user. It is not a business CRUD permission.
        if module == "authentication" and path in {
            "/api/authentication/switch-options",
            "/api/authentication/switch-business",
            "/api/authentication/select-business",
        }:
            return None

        for action_module, action_method, pattern, action in self.ACTION_OVERRIDES:
            if module == action_module and method == action_method and re.match(pattern, path):
                return f"{module.replace('-', '_').upper()}_{action}"

        action_map = {
            "GET": "READ",
            "POST": "CREATE",
            "PUT": "UPDATE",
            "PATCH": "UPDATE",
            "DELETE": "DELETE",
        }
        action = action_map.get(method)
        if action is None:
            return None
        return f"{module.replace('-', '_').upper()}_{action}"


permission_resolver = PermissionResolver()
