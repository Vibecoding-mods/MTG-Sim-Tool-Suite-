# All-cards Forge vs Python-sim audit: shared schema (2026-12-29)

Goal: for every non-basic card in `decks/kykar_flow.txt`, run the SAME scripted scenario in (a) the real Forge engine and (b) the Python sim, record the same measurements, and diff them.

## Boards (see boards.json)
- `bare`: 10 lands (4 Island, 3 Mountain, 3 Plains) on the battlefield, the tested card in hand. Nothing else. Opponent seat (player-1) = passive AI with 40 life.
- `engine`: the 10 lands + Kykar, Wind's Fury + Impact Tremors + Monastery Mentor on the battlefield, tested card in hand.
- `engine_wiz`: engine + Harmonic Prodigy + Arcane Adaptation (creature type Wizard) on the battlefield.

## Scenario
Cast the tested card from hand in main phase 1 (pay with auto mana, X = largest affordable, first/only legal target or mode, creature type choice = "Wizard"), let the stack resolve fully, answering any prompts with the first legal option, then stop BEFORE combat. Permanents/lands/creatures are not cast; for those just cast/play them and let triggers resolve.

## Result record (one JSON object per line; both sides write the same keys)
```
{"card": "Name", "board": "bare|engine|engine_wiz", "side": "forge|sim", "ok": true,
 "oppLife": <total life lost by player-1 (positive number)>, "myLife": <my life change>,
 "creaturesDelta": <change in number of creatures I control incl. tokens>,
 "permanentsDelta": <change in nonland permanents I control>,
 "handDelta": <hand size change counting the cast card leaving hand>,
 "libDelta": <library size change (negative = drew/fetched)>,
 "gyDelta": <graveyard size change>, "exileDelta": <exile size change>,
 "tokens": {"Spirit": n, "Monk": n, ...}  // optional, names of tokens created
 "note": "free text, e.g. prompt that could not be answered"}
```
Failures: `ok:false` with `note` (never silently drop a card).

## Files (all under forge/audit/)
- `cards.json`: the card list (names exactly as in Kykar Flow.txt, front-face name for MDFC Sink-style cards; Forge fuzzy-matches typos, so ALWAYS check the resolved name).
- `forge_results.jsonl`: Forge side. `sim_results.jsonl`: Python-sim side.
- `diff_report.md`: merged table + mismatches.
