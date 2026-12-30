"""Side-by-side: the sim's abstract opponent archetypes vs measured Forge profiles.

The sim's opponent parameters are read (never imported: src/kykar_politics.py runs simulations on import) from
the source files with `ast`, so this stays in step with the code. The sim's opponent turn loop
(src/kykar_sim.py Game.opp_turn) is re-created here only as a small Monte Carlo of the opponent's own board and
damage, with NO blockers, NO removal on the opponent and a fixed share of attacks aimed at Kykar.
That makes the model's damage an upper bound for "what the sim assumes this opponent can do to us".
"""
import ast
import os
import random

from .profile import fmt, TURNS

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "src")

# Which sim archetype stands in for each measured deck. A judgement call, stated in docs/PROFILES.md.
MAPPING = {
    "brc_urza_s_iron_alliance": {"archetype": "arti", "from": "PL_TPL", "win_rate": None},
    "clb_party_time": {"archetype": "value", "from": "PL_TPL", "win_rate": None},
    "ltc_riders_of_rohan": {"archetype": "aggro", "from": "PL_TPL", "win_rate": 22.5,
                            "note": "Top-100 entry 'Eowyn/Aragorn' (aggro, 22.5% win rate): g1/g2 scaled by (22.5/25)^0.5"},
}
PARAM_NAMES = ["g1", "g2", "ev", "fb", "wipe", "rem", "ctr"]      # positional order of pl_pa()


def _lit(node):
    return ast.literal_eval(node)


def read_templates(src_dir=SRC):
    """{name: params dict} for PL_TPL in src/kykar_politics.py (pl_pa(...) calls)."""
    with open(os.path.join(src_dir, "kykar_politics.py"), encoding="utf8") as f:
        tree = ast.parse(f.read())
    out = {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "PL_TPL" for t in n.targets):
            for k, v in zip(n.value.keys, n.value.values):
                d = dict(zip(PARAM_NAMES, [_lit(a) for a in v.args]))
                d.update({kw.arg: _lit(kw.value) for kw in v.keywords})
                d.setdefault("combo", 0.0)
                d.setdefault("ct", 99)
                d.setdefault("gain", 0)
                out[_lit(k)] = d
    return out


def sim_params(deck_id, templates=None):
    templates = templates or read_templates()
    m = MAPPING[deck_id]
    d = dict(templates[m["archetype"]])
    if m.get("win_rate"):
        f = (m["win_rate"] / 25.0) ** 0.5
        d["g1"] *= f
        d["g2"] *= f
    d["_mapping"] = m
    return d


def model_curves(a, n=4000, seed=7, share=1.0 / 3.0):
    """Monte Carlo of the sim's opponent loop (see module doc). Returns per-round mean power, mean damage to
    Kykar, and P(cumulative damage to Kykar >= 40) by round."""
    r = random.Random(seed)
    pw = [0.0] * TURNS
    dm = [0.0] * TURNS
    kill = [0] * TURNS
    for _ in range(n):
        P, cum, dead = 0.0, 0.0, False
        for t in range(1, TURNS + 1):
            g = a["g1"] if t <= 3 else a["g2"]
            if "exp" in a and t >= 4:
                g += a["exp"] * P
            P = min(60.0, P + max(0.0, r.gauss(g, g * 0.4)))
            if t >= 5 and r.random() < a["wipe"]:
                P *= 0.4
            swing = P * r.uniform(0.5, 0.9)
            if "burn" in a and t >= 4:
                swing += a["burn"]
            d = swing * share
            pw[t - 1] += P
            dm[t - 1] += d
            cum += d
            if cum >= 40:
                dead = True
            kill[t - 1] += dead
    return [x / n for x in pw], [x / n for x in dm], [x / n for x in kill]


def compare_rows(profile, templates=None):
    """List of (metric, sim value text, measured text, reading) rows for one measured profile."""
    a = sim_params(profile["deck_id"], templates)
    pw, dm, kill = model_curves(a)
    c, r = profile["curves"], profile["rates"]
    rows = []
    for t in (3, 5, 8, 10):
        rows.append(("board power, own turn %d" % t, "%.1f" % pw[t - 1], fmt(c["creature_power"][t - 1], 1) + " n=%d" % c["creature_power"][t - 1]["n"]))
    for t in (5, 8, 10):
        rows.append(("damage to Kykar, own turn %d (model: unblocked, 1/3 of attacks)" % t, "%.1f" % dm[t - 1], fmt(c["damage_to_kykar"][t - 1], 1)))
    cum = lambda arr, t: sum(arr[:t])
    for t in (5, 8, 10):
        meas = sum(c["damage_to_kykar"][k]["mean"] or 0 for k in range(t))
        rows.append(("cumulative damage to Kykar by turn %d" % t, "%.1f" % cum(dm, t), "%.1f" % meas))
    rows.append(("wipes per game (sim: wipe rate x own turns 5-10)", "%.2f" % (a["wipe"] * 6), fmt(r["wipes_per_game"], 2)))
    rows.append(("targeted removal on us per game (sim: rem x 10 turns)", "%.2f" % (a["rem"] * 10), fmt(r["removal_on_us_per_game"], 2)))
    rows.append(("counterspells per game (sim 'ctr' = chance to counter a key spell of ours, per opponent)", "%.2f" % a["ctr"], fmt(r["counterspells_per_game"], 2)))
    rows.append(("life gain per own turn from turn 3 (sim 'gain')", "%d" % a["gain"], "%.1f" % _mean_gain(c)))
    rows.append(("P(kills Kykar by own turn 8 / 10 / 12). Sim: this opponent ALONE reaches 40 damage; Forge: this deck lands the last damage, with the other two opponents also hitting", "%.0f%% / %.0f%% / %.0f%%" % (100 * kill[7], 100 * kill[9], 100 * kill[11]),
                 "%s / %s / %s" % tuple("%.0f%%" % (100 * r["kill_kykar_by_%d" % t]["p"]) for t in (8, 10, 12))))
    rows.append(("extra draws / monarch draws per own turn", "not modelled", "%.2f / %.2f" % (r["extra_draws_per_own_turn"]["mean"], r["monarch_draws_per_own_turn"]["mean"])))
    return a, rows


def _mean_gain(c):
    v = [s["mean"] for s in c.get("_gain", [])]
    return (sum(v) / len(v)) if v else float("nan")


def markdown(profiles):
    tpl = read_templates()
    out = []
    for deck_id, p in profiles.items():
        a, rows = compare_rows(_with_gain(p), tpl)
        m = a["_mapping"]
        out.append("#### %s  (sim stand-in: `%s`%s)\n" % (deck_id, m["archetype"], ", " + m["note"] if m.get("note") else ""))
        out.append("Sim parameters used: " + ", ".join("%s=%s" % (k, a[k]) for k in a if not k.startswith("_")) + "\n")
        out.append("| metric | sim assumes | Forge measured (95% interval) |\n|---|---|---|")
        for row in rows:
            out.append("| %s | %s | %s |" % row)
        out.append("")
    return "\n".join(out)


def _with_gain(p):
    q = dict(p)
    q["curves"] = dict(p["curves"])
    q["curves"]["_gain"] = p["curves_extra"]["life_gain"][2:]
    return q
