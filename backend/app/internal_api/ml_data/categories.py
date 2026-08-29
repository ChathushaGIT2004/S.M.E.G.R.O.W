from app.core.business_types import (
    business_type_aliases,
    normalize_business_category,
    trained_business_categories,
)

CATEGORIES = list(trained_business_categories())
ALIASES = business_type_aliases()

__all__ = ["CATEGORIES", "ALIASES", "normalize_business_category"]
