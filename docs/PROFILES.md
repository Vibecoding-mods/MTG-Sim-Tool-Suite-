# Measured opponent profiles (P4)

Result first: three opponent decks (Urza, Party Time, Riders of Rohan) now have a measured profile built from the 15
recorded real Forge pod games (`forge/replay/game_400..414.json`). Each deck sits in all 15 games, so n = 15 per deck.
Intervals are wide and Forge's AI is a weak pilot. Section 5 maps each profile onto the sim's opponent parameters (implemented as an opt-in pod, default sim output unchanged).

Run: `python -m suite.profiles measure | compare | show NAME`. Tests: `python tests/suite/test_profiles.py`.
Data: `data/profiles/<deck>.json`. Field definitions: `suite/profiles/schema.md`.

## 1. The three profiles (95% intervals in brackets, n = 15 games each)

| | Urza (Iron Alliance) | Party Time (Nalia) | Riders of Rohan (Eowyn) |
|---|---|---|---|
| damage to Kykar on own turn 5 | 1.1 (0 to 2.7) | 1.8 (0 to 3.6) | 0.2 (0 to 0.6) |
| damage to Kykar on own turn 8 | 0.9 (0 to 2.3) | 4.3 (0 to 9.7) | 0.8 (0 to 1.9) |
| damage to Kykar on own turn 10 | 10.0 (0 to 34), n=8 | 2.2 (0 to 6.9) | 1.7 (0 to 4.3) |
| cumulative damage to Kykar by turn 5 / 8 / 10 | 1.5 / 4.7 / 15.0 | 2.6 / 15.1 / 19.8 | 0.2 / 4.3 / 6.0 |
| board power, own turn 5 / 8 / 10 | 4.1 / 21.8 / 60.9 | 6.1 / 18.1 / 24.5 | 5.3 / 13.6 / 20.9 |
| wipes per game | 0.00 (0 to 0) | 0.53 (0.18 to 0.89) | 0.13 (0 to 0.33) |
| first wipe, own turn (games with one) | none | 4, 8, 8, 9, 10, 11, 12 | 6, 11 |
| targeted removal on Kykar's cards per game | 0.13 (0 to 0.33) | 0.13 (0 to 0.33) | 0.13 (0 to 0.33) |
| counterspells per game | 0 | 0.07 | 0 |
| monarch draws per own turn | 0.12 | 0.08 | 0.27 |
| extra (non-draw-step) draws per own turn | 0.42 | 0.23 | 0.40 |
| commander damage to Kykar per game | 0.3 | 3.7 | 1.7 |
| kills Kykar by own turn 8 / 10 / 12 (last-hit credit) | 7% / 13% / 20% (1/15, 2/15, 3/15) | 27% / 33% / 40% (4, 5, 6 of 15) | 0% / 7% / 7% (0, 1, 1 of 15) |
| deck itself eliminated | 6/15 (40%) | 5/15 (33%) | 9/15 (60%) |

Per-turn standard deviations are large. Board power on turn 8: sd 12.2 / 14.7 / 6.1 (about 0.5 to 0.8 of the mean).
Urza is heavy-tailed: it makes about 4 power on turn 5 and 22 on turn 8 on average, but in the two games that reach
turn 12 it has 150+ power (artifact count feeds itself, and one game dealt 71 damage to Kykar). Treat Urza's turn 9+
numbers as a handful of games, not a curve.

Curves per turn 1 to 12 (mean, sd, n, 95% interval for power, damage, spells, lands, life) are in the JSON files and
`python -m suite.profiles show clb_party_time`. n per turn falls from 15 (turns 1 to 7) to about 12 to 14 (turns 8 to 10)
and 1 to 5 (turns 11 to 12), because games end at about own turn 10.

## 2. What the sim's opponents are today (exact parameters)

