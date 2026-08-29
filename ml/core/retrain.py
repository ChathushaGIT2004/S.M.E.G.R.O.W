from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import json, pandas as pd

def should_retrain(metadata_path, *, data_until, row_count, max_age_days, min_new_days, min_new_rows_ratio=0.10):
    p=Path(metadata_path)
    if not p.exists(): return True, "model_missing"
    try: md=json.loads(p.read_text(encoding='utf-8'))
    except Exception: return True, "metadata_unreadable"
    try:
        trained_at=pd.Timestamp(md['trained_at_utc'])
        now=pd.Timestamp(datetime.now(timezone.utc))
        if trained_at.tzinfo is None: trained_at=trained_at.tz_localize('UTC')
        if (now-trained_at).days >= max_age_days: return True, "model_stale"
    except Exception: return True, "training_time_unknown"
    try:
        previous_until=pd.Timestamp(md['training_data_until']).normalize()
        current_until=pd.Timestamp(data_until).normalize()
        if (current_until-previous_until).days >= min_new_days: return True, "enough_new_days"
    except Exception: return True, "data_cutoff_unknown"
    prev_rows=max(int(md.get('training_rows',0)),1)
    if int(row_count) >= prev_rows*(1+float(min_new_rows_ratio)): return True, "enough_new_rows"
    return False, "existing_model_fresh"
