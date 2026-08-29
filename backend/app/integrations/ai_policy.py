DEFAULT_CAPABILITIES = {
    "FREE": {"MODEL_2"},
    "BASIC": {"MODEL_2"},
    "STANDARD": {"MODEL_2","MODEL_3","MODEL_4","MODEL_6"},
    "PREMIUM": {"MODEL_2","MODEL_3","MODEL_4","MODEL_5","MODEL_6"},
}

def resolve_capabilities(plan_name=None, planfeatures=None):
    if isinstance(planfeatures, dict):
        explicit=planfeatures.get('ai_models') or planfeatures.get('AI_MODELS')
        if isinstance(explicit,list) and explicit:
            return {str(x).upper() for x in explicit}
    name=str(plan_name or 'FREE').strip().upper()
    if name in DEFAULT_CAPABILITIES: return set(DEFAULT_CAPABILITIES[name])
    if 'PREMIUM' in name or 'PRO' in name: return set(DEFAULT_CAPABILITIES['PREMIUM'])
    if 'STANDARD' in name: return set(DEFAULT_CAPABILITIES['STANDARD'])
    return set(DEFAULT_CAPABILITIES['BASIC'])

DEFAULT_AI_FEATURES = {
    "FREE": {"SALES_FORECAST", "BUSINESS_SCORE", "FINANCIAL_ANOMALY", "EXTERNAL_RISK"},
    "BASIC": {"SALES_FORECAST", "BUSINESS_SCORE", "FINANCIAL_ANOMALY", "EXTERNAL_RISK", "DEMAND_FORECAST", "FEEDBACK_SENTIMENT"},
    "STANDARD": {"SALES_FORECAST", "BUSINESS_SCORE", "FINANCIAL_ANOMALY", "EXTERNAL_RISK", "DEMAND_FORECAST", "FEEDBACK_SENTIMENT", "STOCK_RECOMMENDATION"},
    "PREMIUM": {"SALES_FORECAST", "BUSINESS_SCORE", "FINANCIAL_ANOMALY", "EXTERNAL_RISK", "DEMAND_FORECAST", "FEEDBACK_SENTIMENT", "STOCK_RECOMMENDATION"},
}

def resolve_ai_features(plan_name=None, planfeatures=None):
    if isinstance(planfeatures, dict):
        explicit=planfeatures.get('ai_insights') or planfeatures.get('AI_INSIGHTS') or planfeatures.get('ai_features')
        if isinstance(explicit,list) and explicit:
            features={str(x).upper() for x in explicit}
            if "BUSINESS_SCORE" in features:
                features.add("FINANCIAL_ANOMALY")
            return features
    name=str(plan_name or 'FREE').strip().upper()
    if name in DEFAULT_AI_FEATURES: return set(DEFAULT_AI_FEATURES[name])
    if 'PREMIUM' in name or 'PRO' in name: return set(DEFAULT_AI_FEATURES['PREMIUM'])
    if 'STANDARD' in name: return set(DEFAULT_AI_FEATURES['STANDARD'])
    if 'BASIC' in name: return set(DEFAULT_AI_FEATURES['BASIC'])
    return set(DEFAULT_AI_FEATURES['FREE'])
