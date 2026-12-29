# POLICY_FIX_PROGRESS: policy fixes from DECISION_AUDIT.md, Kykar Flow.txt

Layer `kykar_pol.py` (loaded by `kykar_bonus.py` after the FG layer). Off switch: `POL_OFF=id,id|all`. 10000 games per pod, 2 python processes, `forge/audit/run_pol_stages.sh` (raw output `pol_*.txt`, table by `pol_table.py`).
**Noise: about +-0.5 points per cell (binomial, 10000 games), so a gap under about 1 point is noise.** Only `spirit` clears 1 point (+1.2 TTS / +1.1 Top100, same size alone and in the stack). Every other row is inside the noise: do not read them as wins or losses.

| Stage (cumulative) | TTS % | Top100 % | change vs previous TTS / Top100 |
|---|---|---|---|
| all OFF (old behaviour) | 29.35 | 47.21 | |
| + discard (1) | 29.12 | 47.05 | -0.23 / -0.16 |
| + mull2 (2) | 29.62 | 47.62 | +0.50 / +0.57 |
| + kcap (3) | 29.49 | 47.36 | -0.13 / -0.26 |
| + defence (4) | 29.68 | 47.51 | +0.19 / +0.15 |
| + spirit (9) | 30.85 | 48.57 | +1.17 / +1.06 |
| + replenish (5) | 30.80 | 48.43 | -0.05 / -0.14 |
| + gamble (6) | 30.84 | 48.54 | +0.04 / +0.11 |
| + rooms (7) | 30.57 | 48.18 | -0.27 / -0.36 |
| + landlate (8) | 30.90 | 48.54 | +0.33 / +0.36 |
| TOTAL all on vs all off | | | +1.55 / +1.33 |

| Fix alone (only that id on) | TTS % | Top100 % | vs all OFF TTS / Top100 |
|---|---|---|---|
| discard | 29.13 | 47.07 | -0.22 / -0.14 |
| mull2 | 29.79 | 47.72 | +0.44 / +0.51 |
| kcap | 29.13 | 47.05 | -0.22 / -0.16 |
| defence | 29.65 | 47.47 | +0.30 / +0.26 |
| spirit | 30.58 | 48.27 | +1.23 / +1.06 |
| replenish | 29.28 | 47.20 | -0.07 / -0.01 |
| gamble | 29.35 | 47.35 | +0.00 / +0.14 |
| rooms | 29.00 | 46.83 | -0.35 / -0.38 |
| landlate | 29.44 | 47.62 | +0.09 / +0.41 |

(Baseline "all OFF" is 29.35 / 47.21; the FG stack in FIX_PROGRESS.md ended at 30.44 / 48.40 at an earlier code state, the difference is the hash-seed tie-break and noise.)

## What each fix does (ids, thresholds)
1. **discard**: `discard_worst` uses a value table with the holes filled: Approach 90 (100 once cast once), Crackle 75 (85 with Kykar and 3+ creatures), Counterspell 62, Akroma's Will 58, Arcane Denial 56, Render Silent / Remove Enchantments (+15 with 2+ enchantments in play) / Clever Concealment 47. Land: 5+ lands in play = first card discarded (as before); 4 lands = value 30; fewer = 95 (kept). Other cards keep their old value.
2. **mull2**: after the base free mulligan, if that hand has 0-1 or 6+ lands: shuffle, draw 7, bottom 1 (London; the sim had no bottoming so it is added: bottom a land with 5+ lands, otherwise the lowest-value non-land, lands protected with 0-2). Fires in about 6.5% of games.
3. **kcap** (owner): `colors_ok("Kykar")` is false and `cast("Kykar")` refuses when 4 + tax > 8 (third recast onward).
4. **defence**: at life <= 5 and an opponent with board power >= max(4, 1.5 x life): before the normal main phase cast removal (cheapest first, until not threatened), Ghostly Prison / Propaganda, then token-engine creatures (Mentor, Iconoclast...); Capstone / Mindsplice / Sapphire Medallion are blocked while one of those is still held. The sim has no real attacker data, so "threatened" is an estimate from the abstract power P.
5. **replenish**: wanted only with >= 2 enchantments in the graveyard, or exactly 1 while Kykar is out. (Old code: `or` made it always wanted.)
6. **gamble**: (a) stuck (turn >= 3, <= 3 lands, lands + rocks < 5, no land in hand): fetch Sol Ring (if lands + rocks <= 3) else the best land. The fetch can still be the random discard. (b) Gamble is cast only with >= 2 other cards in hand, or 1 other card and nothing else castable. Deviation: with 0 other cards it is never cast (the fetched card is discarded 100%), even if it is the only play.
7. **rooms**: the 5+ mana second door is deferred while Kykar is castable this turn; after the main phase it is paid with leftover mana if Kykar came out (or could not be cast).
8. **landlate**: after any spell cast in the main phase, if no land was played this turn and a land is now in hand, play it (cantrips draw into it).
9. **spirit** (owner): at life <= 10, Spirit-sacrifice mana (`avail(True)`) leaves a reserve of Spirits. Reserve = estimated attackers, ceil(P/5) per living opponent with board power P, capped at 6 ("a few"). A trample opponent (flag `trample` on the opponent or its archetype; no archetype has it today, so this branch is only exercised by the test) adds ceil((P/attackers) / Spirit power) Spirits so total blocking power >= its toughness (Spirit power = 1 + Virtue + Warleader's Call + Crusade counters). Exceptions: (a) the spell being paid for is a wipe / phase-out play (Akroma's Vengeance, Akroma's Will, Perch Protection, Teferi's Protection, Vanishing, Settle the Wreckage); (b) it is a real threat or win (tags approach crackle xturn capstone burndown jin tys bombard doubler hull sands, or any non-interaction spell with MV >= 6, and Crackle in the finish check) AND the Spirits we can still make this turn are at least half of those sacrificed. Replaceable Spirits = (the spell itself if noncreature + other noncreature spells in hand that fit in the mana left, cheapest first) x Kykar triggers per spell (Veyran 2) x Procession/Mondrak multiplier x Prodigy/Throne wizard triggers.
10. **Approach timing**: untouched.

## Reproducibility (not switchable)
`kykar_sim.main_phase` tie-break and `kykar_fg.fg_answer` now iterate `sorted(set(hand))`, and `fg_play_land` joins colours sorted. Checked: 3 traced games are identical under PYTHONHASHSEED 1 and 23 (only the tracer's own "castable:" print order still depends on the hash seed, it is display only). Old results are not reproducible bit for bit (the old tie-break was arbitrary per process), the distribution is unchanged in expectation.

## Files
New: `kykar_pol.py`, `forge/audit/run_pol_stages.sh`, `pol_table.py`. Edited (backups in `backup_2026-12-29b/`): `kykar_bonus.py` (loads the layer), `kykar_sim.py` (sorted tie-break), `kykar_fg.py` (2 sorted() calls), `kykar_bonus_tests.py` ("POL tests" block, 42 checks). Tests: kykar_bonus_tests 186/186, kykar_audit_tests 55/55.