Source: `src/kykar_sim.py` `ARCH` and `Game.opp_turn`, `src/kykar_politics.py` (`PL_TTSN`, `PL_TTS`, `PL_TTSW`,
`PL_TPL`, `PL_TOP`, `PL_T100`, `PL_POL`), `src/precons.py` (`PRECONS`), `src/blue_pod.py` (`BLUE`). An opponent is one
parameter dict (no cards) plus a strength multiplier `k` (default 1.0) and a life total (40):

| parameter | meaning in `opp_turn` |
|---|---|
| `g1`, `g2` | power added to the opponent's board per own round: `g1` for rounds 1 to 3, `g2` from round 4. Each round draws `gauss(g, 0.4 g)`, floored at 0, board capped at 60 |
| `exp` (optional) | from round 4 adds `exp * current power` to the growth (snowball) |
| `wipe` | chance per own round, from round 5, that the opponent casts a wipe (it takes `wipe()` against us first; its own board is x0.4, other opponents' x0.15) |
| `rem` | chance per round of one spot removal at us, scaled by `min(1.5, 0.5 + threat/10)` where threat = our creature count + 5 if Kykar is out |
| `ctr` | per opponent, chance a key spell of ours is countered (one roll per opponent per spell, or once per round per opponent with politics on) |
| `combo`, `ct` | from round `ct`, chance per round that the opponent just wins (we get a 60%/answer/40% save) |
| `gain` | life gained per round from round 3 (only matters for how long the opponent lives) |
| `burn` (optional) | flat extra damage swing from round 4 |
| `ev`, `fb` | share of its damage that is evasive; share of our fliers it blocks |
| `volt`, `fort` (optional) | flags: voltron life-loss reaction, and "pillow fort" (our attacks into it are taxed) |
| attack | each round the swing is `power x U(0.5, 0.9)`; target is us or another opponent, weighted by our threat vs `1 + 0.08 x their power`; our blockers soak 2 per ground creature, fliers 1 |
| `PL_POL` | optional table politics layer: when we lead the table, `wipe`, `rem`, `ctr` and attack odds rise by `f_me^0.5..0.6` (max x2.5 lead factor); if an opponent leads the table, it is targeted instead |

Pods are 3 opponents drawn from `PL_TTS` (weights `PL_TTSW`) or `PL_T100` (template by archetype, `g1/g2` scaled by
`(win rate/25)^0.5`). The 10 archetype templates (`PL_TPL`) have `g1` 0.5 to 0.8, `g2` 1.8 to 2.8, `wipe` 0.01 to 0.06,
`rem` 0.09 to 0.14, `ctr` 0 to 0.12. None of it is measured: `src/precons.py` says so itself ("Estimates, not measurements").

## 3. Sim archetype vs measured profile

For each measured deck the nearest sim archetype is used (a judgement call: Urza -> `arti`, Party Time -> `value`,
Riders -> the Top-100 entry "Eowyn/Aragorn", aggro, 22.5% win rate). The sim's own damage is re-created by a small
Monte Carlo of the opponent loop (`suite/profiles/compare_archetypes.py`): same growth, wipe and burn rules, but no
blockers, no removal on the opponent, and a fixed 1/3 of its attacks at Kykar. So the "sim assumes" damage is a ceiling
for what the sim lets that opponent do to us, not exactly what a sim run shows (our blockers, prisons and the 60%
targeting weight change it). Re-create with `python -m suite.profiles compare`.


## 4. Plain-language reading: where the sim is too soft or too hard

Based on n = 15 per deck, so only the large gaps are worth acting on.

- **Removal at us: the sim is far too hard (about 8x).** The sim gives each opponent 0.09 to 0.14 spot removal per round
  (about 1 to 1.2 per game). Forge measured 0.13 per game for each deck (upper end of the interval 0.33). Reason in the
  recordings: the Forge AI aims Swords, Vindicate, Despark and Path mostly at the other opponents (16 of 22 targeted
  removal casts by these decks), and these precons hold little of it. A human table would aim more at the player who leads (the
  politics layer already models that). So the base `rem` is too high for Forge-like opponents, and fine only as a
  "table gangs up on us" assumption. Treat as: the sim's removal is an assumption about humans, not about these decks.
- **Wipes: about right for Riders, too soft for Party Time, too hard for Urza.** Party Time cast 0.53 wipes per game
  (Austere Command, Dusk, Phyrexian Rebirth, Stick Together, Magus of the Balance; first on own turn 4, median 9) against
  the sim's 0.24; each real wipe removed about 11 permanents in total and 1.5 of Kykar's. Riders 0.13 vs 0.12 (match).
  Urza cast none (sim 0.18).
- **Early board power: roughly right.** At own turn 3 and 5 the sim's power (1.8 to 2.9 and 6 to 7) is within or just above
  the measured intervals (1.5 to 2.5 and 4.1 to 6.1). The sim is slightly hard on Urza and Riders early.
- **Late board power and snowball: the sim is too soft for Urza and Party Time.** Urza's measured power is 22 on turn 8 and
  61 on turn 10 against the sim's 12 and 16 (Urza's artifact engine snowballs; the sim's `exp` parameter, not used
  by `arti`, is the right mechanism). Party Time 18 and 25 against 12 and 16. Riders matches (13.6 and 20.9 vs 13.7 and
  17.8).
