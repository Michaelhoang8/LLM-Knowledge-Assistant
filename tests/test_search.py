import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.search import Index, split_sentences, tokenize  # noqa: E402

IDX = Index.load(ROOT / "frontend/public/index.json")


def test_tokenize_drops_stopwords_and_plural_s():
    assert tokenize("How many Weeks of the leave?") == ["many", "week", "leave"]
    assert tokenize("access class") == ["access", "class"]


def test_one_section_per_page():
    hits = IDX.search("annual leave", k=8)
    pages = [h.chunk["page"] for h in hits]
    assert len(pages) == len(set(pages))


def test_known_questions_find_their_page():
    hits = IDX.search("How do I change my network login password?", k=3)
    assert "getting-started/how-to-log-in" in [h.chunk["page"] for h in hits]
    hits = IDX.search("Can I work four ten-hour days instead of five?", k=3)
    assert any(h.chunk["page"].endswith("work-schedules") for h in hits)


def test_off_topic_is_not_covered():
    assert not IDX.covered("How do I bake sourdough bread?")
    assert not IDX.covered("Who won the 2018 World Cup?")
    assert IDX.covered("How much paid parental leave do I get?")


def test_extract_quotes_come_from_the_sources():
    q = "How many hours of advanced sick leave can I request?"
    hits = IDX.search(q)
    quotes = IDX.extract(q, hits)
    assert quotes
    for item in quotes:
        assert item["text"] in hits[item["source"] - 1].chunk["text"]
    assert any("240" in item["text"] for item in quotes)


def test_split_sentences():
    assert split_sentences("First one. Second one!\n- third") == ["First one.", "Second one!", "third"]


def test_browser_parity_fixture_matches():
    """frontend/src/search.ts must rank like the Python version; the fixture is written by
    scripts/parity_fixture.py and checked again by the frontend test."""
    fixture = json.loads((ROOT / "frontend/src/parity.json").read_text())
    for case in fixture:
        got = [h.chunk["id"] for h in IDX.search(case["q"], k=5)]
        assert got == case["ids"], case["q"]
