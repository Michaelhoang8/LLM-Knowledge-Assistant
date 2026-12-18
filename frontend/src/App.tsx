import React, { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { Hit, IndexFile, Quote, Search } from "./search";
import "./styles.css";

type Eval = {
  questions: number; off_topic: number; declined_off_topic: number;
  modes: Record<"bm25" | "lsa" | "hybrid", { hit1: number; hit3: number; hit5: number; mrr: number }>;
};
type Written = { text: string | null; citations: number[]; declined: boolean; uncited?: boolean };
type Result = { q: string; covered: boolean; hits: Hit[]; quotes: Quote[]; written?: Written | null; writing?: boolean; error?: string };

const BASE = import.meta.env.BASE_URL;
const SUGGESTIONS = [
  "How many weeks of paid parental leave do I get?",
  "What is use-or-lose annual leave?",
  "Can I work four ten-hour days?",
  "How do I get reimbursed after a work trip?",
  "How many hours of advanced sick leave can I request?",
  "How do I sign up for the transit benefit?",
];
const AREA_TONE: Record<string, string> = {
  "Leave and travel": "tone-a", "Hiring and changing jobs": "tone-b", "Getting started": "tone-c",
  "Supervisors": "tone-d", "Training": "tone-e", "Policies and resources": "tone-f",
};

function App() {
  const [engine, setEngine] = useState<Search | null>(null);
  const [meta, setMeta] = useState<{ snapshot: string; pages: number; sections: number } | null>(null);
  const [evals, setEvals] = useState<Eval | null>(null);
  const [writer, setWriter] = useState(false);
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [loadError, setLoadError] = useState("");
  const answerRef = useRef<HTMLElement>(null);

  useEffect(() => {
    fetch(`${BASE}index.json`).then((r) => r.json()).then((d: IndexFile) => {
      setEngine(new Search(d));
      setMeta({ snapshot: d.snapshot, pages: d.pages, sections: d.chunks.length });
    }).catch(() => setLoadError("The handbook index did not load. Refresh the page to try again."));
    fetch(`${BASE}eval.json`).then((r) => r.json()).then(setEvals).catch(() => {});
    fetch("/api/health").then((r) => (r.ok ? r.json() : null)).then((h) => setWriter(Boolean(h?.writer))).catch(() => {});
  }, []);

  function ask(q: string, e?: FormEvent) {
    e?.preventDefault();
    if (!engine || !q.trim()) return;
    const hits = engine.search(q, 5);
    const covered = hits.length > 0 && engine.covered(q);
    setQuestion(q);
    setResult({ q, covered, hits, quotes: covered ? engine.extract(q, hits) : [] });
    requestAnimationFrame(() => answerRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
  }

  async function writeUp() {
    if (!result) return;
    setResult({ ...result, writing: true, error: undefined });
    try {
      const r = await fetch("/api/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: result.q }) });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail ?? "The request failed.");
      setResult({ ...result, writing: false, written: data.written });
    } catch (err) {
      setResult({ ...result, writing: false, error: err instanceof Error ? err.message : "The request failed." });
    }
  }

  return (
    <>
      <header className="top">
        <div className="shell top-in">
          <span className="mark" aria-hidden="true"><i /><i /><i /></span>
          <span className="brand">Handbook Desk</span>
          <span className="src">Answers from the TTS Handbook, a public US government staff handbook</span>
        </div>
      </header>

      <main>
        <section className="shell ask">
          <h1>Ask the staff handbook anything about leave, travel, hiring or day-to-day policy.</h1>
          <p className="lede">Every answer is quoted straight from the handbook with its source, or it tells you the handbook does not cover it.</p>
          <form className="box" onSubmit={(e) => ask(question, e)}>
            <label htmlFor="q" className="sr">Your question</label>
            <input id="q" value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="How much notice do I give before taking leave?" autoComplete="off" />
            <button type="submit" disabled={!engine || !question.trim()}>{engine ? "Ask" : "Loading…"}</button>
          </form>
          <div className="chips">
            {SUGGESTIONS.map((s) => <button key={s} type="button" onClick={() => ask(s)} disabled={!engine}>{s}</button>)}
          </div>
          {loadError && <p className="error">{loadError}</p>}
          {meta && <p className="fine">{meta.pages} handbook pages, {meta.sections} sections, snapshot of {meta.snapshot}. Search runs in your browser; nothing you type is sent anywhere.</p>}
        </section>

        {result && (
          <section className="shell results" ref={answerRef} aria-live="polite">
            <article className="answer">
              <h2 className="label">{result.covered ? "What the handbook says" : "Not covered"}</h2>
              {result.covered ? (
                <ol className="quotes" key={result.q}>
                  {result.quotes.map((qt, i) => (
                    <li key={i} style={{ animationDelay: `${i * 260}ms` }}>
                      <mark>{qt.text}</mark> <a className="cite" href={`#src-${qt.source}`} aria-label={`Source ${qt.source}`}>{qt.source}</a>
                    </li>
                  ))}
                </ol>
              ) : (
                <p className="none">The handbook does not seem to cover “{result.q}”. The closest pages it found are listed alongside, in case one of them helps.</p>
              )}
              {result.covered && writer && !result.written && (
                <button className="write" type="button" onClick={writeUp} disabled={result.writing}>{result.writing ? "Writing…" : "Write a summary with AI"}</button>
              )}
              {result.covered && !writer && (
                <p className="fine">Run it locally with an OpenAI key to also get a short written summary that cites these sources.</p>
              )}
              {result.written && (
                <div className="written">
                  <h3>Written summary</h3>
                  {result.written.declined ? <p>The model found no answer in these sources, so it declined.</p> : <p>{result.written.text}</p>}
                  {result.written.uncited && <p className="warn">This summary cites no sources, so check it against the quotes above.</p>}
                </div>
              )}
              {result.error && <p className="error">{result.error}</p>}
            </article>

            <aside className="sources">
              <h2 className="label">{result.covered ? "Where it came from" : "Closest pages"}</h2>
              {result.hits.slice(0, result.covered ? 5 : 3).map((h, i) => (
                <a className={`page ${AREA_TONE[h.chunk.area] ?? ""}`} id={`src-${i + 1}`} key={h.chunk.id} href={h.chunk.url} target="_blank" rel="noreferrer">
                  <span className="tab">{h.chunk.area}</span>
                  <span className="num">{i + 1}</span>
                  <strong>{h.chunk.title}</strong>
                  {h.chunk.heading && <span className="head">{h.chunk.heading}</span>}
                  <span className="snip">{snippet(h.chunk.text)}</span>
                  <span className="ranks">
                    <span title="Rank by matching words">Words #{h.keywordRank ?? "–"}</span>
                    <span title="Rank by related meaning">Meaning #{h.conceptRank ?? "–"}</span>
                  </span>
                </a>
              ))}
            </aside>
          </section>
        )}

        {evals && <Scorecard e={evals} />}
      </main>

      <footer className="shell foot">
        <p>Source: the <a href="https://github.com/18F/handbook">TTS Handbook</a> by the US General Services Administration, in the public domain (CC0). This is an independent demo, not an official GSA tool, and the handbook snapshot may be out of date.</p>
      </footer>
    </>
  );
}

function Scorecard({ e }: { e: Eval }) {
  const rows = useMemo(() => [
    ["Matching words (BM25)", e.modes.bm25],
    ["Related meaning (LSA)", e.modes.lsa],
    ["Both, combined", e.modes.hybrid],
  ] as const, [e]);
  return (
    <section className="shell score">
      <h2>How often does it find the right page?</h2>
      <p className="lede">{e.questions} test questions written in everyday words, each tagged with the page that answers it.</p>
      <div className="grid">
        <div className="row heads"><span /><span>First result</span><span>Top 3</span><span>Top 5</span></div>
        {rows.map(([name, m]) => (
          <div className="row" key={name}>
            <span className="name">{name}</span>
            {(["hit1", "hit3", "hit5"] as const).map((k) => (
              <span className="cell" key={k}>
                <span className="bar"><i style={{ width: `${m[k] * 100}%` }} /></span>
                <b>{Math.round(m[k] * 100)}%</b>
              </span>
            ))}
          </div>
        ))}
      </div>
      <p className="fine">It also said “not covered” to {e.declined_off_topic} of {e.off_topic} off-topic questions, such as how to bake bread. That cut-off was tuned on these same questions, so treat it as a sanity check rather than proof.</p>
    </section>
  );
}

function snippet(t: string) {
  const s = t.replace(/\s+/g, " ").trim();
  return s.length > 190 ? s.slice(0, 190).replace(/\s\S*$/, "") + "…" : s;
}

createRoot(document.getElementById("root")!).render(<App />);
