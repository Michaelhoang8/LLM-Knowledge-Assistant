// Browser port of backend/app/search.py. Same tokenizer, BM25, LSA and rank fusion,
// so the demo ranks exactly like the API (checked by scripts/parity_fixture.py).

export type Chunk = {
  id: string; page: string; title: string; heading: string; keywords?: string;
  area: string; url: string; text: string;
};
type Lsa = {
  vocab: string[]; idf: number[]; components: number[][]; components_scale: number;
  docs: number[][]; docs_scale: number;
};
export type IndexFile = { chunks: Chunk[]; stopwords: string[]; lsa: Lsa; snapshot: string; commit: string; pages: number };
export type Hit = { chunk: Chunk; score: number; keywordRank: number | null; conceptRank: number | null };
export type Quote = { text: string; source: number };

const K1 = 1.2, B = 0.75, RRF_K = 60, POOL = 50, COVER_MIN = 8.8;
const NAV = /^(refer to|see |check out|learn more|for more (information|details)|visit |read )/i;

export class Search {
  chunks: Chunk[];
  private stop: Set<string>;
  private tf: Map<string, number>[];
  private len: number[];
  private avg: number;
  private idf = new Map<string, number>();
  private vocab = new Map<string, number>();
  private lsaIdf: number[];
  private comps: Float32Array[];
  private docs: Float32Array[];

  constructor(data: IndexFile) {
    this.chunks = data.chunks;
    this.stop = new Set(data.stopwords);
    const toks = this.chunks.map((c) => this.tokenize(docText(c)));
    this.tf = toks.map((t) => count(t));
    this.len = toks.map((t) => t.length);
    this.avg = this.len.reduce((a, b) => a + b, 0) / this.len.length;
    const df = new Map<string, number>();
    for (const m of this.tf) for (const t of m.keys()) df.set(t, (df.get(t) ?? 0) + 1);
    const n = toks.length;
    for (const [t, f] of df) this.idf.set(t, Math.log(1 + (n - f + 0.5) / (f + 0.5)));
    const L = data.lsa;
    L.vocab.forEach((t, i) => this.vocab.set(t, i));
    this.lsaIdf = L.idf;
    this.comps = L.components.map((r) => Float32Array.from(r, (v) => v * L.components_scale));
    this.docs = L.docs.map((r) => {
      const v = Float32Array.from(r, (x) => x * L.docs_scale);
      const norm = Math.hypot(...v) + 1e-9;
      return v.map((x) => x / norm);
    });
  }

  tokenize(text: string): string[] {
    const out: string[] = [];
    for (let t of text.toLowerCase().split(/[^a-z0-9]+/)) {
      if (t.length < 2 || this.stop.has(t)) continue;
      if (t.length > 3 && t.endsWith("s") && !t.endsWith("ss")) t = t.slice(0, -1);
      out.push(t);
    }
    return out;
  }

  private bm25(q: string[]): number[] {
    const s = new Array(this.tf.length).fill(0);
    for (const t of new Set(q)) {
      const idf = this.idf.get(t);
      if (idf === undefined) continue;
      this.tf.forEach((m, i) => {
        const f = m.get(t);
        if (f) s[i] += (idf * f * (K1 + 1)) / (f + K1 * (1 - B + (B * this.len[i]) / this.avg));
      });
    }
    return s;
  }

  private lsa(q: string[]): number[] {
    const counts = count(q.filter((t) => this.vocab.has(t)));
    if (!counts.size) return new Array(this.docs.length).fill(0);
    const v = new Map<number, number>();
    for (const [t, c] of counts) { const i = this.vocab.get(t)!; v.set(i, (1 + Math.log(c)) * this.lsaIdf[i]); }
    const vn = Math.hypot(...v.values()) + 1e-9;
    const z = this.comps.map((row) => { let s = 0; for (const [i, x] of v) s += row[i] * (x / vn); return s; });
    const zn = Math.hypot(...z) + 1e-9;
    return this.docs.map((d) => { let s = 0; for (let k = 0; k < z.length; k++) s += d[k] * (z[k] / zn); return s; });
  }

  search(query: string, k = 5): Hit[] {
    const q = this.tokenize(query);
    if (!q.length) return [];
    const kw = this.bm25(q), cs = this.lsa(q);
    const rankOf = (sc: number[]) => {
      const order = sc.map((v, i) => [v, i]).filter(([v]) => v > 0).sort((a, b) => b[0] - a[0] || a[1] - b[1]).slice(0, POOL);
      return new Map(order.map(([, i], r) => [i, r]));
    };
    const kr = rankOf(kw), cr = rankOf(cs);
    const fused = new Map<number, number>();
    for (const i of new Set([...kr.keys(), ...cr.keys()])) {
      let s = 0;
      for (const r of [kr.get(i), cr.get(i)]) if (r !== undefined) s += 1 / (RRF_K + r + 1);
      fused.set(i, s);
    }
    const out: Hit[] = [], pages = new Set<string>();
    for (const [i, s] of [...fused].sort((a, b) => b[1] - a[1] || a[0] - b[0])) {
      const c = this.chunks[i];
      if (pages.has(c.page)) continue;
      pages.add(c.page);
      out.push({ chunk: c, score: s, keywordRank: kr.has(i) ? kr.get(i)! + 1 : null, conceptRank: cr.has(i) ? cr.get(i)! + 1 : null });
      if (out.length === k) break;
    }
    return out;
  }

  covered(query: string): boolean {
    const q = [...new Set(this.tokenize(query))];
    if (!q.length) return false;
    const kw = this.bm25(q);
    let best = 0;
    kw.forEach((v, i) => { if (v > kw[best]) best = i; });
    const matched = q.filter((t) => this.tf[best].get(t)).length;
    return matched >= 2 && kw[best] >= COVER_MIN;
  }

  extract(query: string, hits: Hit[], n = 3): Quote[] {
    const q = new Set(this.tokenize(query));
    const cands: [number, number, string][] = [];
    hits.slice(0, 3).forEach((h, hi) => {
      for (const s of splitSentences(h.chunk.text)) {
        if (NAV.test(s) || s.split(/\s+/).length < 5) continue; // skip "see the page for more" pointers
        const toks = new Set(this.tokenize(s));
        let overlap = 0;
        for (const t of q) if (toks.has(t)) overlap += this.idf.get(t) ?? 0;
        if (overlap <= 0) continue;
        cands.push([overlap * (1 - 0.05 * hi), hi, s]);
      }
    });
    cands.sort((a, b) => b[0] - a[0]);
    return cands.slice(0, n)
      .sort((a, b) => a[1] - b[1] || hits[a[1]].chunk.text.indexOf(a[2]) - hits[b[1]].chunk.text.indexOf(b[2]))
      .map(([, hi, s]) => ({ text: s, source: hi + 1 }));
  }
}

export function docText(c: Chunk): string {
  const meta = `${c.title} ${c.keywords ?? ""}`;
  return `${meta} ${meta} ${c.heading} ${c.text}`;
}

export function splitSentences(text: string): string[] {
  return text.split(/(?<=[.!?])\s+(?=[A-Z0-9"(])|\n+/).map((p) => p.replace(/^[\s-]+|[\s-]+$/g, "")).filter(Boolean);
}

function count(ts: string[]): Map<string, number> {
  const m = new Map<string, number>();
  for (const t of ts) m.set(t, (m.get(t) ?? 0) + 1);
  return m;
}
