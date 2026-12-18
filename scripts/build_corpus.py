"""Turn a checkout of the public-domain TTS Handbook into searchable sections.

Usage:
  git clone --depth 1 https://github.com/18F/handbook /tmp/handbook
  python scripts/build_corpus.py /tmp/handbook

Writes data/handbook-chunks.json. Only the HR and workplace parts of the
handbook are used: leave and travel, hiring and job changes, onboarding,
supervisors, training, and employee policies.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

SECTIONS = {
    "travel-and-leave": "Leave and travel",
    "hiring-staying-or-changing-jobs": "Hiring and changing jobs",
    "getting-started": "Getting started",
    "supervisor-resources": "Supervisors",
    "training-and-development": "Training",
    "general-information-and-resources": "Policies and resources",
}
MAX_WORDS = 220


def clean(md: str) -> str:
    md = re.sub(r"\{%.*?%\}", "", md, flags=re.S)          # Liquid tags
    md = re.sub(r"\{\{.*?\}\}", "", md, flags=re.S)
    md = re.sub(r"<!--.*?-->", "", md, flags=re.S)
    md = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md)            # images
    md = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", md)        # links -> text
    md = re.sub(r"<[^>]+>", "", md)                         # html tags
    md = re.sub(r"^\s*[-*+]\s+", "- ", md, flags=re.M)
    md = re.sub(r"[*_`]{1,3}([^*_`\n]+)[*_`]{1,3}", r"\1", md)
    md = md.replace("&amp;", "&").replace("&nbsp;", " ").replace("\\.", ".").replace("\\-", "-")
    # The handbook hard-wraps lines; join wrapped lines back into one, keeping list items apart.
    md = re.sub(r"(?<=\S)[ \t]*\n(?![ \t]*(?:- |\d+\.|\n|#|\|))[ \t]*(?=\S)", " ", md)
    return re.sub(r"\n{3,}", "\n\n", md).strip()


def split_sections(body: str) -> list[tuple[str, str]]:
    parts, heading, buf = [], "", []
    for line in body.splitlines():
        m = re.match(r"^(#{2,4})\s+(.*)", line)
        if m:
            if "".join(buf).strip():
                parts.append((heading, "\n".join(buf).strip()))
            heading, buf = m.group(2).strip(), []
        else:
            buf.append(line)
    if "".join(buf).strip():
        parts.append((heading, "\n".join(buf).strip()))
    return parts


def pieces(text: str) -> list[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    out, cur = [], []
    for p in paras:
        if cur and len(" ".join(cur).split()) + len(p.split()) > MAX_WORDS:
            out.append("\n\n".join(cur))
            cur = []
        cur.append(p)
    if cur:
        out.append("\n\n".join(cur))
    final = []
    for piece in out:
        if len(piece.split()) <= MAX_WORDS * 1.5:
            final.append(piece)
            continue
        lines, buf = re.split(r"(?<=[.!?])\s+|\n", piece), []
        for ln in lines:
            if buf and len(" ".join(buf).split()) + len(ln.split()) > MAX_WORDS:
                final.append(" ".join(buf))
                buf = []
            buf.append(ln)
        if buf:
            final.append(" ".join(buf))
    return final


def main(root: Path) -> None:
    commit = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    date = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%cs"], capture_output=True, text=True).stdout.strip()
    chunks = []
    for folder, label in SECTIONS.items():
        for path in sorted((root / "pages" / folder).rglob("*.md")):
            raw = path.read_text(encoding="utf-8")
            meta, body = {}, raw
            if raw.startswith("---"):
                _, fm, body = raw.split("---", 2)
                meta = yaml.safe_load(fm) or {}
            title = clean(str(meta.get("title") or path.stem.replace("-", " ").title())).strip('"')
            rel = path.relative_to(root).as_posix()
            kw = meta.get("keywords") or ""
            if isinstance(kw, list):
                kw = ", ".join(map(str, kw))
            for heading, text in split_sections(clean(body)):
                for i, piece in enumerate(pieces(text)):
                    if len(piece.split()) < 12:
                        continue
                    chunks.append({
                        "id": f"c{len(chunks)}",
                        "page": rel.removeprefix("pages/").removesuffix(".md"),
                        "title": title,
                        "heading": heading,
                        "keywords": str(kw),
                        "area": label,
                        "url": f"https://github.com/18F/handbook/blob/{commit}/{rel}",
                        "text": piece,
                    })
    out = {
        "source": "TTS Handbook (18F/handbook), public domain (CC0 1.0)",
        "commit": commit,
        "snapshot": date,
        "pages": len({c["page"] for c in chunks}),
        "chunks": chunks,
    }
    Path("data").mkdir(exist_ok=True)
    Path("data/handbook-chunks.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    words = sum(len(c["text"].split()) for c in chunks)
    print(f"{len(chunks)} sections from {out['pages']} pages, {words:,} words")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
