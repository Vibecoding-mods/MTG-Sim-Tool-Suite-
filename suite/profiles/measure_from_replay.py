"""Measure opponent profiles from recorded Forge pod games (forge/replay/game_*.json, schema replay/1).

Conventions (see docs/PROFILES.md):
  * "own turn k" = the k-th turn that seat has begun (the replay's seat_turn).
  * Curves for own turn k read the end-of-turn state of that turn (power, lands, life) or sum the events
    that happened from the start of own turn k until the start of own turn k+1 (damage, spells, life gain).
    Events before a seat's first turn are dropped.
  * A seat only counts toward turn k while it has not lost yet.
"""
import glob
import json
import os
import re
import statistics

from .profile import TURNS, CURVES, new_profile, stat, wilson

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REPLAY_DIR = os.path.join(ROOT, "forge", "replay")

WIPE_RE = re.compile(r"(destroy|exile) all (creatures|permanents|nonland)|damage to each creature|"
                     r"each player chooses (a number|a party)", re.I)
COUNTER_RE = re.compile(r"\bcounter target (?:\w+ )*?(spell|ability)\b", re.I)
GRAVEYARD_ONLY_RE = re.compile(r"graveyard", re.I)


def load_game(path):
    with open(path, encoding="utf8") as f:
        return json.load(f)


def short_id(deck_id):
    return deck_id.split("/")[-1]


def own_turn_starts(game):
    """{seat: [global turn numbers of that seat's turns, in order]} (index k-1 = own turn k)."""
    out = {}
    for t in game["turns"]:
        out.setdefault(t["seat"], []).append(t["turn"])
    return out


def bucket(starts, seat, turn):
    """Own-turn number that global turn `turn` falls into for `seat` (0 = before its first turn)."""
    return sum(1 for t in starts.get(seat, []) if t <= turn)


def _controller_map(game):
    """card_id -> last known controller, built by replaying the events in order, as a list of
    (event index) snapshots is overkill: a final map is enough because ownership of our cards
    never changes hands here except theft, which we count by owner as well."""
    owner = {}
    for e in game["events"]:
        cid = e.get("card_id")
        if cid is None:
            continue
        o = e.get("controller", e.get("owner"))
        if o is not None:
            owner[cid] = o
    return owner


def _target_ids(e):
    ids = []
    for t in e.get("target_cards") or []:
        if "#" in t:
            try:
                ids.append(int(t.rsplit("#", 1)[1]))
            except ValueError:
                pass
    return ids


def _is_wipe(e):
    return e["kind"] in ("spell", "ability") and bool(WIPE_RE.search(e.get("desc") or ""))