- **Damage to Kykar: the sim is too hard through turn 8 for Urza and Riders, too soft for Party Time.** Cumulative damage
  by turn 8: sim 10.8 / 10.2 / 14.0 against Forge 4.7 / 15.1 / 4.3 for Urza / Party Time / Riders. Forge's attackers
  mostly do not reach us early (boards stay home, and the AI splits attacks); Party Time did deal 15 damage by turn 8 (its commander alone about 3.7 per game). Riders deal almost no damage early (0.2 by turn 5)
  despite a 5 to 7 power board.
- **Speed of the kill: the sim's single opponent never kills by turn 8 or 10; Forge's Party Time did in 4 of 15 games** (with
  help from the other two opponents and Kykar's own weak play; last-hit credit). Urza kills late and hard (3 of 15 by
  turn 12, including a 71-damage game). Riders almost never does. So the sim understates fast-kill risk from Party Time
  and understates the late Urza spike.
- **Life gain: the sim's `gain=0` is too low for Party Time** (about 2 life per own turn from turn 3, Vault of the
  Archangel and lifelink), irrelevant for Urza and Riders.
- **Counterspells: matches** (sim 0 to 0.04, Forge 0 to 0.07 per game). These three decks are not blue.
- **Not in the sim at all:** monarch and extra draws (0.08 to 0.27 monarch draws per own turn, up to 0.42 extra draws
  per own turn). The monarch changed hands in these games and the opponent that holds it draws every turn.
- **Not measurable here:** evasive share (`ev`), blocked-flier share (`fb`), combo (`combo`, `ct`; none of the three
  decks has a combo).

Forge's AI is a weak pilot of weak precons, with all four seats AI-controlled, including Kykar. The measured opponents
are probably slower and softer at hurting us than a human pod, and the sim's opponents were set by hand. Neither side is
the truth. The comparison says where the two disagree enough to matter: removal rate and Party Time's wipes and speed.

### Detail tables (generated, `python -m suite.profiles compare`)

#### brc_urza_s_iron_alliance  (sim stand-in: `arti`)

Sim parameters used: g1=0.7, g2=2.2, ev=0.4, fb=0.2, wipe=0.03, rem=0.1, ctr=0.03, combo=0.0, ct=99, gain=0

