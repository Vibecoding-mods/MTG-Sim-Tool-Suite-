"""Build kykar_fg_costs.json (card name -> Oracle mana cost string like {1}{U}{R}) from the Forge scripts in scripts/all_scripts.txt.
Run once: python _fg_costs.py   (writes ../../kykar_fg_costs.json)"""
import json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
txt = open(os.path.join(HERE, "scripts", "all_scripts.txt"), encoding="utf8").read()
out = {}
for blk in txt.split("=====FILE ")[1:]:
    lines = blk.splitlines()
    name = mc = None
    for ln in lines[1:]:
        if ln.startswith("Name:") and name is None: name = ln[5:].strip()
        elif ln.startswith("ManaCost:") and mc is None:
            v = ln[9:].strip()
            mc = "" if v == "no cost" else "".join("{%s}" % t for t in v.split())
        if name and mc is not None: break
    if name and mc is not None and mc != "": out.setdefault(name, mc)
out["Kykar"] = out["Kykar, Wind's Fury"]
out["Wear // Tear"] = "{1}{R}"           # cast as Wear (the Tear half is {W}); MV in library/hand is 3
out["Dollmaker's Shop // Porcelain Gallery"] = "{1}{W}"
json.dump(out, open(os.path.join(HERE, "..", "..", "kykar_fg_costs.json"), "w", encoding="utf8"), indent=1, ensure_ascii=False)
print(len(out), "costs")
