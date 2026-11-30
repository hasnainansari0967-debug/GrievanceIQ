import re
from collections import Counter
try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    SKLEARN=True
except ImportError:
    SKLEARN=False

def analyze_complaints(rows):
    if len(rows)<2: return {"groups":[],"sklearn":SKLEARN,"total_groups":0}
    texts=[re.sub(r"[^a-z0-9\s]"," ",r["description"].lower()) for r in rows]
    if SKLEARN:
        matrix=TfidfVectorizer(stop_words="english").fit_transform(texts)
        sim=cosine_similarity(matrix)
    else:
        words=[set(t.split()) for t in texts]
        sim=[[len(words[i]&words[j])/max(1,len(words[i]|words[j])) for j in range(len(rows))] for i in range(len(rows))]
    used=set(); groups=[]
    for i in range(len(rows)):
        if i in used: continue
        members=[i]
        for j in range(i+1,len(rows)):
            score=sim[i,j] if SKLEARN else sim[i][j]
            if score>=0.25: members.append(j)
        if len(members)<2: continue
        used.update(members); items=[rows[k] for k in members]
        dept=Counter(x["department"] for x in items).most_common(1)[0][0]
        loc=Counter(x["location"] for x in items).most_common(1)[0][0]
        combined=" ".join(x["description"].lower() for x in items)
        if any(w in combined for w in ["wifi","internet","network","disconnect","slow"]):
            cause="Possible network capacity, access-point coverage, or ISP issue."
            action="Check access-point health, bandwidth use, outage logs and peak-hour load."
            evidence="Complaint text contains network/connectivity terms."
        elif any(w in combined for w in ["fan","light","electric","power"]):
            cause="Possible electrical maintenance or equipment fault."
            action="Inspect equipment, maintenance history and electrical supply."
            evidence="Complaint text contains electrical/equipment terms."
        elif any(w in combined for w in ["water","drinking","tap","supply"]):
            cause="Possible water availability, supply or distribution issue."
            action="Inspect supply schedule, storage levels and distribution points."
            evidence="Complaint text contains water/supply terms."
        else:
            cause="A recurring service-delivery issue needs investigation."
            action="Inspect the affected service and compare locations and maintenance records."
            evidence="The complaint descriptions have overlapping language."
        groups.append({"count":len(items),"department":dept,"location":loc,"cause":cause,
            "action":action,"evidence":evidence,"ids":[x["id"] for x in items]})
    groups.sort(key=lambda x:x["count"],reverse=True)
    return {"groups":groups,"sklearn":SKLEARN,"total_groups":len(groups)}