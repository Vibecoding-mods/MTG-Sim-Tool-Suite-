# Replay test after the rule fixes (2026-12-29d)

Same test as `RESULTS.md` (15 recorded Forge pods, games 400-414, `kykar_replay.py A` and `B 500`, nothing else changed in how it is run), with the six rule fixes in the new layer `kykar_rr.py` switched on. Fixes and harness corrections are listed below; the stage-by-stage win rate is at the end.

## Result

- **Test A (forced replay): the sim now matches Forge's end-of-own-turn state for 84 of 139 own turns (60.4%) before the first divergence, up from 71 of 139 (51.1%).** Median clean own turns per game 5 (was 4); games with 5+ clean own turns 10 of 15 (was 7); with 8+ clean turns 4 (was 3). Game 411 is now clean for all 8 own turns (was 3).
- Forced-action problems in the whole record: `draw_not_modelled` 15 -> 2, `cannot_afford` 6 -> 2, `cast_refused` 2 -> 0 (the two left are in games already diverged for other reasons, see below).
- **Win rate at 10000 games per pod on `Decks/Kykar Flow.txt`: TTS 30.90 -> 35.03 (+4.1), Top100 48.53 -> 52.95 (+4.4).** About 2/3 of that is the Monarch, and the Monarch part rests on one assumption (how often an opponent makes itself monarch, see "Honest limits"). Without any opponent monarch the total is +0.7 / +0.2.
- Test suites: `kykar_bonus_tests.py` 217/217 (186 old + 31 new "RR tests"), `kykar_audit_tests.py` 55/55. No old test had to be changed.
- Hold-out calibration: with painland / Talisman damage modelled the "tune" step has nothing left to inject, so raw and tuned runs are now the same for every game (nothing is fitted on any game).

## Test A, per game

"Clean before" is the tuned run of the first report. "Clean after" is raw = tuned.

| Game | Own turns | Clean before | Clean after (raw) | Clean after (tuned) | First divergence after the fixes | Class |
|---|---|---|---|---|---|---|
| 400 | 11 | 8 | 10 | 10 | own 11 / T43: Improvisation Capstone free casts (Izzet Signet, Harmonic Prodigy, 2 exiled cards) are not forced by the harness: Forge has the Prodigy and 1 more token, sim not | HARNESS (free casts not forced) |
| 401 | 10 | 5 | 5 | 5 | own 6 / T21: Shivan Reef pain damage on Crackle with Power: the Forge AI tapped the painland for colour although another source could pay; the sim pays with the fewest painland taps (life 39 vs 40, then loot hand diff) | RULE-ADJACENT (AI payment choice) |
| 402 | 12 | 9 | 9 | 9 | own 10 / T39: Battlefield Forge pain on Rhystic Study: same AI payment choice (life 16 vs 17) | RULE-ADJACENT (AI payment choice) |
| 403 | 12 | 4 | 4 | 4 | own 5 / T20: Burn Down the House mode (sim made 3 tokens, Forge 0; mode not recorded) | OUT OF SCOPE (BDtH mode) |
| 404 | 11 | 8 | 8 | 8 | own 9 / T33: Akroma's Will lifelink: Forge gained 3 from Harmonic Prodigy (a non-token creature that attacked alone); the sim attacks only with its abstract tokens and Kykar, so nothing carries lifelink (life 32 vs 35). The lifelink rule itself is modelled and tested | MODEL GAP (creature bodies as attackers) |
| 405 | 10 | 4 | 4 | 4 | own 5 / T18: Artist's Talent loot: Forge discarded Talisman of Creativity, sim a Basic | POLICY (loot discard) |
| 406 | 7 | 5 | 5 | 5 | own 6 / T21: Jeskai Ascendancy loot: Forge discarded Monastery Mentor, sim Karn's Bastion | POLICY (loot discard) |
| 407 | 7 | 4 | 4 | 4 | own 5 / T17: Battlefield Forge pain on Purphoros (Forge used the painland for {R} although a Triome could pay): life 29 vs 30 | RULE-ADJACENT (AI payment choice) |
| 408 | 7 | 3 | 3 | 3 | own 4 / T14: Burn Down the House mode (sim 3 tokens, Forge 0) | OUT OF SCOPE (BDtH mode) |
| 409 | 9 | 6 | 6 | 6 | own 7 / T27: Zulaport Cutthroat drain on our own turn (our Crackle killed their creature): an opponent's death trigger, life 16 vs 17; not a painland | OPPONENT INPUT (life loss on our turn not injected) |
| 410 | 6 | 5 | 5 | 5 | own 6 / T22: Confounding Riddle dig: hand contents differ (library / graveyard order after the mill not forced) | POLICY / harness |
| 411 | 8 | 3 | 8 | 8 | none: all 8 own turns clean (Field of Ruin gave an untapped land, Path was paid with it) | - |
| 412 | 10 | 3 | 3 | 3 | own 4 / T15: Gamble: sim would not fetch what Forge fetched (hand size / contents) | POLICY (tutor target) |
| 413 | 11 | 4 | 5 | 5 | own 6 / T24: Improvisation Capstone free cast of Rhystic Study not forced (library 82 vs 85, Rhystic Study missing) | HARNESS (free casts not forced) |
| 414 | 8 | 0 | 5 | 5 | own 6 / T23: painland damage on an opponent's turn (T20 instant): Forge tapped Adarkar Wastes for colour, sim's fewest-taps rule did not (life 23 vs 24); token power 12 vs 3 is a second, unexplained diff on the same turn | RULE-ADJACENT (AI payment choice) |

