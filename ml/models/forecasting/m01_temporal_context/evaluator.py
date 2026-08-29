def evaluate_event_source(all_events, seasonal_events, crisis_events):
    return {
        "all_event_records": int(len(all_events)),
        "seasonal_event_records": int(len(seasonal_events)),
        "crisis_event_records": int(len(crisis_events)),
        "event_type_count": int(seasonal_events["event_type"].nunique()),
        "coverage_start": seasonal_events["start_date"].min().date().isoformat(),
        "coverage_end": seasonal_events["end_date"].max().date().isoformat(),
        "duplicate_event_ids": int(all_events["event_id"].duplicated().sum()),
        "invalid_date_ranges": int((all_events["end_date"] < all_events["start_date"]).sum()),
    }

def evaluate_context(context):
    problems = []
    if context["date"].duplicated().any():
        problems.append("duplicate_dates")
    if not context["date"].is_monotonic_increasing:
        problems.append("dates_not_monotonic")
    if ((context["max_event_intensity"] < 0) | (context["max_event_intensity"] > 1)).any():
        problems.append("invalid_intensity")
    return {
        "row_count": int(len(context)),
        "column_count": int(len(context.columns)),
        "event_days": int(context["has_event"].sum()),
        "multiple_event_days": int(context["has_multiple_events"].sum()),
        "valid": len(problems) == 0,
        "problems": problems,
    }
