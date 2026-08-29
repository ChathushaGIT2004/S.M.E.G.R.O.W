from ml.core.paths import model_data_dir, model_manifest, model_artifact_dir
DATA_DIR=model_data_dir("M02"); DATA_RAW=DATA_DIR/"raw"; DATA_PROCESSED=DATA_DIR/"processed"; DATASET_MANIFEST=model_manifest("M02"); ARTIFACT_DIR=model_artifact_dir("M02")
MODEL_FILE=ARTIFACT_DIR/"global_sales_pattern_v1.joblib"; METADATA_FILE=ARTIFACT_DIR/"metadata.json"; METRICS_FILE=ARTIFACT_DIR/"metrics.json"; TRAINING_SOURCES_FILE=ARTIFACT_DIR/"training_sources.json"
MODEL_NAME="SMEGROW Global Sales Baseline Model"; MODEL_VERSION="1.1.0"
