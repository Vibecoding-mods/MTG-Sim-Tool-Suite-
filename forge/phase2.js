// Phase 2: scripted goldfish. Kykar plays alone (opponent = passive AI, lands only) for N turns with a fixed priority pilot,
// executed by the real Forge engine. Same seed => same shuffle, so a base list and a swapped list are paired.
//   node phase2.js --deck decks/X.json --label NAME --seeds 1-60 [--concurrency 1] [--turns 8] [--timeout-sec 300] [--verbose] [--verify-deck]
// Output: one JSON line per game appended to phase2_results.jsonl (resumable: (label, seed) pairs already present are skipped).
// Pilot summary (see PRIORITY below): land first (fixing missing W/U/R, tapped lands when nothing to cast), then loop on
// "cast the best castable card": mana rocks > Kykar > engines > Crackle (5+ creatures) > cantrips/tutors > other permanents.
// Counters, removal, wraths and planeswalkers are never cast. Approach only with 14+ mana. Attack with everything.
const fs = require("fs"), readline = require("readline");
const { spawn, execFileSync } = require("child_process");
const MTG = process.env.MTG_TTS_DIR || "mtg-tts";
const HERE = __dirname.replace(/\\/g, "/");
const arg = (n, d) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : d; };
const flag = (n) => process.argv.includes(`--${n}`);
const NOCAST = flag("nocast"), VERBOSE = flag("verbose"), TURNS = +arg("turns", 8), TIMEOUT_MS = +arg("timeout-sec", 300) * 1000;
const CONC = Math.min(2, Math.max(1, +arg("concurrency", 1)));
const OUT = arg("out", `${HERE}/phase2_results.jsonl`);
const DECKFILE = arg("deck"), LABEL = arg("label", "run");
const newestImage = () => { try { const t = execFileSync("docker", ["image", "ls", "mtg-harness-test", "--format", "{{.Tag}}"], { encoding: "utf8" }).split(/\r?\n/).find((x) => /^eb-[0-9a-f]{12}$/.test(x)); return t ? `mtg-harness-test:${t}` : null; } catch { return null; } };
const IMAGE = arg("image", newestImage());
const SLOT = "player-0", OPP = "player-1";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const log = (...a) => { if (VERBOSE) console.error(...a); };

function deckOf(file) {
  const p = JSON.parse(fs.readFileSync(file, "utf8")); const deck = [];
  for (const e of p.cards) for (let k = 0; k < (e.count || 1); k++) deck.push({ name: e.name });
  return { deck, commanderNames: p.commander ? [p.commander] : [], names: [...new Set(p.cards.map((c) => c.name))] };
}
const OPPDECK = (() => { const p = JSON.parse(fs.readFileSync(`${MTG}/decks/ai_passive_lands.json`, "utf8")); const deck = []; for (const e of p.cards) for (let k = 0; k < (e.count || 1); k++) deck.push({ name: e.name }); return { deck, commanderNames: [p.commander] }; })();

// ---------- priority tables (lower index = cast first) ----------
const ROCKS = ["Sol Ring", "Arcane Signet", "Talisman of Creativity", "Talisman of Progress", "Izzet Signet", "Thought Vessel", "Mindsplice Apparatus", "Sapphire Medallion"];
const KYKAR = "Kykar, Wind's Fury";
const ENGINES = ["Impact Tremors", "Warleader's Call", "Purphoros, God of the Forge", "Anointed Procession", "Arcane Bombardment", "Cathars' Crusade", "Jeskai Ascendancy", "Arcane Adaptation", "Monastery Mentor", "Third Path Iconoclast", "Harmonic Prodigy", "Roaming Throne", "Karlach, Fury of Avernus"];
const CHEAP = ["Enlightened Tutor", "Idyllic Tutor", "Brainstorm", "Ponder", "Opt", "Consider", "Gamble", "Seething Song"];
const TUTOR_TARGETS = ["Impact Tremors", "Arcane Bombardment", "Anointed Procession", "Warleader's Call"]; // then ENGINES order
// never cast in a goldfish: counters, removal, wraths, copy spells with no target, planeswalkers (we do not activate), equipment (we do not equip)
const HOLD = new Set(["Counterspell", "Arcane Denial", "Render Silent", "Clever Concealment", "Confounding Riddle", "Swords to Plowshares", "Path to Exile", "Akroma's Will", "Akroma's Vengeance", "Burn Down the House", "Remove Enchantments", "Wear // Tear", "Wear", "Return the Favor", "Reiterate", "Replenish", "Sink into Stupor", "Vraska, Soul of Stone", "The Wandering Emperor", "Ral, Storm Conduit", "Skullclamp", "Wizard's Staff"]);
const rank = (name) => { let i = ROCKS.indexOf(name); if (i >= 0) return 100 + i; if (name === KYKAR) return 200; i = ENGINES.indexOf(name); if (i >= 0) return 300 + i; if (name === "Crackle with Power") return 400; i = CHEAP.indexOf(name); if (i >= 0) return 500 + i; return 600; };