def seat_metrics(game, seat):
    """Everything measurable about one seat in one game. Returns a plain dict of per-turn arrays and counts."""
    ks = game["kykar_seat"]
    starts = own_turn_starts(game)
    n_own = len(starts.get(seat, []))
    owner = _controller_map(game)
    z = lambda: [0.0] * TURNS
    m = {"seat": seat, "own_turns": n_own, "creature_power": [None] * TURNS, "lands": [None] * TURNS,
         "life": [None] * TURNS, "damage_to_kykar": z(), "damage_total": z(), "spells_cast": z(),
         "life_gain": z(), "wipes": [], "wipe_creatures_lost": [], "removal_on_us": 0, "counterspells": 0,
         "extra_draws": 0, "monarch_draws": 0, "commander_damage_to_kykar": 0.0,
         "player_targeted_on_kykar": 0, "killed_kykar_at": None, "eliminated": False}
    # end-of-own-turn states (only while not lost)
    for ts in game["turn_states"]:
        if ts["active"] == seat and 1 <= ts["seat_turn"] <= TURNS:
            p = ts["players"][seat]
            if not p["lost"]:
                k = ts["seat_turn"] - 1
                m["creature_power"][k] = p["total_power"]
                m["lands"][k] = p["lands"]
                m["life"][k] = p["life"]
    commander = next(s["commander"] for s in game["seats"] if s["seat"] == seat)
    m["commander"] = commander
    last_dmg_to_k = None
    for idx, e in enumerate(game["events"]):
        typ = e["type"]
        b = bucket(starts, seat, e["turn"]) if e["turn"] > 0 else 0
        k = b - 1
        inr = 0 <= k < TURNS
        if typ == "damage_player":
            src = e.get("source_owner")
            if src is None:
                src = e["active"]
            if e["target_seat"] == ks and src != ks:
                last_dmg_to_k = (src, e["turn"])
            if src == seat and e["amount"] and inr:
                m["damage_total"][k] += e["amount"]
                if e["target_seat"] == ks:
                    m["damage_to_kykar"][k] += e["amount"]
                    if e.get("source") == commander:
                        m["commander_damage_to_kykar"] += e["amount"]
        elif typ == "life":
            if e["seat"] == seat and e["new"] > e["old"] and inr:
                m["life_gain"][k] += e["new"] - e["old"]
            if e["seat"] == ks and e["old"] > 0 >= e["new"] and last_dmg_to_k and last_dmg_to_k[1] == e["turn"]:
                if last_dmg_to_k[0] == seat:
                    m["killed_kykar_at"] = bucket(starts, seat, e["turn"])
        elif typ == "cast" and e["seat"] == seat:
            if e["kind"] == "spell" and inr:
                m["spells_cast"][k] += 1
            if e["kind"] == "trigger" and e["card"] == "The Monarch" and "draw a card" in (e.get("desc") or ""):
                m["monarch_draws"] += 1
            if e["kind"] in ("spell", "ability"):
                desc = e.get("desc") or ""
                if _is_wipe(e):
                    m["wipes"].append(b)
                    m["wipe_creatures_lost"].append(_creatures_lost(game, idx, e["card"], ks))
                if COUNTER_RE.search(desc):
                    m["counterspells"] += 1
                if any(owner.get(i) == ks for i in _target_ids(e)):
                    m["removal_on_us"] += 1
            if ks in (e.get("target_players") or []) and not GRAVEYARD_ONLY_RE.search(e.get("desc") or ""):
                m["player_targeted_on_kykar"] += 1
    for s in game["seats"]:
        if s["seat"] == seat:
            m["extra_draws"] = sum(1 for d in s["draws"] if d["kind"] == "effect")
    m["eliminated"] = any(x["seat"] == seat for x in game["eliminated"])
    return m


def _creatures_lost(game, idx, card, ks):
    """Creatures (all seats, Kykar seat) that left the battlefield to graveyard/exile with `card` as cause,
    looking at the events after the cast until the next turn begins."""
    tot = mine = 0
    for e in game["events"][idx + 1: idx + 80]:
        if e["type"] == "turn_begin":
            break
        if e["type"] == "zone_move" and e.get("from") == "Battlefield" and e.get("to") in ("Graveyard", "Exile") \
                and card in (e.get("cause") or ""):
            tot += 1
            if e.get("controller", e.get("owner")) == ks:
                mine += 1
    return {"all": tot, "kykar": mine}


