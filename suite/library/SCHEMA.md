# Card library record schema

Cache: `data/card_library.json` = `{"version": 1, "cards": {<canonical name>: record}}`.
Access through `suite.library.CardLibrary` (`get`, `has`, `all_names`, `add_from_scryfall`).
`get()` is case-insensitive and accepts the full `A // B` name, the front face, the back face, or a split half.

| Field | Type | Notes |
|---|---|---|
| name | str | Scryfall name; `A // B` for multi-face cards |
| layout | str | normal, split, modal_dfc, transform, adventure, ... |
| mana_cost | str | `{2}{U}`; multi-face with no top-level cost: faces joined by ` // ` |
| cmc | float | Scryfall mana value |
| type_line | str | top-level type line (`A // B` for multi-face) |
| oracle_text | str | multi-face: face texts joined by ` // ` |
| faces | list | always present (1 entry for single-face): `{name, mana_cost, type_line, oracle_text, power, toughness, colors}` |
| colors | list | letters WUBRG |
| color_identity | list | letters WUBRG |
| produced_mana | list | letters WUBRGC (empty if none) |
| keywords | list | Scryfall keywords |
| power, toughness, loyalty | str or null | strings as printed (may be `*`) |
| legalities_commander | str | legal, not_legal, banned, restricted |
| game_changer | bool | Scryfall game_changer flag |
| scryfall_id | str | |
| is_land | bool | front face is a Land (MDFC spell//land is False) |
| is_creature | bool | front face is a Creature |
| is_commander_legal | bool | legal or restricted |

Missing values are `""` for strings, `[]` for lists, `null` for power/toughness/loyalty.
