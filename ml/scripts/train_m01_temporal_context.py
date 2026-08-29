import argparse
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from ml.models.forecasting.m01_temporal_context.config import DATASET_MANIFEST
from ml.models.forecasting.m01_temporal_context.trainer import TemporalEventTrainer


def main():
    parser = argparse.ArgumentParser(description='Rebuild SMEGROW Model 1 using all enabled event datasets in datasets.json.')
    parser.add_argument('--manifest', default=str(DATASET_MANIFEST))
    args = parser.parse_args()

    print('=' * 68)
    print('SMEGROW MODEL 1 - MULTI-DATASET TEMPORAL BUILD')
    print('=' * 68)
    print('Manifest:', args.manifest)
    metadata = TemporalEventTrainer(args.manifest).train()
    print('\nMODEL 1 BUILT SUCCESSFULLY')
    print(json.dumps(metadata, indent=2, default=str))


if __name__ == '__main__':
    main()
