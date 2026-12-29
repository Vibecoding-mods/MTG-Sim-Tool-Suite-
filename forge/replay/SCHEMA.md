# Forge replay record format (schema "replay/1")

One file per game: `game_<seed>.json` (seeds 400-414). Produced by `forge/record.js` + `forge/replay/RecServer.java`.
Side files per game: `game_<seed>.rawlog.json` (the engine's own final-snapshot event log, untouched), `game_<seed>.forgelog.txt`
(Forge's text game log, newest line first, `TYPE|message`). `INDEX.json` lists all games. `record_results.jsonl` is the run log.

## How it was captured (important for trust)
The stock harness gives only a final snapshot whose event log has NO card names for draws, no casts, no abilities, no attacks, no turn
numbers, and drops eliminated players' cards. So `RecServer.java` (a copy of HeadlessGameServer, nothing in mtg-tts edited) subscribes to
the live Forge GameEvent bus inside the container and records every event as it happens, reading real card names from the live game
objects. Seat names are `S0..S3` (= `player-0..3`). The game is still all-AI, same decks and rules as phase3. Seeds only label games
(the engine does not reproduce a game from its seed).

## Top level
| field | meaning |
|---|---|
| schema, game, seed, image, recorded_at, wall_seconds | metadata |
| kykar_seat | seat (0-3) of the Kykar deck (= game index mod 4) |
| seat_decks | deck id per seat |
| first_player_seat | seat that took global turn 1 |
| winner | `{seat, deck_id, is_kykar}` |
| final_turn | global turn number at game end (Forge's own lastTurnNumber) |
| eliminated | `[{seat, turn, seat_turn}]` first end-of-turn state at which that seat was lost (so up to one turn late) |
| outcome_strings | Forge's end-of-game strings |
| seats | per seat, see below |
| turns | `[{turn, seat, seat_turn}]` every turn that began |
| events | ordered action list, see below |
| turn_states | end-of-turn state, see below |
| token_summary | tokens grouped by (turn, card, controller, cause, power) with `count` |
| event_type_counts, recorder_errors, non_play_events_before_turn1 | diagnostics |

Turn numbers: `turn` = global turn (every player's turn counts 1, so about 4 per round); `seat_turn` = that seat's own turn count;
`active` = whose turn it is. For events before turn 1 (mulligans) turn = 0, active = -1.

## seats[]
`seat, deck_id, deck_label, commander, is_kykar, opening_hand` (names, after mulligans; read at the start of turn 1),
`opening_hand_size, opening_library_size, mulligan_events` (count of mulligan events seen; Commander has a free first mulligan, so hand size may be 6 or less),
`draws[]` = every card drawn in order: `{n, card, card_id, turn, seat_turn, active, phase, cause, kind}` where `kind` is
`draw_step` (cause null) or `effect` (cause = the spell/ability that drew it). Opening-hand cards are not in `draws`.

## events[] (one object each, ordered; `i` = index)
Common fields on every event: `i, type, turn, active, seat_turn, phase` (Forge phase name: UNTAP, UPKEEP, DRAW, MAIN1, COMBAT_BEGIN,
COMBAT_DECLARE_ATTACKERS, COMBAT_DECLARE_BLOCKERS, COMBAT_FIRST_STRIKE_DAMAGE, COMBAT_DAMAGE, COMBAT_END, MAIN2, END_OF_TURN, CLEANUP).

| type | extra fields |
|---|---|
| `turn_begin` | `player` |
| `mulligan` | `seat` |
| `land_played` | `seat, card, card_id` (the land drop; the matching zone_move Hand->Battlefield is also logged) |
| `cast` | `kind` = `spell` / `ability` (activated) / `trigger`; `seat` (who controls it), `card` (source card), `card_id`, `cmc`, `commander` (bool), `desc` (ability/spell text, cut to 240), `stack_index`, `targets_desc`, `target_cards` (["Name#id"]), `target_players` ([seat]) |
| `resolved` | `card, fizzled, desc` |
| `zone_move` | `card, card_id, from, to` (Library, Hand, Battlefield, Graveyard, Exile, Command; Stack destinations are not logged, the cast event covers them), `owner, controller, token, power/toughness` (creatures entering battlefield), `how` (`sacrificed`, `destroyed`, `discard`, `mill`), `draw` (bool, only Library->Hand), `cause` (spell/ability resolving or cost being paid, e.g. `Angel of the Ruins [ChangeZone]`, `cost of X (Sacrifice)`), `action` (derived class: draw, tutor_to_hand, tutor_to_battlefield, mill, exile_from_library, discard, sacrifice, destroyed, dies_or_to_graveyard, exiled_from_battlefield, bounce, put_onto_battlefield_from_hand, reanimate, regrowth, to_command_zone, spell_resolved_to_battlefield, spell_resolved_to_graveyard, other_move). A tutor is `action` tutor_* (library move that is not a draw). |
| `token_created` | like zone_move (from null to Battlefield) with `power, toughness, controller, cause`; one event per token (use `token_summary` for counts) |
| `attackers` | `seat`, `declared: [{defender_seat | defender_card, attackers:[{card, card_id, power, token}]}]` (empty list = no attack) |
| `blockers` | `defender_seat`, `blocks:[{attacker, blocker}]` (key/value order from the engine multimap: key = attacker, value = blocker, per the engine's own toString) |
| `damage_player` | `target_seat, amount, combat, infect, source, source_id, source_owner, source_token` |
| `damage_card` | `target, target_id, target_owner, amount, dtype, source, source_owner` (combat damage to creatures and noncombat) |
| `life` | `seat, old, new` |
| `counters` | `card, card_id, controller, ctype, old, new, cause` (+1/+1, loyalty, etc.) |
| `player_counters` | `seat, ctype, old, amount` |
| `attach` | `card, new_target` |
| `scry` | `seat, to_top, to_bottom` |
| `shuffle` | `cause` |

Removal / counterspells appear as `cast` (the spell) + `resolved` + the resulting `zone_move` (cause names the spell) or a `cast` with
`target_cards`; there is no separate "counter" event type (a countered spell shows as a spell `cast` whose card then moves Stack->Graveyard with no matching `resolved`).

Engine ids: events with `card_id` (Forge internal id) also carry `card_engine_id` (`engine-card-N`, the id used by `game_<seed>.rawlog.json`) when the engine assigned one
(absent for tokens that left play before the end and for hidden-zone cards that never became visible). `source_engine_id` / `target_engine_id` likewise.

## turn_states[] (state after each turn's cleanup)
`{turn, active, seat_turn, players:[...]}` with one entry per seat (all four, index = seat):
`seat, life, lost, hand_size, hand (names), graveyard_size, library_size, exile_size, lands, lands_tapped, lands_untapped,
mana_sources_untapped` (untapped permanents with a mana ability, excluding summoning-sick creatures; a COUNT of sources, not mana amount),
`creatures, creature_tokens, total_power` (sum of current power of creatures), `creature_list:[{name,p,t,token,tapped}]`,
`noncreature_permanents:[{name,token}]` (non-land, non-creature), `commanders:[{name, zone, casts}]`.
State is taken at the end-of-turn event, so lands are mostly TAPPED/untapped as left by the active player, and the final turn has no
turn_state (the game ends mid-turn). Untap happens at the owner's next turn, so "untapped" for a non-active seat is its post-own-turn state.

## MISSING_FIELDS (not provided by the engine events / not derivable)
See the write-up report; summary:
- Mana actually spent per spell, and mana pool amounts: not recorded (only tapped/untapped land counts and untapped source counts).
- Mana tapping events (taps are visible only through the tapped counts in turn_states).
- Which specific cards were countered (no counter event); spells that never resolve are inferred from cast without resolved.
- The *choice* behind modal / "may" decisions (only outcomes appear).
- Library order, scry/ponder card identities (only counts for scry).
- Triggered abilities that do not use the stack (state triggers handled inline) and replacement effects (only the `cause` hint on moves).
- Opponent decklists' card order / shuffling (draws are recorded in order, but library contents beyond what was drawn are not).
- Combat damage assignment among blockers beyond the damage_card events; first-strike vs regular damage is told only by `phase`.
- Exact `eliminated` turn: taken from end-of-turn states (a seat that dies mid-turn shows lost at that turn's end state).
- Turn 0 / setup moves (deck shuffling, commander to command zone) are intentionally not logged (`non_play_events_before_turn1` counts what was skipped).

## Verification done
- Every raw-log move that has a card id (1098 across the 15 games) is also present in the recorder with the same from/to (1098/1098, `crosscheck.py`).
- 5 random events per game compared by hand against raw log / Forge text log: `verify_output.txt` (`verify.js`).
- Kykar won 5 of these 15 (seats varied 0-3), so this is a sample for conformance, not a win-rate estimate.
