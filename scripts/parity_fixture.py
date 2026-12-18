"""Record the Python ranking for every evaluation question, so the browser version can be
checked against it (frontend/src/search.test.ts and tests/test_search.py).

  python scripts/parity_fixture.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.search import Index  # noqa: E402

idx = Index.load("frontend/public/index.json")
qs = json.loads(Path("data/eval-questions.json").read_text(encoding="utf-8"))
cases = [{"q": q, "ids": [h.chunk["id"] for h in idx.search(q, k=5)], "covered": idx.covered(q)}
         for q in [q for q, _ in qs["in_scope"]] + qs["off_topic"]]
Path("frontend/src/parity.json").write_text(json.dumps(cases, indent=1), encoding="utf-8")
print(len(cases), "cases")
