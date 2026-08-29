import joblib
from .common import clean_text
from .config import ASPECT_MODEL, COMPLAINT_MODEL, COMPLAINT_CATEGORY_MODEL, SUGGESTION_MODEL, SUGGESTION_CATEGORY_MODEL

class CustomerReviewPredictors:
    def __init__(self):
        self.aspect = joblib.load(ASPECT_MODEL)
        self.complaint = joblib.load(COMPLAINT_MODEL)
        self.complaint_category = joblib.load(COMPLAINT_CATEGORY_MODEL)
        self.suggestion = joblib.load(SUGGESTION_MODEL)
        self.suggestion_category = joblib.load(SUGGESTION_CATEGORY_MODEL)

    def predict(self, review):
        text = clean_text(review)
        aspect = str(self.aspect.predict([text])[0])

        is_complaint = bool(int(self.complaint.predict([text])[0]))
        complaint_conf = float(max(self.complaint.predict_proba([text])[0]))
        complaint_category = str(self.complaint_category.predict([text])[0]) if is_complaint else "NONE"

        is_suggestion = bool(int(self.suggestion.predict([text])[0]))
        suggestion_conf = float(max(self.suggestion.predict_proba([text])[0]))
        suggestion_category = str(self.suggestion_category.predict([text])[0]) if is_suggestion else "NONE"

        return {
            "primary_aspect": aspect,
            "is_complaint": is_complaint,
            "complaint_confidence": round(complaint_conf,4),
            "complaint_category": complaint_category,
            "is_suggestion": is_suggestion,
            "suggestion_confidence": round(suggestion_conf,4),
            "suggestion_category": suggestion_category,
        }
