"""CLI: python -m suite.library fetch --deck decks/kykar_flow.txt [--extra names.txt] | show "Card Name"
(run with PYTHONPATH set to the repo root)."""
import argparse
import json
import os
import sys

from .library import CardLibrary, parse_deck_names, REPO_ROOT


def deck_json_names(path):
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    names = [c["name"] for c in d.get("cards", [])]
    if d.get("commander"):
        names.append(d["commander"])
    return names


def main(argv=None):
    ap = argparse.ArgumentParser(prog="suite.library")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--deck", action="append", default=[], help="deck .txt ('N Name') or .json file; repeatable")
    f.add_argument("--extra", help="text file with one card name per line")
    f.add_argument("--cache", help="cache file path")
    s = sub.add_parser("show")
    s.add_argument("name")
    s.add_argument("--cache")
    a = ap.parse_args(argv)
    lib = CardLibrary(a.cache)
    if a.cmd == "fetch":
        names = []
        for d in a.deck:
            names += deck_json_names(d) if d.lower().endswith(".json") else parse_deck_names(d)
        if a.extra:
            names += parse_deck_names(a.extra)
        before = len(lib)
        failed = lib.add_from_scryfall(names)
        print("requested %d names, library %d -> %d cards" % (len(set(names)), before, len(lib)))
        if failed:
            print("FAILED (%d): %s" % (len(failed), "; ".join(failed)))
            return 1
        return 0
    rec = lib.get(a.name)
    if rec is None:
        print("not in library: %s" % a.name)
        return 1
    print(json.dumps(rec, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
