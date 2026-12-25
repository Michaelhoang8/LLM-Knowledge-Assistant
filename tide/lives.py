"""How long does a sentence last before somebody changes it?

Walks the history of any git repository that keeps its writing in Markdown, once a month, and
notes when each sentence first appears and when it's gone. Then it sorts them by what's in them.

  python -m tide.lives path/to/repo                      a report on your own docs
  python -m tide.lives path/to/repo --csv check.csv      with the lines to look at first
  python -m tide.lives handbook --only '^_?pages/' --json tide/results.json    what the page uses
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

MONTHS = "January|February|March|April|June|July|August|September|October|November|December"
# In this order: a sentence goes with the first thing on the list that it has. tide.js has the same list.
KINDS = [
    ("date", "A date or a year", rf"\b20[12]\d\b|\bFY ?\d\d|\b(?:{MONTHS}) \d"),
    ("channel", "A chat channel", r"(?:^|[\s(])#[a-z][\w-]+"),
    ("money", "A price", r"\$ ?\d"),
    ("contact", "An email or @name", r"\S+@\S+\.\w+|(?:^|[\s(])@[a-z][\w-]+"),
    ("link", "A link", None),
    ("screen", "What to click", r"\b(?:[Cc]lick|[Ss]elect|[Dd]ropdown|[Bb]utton|[Mm]enu|[Cc]heckbox|[Ll]og in|[Ss]ign in)\b"),
    ("number", "Some other number", r"\d"),
    ("question", "A question", r"\?$"),
    ("words", "Only words", r""),
]
LONG = 60       # months on the page's slider


def kind(text: str, links: int) -> str:
    for key, _, pattern in KINDS:
        if (links > 0) if pattern is None else re.search(pattern, text):
            return key
    return "words"


def sentences(md: str) -> list[tuple[str, int]]:
    """The sentences of five words or more, and how many links each has. Headings, tables and code are left out."""
    md = re.sub(r"\A---.*?\n---\s*\n", "", md, flags=re.S)
    md = re.sub(r"```.*?```|<!--.*?-->|!\[[^\]]*\]\([^)]*\)", "", md, flags=re.S)
    md = re.sub(r"\{%\s*page\s+\"[^\"]*\"\s*%\}|\{\{\s*site\.baseurl\s*\}\}", "x", md)
    md = re.sub(r"\{%.*?%\}|\{\{.*?\}\}", "", md, flags=re.S)
    md = re.sub(r"(?<=\S)[ \t]*\n(?![ \t]*(?:[-*+] |\d+\.|\n|#|\|))[ \t]*(?=\S)", " ", md)
    out = []
    for line in md.split("\n"):
        if re.match(r"\s*(?:#+\s|\||\{|<)", line):
            continue
        line = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", line).strip()
        line = re.sub(r"\[([^\]]+)\]\([^)]*\)", "\\1\x01", line)
        line = re.sub(r"<[^>]+>", "", line)
        for s in re.split(r"(?<=[.!?])\s+(?=[A-Z“\"])", line):
            text = re.sub(r"[*_`\\\x01]+", "", s).replace("&amp;", "&").replace("&nbsp;", " ")
            text = re.sub(r"\s+", " ", text).strip()
            if len(text.split()) >= 5:
                out.append((text, s.count("\x01") + len(re.findall(r"https?://", s))))
    return out


def plain(text: str) -> str:
    """So a comma or a capital letter doesn't count as a change."""
    return re.sub(r"[^a-z0-9$#@]+", " ", text.lower()).strip()


