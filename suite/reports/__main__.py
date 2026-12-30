"""CLI:  python -m suite.reports compare --forge forge/replay --sim-games 500 [--pod TTS|Top100] [--deck LIST] [--out results/report.md]"""
import argparse
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from suite.events import from_forge, from_sim               # noqa: E402
from suite.reports.compare import markdown, summary         # noqa: E402
from suite.reports.stats import aggregate, game_stats       # noqa: E402


def compare(forge_dir, sim_games, pod, deck, out):
    fr = [game_stats(g) for g in from_forge.load_dir(forge_dir)]
    sr = [game_stats(g) for g in from_sim.iter_sim(sim_games, pod=pod, deck=deck)]
    F, S = aggregate(fr), aggregate(sr)
    info = {"forge": f"Folder `{os.path.basename(os.path.abspath(forge_dir))}`.", "sim": f"Opponents: {pod} pod. Deck list: `{os.path.basename(deck)}`.",
            "forge_missing": from_forge.MISSING, "sim_missing": from_sim.MISSING}
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(markdown(F, S, fr, info))
    return F, S


def positive(x):
    if int(x) < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return int(x)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m suite.reports")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("compare", help="Forge games and sim games side by side")
    c.add_argument("--forge", default=os.path.join(ROOT, "forge", "replay"), help="folder with game_*.json")
    c.add_argument("--sim-games", type=positive, default=500)
    c.add_argument("--pod", choices=("TTS", "Top100"), default="TTS")
    c.add_argument("--deck", default=from_sim.DECK, help="deck list for the sim (default: the list used in the recorded games)")
    c.add_argument("--out", default=os.path.join(ROOT, "results", "report.md"))
    a = ap.parse_args(argv)
    F, S = compare(a.forge, a.sim_games, a.pod, a.deck, a.out)
    print(summary(F, S, a.out))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
