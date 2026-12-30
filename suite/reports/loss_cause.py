"""Why did we lose? One rule per cause, the same for Forge and sim games, read only from events and end-of-turn states.

Every cause that applies is listed; `primary` is the first one in ORDER (earliest root problem first). They describe what went wrong in the
game; they do not prove that the game would have been won otherwise.

| cause                 | rule |
| stuck_on_lands        | at most 3 lands on the battlefield at the end of our own turn 5 |
| no_kykar_by_6         | our commander was not cast on or before our own turn 6 (or never, if we died earlier) |
| board_wiped           | one opposing effect took 3+ of our nonland permanents in one turn, and no later turn ended with as many creatures as before it |
| key_piece_lost        | a KEY_PIECE (commander or engine card) was countered, removed or died, and it was not on the battlefield when we died |
| no_win_condition      | no WIN_CONDITION card was in the opening hand, drawn, tutored or cast |
| commander_damage      | the source says so, or one commander dealt us 21+ combat damage |
| other_ending          | combo, empty library, our own life payments, or the turn limit |
| raced                 | none of the above: our plan was running and an opponent was faster |
"""
import collections

from suite.events.schema import own_turns
from .deck_info import KEY_PIECES, WIN_CONDITIONS, canon

ORDER = ["stuck_on_lands", "no_kykar_by_6", "board_wiped", "key_piece_lost", "no_win_condition", "commander_damage", "other_ending", "raced"]
LABEL = {"stuck_on_lands": "Stuck on lands (3 or fewer on turn 5)", "no_kykar_by_6": "Kykar not cast by turn 6", "board_wiped": "Board wiped and never rebuilt",
         "key_piece_lost": "Key piece countered or removed, not back in time", "no_win_condition": "Never found a win condition",
         "commander_damage": "Killed by commander damage", "other_ending": "Combo, empty library, own life payments or turn limit",
         "raced": "Raced: an opponent was simply faster"}
LAND_TURN, LAND_MAX, KYKAR_TURN, WIPE_MIN = 5, 3, 6, 3


def _hero(state, g):
    return state["players"][g["hero_seat"]]


def lands_on_turn(g, n):
    own = own_turns(g)
    for s in g["states"]:
        if s["active"] == g["hero_seat"] and own.get(s["turn"]) == n:
            return _hero(s, g)["lands"]
    return None


def commander_first_cast(g):
    """our own turn count when the commander was first cast (countered or not), or None"""
    me, own = g["hero_seat"], own_turns(g)
    for e in g["events"]:
        if e["type"] == "cast" and e["seat"] == me and e.get("commander"):
            return max([n for t, n in own.items() if t <= e["turn"]], default=0)
    return None


def _own_cards(g):
    return {canon(e["card"]) for e in g["events"] if e["seat"] == g["hero_seat"] and e["type"] in ("cast", "land")}


def losses_of_permanents(g):
    """our nonland-permanent losses that we did not cause: [(event, cause card or '')]"""
    me, own, out = g["hero_seat"], _own_cards(g), []
    for e in g["events"]:
        if e["type"] != "zone_move" or e["seat"] != me or e.get("from") != "Battlefield" or e.get("to") == "Battlefield":
            continue
        cause = (e.get("cause") or "").split(" [")[0]
        if (cause and canon(cause) in own) or cause.startswith("cost of"):
            continue
        out.append((e, cause))
    return out


def wipes(g):
    """[(turn, permanents lost, creatures at the end of the turn before)]"""
    me = g["hero_seat"]
    groups = collections.Counter()
    for e, cause in losses_of_permanents(g):
        if not cause:                                        # died without a named effect: damage. Ignore combat and our own turn.
            if e["active"] == me or (e.get("phase") or "").startswith("COMBAT"):
                continue
        groups[(e["turn"], cause)] += e.get("amount") or 1
    out = []
    for (turn, _), n in sorted(groups.items()):
        if n >= WIPE_MIN:
            before = [_hero(s, g)["creatures"] for s in g["states"] if s["turn"] < turn]
            out.append((turn, n, before[-1] if before else 0))
    return out