class Repo:
    def __init__(self, path):
        self.path = str(path)
        self.cat = subprocess.Popen(["git", "-C", self.path, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def git(self, *args) -> str:
        return subprocess.run(["git", "-C", self.path, *args], capture_output=True, text=True, check=True).stdout

    def blob(self, sha: str) -> str:
        self.cat.stdin.write((sha + "\n").encode())
        self.cat.stdin.flush()
        size = int(self.cat.stdout.readline().split()[2])
        data = self.cat.stdout.read(size)
        self.cat.stdout.read(1)
        return data.decode("utf8", "replace")

    def close(self):
        self.cat.stdin.close()
        self.cat.stdout.close()
        self.cat.wait()


def history(path, only: str = ""):
    """Every sentence that was ever there on the first of a month: when it came, when it went and how."""
    repo = Repo(path)
    dates = repo.git("log", "--first-parent", "--format=%cs", "HEAD").split()
    y, m = int(min(dates)[:4]), int(min(dates)[5:7])
    months = []
    while f"{y}-{m:02d}-01" <= max(dates):
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)
        months.append(f"{y}-{m:02d}-01")
    months = [d for d in months if d <= max(dates)] or [max(dates)]
    seen, before, alive, lives = {}, {}, {}, []
    for now, day in enumerate(months):
        commit = repo.git("rev-list", "-1", "--first-parent", f"--before={day}", "HEAD").strip()
        if not commit:
            continue
        here, pages = {}, set()
        for row in repo.git("ls-tree", "-r", "-z", commit).split("\0"):
            if not row:
                continue
            info, name = row.split("\t", 1)
            if not re.search(r"\.(?:md|markdown)$", name) or not re.search(only, name):
                continue
            page, sha = re.sub(r"^_?pages/", "", name), info.split()[2]
            pages.add(page)
            if sha not in seen:
                seen[sha] = [(plain(t), t, n) for t, n in sentences(repo.blob(sha))]
            for key, text, links in seen[sha]:
                here.setdefault(key, (text, links, page))
        came = [k for k in here if k not in before]
        words = [set(k.split()) for k in came]
        for key in (k for k in before if k not in here):
            life = alive.pop(key)
            mine = set(key.split())
            close = max((len(mine & w) / len(mine | w) for w in words), default=0)
            life.update(end=now, how="reworded" if close >= .5 else "taken out" if life["page"] in pages else "page gone")
            lives.append(life)
        for key in came:
            text, links, page = here[key]
            alive[key] = dict(text=text, page=page, start=now, end=None, how=None, kind=kind(text, links))
        for key, (_, _, page) in here.items():
            alive[key]["page"] = page
        before = here
    repo.close()
    return months, lives + list(alive.values())


def standing(lives, now: int, length: int = 140) -> list[float]:
    """The share still there after each number of months, counting the ones that haven't gone yet properly."""
    left, gone = Counter(), Counter()
    for x in lives:
        t = (x["end"] if x["end"] is not None else now) - x["start"]
        left[t] += 1
        gone[t] += x["end"] is not None
    n, share, out = len(lives), 1.0, []
    for t in range(length + 1):
        if n and gone[t]:
            share *= 1 - gone[t] / n
        n -= left[t]
        out.append(share)
    return out


def half(curve) -> int | None:
    return next((t for t, s in enumerate(curve) if s <= .5), None)


def half_range(lives, now, draws=200, seed=1):
    """Whole pages are drawn again and again, since the sentences on one page tend to go together."""
    rng, pages = random.Random(seed), defaultdict(list)
    for x in lives:
        pages[x["page"]].append(x)
    names, got = sorted(pages), []
    for _ in range(draws):
        h = half(standing([x for p in rng.choices(names, k=len(names)) for x in pages[p]], now))
        got.append(h if h is not None else 999)
    got.sort()
    return [got[int(draws * .05)], got[int(draws * .95) - 1]]


def known_by(lives, now):
    """Only what you'd have known at the time."""
    return [{**x, "end": x["end"] if x["end"] is not None and x["end"] <= now else None} for x in lives if x["start"] < now]


def right_way_round(score, went) -> float:
    """Pick one line that changed and one that didn't. How often does the first have the higher score? 0.5 is a coin."""
    rows = sorted(zip(score, went))
    i, ranks, yes = 0, 0.0, sum(went)
    while i < len(rows):
        j = i
        while j < len(rows) and rows[j][0] == rows[i][0]:
            j += 1
        ranks += (i + j + 1) / 2 * sum(w for _, w in rows[i:j])
        i = j
    return (ranks - yes * (yes + 1) / 2) / (yes * (len(rows) - yes))


def looked_back(months, lives, ahead=24):
    """Stand at the start of each year, guess which lines will change in the next two, then look."""
    out, ages = [], defaultdict(lambda: [0, 0])
    for now, day in enumerate(months):
        if day[5:7] != "01" or now < 24 or now + ahead >= len(months):
            continue
        past = known_by(lives, now)
        there = [x for x in lives if x["start"] <= now and (x["end"] is None or x["end"] > now)]
        went = [int(x["end"] is not None and x["end"] <= now + ahead) for x in there]
        curve = {k: standing([x for x in past if x["kind"] == k], now) for k, *_ in KINDS}
        touched = defaultdict(int)
        for x in lives:
            for t in (x["start"], x["end"]):
                if t is not None and t <= now:
                    touched[x["page"]] = max(touched[x["page"]], t)
        quiet = [now - touched[x["page"]] for x in there]
        for q, w in zip(quiet, went):
            b = 0 if q < 3 else 1 if q < 12 else 2 if q < 24 else 3
            ages[b][0] += 1
            ages[b][1] += w
        out.append(dict(day=day, lines=len(there), changed=sum(went),
                        kind=round(right_way_round([1 - curve[x["kind"]][ahead] for x in there], went), 3),
                        quiet=round(right_way_round(quiet, went), 3)))
    return out, [ages[b] for b in range(4)]


def to_check(months, lives, curves):
    """The lines still there that most lines like them wouldn't be, the unlikeliest first."""
    now = len(months) - 1
    rows = [dict(page=x["page"], since=months[x["start"]][:7], kind=x["kind"], text=x["text"],
                 left=curves[x["kind"]][min(now - x["start"], 140)]) for x in lives if x["end"] is None]
    return sorted((r for r in rows if r["left"] <= .5 and r["kind"] not in ("words", "question")), key=lambda r: r["left"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", type=Path)
    ap.add_argument("--only", default="", help="a pattern the file names must match")
    ap.add_argument("--csv", type=Path, help="write the lines to check first")
    ap.add_argument("--json", type=Path, help="write what the page needs")
    a = ap.parse_args()
    months, lives = history(a.repo, a.only)
    now = len(months) - 1
    curves = {k: standing([x for x in lives if x["kind"] == k], now) for k, *_ in KINDS}
    print(f"{len(lives):,} sentences between {months[0][:7]} and {months[-1][:7]}. {sum(x['end'] is None for x in lives):,} are still there.\n")
    print(f"{'What is in it':20}{'sentences':>10}{'half gone after':>20}")
    for k, name, _ in KINDS:
        n, h = sum(x["kind"] == k for x in lives), half(curves[k])
        print(f"{name:20}{n:>10,}{(f'{h} months' if h is not None else 'not yet') if n else '':>20}")
    check = to_check(months, lives, curves)
    print(f"\n{len(check):,} lines have outlasted most lines like them. They're the ones to read first.")
    if a.csv:
        with a.csv.open("w", newline="", encoding="utf8") as f:
            w = csv.writer(f)
            w.writerow(["page", "there since", "what is in it", "share like it still there", "line"])
            w.writerows([r["page"], r["since"], dict((k, n) for k, n, _ in KINDS)[r["kind"]], round(r["left"], 2), r["text"]] for r in check)
        print(f"Written to {a.csv}")
    if a.json:
        years, quiet = looked_back(months, lives)
        # Nobody's address, handle or phone number goes on the page, and no page gets more than two of its lines on it.
        show, used = [], Counter()
        for r in check:
            if r["kind"] in ("contact", "link") or re.search(r"@|\d{3}[-. ]\d{4}|resume", r["text"] + r["page"]) or not 40 <= len(r["text"]) <= 170:
                continue
            if used[r["kind"]] < 8 and used[r["kind"], r["page"]] < 2:
                used[r["kind"]] += 1
                used[r["kind"], r["page"]] += 1
                show.append(r)
        pages = Counter(r["page"] for r in check)
        a.json.write_text(json.dumps(dict(
            source="TTS Handbook (18F/handbook), public domain (CC0 1.0)", commit=subprocess.run(["git", "-C", str(a.repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
            first=months[0], last=months[-1], months=len(months), sentences=len(lives), standing=sum(x["end"] is None for x in lives),
            how=Counter(x["how"] for x in lives if x["how"]),
            kinds=[dict(key=k, name=name, n=sum(x["kind"] == k for x in lives), half=half(curves[k]), range=half_range([x for x in lives if x["kind"] == k], now),
                        curve=[round(s, 4) for s in curves[k][:LONG + 1]]) for k, name, _ in KINDS],
            years=years, quiet=quiet, check=len(check), pages=pages.most_common(8),
            lines=[{**r, "left": round(r["left"], 3)} for r in show]), ensure_ascii=False, indent=1) + "\n", encoding="utf8")
        print(json.dumps(dict(years=years, quiet=quiet), indent=0))


if __name__ == "__main__":
    main()
