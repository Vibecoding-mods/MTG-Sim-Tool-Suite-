# Phase 2: scripted goldfish in the real Forge engine (2026-12-29)

## Result (60 paired seeds, base vs candidate)
**No measurable difference.** Swapping Caretaker's Talent for Sink into Stupor changed the game in only 5 of 60 seeds (the swapped card was in the opening hand or first draws). Every metric's 95% interval includes 0.

base = `Kykar Flow (paste normalized 2026-12-29).txt` (has Caretaker's Talent). candidate = same list with `Sink into Stupor // Soporific Springs`. Diff = candidate minus base. Interval = paired mean +/- 1.96 standard errors (rough).

| Metric | base | candidate | diff | 95% interval | excludes 0? |
|---|---|---|---|---|---|
| Kykar cast turn (never = 9) | 4.97 | 4.83 | -0.13 | -0.31 to 0.04 | no |
| Kykar cast by T4 (share) | 0.57 | 0.62 | +0.05 | -0.01 to 0.11 | no |
| Kykar cast by T5 (share) | 0.72 | 0.75 | +0.03 | -0.01 to 0.08 | no |
| Tokens at end of T4 | 0.30 | 0.30 | 0.00 | 0.00 to 0.00 | no |
| Tokens at end of T5 | 1.23 | 1.27 | +0.03 | -0.09 to 0.16 | no |
| Tokens at end of T6 | 2.67 | 2.67 | 0.00 | -0.25 to 0.25 | no |
| Tokens at end of T7 | 4.15 | 4.18 | +0.03 | -0.40 to 0.47 | no |
| Damage to opp by T5 | 5.68 | 5.80 | +0.12 | -0.08 to 0.31 | no |
| Damage to opp by T6 | 13.30 | 13.58 | +0.28 | -0.20 to 0.77 | no |
| Damage to opp by T7 | 23.22 | 23.85 | +0.63 | -0.51 to 1.78 | no |
| Opp dead by T6 / T7 / T8 (share) | 0.02 / 0.22 / 0.45 | 0.02 / 0.22 / 0.48 | 0 / 0 / +0.03 | T8: -0.01 to 0.08 | no |
| First lethal turn (never = 9) | 8.32 | 8.28 | -0.03 | -0.08 to 0.01 | no |
| Spells cast by T6 | 6.20 | 6.10 | -0.10 | -0.27 to 0.07 | no |

Games with no Kykar by turn 8: base 8, candidate 7 (of 60). "Tokens" = all tokens we control (Spirits, Otters, etc.). "Damage" = 40 minus opponent life, so it can pass 40.

Where the two lists did differ (seeds 5, 31, 39, 44, 51): the candidate was clearly better in seeds 5 and 31 (Sink into Stupor's back face, Soporific Springs, is a land the pilot plays when it has no other land: seed 31 base never reached Kykar, candidate cast it on turn 4; seed 5 Kykar turn 6 vs 4), the base was better in seeds 39 and 44 (Caretaker's Talent cast as a plain enchantment, extra spells and damage), and seed 51 was a wash. So the swap trades "extra land when land-light" against "a cast draw engine", and 5 differing games cannot separate them.

## Method
- Engine: real Forge in the existing harness image (`mtg-harness-test:eb-e25cb3695b3a`), driven by `forge/phase2.js` (one JVM container per worker, many games via `start`/`end`, same protocol as `audit/forge_audit.js`). Containers `audit-p2-*`, 2 at once, `--cpus 2` each.
- Opponent: passive AI, deck `ai_passive_lands` (lands only, commander Pramikon). Only our turns are scripted; we play 8 of our own turns. On the play/draw is set by the engine seed and is identical in both lists.
- Decks: `forge/make_deck.js` converts the txt lists to `forge/decks/kykar_flow_base_0929.json` and `kykar_flow_stupor_0929.json` (same line order; `Sink into Stupor` front-face name only). `node phase2.js --deck X --verify-deck` creates every card by name and checks the engine resolved each to the same name: all 93 distinct names matched in both lists (including `Dollmaker's Shop // Porcelain Gallery`, `Wear // Tear`).
- **Pairing (important).** Forge's own seeded shuffle does NOT pair the lists: it gave different hands for a one-card swap (an unpaired first run is kept in `phase2_results_unpaired_engine_shuffle.jsonl`, discarded). So the pilot replaces the library at turn 1: our 99 engine-shuffled cards are exiled (engine ids 1..99, sanity-checked), the 99 cards are recreated and arranged in a seeded order (`permutation(seed, 99)` over deck positions). Both lists use the same permutation, so a swapped card simply takes the same slot. Checked: 56 of 60 seeds have identical opening hand and top 6 cards; the other 4 are exactly the seeds where the swapped card is in the opening hand. A test run with no casting confirmed the next draw equals the card placed on top.
- Mulligan: engine always keeps; our replacement hand is the first 7 cards of the order with 2-5 lands, else a free redraw of 7 (up to 2 redraws). No London-mulligan bottoming.
- Pilot (comments in the file): land first (fixes missing W/U/R, tapped lands when nothing to cast, back-face land only if no real land); then repeatedly cast the best castable card: rocks, Kykar, engines in the requested order, Crackle with Power (max X, face) at 5+ creatures, tutors/cantrips (tutor targets Impact Tremors > Arcane Bombardment > Anointed Procession > Warleader's Call), then other permanents. Never cast: counters, removal, wraths, Replenish/Reiterate/Return the Favor, planeswalkers, Skullclamp, Wizard's Staff, Sink into Stupor as a spell. Approach only with 14+ mana available. Attack with everything every turn. Arcane Adaptation picks Wizard. Payments are auto; an unpayable cast is cancelled (2 games hit this).
- Metrics are read from engine snapshots (tokens and opponent life at the first look after each of our turns ends). One JSON line per game in `forge/phase2_results.jsonl`; `forge/phase2_analyze.js` produces the table. Resumable: reruns skip finished (label, seed) pairs.

## Runtime
- Mean 33 s per game (base) and 32 s (candidate) with two containers running at once; median about 22 s, longest 172 s (big boards). 60 + 60 games took roughly 45 minutes of wall time.
- Two seed-40 games first failed with "prompt budget exceeded" (a spell the engine listed as castable but could not be paid for kept re-asking). Fixed by cancelling unpayable casts, then seed 40 was rerun for both lists. The two old error rows remain in the results file and are ignored by the analysis. No timeouts.

## Honest limits
- **Low power.** Only about 8% of seeds differ between the lists, so a paired test can only see big effects. 60 seeds cannot detect a swing of a few percent; more seeds (the same 60 are reproducible, add seeds 61-300) would tighten the intervals.
- **Pilot quality.** It is the fixed list you specified, not a good player. Missing on purpose: sacrificing Spirits to Kykar for mana, equipping Skullclamp/Wizard's Staff, planeswalker abilities, Caretaker's Talent level-ups (so the Talent is only its level-1 draw trigger; this probably undervalues it), Sink into Stupor as a bounce spell or counter-play, holding up Akroma's Will/counters. Both lists use the same pilot, so differences between them are fair, but the absolute numbers (turn Kykar lands, damage) are pilot numbers, not deck win rates.
- **Opponent is not empty.** Pramikon (the passive deck's commander) may appear and block, which adds noise to damage and kills some Spirit tokens.
- **Free mulligans** and a custom shuffle make the hands simpler than real play; the shuffle is a uniform seeded one, not the engine's.
- The tokens/damage numbers are read at the first snapshot after our turn; effects at end of turn or on the opponent's upkeep are included.
