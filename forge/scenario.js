// Forge rules check: set up an exact board with apply_state, cast a scripted list of spells, report what the real engine did.
// Built from mtg-tts/tools\kykar-loop-bench.js (same HeadlessGameServer + apply_state ops).
//   node scenario.js <name|all> [--image mtg-harness-test:<tag>] [--verbose]
// A scenario: { bf: [names], hand: [names], gy: [names], top: [names on top of library], script: [ {cast:"Name", pick:{...}} ], maxPrompts, report(gv, slot) }
const fs = require("fs"), path = require("path"), readline = require("readline");
const { spawn, execFileSync } = require("child_process");
const MTG = process.env.MTG_TTS_DIR || "mtg-tts";
const arg = (n, d) => { const i = process.argv.indexOf(`--${n}`); return i > 0 ? process.argv[i + 1] : d; };
const VERBOSE = process.argv.includes("--verbose");
const newestImage = () => { try { const t = execFileSync("docker", ["image", "ls", "mtg-harness-test", "--format", "{{.Tag}}"], { encoding: "utf8" }).split(/\r?\n/).find((x) => /^eb-[0-9a-f]{12}$/.test(x)); return t ? `mtg-harness-test:${t}` : null; } catch { return null; } };
const IMAGE = arg("image", newestImage());
const SLOT = "player-0";

function deckOf(id) {
  const f1 = `${MTG}/decks/${id}.json`, f2 = `${MTG}/manabrew/public/preset_decks/${id}.json`;
  const p = JSON.parse(fs.readFileSync(fs.existsSync(f1) ? f1 : f2, "utf8"));
  const deck = [];
  for (const e of p.cards) for (let k = 0; k < (e.count || 1); k++) deck.push({ name: e.name, setCode: e.set || undefined, collectorNumber: e.cardNumber ? String(e.cardNumber) : undefined });
  return { deck, commanderNames: p.commander ? [p.commander] : [] };
}

function server() {
  const checks = `${MTG}/engine/checks`;
  const jar = "/build/forge-harness/target/forge-harness-jar-with-dependencies.jar";
  const sh = `mkdir -p /tmp/c && javac -nowarn -encoding UTF-8 -proc:none -d /tmp/c -cp ${jar} /checks/HeadlessGameServer.java && cd /build && exec java -Xmx3g -cp /tmp/c:${jar} forge.harness.host.HeadlessGameServer forge/forge-gui/`;
  const p = spawn("docker", ["run", "-i", "--rm", "--cpus", "2", "-v", `${checks}:/checks:ro`, "--entrypoint", "sh", IMAGE, "-c", sh], { stdio: ["pipe", "pipe", "pipe"], env: { ...process.env, MSYS_NO_PATHCONV: "1" } });
  const lines = readline.createInterface({ input: p.stdout });
  const waiting = [];
  lines.on("line", (l) => { let v; try { v = JSON.parse(l); } catch { return; } const w = waiting.shift(); if (w) w(v); });
  let err = ""; p.stderr.on("data", (d) => { err = (err + d).slice(-4000); });
  p.on("exit", (c) => { if (waiting.length) { console.error(`server exited ${c}: ${err}`); process.exit(1); } });
  const ask = (line) => new Promise((resolve) => { waiting.push(resolve); p.stdin.write(`${line}\n`); });
  return { ask, ready: new Promise((r) => waiting.push(r)), quit: () => { try { p.stdin.write("quit\n"); } catch {} setTimeout(() => p.kill(), 1500); } };
}

const cards = (gv, zone, owner) => ((gv.zones || []).filter((z) => z.zone === zone && (owner == null || z.ownerId === owner)).flatMap((z) => z.cards || []));
const nm = (c) => c.identity?.name;
const count = (gv, zone, name) => cards(gv, zone, SLOT).filter((c) => nm(c) === name).length;
const life = (gv) => (gv.players || []).map((p) => `${p.id || p.playerId}:${p.life}`).join(" ");

