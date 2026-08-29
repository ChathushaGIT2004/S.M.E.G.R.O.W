from collections import defaultdict
from datetime import datetime
from statistics import mean

class ReviewTrendAnalyzer:
    def _dt(self,v):
        if isinstance(v,datetime): return v
        return datetime.fromisoformat(str(v).replace("Z","+00:00"))

    def analyze(self,reviews):
        grouped=defaultdict(list)
        for r in reviews:
            if r.get("product_id") is not None and r.get("created_at"):
                grouped[r["product_id"]].append(r)

        out=[]
        for pid,rows in grouped.items():
            rows.sort(key=lambda r:self._dt(r["created_at"]))
            if len(rows)<6: continue
            split=max(1,int(len(rows)*0.7))
            old,new=rows[:split],rows[split:]
            old_avg=mean(float(r.get("review_score",50)) for r in old)
            new_avg=mean(float(r.get("review_score",50)) for r in new)
            change=new_avg-old_avg
            if change<=-10: direction="DECLINING"
            elif change>=10: direction="IMPROVING"
            else: direction="STABLE"
            out.append({
                "product_id":pid,
                "product_name":rows[0].get("product_name"),
                "previous_average_score":round(old_avg,2),
                "recent_average_score":round(new_avg,2),
                "change_points":round(change,2),
                "direction":direction,
                "recent_trend_score":round(max(0,min(1,0.5+change/40)),4)
            })
        return out
