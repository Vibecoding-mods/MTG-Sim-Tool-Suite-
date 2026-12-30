"""Tests for suite.events and suite.reports (plain asserts, offline). Runs the real sim for a few dozen games (a few seconds).

Run:  python tests/suite/test_events.py        (from anywhere; exit code 0 = all pass)
"""
import collections
import contextlib
import copy
import glob
import io
import itertools
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from suite.events import SCHEMA, from_forge, from_sim, own_turns, validate       # noqa: E402
from suite.events.schema import STATE_FIELDS, event                               # noqa: E402
from suite.reports import __main__ as cli, compare, loss_cause as lc, stats       # noqa: E402
from suite.reports.deck_info import canon, is_creature, is_land                    # noqa: E402

REPLAY = os.path.join(ROOT, "forge", "replay")
Counter = collections.Counter
RAW = []
for path in sorted(glob.glob(os.path.join(REPLAY, "game_4??.json"))):
    with open(path, encoding="utf-8") as fh:
        RAW.append(json.load(fh))
FORGE = [from_forge.convert(g) for g in RAW]
SIM = {pod: from_sim.run_sim(20, pod=pod, check=True) for pod in ("TTS", "Top100")}      # check=True: recording must not change any game
SIMS = SIM["TTS"] + SIM["Top100"]
KYKAR = "Kykar, Wind's Fury"


# ------------------------------------------------------------------ converters: Forge
def test_forge_all_games_valid():
    assert len(FORGE) == 15
    for g in FORGE:
        assert g["schema"] == SCHEMA and validate(g) == [], (g["game_id"], validate(g)[:3])


def test_forge_no_event_lost():
    for raw, g in zip(RAW, FORGE):
        assert len(g["events"]) == len(raw["events"]) == sum(raw["event_type_counts"].values())
        assert [e["src"] for e in g["events"]] == list(range(len(raw["events"])))
        assert g["not_converted"] == {}
        for a, b in zip(raw["events"], g["events"]):
            assert (a["turn"], a.get("card")) == (b["turn"], b.get("card") if a["type"] != "damage_card" else None), (g["game_id"], a, b)


def test_forge_counts_per_type():
    for raw, g in zip(RAW, FORGE):
        c, r = Counter(e["type"] for e in g["events"]), raw["event_type_counts"]
        assert c["cast"] + c["ability"] + c["trigger"] == r["cast"]
        assert c["draw"] + c["discard"] + c["sacrifice"] + c["tutor"] + c["zone_move"] == r["zone_move"]
        for ours, theirs in (("land", "land_played"), ("token", "token_created"), ("attack", "attackers"), ("block", "blockers"), ("damage", "damage_player"),
                             ("damage_card", "damage_card"), ("life", "life"), ("resolve", "resolved"), ("turn_begin", "turn_begin"), ("scry", "scry"), ("shuffle", "shuffle"),
                             ("attach", "attach"), ("mulligan", "mulligan"), ("counters", "counters")):
            assert c[ours] == r.get(theirs, 0) + (r.get("player_counters", 0) if ours == "counters" else 0), (g["game_id"], ours)


def test_forge_draws_match_the_seat_lists():
    for raw, g in zip(RAW, FORGE):
        for s in raw["seats"]:
            ours = [e["card"] for e in g["events"] if e["type"] == "draw" and e["seat"] == s["seat"]]
            assert ours == [d["card"] for d in s["draws"]], (g["game_id"], s["seat"])


def test_forge_states_and_result():
    for raw, g in zip(RAW, FORGE):
        assert len(g["states"]) == len(raw["turn_states"])
        assert g["hero_won"] == raw["winner"]["is_kykar"] and (g["end_cause"] is None) == g["hero_won"]
        for a, b in zip(raw["turn_states"], g["states"]):
            assert [p["life"] for p in a["players"]] == [p["life"] for p in b["players"]]


def test_forge_counterspell_is_not_countered_by_itself():
    def mk(cause, target="Aragorn"):
        return [{"type": "cast", "kind": "spell", "card": target, "card_id": 1}, {"type": "zone_move", "card": target, "card_id": 1, "from": "Stack", "to": "Graveyard", "cause": cause}]
    assert from_forge._countered(mk("Counterspell [Counter]"), 0)
    assert not from_forge._countered(mk("Counterspell [Counter]", "Counterspell"), 0)
    assert not from_forge._countered(mk("Wear [Destroy]"), 0)
    hits = [e["card"] for g in FORGE for e in g["events"] if e["type"] == "cast" and e["countered"]]
    raw = [e["card"] for g in RAW for e in g["events"] if e["type"] == "zone_move" and e.get("from") == "Stack" and "[Counter]" in (e.get("cause") or "")
           and not e["cause"].startswith(e["card"])]
    assert sorted(hits) == sorted(raw) and "Aragorn, King of Gondor" in hits


