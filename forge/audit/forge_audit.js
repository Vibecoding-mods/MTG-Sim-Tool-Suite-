// All-cards Forge audit (Forge side). See SCHEMA.md in this folder.
//   node forge_audit.js [--card NAME] [--board NAME] [--limit N] [--retry-failed] [--workers 2] [--verbose] [--image TAG]
// One docker container (JVM) per worker; each runs many games in a row via the server's `end` command.
// Results are appended to forge_results.jsonl (one record per card x board). Re-running skips pairs already present
// (with --retry-failed only ok:true pairs are skipped).
const fs = require("fs"), path = require("path"), readline = require("readline");
const { spawn, execFileSync } = require("child_process");
const MTG = process.env.MTG_TTS_DIR || "mtg-tts";
const HERE = __dirname.replace(/\\/g, "/");
const arg = (n, d) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : d; };
const flag = (n) => process.argv.includes(`--${n}`);
const VERBOSE = flag("verbose");
const newestImage = () => { try { const t = execFileSync("docker", ["image", "ls", "mtg-harness-test", "--format", "{{.Tag}}"], { encoding: "utf8" }).split(/\r?\n/).find((x) => /^eb-[0-9a-f]{12}$/.test(x)); return t ? `mtg-harness-test:${t}` : null; } catch { return null; } };
const IMAGE = arg("image", newestImage());
const SLOT = "player-0", OPP = "player-1";
const TIMEOUT_MS = Number(arg("timeout", 60000));
const RESULTS = `${HERE}/forge_results.jsonl`;
const BOARDS = JSON.parse(fs.readFileSync(`${HERE}/boards.json`, "utf8"));
const CARDS = JSON.parse(fs.readFileSync(`${HERE}/cards.json`, "utf8"));

// Per-card special setups (documented in each record's `setup` field).
// pre: spells cast first and left on the stack (card is cast on top of them); hand/gy/oppBf: extra cards created.
const BOLT = { cast: "Lightning Bolt", prefer: "opp" };
const SPECIAL = {
  "Reiterate": { pre: [BOLT], hand: ["Lightning Bolt"], text: "Lightning Bolt (targeting opp) cast first and left on the stack, then Reiterate cast on top" },
  "Return the Favor": { pre: [BOLT], hand: ["Lightning Bolt"], text: "Lightning Bolt (targeting opp) cast first and left on the stack, then Return the Favor cast on top" },
  "Arcane Denial": { pre: [BOLT], hand: ["Lightning Bolt"], text: "Lightning Bolt on the stack, countered by the tested card" },
  "Counterspell": { pre: [BOLT], hand: ["Lightning Bolt"], text: "Lightning Bolt on the stack, countered by the tested card" },
  "Render Silent": { pre: [BOLT], hand: ["Lightning Bolt"], text: "Lightning Bolt on the stack, countered by the tested card" },
  "Clever Concealment": { oppBf: ["Grizzly Bears"], text: "opponent has a Grizzly Bears" },
  "Swords to Plowshares": { oppBf: ["Grizzly Bears"], text: "opponent has a Grizzly Bears (target)", prefer: "opp" },
  "Path to Exile": { oppBf: ["Grizzly Bears"], text: "opponent has a Grizzly Bears (target)", prefer: "opp" },
  "Remove Enchantments": { oppBf: ["Ghostly Prison"], text: "opponent has a Ghostly Prison (target)", prefer: "opp" },
  "Wear // Tear": { oppBf: ["Sol Ring"], text: "opponent has a Sol Ring (target)", prefer: "opp" },
  "Akroma's Vengeance": { oppBf: ["Grizzly Bears", "Sol Ring", "Ghostly Prison"], text: "opponent has Grizzly Bears, Sol Ring, Ghostly Prison" },
  "Burn Down the House": { oppBf: ["Grizzly Bears"], text: "opponent has a Grizzly Bears; first mode chosen" },
  "Replenish": { gy: ["Propaganda", "Ghostly Prison"], text: "graveyard has Propaganda + Ghostly Prison" },
  "Snapcaster Mage": { gy: ["Lightning Bolt"], text: "graveyard has Lightning Bolt (flashback target)" },
  "Crackle with Power": { prefer: "opp", text: "target preference: opponent player" },
  "Vraska, Soul of Stone": { oppBf: ["Grizzly Bears"], text: "opponent has a Grizzly Bears" },
  "The Wandering Emperor": { oppBf: ["Grizzly Bears"], text: "opponent has a Grizzly Bears" },
};
// "gain control / needs no target" cards simply get cast. Cards a name check needs to treat specially:
const FRONT = (n) => n.split(" // ")[0];

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function deckOf(id) {
  const p = JSON.parse(fs.readFileSync(`${MTG}/decks/${id}.json`, "utf8"));
  const deck = [];
  for (const e of p.cards) for (let k = 0; k < (e.count || 1); k++) deck.push({ name: e.name });
  return { deck, commanderNames: p.commander ? [p.commander] : [] };
}
let SERIAL = 0;
function server() {
  const checks = `${MTG}/engine/checks`;
  const jar = "/build/forge-harness/target/forge-harness-jar-with-dependencies.jar";
  const sh = `mkdir -p /tmp/c && javac -nowarn -encoding UTF-8 -proc:none -d /tmp/c -cp ${jar} /checks/HeadlessGameServer.java && cd /build && exec java -Xmx3g -cp /tmp/c:${jar} forge.harness.host.HeadlessGameServer forge/forge-gui/`;
  const name = `audit-forge-${process.pid}-${++SERIAL}`;
  const p = spawn("docker", ["run", "-i", "--rm", "--name", name, "--cpus", "2", "-v", `${checks}:/checks:ro`, "--entrypoint", "sh", IMAGE, "-c", sh], { stdio: ["pipe", "pipe", "pipe"], env: { ...process.env, MSYS_NO_PATHCONV: "1" } });
  const lines = readline.createInterface({ input: p.stdout });
  const waiting = []; let dead = false, err = "";
  lines.on("line", (l) => { let v; try { v = JSON.parse(l); } catch { return; } const w = waiting.shift(); if (w) w(v); });
  p.stderr.on("data", (d) => { err = (err + d).slice(-3000); });
  p.on("exit", (c) => { dead = true; while (waiting.length) waiting.shift()({ status: "error", value: `server exited ${c}: ${err.slice(-400)}` }); });
  const ask = (line) => new Promise((resolve) => { if (dead) return resolve({ status: "error", value: "server dead" }); waiting.push(resolve); p.stdin.write(`${line}\n`); });
  const kill = () => { dead = true; try { p.kill(); } catch {} try { execFileSync("docker", ["rm", "-f", name], { stdio: "ignore" }); } catch {} while (waiting.length) waiting.shift()({ status: "error", value: "killed" }); };
  return { ask, ready: new Promise((r) => waiting.push(r)), kill, get dead() { return dead; }, name };
}

