// Phase 0: headless 4-player Commander games, Forge AI in all four seats. Kykar (seat 0) vs three precons.
//   node phase0.js [--games N] [--seed S] [--timeout-min 10] [--concurrency 2] [--image mtg-harness-test:eb-xxxx] [--verbose] [--dump]
// Seed: game i uses seed (S + i). Passed as `seed` in the start JSON (same as scenario.js); whether the engine honours it is unverified.
// Appends one JSON line per game to phase0_results.jsonl (this folder). Hard cap: 2 concurrent games (6-core PC, --cpus 2 each).
const fs = require("fs"), readline = require("readline");
const { spawn, execFileSync } = require("child_process");
const HERE = __dirname.replace(/\\/g, "/");
const MTG = process.env.MTG_TTS_DIR || "mtg-tts";
const arg = (n, d) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : d; };
const flag = (n) => process.argv.includes(`--${n}`);
const GAMES = +arg("games", 1), SEED0 = +arg("seed", 100), TIMEOUT_MS = +arg("timeout-min", 10) * 60000;
const CONC = Math.min(2, Math.max(1, +arg("concurrency", 2))); // hard limit 2
const VERBOSE = flag("verbose"), DUMP = flag("dump");
const OUT = `${HERE}/phase0_results.jsonl`;
const newestImage = () => { try { const t = execFileSync("docker", ["image", "ls", "mtg-harness-test", "--format", "{{.Tag}}"], { encoding: "utf8" }).split(/\r?\n/).find((x) => /^eb-[0-9a-f]{12}$/.test(x)); return t ? `mtg-harness-test:${t}` : null; } catch { return null; } };
const IMAGE = arg("image", newestImage());

const DECKS = [
  `${HERE}/decks/kykar_flow_current.json`,
  `${HERE}/decks/brc_urza_s_iron_alliance.json`,
  `${HERE}/decks/clb_party_time.json`,
  `${HERE}/decks/ltc_riders_of_rohan.json`,
].map((f) => ({ file: f, ...JSON.parse(fs.readFileSync(f, "utf8")) }));
const deckOf = (p) => { const deck = []; for (const e of p.cards) for (let k = 0; k < (e.count || 1); k++) deck.push({ name: e.name, setCode: e.set || undefined, collectorNumber: e.cardNumber ? String(e.cardNumber) : undefined }); return { deck, commanderNames: p.commander ? [p.commander] : [] }; };

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const BEFORE = {
  diceRolled: () => ({ type: "diceRolledAcknowledged" }), chooseBlockers: () => ({ type: "declareBlockers", assignments: [] }), chooseAttackers: () => ({ type: "declareAttackers", assignments: [] }),
  reorder: (i) => ({ type: "reorderDecision", orderedIds: i.items.map((x) => x.id) }), chooseNumber: (i) => ({ type: "numberDecision", chosenNumber: i.min }), revealCards: () => ({ type: "revealCardsAcknowledged" }),
  chooseBoolean: () => ({ type: "decision", value: true }), chooseCards: (i) => ({ type: "chooseCardsDecision", chosenCardIds: i.cards.slice(0, i.min).map((c) => c.id) }),
  mulligan: () => ({ type: "mulliganDecision", keep: true }), mulliganPutBack: (i) => ({ type: "mulliganPutBackDecision", cardIds: i.handCardIds.slice(0, i.count) }),
  scry: (i) => ({ type: "scryDecision", zoneCardIds: i.zones.map((_, k) => (k === Math.max(0, i.zones.indexOf("libraryTop")) ? i.cards.map((c) => c.id) : [])) }),
  chooseAction: () => ({ type: "pass" }), payManaCost: (i) => ({ type: "pay", auto: !i.canConfirmFromPool }),
  chooseFromSelection: () => ({ type: "selectionDecision", chosenIndices: [0] }),
  chooseBoardTargets: (i) => { const c = (i.candidates || [])[0]; return { type: "boardTargets", chosen: c ? [{ kind: c.kind, id: c.id }] : [] }; },
};