const SCENARIOS = {
  karlach_base: {
    bf: ["Karlach, Fury of Avernus", "Monastery Mentor", ...Array(8).fill("Island")], attack: true, noBreak: true, endAt: "end", maxPrompts: 80,
    report: (gv, d) => ({ myCombats: d.steps.filter((x) => x === "me:combatBegin").length }),
  },
  karlach_prodigy: {
    bf: ["Karlach, Fury of Avernus", "Harmonic Prodigy", ...Array(8).fill("Island")], hand: ["Arcane Adaptation"], chooseType: "Wizard",
    script: [{ cast: "Arcane Adaptation" }], attack: true, noBreak: true, endAt: "end", maxPrompts: 120,
    report: (gv, d) => ({ myCombats: d.steps.filter((x) => x === "me:combatBegin").length, expect_if_prodigy_doubles: 3 }),
  },
  karlach_prodigy_throne: {
    bf: ["Karlach, Fury of Avernus", "Harmonic Prodigy", ...Array(10).fill("Island")], hand: ["Arcane Adaptation", "Roaming Throne"], chooseType: "Wizard",
    script: [{ cast: "Arcane Adaptation" }, { cast: "Roaming Throne" }], attack: true, noBreak: true, endAt: "end", maxPrompts: 160,
    report: (gv, d) => ({ myCombats: d.steps.filter((x) => x === "me:combatBegin").length, expect_if_both_double: 4 }),
  },
  starfield_tremors_noprodigy: {
    bf: ["Starfield of Nyx", "Impact Tremors", "Greater Auramancy", "Propaganda", ...Array(4).fill("Island"), ...Array(4).fill("Plains")], hand: ["Arcane Adaptation", "Monastery Mentor"], chooseType: "Wizard",
    script: [{ cast: "Arcane Adaptation" }, { cast: "Monastery Mentor" }], maxPrompts: 120,
    report: (gv) => ({ oppLifeAfterMentor: (gv.players || []).find((x) => (x.id || x.playerId) === "player-1")?.life, note: "40 start; Tremors=2 per creature entering. Starfield animates Tremors (5 ench) and Adaptation makes it a Wizard, but no Prodigy here" }),
  },
  starfield_tremors_prodigy: {
    bf: ["Starfield of Nyx", "Impact Tremors", "Greater Auramancy", "Propaganda", "Harmonic Prodigy", ...Array(4).fill("Island"), ...Array(4).fill("Plains")], hand: ["Arcane Adaptation", "Monastery Mentor"], chooseType: "Wizard",
    script: [{ cast: "Arcane Adaptation" }, { cast: "Monastery Mentor" }], maxPrompts: 120,
    report: (gv) => ({ oppLifeAfterMentor: (gv.players || []).find((x) => (x.id || x.playerId) === "player-1")?.life, note: "Prodigy on bf adds creature entering too: Prodigy already entered before. Expect Tremors x2 per entering creature if animated Wizard Tremors is doubled" }),
  },
  probe_attack: {
    bf: ["Karlach, Fury of Avernus", "Monastery Mentor", "Island", "Island", "Island", "Island", "Island", "Island"],
    script: [], noBreak: true, endAt: "end", maxPrompts: 60,
    report: (gv, d) => ({ steps: d.steps }),
  },
  // Arcane Bombardment copies a random instant/sorcery from the graveyard; with only Approach there, the copy is cast from exile.
  bombard_approach: {
    bf: ["Arcane Bombardment", "Island", "Island", "Island", "Island", "Island", "Island", "Island", "Plains"],
    hand: ["Opt"], gy: ["Approach of the Second Sun"],
    script: [{ cast: "Opt" }], maxPrompts: 120,
    report: (gv, d) => ({ libraryChange_expect_minus1_if_no_approach_added: d.libDelta, approachInGraveyard: count(gv, "graveyard", "Approach of the Second Sun"), approachInExile: count(gv, "exile", "Approach of the Second Sun"), life: life(gv), over: gv.gameOver }),
  },
  // plain first Approach cast from hand: seventh from the top, +7 life
  approach_first: {
    bf: ["Island", "Island", "Island", "Island", "Island", "Island", "Island", "Plains"],
    hand: ["Approach of the Second Sun"], script: [{ cast: "Approach of the Second Sun" }], maxPrompts: 80,
    report: (gv, d) => ({ libraryChange: d.libDelta, life: life(gv) }),
  },
};