| metric | sim assumes | Forge measured (95% interval) |
|---|---|---|
| board power, own turn 3 | 2.1 | 1.5 (0.8 to 2.3) n=15 |
| board power, own turn 5 | 6.4 | 4.1 (3.0 to 5.3) n=15 |
| board power, own turn 8 | 12.4 | 21.8 (14.7 to 28.8) n=14 |
| board power, own turn 10 | 16.2 | 60.9 (18.9 to 102.9) n=8 |
| damage to Kykar, own turn 5 (model: unblocked, 1/3 of attacks) | 1.5 | 1.1 (0.0 to 2.7) |
| damage to Kykar, own turn 8 (model: unblocked, 1/3 of attacks) | 2.9 | 0.9 (0.0 to 2.3) |
| damage to Kykar, own turn 10 (model: unblocked, 1/3 of attacks) | 3.8 | 10.0 (0.0 to 33.6) |
| cumulative damage to Kykar by turn 5 | 3.5 | 1.5 |
| cumulative damage to Kykar by turn 8 | 10.8 | 4.7 |
| cumulative damage to Kykar by turn 10 | 17.9 | 15.0 |
| wipes per game (sim: wipe rate x own turns 5-10) | 0.18 | 0.00 (0.00 to 0.00) |
| targeted removal on us per game (sim: rem x 10 turns) | 1.00 | 0.13 (0.00 to 0.33) |
| counterspells per game (sim 'ctr' = chance to counter a key spell of ours, per opponent) | 0.03 | 0.00 (0.00 to 0.00) |
| life gain per own turn from turn 3 (sim 'gain') | 0 | 0.3 |
| P(kills Kykar by own turn 8 / 10 / 12). Sim: this opponent ALONE reaches 40 damage; Forge: this deck lands the last damage, with the other two opponents also hitting | 0% / 0% / 0% | 7% / 13% / 20% |
| extra draws / monarch draws per own turn | not modelled | 0.42 / 0.12 |

#### clb_party_time  (sim stand-in: `value`)

Sim parameters used: g1=0.6, g2=2.2, ev=0.3, fb=0.15, wipe=0.04, rem=0.12, ctr=0.04, combo=0.0, ct=99, gain=0

| metric | sim assumes | Forge measured (95% interval) |
|---|---|---|
| board power, own turn 3 | 1.8 | 2.5 (1.7 to 3.4) n=15 |
| board power, own turn 5 | 6.0 | 6.1 (4.0 to 8.1) n=15 |
| board power, own turn 8 | 11.9 | 18.1 (9.2 to 27.0) n=13 |
| board power, own turn 10 | 15.6 | 24.5 (17.0 to 32.0) n=12 |
| damage to Kykar, own turn 5 (model: unblocked, 1/3 of attacks) | 1.4 | 1.8 (0.0 to 3.6) |
| damage to Kykar, own turn 8 (model: unblocked, 1/3 of attacks) | 2.8 | 4.3 (0.0 to 9.7) |
| damage to Kykar, own turn 10 (model: unblocked, 1/3 of attacks) | 3.6 | 2.2 (0.0 to 6.9) |
| cumulative damage to Kykar by turn 5 | 3.2 | 2.6 |
| cumulative damage to Kykar by turn 8 | 10.2 | 15.1 |
| cumulative damage to Kykar by turn 10 | 17.0 | 19.8 |
| wipes per game (sim: wipe rate x own turns 5-10) | 0.24 | 0.53 (0.18 to 0.89) |
| targeted removal on us per game (sim: rem x 10 turns) | 1.20 | 0.13 (0.00 to 0.33) |
| counterspells per game (sim 'ctr' = chance to counter a key spell of ours, per opponent) | 0.04 | 0.07 (0.00 to 0.21) |
| life gain per own turn from turn 3 (sim 'gain') | 0 | 1.9 |
| P(kills Kykar by own turn 8 / 10 / 12). Sim: this opponent ALONE reaches 40 damage; Forge: this deck lands the last damage, with the other two opponents also hitting | 0% / 0% / 0% | 27% / 33% / 40% |
| extra draws / monarch draws per own turn | not modelled | 0.23 / 0.08 |

#### ltc_riders_of_rohan  (sim stand-in: `aggro`, Top-100 entry 'Eowyn/Aragorn' (aggro, 22.5% win rate): g1/g2 scaled by (22.5/25)^0.5)