function server(name) {
  const checks = `${MTG}/engine/checks`;
  const jar = "/build/forge-harness/target/forge-harness-jar-with-dependencies.jar";
  const sh = `mkdir -p /tmp/c && javac -nowarn -encoding UTF-8 -proc:none -d /tmp/c -cp ${jar} /checks/HeadlessGameServer.java && cd /build && exec java -Xmx3g -cp /tmp/c:${jar} forge.harness.host.HeadlessGameServer forge/forge-gui/`;
  const p = spawn("docker", ["run", "-i", "--rm", "--name", name, "--cpus", "2", "-v", `${checks}:/checks:ro`, "--entrypoint", "sh", IMAGE, "-c", sh], { stdio: ["pipe", "pipe", "pipe"], env: { ...process.env, MSYS_NO_PATHCONV: "1" } });
  const lines = readline.createInterface({ input: p.stdout });
  const waiting = []; let exited = null, err = "";
  lines.on("line", (l) => { let v; try { v = JSON.parse(l); } catch { return; } const w = waiting.shift(); if (w) w(v); });
  p.stderr.on("data", (d) => { err = (err + d).slice(-3000); });
  p.on("exit", (c) => { exited = c; while (waiting.length) waiting.shift()({ status: "error", value: `server exited ${c}: ${err.slice(-500)}` }); });
  const ask = (line) => exited !== null ? Promise.resolve({ status: "error", value: `server exited ${exited}` }) : new Promise((resolve) => { waiting.push(resolve); p.stdin.write(`${line}\n`); });
  const kill = () => { try { execFileSync("docker", ["kill", name], { stdio: "ignore" }); } catch {} try { p.kill(); } catch {} };
  return { ask, ready: new Promise((r) => waiting.push(r)), kill, quit: () => { try { p.stdin.write("quit\n"); } catch {} setTimeout(kill, 1500); }, err: () => err, exited: () => exited };
}

const cardsOf = (gv, zone, owner) => ((gv.zones || []).filter((z) => z.zone === zone && (owner == null || z.ownerId === owner)).flatMap((z) => z.cards || []));
const isType = (c, t) => JSON.stringify(c.types || c.identity?.types || c.typeLine || c.identity?.typeLine || "").toLowerCase().includes(t);

