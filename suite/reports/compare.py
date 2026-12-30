"""Forge and sim side by side: the discrepancy list, the Markdown report and the short chat summary."""
import math

from .loss_cause import LABEL, ORDER
from .stats import MAX_TURN

MIN_GAMES = 8            # a turn is compared only if at least this many games of each source reached it
CLEAR = 3.0              # gap / its standard error. 3 rather than 2 because dozens of numbers are compared at once
# explanations already established elsewhere in this repo; everything else is reported without a reason
KNOWN = {
    "turn Kykar was first cast (games where it was cast)": "pilot: the Forge AI casts Kykar later (forge/replay/RESULTS_after_fixes.md, Test B)",
}


def gap(f, s):
    """difference sim - Forge with its size in standard errors (z) and in standard deviations (d); None if either side has too few games"""
    if not f or not s or f["n"] < MIN_GAMES or s["n"] < MIN_GAMES:
        return None
    diff = s["mean"] - f["mean"]
    se = math.sqrt(f["sd"] ** 2 / f["n"] + s["sd"] ** 2 / s["n"])
    sd = math.sqrt((f["sd"] ** 2 + s["sd"] ** 2) / 2)
    if not sd:
        return {"forge": f["mean"], "sim": s["mean"], "diff": diff, "z": 0.0 if not diff else math.inf, "d": 0.0 if not diff else math.inf, "n": f["n"]}
    return {"forge": f["mean"], "sim": s["mean"], "diff": diff, "z": diff / se, "d": diff / sd, "n": f["n"]}


def discrepancies(F, S):
    """every compared number, biggest gap first (in standard deviations), as dicts with `metric`"""
    rows = []
    for k in F["scalars"]:
        x = gap(F["scalars"][k], S["scalars"][k])
        if x:
            rows.append(dict(x, metric=k, kind="game"))
    for c in F["curves"]:
        for t in range(1, MAX_TURN + 1):
            x = gap(F["curves"][c][t], S["curves"][c][t])
            if x:
                rows.append(dict(x, metric=f"{c}, own turn {t}", kind="turn"))
    for x in rows:
        x["clear"] = abs(x["z"]) >= CLEAR
        x["why"] = KNOWN.get(x["metric"], "")
    return sorted(rows, key=lambda x: (-abs(x["d"]), x["metric"]))


def _pct(n, d):
    return f"{100 * n / d:.0f}%" if d else "-"


def _n(x):
    return "-" if x is None else f"{x['mean']:.2f}"


def _table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows] + [""]


def _groups(F, S, key, top):
    """top `top` of each source; ties are broken by the other source, then by name"""
    f, s = F[key], S[key]
    a = sorted(f, key=lambda k: (-f[k], -s[k], k))[:top]
    b = sorted(s, key=lambda k: (-s[k], -f[k], k))[:top]

    def rows(keys):
        return [(i, " + ".join(k), f"{f[k]} ({_pct(f[k], F['games'])})", f"{s[k]} ({_pct(s[k], S['games'])})") for i, k in enumerate(keys, 1)]
    return rows(a), rows(b)


