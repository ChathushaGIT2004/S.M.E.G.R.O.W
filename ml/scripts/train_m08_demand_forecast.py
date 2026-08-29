import sys
from pathlib import Path

BACKEND=Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path: sys.path.insert(0,str(BACKEND))

from ml.models.forecasting.m01_temporal_context.service import TemporalEventService
from ml.models.forecasting.m08_demand_forecast.trainer import GlobalDemandTrainer

if __name__=='__main__':
    print('='*60)
    print('SMEGROW GLOBAL DEMAND MODEL TRAINING')
    print('='*60)
    md=GlobalDemandTrainer(TemporalEventService()).train_from_model2_manifest()
    print('GLOBAL DEMAND MODEL TRAINED SUCCESSFULLY')
    for k,v in md.items():
        if k!='sources': print(f'{k}: {v}')
    print('sources:')
    for src in md.get('sources',[]): print(f" - {src.get('id')}: {src.get('rows_loaded',src.get('rows'))} rows")