def on_board_at_end(g):
    """our nonland permanents when the game ended: last end-of-turn state plus what the final turn changed"""
    me = g["hero_seat"]
    last = g["states"][-1] if g["states"] else None
    names = {canon(n) for n in _hero(last, g)["permanents"]} if last else set()
    for e in g["events"]:
        if e["seat"] != me or (last and e["turn"] <= last["turn"]):
            continue
        if e["type"] == "cast" and not e["countered"] and g["source"] == "sim":
            names.add(canon(e["card"]))                      # the sim has no separate "entered the battlefield" event
        elif e["type"] in ("zone_move", "sacrifice"):
            if e.get("to") == "Battlefield":
                names.add(canon(e["card"]))
            elif e.get("from") == "Battlefield":
                names.discard(canon(e["card"]))
    return names


def key_pieces_lost(g, keys=KEY_PIECES):
    me = g["hero_seat"]
    hit = {canon(e["card"]) for e, _ in losses_of_permanents(g)}
    hit |= {canon(e["card"]) for e in g["events"] if e["type"] == "cast" and e["seat"] == me and e["countered"]}
    return sorted((hit & set(keys)) - on_board_at_end(g))


def cards_seen(g):
    me = g["hero_seat"]
    seen = {canon(c) for c in g["seats"][me]["opening_hand"] or []}
    return seen | {canon(e["card"]) for e in g["events"] if e["seat"] == me and e["type"] in ("draw", "tutor", "cast") and e["card"]}


def commander_damage(g):
    """most combat damage one opposing commander dealt us"""
    me, tot = g["hero_seat"], collections.Counter()
    for e in g["events"]:
        if e["type"] == "damage" and e["seat"] == me and e["combat"] and e["actor"] not in (None, me):
            if e["source"] == g["seats"][e["actor"]]["commander"]:
                tot[(e["actor"], e["source"])] += e["amount"]
    return max(tot.values(), default=0)


def ending(g):
    """how the last point was lost: commander damage / attack / burn or drain / combo / empty library / own life payments / turn limit / life loss"""
    c = (g["end_cause"] or "").lower()
    if "general" in c or "commander" in c or commander_damage(g) >= 21:
        return "commander damage"
    for word, name in (("combo", "combo"), ("deck", "empty library"), ("draw from an empty", "empty library"), ("pain", "own life payments"), ("timeout", "turn limit")):
        if word in c:
            return name
    if c.startswith("combat"):
        return "attack"
    me = g["hero_seat"]
    hits = [e for e in g["events"] if e["type"] == "damage" and e["seat"] == me]
    if hits:
        return "attack" if hits[-1]["combat"] else "burn or drain"
    return "life loss"


def classify(g, keys=KEY_PIECES, wincons=WIN_CONDITIONS):
    """None if we won, else {"primary", "causes", "ending", "detail"}"""
    if g["hero_won"]:
        return None
    causes, detail = set(), {}
    lands = lands_on_turn(g, LAND_TURN)
    if lands is not None and lands <= LAND_MAX:
        causes.add("stuck_on_lands")
        detail["lands on turn 5"] = lands
    first = commander_first_cast(g)
    if first is None or first > KYKAR_TURN:
        causes.add("no_kykar_by_6")
        detail["first Kykar"] = first
    for turn, n, before in wipes(g):
        later = [_hero(s, g)["creatures"] for s in g["states"] if s["turn"] >= turn]
        if all(x < before for x in later):
            causes.add("board_wiped")
            detail["wipe"] = {"turn": turn, "lost": n, "creatures before": before}
    lost = key_pieces_lost(g, keys)
    if lost:
        causes.add("key_piece_lost")
        detail["key pieces lost"] = lost
    if not cards_seen(g) & set(wincons):
        causes.add("no_win_condition")
    end = ending(g)
    if end == "commander damage":
        causes.add("commander_damage")
    elif end not in ("attack", "burn or drain", "life loss"):
        causes.add("other_ending")
    if not causes:
        causes.add("raced")
    ordered = [c for c in ORDER if c in causes]
    return {"primary": ordered[0], "causes": ordered, "ending": end, "detail": detail}
