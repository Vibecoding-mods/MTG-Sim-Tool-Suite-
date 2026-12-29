// Replay RECORDER (derived from phase3.js). Runs real Forge 4-player Commander pods, all seats AI, and writes a full structured
// record per game to replay/game_<seed>.json. Uses replay/RecServer.java (a copy of HeadlessGameServer + a live GameEvent-bus recorder)
// instead of the stock server, because the final snapshot's event log has no card names for draws, no casts, no attacks.
//   node record.js [--games 15] [--seed 400] [--timeout-min 20] [--concurrency 2] [--only 3,4]
const fs = require("fs"), readline = require("readline");
const { spawn, execFileSync } = require("child_process");
const HERE = __dirname.replace(/\\/g, "/");
const REPLAY = `${HERE}/replay`;
const MTG = process.env.MTG_TTS_DIR || "mtg-tts";
const arg = (n, d) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : d; };
const GAMES = +arg("games", 15), SEED0 = +arg("seed", 400), TIMEOUT_MS = +arg("timeout-min", 20) * 60000;
const CONC = Math.min(2, Math.max(1, +arg("concurrency", 2)));
const ONLY = arg("only", null) ? arg("only").split(",").map(Number) : null;
const newestImage = () => { const t = execFileSync("docker", ["image", "ls", "mtg-harness-test", "--format", "{{.Tag}}"], { encoding: "utf8" }).split(/\r?\n/).find((x) => /^eb-[0-9a-f]{12}$/.test(x)); return t ? `mtg-harness-test:${t}` : null; };
const IMAGE = arg("image", newestImage());

const KY = { file: `${HERE}/decks/kykar_flow_base_0929.json` };
const OPP = ["brc_urza_s_iron_alliance", "clb_party_time", "ltc_riders_of_rohan"].map((n) => ({ file: `${HERE}/decks/${n}.json` }));
for (const d of [KY, ...OPP]) Object.assign(d, JSON.parse(fs.readFileSync(d.file, "utf8")));
const PERMS = [[0, 1, 2], [1, 2, 0], [2, 0, 1], [0, 2, 1], [2, 1, 0], [1, 0, 2]];
// Game i: opponents in permutation i%6 fill the 3 non-Kykar seats in ascending order; Kykar sits in seat (i%4).
const kySeat = (i) => i % 4;
const decksFor = (i) => { const o = PERMS[i % 6].map((k) => OPP[k]); const out = []; let n = 0; for (let s = 0; s < 4; s++) out.push(s === kySeat(i) ? KY : o[n++]); return out; };
const deckOf = (p) => { const deck = []; for (const e of p.cards) for (let k = 0; k < (e.count || 1); k++) deck.push({ name: e.name, setCode: e.set || undefined, collectorNumber: e.cardNumber ? String(e.cardNumber) : undefined }); return { deck, commanderNames: p.commander ? [p.commander] : [] }; };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function server(name) {
  const checks = `${MTG}/engine/checks`;
  const jar = "/build/forge-harness/target/forge-harness-jar-with-dependencies.jar";
  const sh = `mkdir -p /tmp/c && javac -nowarn -encoding UTF-8 -proc:none -d /tmp/c -cp ${jar} /rec/RecServer.java && cd /build && exec java -Xmx3g -cp /tmp/c:${jar} forge.harness.host.RecServer forge/forge-gui/`;
  const p = spawn("docker", ["run", "-i", "--rm", "--name", name, "--cpus", "2", "-v", `${REPLAY}:/rec`, "--entrypoint", "sh", IMAGE, "-c", sh], { stdio: ["pipe", "pipe", "pipe"], env: { ...process.env, MSYS_NO_PATHCONV: "1" } });
  const lines = readline.createInterface({ input: p.stdout });
  const waiting = []; let exited = null, err = "";
  lines.on("line", (l) => { let v; try { v = JSON.parse(l); } catch { return; } const w = waiting.shift(); if (w) w(v); });
  p.stderr.on("data", (d) => { err = (err + d).slice(-3000); });
  p.on("exit", (c) => { exited = c; while (waiting.length) waiting.shift()({ status: "error", value: `server exited ${c}: ${err.slice(-500)}` }); });
  const ask = (line) => exited !== null ? Promise.resolve({ status: "error", value: `server exited ${exited}` }) : new Promise((resolve) => { waiting.push(resolve); p.stdin.write(`${line}\n`); });
  const kill = () => { try { execFileSync("docker", ["kill", name], { stdio: "ignore" }); } catch {} try { p.kill(); } catch {} };
  return { ask, ready: new Promise((r) => waiting.push(r)), kill, quit: () => { try { p.stdin.write("quit\n"); } catch {} setTimeout(kill, 1500); }, err: () => err, exited: () => exited };
}