def test_forge_enlightened_tutor_to_top_is_a_tutor():
    tops = [e for g in FORGE for e in g["events"] if e["type"] == "tutor" and e["to"] == "Library"]
    assert len(tops) == 2 and all("Enlightened Tutor" in e["cause"] for e in tops)
    assert not any("Scry" in e["cause"] or "Confounding" in e["cause"] for g in FORGE for e in g["events"] if e["type"] == "tutor")


def test_forge_unknown_event_type_stops():
    bad = copy.deepcopy(RAW[0])
    bad["events"][5]["type"] = "brand_new"
    try:
        from_forge.convert(bad)
    except ValueError as e:
        assert "brand_new" in str(e)
    else:
        raise AssertionError("an unknown event type was silently accepted")


# ------------------------------------------------------------------ converters: sim
def test_sim_all_games_valid():
    assert len(SIMS) == 40 and len({g["game_id"] for g in SIMS}) == 40
    for g in SIMS:
        assert validate(g) == [], (g["game_id"], validate(g)[:3])


def test_sim_no_event_lost():
    """every source event either has at least one converted event, or is counted with a reason"""
    for g in SIMS:
        used = {e["src"] for e in g["events"]}
        left = sum(x["count"] for x in g["not_converted"].values())
        assert len(used) + left == g["source_event_count"], g["game_id"]
        assert all(x["why"] for x in g["not_converted"].values())


def test_sim_counts_match_source():
    for g in SIMS:
        src, c = g["source_event_types"], Counter(e["type"] for e in g["events"])
        assert c["turn_begin"] == src["x_begin"] == len(g["turns"])
        assert c["token"] == src.get("x_token", 0) and c["attack"] == src.get("combat", 0)
        direct = sum(1 for e in g["events"] if e["type"] == "cast" and not e["inferred"])
        answered = sum(1 for e in g["events"] if e["type"] == "interaction" and e["result"] == "answered")
        failed = g["not_converted"].get("failed cast", {"count": 0})["count"]
        assert direct == src.get("cast", 0) - failed + answered
        assert sum(1 for e in g["events"] if e["type"] == "land" and not e["inferred"]) == src["land"] - g["not_converted"].get("no land", {"count": 0})["count"]


def test_sim_damage_adds_up_to_the_sims_own_total():
    for g in SIMS:
        ours = sum(e["amount"] for e in g["events"] if e["type"] == "damage" and e["actor"] == 0)
        assert abs(ours - g["sim_damage_total"]) < 0.01, (g["game_id"], ours, g["sim_damage_total"])


def test_sim_life_events_explain_the_life_total():
    for g in SIMS:
        life = [40.0] * 4
        at = {s["turn"]: s for s in g["states"]}
        for t, evs in itertools.groupby((e for e in g["events"] if e["turn"]), key=lambda e: e["turn"]):
            for e in evs:
                if e["type"] == "damage":
                    life[e["seat"]] -= e["amount"]
                elif e["type"] == "life":
                    life[e["seat"]] += e["new"] - e["old"]
            if t in at:
                for n, p in enumerate(at[t]["players"]):
                    assert abs(life[n] - p["life"]) < 1.5, (g["game_id"], t, n, life[n], p["life"])      # rounding of many small amounts


def test_sim_hand_size_is_explained():
    """opening hand + everything that enters - everything that leaves = recorded hand, for every end-of-turn state"""
    for g in SIMS:
        hand, at = Counter(g["seats"][0]["opening_hand"]), {s["turn"]: s for s in g["states"]}
        for t, evs in itertools.groupby((e for e in g["events"] if e["turn"]), key=lambda e: e["turn"]):
            for e in evs:
                if e["type"] == "draw" or (e["type"] in ("tutor", "zone_move") and e["to"] == "Hand"):
                    hand[e["card"]] += 1
                elif e["type"] in ("cast", "land", "discard") or (e["type"] == "zone_move" and e["from"] == "Hand"):
                    if hand[e["card"]]:
                        hand[e["card"]] -= 1
            if t in at:
                assert +hand == Counter(at[t]["players"][0]["hand"]), (g["game_id"], t)


