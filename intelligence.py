import re
from collections import Counter, defaultdict

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    SKLEARN = True
except ImportError:
    SKLEARN = False


def clean_text(text):
    text = str(text or "").lower()

    # Normalize related electricity complaints
    pattern = (
        r"\b(electricity|electric|power|outage|"
        r"blackout|interrupted|interruption|"
        r"failure|cuts)\b"
    )

    text = re.sub(
        pattern,
        "powerissue electricity outage failure",
        text
    )

    return re.sub(r"[^a-z0-9\s]", " ", text).strip()


def analyze_complaints(rows):
    if len(rows) < 2:
        return {
            "groups": [],
            "sklearn": SKLEARN,
            "total_groups": 0
        }

    texts = [clean_text(r["description"]) for r in rows]

    if SKLEARN:
        vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            analyzer="word",
            sublinear_tf=True
        )
        matrix = vectorizer.fit_transform(texts)
        similarity = cosine_similarity(matrix)
    else:
        words = [set(t.split()) for t in texts]
        similarity = [
            [
                len(words[i] & words[j]) /
                max(1, len(words[i] | words[j]))
                for j in range(len(rows))
            ]
            for i in range(len(rows))
        ]

    threshold = 0.15
    graph = defaultdict(set)

    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            score = similarity[i][j]

            same_department = (
                rows[i]["department"].strip().lower()
                == rows[j]["department"].strip().lower()
            )

            if score >= threshold and same_department:
                graph[i].add(j)
                graph[j].add(i)

    visited = set()
    groups = []

    for start in range(len(rows)):
        if start in visited or not graph[start]:
            continue

        stack = [start]
        members = []

        while stack:
            node = stack.pop()

            if node in visited:
                continue

            visited.add(node)
            members.append(node)
            stack.extend(graph[node] - visited)

        if len(members) < 2:
            continue

        items = [rows[k] for k in members]

        department = Counter(
            x["department"] for x in items
        ).most_common(1)[0][0]

        location = Counter(
            x["location"] for x in items
        ).most_common(1)[0][0]

        combined = " ".join(texts[k] for k in members)

        if any(w in combined for w in [
            "wifi", "internet", "network",
            "disconnect", "slow", "wireless"
        ]):
            cause = (
                "Possible network capacity, access-point "
                "coverage, or ISP issue."
            )
            action = (
                "Check access-point health, bandwidth use, "
                "outage logs and peak-hour load."
            )
            evidence = (
                "Repeated network and connectivity terms "
                "appear in the complaint group."
            )
            investigation = [
                "Review network outage logs.",
                "Check access-point health.",
                "Compare peak-hour bandwidth usage."
            ]

        elif any(w in combined for w in [
            "fan", "light", "electric", "power"
        ]):
            cause = (
                "Possible electrical maintenance "
                "or equipment fault."
            )
            action = (
                "Inspect equipment, maintenance history "
                "and electrical supply."
            )
            evidence = (
                "Repeated electrical and equipment terms "
                "appear in the complaint group."
            )
            investigation = [
                "Inspect affected equipment.",
                "Review maintenance records.",
                "Check the electrical supply."
            ]

        elif any(w in combined for w in [
            "water", "drinking", "tap", "supply"
        ]):
            cause = (
                "Possible water availability, supply "
                "or distribution issue."
            )
            action = (
                "Inspect supply schedule, storage levels "
                "and distribution points."
            )
            evidence = (
                "Repeated water and supply terms "
                "appear in the complaint group."
            )
            investigation = [
                "Check water supply timings.",
                "Inspect storage levels.",
                "Check distribution points."
            ]

        else:
            cause = (
                "A recurring service-delivery issue "
                "needs investigation."
            )
            action = (
                "Inspect the affected service and compare "
                "locations and maintenance records."
            )
            evidence = (
                "Complaint descriptions have overlapping "
                "language within the same department."
            )
            investigation = [
                "Review the complaint history.",
                "Inspect the affected service.",
                "Compare locations and maintenance records."
            ]

        scores = []

        for a in range(len(members)):
            for b in range(a + 1, len(members)):
                i = members[a]
                j = members[b]
                scores.append(similarity[i][j])

        average_similarity = (
            sum(scores) / len(scores) if scores else 0
        )

        # Repeat Complaint Risk Scoring
        open_count = sum(
            1 for x in items
            if x.get("status", "Open") != "Resolved"
        )

        risk_score = min(
            100,
            len(items) * 15 + open_count * 5
        )

        if risk_score >= 65:
            risk_level = "High"
        elif risk_score >= 35:
            risk_level = "Medium"
        else:
            risk_level = "Low"

        groups.append({
            "count": len(items),
            "department": department,
            "location": location,
            "cause": cause,
            "action": action,
            "evidence": evidence,
            "investigation": investigation,
            "similarity": round(average_similarity * 100, 1),
            "ids": [x["id"] for x in items],
            "open_count": open_count,
            "risk_score": risk_score,
            "risk_level": risk_level
        })

    groups.sort(
        key=lambda x: x["risk_score"],
        reverse=True
    )

    return {
        "groups": groups,
        "sklearn": SKLEARN,
        "total_groups": len(groups)
    }