Sim parameters used: g1=0.9486832980505138, g2=2.276839915321233, ev=0.3, fb=0.15, wipe=0.02, rem=0.11, ctr=0.0, burn=1, combo=0.0, ct=99, gain=0

| metric | sim assumes | Forge measured (95% interval) |
|---|---|---|
| board power, own turn 3 | 2.9 | 2.1 (1.3 to 2.8) n=15 |
| board power, own turn 5 | 7.3 | 5.3 (3.4 to 7.3) n=15 |
| board power, own turn 8 | 13.7 | 13.6 (10.1 to 17.2) n=14 |
| board power, own turn 10 | 17.8 | 20.9 (13.7 to 28.1) n=11 |
| damage to Kykar, own turn 5 (model: unblocked, 1/3 of attacks) | 2.0 | 0.2 (0.0 to 0.6) |
| damage to Kykar, own turn 8 (model: unblocked, 1/3 of attacks) | 3.5 | 0.8 (0.0 to 1.9) |
| damage to Kykar, own turn 10 (model: unblocked, 1/3 of attacks) | 4.5 | 1.7 (0.0 to 4.3) |
| cumulative damage to Kykar by turn 5 | 4.9 | 0.2 |
| cumulative damage to Kykar by turn 8 | 14.0 | 4.3 |
| cumulative damage to Kykar by turn 10 | 22.5 | 6.0 |
| wipes per game (sim: wipe rate x own turns 5-10) | 0.12 | 0.13 (0.00 to 0.33) |
| targeted removal on us per game (sim: rem x 10 turns) | 1.10 | 0.13 (0.00 to 0.33) |
| counterspells per game (sim 'ctr' = chance to counter a key spell of ours, per opponent) | 0.00 | 0.00 (0.00 to 0.00) |
| life gain per own turn from turn 3 (sim 'gain') | 0 | 0.1 |
| P(kills Kykar by own turn 8 / 10 / 12). Sim: this opponent ALONE reaches 40 damage; Forge: this deck lands the last damage, with the other two opponents also hitting | 0% / 0% / 8% | 0% / 7% / 7% |
| extra draws / monarch draws per own turn | not modelled | 0.40 / 0.27 |



## 5. Mapping profile -> sim parameters (implemented, opt-in)

Implemented in `suite/profiles/to_sim.py` (profile JSON -> the sim's parameter dict, each number with its source and an
ASSUMPTION flag) and `src/kykar_meas.py` (runs the normal `kykar_bonus.py` chain, then adds the pod "MEAS" when asked).
`opp_turn` and every other chain file are untouched, so default runs and the golden hashes are identical.

Run (from anywhere; the deck path is as for `kykar_bonus.py`):

    SIM_POD=MEAS python src/kykar_meas.py eval 5000 0 1 "decks/Kykar Flow.txt"     # only the measured pod
    python src/kykar_meas.py eval 5000 0 1 "decks/Kykar Flow.txt" --pod ALL          # TTS, Top100 and MEAS
    python -m suite.profiles.to_sim                                                  # print the mapping with sources
    python tests/suite/test_to_sim.py                                                # tests (offline)

Without `SIM_POD` / `--pod` the output is the same as `kykar_bonus.py`. The MEAS output line is
`MEAS [opponent model: measured, n=15]<TAB>label<TAB>win%`. The pod is always the same three decks (Urza, Party Time,
Riders), one seat each.

Final mapping (computed from `data/profiles/*.json`; `kind` = measured, derived or archetype stand-in; **every number is
flagged ASSUMPTION while n = 15 < 24**, per rule 4):

