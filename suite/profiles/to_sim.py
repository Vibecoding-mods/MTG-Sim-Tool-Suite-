"""Measured opponent profile (data/profiles/<deck>.json) -> the sim's opponent parameter dict.

The sim (src/kykar_sim.py Game.opp_turn) reads one dict per opponent: g1 g2 ev fb wipe rem ctr combo ct gain burn exp.
This module derives that dict from a profile by the rules in docs/PROFILES.md section 5, and records for EVERY parameter
its source number and whether it is an ASSUMPTION. It never imports the sim (the sim runs games on import).

Use:   python -m suite.profiles.to_sim            (table for all three decks)
       from suite.profiles.to_sim import to_sim, sim_params, load_all
"""
import json
import os

from .profile import load_profile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PROFILE_DIR = os.path.join(ROOT, "data", "profiles")
DECKS = ["brc_urza_s_iron_alliance", "clb_party_time", "ltc_riders_of_rohan"]
MIN_N = 24                    # spec: below this many games per deck every profile-driven number stays an ASSUMPTION
EXP_RATIO = 3.0               # power(turn 8) > 3 x power(turn 5) -> snowball: fit `exp` instead of a flat g2
# ev / fb are NOT in the replay events: they keep the archetype stand-in used by suite/profiles/compare_archetypes.py
# (Urza -> arti, Party Time -> value, Riders -> aggro).  ASSUMPTION.
EV_FB = {"brc_urza_s_iron_alliance": (0.4, 0.2, "arti"),
         "clb_party_time": (0.3, 0.15, "value"),
         "ltc_riders_of_rohan": (0.3, 0.15, "aggro")}
LABELS = {"brc_urza_s_iron_alliance": "MEAS Urza (Iron Alliance)",
          "clb_party_time": "MEAS Party Time (Nalia)",
          "ltc_riders_of_rohan": "MEAS Riders of Rohan (Eowyn)"}


def _m(stat):
    """mean of a stat dict (None when the stat is empty)"""
    return None if stat is None else stat.get("mean")


def power_at(p, turn):
    """mean creature_power at own turn `turn` (1-based)"""
    return _m(p["curves"]["creature_power"][turn - 1]) or 0.0


def _step(P, e, g):
    return P + g + e * P


def fit_exp(p3, p5, p8):
    """Snowball fit for the sim's recurrence  P(t) = P(t-1) * (1+exp) + g2  from round 4.
    g2 comes from the turn-5 constraint (so early power is not overshot), exp is bisected so turn 8 is hit.
    Returns (exp, g2, reached): reached False if even the largest exp with g2 >= 0 undershoots turn 8."""
    def g_for(e):                                       # P5 = (P3(1+e)+g)(1+e)+g  ->  g
        return max(0.0, (p5 - p3 * (1 + e) ** 2) / (2 + e))

    def p8_for(e):
        g = g_for(e)
        P = p3
        for _ in range(5):                              # rounds 4..8
            P = _step(P, e, g)
        return P
    lo, hi = 0.0, 3.0
    if p8_for(hi) < p8:
        return hi, g_for(hi), False
    for _ in range(80):
        mid = (lo + hi) / 2
        if p8_for(mid) < p8:
            lo = mid
        else:
            hi = mid
    e = (lo + hi) / 2
    return e, g_for(e), True


def _entry(value, kind, source, rule, n, force_assumption=False):
    return {"value": value, "kind": kind, "source": source, "rule": rule,
            "assumption": bool(force_assumption or kind != "measured" or n < MIN_N)}


