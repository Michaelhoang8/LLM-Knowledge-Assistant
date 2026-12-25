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
const still = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function App() {
  const [engine, setEngine] = useState<Search | null>(null);
  const [meta, setMeta] = useState<{ snapshot: string; pages: number; sections: number } | null>(null);
  const [evals, setEvals] = useState<Eval | null>(null);
  const [writer, setWriter] = useState(false);
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [loadError, setLoadError] = useState("");
  const [wave, setWave] = useState(0);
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
    setResult(null);
    setWave((n) => n + 1);
    // The answer washes up while the wave is over it.
    window.setTimeout(() => {
      setResult({ q, covered, hits, quotes: covered ? engine.extract(q, hits) : [] });
      requestAnimationFrame(() => answerRef.current?.scrollIntoView({ behavior: still() ? "auto" : "smooth", block: "nearest" }));
    }, still() ? 0 : 520);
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
      <header className="sky">
        <div className="shell bar">
          <span className="brand">Handbook Desk</span>
          <a href={`${BASE}tide.html`}>How long does a sentence last?</a>
        </div>
        <div className="shell">
          <h1>Ask the sea a question about work.</h1>
          <p className="lede">Leave, travel, hiring, benefits. It sends back the staff handbook’s own words, and tells you which page they’re from. If the handbook doesn’t say, it tells you that too.</p>
        </div>
        <Shore />
      </header>

      <main>
        <section className="shell ask">
          <form className="sand" onSubmit={(e) => ask(question, e)}>
            <label htmlFor="q">Write it in the sand</label>
            <input id="q" value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="How much holiday do I get?" autoComplete="off" />
            <button type="submit" disabled={!engine || !question.trim()}>{engine ? "Send it" : "Loading"}</button>
          </form>
          <p className="or">Or try one of these</p>
          <div className="chips">
            {SUGGESTIONS.map((s) => <button key={s} type="button" onClick={() => ask(s)} disabled={!engine}>{s}</button>)}
          </div>
          {loadError && <p className="error">{loadError}</p>}
        </section>

        {wave > 0 && <div className="wash" key={wave} aria-hidden="true"><svg viewBox="0 0 1440 60" preserveAspectRatio="none"><path d={EDGE} /></svg></div>}

        {result && (
          <section className="shell results" ref={answerRef} aria-live="polite">
            <Bottle />
            <article className="letter">
              <h2>{result.covered ? "The handbook says" : "The handbook doesn’t say"}</h2>
              {result.covered ? (
                <ol className="quotes" key={result.q}>
                  {result.quotes.map((qt, i) => (
                    <li key={i} style={{ animationDelay: `${300 + i * 220}ms` }}>
                      {qt.text} <a className="cite" href={`#src-${qt.source}`} aria-label={`From page ${qt.source}`}>{qt.source}</a>
                    </li>
                  ))}
                </ol>
              ) : (
                <p className="none">I couldn’t find anything about “{result.q}”. These pages came closest, in case one of them helps.</p>
              )}
              {result.covered && writer && !result.written && (
                <button className="write" type="button" onClick={writeUp} disabled={result.writing}>{result.writing ? "Writing" : "Sum it up with AI"}</button>
              )}
              {result.written && (
                <div className="written">
                  <h3>In short</h3>
                  {result.written.declined ? <p>The AI didn’t find an answer in these pages, so it didn’t make one up.</p> : <p>{result.written.text}</p>}
                  {result.written.uncited && <p className="warn">This doesn’t say which page it’s from, so check it against the quotes above.</p>}
                </div>
              )}
              {result.error && <p className="error">{result.error}</p>}
            </article>

            <aside className="sources">
              <h2>{result.covered ? "Where it’s from" : "Closest pages"}</h2>
              {result.hits.slice(0, result.covered ? 5 : 3).map((h, i) => (
                <a className="page" id={`src-${i + 1}`} key={h.chunk.id} href={h.chunk.url} target="_blank" rel="noreferrer">
                  <Flag n={i + 1} />
                  <span>
                    <strong>{h.chunk.title}</strong>
                    {h.chunk.heading && <span className="head">{h.chunk.heading}</span>}
                    <span className="snip">{snippet(h.chunk.text)}</span>
                  </span>
                </a>
              ))}
            </aside>
          </section>
        )}

        {evals && <Scorecard e={evals} />}
      </main>

      <footer className="foot">
        <div className="shell">
          <h2>Good to know</h2>
          <p>{meta && `It knows ${meta.pages} pages, copied on ${new Date(meta.snapshot + "T12:00").toLocaleDateString("en-CA", { day: "numeric", month: "long", year: "numeric" })}, so some of it may be out of date. `}Nothing you type leaves your browser.</p>
          <p>The pages are from the <a href="https://github.com/18F/handbook">TTS Handbook</a>, which the US government’s tech team wrote and put in the public domain. This isn’t an official page of theirs.</p>
        </div>
      </footer>
    </>
  );
}

