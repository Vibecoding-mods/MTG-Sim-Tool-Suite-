"""Opponent profile record: statistics helpers, schema check, JSON save/load.

A profile is a plain dict (see schema.md). Every number that is a measurement is a "stat" dict
{"n", "mean", "sd", "lo", "hi"} (lo/hi = 95% interval of the mean, t-based) or a "prop" dict
{"k", "n", "p", "lo", "hi"} (Wilson 95% interval). Stdlib only.
"""
import json
import math
import os

SCHEMA = "profile/1"
TURNS = 12                      # curves cover own turns 1..12
CURVES = ("creature_power", "damage_to_kykar", "spells_cast", "lands", "life")
EXTRA_CURVES = ("damage_total", "life_gain")
RATE_STATS = ("wipes_per_game", "removal_on_us_per_game", "counterspells_per_game",
              "extra_draws_per_own_turn", "monarch_draws_per_own_turn",
              "commander_damage_to_kykar_per_game", "player_targeted_effects_on_kykar_per_game",
              "own_turns_played")
RATE_PROPS = ("kill_kykar_by_8", "kill_kykar_by_10", "kill_kykar_by_12", "eliminated", "any_wipe",
              "any_removal_on_us")

# two-sided 95% t critical values, df 1..30 (df > 30 -> 1.96 + small correction)
_T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145,
        2.131, 2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048,
        2.045, 2.042]


def t95(df):
    if df < 1:
        return None
    if df <= 30:
        return _T95[df - 1]
    return 1.96 + 2.4 / df


def stat(values):
    """Mean, sample sd and 95% t-interval of a list of numbers. n=0 -> mean None; n=1 -> sd/lo/hi None."""
    v = [float(x) for x in values if x is not None]
    n = len(v)
    if n == 0:
        return {"n": 0, "mean": None, "sd": None, "lo": None, "hi": None}
    m = sum(v) / n
    if n == 1:
        return {"n": 1, "mean": m, "sd": None, "lo": None, "hi": None}
    sd = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1))
    h = t95(n - 1) * sd / math.sqrt(n)
    lo = max(0.0, m - h) if min(v) >= 0 else m - h      # counts and powers cannot go below 0
    return {"n": n, "mean": m, "sd": sd, "lo": lo, "hi": m + h}


def wilson(k, n, z=1.96):
    """Wilson 95% interval for k successes in n trials."""
    if n <= 0:
        return {"k": k, "n": n, "p": None, "lo": None, "hi": None}
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return {"k": k, "n": n, "p": p, "lo": max(0.0, c - h), "hi": min(1.0, c + h)}


def new_profile(deck_id, **kw):
    p = {"schema": SCHEMA, "deck_id": deck_id, "deck_label": kw.get("deck_label", deck_id),
         "commander": kw.get("commander"), "source": kw.get("source", {}), "n_games": kw.get("n_games", 0),
         "turns": list(range(1, TURNS + 1)), "curves": {}, "rates": {}, "limits": kw.get("limits", []),
         "confidence": kw.get("confidence", "measured")}
    return p


def validate_profile(p):
    """Return a list of problems (empty = OK)."""
    bad = []
    if p.get("schema") != SCHEMA:
        bad.append("schema must be %r" % SCHEMA)
    for k in ("deck_id", "commander", "source", "n_games", "turns", "curves", "rates", "limits", "confidence"):
        if k not in p:
            bad.append("missing field " + k)
    if bad:
        return bad
    if p["turns"] != list(range(1, TURNS + 1)):
        bad.append("turns must be 1..%d" % TURNS)
    if p["confidence"] not in ("measured", "template"):
        bad.append("confidence must be measured|template")
    for name in CURVES:
        c = p["curves"].get(name)
        if c is None:
            bad.append("missing curve " + name)
        elif len(c) != TURNS:
            bad.append("curve %s needs %d entries" % (name, TURNS))
        else:
            for i, s in enumerate(c):
                bad += _check_stat(s, "curve %s[%d]" % (name, i))
    for name in RATE_STATS:
        if name not in p["rates"]:
            bad.append("missing rate " + name)
        else:
            bad += _check_stat(p["rates"][name], "rate " + name)
    for name in RATE_PROPS:
        r = p["rates"].get(name)
        if r is None:
            bad.append("missing rate " + name)
        elif set(r) < {"k", "n", "p", "lo", "hi"}:
            bad.append("rate %s is not a prop dict" % name)
        elif r["n"] and not (0 <= r["k"] <= r["n"]):
            bad.append("rate %s has k outside 0..n" % name)
    return bad


def _check_stat(s, where):
    if not isinstance(s, dict) or not {"n", "mean", "sd", "lo", "hi"} <= set(s):
        return [where + " is not a stat dict"]
    if s["n"] and s["mean"] is not None and s["lo"] is not None and not (s["lo"] <= s["mean"] <= s["hi"]):
        return [where + " mean outside its interval"]
    return []


def save_profile(p, folder):
    bad = validate_profile(p)
    if bad:
        raise ValueError("invalid profile: " + "; ".join(bad[:5]))
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, p["deck_id"] + ".json")
    with open(path, "w", encoding="utf8") as f:
        json.dump(p, f, indent=1, sort_keys=False)
        f.write("\n")
    return path


def load_profile(path):
    with open(path, encoding="utf8") as f:
        p = json.load(f)
    bad = validate_profile(p)
    if bad:
        raise ValueError("invalid profile %s: %s" % (path, "; ".join(bad[:5])))
    return p


def fmt(s, nd=1):
    """'mean (lo to hi)' for a stat, 'k/n' for a prop; '-' when empty."""
    if s is None:
        return "-"
    if "k" in s:
        return "-" if s["p"] is None else "%d/%d (%.0f%%, %.0f-%.0f%%)" % (s["k"], s["n"], 100 * s["p"], 100 * s["lo"], 100 * s["hi"])
    if s["mean"] is None:
        return "-"
    if s["lo"] is None:
        return "%.*f (n=%d)" % (nd, s["mean"], s["n"])
    return "%.*f (%.*f to %.*f)" % (nd, s["mean"], nd, s["lo"], nd, s["hi"])
