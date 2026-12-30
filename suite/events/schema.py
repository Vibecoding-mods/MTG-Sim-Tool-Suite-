"""The common per-game event format ("suite-events/1"). Human-readable description: docs/EVENTS.md.

A game is one plain dict (JSON-safe). `validate(game)` returns a list of problems ([] = fine).
Rule for converters: never invent a value. Unknown = None, and the reason goes into game["missing"].
"""
SCHEMA = "suite-events/1"

# type -> what `seat` means for it, and the fields that must be present (value may be None when the source does not know it)
TYPES = {
    "turn_begin":  ("whose turn starts", ()),
    "mulligan":    ("who mulliganed", ()),
    "draw":        ("who drew", ("card",)),
    "land":        ("who played the land", ("card",)),
    "cast":        ("who cast the spell", ("card", "countered")),
    "ability":     ("who activated it", ("card",)),
    "trigger":     ("who controls it", ("card",)),
    "resolve":     ("controller if known", ("card",)),
    "tutor":       ("whose library was searched", ("card", "to", "cause")),
    "token":       ("who got the token(s)", ("card", "amount")),
    "attack":      ("attacking seat", ("attackers",)),
    "block":       ("defending seat", ("blocks",)),
    "damage":      ("player who took it", ("amount", "combat", "source")),
    "damage_card": ("controller of the damaged card if known", ("card", "amount", "source")),
    "life":        ("whose life changed", ("old", "new")),
    "zone_move":   ("owner of the card", ("card", "from", "to")),
    "sacrifice":   ("who sacrificed", ("card", "amount")),
    "discard":     ("who discarded", ("card",)),
    "counters":    ("controller of the card, or the player", ("card", "old", "new")),
    "attach":      ("controller if known", ("card",)),
    "scry":        ("who scried", ()),
    "shuffle":     ("unknown", ()),
    "interaction": ("player it was aimed at (sim only: removal / wipe / combo attempts)", ("kind", "result")),
}
# on every event. turn = count of all players' turns (0 = before the game); active = whose turn; seat_turn = that player's own turn number;
# actor = seat that caused it (None = unknown); src = index in the source's own event list (None = added by the converter);
# inferred = True when the converter worked the event out from before/after states instead of reading it.
COMMON = ("i", "type", "turn", "active", "seat_turn", "phase", "seat", "actor", "src", "inferred")
GAME_FIELDS = ("schema", "source", "game_id", "hero_seat", "seats", "first_seat", "winner_seat", "hero_won", "end_cause",
               "turns", "events", "states", "missing", "not_converted", "source_event_count")
STATE_FIELDS = ("seat", "life", "lost", "hand_size", "library_size", "graveyard_size", "lands", "creatures", "creature_tokens",
                "total_power", "permanents")      # permanents = nonland permanent names incl. the commander and creature cards, no tokens


def event(i, type_, turn, active, seat_turn, seat, src, phase=None, actor=None, inferred=False, **extra):
    e = {"i": i, "type": type_, "turn": turn, "active": active, "seat_turn": seat_turn, "phase": phase, "seat": seat,
         "actor": actor, "src": src, "inferred": inferred}
    e.update(extra)
    return e


def own_turns(game, seat=None):
    """{global turn: own turn number of `seat`} (default: the hero), counted from the turns list"""
    seat = game["hero_seat"] if seat is None else seat
    out = {}
    for t in game["turns"]:
        if t["seat"] == seat:
            out[t["turn"]] = len(out) + 1
    return out


def validate(game):
    bad = [f"game field missing: {k}" for k in GAME_FIELDS if k not in game]
    if bad:
        return bad
    if game["schema"] != SCHEMA:
        bad.append(f"schema is {game['schema']!r}, expected {SCHEMA!r}")
    n = len(game["seats"])
    last = 0
    for pos, e in enumerate(game["events"]):
        where = f"event {pos}"
        miss = [k for k in COMMON if k not in e]
        if miss:
            bad.append(f"{where}: missing {miss}")
            continue
        if e["type"] not in TYPES:
            bad.append(f"{where}: unknown type {e['type']}")
            continue
        miss = [k for k in TYPES[e["type"]][1] if k not in e]
        if miss:
            bad.append(f"{where} ({e['type']}): missing {miss}")
        if e["i"] != pos:
            bad.append(f"{where}: index is {e['i']}")
        if e["turn"] < last:
            bad.append(f"{where}: turn goes back from {last} to {e['turn']}")
        last = e["turn"]
        for k in ("seat", "actor"):
            if e[k] is not None and not 0 <= e[k] < n:
                bad.append(f"{where}: {k} {e[k]} out of range")
    for s in game["states"]:
        if len(s["players"]) != n:
            bad.append(f"state turn {s['turn']}: {len(s['players'])} players")
        for p in s["players"]:
            miss = [k for k in STATE_FIELDS if k not in p]
            if miss:
                bad.append(f"state turn {s['turn']} seat {p.get('seat')}: missing {miss}")
    return bad