// ---- post-processing: raw recorder output + final snapshot -> normalized game record ----
const classify = (e) => {
  if (e.type === "token_created") return "token";
  if (e.from === "Library" && e.to === "Hand") return e.draw ? "draw" : "tutor_to_hand";
  if (e.from === "Library" && e.to === "Battlefield") return "tutor_to_battlefield";
  if (e.from === "Library" && e.to === "Graveyard") return "mill";
  if (e.from === "Library" && e.to === "Exile") return "exile_from_library";
  if (e.from === "Hand" && e.to === "Graveyard") return "discard";
  if (e.how === "sacrificed") return "sacrifice";
  if (e.how === "destroyed") return "destroyed";
  if (e.from === "Battlefield" && e.to === "Graveyard") return "dies_or_to_graveyard";
  if (e.from === "Battlefield" && e.to === "Exile") return "exiled_from_battlefield";
  if (e.from === "Battlefield" && e.to === "Hand") return "bounce";
  if (e.from === "Hand" && e.to === "Battlefield") return "put_onto_battlefield_from_hand";
  if (e.from === "Graveyard" && e.to === "Battlefield") return "reanimate";
  if (e.from === "Graveyard" && e.to === "Hand") return "regrowth";
  if (e.to === "Command") return "to_command_zone";
  if (e.from === "Stack" && e.to === "Battlefield") return "spell_resolved_to_battlefield";
  if (e.from === "Stack" && e.to === "Graveyard") return "spell_resolved_to_graveyard";
  return "other_move";
};
function build(idx, seed, DECKS, raw, gv, rec) {
  const seatTurnOf = {}; // turn -> seat
  const turns = [];
  for (const e of raw.events) if (e.type === "turn_begin") { turns.push({ turn: e.turn, seat: e.player, seat_turn: e.seat_turn }); seatTurnOf[e.turn] = e.player; }
  const events = raw.events.map((e) => { const o = { ...e }; if (e.type === "zone_move" || e.type === "token_created") o.action = classify(e); return o; });
  // collapse consecutive same-turn same-name same-cause token_created into counts (kept as separate events too; a summary is added)
  const tokenSummary = [];
  for (const e of events) if (e.type === "token_created") { const last = tokenSummary[tokenSummary.length - 1]; if (last && last.turn === e.turn && last.card === e.card && last.cause === e.cause && last.controller === e.controller && last.power === e.power) last.count++; else tokenSummary.push({ turn: e.turn, seat_turn: e.seat_turn, active: e.active, card: e.card, controller: e.controller, cause: e.cause || null, power: e.power ?? null, toughness: e.toughness ?? null, count: 1 }); }
  const seats = DECKS.map((d, s) => {
    const draws = events.filter((e) => e.action === "draw" && e.owner === s).map((e, n) => ({ n: n + 1, card: e.card, card_id: e.card_id, turn: e.turn, seat_turn: e.seat_turn, active: e.active, phase: e.phase, cause: e.cause || null, kind: e.cause ? "effect" : "draw_step" }));
    const op = raw.opening[String(s)] || {};
    return { seat: s, deck_id: d.id, deck_label: d.label, commander: d.commander, is_kykar: d === KY, opening_hand: op.hand || null, opening_hand_size: op.hand_size ?? null, opening_library_size: op.library_size ?? null, mulligan_events: raw.mulligan_events[s], draws };
  });
  // winner
  let winSeat = null; const wn = raw.winner_name;
  if (wn && /^S\d$/.test(wn)) winSeat = +wn[1]; else if (gv) { const w = gv.winnerId; const m = /(\d+)\s*$/.exec(String(Array.isArray(w) ? w[0] : w)); if (m) winSeat = +m[1]; }
  const eliminated = [];
  const lastState = {};
  for (const ts of raw.turn_states) for (const p of ts.players) { if (p.lost && !(p.seat in lastState)) { lastState[p.seat] = ts.turn; eliminated.push({ seat: p.seat, turn: ts.turn, seat_turn: ts.seat_turn }); } }
  const typeCounts = {}; for (const e of events) typeCounts[e.type] = (typeCounts[e.type] || 0) + 1;
  return {
    schema: "replay/1", game: idx, seed, image: IMAGE, recorded_at: new Date().toISOString(), wall_seconds: rec.wallSeconds,
    kykar_seat: DECKS.indexOf(KY), seat_decks: DECKS.map((d) => d.id),
    first_player_seat: turns.length ? turns[0].seat : null,
    winner: winSeat == null ? null : { seat: winSeat, deck_id: DECKS[winSeat].id, is_kykar: DECKS[winSeat] === KY },
    final_turn: raw.last_turn > 0 ? raw.last_turn : (turns.length ? turns[turns.length - 1].turn : null), last_turn_begun: turns.length ? turns[turns.length - 1].turn : null,
    outcome_strings: raw.outcome, eliminated, seats, turns, token_summary: tokenSummary, events, turn_states: raw.turn_states,
    event_type_counts: typeCounts, recorder_errors: raw.errors, non_play_events_before_turn1: raw.non_play_events_before_turn1,
  };
}