const EDGE = "M0 60V26C120 4 220 4 340 24s240 26 360 4 240-22 360 0 260 22 380-4v36z";
const Shore = () => (
  <svg className="shore" viewBox="0 0 1440 150" preserveAspectRatio="none" aria-hidden="true">
    <path className="w1" d="M-200 40C-80 18 20 18 140 38s240 26 360 4 240-22 360 0 240 26 360 4 240-22 420 0v110H-200z" />
    <path className="w2" d="M-200 72C-60 50 60 54 180 70s220 24 340 4 260-22 380 0 220 24 340 4 240-20 400 0v80H-200z" />
    <path className="w3" d="M0 150v-34C160 96 260 98 400 114s250 20 380 2 250-18 370 0 190 14 290-4v38z" />
  </svg>
);
const Bottle = () => (
  <svg className="bottle" viewBox="0 0 300 120" aria-hidden="true">
    <g transform="rotate(-7 150 60)">
      <path className="cork" d="M10 48h30v26H10z" />
      <path className="glass" d="M36 46h52c18 0 20-20 44-20h130c14 0 22 10 22 34s-8 36-22 36H132c-24 0-26-20-44-20H36z" />
      <path className="roll" d="M136 44h108v34H136z" />
      <path className="tie" d="M182 42h10v38h-10z" />
      <path className="shine" d="M142 36h96" />
    </g>
  </svg>
);
const Flag = ({ n }: { n: number }) => (
  <svg className="flag" viewBox="0 0 54 74" aria-hidden="true">
    <path className="heap" d="M0 74c6-18 34-18 42 0z" /><path className="pole" d="M20 66V4" /><path className="cloth" d="M21 4h33l-8 15 8 15H21z" />
    <text x="35" y="26">{n}</text>
  </svg>
);

function Scorecard({ e }: { e: Eval }) {
  const rows = useMemo(() => [
    ["Looking for the same words", e.modes.bm25],
    ["Looking for the same idea", e.modes.lsa],
    ["Both together", e.modes.hybrid],
  ] as const, [e]);
  return (
    <section className="shell score">
      <h2>How often is it right?</h2>
      <p>I asked it {e.questions} questions where I already knew the right page.</p>
      <div className="grid">
        <div className="row heads"><span /><span>Right page first</span><span>In the first 3</span><span>In the first 5</span></div>
        {rows.map(([name, m]) => (
          <div className="row" key={name}>
            <span className="name">{name}</span>
            {(["hit1", "hit3", "hit5"] as const).map((k) => (
              <span className="cell" key={k}>
                <span className="bar"><i style={{ height: `${m[k] * 100}%` }} /></span>
                <b>{Math.round(+(m[k] * 100).toFixed(1))}%</b>
              </span>
            ))}
          </div>
        ))}
      </div>
      <p>I also asked {e.off_topic} things a handbook wouldn’t know, like how to bake bread, and it said so {e.declined_off_topic === e.off_topic ? "every time" : `${e.declined_off_topic} times`}. I tuned it on these same questions though, so it won’t always do this well.</p>
    </section>
  );
}

function snippet(t: string) {
  const s = t.replace(/\s+/g, " ").trim();
  return s.length > 190 ? s.slice(0, 190).replace(/\s\S*$/, "") + "…" : s;
}

createRoot(document.getElementById("root")!).render(<App />);
