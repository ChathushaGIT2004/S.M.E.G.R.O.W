import json
from pathlib import Path
import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from .common import clean_text, as_bool
from .config import (
    ARTIFACTS_DIR, ASPECT_MODEL, COMPLAINT_MODEL, COMPLAINT_CATEGORY_MODEL,
    SUGGESTION_MODEL, SUGGESTION_CATEGORY_MODEL, METRICS_FILE
)

def tfidf():
    return TfidfVectorizer(
        ngram_range=(1,3), min_df=2, max_df=0.98,
        max_features=120000, sublinear_tf=True, strip_accents="unicode"
    )

def metrics(y_true, y_pred):
    return {
        "accuracy": float(accuracy_score(y_true,y_pred)),
        "precision_weighted": float(precision_score(y_true,y_pred,average="weighted",zero_division=0)),
        "recall_weighted": float(recall_score(y_true,y_pred,average="weighted",zero_division=0)),
        "f1_weighted": float(f1_score(y_true,y_pred,average="weighted",zero_division=0)),
        "f1_macro": float(f1_score(y_true,y_pred,average="macro",zero_division=0)),
        "classification_report": classification_report(y_true,y_pred,output_dict=True,zero_division=0)
    }

def train_multiclass(df, label_col, output):
    data = df[["review",label_col]].dropna().copy()
    data["review"] = data["review"].map(clean_text)
    data[label_col] = data[label_col].astype(str).str.upper().str.strip()
    data = data[data["review"].str.len() >= 3].drop_duplicates()

    Xtr,Xte,ytr,yte = train_test_split(
        data["review"], data[label_col], test_size=0.2,
        random_state=42, stratify=data[label_col]
    )
    pipe = Pipeline([
        ("tfidf",tfidf()),
        ("classifier",LinearSVC(C=1.0,class_weight="balanced",random_state=42))
    ])
    pipe.fit(Xtr,ytr)
    pred = pipe.predict(Xte)
    result = metrics(yte,pred)
    result.update({"rows":len(data),"train_rows":len(Xtr),"test_rows":len(Xte),"classes":list(map(str,pipe.classes_))})
    output.parent.mkdir(parents=True,exist_ok=True)
    joblib.dump(pipe,output)
    return result

def train_binary(df, label_col, output):
    data = df[["review",label_col]].dropna().copy()
    data["review"] = data["review"].map(clean_text)
    data[label_col] = data[label_col].map(as_bool).astype(int)
    data = data[data["review"].str.len() >= 3].drop_duplicates()

    Xtr,Xte,ytr,yte = train_test_split(
        data["review"], data[label_col], test_size=0.2,
        random_state=42, stratify=data[label_col]
    )
    pipe = Pipeline([
        ("tfidf",tfidf()),
        ("classifier",LogisticRegression(C=2.0,max_iter=2500,class_weight="balanced",random_state=42))
    ])
    pipe.fit(Xtr,ytr)
    pred = pipe.predict(Xte)
    result = metrics(yte,pred)
    result.update({"rows":len(data),"train_rows":len(Xtr),"test_rows":len(Xte),"classes":[0,1]})
    output.parent.mkdir(parents=True,exist_ok=True)
    joblib.dump(pipe,output)
    return result

def train_all(csv_path):
    df = pd.read_csv(csv_path,low_memory=False)
    required = {"review","primary_aspect","is_complaint","complaint_category","is_suggestion","suggestion_category"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    result = {
        "aspect_model": train_multiclass(df,"primary_aspect",ASPECT_MODEL),
        "complaint_model": train_binary(df,"is_complaint",COMPLAINT_MODEL),
        "complaint_category_model": train_multiclass(
            df[df["complaint_category"].astype(str).str.upper()!="NONE"],
            "complaint_category",COMPLAINT_CATEGORY_MODEL
        ),
        "suggestion_model": train_binary(df,"is_suggestion",SUGGESTION_MODEL),
        "suggestion_category_model": train_multiclass(
            df[df["suggestion_category"].astype(str).str.upper()!="NONE"],
            "suggestion_category",SUGGESTION_CATEGORY_MODEL
        ),
    }
    ARTIFACTS_DIR.mkdir(parents=True,exist_ok=True)
    METRICS_FILE.write_text(json.dumps(result,indent=2),encoding="utf-8")
    return result
