// Picks 5 random events per game (seeded), prints them next to the matching raw evidence, and writes INDEX.json.
//   node verify.js [seeds...]   (default: all game_*.json here)
const fs = require("fs");
const D = __dirname.replace(/\\/g, "/");
const seeds = fs.readdirSync(D).filter((f) => /^game_\d+\.json$/.test(f)).map((f) => +f.match(/\d+/)[0]).sort((a, b) => a - b);
const want = process.argv.slice(2).map(Number);
let rng = 12345; const rnd = () => (rng = (rng * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;
const index = [];
for (const seed of seeds) {
  const g = JSON.parse(fs.readFileSync(`${D}/game_${seed}.json`, "utf8"));
  index.push({ seed, game: g.game, file: `game_${seed}.json`, kykar_seat: g.kykar_seat, seat_decks: g.seat_decks, first_player_seat: g.first_player_seat, winner_seat: g.winner?.seat ?? null, winner_deck: g.winner?.deck_id ?? null, kykar_won: !!g.winner?.is_kykar, final_turn: g.final_turn, events: g.events.length, wall_seconds: g.wall_seconds });
  if (want.length && !want.includes(seed)) continue;
  const raw = JSON.parse(fs.readFileSync(`${D}/game_${seed}.rawlog.json`, "utf8"));
  const log = fs.readFileSync(`${D}/game_${seed}.forgelog.txt`, "utf8").split("\n");
  const cand = g.events.filter((e) => !["turn_begin", "shuffle", "attackers"].includes(e.type) || (e.type === "attackers" && e.declared.length));
  console.log(`\n=== seed ${seed}: winner seat ${g.winner?.seat}, ${g.events.length} events, raw ring ${raw.events.length}`);
  for (let k = 0; k < 5; k++) {
    const e = cand[Math.floor(rnd() * cand.length)];
    let ev = "", chk = "";
    const logHit = (re) => log.filter((l) => re.test(l)).slice(0, 2).map((l) => l.slice(0, 150)).join(" || ") || "NO MATCH";
    if (e.type === "zone_move" || e.type === "token_created") {
      const r = !e.card_engine_id ? null : raw.events.find((x) => x.cardId === e.card_engine_id && x.from === e.from && x.to === e.to);
      ev = `${e.type} ${e.card} ${e.from}->${e.to} owner S${e.owner} cause=${e.cause || "-"} action=${e.action}`;
      chk = `rawlog(by id, ${r ? "found" : "id not in raw log (hidden-zone move or token already gone: no engine id)"}): ${r ? JSON.stringify(r).slice(0, 140) : ""} | forgelog: ${logHit(new RegExp(e.card.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")))}`;
    } else if (e.type === "life") {
      ev = `life S${e.seat} ${e.old}->${e.new}`; chk = `forgelog: ${logHit(new RegExp(`Life: S${e.seat} ${e.old} > ${e.new}`))}`;
    } else if (e.type === "damage_player") {
      ev = `damage_player ${e.source} -> S${e.target_seat} ${e.amount} combat=${e.combat}`;
      const r = raw.events.find((x) => x.kind === "damage" && x.targetPlayerId === `player-${e.target_seat}` && x.amount === e.amount);
      chk = `rawlog: ${r ? JSON.stringify(r).slice(0, 140) : "no same-amount/target damage in ring"}`;
    } else if (e.type === "land_played") {
      ev = `land_played S${e.seat} ${e.card}`; chk = `forgelog: ${logHit(new RegExp(`S${e.seat}.*${e.card.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`))}`;
    } else if (e.type === "cast") {
      ev = `cast(${e.kind}) S${e.seat} ${e.card} targets=${JSON.stringify(e.target_cards)}${JSON.stringify(e.target_players)}`; chk = `forgelog: ${logHit(new RegExp(e.card.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")))}`;
    } else { ev = JSON.stringify(e).slice(0, 200); chk = "(structural)"; }
    console.log(`  [turn ${e.turn} i=${e.i}] ${ev}\n      -> ${chk}`);
  }
}
fs.writeFileSync(`${D}/INDEX.json`, JSON.stringify({ generated: new Date().toISOString(), games: index, kykar_wins: index.filter((x) => x.kykar_won).length, n: index.length }, null, 1));