Totals: 139 own turns, 71 clean before, 84 clean after.

Forced-action problems (all 15 games, whole game): before `ability_not_forced` 25, `card_not_in_sim_hand` 10, `draw_not_modelled` 15, `land_not_in_sim_hand` 14, `cannot_afford` 6, `sim_extra_draw` 3, `input_permanent_not_in_sim` 4, `dig_pick_not_in_sim_top4` 3, `cast_refused` 2, others 1 each. After: `ability_not_forced` 22, `land_not_in_sim_hand` 15, `card_not_in_sim_hand` 7, `input_permanent_not_in_sim` 4, `sim_extra_draw` 3, `dig_pick_not_in_sim_top4` 3, `draw_not_modelled` 2, `cannot_afford` 2, others 1 each. The remaining `draw_not_modelled` (403 T36, 407 T25) and `cannot_afford` (405 T34, T39) are all after the game's first divergence (hand already out of sync).

## What was fixed (kykar_rr.py, switch `RR_OFF=id,id|all`)

| id | Item | What the sim does now | Evidence |
|---|---|---|---|
| draw1 | 1 | Every player draws on its first turn (`FIRST_DRAW` 1.0; was .75, one line in `kykar_sim.py`) | Forge 60/60 seats drew on their first turn incl. the starting player |
| pain | 2 | Painlands (Adarkar Wastes, Battlefield Forge, Shivan Reef) and Talisman of Creativity / Progress deal 1 damage to us when tapped for coloured mana; charged per spell as the fewest painland / Talisman taps that can pay the coloured pips together with the pips already paid that turn; generic mana is tapped as {C} for free; Signets, Arcane Signet, basics, shock / check / fast lands, Treasures and Spirit mana never hurt | Scryfall oracle text of all 93 deck names (scan result: the five pain sources above are the only ones; no card with "monarch") |
| monarch | 3 | Monarch end-step draw for whoever holds it; a creature that deals combat damage to the monarch takes it (our combat to the holder's opponent; an opponent's combat damage to us); opponents' monarch cards modelled as one probability per opposing turn (default .06). Replay: the record decides on which own turns we drew for the monarch | No monarch maker in the Kykar list; every maker in the 15 games is an opponent card (Palace Jailer, Court of Ire, Fealty to the Realm, Eomer, Champions of Minas Tirith, Throne of the High City ...): 27 maker resolutions over 452 opposing turns = .06. With that rate the sim holds the crown at 8.2% (TTS) / 9.2% (Top100) of our end steps, Forge 8 of 134 own end steps = 6.0% |
| denial | 4 | Arcane Denial (cast on our turn or as an answer on theirs) draws a card at the beginning of the next turn's upkeep (their turn or ours). The opponent's "up to two cards" is ignored (abstract opponents) | Forge 402 T34, 405 T32: the draw is in the UPKEEP of the next turn |
| rumor | 4 | Kykar entering is "another creature enters" = Alliance trigger #1 for Rumor Gatherer; the 2nd resolution of the turn draws instead of scrying | Game 400 T36: Kykar entering (scry), Spirit from Idyllic Tutor (draw), Otter (scry). The sim counted tokens and cast creatures but not Kykar |
| lifelink | 5 | Akroma's Will resolving in the lifelink mode: creatures on the battlefield at resolution gain lifelink this turn; their share of our combat damage is gained as life (the sim's held Will, used to save the board, is that mode; the replay reads the mode from the Forge text log) | 404: only the lifelink line resolved |
| tal | 7 | (replay harness only) Stormchaser's Talent level-ups are forced to the recorded level; level 2 returns the recorded card | 400 T24 Level 2 (Path to Exile back to hand), T28 Level 3 |

