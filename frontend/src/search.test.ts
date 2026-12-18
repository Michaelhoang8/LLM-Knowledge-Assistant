import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { Search } from "./search";

const index = JSON.parse(readFileSync(new URL("../public/index.json", import.meta.url), "utf8"));
const cases: { q: string; ids: string[]; covered: boolean }[] = JSON.parse(readFileSync(new URL("./parity.json", import.meta.url), "utf8"));
const engine = new Search(index);

describe("browser search matches the Python API", () => {
  for (const c of cases) {
    it(c.q, () => {
      expect(engine.search(c.q, 5).map((h) => h.chunk.id)).toEqual(c.ids);
      expect(engine.covered(c.q)).toBe(c.covered);
    });
  }
});
