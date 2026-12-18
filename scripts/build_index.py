"""Build the search index used by both the API and the browser demo.

  python scripts/build_index.py

Reads data/handbook-chunks.json and writes frontend/public/index.json.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.search import STOPWORDS, build_lsa  # noqa: E402

data = json.loads(Path("data/handbook-chunks.json").read_text(encoding="utf-8"))
data["stopwords"] = STOPWORDS
data["lsa"] = build_lsa(data["chunks"])
out = Path("frontend/public/index.json")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
print(f"{out}: {out.stat().st_size / 1e6:.2f} MB, LSA explains {data['lsa']['explained_variance']:.0%} of term variance")