def markdown(F, S, per_game, info):
    """per_game: game_stats rows of the Forge games; info: strings describing the inputs"""
    o = ["# Forge versus sim: group statistics", ""]
    o += [f"- Forge: {F['games']} recorded games, {F['won']} won. {info['forge']}", f"- Sim: {S['games']} games, {S['won']} won. {info['sim']}", ""]
    o += ["**Read this first**", "",
          "- The opponents are different (Forge: three precons played by its AI; sim: abstract opponents), and so is the pilot. A gap is a place to look, not proof of a sim bug.",
          f"- Forge has only {F['games']} games. A gap is marked `clear` when it is at least {CLEAR:g} times its standard error; the rest may be chance.",
          "- Cards are never ranked by win rate, and no table says a card is good.", ""]
    o += ["## 1. Where they differ most", "", "Sorted by the size of the gap compared with the normal spread between games (gap / standard deviation).", ""]
    rows = discrepancies(F, S)
    o += _table(["#", "Statistic", "Forge", "Sim", "Gap / spread", "Verdict", "Known reason"],
                [(i, x["metric"], f"{x['forge']:.2f}", f"{x['sim']:.2f}", f"{x['d']:+.2f}", "clear" if x["clear"] else "may be chance", x["why"]) for i, x in enumerate(rows[:25], 1)])
    o += ["## 2. Per game", ""]
    o += _table(["Statistic (average per game)", "Forge", "Sim"], [(k, _n(F["scalars"][k]), _n(S["scalars"][k])) for k in F["scalars"]])
    o += ["## 3. By our own turn", "", f"Averages over the games that got that far. `-` = no game. Fewer than {MIN_GAMES} Forge games: shown in brackets, not compared.", ""]
    for c in F["curves"]:
        def cell(x):
            return "-" if x is None else (f"{x['mean']:.1f}" if x["n"] >= MIN_GAMES else f"({x['mean']:.1f})")
        o += [f"**{c[0].upper() + c[1:]}**" + (" (on that turn and until our next one)" if c.startswith("damage") else " (cast on that turn)" if c == "spells" else " (end of our turn)"), ""]
        o += _table(["Source"] + [str(t) for t in range(1, MAX_TURN + 1)], [["Forge"] + [cell(F["curves"][c][t]) for t in range(1, MAX_TURN + 1)],
                                                                            ["Sim"] + [cell(S["curves"][c][t]) for t in range(1, MAX_TURN + 1)]])
    for key, title, top in (("pairs", "4. Pairs cast in the same turn (top 20)", 20), ("triples", "5. Groups of three cast in the same turn (top 10)", 10)):
        a, b = _groups(F, S, key, top)
        o += [f"## {title}", "", "Number of games where it happened at least once.", "", "Most common in Forge:", ""] + _table(["#", "Cards", "Forge games", "Sim games"], a)
        o += ["Most common in the sim:", ""] + _table(["#", "Cards", "Forge games", "Sim games"], b)
    o += ["## 6. Tutors and what they fetched", "", "Real library searches only. Digging (Confounding Riddle), scrying and searches for lands are left out.", ""]
    keys = sorted(set(F["tutors"]) | set(S["tutors"]), key=lambda k: (k[0], -(F["tutors"][k] / F["games"] + S["tutors"][k] / S["games"]), k[1]))
    seen, trs = {}, []
    for k in keys:
        seen[k[0]] = seen.get(k[0], 0) + 1
        if seen[k[0]] <= 8 or F["tutors"][k]:
            trs.append((k[0], k[1], F["tutors"][k], S["tutors"][k]))
    o += _table(["Tutor", "Found (top 8 each)", f"Forge ({F['games']} games)", f"Sim ({S['games']} games)"], trs)
    o += ["## 7. Why games were lost", "", "Each loss is counted once under its main cause (first rule that applies, top to bottom). `Any` counts every rule that applied.", ""]
    o += _table(["Cause", "Forge main", "Forge any", "Sim main", "Sim any"],
                [(LABEL[c], F["primary"][c], F["any"][c], _pct(S["primary"][c], S["losses"]), _pct(S["any"][c], S["losses"])) for c in ORDER]
                + [("**Losses**", F["losses"], "", S["losses"], "")])
    o += ["How the last point was lost:", ""] + _table(["Ending", "Forge", "Sim"], [(k, F["ending"][k], _pct(S["ending"][k], S["losses"])) for k in sorted(set(F["ending"]) | set(S["ending"]))])
    o += ["Forge losses one by one:", ""]
    o += _table(["Game", "Main cause", "All causes", "Ending", "Details"],
                [(r["game_id"], LABEL[r["loss"]["primary"]], ", ".join(r["loss"]["causes"]), r["loss"]["ending"],
                  "; ".join(f"{k}: {', '.join(v) if isinstance(v, list) else ', '.join(f'{a} {b}' for a, b in v.items()) if isinstance(v, dict) else v}" for k, v in r["loss"]["detail"].items()) or "-")
                 for r in per_game if r["loss"]])
    o += ["## 8. What the data cannot show", ""]
    for name in ("forge", "sim"):
        o += [f"**{name.capitalize()}**", ""] + [f"- {m['field']}: {m['why']}" for m in info[name + "_missing"]] + [""]
    o += [f"In the sim, {S['inferred_casts']} of {S['casts']} casts were worked out from before-and-after states because the tracer has no event for them."]
    if F["unknown_type"] or S["unknown_type"]:
        o += ["Card type unknown (counted as noncreature): " + ", ".join(sorted(set(F["unknown_type"]) | set(S["unknown_type"]))) + "."]
    return "\n".join(o) + "\n"


def summary(F, S, path):
    rows = [x for x in discrepancies(F, S)]
    clear = [x for x in rows if x["clear"]]
    top, used = [], set()
    for x in clear:                                           # one line per statistic, not ten for ten turns of the same curve
        base = x["metric"].split(", own turn")[0]
        if base not in used:
            used.add(base)
            top.append(x)
    o = [f"Compared {F['games']} real Forge games with {S['games']} sim games.",
         f"{len(clear)} of {len(rows)} numbers differ clearly. Biggest gaps:"]
    o += [f"  - {x['metric']}: Forge {x['forge']:.1f}, sim {x['sim']:.1f}" for x in top[:5]] or ["  - none"]
    for name, A in (("Forge", F), ("Sim", S)):
        if A["losses"]:
            best = sorted(A["primary"].items(), key=lambda kv: (-kv[1], ORDER.index(kv[0])))[:3]
            o.append(f"Main reasons for losing, {name} ({A['losses']} losses): " + "; ".join(f"{LABEL[c]} {_pct(n, A['losses'])}" for c, n in best) + ".")
    o.append(f"Different opponents and pilots, and only {F['games']} Forge games: use this to find what to check, not as proof.")
    o.append(f"Full report: {path}")
    return "\n".join(o)