def test_sim_unknown_fields_are_none_not_invented():
    for g in SIMS:
        assert g["missing"] and all(m["field"] and m["why"] for m in g["missing"])
        for s in g["states"]:
            assert s["players"][0]["total_power"] is None
            for p in s["players"][1:]:
                assert p["hand_size"] is None and p["creatures"] is None and p["lands"] is None
        assert all(e["combat"] is None for e in g["events"] if e["type"] == "damage" and e["seat"] == 0)
        assert not any(e["type"] in ("trigger", "ability", "block") for e in g["events"])


def test_sim_same_seed_same_game():
    assert from_sim.run_sim(3, start=5) == SIM["TTS"][5:8]


def test_sim_bad_deck_is_an_error():
    try:
        from_sim.run_sim(1, deck=os.path.join(ROOT, "no_such_deck.txt"))
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("missing deck accepted")


def test_validate_finds_problems():
    g = copy.deepcopy(FORGE[0])
    g["events"][3]["type"] = "nonsense"
    del g["events"][4]["seat"]
    g["events"][6]["turn"] = 99
    text = " | ".join(validate(g))
    assert "nonsense" in text and "event 4" in text and "goes back" in text
    assert validate({}) != []


# ------------------------------------------------------------------ loss causes on hand-built games
def toy(turns=8, kykar=4, lands=None, creatures=None, permanents=None, extra=(), won=False, cause="life total reached 0", hand=("Impact Tremors",), last=True):
    """Seat 0 = us, seat 1 = opponent, alternating turns. Own turn n = global turn 2n-1. No state for the final turn, as in real records.
    extra: (global turn, type, seat, fields)."""
    lands, creatures, permanents = lands or {}, creatures or {}, permanents or {}
    evs, states, tl = [], [], []
    total = 2 * turns
    for t in range(1, total + 1):
        seat, st = (t + 1) % 2, (t + 1) // 2
        tl.append({"turn": t, "seat": seat, "seat_turn": st})
        evs.append((t, "turn_begin", seat, {}))
        if seat == 0 and st == kykar:
            evs.append((t, "cast", 0, dict(card=KYKAR, countered=False, commander=True)))
        evs += [x for x in extra if x[0] == t]
        if t < total or not last:
            me = dict.fromkeys(STATE_FIELDS)
            me.update(seat=0, life=20, lost=False, hand_size=1, lands=lands.get(st, min(st, 6)), creatures=creatures.get(t, 1), creature_tokens=0,
                      permanents=permanents.get(t, [KYKAR] if kykar and t >= 2 * kykar - 1 else []))
            states.append({"turn": t, "active": seat, "seat_turn": st, "players": [me, dict(dict.fromkeys(STATE_FIELDS), seat=1, life=30, lost=False)]})
    events = [event(i, ty, t, (t + 1) % 2, (t + 1) // 2, seat, i, **dict({"actor": None}, **f)) for i, (t, ty, seat, f) in enumerate(evs)]
    return {"schema": SCHEMA, "source": "forge", "game_id": "toy", "hero_seat": 0, "seats": [
        {"seat": 0, "deck": "us", "commander": KYKAR, "opening_hand": list(hand), "mulligans": 0}, {"seat": 1, "deck": "them", "commander": "Big Boss", "opening_hand": [], "mulligans": 0}],
        "first_seat": 0, "winner_seat": 0 if won else 1, "hero_won": won, "end_cause": None if won else cause, "turns": tl, "events": events, "states": states,
        "missing": [], "not_converted": {}, "source_event_count": len(events)}


def causes(g):
    assert validate(g) == [], validate(g)
    return lc.classify(g)["causes"]


def leave(t, card, cause="Path to Exile [ChangeZone]", **kw):
    return (t, "zone_move", 0, dict({"card": card, "from": "Battlefield", "to": "Graveyard", "cause": cause}, **kw))


def hit(t, n, source="Big Boss", combat=True):
    return (t, "damage", 0, dict(actor=1, amount=n, combat=combat, source=source))


def test_loss_none_when_won():
    assert lc.classify(toy(won=True)) is None


def test_loss_raced_is_the_default():
    r = lc.classify(toy(extra=[hit(16, 20, "Bear")]))
    assert r["causes"] == ["raced"] and r["ending"] == "attack"


def test_loss_lands():
    assert causes(toy(lands={5: 3})) == ["stuck_on_lands"]
    assert causes(toy(lands={5: 4})) == ["raced"]
    assert "stuck_on_lands" not in causes(toy(turns=4, lands={4: 1}))           # never reached turn 5: not judged


def test_loss_no_kykar():
    assert causes(toy(kykar=6)) == ["raced"]
    assert causes(toy(kykar=7)) == ["no_kykar_by_6"]
    assert causes(toy(kykar=None)) == ["no_kykar_by_6"]


def test_loss_board_wiped():
    three = [leave(10, f"Spirit {i}", "Wrath of God [DestroyAll]", token=True) for i in range(3)]
    full = {t: 4 for t in range(1, 10)}
    assert causes(toy(creatures=full, extra=three)) == ["board_wiped"]
    assert causes(toy(creatures=full | {15: 4}, extra=three)) == ["raced"]                       # rebuilt
    assert causes(toy(creatures=full, extra=three[:2])) == ["raced"]                                    # only two
    own = [(9, "cast", 0, dict(card="Burn Down the House", countered=False))] + [leave(9, f"Spirit {i}", "Burn Down the House [DamageAll]", token=True) for i in range(3)]
    assert causes(toy(creatures=full, extra=own)) == ["raced"]                                          # our own wipe
    chump = [leave(10, f"Spirit {i}", None, token=True, phase="COMBAT_DAMAGE") for i in range(3)]
    assert causes(toy(creatures=full, extra=chump)) == ["raced"]                                        # combat deaths


def test_loss_key_piece():
    gone = {t: [] for t in range(12, 16)}
    assert causes(toy(permanents=gone, extra=[leave(12, KYKAR)])) == ["key_piece_lost"]
    assert causes(toy(extra=[leave(12, KYKAR)])) == ["raced"]                                            # back on the board at the end
    assert causes(toy(extra=[leave(16, KYKAR)])) == ["key_piece_lost"]                                   # removed on the final turn
    assert causes(toy(extra=[(9, "cast", 0, dict(card="Rhystic Study", countered=True))])) == ["key_piece_lost"]
    assert causes(toy(extra=[(9, "cast", 0, dict(card="Opt", countered=True))])) == ["raced"]            # not a key piece
    assert causes(toy(permanents=gone, extra=[leave(12, KYKAR, "cost of Altar (Sacrifice)")])) == ["raced"]


def test_loss_no_win_condition():
    assert causes(toy(hand=("Opt",))) == ["no_win_condition"]
    assert causes(toy(hand=("Opt",), extra=[(9, "draw", 0, dict(card="Crackle with Power"))])) == ["raced"]
    assert causes(toy(hand=("Opt",), extra=[(9, "tutor", 0, dict(card="Approach of the Second Sun", to="Library", cause="Enlightened Tutor"))])) == ["raced"]


def test_loss_commander_damage():
    assert causes(toy(extra=[hit(10, 11), hit(12, 10)])) == ["commander_damage"]
    assert causes(toy(extra=[hit(10, 11), hit(12, 9)])) == ["raced"]
    assert causes(toy(extra=[hit(10, 30, combat=False)])) == ["raced"]                                   # not combat
    assert causes(toy(cause="accumulation of 21 damage from generals")) == ["commander_damage"]


def test_loss_other_endings_and_order():
    assert causes(toy(cause="combo:Somebody")) == ["other_ending"]
    r = lc.classify(toy(cause="decked", kykar=None, lands={5: 2}, hand=("Opt",)))
    assert r["causes"] == ["stuck_on_lands", "no_kykar_by_6", "no_win_condition", "other_ending"]
    assert r["primary"] == "stuck_on_lands" and r["ending"] == "empty library"


def test_loss_every_real_and_sim_loss_gets_a_cause():
    for g in FORGE + SIMS:
        r = lc.classify(g)
        assert (r is None) == g["hero_won"]
        assert r is None or (r["primary"] in lc.ORDER and r["causes"][0] == r["primary"] and set(r["causes"]) <= set(lc.LABEL))


# ------------------------------------------------------------------ reports on two recorded games, recounted from the raw files
def recount(raw):
    k = raw["kykar_seat"]
    casts = [e for e in raw["events"] if e["type"] == "cast" and e["kind"] == "spell" and e["seat"] == k]
    own = [t["turn"] for t in raw["turns"] if t["seat"] == k]
    turns = collections.defaultdict(set)
    for e in casts:
        turns[e["turn"]].add(canon(e["card"]))
    pairs = Counter(p for s in turns.values() for p in itertools.combinations(sorted(s), 2))
    first = next(e["turn"] for e in casts if e["commander"])
    tokens = sum(1 for e in raw["events"] if e["type"] == "token_created" and e["controller"] == k and "power" in e)
    dealt = sum(e["amount"] for e in raw["events"] if e["type"] == "damage_player" and e["source_owner"] == k and e["target_seat"] != k)
    return casts, own, pairs, first, tokens, dealt


def test_reports_on_two_recorded_games():
    for i in (0, 14):                                          # game 400 (lost) and 414 (won)
        r = stats.game_stats(FORGE[i])
        casts, own, pairs, first, tokens, dealt = recount(RAW[i])
        s = r["scalars"]
        assert r["pairs"] == pairs and (len(pairs) == 8 if i == 0 else not pairs)      # game 414 never had two spells in one turn
        assert s["our turns in the game"] == len(own)
        assert s["turn Kykar was first cast (games where it was cast)"] == own.index(max(t for t in own if t <= first)) + 1
        assert s["creature tokens per game"] == tokens
        noncre = sum(1 for e in casts if not is_creature(e["card"]))
        assert abs(s["creature tokens per noncreature spell"] - tokens / noncre) < 1e-9
        assert abs(s["damage to opponents per own turn"] * len(own) - dealt) < 1e-6
        assert abs(s["spells per own turn"] * len(own) + s["spells cast on opponents' turns, per game"] - len(casts)) < 1e-6
        for t, n in r["curves"]["creatures"].items():
            st = next(x for x in RAW[i]["turn_states"] if x["turn"] == own[t - 1])
            assert st["players"][RAW[i]["kykar_seat"]]["creatures"] == n
    assert stats.game_stats(FORGE[0])["won"] is False and stats.game_stats(FORGE[14])["won"] is True


def test_aggregate_two_games():
    rows = [stats.game_stats(FORGE[i]) for i in (0, 14)]
    A = stats.aggregate(rows)
    assert (A["games"], A["won"], A["losses"]) == (2, 1, 1) and sum(A["primary"].values()) == 1
    x = A["scalars"]["our turns in the game"]
    assert x["n"] == 2 and x["mean"] == sum(r["scalars"]["our turns in the game"] for r in rows) / 2
    assert max(A["pairs"].values()) <= 2                       # counts games, not turns
    assert A["scalars"]["Kykar never cast, % of games"]["mean"] == 0


def test_gap_rules():
    a, b = {"n": 15, "mean": 1.0, "sd": 1.0}, {"n": 500, "mean": 3.0, "sd": 1.0}
    g = compare.gap(a, b)
    assert g["diff"] == 2.0 and g["d"] == 2.0 and g["z"] > compare.CLEAR
    assert compare.gap(dict(a, n=7), b) is None and compare.gap(None, b) is None
    same = {"n": 15, "mean": 1.0, "sd": 0.0}
    assert compare.gap(same, same)["z"] == 0


def test_cli_writes_report_and_short_summary():
    with tempfile.TemporaryDirectory() as d:
        for n in (400, 414):
            shutil.copy(os.path.join(REPLAY, f"game_{n}.json"), d)
        out, buf = os.path.join(d, "sub", "report.md"), io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.main(["compare", "--forge", d, "--sim-games", "10", "--out", out])
        text = buf.getvalue()
        with open(out, encoding="utf-8") as f:
            md = f.read()
    assert "2 real Forge games with 10 sim games" in text and len(text.splitlines()) <= 15
    for n in range(1, 9):
        assert f"\n## {n}. " in md, n
    assert "forge-400" in md and "nan" not in md.lower().split() and "Traceback" not in md
    assert "win rate" in md                                    # the note that cards are never ranked by it


def test_deck_info():
    assert canon("Wear") == "Wear // Tear" and is_creature("Harmonic Prodigy") and not is_creature("Opt")
    assert is_creature("Caretaker's Talent") is False and is_creature("No Such Card") is None
    assert is_land("Basic") and is_land("Command Tower") and not is_land("Sol Ring")
    assert own_turns(toy(turns=3)) == {1: 1, 3: 2, 5: 3}


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for k, fn in tests:
        try:
            fn()
        except Exception as e:      # noqa: BLE001
            fails += 1
            print("FAIL", k, repr(e)[:400])
    print(f"{len(tests) - fails} passed, {fails} failed of {len(tests)}")
    sys.exit(1 if fails else 0)
