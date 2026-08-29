from pathlib import Path
import json, joblib

def ensure_dir(path):
    p=Path(path); p.mkdir(parents=True,exist_ok=True); return p

def save_bundle(path, bundle):
    path=Path(path); ensure_dir(path.parent); joblib.dump(bundle,path); return path

def load_bundle(path):
    return joblib.load(Path(path))

def save_json(path, value):
    path=Path(path); ensure_dir(path.parent); path.write_text(json.dumps(value,indent=2,default=str),encoding='utf-8'); return path

def load_json(path, default=None):
    path=Path(path)
    if not path.exists(): return default
    return json.loads(path.read_text(encoding='utf-8'))
