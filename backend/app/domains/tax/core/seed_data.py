from datetime import date
from decimal import Decimal

IRD_VAT_PAGE = "https://www.ird.gov.lk/en/type%20of%20taxes/sitepages/value%20added%20tax%20%28vat%29.aspx"
IRD_VAT_2024_NOTICE = "https://www.ird.gov.lk/en/Lists/Latest%20News%20%20Notices/Attachments/577/PN_VAT_2024_-_01_26032024%20_E.pdf"
IRD_VAT_2026_NOTICE = "https://www.ird.gov.lk/ta/Lists/Latest%20News%20and%20Notices/Attachments/783/PN_VAT_2026-03_New_E.pdf"
IRD_SSCL_PAGE = "https://www.ird.gov.lk/en/type%20of%20taxes/sitepages/social%20security%20contribution%20levy%20%28sscl%29.aspx?menuid=1207"
IRD_SSCL_2026_ACT = "https://www.ird.gov.lk/ta/publications/Acts_SSCL/SSCL_Cons_Act_-_2026_Changes.pdf"
IRD_LATEST = "https://www.ird.gov.lk/en/sitepages/default.aspx"
IRD_NEWS = "https://www.ird.gov.lk/en/sitepages/news%20and%20notices.aspx"
IRD_TAX_CHART = "https://www.ird.gov.lk/en/publications/SitePages/tax_chart_2526.aspx?menuid=1404"

TAX_MASTERS = [
    ("Value Added Tax", "VAT", "INDIRECT", "Value Added Tax"),
    ("Social Security Contribution Levy", "SSCL", "LEVY", "Social Security Contribution Levy"),
    ("Income Tax", "INCOME_TAX", "DIRECT", "Income Tax"),
    ("Withholding Tax", "WHT", "WITHHOLDING", "Withholding Tax"),
    ("Advance Personal Income Tax", "APIT", "PAYROLL", "Advance Personal Income Tax"),
]

GENERAL_RATE_SEEDS = [
    ("VAT", Decimal("18.0000"), date(2024,1,1), None),
    ("SSCL", Decimal("2.5000"), date(2022,10,1), None),
]

RULE_SEEDS = [
    # tax, type, activity, quarter threshold, rolling threshold, taxable %, rate override, from, to, source, notes
    ("VAT", "REGISTRATION_THRESHOLD", "GENERAL", Decimal("15000000"), Decimal("60000000"), None, None,
     date(2024,1,1), None, IRD_VAT_PAGE, "VAT registration threshold."),
    ("VAT", "RATE_OVERRIDE", "FINANCIAL_SERVICE", None, None, None, Decimal("20.5"),
     date(2026,7,1), None, IRD_VAT_2026_NOTICE, "VAT on financial services from 1 July 2026."),

    ("SSCL", "REGISTRATION_THRESHOLD", "GENERAL", Decimal("15000000"), Decimal("60000000"), None, None,
     date(2024,1,1), date(2026,6,30), IRD_SSCL_2026_ACT, "Threshold before July 2026."),
    ("SSCL", "REGISTRATION_THRESHOLD", "GENERAL", Decimal("9000000"), Decimal("36000000"), None, None,
     date(2026,7,1), None, IRD_SSCL_2026_ACT, "Threshold from 1 July 2026."),
    ("SSCL", "LIABLE_TURNOVER", "IMPORT", None, None, Decimal("100"), None,
     date(2022,10,1), None, IRD_SSCL_PAGE, None),
    ("SSCL", "LIABLE_TURNOVER", "MANUFACTURING", None, None, Decimal("85"), None,
     date(2022,10,1), None, IRD_SSCL_PAGE, None),
    ("SSCL", "LIABLE_TURNOVER", "SERVICE", None, None, Decimal("100"), None,
     date(2022,10,1), None, IRD_SSCL_PAGE, None),
    ("SSCL", "LIABLE_TURNOVER", "FINANCIAL_SERVICE", None, None, Decimal("100"), None,
     date(2022,10,1), None, IRD_SSCL_PAGE, "Use attributable value addition as the input base."),
    ("SSCL", "LIABLE_TURNOVER", "REAL_ESTATE", None, None, Decimal("100"), None,
     date(2022,10,1), None, IRD_SSCL_PAGE, "Use liable value of improvements as the input base."),
    ("SSCL", "LIABLE_TURNOVER", "DISTRIBUTOR", None, None, Decimal("25"), None,
     date(2022,10,1), None, IRD_SSCL_PAGE, None),
    ("SSCL", "LIABLE_TURNOVER", "WHOLESALE_RETAIL", None, None, Decimal("50"), None,
     date(2022,10,1), None, IRD_SSCL_PAGE, None),
    ("SSCL", "EXEMPT_ACTIVITY", "FINANCIAL_SERVICE", None, None, None, None,
     date(2026,7,1), None, IRD_VAT_2026_NOTICE, "Financial services subject to VAT at 20.5% are exempt from SSCL."),
]

UPDATE_SOURCES = [
    ("IRD Latest Content", IRD_LATEST),
    ("IRD News and Notices", IRD_NEWS),
    ("IRD VAT", IRD_VAT_PAGE),
    ("IRD SSCL", IRD_SSCL_PAGE),
    ("IRD Tax Chart", IRD_TAX_CHART),
]
