# Forge-side reference numbers (copied, not re-run)

These are the numbers measured earlier against the real Forge engine. They are the targets the sim is compared with. Forge was NOT re-run for P0. Every number below is copied from the source file named in its heading; open the source for method and caveats.

Sources (all under `C:/Users/bruhm/Desktop/MTG/Decks/sims/forge/`):
- `PHASE2.md` (scripted goldfish, 60 paired seeds)
- `PHASE3.md` (all-AI Forge pod, 24 games)
- `replay/RESULTS_after_fixes.md` (replay of 15 recorded Forge pods, games 400-414, after the rule fixes of 2026-12-29d)

## 1. PHASE2.md: scripted goldfish, base list vs Sink into Stupor swap (60 paired seeds)

Result: no measurable difference; the swap changed the game in only 5 of 60 seeds (5, 31, 39, 44, 51). Every 95% interval includes 0.

| Metric | base | candidate | diff |
|---|---|---|---|
| Kykar cast turn (never = 9) | 4.97 | 4.83 | -0.13 |
| Kykar cast by T4 (share) | 0.57 | 0.62 | +0.05 |
| Kykar cast by T5 (share) | 0.72 | 0.75 | +0.03 |
| Tokens at end of T4 | 0.30 | 0.30 | 0.00 |
| Tokens at end of T5 | 1.23 | 1.27 | +0.03 |
| Tokens at end of T6 | 2.67 | 2.67 | 0.00 |
| Tokens at end of T7 | 4.15 | 4.18 | +0.03 |
| Damage to opp by T5 | 5.68 | 5.80 | +0.12 |
| Damage to opp by T6 | 13.30 | 13.58 | +0.28 |
| Damage to opp by T7 | 23.22 | 23.85 | +0.63 |
| Opp dead by T6 / T7 / T8 | 0.02 / 0.22 / 0.45 | 0.02 / 0.22 / 0.48 | 0 / 0 / +0.03 |
| First lethal turn (never = 9) | 8.32 | 8.28 | -0.03 |
| Spells cast by T6 | 6.20 | 6.10 | -0.10 |

Games with no Kykar by turn 8: base 8, candidate 7 (of 60). "Damage" = 40 minus opponent life.
Method facts: passive lands-only opponent (`ai_passive_lands`, commander Pramikon), 8 scripted own turns, library replaced at turn 1 with a seeded order (Forge's own shuffle does not pair the lists), free mulligans (2-5 lands, up to 2 redraws, no London bottoming), pilot is a fixed script (no Spirit sacrifice, no equips, no walkers, no Talent level-ups). Runtime about 33 s per game with 2 containers; 60 + 60 games took about 45 min.

## 2. PHASE3.md: all-AI Forge pod, Kykar vs 3 precons (24 games, seeds 300-323)

- **Kykar won 9 of 24 = 37.5% (Wilson 95% interval 21.2% to 57.3%).** Sim at the time: about 30% (TTS pod) and 48% (Top-100 pod). 24 games cannot separate 30% from 48%; do not tune the sim to this number.
- Winners: Kykar 9, Urza 5, Party Time 5, Rohan 5.
- Opponents: `brc_urza_s_iron_alliance`, `clb_party_time`, `ltc_riders_of_rohan`; every game uses all three, seat order rotates through all 6 orderings; Kykar always seat 0. Kykar list = `kykar_flow_base_0929.json` (with Caretaker's Talent).
- Commander cast in 21/24 games, average first cast own turn 6.4. Kykar seat dealt damage to an opponent in 17/24, average first damage own turn 6.1.
- Kykar eliminated in 15/24 games, on average at its own turn 9.5; average turns survived 10.3 own turns.
- Game length: average global turn 42.2 (about 10.5 rounds); Kykar wins average global turn 42.1 = 11.7 own turns; Kykar losses 42.3 global turns.
- Wall time about 166 s per game (2 containers); one game 594 s.
- The engine does not reproduce games from the seed (same seed, different winner on rerun).

## 3. replay/RESULTS_after_fixes.md: replay of 15 recorded Forge pods (games 400-414)

Test A (forced replay; sim given Forge's exact draws and plays):
- **Sim matches Forge's end-of-own-turn state for 84 of 139 own turns (60.4%) before the first divergence** (was 71 of 139 = 51.1%).
- Median clean own turns per game 5 (was 4); games with 5+ clean own turns 10 of 15 (was 7); with 8+ clean turns 4 (was 3). Game 411 clean for all 8 own turns.
- Forced-action problems: `draw_not_modelled` 15 -> 2, `cannot_afford` 6 -> 2, `cast_refused` 2 -> 0.
- Per-game clean own turns after the fixes (games 400..414): 10, 5, 9, 4, 8, 4, 5, 4, 3, 6, 5, 8, 3, 5, 5 (of own turns 11, 10, 12, 12, 11, 10, 7, 7, 7, 9, 6, 8, 10, 11, 8).
- First-divergence causes: Forge AI painland payment choice (401, 402, 407, 414: 4 games); loot / tutor policy (405, 406, 410, 412: 4-5 games); Improvisation Capstone free casts not forced (400, 413); Burn Down the House mode not recorded (403, 408); non-token creatures never attack in the sim (404, Harmonic Prodigy lifelink); Zulaport Cutthroat drain not injected (409); unexplained token power 12 vs 3 (414).

Test B (free play, 500 sim games per recorded game, same opening hand and draw order): mean sim win % over the 15 recorded hands 42.5 -> 43.7; sim Kykar first cast own turn 4.10 (Forge AI average 5.7). Mean life at end of own turns 1..8 (after fixes): 39.5, 38.7, 37.2, 34.7, 29.7, 24.6, 20.2, 17.6.

Sim win rate at 10000 games per pod on `Decks/Kykar Flow.txt` with all rule fixes (`RR_OFF=all` baseline in brackets): **TTS 35.03 (30.90), Top100 52.95 (48.53)**.
Stage by stage, cumulative (TTS / Top100): draw1 32.25 / 49.95; + pain 31.16 / 48.33; + monarch 34.42 / 52.49; + denial 34.95 / 52.88; + rumor 34.99 / 52.91; + lifelink 35.03 / 52.95.
Monarch sensitivity (all fixes on, p = chance per opposing turn an opponent becomes monarch): p=0 31.61 / 48.71; p=.03 33.49 / 51.97; p=.06 (default) 35.03 / 52.95; p=.12 35.97 / 54.20. Noise about +-0.5 points at 10000 games.
Test suites at that time: `kykar_bonus_tests.py` 217/217, `kykar_audit_tests.py` 55/55.

## Not in this file
The golden master (`golden_baseline.json`) holds the sim's own fixed-seed numbers at N=2000/1000; those differ from section 3 (10000 games, default RR settings, different run date). Compare golden vs golden only; compare sim vs Forge using this file.