const zoneCards = (gv, zone, owner) => ((gv.zones || []).filter((z) => z.zone === zone && (owner == null || z.ownerId === owner)).flatMap((z) => z.cards || []));
const zoneCount = (gv, zone, owner) => ((gv.zones || []).find((z) => z.zone === zone && z.ownerId === owner) || {}).count || 0;
const lifeOf = (gv, id) => (gv.players || []).find((x) => x.id === id)?.life;
const isCreature = (c) => (c.types || []).includes("Creature");
const isLand = (c) => (c.types || []).includes("Land");
function snap(gv) {
  const bf = zoneCards(gv, "battlefield").filter((c) => c.controllerId === SLOT);
  return { oppLife: lifeOf(gv, OPP), myLife: lifeOf(gv, SLOT), creatures: bf.filter(isCreature).length, perms: bf.filter((c) => !isLand(c)).length, hand: zoneCount(gv, "hand", SLOT), lib: zoneCount(gv, "library", SLOT), gy: zoneCount(gv, "graveyard", SLOT), exile: zoneCount(gv, "exile", SLOT), bfIds: new Set(bf.map((c) => c.id)), bf };
}

class Timeout extends Error {}
// Play one (card, board) game on server s. Returns the record. Throws on infrastructure failure (caller restarts server).
async function playOne(s, card, boardName) {
  const board = BOARDS.boards[boardName];
  const sp = SPECIAL[card] || {};
  const rec = { card, board: boardName, side: "forge", ok: false };
  const notes = [];
  const h = await s.ask(`start ${JSON.stringify({ gameId: `audit-${Date.now()}`, variant: "Commander", startingLife: 40, seed: 11, players: [{ name: "Blue", ...deckOf("kykar_winds_fury") }, { name: "AI", ...deckOf("ai_passive_lands"), ai: true, bot: true }] })}`);
  if (h.status !== "ok") throw new Error(`start: ${String(h.value).slice(0, 300)}`);
  const view = async (strict = true) => { for (let k = 0; k < (strict ? 40 : 1); k++) { const v = await s.ask("snapshot 0"); if (v.status === "ok" && v.value) return JSON.parse(v.value); if (v.status !== "ok" && /dead|killed|exited/.test(v.value)) throw new Error(v.value); await sleep(50); } if (strict) throw new Error("no snapshot"); return null; };
  let lastId = null;
  const next = async () => { for (let it = 0; ; it++) { if (VERBOSE && it % 100 === 99) console.error("   ...waiting for prompt, last=" + lastId); const p = await s.ask("prompt"); if (p.value) { const q = JSON.parse(p.value); if (q.promptId !== lastId) { lastId = q.promptId; return q; } } const e = await s.ask("error"); if (e.value) throw new Error(`engine error: ${e.value.split("\n").slice(0, 4).join(" | ")}`); if ((await s.ask("over")).value === "true") return null; await sleep(20); } };
  const submit = async (type, output) => { const r = await s.ask(`submit ${JSON.stringify({ type, output })}`); if (r.status !== "ok") throw new Error(`refused: ${String(r.value).slice(0, 300)}`); };
  const BEFORE = {
    diceRolled: () => ({ type: "diceRolledAcknowledged" }), chooseBlockers: () => ({ type: "declareBlockers", assignments: [] }), chooseAttackers: () => ({ type: "declareAttackers", assignments: [] }),
    reorder: (i) => ({ type: "reorderDecision", orderedIds: i.items.map((x) => x.id) }), revealCards: () => ({ type: "revealCardsAcknowledged" }),
    chooseBoolean: () => ({ type: "decision", value: true }),
    mulligan: () => ({ type: "mulliganDecision", keep: true }), mulliganPutBack: (i) => ({ type: "mulliganPutBackDecision", cardIds: i.handCardIds.slice(0, i.count) }),
    scry: (i) => ({ type: "scryDecision", zoneCardIds: i.zones.map((_, k) => (k === Math.max(0, i.zones.indexOf("libraryTop")) ? i.cards.map((c) => c.id) : [])) }),
  };
  // Generic answers for in-game prompts. Target preference: "opp" = the opponent player / opponent's permanent first.
  let prefer = null;
  const seenTypes = {};
  const answer = async (p, gv, ctx) => {
    const input = p.input || {}, type = input.type; seenTypes[type] = (seenTypes[type] || 0) + 1;
    if (VERBOSE) console.error(`  [${s.name}] ${type} ${p.decidingPlayerId} ${JSON.stringify(input).slice(0, 700)}`);
    if (type === "payManaCost") return submit(type, { type: "pay", auto: !input.canConfirmFromPool });
    if (type === "chooseFromSelection") {
      const opts = input.options || []; const i = opts.findIndex((o) => new RegExp(BOARDS.creatureTypeChoice || "Wizard", "i").test(o.label || o.text || JSON.stringify(o)));
      return submit(type, { type: "selectionDecision", chosenIndices: [i >= 0 ? i : 0] });
    }
    if (type === "chooseBoardTargets") {
      const cands = input.candidates || []; let c = cands[0];
      // multi-target prompts come one target at a time (chosenTargets counts so far): take max(min,1) targets, then stop
      if ((input.chosenTargets || 0) >= Math.max(input.minTargets || 0, 1)) return submit(type, { type: "boardTargets", chosen: [] });
      if (prefer === "opp" || input.hostile) c = cands.find((x) => x.id === OPP) || cands.find((x) => { const k = (gv.zones || []).flatMap((z) => z.cards || []).find((y) => y.id === x.id); return k && k.controllerId === OPP; }) || c;
      if (c) notes.push(`target:${c.name || c.label || c.id}`);
      return submit(type, { type: "boardTargets", chosen: c ? [{ kind: c.kind, id: c.id }] : [] });
    }
    if (type === "chooseNumber") { notes.push(`number:${input.max ?? input.min}`); return submit(type, { type: "numberDecision", chosenNumber: input.max != null ? input.max : input.min }); }
    if (type === "chooseCards") {
      const cards = input.cards || []; const n = Math.min(cards.length, Math.max(input.min || 0, input.max ? 1 : 0, input.min || 0)); const pick = cards.slice(0, Math.min(n, input.max || n));
      notes.push(`chose:${pick.map((c) => c.name || c.identity?.name || c.id).join("/")}`);
      return submit(type, { type: "chooseCardsDecision", chosenCardIds: pick.map((c) => c.id) });
    }
    if (BEFORE[type]) return submit(type, BEFORE[type](input));
    throw new Error(`unhandled prompt type ${type}: ${JSON.stringify(input).slice(0, 300)}`);
  };

  let p, gv;
  for (;;) { // up to our own first main phase
    p = await next(); if (!p) throw new Error("game ended before setup");
    gv = await view(); const type = p.input?.type;
    if (type === "chooseAction" && p.decidingPlayerId === SLOT && gv.activePlayerId === SLOT && gv.step === "main1" && !(gv.stack || []).length) break;
    if (type === "chooseAction") { await submit(type, { type: "pass" }); continue; }
    await answer(p, gv);
  }
  const hand0 = zoneCards(gv, "hand", SLOT);
  const ops = [
    ...BOARDS.lands.map((n) => ({ op: "createCard", name: n, zone: "battlefield", player: SLOT })),
    ...board.map((n) => ({ op: "createCard", name: n, zone: "battlefield", player: SLOT })),
    ...(sp.oppBf || []).map((n) => ({ op: "createCard", name: n, zone: "battlefield", player: OPP })),
    ...(sp.gy || []).map((n) => ({ op: "createCard", name: n, zone: "graveyard", player: SLOT })),
    ...(sp.hand || []).map((n) => ({ op: "createCard", name: n, zone: "hand", player: SLOT })),
    { op: "createCard", name: card, zone: "hand", player: SLOT },
    ...hand0.map((c) => ({ op: "move", card: c.id, zone: "library", position: "bottom" })),
  ];
  await s.ask(`submit ${JSON.stringify({ kind: "apply_state", fixId: 1, ops })}`);
  for (let t = 0; t < 400; t++) { gv = await view(false); if (gv?.stateFix?.fixId === 1) break; await sleep(50); }
  if (!gv?.stateFix?.applied) { rec.note = `setup refused: ${JSON.stringify(gv?.stateFix)}`; return rec; }
  // identity check: the card in hand must be the intended one
  const wantFull = card, wantFront = FRONT(card);
  const handNames = zoneCards(gv, "hand", SLOT).map((c) => c.identity?.name);
  const created = handNames.filter((n) => n && (n === wantFull || n === wantFront || n.startsWith(wantFront + " //")));
  if (!created.length) { rec.note = `identity mismatch: wanted "${card}", hand has [${handNames.join(", ")}]`; return rec; }
  // settle any triggers from setup (e.g. Impact Tremors seeing Mentor enter) before measuring the baseline
  for (let k = 0; k < 40; k++) {
    p = await next(); if (!p) break; gv = await view();
    if (p.input?.type === "chooseAction" && p.decidingPlayerId === SLOT) { if (!(gv.stack || []).length) break; await submit("chooseAction", { type: "pass" }); continue; }
    if (p.input?.type === "chooseAction") { await submit("chooseAction", { type: "pass" }); continue; }
    await answer(p, gv);
  }
  lastId = null; // the pending chooseAction prompt is re-read (its action list now includes the created cards)
  const base = snap(gv);
  const script = [...(sp.pre || []), { cast: card, prefer: sp.prefer }];
  rec.setup = [sp.text, board.length ? `board: ${board.join(", ")}` : "board: lands only"].filter(Boolean).join("; ");
  const t0 = Date.now(); let n = 0;
  for (;;) {
    if (++n > 200) { notes.push("prompt budget exceeded"); break; }
    p = await next(); if (!p) { notes.push("game ended"); break; }
    gv = await view(); const type = p.input?.type;
    if (type === "chooseAction" && p.decidingPlayerId === SLOT) {
      const stack = gv.stack || [];
      if (script.length && gv.step === "main1" && gv.activePlayerId === SLOT) {
        const st = script[0], front = FRONT(st.cast);
        const a = (p.input.actions || []).find((x) => x.type === "cast" && new RegExp(`^(Cast|Play) ${front.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`, "i").test(x.label || ""));
        if (a) { script.shift(); prefer = st.prefer || null; await submit(type, { type: "act", actionId: a.id }); continue; }
        if (stack.length || st.cast === card) {
          const labels = (p.input.actions || []).map((x) => x.label).join(" | ").slice(0, 400);
          rec.note = `cannot cast ${st.cast}: not among actions [${labels}]`; rec.ok = false;
          const sn = snap(gv); rec.partial = true; return rec;
        }
      }
      if (!stack.length && !script.length) break; // everything resolved
      await submit(type, { type: "pass" }); continue;
    }
    if (type === "chooseAction") { await submit(type, { type: "pass" }); continue; }
    await answer(p, gv);
  }
  gv = await view(false) || gv;
  const after = snap(gv);
  const tokens = {};
  for (const c of after.bf) if (!base.bfIds.has(c.id) && c.identity?.isToken) { const nm = (c.identity.name || "?").replace(/ Token$/, ""); tokens[nm] = (tokens[nm] || 0) + 1; }
  Object.assign(rec, {
    ok: true,
    oppLife: base.oppLife - after.oppLife, myLife: after.myLife - base.myLife,
    creaturesDelta: after.creatures - base.creatures, permanentsDelta: after.perms - base.perms,
    handDelta: after.hand - base.hand, libDelta: after.lib - base.lib, gyDelta: after.gy - base.gy, exileDelta: after.exile - base.exile,
    tokens, ms: Date.now() - t0,
  });
  const nt = [...new Set(notes)].join("; "); if (nt) rec.note = nt;
  return rec;
}

