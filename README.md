# Handbook Desk

**Ask a staff handbook a question and get the answer quoted straight from it, with the page it came from.** Handbook Desk searches the public TTS Handbook (a real US government staff handbook covering leave, travel, hiring, onboarding and workplace policy) and answers with highlighted quotes and numbered sources. If the handbook does not cover a question, it says so instead of making something up. With an OpenAI key it can also write a short summary, and any citation that does not point at a real source is stripped out.

**[Try the live demo](https://michaelhoang8.github.io/LLM-Knowledge-Assistant/)**: search runs entirely in your browser, with no sign-up and no key.

![Asking about advanced sick leave: quotes highlight in, with numbered sources alongside](docs/media/answer.gif)

## What it does

- **Finds the right section two ways at once.** A keyword search (BM25) catches exact terms like "FMLA". A meaning search (latent semantic analysis, LSA) catches related wording. The two rankings are merged with reciprocal rank fusion, and only the best section from each page is shown.
- **Quotes instead of paraphrasing.** The answer is the handbook's own sentences that best match the question, each tagged with its source.
- **Knows when to stop.** If no section shares enough of the question's words, it says the handbook does not cover it.
- **Optional AI summary.** The FastAPI backend sends the five best sections, numbered, to OpenAI with instructions to cite them and to answer `NOT_COVERED` when they do not help. Citations to sections it was not given are removed before the answer is shown.

![The question box with suggested questions](docs/media/ask.png)

## How well it works

40 test questions, written in everyday words and each tagged with the page that answers it (`data/eval-questions.json`):

| Search | Right page first | In the top 3 | In the top 5 |
| --- | --- | --- | --- |
| Keyword (BM25) | 58% | 75% | 78% |
| Meaning (LSA) | 63% | 75% | 80% |
| Both combined | 63% | 75% | 83% |

It also said "not covered" to all 8 off-topic questions (bread, car oil, the World Cup) while answering all 40 real ones. `python scripts/evaluate.py` reproduces these numbers.

![It declines a question the handbook does not cover](docs/media/not-covered.png)

## How it is built

| Part | What it does |
| --- | --- |
| `scripts/build_corpus.py` | Splits the handbook's Markdown pages into 962 sections, keeping each page's own keyword tags. |
| `scripts/build_index.py` | Builds the keyword statistics and a 128-dimension LSA model (scikit-learn), compressed into one 2.3 MB index file. |
| `backend/app/search.py` | Search, rank fusion, the "not covered" check and quote extraction. |
| `backend/app/main.py` | FastAPI: `/api/search`, `/api/ask` with the optional OpenAI summary and citation check; it also serves the built site. |
| `frontend/src/search.ts` | The same search, ported to TypeScript so the demo runs in the browser. A parity test checks that it ranks all 48 test questions exactly like Python. |
| `frontend/src/App.tsx` | The React interface. |

Tests: 13 Python tests (search behaviour, the API, citation stripping, refusals, with the model mocked) and 48 browser parity tests run in CI.

## Run it

```bash
pip install -r requirements-dev.txt
cd frontend && npm install && npm run build && cd ..
cd backend && cp .env.example .env    # add OPENAI_API_KEY for the AI summary (optional)
python -m uvicorn app.main:app --port 8000
```

Open http://127.0.0.1:8000. To rebuild the index from a newer handbook:

```bash
git clone --depth 1 https://github.com/18F/handbook /tmp/handbook
python scripts/build_corpus.py /tmp/handbook
python scripts/build_index.py
python scripts/parity_fixture.py && python scripts/evaluate.py
```

## Honest scope

- The meaning search is LSA, a classic statistical method, not a neural embedding model, so the whole demo can run in a browser. Everyday wording still trips it up sometimes: "vacation" does not always find "annual leave".
- The test questions and the "not covered" cut-off were written and set by the same person who built the search, so treat the numbers as a sanity check rather than an independent benchmark.
- Quotes are picked sentence by sentence, so some answers include a sentence that is related but not quite the point.
- The handbook text is a snapshot from 4 June 2026 and may be out of date. This is an independent demo, not an official GSA tool.

Source: the [TTS Handbook](https://github.com/18F/handbook) by the US General Services Administration, in the public domain (CC0 1.0).
