from .predictor import TemporalEventPredictor

class TemporalEventService:
    def __init__(self, predictor=None):
        self.predictor = predictor or TemporalEventPredictor()

    def get_context(self, start_date, end_date=None):
        return self.predictor.generate_context(start_date, end_date)

    def upcoming_events(self, reference_date, horizon_days=60):
        return self.predictor.upcoming_events(reference_date, horizon_days=horizon_days)

    def encode_dataframe(self, df, date_column="date"):
        return self.predictor.apply_to_dataframe(df, date_column)

    def get_model_info(self):
        return self.predictor.info