async function endGame(s) { try { await Promise.race([s.ask("end"), sleep(8000)]); } catch {} }

async function main() {
  if (!IMAGE) { console.error("no harness image"); process.exit(1); }
  const onlyCard = arg("card"), onlyBoard = arg("board"), limit = Number(arg("limit", 1e9)), nWorkers = Number(arg("workers", 2));
  const done = new Set();
  if (fs.existsSync(RESULTS)) for (const l of fs.readFileSync(RESULTS, "utf8").split(/\r?\n/)) { if (!l.trim()) continue; try { const r = JSON.parse(l); if (!flag("retry-failed") || r.ok) done.add(`${r.card}|${r.board}`); } catch {} }
  const jobs = [];
  for (const card of CARDS) for (const b of Object.keys(BOARDS.boards)) {
    if (onlyCard && !onlyCard.split(",").includes(card)) continue; if (onlyBoard && b !== onlyBoard) continue;
    if (done.has(`${card}|${b}`)) continue; jobs.push({ card, board: b });
  }
  const todo = jobs.slice(0, limit);
  console.error(`image ${IMAGE}; ${todo.length} jobs (${jobs.length} pending)`);
  let idx = 0, nOk = 0, nFail = 0; const t0 = Date.now();
  async function worker(w) {
    let s = null;
    const fresh = async () => { if (s) s.kill(); s = server(); await Promise.race([s.ready, sleep(120000)]); };
    await fresh();
    for (;;) {
      const j = todo[idx++]; if (!j) break;
      let rec;
      try {
        let to; const timer = new Promise((_, rej) => { to = setTimeout(() => rej(new Timeout(`timeout after ${TIMEOUT_MS / 1000}s`)), TIMEOUT_MS); });
        try { rec = await Promise.race([playOne(s, j.card, j.board), timer]); } finally { clearTimeout(to); }
        await endGame(s);
      } catch (e) {
        rec = { card: j.card, board: j.board, side: "forge", ok: false, note: `${e instanceof Timeout ? "TIMEOUT: " : "error: "}${String(e.message || e).slice(0, 500)}` };
        await fresh(); // game state unknown: new JVM
      }
      rec.side = "forge";
      fs.appendFileSync(RESULTS, JSON.stringify(rec) + "\n");
      rec.ok ? nOk++ : nFail++;
      console.error(`[w${w}] ${rec.ok ? "ok  " : "FAIL"} ${j.card} / ${j.board}${rec.ok ? ` opp-${rec.oppLife} me+${rec.myLife} cre${rec.creaturesDelta} hand${rec.handDelta} lib${rec.libDelta} gy${rec.gyDelta} ex${rec.exileDelta} ${JSON.stringify(rec.tokens)}` : " " + rec.note} (${((Date.now() - t0) / 1000) | 0}s)`);
    }
    if (s) { try { await s.ask("quit"); } catch {} setTimeout(() => s.kill(), 1000); }
  }
  await Promise.all(Array.from({ length: nWorkers }, (_, w) => worker(w)));
  console.error(`done: ok ${nOk} fail ${nFail} in ${((Date.now() - t0) / 1000) | 0}s`);
  setTimeout(() => process.exit(0), 2500);
}
main();
