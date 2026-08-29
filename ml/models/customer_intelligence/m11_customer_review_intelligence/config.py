from ml.core.paths import model_artifact_dir
ARTIFACTS_DIR=model_artifact_dir("M11")
ASPECT_MODEL=ARTIFACTS_DIR/"aspect_classifier.joblib"; COMPLAINT_MODEL=ARTIFACTS_DIR/"complaint_classifier.joblib"; COMPLAINT_CATEGORY_MODEL=ARTIFACTS_DIR/"complaint_category_classifier.joblib"; SUGGESTION_MODEL=ARTIFACTS_DIR/"suggestion_classifier.joblib"; SUGGESTION_CATEGORY_MODEL=ARTIFACTS_DIR/"suggestion_category_classifier.joblib"; METRICS_FILE=ARTIFACTS_DIR/"metrics.json"
