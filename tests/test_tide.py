import json
import re
import subprocess
from pathlib import Path

import pytest

from tide.lives import KINDS, half, history, kind, looked_back, right_way_round, sentences, standing, to_check

ROOT = Path(__file__).resolve().parents[1]


def test_sentences_leave_out_headings_tables_and_code():
    md = "---\ntitle: x\n---\n# A heading that is quite long\n\nAsk your [boss](http://b.com) before you\nbook anything at all. Then go and have a nice time.\n\n- Bring a coat and a hat.\n\n| a | b | c | d | e |\n\n```\nsome code that goes on and on\n```\n"
    assert sentences(md) == [("Ask your boss before you book anything at all.", 1), ("Then go and have a nice time.", 0), ("Bring a coat and a hat.", 0)]


def test_kinds_are_the_same_in_the_page():
    lines = json.loads((ROOT / "tide/results.json").read_text(encoding="utf8"))["lines"]
    said = subprocess.run(["node", "--input-type=module", "-e", f"import {{kind}} from '{(ROOT / 'tide/tide.js').as_uri()}';let s='';for await(const c of process.stdin)s+=c;console.log(JSON.stringify(JSON.parse(s).map(t=>kind(t).key)))"],
                          input=json.dumps([x["text"] for x in lines]), capture_output=True, text=True, check=True, encoding="utf8").stdout
    assert json.loads(said) == [kind(x["text"], 0) for x in lines]
    assert {x["kind"] for x in lines} <= {k for k, *_ in KINDS}


def test_the_ones_still_there_are_counted_properly():
    # Four start together. One goes after 2 months, one after 4. The other two were only written 3 months ago.
    lives = [dict(start=0, end=2), dict(start=0, end=4), dict(start=7, end=None), dict(start=7, end=None)]
    s = standing(lives, 10, 6)
    assert s[1] == 1 and s[2] == pytest.approx(3 / 4) and s[3] == pytest.approx(3 / 4) and s[4] == 0
    assert half(s) == 4


def test_same_answer_as_counting_every_pair():
    score, went = [3, 1, 2, 2, 5, 0, 2], [1, 0, 1, 0, 1, 0, 0]
    pairs = [(a > b) + .5 * (a == b) for a, x in zip(score, went) if x for b, y in zip(score, went) if not y]
    assert right_way_round(score, went) == pytest.approx(sum(pairs) / len(pairs))


@pytest.fixture
def repo(tmp_path):
    def save(day, **pages):
        for f in tmp_path.glob("*.md"):
            f.unlink()
        for name, text in pages.items():
            (tmp_path / f"{name}.md").write_text(text, encoding="utf8")
        env = {"GIT_AUTHOR_DATE": f"{day}T10:00:00", "GIT_COMMITTER_DATE": f"{day}T10:00:00", "GIT_AUTHOR_NAME": "a", "GIT_COMMITTER_NAME": "a", "GIT_AUTHOR_EMAIL": "a@a", "GIT_COMMITTER_EMAIL": "a@a", "HOME": str(tmp_path), "PATH": __import__("os").environ["PATH"]}
        subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True, env=env)
        subprocess.run(["git", "commit", "-qm", day], cwd=tmp_path, check=True, env=env)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    save("2020-01-10", home="Please ask Sam about the parking first. We close on December 24 every year.", gone="This page will not be around for long.")
    save("2020-03-10", home="We close on December 23 every year.", moved="Please ask Sam about the PARKING, first.")
    save("2020-06-10", moved="Please ask Sam about the parking first.", home="Something else that is completely new here.")
    return tmp_path


def test_a_little_history(repo):
    months, lives = history(repo)
    assert months == ["2020-02-01", "2020-03-01", "2020-04-01", "2020-05-01", "2020-06-01"]
    by = {x["text"]: x for x in lives}
    assert by["Please ask Sam about the parking first."]["end"] is None, "moving to another page is not a change"
    assert by["Please ask Sam about the parking first."]["page"] == "moved.md"
    assert (by["We close on December 24 every year."]["end"], by["We close on December 24 every year."]["how"]) == (2, "reworded")
    assert by["This page will not be around for long."]["how"] == "page gone"


def test_looking_back_only_uses_what_was_known():
    lives = [dict(text="", page=str(i), start=0, end=30 if i % 2 else None, how=None, kind="date" if i % 2 else "words") for i in range(40)]
    months = [f"{2015 + i // 12}-{i % 12 + 1:02d}-01" for i in range(60)]
    years, _ = looked_back(months, lives)
    assert years[0]["day"] == "2017-01-01" and years[0]["changed"] == 20
    assert years[0]["kind"] == 0.5, "nothing had gone yet, so there was nothing to go on"


def test_lines_to_check_are_the_ones_that_outlived_the_rest():
    months = [str(i) for i in range(12)]
    lives = [dict(text="old", page="a", start=0, end=None, kind="date"), dict(text="new", page="a", start=10, end=None, kind="date"), dict(text="old words", page="a", start=0, end=None, kind="words")]
    curve = [1 - i / 12 for i in range(141)]
    assert [r["text"] for r in to_check(months, lives, {"date": curve, "words": curve})] == ["old"]


def test_readme_numbers():
    d, text = json.loads((ROOT / "tide/results.json").read_text(encoding="utf8")), (ROOT / "README.md").read_text(encoding="utf8")
    for k in d["kinds"]:
        assert re.search(rf"\| {re.escape(k['name'])} \| {k['n']:,} \| {k['half']} months \|", text), k["name"]
    assert f"{d['sentences']:,}" in text and f"{d['check']:,}" in text
