from __future__ import annotations

from pathlib import Path
import pandas as pd

from ml.core.categories import normalize_business_category
from ml.core.dataset_registry import (
    load_all_manifest_datasets,
    load_manifest,
    enabled_entries,
    read_manifest_dataset,
)
from .config import DATASET_MANIFEST


ALIASES = {
    'date': ['date', 'sales_date', 'transaction_date'],
    'source_business_id': ['source_business_id', 'business_id', 'store_id', 'shop_id'],
    'business_category': ['business_category', 'category', 'business_type', 'industry'],
    'subcategory': ['subcategory', 'sub_category'],
    'product_name': ['product_name', 'item_name', 'product'],
    'quantity_sold': ['quantity_sold', 'quantity', 'qty'],
    'unit_price': ['unit_price', 'price'],
    'sales_revenue': ['sales_revenue', 'total_sales', 'revenue', 'sales', 'net_sales'],
    'district': ['district', 'location', 'region'],
    'business_size': ['business_size', 'size'],
    'sales_channel': ['sales_channel', 'channel'],
    'customer_type': ['customer_type'],
    'transaction_count': ['transaction_count', 'invoice_count', 'order_count'],
    'is_synthetic': ['is_synthetic'],
    'data_source': ['data_source', 'source'],
}


def _find(df: pd.DataFrame, names: list[str]):
    lookup = {str(c).strip().lower(): c for c in df.columns}
    for name in names:
        if name.lower() in lookup:
            return lookup[name.lower()]
    return None


def standardize_external_sales(df: pd.DataFrame, *, dataset_id: str = 'SOURCE_1') -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)

    for target, names in ALIASES.items():
        src = _find(df, names)
        if src is not None:
            out[target] = df[src]

    missing = [c for c in ['date', 'business_category', 'sales_revenue'] if c not in out]
    if missing:
        raise ValueError(f'Model 2 dataset missing required columns: {missing}')

    if 'source_business_id' not in out:
        # Keep different files separate instead of merging all missing IDs into SOURCE_1.
        out['source_business_id'] = str(dataset_id)

    out['date'] = pd.to_datetime(out['date'], errors='coerce').dt.normalize()
    out = out.dropna(subset=['date']).copy()

    out['business_category'] = out['business_category'].map(normalize_business_category)
    out['sales_revenue'] = pd.to_numeric(out['sales_revenue'], errors='coerce').fillna(0.0).clip(lower=0)

    if 'quantity_sold' in out:
        out['quantity_sold'] = pd.to_numeric(out['quantity_sold'], errors='coerce').fillna(0.0).clip(lower=0)
    else:
        out['quantity_sold'] = 0.0

    if 'transaction_count' in out:
        out['transaction_count'] = pd.to_numeric(out['transaction_count'], errors='coerce').fillna(0.0).clip(lower=0)

    out['source_business_id'] = out['source_business_id'].astype(str).str.strip()
    out.loc[out['source_business_id'].eq(''), 'source_business_id'] = str(dataset_id)

    return out.reset_index(drop=True)


def load_external_sales(path, sheet=None):
    """Backward-compatible single-file loader."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)

    if path.suffix.lower() in {'.xlsx', '.xls'}:
        df = pd.read_excel(path, sheet_name=sheet or 0)
    elif path.suffix.lower() == '.csv':
        df = pd.read_csv(path)
    else:
        raise ValueError('Use .xlsx, .xls or .csv')

    return standardize_external_sales(df, dataset_id=path.stem)


def load_global_sales_from_manifest(manifest_path=DATASET_MANIFEST):
    manifest_path = Path(manifest_path)
    manifest = load_manifest(manifest_path)
    entries = enabled_entries(manifest)

    frames = []
    source_report = []

    for entry in entries:
        raw = read_manifest_dataset(entry, manifest_path)
        dataset_id = str(entry.get('id') or Path(str(entry['file'])).stem)
        cleaned = standardize_external_sales(raw, dataset_id=dataset_id)

        # By default, namespace business IDs by dataset to prevent accidental
        # collisions such as BIZ_0001 appearing in several unrelated files.
        # Set namespace_business_ids=false only when IDs are already globally
        # unique and intentionally refer to the same businesses across files.
        if entry.get('namespace_business_ids', True):
            cleaned['source_business_id'] = (
                dataset_id + '::' + cleaned['source_business_id'].astype(str)
            )

        # Optional category/default overrides can be declared in JSON.
        defaults = entry.get('defaults') or {}
        if defaults.get('business_category'):
            cleaned['business_category'] = normalize_business_category(defaults['business_category'])
        if 'is_synthetic' in defaults and 'is_synthetic' not in cleaned.columns:
            cleaned['is_synthetic'] = defaults['is_synthetic']
        if 'data_source' in defaults and 'data_source' not in cleaned.columns:
            cleaned['data_source'] = defaults['data_source']

        frames.append(cleaned)
        source_report.append({
            'id': dataset_id,
            'name': entry.get('name') or dataset_id,
            'file': entry.get('file'),
            'rows_loaded': int(len(cleaned)),
            'categories': sorted(cleaned['business_category'].dropna().unique().tolist()),
            'source_business_count': int(cleaned['source_business_id'].nunique()),
            'date_start': cleaned['date'].min().date().isoformat() if len(cleaned) else None,
            'date_end': cleaned['date'].max().date().isoformat() if len(cleaned) else None,
        })

    if not frames:
        raise ValueError('No Model 2 datasets were loaded from the manifest.')

    combined = pd.concat(frames, ignore_index=True, sort=False)
    return combined, source_report
