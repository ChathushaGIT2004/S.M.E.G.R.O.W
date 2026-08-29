from ml.core.paths import model_manifest, model_artifact_dir

MANIFEST = model_manifest("M10")
DATA_DIR = MANIFEST.parent
ARTIFACT_DIR = model_artifact_dir("M10")
MODEL_FILE = ARTIFACT_DIR / "sentiment_model.joblib"
METADATA_FILE = ARTIFACT_DIR / "metadata.json"
METRICS_FILE = ARTIFACT_DIR / "metrics.json"
SOURCES_FILE = ARTIFACT_DIR / "sources.json"

MODEL_NAME = "SMEGROW Feedback Sentiment Classifier"
MODEL_VERSION = "2.1.0"