Other items of the task: item 4 Humble Defector and Undercity draws are not our cards. A Humble Defector the Kykar player controlled for a turn (402, 407) and an Undercity (initiative) draw (401) are opponent inputs: the replay feeds them as draws on our own turn, like the Rhystic Study draws. Jeskai Ascendancy: its draw / discard is in the sim at cast time and was right; its divergences were the shock-land payment (414) and the loot discard choice (406, policy).

## Item 6: the five "cannot afford" cases, traced

| Case | Cause found | Sim bug? | Fix |
|---|---|---|---|
| Path to Exile, 411 T13 | An opponent's Field of Ruin put a basic onto our battlefield **untapped** (only Path to Exile's land is tapped); Forge paid Path with it. The harness put it in tapped | no, harness input | harness: Field of Ruin land untapped, +1 mana |
| Starfield of Nyx, 413 T20 | Steam Vents' 2 life is recorded as a plain LIFE event (32>30) just BEFORE the land_played event, with no damage event; the harness only looked for a damage event, so it played the Vents tapped (4 of 5 mana). The "life 30 vs 32, Forge lifegain" in the first report was this 2-life payment, not lifegain | no, harness | harness: shock payment found from the LIFE event (before or after the land drop) |
| Jeskai Ascendancy, 414 T11 | same: Sacred Foundry paid 2 life as a LIFE event | no, harness | same fix |
| Caretaker's Talent, 402 T44 | The POL pilot rule "keep Spirits as blockers at life <= 10" hid 3 Spirits from the mana available to a forced (recorded) cast | no, policy rule applied to a forced action | harness: the Spirit reserve is switched off inside forced casts |
| Perch Protection, 405 T39 (and Gamble T34) | The sim had 1 mana rock where Forge had 3 (7 vs 9 sources): the hands went out of sync at own 5 (loot discard policy), so the rocks were never cast. Not a mana-model bug; not traced further | no (knock-on) | none |

## Harness corrections made in `kykar_replay.py` (backup in `backup_2026-12-29d/`)

shock-land payment detection from LIFE events; Field of Ruin basic untapped; no pain injection when the sim models pain (`rp_tune`); Monarch end-step draws taken from the record per own turn; `rr_upkeep()` called on opposing turns (Arcane Denial draw); Humble Defector / Undercity draws fed as opponent input; Stormchaser's Talent level-ups forced; Akroma's Will mode read from the Forge text log; the POL Spirit reserve disabled inside forced casts.

## Test B (free play, 500 sim games per recorded game)

Same opening hand and draw order as Forge. Mean sim win % over the 15 recorded hands (random TTS pods, abstract opponents): 42.5 -> 43.7. Mean sim Kykar first cast: own turn 4.10 -> 4.10 (the Forge AI average is 5.7: pilot difference, unchanged). Mean life at the end of own turns 1..8: 39.6, 38.9, 37.4, 35.0, 30.1, 25.0, 20.8, 18.2 before; 39.5, 38.7, 37.2, 34.7, 29.7, 24.6, 20.2, 17.6 after (painland damage). Mean hand size at the end of own turns 5..8: 4.56, 3.87, 3.72, 3.68 before; 4.67, 4.05, 3.94, 3.95 after (monarch and Denial cards). Per-game: 400 40->50%, 401 8->13, 402 44->35, 403 27->32, 404 11->13, 405 20->26, 406 74->74, 407 37->33, 408 45->46, 409 55->57, 410 62->64, 411 51->55, 412 37->38, 413 60->57, 414 65->64 (500 games each, about +-2 points of noise).

## Win rate by stage (10000 games per pod, `Kykar Flow.txt`, cumulative)

`forge/replay/run_rr_stages.sh`, 2 python processes at a time, noise about +-0.5 points, gaps under about 1 point are noise.

