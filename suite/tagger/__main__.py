"""CLI:  python -m suite.tagger <deck.txt|deck.json> [--json out.json] [--cache path] [--only-module]

Prints one row per distinct card: count, name, type, AUTO / MODULE, confidence, tags (or reasons).
"""
import argparse
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from suite.library import CardLibrary          # noqa: E402
from suite.tagger import tag_card              # noqa: E402
from suite.tagger.decklist import read_deck    # noqa: E402


def tag_deck(deck_path, cache=None):
    lib = CardLibrary(cache)
    rows, missing = [], []
    for name, count in read_deck(deck_path):
        rec = lib.get(name)
        if rec is None:
            missing.append(name)
            continue
        res = tag_card(rec)
        res.update({"name": rec["name"], "count": count})
        rows.append(res)
    return rows, missing


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m suite.tagger")
    ap.add_argument("deck")
    ap.add_argument("--json", help="write the full results to this JSON file")
    ap.add_argument("--cache", help="card library cache (default data/card_library.json)")
    ap.add_argument("--only-module", action="store_true", help="only list cards that need a module")
    a = ap.parse_args(argv)
    rows, missing = tag_deck(a.deck, a.cache)
    auto = [r for r in rows if not r["needs_module"]]
    for r in rows:
        if a.only_module and not r["needs_module"]:
            continue
        status = "MODULE" if r["needs_module"] else "AUTO  "
        why = ", ".join(n.replace("needs_module: ", "") for n in r["notes"] if n.startswith("needs_module")) \
            if r["needs_module"] else " ".join(r["tags"])
        print(f"{r['count']:>2} {r['name'][:38]:<38} {r['type']:<8} {status} {r['confidence']:.1f}  {why[:90]}")
    n_all = sum(r["count"] for r in rows)
    n_auto = sum(r["count"] for r in auto)
    print(f"\n{len(auto)} of {len(rows)} distinct cards auto-taggable ({n_auto} of {n_all} cards by copy count); "
          f"{len(rows) - len(auto)} need a module; {len(missing)} not in library")
    if missing:
        print("NOT IN LIBRARY:", "; ".join(missing))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"deck": a.deck, "cards": rows, "missing": missing}, f, indent=1)
        print("wrote", a.json)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
