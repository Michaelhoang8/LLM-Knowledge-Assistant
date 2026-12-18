"""Handbook Desk API.

/api/search   ranked handbook sections for a question
/api/ask      an answer quoted straight from the handbook, plus a written answer
              when OPENAI_API_KEY is set. Written answers must cite the sections
              they were given; citations to anything else are removed.
The built frontend (frontend/dist) is served from / when it exists.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Callable, List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .search import Index

load_dotenv()

ROOT = Path(__file__).resolve().parents[2]
INDEX_PATH = Path(os.getenv("INDEX_PATH", ROOT / "frontend/public/index.json"))
SYSTEM_PROMPT = """You answer questions about a staff handbook using only the numbered
sections provided. Cite every claim with the section number in square brackets, like [2].
If the sections do not answer the question, reply exactly: NOT_COVERED
Keep answers under 120 words and use plain language."""

index = Index.load(INDEX_PATH)
app = FastAPI(title="Handbook Desk API")


class Turn(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=4000)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    history: List[Turn] = Field(default_factory=list, max_length=6)


def hit_json(h) -> dict:
    c = h.chunk
    return {"id": c["id"], "title": c["title"], "heading": c["heading"], "area": c["area"],
            "url": c["url"], "text": c["text"], "score": round(h.score, 5),
            "keyword_rank": None if h.bm25_rank is None else h.bm25_rank + 1,
            "concept_rank": None if h.lsa_rank is None else h.lsa_rank + 1}


def openai_writer() -> Optional[Callable[[list[dict]], str]]:
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        return None
    from openai import OpenAI

    client = OpenAI(api_key=key)
    model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

    def write(messages: list[dict]) -> str:
        out = client.chat.completions.create(model=model, messages=messages, temperature=0.1)
        return out.choices[0].message.content or ""

    return write


writer: Optional[Callable[[list[dict]], str]] = openai_writer()


def check_citations(text: str, n_sources: int) -> tuple[str, list[int]]:
    """Keep only citations that point at a section we actually sent."""
    cited = []

    def keep(m: re.Match) -> str:
        k = int(m.group(1))
        if 1 <= k <= n_sources:
            cited.append(k)
            return m.group(0)
        return ""

    cleaned = re.sub(r"\[(\d+)\]", keep, text)
    return re.sub(r"\s{2,}", " ", cleaned).strip(), sorted(set(cited))


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "sections": len(index.chunks), "writer": writer is not None,
            "snapshot": index.data.get("snapshot")}


@app.get("/api/search")
def search(q: str, k: int = 5) -> dict:
    return {"hits": [hit_json(h) for h in index.search(q, k=max(1, min(k, 10)))]}


@app.post("/api/ask")
def ask(req: AskRequest) -> dict:
    hits = index.search(req.question, k=5)
    if not hits or not index.covered(req.question):
        return {"covered": False, "quotes": [], "written": None, "sources": [hit_json(h) for h in hits[:3]]}

    result = {"covered": True, "quotes": index.extract(req.question, hits),
              "sources": [hit_json(h) for h in hits], "written": None}
    if writer is None:
        return result

    numbered = "\n\n".join(f"[{i}] {h.chunk['title']} - {h.chunk['heading']}\n{h.chunk['text']}"
                           for i, h in enumerate(hits, 1))
    messages = [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "system", "content": f"Sections:\n\n{numbered}"}]
    messages += [{"role": t.role, "content": t.content} for t in req.history[-4:]]
    messages.append({"role": "user", "content": req.question})
    try:
        raw = writer(messages)
    except Exception as exc:  # noqa: BLE001 - surface provider errors plainly
        raise HTTPException(status_code=502, detail=f"The language model call failed: {exc}") from exc

    if raw.strip() == "NOT_COVERED":
        result["written"] = {"text": None, "citations": [], "declined": True}
    else:
        text, cited = check_citations(raw, len(hits))
        result["written"] = {"text": text, "citations": cited, "declined": False, "uncited": not cited}
    return result


dist = ROOT / "frontend/dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="site")
