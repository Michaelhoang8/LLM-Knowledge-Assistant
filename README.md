# Handbook Desk

<p align="center"><img src="docs/media/handbook-desk.webp" alt="A question is written in the sand, a wave washes over it, and a bottle brings back the handbook's own words. Then nine sandcastles wear away at different speeds" width="100%"></p>

Ask a staff handbook a question and get its own words back, with the page they came from. If the handbook doesn't say, it
tells you that and doesn't make something up.

**[Try it](https://michaelhoang8.github.io/LLM-Knowledge-Assistant/)**. There's nothing to sign up for, and what you type
stays in your browser.

The handbook is a real one. The US government's tech team kept it for ten years: leave, travel, hiring, benefits, the lot.

## How long does a sentence last?

Every handbook goes out of date, so I wanted to know which bits go first. I followed all 23,703 sentences that were ever in
this one, month by month from 2016 to 2026, and noted when each one came and went.
**[See the tide take them](https://michaelhoang8.github.io/LLM-Knowledge-Assistant/tide.html)**.

| What's in the sentence | Sentences | Half are gone after |
| --- | --- | --- |
| A date or a year | 488 | 10 months |
| A chat channel | 659 | 16 months |
| A price | 194 | 19 months |
| An email or @name | 452 | 19 months |
| A link | 4,686 | 33 months |
| What to click | 587 | 30 months |
| Some other number | 2,519 | 30 months |
| A question | 384 | 111 months |
| Only words | 13,734 | 44 months |

2,768 lines are still in there long after most lines like them have gone. One says a hiring rule "expires October 10,
2023". Another gives the train fare from the airport in 2016.

I also thought the pages nobody had touched for years would be the ones that needed fixing. It's the other way round: 36% of
the lines on a page somebody had just touched were changed in the next two years, and 20% on pages left alone for more than
two. Nobody goes back to the old ones.

You can run it on your own docs, as long as they're Markdown files kept with git:

```bash
python -m tide.lives path/to/your/repo --csv check.csv
```

It prints the same table for your writing and saves a list of the lines to read first.

## How often does it find the right page?

I asked it 40 questions where I already knew the answer's page.

| How it looks | Right page first | In the first 3 | In the first 5 |
| --- | --- | --- | --- |
| For the same words | 58% | 75% | 78% |
| For the same idea | 63% | 75% | 80% |
| Both together | 63% | 75% | 83% |

It also said "the handbook doesn't say" to all 8 questions about things like bread and car oil. `python
scripts/evaluate.py` gets the same numbers.

## How it works

| Part | What it does |
| --- | --- |
| `scripts/build_corpus.py` | Cuts the handbook into 962 sections |
| `scripts/build_index.py` | Counts the words (BM25) and works out which ones mean similar things (LSA, 128 numbers per section). It all fits in 2.3 MB |
| `backend/app/search.py` | Looks both ways, puts the two lists together, decides whether the handbook covers it, and picks the sentences to quote |
| `frontend/src/search.ts` | The same search again in TypeScript, so it can run in your browser. A test checks that both put 48 questions' answers in exactly the same order |
| `backend/app/main.py` | An optional server. Give it an OpenAI key and it'll sum the answer up too. It throws away any page number the AI makes up |
| `tide/lives.py` | Follows every sentence through the handbook's history. Sentences that haven't gone yet are counted properly (Kaplan–Meier), and each guess about a year only uses what was known by then |
| `tide/tide.js` | The sandcastles. The sand left in each one is exactly the share of sentences left |

## Run it

```bash
pip install -r requirements-dev.txt
cd frontend && npm install && npm run build && cd ..
cd backend && python -m uvicorn app.main:app --port 8000
```

Then open http://127.0.0.1:8000. For the AI summary, copy `backend/.env.example` to `backend/.env` and put your key in.

To use a newer copy of the handbook, get all of its history and rebuild:

```bash
git clone https://github.com/18F/handbook /tmp/handbook
python scripts/build_corpus.py /tmp/handbook
python scripts/build_index.py
python scripts/parity_fixture.py && python scripts/evaluate.py
python -m tide.lives /tmp/handbook --only '^_?pages/' --json tide/results.json
node tide/build.mjs
```

## Good to know

- It looks for words and ideas, but it isn't a big AI model, so everyday wording can trip it up. "Vacation" doesn't always
  find "annual leave".
- I wrote the 40 questions and tuned it on them, so it won't always do this well.
- It quotes one sentence at a time, and sometimes one of them is close but not quite the point.
- A line that changed wasn't always wrong, and a line that stayed isn't always right. All I can see is whether somebody
  touched it. What's in a sentence says a lot about hundreds of them and not much about one: picking which of two lines would
  change next, it was right 50% to 59% of the time.
- 148 of the chat channels went in a single month, December 2022, so that one's more of a clear-out than a slow tide.
- The copy it searches is from 4 June 2026. This isn't an official GSA page.

## Checking it

```bash
python -m pytest -q
node --test tide/*.test.mjs
cd frontend && npm test
```

The tests include a tiny made-up handbook whose whole life is known, and a check that this page's numbers match the ones
that were found. CI also opens the site in a real browser, asks it something it knows and something it doesn't, and tries it
at phone size.

## Licences

The handbook is the [TTS Handbook](https://github.com/18F/handbook) by the US General Services Administration, in the public
domain (CC0 1.0). The lettering is Londrina Solid and Be Vietnam Pro, both under the SIL Open Font License, with copies in
`frontend/src/fonts`.
