// Paired analysis of phase2_results.jsonl:  node phase2_analyze.js [labelA=base] [labelB=stupor] [file]
const fs = require("fs");
const HERE = __dirname.replace(/\\/g, "/");
const A = process.argv[2] || "base", B = process.argv[3] || "stupor", FILE = process.argv[4] || `${HERE}/phase2_results.jsonl`;
const rows = fs.readFileSync(FILE, "utf8").split(/\r?\n/).filter(Boolean).map((l) => JSON.parse(l));
const by = (lab) => new Map(rows.filter((r) => r.label === lab && !r.error).map((r) => [r.seed, r]));
const a = by(A), b = by(B);
const seeds = [...a.keys()].filter((s) => b.has(s)).sort((x, y) => x - y);
const CENS = 9; // turn never reached within 8 turns counts as 9
const M = {
  "Kykar cast turn (null=9)": (r) => r.turnKykar ?? CENS,
  "Kykar cast by T4 (0/1)": (r) => (r.turnKykar != null && r.turnKykar <= 4 ? 1 : 0),
  "Kykar cast by T5 (0/1)": (r) => (r.turnKykar != null && r.turnKykar <= 5 ? 1 : 0),
  "tokens end T4": (r) => r.tokens["4"], "tokens end T5": (r) => r.tokens["5"], "tokens end T6": (r) => r.tokens["6"], "tokens end T7": (r) => r.tokens["7"],
  "damage by T5": (r) => r.dmg["5"], "damage by T6": (r) => r.dmg["6"], "damage by T7": (r) => r.dmg["7"],
  "opp dead by T6 (0/1)": (r) => (r.oppDeadTurn != null && r.oppDeadTurn <= 6 ? 1 : 0),
  "opp dead by T7 (0/1)": (r) => (r.oppDeadTurn != null && r.oppDeadTurn <= 7 ? 1 : 0),
  "opp dead by T8 (0/1)": (r) => (r.oppDeadTurn != null ? 1 : 0),
  "first lethal turn (null=9)": (r) => r.oppDeadTurn ?? CENS,
  "spells cast by T6": (r) => r.spells6,
};
const mean = (x) => x.reduce((p, c) => p + c, 0) / x.length;
const sd = (x) => { const m = mean(x); return Math.sqrt(x.reduce((p, c) => p + (c - m) ** 2, 0) / Math.max(1, x.length - 1)); };
const f = (v) => (Math.round(v * 100) / 100).toFixed(2);
console.log(`paired seeds: ${seeds.length} (${A}: ${a.size} ok, ${B}: ${b.size} ok)`);
const out = [];
for (const [name, fn] of Object.entries(M)) {
  const xa = seeds.map((s) => fn(a.get(s))), xb = seeds.map((s) => fn(b.get(s))), d = seeds.map((_, i) => xb[i] - xa[i]);
  const se = sd(d) / Math.sqrt(d.length), md = mean(d);
  const line = { metric: name, A: f(mean(xa)), B: f(mean(xb)), diff: f(md), lo: f(md - 1.96 * se), hi: f(md + 1.96 * se), sig: md - 1.96 * se > 0 || md + 1.96 * se < 0 ? "yes" : "no" };
  out.push(line);
  console.log(`| ${name} | ${line.A} | ${line.B} | ${line.diff} | ${line.lo} to ${line.hi} | ${line.sig} |`);
}
const wall = (m) => f(mean([...m.values()].map((r) => r.wallSeconds)));
console.log(`mean wall seconds per game: ${A} ${wall(a)}, ${B} ${wall(b)}`);
const errs = rows.filter((r) => r.error); console.log(`error rows: ${errs.length}`, errs.slice(0, 3).map((r) => r.label + ":" + r.seed + ":" + r.error));
console.log("games with no Kykar by T8:", A, seeds.filter((s) => a.get(s).turnKykar == null).length, B, seeds.filter((s) => b.get(s).turnKykar == null).length);
