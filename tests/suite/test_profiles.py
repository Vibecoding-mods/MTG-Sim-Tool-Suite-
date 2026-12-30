"""Tests for suite.profiles (plain asserts, offline: uses the recorded games in forge/replay and src/ as text).

Run:  python tests/suite/test_profiles.py        (from anywhere; exit code 0 = all pass)
"""
import json
import os
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from suite.profiles import profile as P                                   # noqa: E402
from suite.profiles import measure_from_replay as M                       # noqa: E402
from suite.profiles import compare_archetypes as C                        # noqa: E402

G400 = M.load_game(os.path.join(M.REPLAY_DIR, "game_400.json"))
G403 = M.load_game(os.path.join(M.REPLAY_DIR, "game_403.json"))


def approx(a, b, tol=1e-6):
    assert abs(a - b) <= tol, (a, b)


def test_stat_and_wilson():
    s = P.stat([1, 2, 3, 4])
    approx(s["mean"], 2.5)
    approx(s["sd"], 1.2909944487358056)
    approx(s["lo"], 2.5 - 3.182 * s["sd"] / 2)
    assert P.stat([])["mean"] is None
    one = P.stat([5])
    assert one["mean"] == 5 and one["sd"] is None and one["lo"] is None
    assert P.stat([0, 0, 1])["lo"] == 0.0            # non-negative data: interval clipped at 0
    w = P.wilson(0, 15)
    assert w["p"] == 0 and w["lo"] == 0 and 0.15 < w["hi"] < 0.25, w
    w = P.wilson(5, 15)
    assert 0.15 < w["lo"] < w["p"] < w["hi"] < 0.6, w
    assert P.wilson(0, 0)["p"] is None


def test_measure_game_400():
    # hand-checked against raw turn_states / events (Urza = seat 1, Kykar = seat 0)
    m = M.seat_metrics(G400, 1)
    assert m["own_turns"] == 12
    assert m["creature_power"][4] == 7 and m["creature_power"][7] == 42      # own turns 5 and 8
    assert sum(m["damage_to_kykar"]) == 71 and m["killed_kykar_at"] == 12
    assert sum(m["spells_cast"]) == 10 and m["wipes"] == [] and m["removal_on_us"] == 0
    p = M.seat_metrics(G400, 2)                                              # Party Time cast Dusk on the last turn
    assert p["wipes"] == [12] and p["killed_kykar_at"] is None
    assert p["wipe_creatures_lost"][0]["all"] == 20 and p["wipe_creatures_lost"][0]["kykar"] == 0
    r = M.seat_metrics(G400, 3)
    assert r["eliminated"] is True and r["own_turns"] == 10 and r["creature_power"][7] == 16


def test_measure_game_403():
    m = M.seat_metrics(G403, 2)                                              # Party Time, Austere Command on own turn 10
    assert m["wipes"] == [10] and m["wipe_creatures_lost"][0] == {"all": 15, "kykar": 6}
    assert sum(m["damage_to_kykar"]) == 4 and sum(m["spells_cast"]) == 15 and m["removal_on_us"] == 1
    u = M.seat_metrics(G403, 0)
    assert u["creature_power"][4] == 4 and u["creature_power"][7] == 31 and u["eliminated"] is True
    assert sum(u["damage_to_kykar"]) == 3


def test_aggregate_and_roundtrip():
    ms = [M.seat_metrics(G400, 1), M.seat_metrics(G403, 0)]
    prof = M.aggregate("brc_urza_s_iron_alliance", ms, [400, 403], "img")
    assert P.validate_profile(prof) == [], P.validate_profile(prof)
    assert prof["n_games"] == 2
    approx(prof["curves"]["creature_power"][4]["mean"], 5.5)                  # (7 + 4) / 2
    approx(prof["curves"]["creature_power"][7]["mean"], 36.5)                 # (42 + 31) / 2
    assert prof["rates"]["kill_kykar_by_12"]["k"] == 1 and prof["rates"]["kill_kykar_by_8"]["k"] == 0
    assert prof["rates"]["eliminated"]["k"] == 1
    with tempfile.TemporaryDirectory() as d:
        path = P.save_profile(prof, d)
        assert os.path.basename(path) == "brc_urza_s_iron_alliance.json"
        back = P.load_profile(path)
        assert back == json.loads(json.dumps(prof))
        assert P.save_profile(back, d) == path


def test_schema_rejects_bad():
    prof = M.aggregate("x", [M.seat_metrics(G400, 1)], [400])
    bad = json.loads(json.dumps(prof))
    del bad["curves"]["lands"]
    assert any("lands" in b for b in P.validate_profile(bad))
    bad = json.loads(json.dumps(prof))
    bad["curves"]["life"] = bad["curves"]["life"][:5]
    assert P.validate_profile(bad)
    bad = json.loads(json.dumps(prof))
    bad["schema"] = "nope"
    try:
        P.save_profile(bad, tempfile.gettempdir())
        assert False, "should have raised"
    except ValueError:
        pass


def test_wipe_and_counter_text():
    w = lambda d: M._is_wipe({"kind": "spell", "desc": d})
    assert w("Destroy all creatures.") and w("Earthquake deals X damage to each creature without flying")
    assert not w("Goad all creatures your opponents control.") and not w("Destroy target creature.")
    assert M.COUNTER_RE.search("Counter target spell.") and not M.COUNTER_RE.search("Put a +1/+1 counter on target creature")


def test_real_measure_over_all_games():
    profs = M.measure()
    assert set(profs) == {"brc_urza_s_iron_alliance", "clb_party_time", "ltc_riders_of_rohan"}
    for p in profs.values():
        assert p["n_games"] == 15 and P.validate_profile(p) == []


def test_sim_parameters_read_from_source():
    t = C.read_templates()
    assert t["arti"]["g2"] == 2.2 and t["arti"]["wipe"] == 0.03 and t["aggro"]["burn"] == 1
    assert len(t) == 10
    a = C.sim_params("ltc_riders_of_rohan", t)
    approx(a["g2"], t["aggro"]["g2"] * (22.5 / 25) ** 0.5)
    pw, dm, kill = C.model_curves(t["arti"], n=300)
    assert len(pw) == 12 and pw[0] < pw[4] < pw[9] and all(0 <= k <= 1 for k in kill)


def main():
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok", name)
    print("%d tests passed" % n)


if __name__ == "__main__":
    main()
