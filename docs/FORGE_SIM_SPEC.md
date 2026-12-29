# Forge-based Kykar sim: spec (draft, 2026-12-28)

Not built yet. Written after the owner called the Python sim "buns" (fair: the Solve the Equation model fetched only Crackle with Power until 2026-12-28).

## Goal
Replace "my own re-implementation of every card" with the real rules engine (Forge) as the source of truth, so card interactions are not guessed.

## What already exists on this PC (checked)
- Forge engine, patched, in Docker images `mtg-forge-node:eb-*` and a harness image `mtg-harness-test:eb-*` (repo `<MTG_TTS_DIR>`, see `engine/README.md`).
- `engine/checks/HeadlessGameServer.java`: runs a Forge game with no relay, no node and no TTS. Commands: start, prompt, snapshot, submit, over.
- `tools/kykar-loop-bench.js`: already plays a Kykar + Hullbreaker loop headless against a Forge AI. Best template for a driver.
- `tools/run-coverage.sh`, `tools/make-coverage-decks.js`, `tests/golden/engine-run.js`: batch games and decks.
- 6 cores, 32 GB RAM, Docker 29.

## Hard limits (say them up front)
1. **Forge AI is a weak pilot for this deck.** It will not plan Replenish, Approach, Bombardment chains, or hold Akroma's Will. Win rates with the Forge AI piloting Kykar would measure how well the AI plays, and could hide 1-point card differences.
2. **Speed is unmeasured.** The repo's own benchmark (docs/big-turns-benchmark.md) shows Forge slowing sharply on big token boards (about 1 s per step at 1,000 tokens; combat with 1,000 attackers about 67 s). A 4-player Commander game with this deck may take minutes. The Python sim does 10,000 games in about a minute. Forge likely cannot do 10,000 games on 6 cores in any reasonable time.
3. **Unknown until tested:** whether Forge accepts a fixed RNG seed (needed for paired comparisons), and whether every card in the list loads (Snowman Starfield, Dollmaker's Shop MDFC).

## Design: use Forge for what it is good at
**Phase 0, measure (about half a day).** Convert Kykar Flow.txt and one 3-deck pod to Forge .dck. Run 20 headless 4-player games with Forge AI in every seat. Record time per game, crashes, whether a seed can be fixed, how many cards fail to load. Go / no-go gate for everything below.

**Phase 1, rules oracle (the part that fixes "sim is buns").** Scripted scenarios: set up a board state, run a fixed turn, read what Forge did. One scenario per interaction the Python sim approximates or has been wrong on:
- Karlach with Arcane Adaptation, Harmonic Prodigy, Roaming Throne, Wizard's Staff: how many extra combats
- Arcane Bombardment casting Approach of the Second Sun
- Solve the Equation then Approach
- Jin-Gitaxias flip and The Great Synthesis chapters
- Starfield of Nyx / Opalescence animated enchantments with Prodigy and Throne
- Aggravated Assault, Full Throttle, Savage Beating
- Kykar mana from Spirit tokens, Thought Vessel / Reliquary Tower hand size
Output: a table "Forge says X, Python sim says Y". Fix the Python sim wherever they differ. Cheap per scenario (seconds), no pilot needed.

**Phase 2, scripted goldfish (paired, low noise).** A hand-written priority-list pilot (cast order rules, same as the Python PRIO but executed by Forge) plays the deck alone, or against one passive AI, for turns 1-8. Same shuffle seed for the base list and the swapped list. Metrics: turn Kykar lands, tokens by turn 5, damage by turn 6/7, turn of first lethal. 500-1,000 paired games per swap, if Phase 0 says seeds and speed allow.

**Phase 3, calibration.** A few hundred full pod games (Forge AI in all seats, real pod decks from `Decks\`). Used only to check the Python sim's pod behaviour, not to rank cards.

## Honest recommendation
Do Phase 0 and Phase 1 first. Together they fix interaction errors, which is where the Python sim was wrong. Keep the Python sim for fast 10k-game card ranking, corrected by the oracle. Do not rank cards on Forge-AI-vs-Forge-AI win rates.

## Open questions for the owner
- Is a 1-day Phase 0 + Phase 1 spike OK, using Docker and about 4 cores?
- Which pod decks are the standard opponents (TTS pod vs Top 100)? Are their lists in `Decks\` or the mtg-tts `decks\` folder?
