"""CLI: python -m suite.deckio check <deck>   |   convert <in> <out.json|out.txt> [--id ID]"""
import argparse
import json
import os
import sys

from . import load_deck_file, validate, write_forge_json, to_text


def _library(path):
    from suite.library.library import CardLibrary
    lib = CardLibrary(path)
    if len(lib) == 0:
        sys.exit("card library is empty (data/card_library.json missing?). Build it with the library tool first.")
    return lib


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m suite.deckio")
    ap.add_argument("--library", help="path to card_library.json (default data/card_library.json)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="validate a deck and print a plain-language report")
    c.add_argument("deck")
    c.add_argument("--commander", help="override which card is the commander")
    c.add_argument("--json", action="store_true", help="print JSON instead of text")
    v = sub.add_parser("convert", help="convert a deck to Forge JSON (.json) or plain text (.txt)")
    v.add_argument("src")
    v.add_argument("dst")
    v.add_argument("--id", help="deck id for Forge JSON (default: output file name)")
    v.add_argument("--label")
    v.add_argument("--commander")
    v.add_argument("--allow-unknown", action="store_true", help="convert even if cards are unresolved")
    a = ap.parse_args(argv)

    deck = load_deck_file(getattr(a, "src", None) or a.deck, _library(a.library), getattr(a, "commander", None))
    rep = validate(deck)
    if a.cmd == "check":
        print(json.dumps(deck.to_json(rep), indent=1, ensure_ascii=False) if a.json else rep.to_text())
        return 0 if rep.ok else 1
    if deck.missing and not a.allow_unknown:
        print(rep.to_text())
        print("\nNot converted: unresolved cards (use --allow-unknown to force).")
        return 1
    if a.dst.lower().endswith(".json"):
        did = a.id or os.path.splitext(os.path.basename(a.dst))[0]
        write_forge_json(deck, a.dst, did, a.label)
    else:
        with open(a.dst, "w", encoding="utf-8", newline="\n") as f:
            f.write(to_text(deck))
    print(f"wrote {a.dst} ({deck.total} cards, {'valid' if rep.ok else 'with validation problems'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
