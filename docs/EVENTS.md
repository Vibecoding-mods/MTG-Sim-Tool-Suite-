# One event format for Forge games and sim games (`suite-events/1`)

Both recorders are converted to the same per-game structure, so one set of reports reads both.

| File | What it does |
|---|---|
| `suite/events/schema.py` | The format and `validate(game)` (returns a list of problems, `[]` = fine) |
| `suite/events/from_forge.py` | Converts `forge/replay/game_*.json` (`replay/1`) |
| `suite/events/from_sim.py` | Runs the real sim through `src/kykar_trace.py` and converts its record |
| `suite/reports/` | Group statistics, loss causes, comparison report |
| `tests/suite/test_events.py` | Tests |

```bash
python -m suite.reports compare --forge forge/replay --sim-games 500
```

Run it from the repo folder. It prints a short summary and writes `results/report.md` (git-ignored). About 5 seconds for 500 sim games.
Options: `--pod TTS|Top100`, `--deck LIST`, `--out FILE`. The default sim deck is `forge/replay/kykar_base_0929.txt`, the list the recorded games were played with.

## Rules

1. **Nothing is invented.** A value the source does not have is `None`, and the reason is listed in `missing`.
2. **Nothing is dropped silently.** Each Forge event becomes exactly one event. Each sim event becomes one or more events, or is counted in `not_converted` with a reason. An unknown event kind stops the conversion.
3. **Worked-out events are marked.** `inferred: true` means the converter found it by comparing before and after, not by reading an event.

## A game

| Field | Meaning |
|---|---|
| `schema`, `source`, `game_id` | `suite-events/1`, `forge` or `sim`, a label |
| `hero_seat` | Our seat (the Kykar deck) |
| `seats[]` | `seat, deck, commander, opening_hand, mulligans` |
| `first_seat`, `winner_seat`, `hero_won`, `end_cause` | Result. `end_cause` is the source's own text for our loss |
| `turns[]` | `turn, seat, seat_turn` for every turn that began |
| `events[]`, `states[]` | See below |
| `missing[]` | `field, why`: what this source cannot tell |
| `not_converted` | `{kind: {count, why}}` |
| `source_event_count` | Events in the source record |

## Every event

| Field | Meaning |
|---|---|
| `i`, `src` | Position here, and position in the source's own list |
| `type` | See the next table |
| `turn` | Count of all players' turns (0 = before the game) |
| `active`, `seat_turn` | Whose turn it is, and that player's own turn number |
| `seat` | The seat it happens to or belongs to |
| `actor` | The seat that caused it, `None` if unknown |
| `phase` | Forge's phase name, `None` in the sim |
| `inferred` | See rule 3 |

Forge fields without a place in this format are kept in `raw`.

| Type | Important fields | Forge | Sim |
|---|---|---|---|
| `turn_begin`, `mulligan` | | yes | yes (our mulligans only) |
| `draw` | `card, cause` | yes | our cards, no cause |
| `land` | `card` | yes | ours |
| `cast` | `card, countered, commander` | yes | ours |
| `ability`, `trigger`, `resolve` | `card, desc` | yes | no |
| `tutor` | `card, to, cause` | yes | ours |
| `token` | `card, amount, power, cause` | one event per token | one event per batch (`amount`), no exact name |
| `attack` | `attackers` | yes | ours, `attackers` is `None` |
| `block`, `damage_card` | | yes | no |
| `damage` | `amount, combat, source` (`seat` = player hit) | yes | yes; `combat` and `source` are `None` for damage by opponents |
| `life` | `old, new` | every change | one total per player and turn for changes no `damage` event explains |
| `zone_move` | `card, from, to, cause, how` | yes | removal, wipes, exile, reanimation |
| `sacrifice`, `discard` | `card, amount` | yes | Spirits for mana; our discards |
| `counters`, `attach`, `scry`, `shuffle` | | yes | no |
| `interaction` | `kind, result` | no | removal, wipe and combo attempts against us, and whether we answered |

`tutor` means a real library search. Digging (Confounding Riddle), scrying and mill stay `zone_move`.

`countered` in Forge is worked out from the record: the spell left the stack because of another card's `[Counter]` effect. Forge has no counter event.

## End-of-turn states

`states[]` has `turn, active, seat_turn, players[]`. Each player: `seat, life, lost, hand_size, hand, library_size, graveyard_size, lands, creatures, creature_tokens, total_power, permanents`.
`permanents` lists nonland cards, no tokens. The turn in which the game ends has no state in either source. For sim opponents only `life` and `lost` are known.

## How the sim is recorded

`kykar_trace.py` records decisions, but no tokens and no damage by source. `from_sim.py` therefore adds four read-only wrappers in its child process (`Game.tokens`, `hurt`, `our_turn`, `opp_turn`). They only compare the state before and after. `check=True` plays each game a second time without recording and stops if any result differs; the tests use it. Nothing in `src/` is changed.

About 6% of the sim's casts are inferred, because parts of the sim play cards without going through `Game.cast` (for example the Dollmaker's Shop door).

## Loss causes

Rules are in `suite/reports/loss_cause.py` and are the same for both sources. All causes that apply are listed; the main cause is the first in this order.

| Order | Cause | Rule |
|---|---|---|
| 1 | Stuck on lands | 3 or fewer lands at the end of our turn 5 |
| 2 | Kykar not cast by turn 6 | First cast after our turn 6, or never |
| 3 | Board wiped | One opposing effect took 3+ of our nonland permanents in a turn, and no later turn ended with as many creatures as before |
| 4 | Key piece lost | The commander or an engine card was countered, removed or died, and was not on the battlefield when we died |
| 5 | No win condition | None was in the opening hand, drawn, tutored or cast |
| 6 | Commander damage | The source says so, or one commander dealt us 21+ combat damage |
| 7 | Other ending | Combo, empty library, our own life payments, turn limit |
| 8 | Raced | None of the above |

The card lists (win conditions, key pieces) are in `suite/reports/deck_info.py`. They are specific to the Kykar deck. The order is a choice: a different order changes the main cause, but not the "any" column.

## Limits when comparing

- Forge opponents are three precons played by Forge's AI; sim opponents are abstract. The pilot is different too. A gap is a place to look, not proof of a sim bug.
- 15 Forge games is few. The report marks a gap `clear` only at 3 standard errors, and compares a turn only if 8 or more games of each source reached it.
- Commander damage cannot appear in the sim.
- Free instants and sorceries from Improvisation Capstone, copies and flashback casts are missing in the sim, so its Capstone pairs are too low.
- In the sim, creature tokens are counts of bodies; a few cards that the sim models as a body are included.
- Cards are never ranked by win rate.