def aggregate(deck_id, per_game, seeds, image=None):
    """Turn a list of seat_metrics (one per game) into a profile dict."""
    n = len(per_game)
    curves = {}
    for name in CURVES + ("damage_total", "life_gain"):
        col = []
        for k in range(TURNS):
            vals = []
            for m in per_game:
                v = m[name][k]
                # event-sum curves count a turn only if the seat reached it and had not lost: use the state curve
                if m["creature_power"][k] is None:
                    v = None
                vals.append(v)
            col.append(stat(vals))
        curves[name] = col
    r = {}
    wipes = [len(m["wipes"]) for m in per_game]
    r["wipes_per_game"] = stat(wipes)
    r["wipes_hitting_3plus_creatures_per_game"] = stat(
        [sum(1 for x in m["wipe_creatures_lost"] if x["all"] >= 3) for m in per_game])
    r["removal_on_us_per_game"] = stat([m["removal_on_us"] for m in per_game])
    r["counterspells_per_game"] = stat([m["counterspells"] for m in per_game])
    r["extra_draws_per_own_turn"] = stat([m["extra_draws"] / m["own_turns"] for m in per_game if m["own_turns"]])
    r["monarch_draws_per_own_turn"] = stat([m["monarch_draws"] / m["own_turns"] for m in per_game if m["own_turns"]])
    r["commander_damage_to_kykar_per_game"] = stat([m["commander_damage_to_kykar"] for m in per_game])
    r["player_targeted_effects_on_kykar_per_game"] = stat([m["player_targeted_on_kykar"] for m in per_game])
    r["own_turns_played"] = stat([m["own_turns"] for m in per_game])
    for t in (8, 10, 12):
        kk = sum(1 for m in per_game if m["killed_kykar_at"] is not None and m["killed_kykar_at"] <= t)
        r["kill_kykar_by_%d" % t] = wilson(kk, n)
    r["eliminated"] = wilson(sum(1 for m in per_game if m["eliminated"]), n)
    r["any_wipe"] = wilson(sum(1 for w in wipes if w), n)
    r["any_removal_on_us"] = wilson(sum(1 for m in per_game if m["removal_on_us"]), n)
    first = sorted(min(m["wipes"]) for m in per_game if m["wipes"])
    r["wipe_first_own_turn"] = {"values": first, "min": first[0] if first else None,
                                "median": statistics.median(first) if first else None}
    lost = [x for m in per_game for x in m["wipe_creatures_lost"]]
    r["wipe_creatures_lost"] = {"n_wipes": len(lost), "all_mean": (sum(x["all"] for x in lost) / len(lost)) if lost else None,
                                "kykar_mean": (sum(x["kykar"] for x in lost) / len(lost)) if lost else None}
    r["killed_kykar_own_turns"] = sorted(m["killed_kykar_at"] for m in per_game if m["killed_kykar_at"] is not None)
    p = new_profile(deck_id, commander=per_game[0]["commander"] if per_game else None, n_games=n,
                    source={"kind": "forge_pod_replay", "replay_dir": "forge/replay", "seeds": seeds,
                            "forge_image": image, "pilot": "Forge AI, all four seats, Kykar Flow base list in the Kykar seat"},
                    limits=LIMITS, confidence="measured")
    p["curves"] = {k: v for k, v in curves.items() if k in CURVES}
    p["curves_extra"] = {k: v for k, v in curves.items() if k not in CURVES}
    p["rates"] = r
    return p


LIMITS = [
    "n is about 15 games per deck; intervals are wide and per-turn n shrinks after turn 8 (games end early).",
    "Forge's AI pilots both the opponent and the Kykar seat; it is a weak pilot, so power and damage are lower "
    "than a human would produce. Pod games include being attacked and answered.",
    "Evasive share and blocked-flier share are not in the replay events (no keyword data on damage events).",
    "Removal on us counts casts/abilities that target a card Kykar's seat owns or controls; wipes are found by the "
    "spell's text, so Austere Command (modal) counts even if only artifacts were chosen.",
    "Kill-by-turn counts only kills where the last damage before Kykar's life hit 0 came from that deck; "
    "life loss without a damage event is not attributed.",
]


def measure(replay_dir=REPLAY_DIR):
    """Return {deck_id: profile} for every non-Kykar deck in the recorded games."""
    files = sorted(glob.glob(os.path.join(replay_dir, "game_*.json")))
    files = [f for f in files if re.search(r"game_\d+\.json$", f)]
    by_deck, seeds_by_deck, image = {}, {}, None
    for f in files:
        g = load_game(f)
        image = g.get("image", image)
        for s in g["seats"]:
            if s["is_kykar"]:
                continue
            d = short_id(s["deck_id"])
            by_deck.setdefault(d, []).append(seat_metrics(g, s["seat"]))
            seeds_by_deck.setdefault(d, []).append(g["seed"])
    out = {}
    for d, ms in by_deck.items():
        p = aggregate(d, ms, seeds_by_deck[d], image)
        p["deck_label"] = d
        out[d] = p
    return out
