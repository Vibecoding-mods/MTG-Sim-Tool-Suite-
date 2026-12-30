"""Recorded Forge game (forge/replay/game_*.json, "replay/1") -> common format. One source event becomes exactly one common event.

Usage:  from suite.events.from_forge import load_dir, convert       (or: python -m suite.events.from_forge FILE.json > out.json)
"""
import glob
import json
import os
import sys

from .schema import SCHEMA, event

MISSING = [
    {"field": "mana spent per spell", "why": "Forge's events do not carry it"},
    {"field": "cards seen by scry / ponder", "why": "only counts are recorded"},
    {"field": "modes chosen on modal spells", "why": "only the outcome is recorded"},
    {"field": "state of the last turn", "why": "the game ends mid-turn, so the final turn has no end-of-turn state"},
    {"field": "controller of resolve / attach / damage_card events", "why": "the recorder stores the owner at most; seat is None when unknown"},
]
KEEP = ("card", "card_id", "cause", "action", "how", "from", "to", "token", "power", "toughness", "kind", "cmc", "commander",
        "desc", "target_cards", "target_players", "controller", "old", "new", "fizzled", "combat", "infect", "source", "source_id")
BASE = ("i", "type", "turn", "active", "seat_turn", "phase")


def _countered(events, idx):
    """Was the spell cast at events[idx] countered? Only a stack move caused by ANOTHER card's '[Counter]' effect counts
    (a Counterspell that resolves also leaves the stack with the cause 'Counterspell [Counter]')."""
    cid, name = events[idx].get("card_id"), events[idx]["card"]
    for f in events[idx + 1:]:
        if f["type"] == "cast" and f.get("card_id") == cid and f.get("kind") == "spell":
            return False
        if f["type"] == "zone_move" and f.get("from") == "Stack" and f.get("card_id") == cid:
            cause = f.get("cause") or ""
            return "[Counter]" in cause and not cause.startswith(name)
    return False


def _map(e, idx, events):
    """-> (type, seat, actor, extra fields)"""
    t = e["type"]
    if t == "cast":
        kind = {"spell": "cast", "ability": "ability", "trigger": "trigger"}[e["kind"]]
        return kind, e["seat"], e["seat"], ({"countered": _countered(events, idx)} if kind == "cast" else {})
    if t == "land_played":
        return "land", e["seat"], e["seat"], {}
    if t == "zone_move":
        cause = e.get("cause") or ""
        if e.get("draw"):
            return "draw", e["owner"], None, {}
        if e.get("how") == "discard" or e.get("action") == "discard":
            return "discard", e["owner"], None, {}
        if e.get("how") == "sacrificed":
            return "sacrifice", e.get("controller", e["owner"]), None, {"amount": 1}
        if e.get("from") == "Library" and "[ChangeZone]" in cause and e.get("to") in ("Hand", "Battlefield", "Library"):
            return "tutor", e["owner"], None, {}          # a real library search; digs ("[Charm]", "[Dig]") stay zone_move
        return "zone_move", e.get("owner"), None, {"from": e.get("from"), "to": e.get("to")}      # effects made from nothing have no "from"
    if t == "token_created":
        return "token", e["controller"], None, {"amount": 1}
    if t == "attackers":
        att = [dict(a, defender_seat=d.get("defender_seat"), defender_card=d.get("defender_card"))
               for d in e["declared"] for a in d["attackers"]]
        return "attack", e["seat"], e["seat"], {"attackers": att}
    if t == "blockers":
        return "block", e["defender_seat"], e["defender_seat"], {"blocks": e["blocks"]}
    if t == "damage_player":
        return "damage", e["target_seat"], e.get("source_owner"), {"amount": e["amount"]}
    if t == "damage_card":
        return "damage_card", e.get("target_owner"), e.get("source_owner"), {"card": e["target"], "amount": e["amount"]}
    if t == "player_counters":
        return "counters", e["seat"], None, {"card": None, "new": None}
    simple = {"turn_begin": "player", "mulligan": "seat", "life": "seat", "counters": "controller", "scry": "seat"}
    if t in simple:
        return t, e.get(simple[t]), None, {}
    if t == "resolved":
        return "resolve", None, None, {}
    if t in ("attach", "shuffle"):
        return t, None, None, {}
    raise ValueError(f"unknown Forge event type {t!r}: add it to suite/events/from_forge.py")


def convert(g):
    ev = []
    for idx, e in enumerate(g["events"]):
        type_, seat, actor, extra = _map(e, idx, g["events"])
        fields = {k: e[k] for k in KEEP if k in e}
        fields.update(extra)
        raw = {k: v for k, v in e.items() if k not in KEEP and k not in BASE}
        if raw:
            fields["raw"] = raw                            # everything else the recorder stored, untouched
        ev.append(event(idx, type_, e["turn"], None if e["active"] < 0 else e["active"], e["seat_turn"], seat, idx,
                        phase=e.get("phase"), actor=actor, **fields))
    states = []
    for t in g["turn_states"]:
        players = []
        for p in t["players"]:
            perms = [c["name"] for c in p["creature_list"] if not c["token"]] + [c["name"] for c in p["noncreature_permanents"] if not c["token"]]
            players.append({"seat": p["seat"], "life": p["life"], "lost": p["lost"], "hand_size": p["hand_size"], "hand": p["hand"],
                            "library_size": p["library_size"], "graveyard_size": p["graveyard_size"], "lands": p["lands"],
                            "creatures": p["creatures"], "creature_tokens": p["creature_tokens"], "total_power": p["total_power"],
                            "permanents": perms})
        states.append({"turn": t["turn"], "active": t["active"], "seat_turn": t["seat_turn"], "players": players})
    hero = g["kykar_seat"]
    loss = [s for s in g["outcome_strings"] if s.startswith(f"S{hero} has lost")]
    return {"schema": SCHEMA, "source": "forge", "game_id": f"forge-{g['seed']}", "hero_seat": hero,
            "seats": [{"seat": s["seat"], "deck": s["deck_id"], "commander": s["commander"], "opening_hand": s["opening_hand"],
                       "mulligans": s["mulligan_events"]} for s in g["seats"]],
            "first_seat": g["first_player_seat"], "winner_seat": g["winner"]["seat"], "hero_won": g["winner"]["seat"] == hero,
            "end_cause": loss[0].split("because ")[-1].split("due to ")[-1] if loss else None,
            "turns": [{"turn": t["turn"], "seat": t["seat"], "seat_turn": t["seat_turn"]} for t in g["turns"]],
            "events": ev, "states": states, "missing": list(MISSING), "not_converted": {}, "source_event_count": len(g["events"])}


def load(path):
    with open(path, encoding="utf-8") as f:
        return convert(json.load(f))


def load_dir(folder):
    paths = [p for p in sorted(glob.glob(os.path.join(folder, "game_*.json"))) if not p.endswith(".rawlog.json")]
    if not paths:
        raise FileNotFoundError(f"no game_*.json in {folder}")
    return [load(p) for p in paths]


if __name__ == "__main__":
    json.dump(load(sys.argv[1]), sys.stdout)
