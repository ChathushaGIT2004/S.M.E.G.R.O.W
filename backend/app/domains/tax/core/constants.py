from enum import Enum


class TaxDirection(str, Enum):
    OUTPUT = "OUTPUT"
    INPUT = "INPUT"
    LIABILITY = "LIABILITY"
    ESTIMATE = "ESTIMATE"


class SupplyTaxStatus(str, Enum):
    STANDARD = "STANDARD"
    ZERO_RATED = "ZERO_RATED"
    EXEMPT = "EXEMPT"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"


class BusinessActivity(str, Enum):
    GENERAL = "GENERAL"
    IMPORT = "IMPORT"
    MANUFACTURING = "MANUFACTURING"
    SERVICE = "SERVICE"
    FINANCIAL_SERVICE = "FINANCIAL_SERVICE"
    REAL_ESTATE = "REAL_ESTATE"
    DISTRIBUTOR = "DISTRIBUTOR"
    WHOLESALE_RETAIL = "WHOLESALE_RETAIL"


class VersionAction(str, Enum):
    RATE = "RATE"
    RULE = "RULE"
    REFERENCE_ONLY = "REFERENCE_ONLY"