// ---------- snapshot helpers ----------
const zoneCards = (gv, zone, owner) => ((gv.zones || []).filter((z) => z.zone === zone && (owner == null || z.ownerId === owner)).flatMap((z) => z.cards || []));
const nm = (c) => c.identity?.name || "";
const front = (n) => n.split(" // ")[0];
const isLand = (c) => (c.types || []).includes("Land");
const isCre = (c) => (c.types || []).includes("Creature");
const lifeOf = (gv, id) => (gv.players || []).find((x) => x.id === id)?.life;
const myBf = (gv) => zoneCards(gv, "battlefield").filter((c) => c.controllerId === SLOT);
const COL = ["W", "U", "R"];
function produces(c) { // colours (of W/U/R) a permanent can make, from its rules text
  const t = c.text || ""; const out = new Set();
  if (/any colou?r|commander's colou?r identity/i.test(t)) COL.forEach((x) => out.add(x));
  for (const m of t.matchAll(/Add ([^.\n]*)/gi)) for (const s of m[1].matchAll(/\{([WUBRGC])\}/g)) if (COL.includes(s[1])) out.add(s[1]);
  return out;
}
const entersTapped = (c) => /enters (the battlefield )?tapped/i.test(c.text || "") && !/unless|you may pay|if you control/i.test(c.text || "");
function manaAvail(gv) { // rough count of mana from untapped lands and artifacts
  let n = 0;
  for (const c of myBf(gv)) { if (c.tapped || !/\{T\}: Add/i.test(c.text || "")) continue; if (!isLand(c) && !(c.types || []).includes("Artifact")) continue; const m = /\{T\}: Add ((?:\{[^}]+\})+)/i.exec(c.text); n += m ? (m[1].match(/\{/g) || []).length : 1; }
  return n;
}

// ---------- engine server (one JVM container, many games via start/end) ----------
let SERIAL = 0;
function server() {
  const checks = `${MTG}/engine/checks`;
  const jar = "/build/forge-harness/target/forge-harness-jar-with-dependencies.jar";
  const sh = `mkdir -p /tmp/c && javac -nowarn -encoding UTF-8 -proc:none -d /tmp/c -cp ${jar} /checks/HeadlessGameServer.java && cd /build && exec java -Xmx3g -cp /tmp/c:${jar} forge.harness.host.HeadlessGameServer forge/forge-gui/`;
  const name = `audit-p2-${process.pid}-${++SERIAL}`;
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

class Stop extends Error {}
// Seeded shuffle of deck POSITIONS (0..n-1). Both lists use the same text order, so the same seed gives the same permutation of positions;
// a swapped card just takes the same position. This is what pairs the two lists (the engine's own shuffle sorts by card name, so it cannot).
function permutation(seed, n) {
  let a = (seed * 2654435761 + 97) >>> 0;
  const rnd = () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const p = Array.from({ length: n }, (_, i) => i);
  for (let i = n - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [p[i], p[j]] = [p[j], p[i]]; }
  return p;
}
// Play one game. Returns the result record. Throws on infrastructure failure (caller restarts the server).
async function playGame(s, deck, seed, deadline) {
  const rec = { seed, label: LABEL, turnKykar: null, tokens: {}, dmg: {}, oppDeadTurn: null, spells6: null, lands6: null, turnsPlayed: 0, onPlay: null, prompts: 0, mulls: 0, error: null, timedOut: false };
  const h = await s.ask(`start ${JSON.stringify({ gameId: `p2-${LABEL}-${seed}`, variant: "Commander", startingLife: 40, seed, players: [{ name: "Kykar", deck: deck.deck, commanderNames: deck.commanderNames }, { name: "AI", ...OPPDECK, ai: true, bot: true }] })}`);
  if (h.status !== "ok") throw new Error(`start: ${String(h.value).slice(0, 300)}`);
  const view = async () => { for (let k = 0; k < 40; k++) { const v = await s.ask("snapshot 0"); if (v.status === "ok" && v.value) return JSON.parse(v.value); if (v.status !== "ok" && /dead|killed|exited/.test(v.value)) throw new Error(v.value); await sleep(25); } throw new Error("no snapshot"); };
  let lastId = null;
  const next = async () => { for (;;) { if (Date.now() > deadline) throw new Stop("timeout"); const p = await s.ask("prompt"); if (p.status !== "ok") throw new Error(`prompt: ${p.value}`); if (p.value) { const q = JSON.parse(p.value); if (q.promptId !== lastId) { lastId = q.promptId; return q; } } const e = await s.ask("error"); if (e.value) throw new Error(`engine error: ${String(e.value).split("\n").slice(0, 4).join(" | ")}`); if ((await s.ask("over")).value === "true") return null; await sleep(10); } };
  const submit = async (type, output) => { const r = await s.ask(`submit ${JSON.stringify({ type, output })}`); if (r.status !== "ok") throw new Error(`submit refused (${type}): ${String(r.value).slice(0, 300)}`); };

  // per-game tracking
  let ourIdx = 0, lastTurn = null, final = {}, cur = null, kykarSeen = false, casts = {}, tried = {}, lastGv = null, stopNow = false;
  const stats = (gv) => { const bf = myBf(gv); return { tokens: bf.filter((c) => c.identity?.isToken).length, creatures: bf.filter(isCre).length, lands: bf.filter(isLand).length, oppLife: lifeOf(gv, OPP) }; };
  const track = (gv) => {
    lastGv = gv;
    if (rec.onPlay == null && gv.activePlayerId) rec.onPlay = gv.activePlayerId === SLOT;
    if (gv.turn !== lastTurn) { lastTurn = gv.turn; if (gv.activePlayerId === SLOT) ourIdx++; }
    const st = stats(gv); st.turn = ourIdx;
    if (gv.activePlayerId === SLOT && ourIdx > 0) cur = st;
    else if (ourIdx > 0 && !final[ourIdx] && cur) final[ourIdx] = { ...st }; // first look after our turn ended
    if (ourIdx === 1 && gv.step === "main1" && !rec.hand1) rec.hand1 = zoneCards(gv, "hand", SLOT).map(nm).sort(); // opening hand (+ first draw if on the draw), to check the paired shuffle
    if (ourIdx === 2 && gv.step === "main1" && !rec.hand2 && rec.hand1) rec.hand2 = zoneCards(gv, "hand", SLOT).map(nm).filter((n) => !rec.hand1.includes(n));
    if (!kykarSeen && ourIdx > 0 && myBf(gv).some((c) => nm(c) === KYKAR)) { kykarSeen = true; rec.turnKykar = ourIdx; }
    if (rec.oppDeadTurn == null && ourIdx > 0 && st.oppLife != null && st.oppLife <= 0) rec.oppDeadTurn = ourIdx;
    if (ourIdx >= TURNS && gv.activePlayerId !== SLOT && final[TURNS]) stopNow = true;
  };
  const worth = (c, gv) => { // keep-value of a hand card (higher = keep); used for put-back/discard
    if (isLand(c)) { const lands = zoneCards(gv, "hand", SLOT).filter(isLand).length + myBf(gv).filter(isLand).length; return lands <= 4 ? 700 : 100; }
    const n = front(nm(c)); return HOLD.has(n) ? 150 : 1000 - rank(n);
  };
  const cardById = (gv, id) => (gv.zones || []).flatMap((z) => z.cards || []).find((c) => c.id === id);
  const nameOfCand = (gv, c) => c.name || c.identity?.name || nm(cardById(gv, c.id) || {}) || "";

  // choose what to do at a priority stop in our main phase (stack empty). Returns an action or null (= pass).
  const pickAction = (gv, acts) => {
    const hand = zoneCards(gv, "hand", SLOT);
    const find = (label) => { const l = label.replace(/^(Cast|Play) /i, ""); return Object.keys(KNOWN).sort((a, b) => b.length - a.length).find((k) => l.startsWith(k)) || l; };
    const turnKey = (n) => `${ourIdx}|${n}`;
    // 1) land drop
    const me = (gv.players || []).find((x) => x.id === SLOT) || {};
    if ((me.landsPlayedThisTurn || 0) < (me.maxLandPlays || me.maxLandPlaysPerTurn || 1)) {
      const lands = acts.filter((a) => /^Play /i.test(a.label || ""));
      if (lands.length) {
        const have = new Set(); for (const c of myBf(gv)) produces(c).forEach((x) => have.add(x));
        const castable = acts.some((a) => a.type === "cast" && !/^Play /i.test(a.label || "") && !HOLD.has(find(a.label)));
        let best = null;
        for (const a of lands) {
          const nmx = (a.label || "").replace(/^Play /i, ""); const c = hand.find((h) => isLand(h) && nmx.startsWith(front(nm(h)))) || null;
          let sc;
          if (!c) sc = -50; // modal back face (Soporific Springs): only if no real land is available
          else { const pr = produces(c); sc = 10 * [...pr].filter((x) => !have.has(x)).length + pr.size; if (!pr.size) sc -= 2; const tp = entersTapped(c); sc += castable ? (tp ? -3 : 3) : (tp ? 3 : -1); }
          if (!best || sc > best.sc) best = { a, sc };
        }
        if (best && !tried[turnKey("land")]) { tried[turnKey("land")] = 1; return best.a; }
      }
    }
    // 2) best castable spell
    const creatures = myBf(gv).filter(isCre).length;
    const kykarOut = myBf(gv).some((c) => nm(c) === KYKAR);
    let best = null;
    for (const a of acts) {
      if (a.type !== "cast" || /^Play /i.test(a.label || "")) continue;
      if (NOCAST) continue;
      const n = find(a.label || ""); if (HOLD.has(n)) continue;
      if (n === "Approach of the Second Sun" && manaAvail(gv) < 14) continue; // two casts needed
      if (n === "Crackle with Power" && creatures < 5) continue;
      if ((tried[turnKey(n)] || 0) >= 2) continue;
      const r = rank(n); if (!best || r < best.r) best = { a, n, r };
    }
    if (best) { tried[turnKey(best.n)] = (tried[turnKey(best.n)] || 0) + 1; if (best.n === "Crackle with Power") crackle = true; casts[ourIdx] = (casts[ourIdx] || 0) + 1; log(`  T${ourIdx} cast ${best.n}`); return best.a; }
    return null;
  };
  const KNOWN = Object.fromEntries(deck.names.map((n) => [front(n), 1]));
  let crackle = false;

  // mulligan to a 5-7 card hand with 2-5 lands (at most 2 mulligans), then keep
  const handLands = (gv) => zoneCards(gv, "hand", SLOT).filter(isLand).length;
  // Replace the engine-shuffled library by our own seeded order (see permutation()). Engine card ids of our 99 non-commander cards are 1..99.
  let setupDone = false, fixId = 0;
  const pool = (() => { const l = [...deck.deck.map((c) => c.name)]; const i = l.indexOf(deck.commanderNames[0]); if (i >= 0) l.splice(i, 1); return l; })();
  const fix = async (ops) => {
    fixId++; await s.ask(`submit ${JSON.stringify({ kind: "apply_state", fixId, ops })}`);
    for (let t = 0; t < 600; t++) { const g = await view(); if (g?.stateFix?.fixId === fixId) { if (!g.stateFix.applied) throw new Error("apply_state refused: " + JSON.stringify(g.stateFix).slice(0, 200)); return g; } await sleep(40); }
    throw new Error("apply_state timeout");
  };
  const zcount = (g, zone, o) => ((g.zones || []).find((z) => z.zone === zone && z.ownerId === o) || {}).count;
  const stackDeck = async (gv0) => {
    if (pool.length !== 99) throw new Error("pool size " + pool.length);
    const ord = permutation(rec.seed, 99), onPlay = gv0.turn === 1;
    const oppBefore = [zcount(gv0, "hand", OPP), zcount(gv0, "library", OPP)];
    // A: exile our 99 engine-shuffled cards, create the 99 cards in hand (visible types), then B: arrange
    const gA = await fix([...Array.from({ length: 99 }, (_, i) => ({ op: "move", card: "engine-card-" + (i + 1), zone: "exile" })), ...pool.map((n) => ({ op: "createCard", name: n, zone: "hand", player: SLOT }))]);
    const made = zoneCards(gA, "hand", SLOT);
    if (made.length !== 99 || zcount(gA, "library", SLOT) !== 0 || zcount(gA, "hand", OPP) !== oppBefore[0] || zcount(gA, "library", OPP) !== oppBefore[1]) throw new Error(`stackDeck sanity: hand ${made.length} lib ${zcount(gA, "library", SLOT)}`);
    const byKey = new Map(); for (const c of made) { const k = front(nm(c)); if (!byKey.has(k)) byKey.set(k, []); byKey.get(k).push(c); }
    const slot = pool.map((n) => { const a = byKey.get(front(n)); if (!a || !a.length) throw new Error("no created card for " + n); return a.shift(); }); // slot[i] = card at deck position i
    let k = 0, handPos;
    for (; k < 3; k++) { handPos = ord.slice(7 * k, 7 * k + 7); const L = handPos.filter((i) => isLand(slot[i])).length; if ((L >= 2 && L <= 5) || k === 2) break; }
    if (!onPlay) handPos = [...handPos, ord[7 * k + 7]]; // on the draw we already drew for the turn
    const hs = new Set(handPos), lib = ord.filter((i) => !hs.has(i));
    const gB = await fix(lib.slice().reverse().map((i) => ({ op: "move", card: slot[i].id, zone: "library" }))); // last first => lib[0] ends on top
    if (zcount(gB, "library", SLOT) !== lib.length || zcount(gB, "hand", SLOT) !== handPos.length) throw new Error("stackDeck result: hand " + zcount(gB, "hand", SLOT));
    rec.freeMulls = k; rec.hand1 = handPos.map((i) => pool[i]).sort(); rec.libTop = lib.slice(0, 6).map((i) => pool[i]);
  };
  let n = 0, lastPay = null, payCount = 0;
  for (;;) {
    if (++n > 6000) throw new Error("prompt budget exceeded");
    const q = await next(); if (!q) break;
    rec.prompts++;
    const input = q.input || {}, type = input.type;
    let gv;
    try {
      if (type === "chooseAction") {
        gv = await view(); track(gv);
        if (stopNow) break;
        if (!setupDone && ourIdx === 1 && gv.step === "main1" && gv.activePlayerId === SLOT && q.decidingPlayerId === SLOT && !(gv.stack || []).length) {
          await stackDeck(gv); setupDone = true; lastId = null; continue; // re-read the same prompt with the new hand/actions
        }
        if (q.decidingPlayerId === SLOT && gv.activePlayerId === SLOT && /^main/.test(gv.step) && !(gv.stack || []).length) {
          const a = pickAction(gv, input.actions || []);
          if (VERBOSE) log(`T${ourIdx} ${gv.step} hand[${zoneCards(gv, "hand", SLOT).map(nm).join(", ")}] bf[${myBf(gv).map((c) => nm(c) + (c.tapped ? "*" : "")).join(", ")}] acts[${(input.actions || []).map((x) => x.type + ":" + x.label).join(" | ").slice(0, 700)}] -> ${a ? a.label : "pass"}`);
          if (a) { await submit(type, { type: "act", actionId: a.id }); continue; }
        }
        await submit(type, { type: "pass" }); continue;
      }
      if (type === "payManaCost") { // listed as castable but not payable (e.g. colour missing): cancel instead of looping forever
        payCount = input.cardId === lastPay ? payCount + 1 : 1; lastPay = input.cardId;
        if ((!input.canConfirmFromPool && !(input.actions || []).length) || payCount > 50) { tried[`${ourIdx}|${front(input.cardName || "")}`] = 9; casts[ourIdx] = Math.max(0, (casts[ourIdx] || 0) - 1); rec.cancelledCasts = (rec.cancelledCasts || 0) + 1; await submit(type, { type: "cancel" }); continue; }
        await submit(type, { type: "pay", auto: !input.canConfirmFromPool }); continue;
      }
      if (type === "chooseAttackers") { gv = await view(); track(gv); await submit(type, { type: "declareAttackers", assignments: (input.attackers || []).filter((a) => (a.validTargetIds || []).length).map((a) => ({ attackerId: a.attackerId, targetId: (a.validTargetIds || []).includes(OPP) ? OPP : a.validTargetIds[0] })) }); continue; }
      if (type === "chooseBlockers") { await submit(type, { type: "declareBlockers", assignments: [] }); continue; }
      if (type === "mulligan") {
        await submit(type, { type: "mulliganDecision", keep: true }); continue; // the real hand is chosen in stackDeck
      }
      if (type === "mulliganPutBack") {
        gv = await view(); const hand = zoneCards(gv, "hand", SLOT).filter((c) => (input.handCardIds || []).includes(c.id)).sort((a, b) => worth(a, gv) - worth(b, gv));
        await submit(type, { type: "mulliganPutBackDecision", cardIds: hand.slice(0, input.count).map((c) => c.id) }); continue;
      }
      if (type === "chooseCards") {
        gv = await view(); const cards = input.cards || []; const min = input.min || 0, max = input.max != null ? input.max : min;
        const inHand = cards.length && cards.every((c) => { const k = cardById(gv, c.id); return k && k.ownerId === SLOT && zoneCards(gv, "hand", SLOT).some((h) => h.id === c.id); });
        let pick;
        if (inHand) pick = cards.map((c) => ({ c, w: worth(cardById(gv, c.id), gv) })).sort((a, b) => a.w - b.w).slice(0, Math.max(min, 0)).map((x) => x.c); // discard / put back the worst
        else { // search: best by tutor targets, then engine order, lands last
          const sc = (c) => { const x = front(nameOfCand(gv, c)); let i = TUTOR_TARGETS.indexOf(x); if (i >= 0) return i; i = ENGINES.indexOf(x); if (i >= 0) return 10 + i; i = ROCKS.indexOf(x); if (i >= 0) return 30 + i; return x === KYKAR ? 5 : 100; };
          pick = [...cards].sort((a, b) => sc(a) - sc(b)).slice(0, Math.max(min, Math.min(max, 1)));
        }
        log(`  chooseCards min${min} max${max} ${inHand ? "hand" : "search"} -> ${pick.map((c) => nameOfCand(gv, c)).join("/")}`);
        await submit(type, { type: "chooseCardsDecision", chosenCardIds: pick.map((c) => c.id) }); continue;
      }
      if (type === "chooseNumber") { const v = crackle && input.max != null ? input.max : input.min; log(`  chooseNumber ${input.min}..${input.max} -> ${v}`); await submit(type, { type: "numberDecision", chosenNumber: v }); crackle = false; continue; }
      if (type === "chooseFromSelection") { const opts = input.options || []; const i = opts.findIndex((o) => /Wizard/i.test(o.label || o.text || JSON.stringify(o))); await submit(type, { type: "selectionDecision", chosenIndices: [i >= 0 ? i : 0] }); continue; }
      if (type === "chooseBoardTargets") {
        gv = await view(); const cands = input.candidates || [];
        if ((input.chosenTargets || 0) >= Math.max(input.minTargets || 0, 1)) { await submit(type, { type: "boardTargets", chosen: [] }); continue; }
        const c = cands.find((x) => x.id === OPP) || cands.find((x) => { const k = cardById(gv, x.id); return k && k.controllerId === OPP; }) || cands[0];
        await submit(type, { type: "boardTargets", chosen: c ? [{ kind: c.kind, id: c.id }] : [] }); continue;
      }
      if (type === "diceRolled") { await submit(type, { type: "diceRolledAcknowledged" }); continue; }
      if (type === "reorder") { await submit(type, { type: "reorderDecision", orderedIds: (input.items || []).map((x) => x.id) }); continue; }
      if (type === "revealCards") { await submit(type, { type: "revealCardsAcknowledged" }); continue; }
      if (type === "chooseBoolean") { await submit(type, { type: "decision", value: true }); continue; }
      if (type === "scry") { await submit(type, { type: "scryDecision", zoneCardIds: (input.zones || []).map((_, k) => (k === Math.max(0, input.zones.indexOf("libraryTop")) ? (input.cards || []).map((c) => c.id) : [])) }); continue; }
      throw new Error(`unhandled prompt ${type}: ${JSON.stringify(input).slice(0, 300)}`);
    } catch (e) { if (e instanceof Stop) throw e; throw e; }
  }
  // results
  try { track(await view()); } catch { if (lastGv) track(lastGv); } // final look (game may have ended mid-turn)
  rec.turnsPlayed = ourIdx;
  if (lastGv) { rec.endLife = lifeOf(lastGv, SLOT); rec.endOppLife = lifeOf(lastGv, OPP); rec.gameOver = lastGv.gameOver ? JSON.stringify(lastGv.gameOver).slice(0, 200) : null; rec.endTurn = lastGv.turn; }
  let carry = null;
  for (let t = 1; t <= TURNS; t++) { const f = final[t] || (t === ourIdx ? cur : null) || carry; if (f) carry = f; if (t >= 4 && f) rec.tokens[t] = f.tokens; if (t >= 5 && f && f.oppLife != null) rec.dmg[t] = 40 - f.oppLife; if (t === 6 && f) rec.lands6 = f.lands; }
  rec.spells6 = Object.entries(casts).filter(([t]) => +t <= 6).reduce((a, [, v]) => a + v, 0);
  return rec;
}

async function verifyDeck(s, deck) { // every deck name must resolve to itself (Forge fuzzy-matches typos)
  const h = await s.ask(`start ${JSON.stringify({ gameId: "p2-verify", variant: "Commander", startingLife: 40, seed: 1, players: [{ name: "Kykar", deck: deck.deck, commanderNames: deck.commanderNames }, { name: "AI", ...OPPDECK, ai: true, bot: true }] })}`);
  if (h.status !== "ok") throw new Error(String(h.value).slice(0, 300));
  let lastId = null, gv;
  const view = async () => { for (let k = 0; k < 40; k++) { const v = await s.ask("snapshot 0"); if (v.status === "ok" && v.value) return JSON.parse(v.value); await sleep(50); } throw new Error("no snapshot"); };
  for (let i = 0; i < 400; i++) { // advance to our first main phase
    const p = await s.ask("prompt"); const q = p.value ? JSON.parse(p.value) : null;
    if (q && q.promptId !== lastId) { lastId = q.promptId; gv = await view(); const t = q.input?.type;
      if (t === "chooseAction" && q.decidingPlayerId === SLOT && gv.activePlayerId === SLOT && gv.step === "main1") break;
      const out = { chooseAction: { type: "pass" }, mulligan: { type: "mulliganDecision", keep: true }, diceRolled: { type: "diceRolledAcknowledged" }, chooseBoolean: { type: "decision", value: true } }[t];
      if (out) await s.ask(`submit ${JSON.stringify({ type: t, output: out })}`); }
    await sleep(20);
  }
  const ops = deck.names.map((n) => ({ op: "createCard", name: n, zone: "hand", player: SLOT }));
  await s.ask(`submit ${JSON.stringify({ kind: "apply_state", fixId: 1, ops })}`);
  for (let t = 0; t < 400; t++) { gv = await view(); if (gv?.stateFix?.fixId === 1) break; await sleep(50); }
  if (!gv?.stateFix?.applied) throw new Error("apply_state refused " + JSON.stringify(gv?.stateFix));
  const got = zoneCards(gv, "hand", SLOT).map(nm), bad = [];
  for (const n of deck.names) { const f = front(n); if (!got.some((g) => g === n || g === f || front(g) === f)) bad.push(n); }
  const cmd = zoneCards(gv, "command", SLOT).map(nm);
  const allowed = new Set(deck.names.flatMap((n) => [n, front(n)])); // names in hand that are not in the deck list (= fuzzy-match drift, or the 7 opening cards from the library, which are also deck cards)
  console.log(JSON.stringify({ requested: deck.names.length, created: got.length, command: cmd, mismatched: bad, notInDeck: got.filter((g) => !allowed.has(g)), mdfcNames: got.filter((g) => /\/\/|Stupor|Dollmaker|Wear/.test(g)) }));
  if (bad.length) console.log("MISMATCH. hand has: " + got.join(" | "));
  await s.ask("end");
}

if (require.main === module) (async () => {
  if (!IMAGE) { console.error("no harness image"); process.exit(1); }
  if (!DECKFILE) { console.error("--deck required"); process.exit(1); }
  const deck = deckOf(DECKFILE);
  if (flag("verify-deck")) { const s = server(); await s.ready; await verifyDeck(s, deck).catch((e) => console.log("verify error " + e.message)); await s.ask("quit"); setTimeout(() => { s.kill(); process.exit(0); }, 1500); return; }
  const [a, b] = String(arg("seeds", "1-3")).split("-").map(Number);
  const done = new Set();
  if (fs.existsSync(OUT)) for (const l of fs.readFileSync(OUT, "utf8").split(/\r?\n/)) { if (!l.trim()) continue; try { const r = JSON.parse(l); if (r.label === LABEL && !r.error) done.add(r.seed); } catch {} }
  const jobs = []; for (let sd = a; sd <= (b ?? a); sd++) if (!done.has(sd)) jobs.push(sd);
  console.error(`phase2 ${LABEL}: ${jobs.length} games, concurrency ${CONC}, ${TURNS} turns, image ${IMAGE}`);
  let idx = 0; const t00 = Date.now();
  const worker = async (w) => {
    let s = null; const fresh = async () => { if (s) s.kill(); s = server(); await Promise.race([s.ready, sleep(180000)]); };
    await fresh();
    for (;;) {
      const seed = jobs[idx++]; if (seed == null) break;
      const t0 = Date.now(); let rec;
      try { rec = await playGame(s, deck, seed, t0 + TIMEOUT_MS); await Promise.race([s.ask("end"), sleep(8000)]); }
      catch (e) { rec = { seed, label: LABEL, error: String(e.message || e).slice(0, 400), timedOut: /timeout/.test(String(e.message)) }; await fresh(); }
      rec.wallSeconds = Math.round((Date.now() - t0) / 100) / 10;
      fs.appendFileSync(OUT, JSON.stringify(rec) + "\n");
      console.error(`[w${w}] seed ${seed} ${rec.error ? "ERR " + rec.error : `kykarT=${rec.turnKykar} tokens=${JSON.stringify(rec.tokens)} dmg=${JSON.stringify(rec.dmg)} spells6=${rec.spells6}`} (${rec.wallSeconds}s, total ${((Date.now() - t00) / 1000) | 0}s)`);
    }
    if (s) { try { await s.ask("quit"); } catch {} setTimeout(() => s.kill(), 1000); }
  };
  await Promise.all(Array.from({ length: Math.min(CONC, jobs.length || 1) }, (_, w) => worker(w)));
  setTimeout(() => process.exit(0), 2000);
})();
module.exports = { server, deckOf, OPPDECK, zoneCards };