async function run(name) {
  const sc = SCENARIOS[name];
  const s = server(); await s.ready;
  const h = await s.ask(`start ${JSON.stringify({ gameId: "scn-" + name, variant: "Commander", startingLife: 40, seed: 11, players: [{ name: "Blue", ...deckOf("kykar_winds_fury") }, { name: "AI", ...deckOf("ai_passive_lands"), ai: true, bot: true }] })}`);
  if (h.status !== "ok") throw new Error(`start: ${h.value}`);
  const view = async (strict = true) => { for (let k = 0; k < (strict ? 20 : 1); k++) { const v = await s.ask("snapshot 0"); if (v.status === "ok" && v.value) return JSON.parse(v.value); await new Promise((r) => setTimeout(r, 50)); } if (strict) throw new Error("no snapshot"); return null; };
  let lastId = null;
  const next = async () => { for (;;) { const p = await s.ask("prompt"); if (p.value) { const q = JSON.parse(p.value); if (q.promptId !== lastId) { lastId = q.promptId; return q; } } const e = await s.ask("error"); if (e.value) throw new Error(`engine error: ${e.value.split("\n").slice(0, 6).join(" | ")}`); if ((await s.ask("over")).value === "true") return null; } };
  const submit = async (type, output) => { const r = await s.ask(`submit ${JSON.stringify({ type, output })}`); if (r.status !== "ok") throw new Error(`refused: ${r.value}`); };
  const BEFORE = {
    diceRolled: () => ({ type: "diceRolledAcknowledged" }), chooseBlockers: () => ({ type: "declareBlockers", assignments: [] }), chooseAttackers: () => ({ type: "declareAttackers", assignments: [] }),
    reorder: (i) => ({ type: "reorderDecision", orderedIds: i.items.map((x) => x.id) }), chooseNumber: (i) => ({ type: "numberDecision", chosenNumber: i.min }), revealCards: () => ({ type: "revealCardsAcknowledged" }),
    chooseBoolean: () => ({ type: "decision", value: true }), chooseCards: (i) => ({ type: "chooseCardsDecision", chosenCardIds: i.cards.slice(0, i.min).map((c) => c.id) }),
    mulligan: () => ({ type: "mulliganDecision", keep: true }), mulliganPutBack: (i) => ({ type: "mulliganPutBackDecision", cardIds: i.handCardIds.slice(0, i.count) }),
    scry: (i) => ({ type: "scryDecision", zoneCardIds: i.zones.map((_, k) => (k === Math.max(0, i.zones.indexOf("libraryTop")) ? i.cards.map((c) => c.id) : [])) }),
  };
  let p, gv;
  for (;;) { // play up to our own first main phase
    p = await next(); if (!p) throw new Error("game ended before setup");
    gv = await view(); const type = p.input?.type;
    if (type === "chooseAction" && p.decidingPlayerId === SLOT && gv.activePlayerId === SLOT && gv.step === "main1" && !(gv.stack || []).length) break;
    if (type === "chooseAction") { await submit(type, { type: "pass" }); continue; }
    if (BEFORE[type]) { await submit(type, BEFORE[type](p.input)); continue; }
    throw new Error(`before setup: ${type}`);
  }
  const hand0 = cards(gv, "hand", SLOT);
  const ops = [
    ...(sc.bf || []).map((n) => ({ op: "createCard", name: n, zone: "battlefield", player: SLOT })),
    ...(sc.hand || []).map((n) => ({ op: "createCard", name: n, zone: "hand", player: SLOT })),
    ...(sc.gy || []).map((n) => ({ op: "createCard", name: n, zone: "graveyard", player: SLOT })),
    ...hand0.map((c) => ({ op: "move", card: c.id, zone: "library", position: "bottom" })),
  ];
  await s.ask(`submit ${JSON.stringify({ kind: "apply_state", fixId: 1, ops })}`);
  for (let t = 0; t < 600; t++) { gv = await view(false); if (gv?.stateFix?.fixId === 1) break; await new Promise((r) => setTimeout(r, 50)); }
  if (!gv?.stateFix?.applied) throw new Error(`setup refused: ${JSON.stringify(gv?.stateFix)}`);
  const libCount = (g) => ((g.zones || []).find((z) => z.zone === "library" && z.ownerId === SLOT) || {}).count;
  const base = { lib: libCount(gv), life: (gv.players || []).find((x) => (x.id || x.playerId) === SLOT)?.life };
  const script = [...(sc.script || [])]; let n = 0; const seen = {}; const steps = [];
  for (;;) {
    if (++n > (sc.maxPrompts || 100)) break;
    p = await next(); if (!p) break;
    gv = await view(); const input = p.input || {}; const type = input.type; seen[type] = (seen[type] || 0) + 1;
    { const tag = `${gv.activePlayerId === SLOT ? "me" : "opp"}:${gv.step}`; if (steps[steps.length - 1] !== tag) steps.push(tag); }
    if (VERBOSE && (type === "chooseAttackers" || type === "chooseBlockers")) console.error(JSON.stringify(input).slice(0, 1500));
    if (sc.endAt === "end" && gv.activePlayerId !== SLOT && gv.step === "main1") break;
    if (VERBOSE) console.error(`[${n}] ${type} ${p.decidingPlayerId} step=${gv.step} stack=${(gv.stack || []).length} ${type === "chooseAction" ? (input.actions || []).slice(0, 6).map((a) => a.label).join(" | ").slice(0, 200) : ""}`);
    if (type === "chooseAction" && p.decidingPlayerId === SLOT) {
      const stack = gv.stack || [];
      if (!stack.length && gv.step === "main1" && gv.activePlayerId === SLOT && script.length) {
        const st = script[0]; const a = (input.actions || []).find((x) => x.type === "cast" && (x.label || "").includes(st.cast));
        if (a) { script.shift(); await submit(type, { type: "act", actionId: a.id }); continue; }
        throw new Error(`cannot cast ${st.cast}: ${(input.actions || []).map((x) => x.label).join(" | ").slice(0, 500)}`);
      }
      if (!stack.length && !script.length && !sc.noBreak) break; // script finished and stack empty
      await submit(type, { type: "pass" }); continue;
    }
    if (type === "chooseAction") { await submit(type, { type: "pass" }); continue; }
    if (type === "payManaCost") { await submit(type, { type: "pay", auto: !input.canConfirmFromPool }); continue; }
    if (type === "chooseFromSelection") { const opts = input.options || []; if (VERBOSE) console.error("OPTS " + JSON.stringify(opts).slice(0, 400) + " " + JSON.stringify(input.presentation || {}).slice(0, 200)); let i = sc.chooseType ? opts.findIndex((o) => new RegExp(sc.chooseType, "i").test(o.label || o.text || JSON.stringify(o))) : 0; await submit(type, { type: "selectionDecision", chosenIndices: [i >= 0 ? i : 0] }); continue; }
    if (type === "chooseBoardTargets") { const c = (input.candidates || [])[0]; await submit(type, { type: "boardTargets", chosen: c ? [{ kind: c.kind, id: c.id }] : [] }); continue; }
    if (type === "chooseAttackers" && sc.attack) { await submit(type, { type: "declareAttackers", assignments: (input.attackers || []).filter((a) => (a.validTargetIds || []).length).map((a) => ({ attackerId: a.attackerId, targetId: a.validTargetIds[0] })) }); continue; }
    if (BEFORE[type]) { await submit(type, BEFORE[type](input)); continue; }
    throw new Error(`unhandled ${type}`);
  }
  gv = await view(false) || gv;
  if (process.argv.includes("--dump")) console.error(JSON.stringify((gv.zones||[]).map((z)=>({zone:z.zone,owner:z.ownerId,n:z.cards?z.cards.length:null,count:z.count,keys:Object.keys(z)}))));
  const out = { scenario: name, prompts: n, promptTypes: seen, result: sc.report(gv, { libDelta: libCount(gv) - base.lib, base, steps }) };
  s.quit();
  return out;
}

(async () => {
  if (!IMAGE) { console.error("no harness image"); process.exit(1); }
  const which = process.argv[2] || "all";
  const names = which === "all" ? Object.keys(SCENARIOS) : [which];
  for (const n of names) { try { console.log(JSON.stringify(await run(n))); } catch (e) { console.log(JSON.stringify({ scenario: n, error: String(e.message || e).slice(0, 600) })); } }
  setTimeout(() => process.exit(0), 2000);
})();