def to_sim(p):
    """Profile dict -> {"deck", "label", "n", "model", "params": {sim dict}, "sources": {param: entry}, "not_applied": [...]}.
    Every entry has value, kind (measured | derived | archetype | fixed), source (the profile number), rule, assumption."""
    deck = p["deck_id"]
    n = p["n_games"]
    r = p["rates"]
    src = {}
    na = []
    p3, p5, p8 = power_at(p, 3), power_at(p, 5), power_at(p, 8)
    turns = _m(r["own_turns_played"])
    cp = p["curves"]["creature_power"]

    # --- g1: net growth rounds 1-3 (deaths already inside; no extra removal-on-opponent) ---
    g1 = p3 / 3.0
    src["g1"] = _entry(g1, "measured", f"creature_power mean own turn 3 = {p3:.3f}", "turn-3 power / 3", n)

    # --- g2 / exp ---
    snow = p5 > 0 and p8 > EXP_RATIO * p5
    if snow:
        e, g2, reached = fit_exp(p3, p5, p8)
        src["exp"] = _entry(e, "derived", f"power turn 3/5/8 = {p3:.2f}/{p5:.2f}/{p8:.2f}  (turn 8 is {p8 / p5:.1f}x turn 5)",
                            "bisect exp so that P(t)=P(t-1)(1+exp)+g2 hits turn 8" + ("" if reached else " (CAP: could not reach turn 8)"), n)
        src["g2"] = _entry(g2, "derived", f"power turn 3 and 5 = {p3:.2f}, {p5:.2f}", "g2 solved from the turn-5 constraint, >= 0", n)
    else:
        e = 0.0
        g2 = (p8 - p3) / 5.0
        src["g2"] = _entry(g2, "measured", f"creature_power mean own turn 8 = {p8:.3f}, turn 3 = {p3:.3f}",
                           "(turn-8 power - turn-3 power) / 5 rounds; turn 8 not 10 (n is 12-14 there)", n)

    # --- growth noise: measured, but opp_turn hard-codes gauss(g, 0.4 g) ---
    cv = {k: (cp[k - 1]["sd"] / cp[k - 1]["mean"]) if cp[k - 1]["mean"] else None for k in (5, 8)}
    na.append(f"growth noise: measured sd/mean {cv[5]:.2f} (turn 5), {cv[8]:.2f} (turn 8); the sim hard-codes 0.4 and "
              "opp_turn is not edited, so NOT applied")

    # --- wipe ---
    wpg = _m(r["wipes_per_game"])
    rounds = max(1.0, turns - 4.0)
    wipe = wpg / rounds
    src["wipe"] = _entry(wipe, "derived", f"wipes_per_game {wpg:.3f}, own_turns_played {turns:.2f}",
                         "wipes per game / (own turns - 4); the sim rolls it from round 5", n)
    fw = r["wipe_first_own_turn"].get("min")
    na.append(f"wipe start round: profile first wipe = own turn {fw}; the sim fixes round 5, NOT applied")
    na.append("wipe damage to us (wipe_creatures_lost.kykar_mean): the sim's wipe() is unchanged, NOT applied")

    # --- rem ---
    rpg = _m(r["removal_on_us_per_game"])
    src["rem"] = _entry(rpg / turns, "derived", f"removal_on_us_per_game {rpg:.3f}, own_turns_played {turns:.2f}",
                        "removal per game / own turns; the sim still scales it by min(1.5, 0.5 + threat/10). ASSUMPTION: Forge's AI "
                        "spreads removal over all opponents, a human table aims more at the leader", n, True)

    # --- ctr ---
    cpg = _m(r["counterspells_per_game"])
    ctr = cpg if cpg >= 0.1 else 0.0
    src["ctr"] = _entry(ctr, "derived", f"counterspells_per_game {cpg:.3f}",
                        "per-game rate used as the per-key-spell chance only when >= 0.1, else 0", n, True)

    # --- gain: straight copy, mean over turns 3..8 ---
    lg = [_m(s) or 0.0 for s in p["curves_extra"]["life_gain"][2:8]]
    src["gain"] = _entry(sum(lg) / len(lg), "measured", "life_gain curve means, own turns 3..8: " + ", ".join(f"{x:.2f}" for x in lg),
                         "mean over turns 3..8 (the sim applies it from round 3)", n)

    # --- burn ---
    tgt = _m(r["player_targeted_effects_on_kykar_per_game"])
    src["burn"] = _entry(tgt / turns, "derived", f"player_targeted_effects_on_kykar_per_game {tgt:.3f}",
                         "per game / own turns (the sim adds it as flat damage per round from round 4)", n)

    # --- combo / ct: none of the three decks has a real combo ---
    src["combo"] = _entry(0.0, "fixed", "no combo in these decks", "only filled when a deck has a real combo", n, True)
    src["ct"] = _entry(99, "fixed", "no combo in these decks", "round combo may start; 99 = never", n, True)

    # --- ev / fb: archetype stand-in ---
    ev, fb, arch = EV_FB[deck]
    src["ev"] = _entry(ev, "archetype", f"sim archetype '{arch}' (not in the replay events)", "keep the archetype value", n, True)
    src["fb"] = _entry(fb, "archetype", f"sim archetype '{arch}' (not in the replay events)", "keep the archetype value", n, True)

    na.append("monarch draws %.2f and extra draws %.2f per own turn: not modelled by opp_turn, NOT applied" %
              (_m(r["monarch_draws_per_own_turn"]), _m(r["extra_draws_per_own_turn"])))

    params = {k: src[k]["value"] for k in ("g1", "g2", "ev", "fb", "wipe", "rem", "ctr", "combo", "ct", "gain", "burn")}
    if snow:
        params["exp"] = src["exp"]["value"]
    return {"deck": deck, "label": LABELS.get(deck, deck), "n": n, "model": f"measured, n={n}",
            "params": params, "sources": src, "not_applied": na}


def sim_params(deck_id):
    """just the sim dict for one of the three decks"""
    return to_sim(load_profile(os.path.join(PROFILE_DIR, deck_id + ".json")))["params"]


def load_all(profile_dir=PROFILE_DIR, decks=None):
    """{deck_id: to_sim(...)} for the measured profiles (confidence 'measured' only)"""
    out = {}
    for d in (decks or DECKS):
        p = load_profile(os.path.join(profile_dir, d + ".json"))
        assert p.get("confidence") == "measured", d
        out[d] = to_sim(p)
    return out


def pool(profile_dir=PROFILE_DIR):
    """{pod name: sim dict} for the MEAS pod and the printed model note, e.g. 'measured, n=15' (min n over the decks)"""
    allm = load_all(profile_dir)
    n = min(m["n"] for m in allm.values())
    return {m["label"]: dict(m["params"]) for m in allm.values()}, f"measured, n={n}"


def render(m):
    lines = [f"{m['label']}   (opponent model: {m['model']})"]
    for k in ("g1", "g2", "exp", "ev", "fb", "wipe", "rem", "ctr", "combo", "ct", "gain", "burn"):
        if k in m["sources"]:
            e = m["sources"][k]
            lines.append(f"  {k:5s} = {e['value']:.4f}  [{e['kind']}{', ASSUMPTION' if e['assumption'] else ''}]  {e['source']}  | {e['rule']}")
    for t in m["not_applied"]:
        lines.append("  not applied: " + t)
    return "\n".join(lines)


if __name__ == "__main__":
    for mm in load_all().values():
        print(render(mm))
        print()
    print(json.dumps({k: v["params"] for k, v in load_all().items()}, indent=1))
