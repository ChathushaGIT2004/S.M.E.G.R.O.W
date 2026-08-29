import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from ml.core.dataset_registry import load_manifest
from ml.models.forecasting.m01_temporal_context.config import DATASET_MANIFEST as MODEL1_MANIFEST
from ml.models.forecasting.m02_global_sales_baseline.config import DATASET_MANIFEST as MODEL2_MANIFEST
from ml.models.customer_intelligence.m10_feedback_sentiment.config import MANIFEST as SENTIMENT_MANIFEST


def show(title, path):
    manifest = load_manifest(path)
    print('\n' + title)
    print('-' * len(title))
    for item in manifest.get('datasets', []):
        status = 'ENABLED' if item.get('enabled', True) else 'DISABLED'
        print(f"[{status}] {item.get('id')} -> {item.get('file')}" )


if __name__ == '__main__':
    show('MODEL 1 MANUAL EVENT DATASETS', MODEL1_MANIFEST)
    show('MODEL 2 MANUAL GLOBAL SALES DATASETS (also used by GLOBAL DEMAND)', MODEL2_MANIFEST)
    show('FEEDBACK SENTIMENT MANUAL DATASETS', SENTIMENT_MANIFEST)
