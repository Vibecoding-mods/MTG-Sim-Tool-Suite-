"""Diff sim_results.jsonl vs forge_results.jsonl (card x board).  Usage: python diff.py [sim.jsonl] [forge.jsonl] [out.md]
A pair 'disagrees' when any measured key differs by > 0.5.  Known harness artifacts (see the coordinator notes) are flagged, not hidden:
  [bolt]  Counterspell / Arcane Denial / Render Silent / Reiterate / Return the Favor: Forge leaves a Lightning Bolt on the stack (hand -1, gy +1, oppLife +3 extra)
  [wiz]   board engine_wiz: Forge oppLife is 1 lower on almost every card (Adaptation created without a chosen type: Mentor not a Wizard in that run)
  [lib]   Improvisation Capstone libDelta (sim library is 30 Basics, Forge's is real cards)
Exits with a per-card summary on stdout and writes the table to out.md."""
import json, sys, os, collections
D = os.path.dirname(os.path.abspath(__file__)) + os.sep
simf = sys.argv[1] if len(sys.argv) > 1 else D + "sim_results.jsonl"
forf = sys.argv[2] if len(sys.argv) > 2 else D + "forge_results.jsonl"
outf = sys.argv[3] if len(sys.argv) > 3 else D + "diff_after.md"
KEYS = ["oppLife", "myLife", "creaturesDelta", "permanentsDelta", "handDelta", "libDelta", "gyDelta", "exileDelta"]
BOLT = {"Counterspell", "Arcane Denial", "Render Silent", "Reiterate", "Return the Favor"}
def load(f):
    d = {}
    for l in open(f, encoding="utf8"):
        r = json.loads(l); d[(r["card"], r["board"])] = r
    return d
F, S = load(forf), load(simf)
rows = []
for k in sorted(F):
    if k not in S or not F[k].get("ok") or not S[k].get("ok"): continue
    f, s = F[k], S[k]; d = {}
    for key in KEYS:
        a, b = f.get(key), s.get(key)
        if a is None or b is None: continue
        if abs(a - b) > 0.5: d[key] = (a, b)
    flags = []
    if k[0] in BOLT: flags.append("bolt")
    if k[1] == "engine_wiz" and set(d) <= {"oppLife", "creaturesDelta", "permanentsDelta"} and all(abs(v[0] - v[1]) <= 1.01 for v in d.values()): flags.append("wiz")
    if k[0] == "Improvisation Capstone" and "libDelta" in d: flags.append("lib")
    rows.append((k, d, flags, sum(abs(v[0] - v[1]) for v in d.values())))
bad = [r for r in rows if r[1]]
real = [r for r in bad if not r[2]]
print(f"pairs {len(rows)}  disagree {len(bad)}  disagree excluding known harness artifacts {len(real)}")
by = collections.defaultdict(list)
for k, d, fl, sc in bad: by[k[0]].append((k[1], d, fl, sc))
with open(outf, "w", encoding="utf8") as o:
    o.write(f"# Sim vs Forge ({os.path.basename(simf)} vs {os.path.basename(forf)})\n\npairs {len(rows)}, disagree {len(bad)}, excluding known harness artifacts {len(real)}\n\n")
    o.write("| card | board | flags | differences (Forge / sim) |\n|---|---|---|---|\n")
    for c, lst in sorted(by.items(), key=lambda x: -sum(y[3] for y in x[1])):
        for b, d, fl, sc in lst:
            o.write(f"| {c} | {b} | {','.join(fl)} | " + "; ".join(f"{k} {v[0]}/{v[1]}" for k, v in d.items()) + " |\n")
for c, lst in sorted(by.items(), key=lambda x: -sum(y[3] for y in x[1]))[:60]:
    print(c, "|", "; ".join(f"{b}{'['+','.join(fl)+']' if fl else ''}: " + ",".join(f"{k} F{v[0]}/S{v[1]}" for k, v in d.items()) for b, d, fl, sc in lst)[:260])
