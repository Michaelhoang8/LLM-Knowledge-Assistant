"""Score search on hand-written questions and write frontend/public/eval.json.

  python scripts/evaluate.py

A question counts as found when any section from one of its expected pages
appears in the top results. Off-topic questions check that the assistant says
the handbook does not cover them instead of answering anyway.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.search import Index  # noqa: E402

idx = Index.load("frontend/public/index.json")
qs = json.loads(Path("data/eval-questions.json").read_text(encoding="utf-8"))

results, rows = {}, []
for mode in ("bm25", "lsa", "hybrid"):
    h1 = h3 = h5 = 0
    rr = 0.0
    for q, pages in qs["in_scope"]:
        hits = idx.search(q, k=10, mode=mode)
        ranks = [i for i, h in enumerate(hits) if h.chunk["page"] in pages]
        r = int(ranks[0]) if ranks else None
        h1 += int(r == 0)
        h3 += r is not None and r < 3
        h5 += r is not None and r < 5
        rr += 1 / (r + 1) if r is not None else 0
        if mode == "hybrid":
            rows.append({"q": q, "rank": None if r is None else r + 1, "top": hits[0].chunk["title"] if hits else None})
    n = len(qs["in_scope"])
    results[mode] = {"hit1": round(h1 / n, 3), "hit3": round(h3 / n, 3), "hit5": round(h5 / n, 3), "mrr": round(rr / n, 3)}

covered_in = int(sum(idx.covered(q) for q, _ in qs["in_scope"]))
covered_off = int(sum(idx.covered(q) for q in qs["off_topic"]))
out = {"questions": len(qs["in_scope"]), "off_topic": len(qs["off_topic"]), "modes": results,
       "answers_in_scope": covered_in, "declined_off_topic": len(qs["off_topic"]) - covered_off, "rows": rows}
Path("frontend/public/eval.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
for r in rows:
    if r["rank"] != 1:
        print(r)
