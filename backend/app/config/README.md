# SMEGROW configuration catalogs

## `business_types.json`

This is the single human-readable catalog for SME business categories used by business registration, Business Administration, backend validation, backend ML-data category normalization, and the separate ML service.

The **`code`** is the machine value stored in `businesses.industry` and passed to ML. The current 12 codes are the categories recorded in the trained M02 metadata.

The **`label`**, **`description`**, and **`examples`** are user-facing and can be improved without retraining.

The **`aliases`** keep older/friendly values compatible (for example `SPICE_MANUFACTURING` → `SPICE_FOOD_MANUFACTURING`).

If you add a canonical category that M02 has not seen, mark it `trained: false` until the model is retrained and evaluated.

## `platform_catalog.json`

This remains the System Administration catalog for subscription features, AI tags, permissions, roles and role profiles. Machine keys are unchanged; labels/descriptions were made clearer.
