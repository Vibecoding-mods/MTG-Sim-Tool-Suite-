import sys, re, os
SIMS = os.path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "..", "src")
CHAIN = "sim user_sim ench pw engine ramp flow captain group2 prepared aura stats stack copiers blue_pod b3i b3l b3t b3u b3v b3w b3x hbfull wiz politics recur seven hp crusade rooms b3new sokka wizsim new unified bonus fx hz wizsim2 perch cheap mana adds adacut b3o b3pick".split()
files = [os.path.join(SIMS, "kykar_%s.py" % c) for c in CHAIN] + [os.path.join(SIMS, "_b3o_new.py")]
maxn = int(os.environ.get("MAXN", "14"))
for pat in sys.argv[1:]:
    rx = re.compile(pat)
    print("### " + pat)
    n = 0
    for f in files:
        if not os.path.exists(f): continue
        for i, l in enumerate(open(f, encoding="utf8", errors="replace"), 1):
            if rx.search(l):
                n += 1
                if n <= maxn: print("%s:%d: %s" % (os.path.basename(f), i, l.strip()[:int(os.environ.get("W", "230"))]))
    if n > maxn: print("... %d more" % (n - maxn))