async function playGame(idx) {
  const seed = SEED0 + idx, name = `phase0-${process.pid}-${idx}`;
  const rec = { game: idx, seed, image: IMAGE, decks: DECKS.map((d) => d.id), startedAt: new Date().toISOString(), wallSeconds: null, turn: null, winner: null, over: null, errors: [], timedOut: false, crashed: false, prompts: 0, promptTypes: {}, seat0: null };
  const t0 = Date.now();
  const s = server(name);
  let finished = false;
  const timer = setTimeout(() => { if (!finished) { rec.timedOut = true; rec.errors.push(`timeout after ${TIMEOUT_MS / 60000} min`); s.kill(); } }, TIMEOUT_MS);
  let lastGv = null;
  const view = async () => { const v = await s.ask("snapshot 0"); if (v.status === "ok" && v.value) { try { lastGv = JSON.parse(v.value); } catch {} } return lastGv; };
  try {
    await s.ready;
    const players = DECKS.map((d, k) => ({ name: k === 0 ? "Kykar" : `Opp${k}`, ...deckOf(d), ai: true, bot: true }));
    const h = await s.ask(`start ${JSON.stringify({ gameId: `p0-${idx}`, variant: "Commander", startingLife: 40, seed, players })}`);
    if (h.status !== "ok") throw new Error(`start failed: ${String(h.value).slice(0, 400)}`);
    let lastId = null, lastProgress = Date.now(), lastSnap = 0;
    for (;;) {
      if (rec.timedOut) break;
      if (s.exited() !== null && s.exited() !== 0) { rec.crashed = true; throw new Error(`server exited ${s.exited()}: ${s.err().slice(-400)}`); }
      const ov = await s.ask("over");
      if (ov.status === "ok" && ov.value === "true") break;
      const er = await s.ask("error");
      if (er.status === "ok" && er.value) { rec.errors.push(String(er.value).split("\n").slice(0, 4).join(" | ").slice(0, 500)); break; }
      const p = await s.ask("prompt");
      if (p.status === "ok" && p.value) {
        const q = JSON.parse(p.value);
        if (q.promptId !== lastId) {
          lastId = q.promptId; rec.prompts++; lastProgress = Date.now();
          const type = q.input?.type; rec.promptTypes[type] = (rec.promptTypes[type] || 0) + 1;
          if (VERBOSE) console.error(`[g${idx}] prompt ${type} for ${q.decidingPlayerId}`);
          const f = BEFORE[type];
          if (!f) { rec.errors.push(`unhandled prompt ${type}`); break; }
          const r = await s.ask(`submit ${JSON.stringify({ type, output: f(q.input || {}) })}`);
          if (r.status !== "ok") { rec.errors.push(`submit refused (${type}): ${String(r.value).slice(0, 200)}`); break; }
          continue;
        }
      }
      if (Date.now() - lastSnap > 5000) { lastSnap = Date.now(); const gv = await view(); if (gv && VERBOSE) console.error(`[g${idx}] ${Math.round((Date.now() - t0) / 1000)}s turn=${gv.turn ?? gv.turnNumber} step=${gv.step} active=${gv.activePlayerId}`); }
      await sleep(150);
    }
    const gv = await view();
    if (gv) {
      rec.turn = gv.turn ?? gv.turnNumber ?? null;
      rec.over = gv.gameOver ?? null;
      const go = gv.gameOver;
      const w = gv.winnerId ?? (go && go.winnerId) ?? null;
      const wid = Array.isArray(w) ? w[0] : (w && typeof w === "object" ? (w.id || w.playerId) : w);
      if (wid != null) { const m = /(\d+)\s*$/.exec(String(wid)); rec.winner = { slot: wid, seat: m ? +m[1] : null, deck: m ? DECKS[+m[1]]?.id : null }; }
      rec.players = (gv.players || []).map((x) => ({ id: x.id || x.playerId, life: x.life }));
      const S0 = "player-0";
      const bf = cardsOf(gv, "battlefield", S0), gy = cardsOf(gv, "graveyard", S0), ex = cardsOf(gv, "exile", S0);
      const tok = (c) => !!(c.isToken || c.token || c.identity?.isToken);
      rec.seat0 = { battlefield: bf.length, creatureTokens: bf.filter((c) => tok(c) && isType(c, "creature")).length, noncreatureNonlandPermanents: bf.filter((c) => !isType(c, "creature") && !isType(c, "land")).length, spellsInGraveyard: gy.filter((c) => isType(c, "instant") || isType(c, "sorcery")).length, graveyard: gy.length, exile: ex.length };
      if (DUMP) { fs.writeFileSync(`${HERE}/phase0_lastsnapshot_g${idx}.json`, JSON.stringify(gv)); }
    }
    if (!rec.over && !rec.timedOut && !rec.errors.length) rec.errors.push("loop ended without game over");
  } catch (e) { rec.errors.push(String(e.message || e).slice(0, 500)); if (/server exited/.test(String(e.message))) rec.crashed = true; }
  finished = true; clearTimeout(timer);
  rec.wallSeconds = Math.round((Date.now() - t0) / 100) / 10;
  s.quit();
  fs.appendFileSync(OUT, JSON.stringify(rec) + "\n");
  console.log(JSON.stringify(rec));
  return rec;
}

(async () => {
  if (!IMAGE) { console.error("no harness image"); process.exit(1); }
  console.error(`phase0: ${GAMES} game(s), concurrency ${CONC}, timeout ${TIMEOUT_MS / 60000} min, image ${IMAGE}`);
  let next = 0;
  const worker = async () => { while (next < GAMES) { const i = next++; await playGame(i); } };
  await Promise.all(Array.from({ length: Math.min(CONC, GAMES) }, worker));
  setTimeout(() => process.exit(0), 1500);
})();
