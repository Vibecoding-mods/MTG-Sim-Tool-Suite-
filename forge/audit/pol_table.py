"""Builds the tables for POLICY_FIX_PROGRESS.md from forge/audit/pol_*.txt"""
import os
D = os.path.dirname(os.path.abspath(__file__))
IDS = "discard mull2 kcap defence spirit replenish gamble rooms landlate".split()
def rd(lab):
    r = {}
    for ln in open(os.path.join(D, f"pol_{lab}.txt"), encoding="utf8"):
        p = ln.split("\t")
        if len(p) >= 3: r[p[0]] = float(p[2])
    return r
c = [rd(f"c{i}") for i in range(10)]
print("| Stage (cumulative) | TTS % | Top100 % | change vs previous TTS / Top100 |\n|---|---|---|---|")
for i, r in enumerate(c):
    name = "all OFF (old behaviour)" if i == 0 else "+ " + IDS[i - 1]
    d = "" if i == 0 else f"{r['TTS']-c[i-1]['TTS']:+.2f} / {r['Top100']-c[i-1]['Top100']:+.2f}"
    print(f"| {name} | {r['TTS']:.2f} | {r['Top100']:.2f} | {d} |")
print(f"| TOTAL all on vs all off | | | {c[9]['TTS']-c[0]['TTS']:+.2f} / {c[9]['Top100']-c[0]['Top100']:+.2f} |")
print("\n| Fix alone (only that id on) | TTS % | Top100 % | vs all OFF TTS / Top100 |\n|---|---|---|---|")
for i in IDS:
    r = rd("s_" + i)
    print(f"| {i} | {r['TTS']:.2f} | {r['Top100']:.2f} | {r['TTS']-c[0]['TTS']:+.2f} / {r['Top100']-c[0]['Top100']:+.2f} |")
