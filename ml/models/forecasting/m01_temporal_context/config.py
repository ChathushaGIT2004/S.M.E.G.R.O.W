from ml.core.paths import model_data_dir, model_manifest, model_artifact_dir
DATA_DIR=model_data_dir("M01"); DATA_RAW=DATA_DIR/"raw"; DATASET_MANIFEST=model_manifest("M01"); ARTIFACT_DIR=model_artifact_dir("M01")
MODEL_FILE=ARTIFACT_DIR/"smegrow_temporal_event_model_v1.joblib"; METADATA_FILE=ARTIFACT_DIR/"metadata.json"; VALIDATION_FILE=ARTIFACT_DIR/"validation.json"; FEATURE_SCHEMA_FILE=ARTIFACT_DIR/"feature_schema.json"; TRAINING_SOURCES_FILE=ARTIFACT_DIR/"training_sources.json"
MODEL_NAME="SMEGROW Temporal Context Model"; MODEL_VERSION="1.1.0"; MODEL_TYPE="deterministic_temporal_context_engine"
CRISIS_GROUPS={"CRISIS","DISRUPTION","WEATHER"}
REQUIRED_COLUMNS=["event_id","event_name","event_group","event_type","start_date","end_date","year","month","recurrence_type","is_public_holiday","is_school_related","is_religious","is_commercial","is_government_event","pre_event_days","post_event_days","default_intensity","expected_direction","affected_business_categories","source_name","source_url","source_published_date","confidence","notes"]
