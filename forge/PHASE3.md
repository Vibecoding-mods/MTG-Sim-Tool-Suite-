# Phase 3: Forge pod calibration (2026-12-29)

## Result
**Kykar won 9 of 24 all-AI Forge pod games = 37.5% (Wilson 95% interval 21.2% to 57.3%).**
The Python sim says about 30% (TTS pod) and 48% (Top-100 pod). Both sit inside the Forge interval, so Forge neither confirms nor contradicts either number. 24 games cannot tell 30% from 48%.

| | Win rate |
|---|---|
| Forge, 24 games (this run) | 37.5% (21.2 to 57.3%) |
| Python sim, TTS pod | ~30% |
| Python sim, Top-100 pod | ~48% |

Winners across the 24 games: Kykar 9, Urza 5, Party Time 5, Rohan 5 (fair share would be 6 each).

## Method
- Engine: real Forge in the existing harness image `mtg-harness-test:eb-e25cb3695b3a`, driven by `forge/phase3.js` (a copy of `phase0.js`; phase0.js untouched). Four players, Commander rules, 40 life, **all four seats AI**. Containers `phase3-*`, 2 at once, `--cpus 2` each, 10 minute cap per game. Started only after no `kykar_bonus` Python process was left.
- Seeds 300-323 (game i uses seed 300+i). The engine does **not** reproduce games from the seed: game 1 was won by Party Time in an earlier try and by Kykar in the final run with the same seed. So seeds only label games.
- Kykar seat 0 plays `decks/kykar_flow_base_0929.json` (list with Caretaker's Talent). The three opponent decks are the only three precons available: `brc_urza_s_iron_alliance` (Urza), `clb_party_time` (Party), `ltc_riders_of_rohan` (Rohan). **Every game uses all three** (a 4-player pod needs exactly three opponents). Their seat order rotates through all 6 orderings (game i uses ordering i mod 6), so each opponent sits in each seat equally. Kykar is always seat 0; who goes first is up to the engine (not controlled).
- All metrics come from the final snapshot's event log. The engine runs the whole game inside the first snapshot call, so mid-game polling is impossible (the first attempt, which polled, only ever saw the final state; that data was discarded).
- Turn clock: the k-th "draw-step draw" (draw event with no causing card) is global turn k. Checked on an older snapshot: 42 such draws, game turn 42, owners cycle 0,1,2,3. "Kykar own turn" = number of Kykar's draw-step draws up to that event. Global turn counts every player's turn, so global turn / 4 is roughly rounds while all four players are alive.
- First cast = first event touching Kykar's card id that is not a move into the command zone. First damage = first damage event to an opponent whose source card belongs to Kykar's seat (any permanent, not only Kykar; tokens that left play before the end are still found through the event log's card ids). "Turns survived" = Kykar's own turns played; for games Kykar won it is simply how long the game lasted.
- Analysis: `forge/phase3_analyze.js` reads `forge/phase3_results.jsonl`.
- Files: `phase3_results.jsonl` (final 24 rows), `phase3_run1_final_snapshot_only.jsonl` / `phase3_run2_discard.jsonl` / `phase3_smoke*.jsonl` (discarded earlier attempts, kept for the record only).

## Per game (global end turn counts all players' turns)
| g | seed | opp seats 1/2/3 | winner | end turn (global) | Kykar own turns played | Kykar first cast (own turn) | Kykar seat first damage (own turn) | Kykar died (own turn) | wall s |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 300 | Urza/Party/Rohan | Urza | 50 | 9 | - | - | 9 | 138.7 |
| 1 | 301 | Party/Rohan/Urza | KYKAR | 39 | 11 | 4 | 5 | - | 208.1 |
| 2 | 302 | Rohan/Urza/Party | Rohan | 33 | 9 | 3 | 3 | 9 | 146.4 |
| 3 | 303 | Urza/Rohan/Party | Urza | 48 | 9 | 4 | - | 9 | 94.4 |
| 4 | 304 | Rohan/Party/Urza | Rohan | 30 | 7 | 7 | 6 | 7 | 79.9 |
| 5 | 305 | Party/Urza/Rohan | KYKAR | 36 | 10 | 5 | 6 | - | 84 |
| 6 | 306 | Urza/Party/Rohan | KYKAR | 42 | 13 | 8 | 8 | - | 118.3 |
| 7 | 307 | Party/Rohan/Urza | KYKAR | 50 | 14 | 6 | 6 | - | 594.5 |
| 8 | 308 | Rohan/Urza/Party | Urza | 40 | 11 | 3 | 6 | 11 | 360.8 |
| 9 | 309 | Urza/Rohan/Party | KYKAR | 60 | 16 | 15 | 4 | - | 188.3 |
| 10 | 310 | Rohan/Party/Urza | Urza | 45 | 8 | 3 | - | 8 | 137.2 |
| 11 | 311 | Party/Urza/Rohan | Party | 45 | 9 | 7 | - | 9 | 138.3 |
| 12 | 312 | Urza/Party/Rohan | KYKAR | 35 | 10 | 3 | 6 | - | 138.2 |
| 13 | 313 | Party/Rohan/Urza | Rohan | 47 | 7 | - | - | 7 | 145.4 |
| 14 | 314 | Rohan/Urza/Party | Rohan | 48 | 12 | 12 | - | 12 | 138.5 |
| 15 | 315 | Urza/Rohan/Party | KYKAR | 35 | 9 | 7 | 5 | - | 85.1 |
| 16 | 316 | Rohan/Party/Urza | Party | 42 | 9 | - | - | 9 | 202.7 |
| 17 | 317 | Party/Urza/Rohan | Party | 41 | 10 | 2 | 6 | 10 | 175.3 |
| 18 | 318 | Urza/Party/Rohan | KYKAR | 46 | 13 | 12 | 5 | - | 193 |
| 19 | 319 | Party/Rohan/Urza | KYKAR | 36 | 9 | 5 | 5 | - | 119.6 |
| 20 | 320 | Rohan/Urza/Party | Rohan | 44 | 11 | 10 | 11 | 11 | 145.2 |
| 21 | 321 | Urza/Rohan/Party | Party | 35 | 7 | 4 | 6 | 7 | 86.5 |
| 22 | 322 | Rohan/Party/Urza | Party | 44 | 12 | 9 | 11 | 12 | 130.5 |
| 23 | 323 | Party/Urza/Rohan | Urza | 42 | 12 | 6 | 5 | 12 | 128 |

## Summary numbers
- Games 24, all finished with a winner; no timeouts, no crashes, no errors.
- Kykar's list: commander cast in 21/24 games, average first cast on own turn 6.4. The Kykar seat dealt damage to an opponent in 17/24 games, average first damage on own turn 6.1.
- Kykar eliminated in 15/24 games, on average at its own turn 9.5. Average turns survived over all games 10.3 own turns.
- Game length: all games average global turn 42.2 (about 10.5 rounds). Kykar wins average global turn 42.1, which is 11.7 of Kykar's own turns. Kykar losses average 42.3 global turns.
- Wall time about 166 s per game with two containers (one game took 594 s, near the cap).

## Comparing with the Python sim
- Win rate: Forge 37.5% sits between the sim's 30% (TTS) and 48% (Top-100). Coarse agreement only; opponents are different (three real precons vs abstract archetypes).
- Win turn: not compared. The sim's printed output gives win rate and goldfish kill rounds, not an average pod win turn, and the brief said not to dig. Forge wins come at about 11.7 own turns; I did not check the sim figure, so no claim either way (long games likely reflect slow AI pods, see limits).
- Kykar is usually cast around own turn 4-7 here, versus a goldfish expectation near turn 5 (Phase 2: 4.97 against a passive opponent).

## Honest limits
- 24 games: the interval is about +-18 points wide. It cannot separate 30% from 48%, nor 37.5% from either. Do not tune the sim to this number.
- The AI pilots are weak and slow. Forge AI plays Kykar's list as a generic deck with no engine-aware sequencing (it cast Kykar in only 21 of 24 games and often late), and the precon opponents are also AI-piloted, so games run long (about 10 rounds) and are decided by attrition. Real human pods end faster and Kykar's engine would be played better by its owner. The 37.5% mixes "deck strength" with "how badly the AI pilots it".
- Opponents are three fixed precons, not the TTS or Top-100 pod, and every game uses all three. Opponent strength decides the number as much as the Kykar list does.
- The seed does not reproduce games (same seed, different winner on rerun), so exact reruns are not possible; rerun variance is a further reason to read the interval, not the point value.
- First-damage and first-cast turns come from the event log; "first damage" counts any permanent of the Kykar seat, including incidental damage, not only Kykar's engine. Turn numbers assume no extra turns (extra turns would shift the global clock slightly).
- Kykar's seat is always seat 0 (turn order/who plays first is left to the engine), so seat-position effects for Kykar were not varied.
