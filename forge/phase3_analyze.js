// Reads phase3_results.jsonl, prints per-game markdown table + win rate with Wilson 95% interval.
const fs = require("fs");
const rows = fs.readFileSync(__dirname + "/phase3_results.jsonl", "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l)).sort((a, b) => a.game - b.game);
const short = (d) => (d || "?").replace("precons/", "").replace("brc_urza_s_iron_alliance", "Urza").replace("clb_party_time", "Party").replace("ltc_riders_of_rohan", "Rohan");
const wilson = (k, n) => { const z = 1.96, p = k / n, d = 1 + z * z / n, c = p + z * z / (2 * n), m = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)); return [(c - m) / d, (c + m) / d]; };
const ok = rows.filter((r) => r.over && !r.errors.length && !r.timedOut);
const f = (x) => (x == null ? "-" : x);
console.log("| g | seed | seats 1/2/3 | winner | end turn (global) | Kykar turns played | Kykar 1st cast (own turn) | Kykar 1st dmg (own turn) | Kykar died (own turn) | wall s |");
console.log("|---|---|---|---|---|---|---|---|---|---|");
for (const r of rows) console.log(`| ${r.game} | ${r.seed} | ${r.decks.slice(1).map(short).join("/")} | ${r.winner ? (r.winner.seat === 0 ? "KYKAR" : short(r.winner.deck)) : (r.errors[0] || "none").slice(0, 30)} | ${f(r.endTurnGlobal ?? r.turn)} | ${f(r.kykarOwnTurnsPlayed)} | ${f(r.kykarFirstCastOwnTurn)} | ${f(r.kykarFirstDmgOwnTurn)} | ${f(r.kykarLostOwnTurn)} | ${r.wallSeconds} |`);
const n = ok.length, k = ok.filter((r) => r.winner && r.winner.seat === 0).length;
const [lo, hi] = wilson(k, n);
console.log(`\nGames total ${rows.length}, valid ${n}, Kykar wins ${k} (${(100 * k / n).toFixed(1)}%), Wilson 95% ${(100 * lo).toFixed(1)}-${(100 * hi).toFixed(1)}%`);
const byDeck = {}; for (const r of ok) { const d = r.winner ? (r.winner.seat === 0 ? "Kykar" : short(r.winner.deck)) : "none"; byDeck[d] = (byDeck[d] || 0) + 1; }
console.log("Winners:", JSON.stringify(byDeck));
const avg = (a) => (a.length ? (a.reduce((x, y) => x + y, 0) / a.length).toFixed(1) : "-");
const kw = ok.filter((r) => r.winner && r.winner.seat === 0);
console.log(`Avg end turn global: all ${avg(ok.map((r) => r.endTurnGlobal))}, Kykar wins ${avg(kw.map((r) => r.endTurnGlobal))} (own turns ${avg(kw.map((r) => r.kykarOwnTurnsPlayed))}), Kykar losses ${avg(ok.filter((r) => !kw.includes(r)).map((r) => r.endTurnGlobal))}`);
const cast = ok.filter((r) => r.kykarFirstCastOwnTurn != null);
console.log(`Kykar cast in ${cast.length}/${n} games; avg first cast own turn ${avg(cast.map((r) => r.kykarFirstCastOwnTurn))}`);
const dm = ok.filter((r) => r.kykarFirstDmgOwnTurn != null);
console.log(`Kykar seat dealt damage to an opponent in ${dm.length}/${n}; avg first damage own turn ${avg(dm.map((r) => r.kykarFirstDmgOwnTurn))}`);
const lost = ok.filter((r) => r.kykarStatus === "lost");
console.log(`Kykar eliminated in ${lost.length}/${n}; avg own turn of death ${avg(lost.map((r) => r.kykarLostOwnTurn))}; avg turns survived (all games, own turns) ${avg(ok.map((r) => r.kykarLostOwnTurn ?? r.kykarOwnTurnsPlayed))}`);
console.log(`Wall seconds avg ${avg(ok.map((r) => r.wallSeconds))}`);
