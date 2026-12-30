"""Minimal deck reader for the tagger CLI/evaluation (text 'N Name' lines or Forge deck JSON).

Kept local so the tagger has no dependency on suite/deckio; returns [(name, count)] in file order.
"""
import json
import re


def read_deck(path):
    if path.lower().endswith(".json"):
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return [(c["name"], int(c.get("count", 1))) for c in d["cards"]]
    out = []
    with open(path, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln or ln.startswith(("#", "//")):
                continue
            m = re.match(r"^(\d+)x?\s+(.+)$", ln)
            if not m:
                continue
            name = re.sub(r"\s+\([A-Za-z0-9]{2,5}\)\s*\S*$", "", m.group(2)).strip()
            out.append((name, int(m.group(1))))
    return out