async function playGame(idx) {
  const DECKS = decksFor(idx);
  const seed = SEED0 + idx, name = `rec-${process.pid}-${idx}`;
  const rec = { game: idx, seed, image: IMAGE, seat_decks: DECKS.map((d) => d.id), kykar_seat: DECKS.indexOf(KY), startedAt: new Date().toISOString(), wallSeconds: null, winner: null, errors: [], timedOut: false, crashed: false, ok: false };
  const t0 = Date.now(); const s = server(name); let finished = false;
  const timer = setTimeout(() => { if (!finished) { rec.timedOut = true; rec.errors.push(`timeout after ${TIMEOUT_MS / 60000} min`); s.kill(); } }, TIMEOUT_MS);
  try {
    await s.ready;
    const players = DECKS.map((d, k) => ({ name: `S${k}`, ...deckOf(d), ai: true, bot: true }));
    const h = await s.ask(`start ${JSON.stringify({ gameId: `rec-${idx}`, variant: "Commander", startingLife: 40, seed, players })}`);
    if (h.status !== "ok") throw new Error(`start failed: ${String(h.value).slice(0, 400)}`);
    // the whole game runs inside the first snapshot call (it blocks until game over)
    const v = await s.ask("snapshot 0");
    let gv = null; if (v.status === "ok" && v.value) { try { gv = JSON.parse(v.value); } catch {} }
    // guard: the first snapshot occasionally returns before the game thread has started (game 409 in the first run): wait for game over
    for (let tries = 0; tries < 400 && !(gv && gv.gameOver) && !rec.timedOut; tries++) {
      const ov = await s.ask("over"); if (ov.status === "ok" && ov.value === "true") { const v2 = await s.ask("snapshot 0"); try { gv = JSON.parse(v2.value); } catch {} break; }
      await sleep(1500);
    }
    const er = await s.ask("error"); if (er.status === "ok" && er.value) rec.errors.push(String(er.value).split("\n").slice(0, 4).join(" | ").slice(0, 500));
    const dumpPath = `${REPLAY}/tmp_raw_${seed}.json`;
    const d = await s.ask(`recdump /rec/tmp_raw_${seed}.json`);
    if (d.status !== "ok") throw new Error(`recdump failed: ${String(d.value).slice(0, 300)}`);
    const raw = JSON.parse(fs.readFileSync(dumpPath, "utf8"));
    rec.wallSeconds = Math.round((Date.now() - t0) / 100) / 10;
    if (gv) fs.writeFileSync(`${REPLAY}/game_${seed}.rawlog.json`, JSON.stringify({ seed, note: "final snapshot (viewer seat 0) events ring + players; as returned by the engine", turn: gv.turn, winnerId: gv.winnerId, gameOver: gv.gameOver, players: (gv.players || []).map((p) => ({ id: p.id, status: p.status, life: p.life })), events: gv.events }));
    fs.writeFileSync(`${REPLAY}/game_${seed}.forgelog.txt`, (raw.forge_log || []).join("\n"));
    const game = build(idx, seed, DECKS, raw, gv, rec);
    fs.writeFileSync(`${REPLAY}/game_${seed}.json`, JSON.stringify(game));
    fs.unlinkSync(dumpPath);
    rec.winner = game.winner; rec.final_turn = game.final_turn; rec.events = game.events.length; rec.ok = true;
  } catch (e) { rec.errors.push(String(e.message || e).slice(0, 500)); if (/server exited/.test(String(e.message))) rec.crashed = true; }
  finished = true; clearTimeout(timer);
  rec.wallSeconds = rec.wallSeconds ?? Math.round((Date.now() - t0) / 100) / 10;
  s.quit();
  fs.appendFileSync(`${REPLAY}/record_results.jsonl`, JSON.stringify(rec) + "\n");
  console.log(JSON.stringify(rec));
  return rec;
}

(async () => {
  if (!IMAGE) { console.error("no harness image"); process.exit(1); }
  const list = ONLY || Array.from({ length: GAMES }, (_, i) => i);
  console.error(`record: games ${list.join(",")}, concurrency ${CONC}, image ${IMAGE}`);
  let next = 0;
  const worker = async () => { while (next < list.length) { const i = list[next++]; await playGame(i); } };
  await Promise.all(Array.from({ length: Math.min(CONC, list.length) }, worker));
  setTimeout(() => process.exit(0), 1500);
})();
