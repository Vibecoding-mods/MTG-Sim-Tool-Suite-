"""Group statistics: one dict per game (`game_stats`), then totals over many games (`aggregate`). No win-rate ranking of cards anywhere."""
import collections
import itertools
import statistics

from suite.events.schema import own_turns
from .deck_info import canon, is_creature, is_land
from .loss_cause import classify, commander_first_cast

MAX_TURN = 10
Counter = collections.Counter


def game_stats(g):
    me, own = g["hero_seat"], own_turns(g)
    order = sorted(own)
    cycle = {}                                                # global turn -> our latest own turn number (0 before our first)
    n = 0
    for t in g["turns"]:
        n = own.get(t["turn"], n)
        cycle[t["turn"]] = n
    ev = [e for e in g["events"] if e["turn"] > 0]
    casts = [e for e in ev if e["type"] == "cast" and e["seat"] == me]
    by_turn = collections.defaultdict(set)
    for e in casts:
        by_turn[e["turn"]].add(canon(e["card"]))
    pairs, triples = Counter(), Counter()
    for cards in by_turn.values():
        pairs.update(itertools.combinations(sorted(cards), 2))
        triples.update(itertools.combinations(sorted(cards), 3))
    tutors = Counter()
    for e in ev:
        if e["type"] == "tutor" and e["seat"] == me and not is_land(e["card"]):
            tutors[(canon((e["cause"] or "?").split(" [")[0]), canon(e["card"]))] += 1
    unknown = {e["card"] for e in casts if is_creature(e["card"]) is None}
    noncre = sum(1 for e in casts if not is_creature(e["card"]))
    tokens = sum(e["amount"] for e in ev if e["type"] == "token" and e["seat"] == me and e.get("power") is not None)
    dealt = Counter()
    for e in ev:
        if e["type"] == "damage" and e["actor"] == me and e["seat"] != me:
            dealt[cycle[e["turn"]]] += e["amount"]
    own_casts = Counter(own[e["turn"]] for e in casts if e["turn"] in own)
    ends = {own[s["turn"]]: s["players"][me] for s in g["states"] if s["turn"] in own}
    done = sorted(ends)                                       # our own turns that were finished
    first = commander_first_cast(g)
    draws = sum(1 for e in ev if e["type"] == "draw" and e["seat"] == me)
    k = len(order) or 1
    scalars = {
        "our turns in the game": len(order),
        "spells per own turn": sum(own_casts.values()) / k,
        "spells cast on opponents' turns, per game": sum(1 for e in casts if e["turn"] not in own),
        "own turns with no spell, %": 100 * sum(1 for t in order if not own_casts[own[t]]) / k,
        "own turns with 2+ spells, %": 100 * sum(1 for t in order if own_casts[own[t]] >= 2) / k,
        "turn Kykar was first cast (games where it was cast)": first,
        "Kykar never cast, % of games": 100 * (first is None),
        "times Kykar was cast": sum(1 for e in casts if e.get("commander")),
        "tutor events per game (lands excluded)": sum(tutors.values()),
        "cards drawn per own turn": draws / k,
        "creature tokens per game": tokens,
        "creature tokens per noncreature spell": tokens / noncre if noncre else None,
        "damage to opponents per own turn": sum(dealt.values()) / k,
        "our spells countered, per game": sum(1 for e in casts if e["countered"]),
    }
    curves = {"spells": {t: own_casts[t] for t in range(1, len(order) + 1)},
              "damage to opponents": {t: dealt[t] for t in range(1, len(order) + 1)}}
    for key, label in (("creatures", "creatures"), ("creature_tokens", "creature tokens"), ("lands", "lands"), ("hand_size", "cards in hand"), ("life", "life")):
        curves[label] = {t: ends[t][key] for t in done}
    return {"game_id": g["game_id"], "source": g["source"], "won": g["hero_won"], "scalars": scalars, "curves": curves, "pairs": pairs,
            "triples": triples, "tutors": tutors, "unknown_type": unknown, "loss": classify(g),
            "inferred_casts": sum(1 for e in casts if e["inferred"]), "casts": len(casts)}


def _summary(values):
    v = [float(x) for x in values if x is not None]
    if not v:
        return None
    return {"n": len(v), "mean": statistics.fmean(v), "sd": statistics.stdev(v) if len(v) > 1 else 0.0}


def _shares(rows, key):
    c = Counter()
    for r in rows:
        c.update(set(r[key]))
    return c                                                  # number of games it happened in


def aggregate(rows):
    if not rows:
        raise ValueError("no games")
    losses = [r["loss"] for r in rows if r["loss"]]
    return {"games": len(rows), "won": sum(r["won"] for r in rows), "losses": len(losses),
            "scalars": {k: _summary(r["scalars"][k] for r in rows) for k in rows[0]["scalars"]},
            "curves": {c: {t: _summary(r["curves"][c].get(t) for r in rows) for t in range(1, MAX_TURN + 1)} for c in rows[0]["curves"]},
            "pairs": _shares(rows, "pairs"), "triples": _shares(rows, "triples"),
            "tutor_games": _shares(rows, "tutors"), "tutors": sum((r["tutors"] for r in rows), Counter()),
            "primary": Counter(x["primary"] for x in losses), "any": Counter(c for x in losses for c in x["causes"]),
            "ending": Counter(x["ending"] for x in losses), "unknown_type": sorted(set().union(*(r["unknown_type"] for r in rows))),
            "casts": sum(r["casts"] for r in rows), "inferred_casts": sum(r["inferred_casts"] for r in rows)}
