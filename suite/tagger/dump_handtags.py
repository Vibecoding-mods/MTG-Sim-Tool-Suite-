"""Dump the hand-written Kykar sim card table (type + tags) for every card of a deck list.

Runs the real sim chain (src/kykar_unified.py, 'cover' mode, read-only) in a subprocess
and writes JSON {name: {"mv": n, "type": t, "tags": [..]}}. Does not modify the sim.
Usage: python dump_handtags.py decks/kykar_flow.txt out.json
"""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "src")

CHILD = r'''
import runpy, sys, json, os
sys.path.insert(0, os.getcwd())
deck, out = sys.argv[1], sys.argv[2]
sys.argv = ["kykar_unified.py", "cover", deck]
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path("kykar_unified.py", run_name="__main__")
K = g["K"]
names = []
for ln in open(deck, encoding="utf8"):
    ln = ln.strip()
    if not ln or ln.startswith(("#", "//")): continue
    names.append(ln.partition(" ")[2])
res = {}
for n in names:
    k = "Basic" if n in ("Plains", "Island", "Swamp", "Mountain", "Forest") else n
    if k in K.C:
        mv, t, tags = K.C[k]
        res[n] = {"mv": mv, "type": t, "tags": sorted(tags)}
    else:
        res[n] = None
json.dump(res, open(out, "w", encoding="utf8"), indent=1)
'''


def main():
    deck, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    child = os.path.join(os.environ.get("TEMP", SRC), "_dump_handtags_child.py")
    open(child, "w", encoding="utf8").write(CHILD)
    r = subprocess.run([sys.executable, child, deck, out], cwd=SRC, capture_output=True, text=True, encoding="utf8", errors="replace")
    if r.returncode:
        print(r.stderr[-2000:]); sys.exit(1)
    print("wrote", out)


if __name__ == "__main__":
    main()
