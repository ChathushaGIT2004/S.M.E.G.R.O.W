import math
from collections import defaultdict, Counter

class ProductRanker:
    @staticmethod
    def grade(score):
        if score >= 90: return "A+"
        if score >= 80: return "A"
        if score >= 70: return "B"
        if score >= 60: return "C"
        if score >= 50: return "D"
        return "E"

    def rank(self,reviews):
        grouped = defaultdict(list)
        for r in reviews:
            if r.get("product_id") is not None:
                grouped[r["product_id"]].append(r)

        output=[]
        for pid,rows in grouped.items():
            n=len(rows)
            ratings=[float(r["rating"]) for r in rows if r.get("rating") is not None]
            avg_rating=sum(ratings)/len(ratings) if ratings else 3.0
            sentiments=[float(r.get("sentiment_score",0)) for r in rows]
            avg_sent=sum(sentiments)/len(sentiments) if sentiments else 0.0
            pos=sum(1 for r in rows if r.get("sentiment")=="POSITIVE")
            neu=sum(1 for r in rows if r.get("sentiment")=="NEUTRAL")
            neg=sum(1 for r in rows if r.get("sentiment")=="NEGATIVE")
            complaints=sum(1 for r in rows if r.get("is_complaint"))
            positive_ratio=pos/n
            complaint_ratio=complaints/n
            rating_component=(max(1,min(5,avg_rating))-1)/4
            sentiment_component=(max(-1,min(1,avg_sent))+1)/2
            volume_component=min(1.0,math.log1p(n)/math.log1p(30))
            trend_component=max(0,min(1,float(rows[0].get("recent_trend_score",0.5))))

            score=100*(
                0.35*rating_component +
                0.25*sentiment_component +
                0.15*positive_ratio +
                0.10*volume_component +
                0.10*(1-complaint_ratio) +
                0.05*trend_component
            )
            cc=Counter(r.get("complaint_category") for r in rows if r.get("complaint_category") not in (None,"NONE"))
            output.append({
                "product_id":pid,
                "product_name":rows[0].get("product_name"),
                "review_count":n,
                "average_rating":round(avg_rating,2),
                "average_sentiment":round(avg_sent,4),
                "positive_count":pos,
                "neutral_count":neu,
                "negative_count":neg,
                "complaint_count":complaints,
                "product_score":round(score,2),
                "grade":self.grade(score),
                "top_complaints":[{"category":k,"count":v} for k,v in cc.most_common(5)]
            })
        output.sort(key=lambda x:(x["product_score"],x["review_count"]),reverse=True)
        for i,r in enumerate(output,1):
            r["rank"]=i
        return output
