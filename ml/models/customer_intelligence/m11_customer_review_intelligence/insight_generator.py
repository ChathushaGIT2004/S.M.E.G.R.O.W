def generate_product_insights(ranking,trends=None):
    trend_map={x["product_id"]:x for x in (trends or [])}
    out=[]
    for r in ranking:
        name=r.get("product_name") or f"Product {r['product_id']}"
        score=r["product_score"]
        if score>=85:
            severity="POSITIVE"; title=f"Strong customer satisfaction: {name}"
        elif score>=65:
            severity="INFO"; title=f"Customer feedback opportunity: {name}"
        else:
            severity="WARNING"; title=f"Customer satisfaction needs attention: {name}"

        message=f"{name} has a customer score of {score}/100 (grade {r['grade']})."
        if r.get("top_complaints"):
            message += f" Main complaint: {r['top_complaints'][0]['category']}."
        trend=trend_map.get(r["product_id"])
        if trend and trend["direction"]=="DECLINING":
            severity="WARNING"
            message += f" Recent satisfaction declined by {abs(trend['change_points'])} points."

        out.append({
            "insight_type":"CUSTOMER_REVIEW",
            "severity":severity,
            "title":title,
            "message":message,
            "reference_type":"PRODUCT",
            "reference_id":r["product_id"],
            "metadata":{"score":score,"grade":r["grade"],"rank":r.get("rank"),"trend":trend}
        })
    return out
