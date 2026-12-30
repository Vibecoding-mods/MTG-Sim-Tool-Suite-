# Opponent profile schema (`profile/1`)

One JSON file per opponent deck: `data/profiles/<deck_id>.json`. Produced by `python -m suite.profiles measure`,
checked by `suite.profiles.profile.validate_profile`. All measured numbers carry their sample size.

## Number types
- **stat**: `{"n", "mean", "sd", "lo", "hi"}`. Mean, sample standard deviation and 95% t-interval of the mean
  (clipped at 0 for counts and power). `n` = games that contribute. `n=1` gives sd/lo/hi = null; `n=0` gives all null.
- **prop**: `{"k", "n", "p", "lo", "hi"}`. k of n games, Wilson 95% interval.

## Top level
| field | meaning |
|---|---|
| `schema` | `"profile/1"` |
| `deck_id`, `deck_label`, `commander` | deck name (without the `precons/` prefix) and its commander |
| `source` | `{kind: "forge_pod_replay", replay_dir, seeds:[...], forge_image, pilot}` which games it came from |
| `n_games` | games the deck appeared in |
| `turns` | `[1..12]`, the OWN-turn numbers the curves index (entry i = own turn i+1) |
| `curves` | the five required per-turn curves, each a list of 12 stats |
| `curves_extra` | `damage_total`, `life_gain` (same shape) |
| `rates` | see below |
| `limits` | plain-language list of what the numbers do not mean |
| `confidence` | `measured` (from Forge) or `template` (converted sim archetype, not used yet) |

## Curves (own turn 1..12; a seat counts for turn k only if it reached turn k and had not lost)
| name | definition |
|---|---|
| `creature_power` | sum of power of the seat's creatures at the end of its own turn k (tokens included) |
| `damage_to_kykar` | damage dealt to the Kykar seat by sources this seat owns, from the start of own turn k to the start of own turn k+1 (combat and non-combat) |
| `spells_cast` | spells (not abilities or triggers) cast by the seat in the same window |
| `lands` | lands on the battlefield at the end of own turn k |
| `life` | life total at the end of own turn k |
| `damage_total` | like `damage_to_kykar` but to every player |
| `life_gain` | positive life changes of the seat in the window |

## Rates
| name | type | definition |
|---|---|---|
| `wipes_per_game` | stat | casts/abilities whose text destroys or exiles all creatures/permanents, damages each creature, or makes each player keep a number/party (Austere Command counts even if only artifacts were chosen) |
| `wipes_hitting_3plus_creatures_per_game` | stat | the same, counting only wipes that removed at least 3 creatures/permanents (all seats) |
| `wipe_first_own_turn` | `{values, min, median}` | own turn of the first wipe, per game that had one |
| `wipe_creatures_lost` | `{n_wipes, all_mean, kykar_mean}` | permanents that left the battlefield because of a wipe, all seats and Kykar's seat |
| `removal_on_us_per_game` | stat | casts/abilities that target a card the Kykar seat owns or controls |
| `counterspells_per_game` | stat | casts/abilities whose text starts `Counter target ... spell/ability` |
| `extra_draws_per_own_turn` | stat | non-draw-step draws (cards drawn by effects, includes monarch) per own turn, per-game ratio |
| `monarch_draws_per_own_turn` | stat | "The Monarch" end-step draw triggers per own turn |
| `commander_damage_to_kykar_per_game` | stat | damage dealt to Kykar's seat by the deck's commander |
| `player_targeted_effects_on_kykar_per_game` | stat | casts/abilities/triggers naming the Kykar seat as a target (drain-style effects) |
| `own_turns_played` | stat | turns the seat took in the game |
| `kill_kykar_by_8/10/12` | prop | games where the deck dealt the last damage before Kykar's life hit 0 and had taken at most N own turns by then |
| `eliminated` | prop | games where the deck's seat was eliminated |
| `any_wipe`, `any_removal_on_us` | prop | games with at least one |
| `killed_kykar_own_turns` | list | own-turn numbers of those kills |

## Not in the schema (not measurable from the replay)
Evasive share, share of our fliers blocked, mana spent, which spells were countered, life loss without a damage event.
