import sys
from pathlib import Path

BACKEND=Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path: sys.path.insert(0,str(BACKEND))

from ml.models.customer_intelligence.m10_feedback_sentiment.trainer import FeedbackSentimentTrainer

if __name__=='__main__':
    print('='*60)
    print('SMEGROW FEEDBACK SENTIMENT MODEL TRAINING')
    print('='*60)
    try:
        md=FeedbackSentimentTrainer().train_from_manifest()
    except Exception as exc:
        print(f'TRAINING NOT COMPLETED: {exc}')
        print('Add and enable a labelled dataset in app/ml/feedback_sentiment/data/datasets.json')
        raise
    print('FEEDBACK SENTIMENT MODEL TRAINED SUCCESSFULLY')
    for k,v in md.items():
        if k!='sources': print(f'{k}: {v}')
