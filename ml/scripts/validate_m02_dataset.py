import argparse
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from ml.models.forecasting.m02_global_sales_baseline.config import DATASET_MANIFEST
from ml.models.forecasting.m02_global_sales_baseline.loader import load_global_sales_from_manifest


def main():
    p = argparse.ArgumentParser(description='Validate all enabled Model 2 datasets from datasets.json')
    p.add_argument('--manifest', default=str(DATASET_MANIFEST))
    a = p.parse_args()

    df, report = load_global_sales_from_manifest(a.manifest)
    summary = {
        'valid': True,
        'combined_rows': int(len(df)),
        'source_business_count': int(df['source_business_id'].nunique()),
        'categories': sorted(df['business_category'].dropna().unique().tolist()),
        'date_start': df['date'].min().date().isoformat() if len(df) else None,
        'date_end': df['date'].max().date().isoformat() if len(df) else None,
        'datasets': report,
    }
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
