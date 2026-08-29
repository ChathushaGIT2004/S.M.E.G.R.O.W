import json
from pathlib import Path

import pytest

from app.core.business_types import normalize_business_category, trained_business_categories
from app.domains.business.businesses.schema import BusinessCreate


def test_business_type_catalog_matches_trained_m02_metadata():
    root = Path(__file__).resolve().parents[2]
    metadata = json.loads((root / "storage" / "models" / "M02" / "active" / "metadata.json").read_text(encoding="utf-8"))
    assert set(trained_business_categories()) == set(metadata["categories"])


def test_legacy_aliases_normalize_to_trained_codes():
    assert normalize_business_category("SPICE_MANUFACTURING", strict=True) == "SPICE_FOOD_MANUFACTURING"
    assert normalize_business_category("Beauty Salon", strict=True) == "BEAUTY_GROOMING"
    assert normalize_business_category("hardware store", strict=True) == "HARDWARE_CONSTRUCTION"


def test_business_create_stores_canonical_category():
    payload = BusinessCreate(name="Demo", industry="spice")
    assert payload.industry == "SPICE_FOOD_MANUFACTURING"


def test_unknown_category_is_rejected():
    with pytest.raises(ValueError):
        normalize_business_category("NOT_A_TRAINED_CATEGORY", strict=True)
