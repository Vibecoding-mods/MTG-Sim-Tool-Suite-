"""Tests for suite.profiles.to_sim and src/kykar_meas.py (plain asserts, offline: reads data/profiles and runs the sim in child processes).

Run:  python tests/suite/test_to_sim.py        (from anywhere; exit code 0 = all pass)
"""
import json
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from suite.profiles import to_sim as T                                   # noqa: E402
from suite.profiles.profile import load_profile                          # noqa: E402

SRC = os.path.join(ROOT, "src")
DECK = os.path.join(ROOT, "decks", "Kykar Flow.txt")
PARAMS = {"g1", "g2", "ev", "fb", "wipe", "rem", "ctr", "combo", "ct", "gain", "burn"}


def approx(a, b, tol=1e-3):
    assert abs(a - b) <= tol, (a, b)


def prof(deck):
    return load_profile(os.path.join(T.PROFILE_DIR, deck + ".json"))


def sim(script, mode, n, env_pod=None, extra=()):
    env = dict(os.environ)
    env.pop("SIM_POD", None)
    if env_pod:
        env["SIM_POD"] = env_pod
    r = subprocess.run([sys.executable, os.path.join(SRC, script), "eval", str(n), "0", "1", DECK, *extra],
                       capture_output=True, text=True, env=env, timeout=900)
    assert r.returncode == 0, r.stderr[-500:]
    return [ln for ln in r.stdout.splitlines() if ln.strip()]


def test_party_time_hand_checked():
    # numbers read straight from data/profiles/clb_party_time.json (see docs/PROFILES.md section 1)
    m = T.to_sim(prof("clb_party_time"))
    p = m["params"]
    approx(p["g1"], 2.5333333 / 3)                      # power turn 3 / 3 = 0.8444
    approx(p["g2"], (18.0769231 - 2.5333333) / 5)       # (turn 8 - turn 3) / 5 = 3.1087
    approx(p["wipe"], 0.5333333 / (10.7333333 - 4))     # 0.0792
    approx(p["rem"], 0.1333333 / 10.7333333)            # 0.0124
    approx(p["gain"], (0.0666667 + 0.3333333 + 0.2 + 0.5333333 + 1.4666667 + 4.9230769) / 6)
    assert p["ctr"] == 0.0 and p["combo"] == 0.0 and p["ct"] == 99 and p["burn"] == 0.0
    assert "exp" not in p                               # 18.1 < 3 x 6.1: no snowball
    assert (p["ev"], p["fb"]) == (0.3, 0.15)
    assert m["model"] == "measured, n=15"


def test_urza_snowball_fit():
    m = T.to_sim(prof("brc_urza_s_iron_alliance"))
    p = m["params"]
    assert 0.5 <= p["exp"] <= 0.8 and p["g2"] >= 0, p
    assert p["wipe"] == 0.0
    # replay the sim's recurrence P(t) = P(t-1)(1+exp) + g2 and compare to the measured power at turn 8
    P = T.power_at(prof("brc_urza_s_iron_alliance"), 3)
    for _ in range(5):
        P = P + p["g2"] + p["exp"] * P
    approx(P, T.power_at(prof("brc_urza_s_iron_alliance"), 8), 0.05)
    assert m["sources"]["exp"]["kind"] == "derived"


def test_round_trip_and_flags():
    allm = T.load_all()
    assert set(allm) == set(T.DECKS)
    for deck, m in allm.items():
        assert PARAMS <= set(m["params"]) <= PARAMS | {"exp"}, m["params"].keys()
        json.loads(json.dumps(m["params"]))             # plain JSON numbers
        for k in m["params"]:
            e = m["sources"][k]
            assert e["source"] and e["rule"] and e["kind"] in ("measured", "derived", "archetype", "fixed")
            assert e["assumption"] is True              # n = 15 < 24: everything stays an ASSUMPTION
        for k in ("ev", "fb", "rem", "ctr", "combo", "ct"):
            assert m["sources"][k]["assumption"]
        assert any("noise" in t for t in m["not_applied"])
        assert T.sim_params(deck) == m["params"]
        # replaying the recurrence from the params gets near the measured turn-3 and turn-8 power
        P = 0.0
        for t in range(1, 9):
            g = m["params"]["g1"] if t <= 3 else m["params"]["g2"] + m["params"].get("exp", 0) * P
            P += g
            if t == 3:
                approx(P, T.power_at(prof(deck), 3), 1e-6)
        approx(P, T.power_at(prof(deck), 8), 0.05)
    pool, note = T.pool()
    assert len(pool) == 3 and note == "measured, n=15"


def test_default_pods_unchanged():
    a = sim("kykar_bonus.py", None, 60)
    b = sim("kykar_meas.py", None, 60)
    assert a == b and len(a) == 2 and a[0].startswith("TTS") and a[1].startswith("Top100"), (a, b)


def test_meas_pod_runs_200():
    for out in (sim("kykar_meas.py", None, 200, env_pod="MEAS"), sim("kykar_meas.py", None, 200, extra=("--pod", "MEAS"))):
        assert len(out) == 1, out
        pod, label, win = out[0].split("\t")
        assert "opponent model: measured, n=15" in pod and pod.startswith("MEAS")
        assert 0.0 <= float(win) <= 100.0
    both = sim("kykar_meas.py", None, 50, env_pod="ALL")
    assert [x.split("\t")[0][:4] for x in both] == ["TTS", "Top1", "MEAS"], both


def test_bad_pod_value_rejected():
    r = subprocess.run([sys.executable, os.path.join(SRC, "kykar_meas.py"), "eval", "10", "0", "1", DECK],
                       capture_output=True, text=True, env=dict(os.environ, SIM_POD="BOGUS"), timeout=120)
    assert r.returncode != 0 and "MEAS or ALL" in (r.stderr + r.stdout)


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    bad = 0
    for k, v in tests:
        try:
            v()
            print("PASS", k)
        except Exception as e:                          # noqa: BLE001
            bad += 1
            print("FAIL", k, type(e).__name__, e)
    print(f"{len(tests) - bad}/{len(tests)} passed")
    sys.exit(1 if bad else 0)