| param | rule | Urza | Party Time | Riders | notes |
|---|---|---|---|---|---|
| `g1` | power turn 3 / 3 | 0.511 | 0.844 | 0.689 | measured |
| `g2` | (power turn 8 - turn 3) / 5 | 0.000 | 3.109 | 2.315 | Urza: solved from the turn-5 constraint (>= 0) because it snowballs |
| `exp` | bisect so P(t) = P(t-1)(1+exp) + g2 reaches turn 8; only when power turn 8 > 3x turn 5 | 0.700 | not used | not used | Urza: 21.8 vs 4.1 (5.3x). Fit reached the turn-8 power (21.8) |
| `wipe` | wipes per game / (own turns - 4) | 0.000 | 0.079 | 0.022 | derived; the sim rolls it from round 5 |
| `rem` | removal on us per game / own turns | 0.0133 | 0.0124 | 0.0132 | ASSUMPTION: Forge's AI spreads removal over all opponents. The sim still scales it by `min(1.5, 0.5 + threat/10)` |
| `ctr` | per-game rate, only if >= 0.1 | 0 | 0 (rate 0.07) | 0 | below the 0.1 cut |
| `gain` | mean of life_gain curve turns 3..8 | 0.29 | 1.25 | 0.19 | Party Time is 1.25 here; the 1.9 in section 4 averages over more turns, and the late turns dominate (4.9 at turn 8) |
| `burn` | targeted effects on Kykar per game / own turns | 0 | 0 | 0 | none measured |
| `combo`, `ct` | only for a real combo | 0, 99 | 0, 99 | 0, 99 | none of the three has one |
| `ev`, `fb` | archetype stand-in (not in the replay events) | 0.40, 0.20 | 0.30, 0.15 | 0.30, 0.15 | ASSUMPTION: arti, value, aggro |

Not applied (the sim cannot take them without editing `opp_turn`, so they are listed in each deck's `not_applied`):
- growth noise: measured sd/mean at turn 8 is 0.56 / 0.81 / 0.45, the sim hard-codes 0.4;
- first wipe round: Party Time's first wipe is own turn 4, Riders 6; the sim fixes round 5;
- wipe damage to us (`wipe_creatures_lost.kykar_mean`): the sim's `wipe()` is unchanged;
- monarch and extra draws (0.08 to 0.27 and 0.23 to 0.42 per own turn): `opp_turn` does not model them.

Rules applied (from the earlier proposal):
1. Output prints "opponent model: measured, n=15" next to the MEAS win rate.
2. The power curve is used, not Forge's damage. The sim's attack-target logic decides who is hit.
3. Removal and wipes on the opponents are NOT added on top (measured power already includes them).
4. Until n >= 24 games per deck every profile-driven number stays flagged ASSUMPTION.
5. Goldfish curves are still not available (section 6).

Reading a MEAS result: Forge's AI is a weak pilot, spreads removal across the pod and rarely attacks Kykar early, so the
measured pod is expected to be softer than a human table. It is not a replacement for the archetype pods; it is one more
data point with a known bias.

## 6. What was not done

- **Goldfish runs (optional step 3): not done.** The three decks were not re-run alone. `forge/phase0.js` drives four AI
  seats and the repo copy has no Java server (`RecServer.java` is only the recorder; the engine and image setup live on
  the owner's PC under the original `Decks/sims/forge/` tree). A passive-opponent goldfish run needs a modified server
  or a deck-less passive seat and a new event recorder, which is more than the 30 minute setup limit, so it was skipped
  and no containers were started. Without it the profiles show pod-pressured numbers only.
- **Evasive share and blocked-flier share:** `damage_player` events have no keyword data.
- **Tutor/combos and mana spent:** not in the events (see `forge/replay/SCHEMA.md` MISSING_FIELDS).
- **Removal "on our permanents" counts targeted casts only.** Wipes and edicts are in the wipe count. Removal cast while
  Kykar's seat was already eliminated cannot appear.
- **Kill attribution** gives the kill to whoever dealt the last damage to Kykar before his life reached 0. Life lost
  without a damage event (Forge life-loss effects, pay-life costs) is not attributed.
- **Single image and single Kykar list:** all 15 games used `kykar_flow_base_0929` in the Kykar seat, driven by the AI.
  Kykar's own board (blockers) affects every opponent's damage.
