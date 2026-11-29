"""Rule-based spatial assistant answering from the structured plan (no LLM needed)."""
from collections import Counter

def ask(plan: dict, q: str) -> dict:
    q = q.lower(); R = plan["rooms"]; D = plan["doors"]
    if not R:
        return {"answer": "No rooms were detected in this plan.", "highlight": []}
    if "exit" in q or "escape" in q or "emergency" in q:
        ex = [d for d in D if d["exit"]]
        if not ex:
            return {"answer": "No exterior exit was detected.", "highlight": []}
        rs = {r["name"] for d in ex for r in R if r["id"] in d["rooms"]}
        return {"answer": f"{len(ex)} exterior exit(s) found, shown in red" + (f" (serving {', '.join(rs)})." if rs else "."),
                "highlight": [], "doors": [d["id"] for d in ex]}
    if "largest" in q or "biggest" in q:
        r = max(R, key=lambda r: r["area"]); return {"answer": f"The {r['name']} is largest at about {r['area']} m².", "highlight": [r["id"]]}
    if "smallest" in q:
        r = min(R, key=lambda r: r["area"]); return {"answer": f"The {r['name']} is smallest at about {r['area']} m².", "highlight": [r["id"]]}
    if "total" in q:
        return {"answer": f"Total detected floor area is {round(sum(r['area'] for r in R), 1)} m².", "highlight": []}
    if "window" in q:
        return {"answer": f"{len(plan.get('windows', []))} windows detected.", "highlight": []}
    if "door" in q:
        return {"answer": f"{len(D)} door openings detected, {sum(d['exit'] for d in D)} on the exterior.", "highlight": []}
    for w in ("kitchen", "bedroom", "bathroom", "living", "office", "dining", "hall"):
        if w in q:
            rs = [r for r in R if w in r["name"].lower()]
            if not rs: return {"answer": f"No {w} was detected.", "highlight": []}
            if "how many" in q: return {"answer": f"{len(rs)} {w}(s) detected.", "highlight": [r['id'] for r in rs]}
            names = "; ".join(f"{r['name']} ({r['area']} m², connects to {', '.join(R[c]['name'] for c in r['connects']) or 'nothing'})" for r in rs)
            return {"answer": names, "highlight": [r["id"] for r in rs]}
    if "how many" in q or "rooms" in q:
        c = Counter(r["name"] for r in R)
        return {"answer": f"{len(R)} spaces detected: " + ", ".join(f"{v} {k}" for k, v in c.items()) + ".", "highlight": []}
    return {"answer": "Try: how many rooms, largest room, where is the kitchen, show the emergency exit, total area.", "highlight": []}