| Stage (cumulative) | TTS pod win % | Top100 pod win % | change vs previous |
|---|---|---|---|
| Baseline (`RR_OFF=all`, POL stack final; was 30.90 / 48.54) | 30.90 | 48.53 | |
| + draw1 (first-turn draw) | 32.25 | 49.95 | +1.35 / +1.42 |
| + pain (painland / Talisman damage) | 31.16 | 48.33 | -1.09 / -1.62 |
| + monarch | 34.42 | 52.49 | +3.26 / +4.16 |
| + denial (Arcane Denial upkeep draw) | 34.95 | 52.88 | +0.53 / +0.39 (noise) |
| + rumor (Kykar entry counts for Rumor Gatherer) | 34.99 | 52.91 | +0.04 / +0.03 (noise) |
| + lifelink (Akroma's Will) | 35.03 | 52.95 | +0.04 / +0.04 (noise) |
| TOTAL all on vs all off | | | +4.13 / +4.42 |

| Fix alone (only that id on) | TTS % | Top100 % | vs all OFF TTS / Top100 |
|---|---|---|---|
| draw1 | 32.26 | 49.97 | +1.36 / +1.44 |
| pain | 29.89 | 46.95 | -1.01 / -1.58 |
| monarch | 33.59 | 51.81 | +2.69 / +3.28 |
| denial | 31.13 | 48.80 | +0.23 / +0.27 |
| rumor | 31.12 | 48.58 | +0.22 / +0.05 |
| lifelink | 30.92 | 48.51 | +0.02 / -0.02 |

Monarch sensitivity (all fixes on, opponents make themselves monarch with probability p per opposing turn): p=0 (no opponent monarch card, so we never get it) 31.61 / 48.71; p=.03 33.49 / 51.97; p=.06 (default, from the record) 35.03 / 52.95; p=.12 35.97 / 54.20.

## Remaining first-divergence causes, ranked by games affected (not fixed, as asked)

1. **Forge AI's mana payment is not "fewest painland taps"** (401, 402, 407, 414; 4 games). In all four Forge tapped a painland / Talisman for coloured mana although another source could have paid. The sim pays with the fewest taps. Over the whole record Forge took 19 pain hits, the fewest-taps rule gives 8 on forced casts alone (the harness does not simulate ability costs such as Talent level-ups, which also use coloured mana). Two other rules were tried on the same 15 games ("Forge sorts sources by number of colours", 73 clean turns; "painland first", 59 clean turns); the default (80 in the pain-only run, 84 with all fixes) is the best of the three, so the choice among them was made on these same games.
2. **Loot / tutor choice policy** (405, 406, 410, 412 + the hand diff in 401; 4-5 games): Talisman / Mentor discarded to Artist's Talent / Jeskai loots, Gamble target. Pilot policy, not rules.
3. **Improvisation Capstone free casts not forced by the harness** (400, 413; 2 games). Needs forcing of the exiled-until-X cards; a harness gap, the sim's own Capstone works.
4. **Burn Down the House mode** (403, 408; 2 games): excluded by the task, mode not recorded.
5. **Non-token creature bodies are not attackers in the sim** (404; 1 game): Harmonic Prodigy's 3 lifelink damage cannot appear. A model gap, wider than the lifelink rule.
6. **Opponent triggers that take our life on our own turn** (409; 1 game): Zulaport Cutthroat drain after our Crackle. Same class as the other opponent inputs, but not injected on own turns.
7. Unexplained: 414 own 6 token power 12 vs 3 (second diff next to the painland).
After a game's first divergence the knock-on problems are `ability_not_forced` (22: Talent level-ups, Staff equips, Purphoros pump are paid by hand but their effects are not simulated), `land_not_in_sim_hand` (15) and `card_not_in_sim_hand` (7).

## Honest limits

- The Monarch is the biggest single effect on the win rate (+2.7 / +3.3 alone) and is driven by an assumption: the probability .06 per opposing turn that an opponent makes itself monarch (measured from 27 makers in 452 opposing turns of 15 games, all in Forge precon decks, so it may be too high for the real TTS tables the sim stands for). The retake rule is also simple: our combat damage takes the crown only if the sim's usual target is the holder. Check: the resulting share of our end steps with the crown (8-9%) is in line with the Forge record (6.0%, 8 of 134), but that is 8 events.
- The fewest-taps rule for painlands is the pilot's choice, not the Forge AI's; it was picked among three variants on the same 15 games.
- Pain is only charged on casts (and on instant-speed answers it is not charged: `answer()` has no colour check); ability payments in free play do not use coloured pips either.
- Arcane Denial: only our draw is modelled; the opponent's up-to-two cards are ignored.
- Akroma's Will lifelink matters in free play only when the held Will is cast on our own turn (it is not today): the sim's own use is `answer()` on an opponent's turn, which never reaches `resolve()` or a combat of ours, so the fix has no free-play effect at all (the +0.02 in the table is noise). It only shows in the replay, where the recorded Will is cast on our turn.
- Test A is still a first-divergence test: it cannot show later rule differences hidden behind the first one.
