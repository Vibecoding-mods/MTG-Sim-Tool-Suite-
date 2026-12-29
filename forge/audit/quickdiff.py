import json, collections
D = __import__("os").path.dirname(__import__("os").path.abspath(__file__)) + "/"
def load(f):
    d = {}
    for l in open(D + f, encoding="utf8"):
        r = json.loads(l); d[(r["card"], r["board"])] = r
    return d
F, S = load("forge_results.jsonl"), load("sim_results.jsonl")
KEYS = ["oppLife", "myLife", "creaturesDelta", "permanentsDelta", "handDelta", "libDelta", "gyDelta"]
rows = []
for k in sorted(F):
    if k not in S: continue
    f, s = F[k], S[k]
    diffs = {}
    for key in KEYS:
        a, b = f.get(key), s.get(key)
        if a is None or b is None: continue
        if abs(a - b) > 0.5: diffs[key] = (a, b)
    rows.append((k, diffs))
bad = [(k, d) for k, d in rows if d]
print("pairs", len(rows), "with a mismatch", len(bad))
bycard = collections.defaultdict(list)
for (c, b), d in bad: bycard[c].append((b, d))
print("cards with any mismatch", len(bycard), "of", len({c for (c, b), _ in rows}))
with open(D + "diff_report.md", "w", encoding="utf8") as o:
    o.write("# Forge vs sim (pre-fix sim) per-card mismatches (Forge, sim)\n\n")
    for c, lst in sorted(bycard.items(), key=lambda x: -len(x[1])):
        o.write(f"## {c}\n")
        for b, d in lst: o.write(f"- {b}: " + ", ".join(f"{k} F={v[0]} S={v[1]}" for k, v in d.items()) + "\n")
        o.write("\n")
for c, lst in sorted(bycard.items(), key=lambda x: -len(x[1]))[:45]:
    print(c, "|", "; ".join(f"{b}: " + ",".join(f"{k} F{v[0]}/S{v[1]}" for k, v in d.items()) for b, d in lst)[:230])
