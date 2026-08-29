from ml.core.paths import model_artifact_dir
ARTIFACT_DIR=model_artifact_dir("M08")
GLOBAL_MODEL_FILE=ARTIFACT_DIR/"global_demand_pattern_v1.joblib"; GLOBAL_METADATA_FILE=ARTIFACT_DIR/"global_metadata.json"; GLOBAL_METRICS_FILE=ARTIFACT_DIR/"global_metrics.json"; GLOBAL_SOURCES_FILE=ARTIFACT_DIR/"training_sources.json"
MODEL_NAME="SMEGROW Demand Forecast Model"; MODEL_VERSION="1.0.0"; LOCAL_MODEL_VERSION="1.0.0"
