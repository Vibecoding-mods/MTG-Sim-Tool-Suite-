"""CLI:  python -m suite.profiles measure [--replay DIR] [--out DIR]
       python -m suite.profiles compare [--profiles DIR]
       python -m suite.profiles show NAME [--profiles DIR]
"""
import argparse
import glob
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from suite.profiles.profile import save_profile, load_profile, fmt, CURVES   # noqa: E402
from suite.profiles import measure_from_replay, compare_archetypes             # noqa: E402

DEFAULT_OUT = os.path.join(ROOT, "data", "profiles")


def _load_all(folder):
    return {os.path.basename(f)[:-5]: load_profile(f) for f in sorted(glob.glob(os.path.join(folder, "*.json")))}


def show(p):
    print("%s  commander=%s  n_games=%d  confidence=%s" % (p["deck_id"], p["commander"], p["n_games"], p["confidence"]))
    print("own turn      " + " ".join("%5d" % t for t in p["turns"]))
    allc = dict(p["curves"]); allc.update(p.get("curves_extra", {}))
    for name, col in allc.items():
        print("%-14s" % name[:14] + " ".join("%5s" % ("-" if s["mean"] is None else "%.1f" % s["mean"]) for s in col))
    print("%-14s" % "n games" + " ".join("%5d" % s["n"] for s in p["curves"]["creature_power"]))
    for k, v in p["rates"].items():
        if isinstance(v, dict) and ("mean" in v or "k" in v):
            print("%-44s %s" % (k, fmt(v, 2)))
        else:
            print("%-44s %s" % (k, v))
    print("limits:")
    for x in p["limits"]:
        print(" - " + x)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m suite.profiles")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure"); m.add_argument("--replay", default=measure_from_replay.REPLAY_DIR); m.add_argument("--out", default=DEFAULT_OUT)
    c = sub.add_parser("compare"); c.add_argument("--profiles", default=DEFAULT_OUT)
    s = sub.add_parser("show"); s.add_argument("name"); s.add_argument("--profiles", default=DEFAULT_OUT)
    a = ap.parse_args(argv)
    if a.cmd == "measure":
        profs = measure_from_replay.measure(a.replay)
        for d, p in profs.items():
            print("wrote", save_profile(p, a.out), "(n=%d)" % p["n_games"])
    elif a.cmd == "compare":
        print(compare_archetypes.markdown(_load_all(a.profiles)))
    else:
        path = os.path.join(a.profiles, a.name + ".json")
        if not os.path.exists(path):
            sys.exit("no profile %s; have: %s" % (a.name, ", ".join(sorted(_load_all(a.profiles)))))
        show(load_profile(path))


if __name__ == "__main__":
    main()
