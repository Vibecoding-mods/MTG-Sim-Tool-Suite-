import sys, os, runpy, re, io, contextlib
SIMS = os.path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "..", "src")
sys.path.insert(0, SIMS)
deck = os.path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "..", "decks", "kykar_flow.txt")
sys.argv = ["kykar_bonus.py", "cover", deck]
buf = io.StringIO()
try:
    with contextlib.redirect_stdout(buf):
        g = runpy.run_path(os.path.join(SIMS, "kykar_bonus.py"), run_name="__main__")
except SystemExit:
    pass
except Exception as e:
    print("ERR", repr(e))
print(buf.getvalue()[:3000])
K = g["G_"]["K"]
print("K", K)
names = [re.match(r"\d+ (.*)", l).group(1).strip() for l in open(deck, encoding="utf8") if l.strip()]
out = []
for n in names:
    if n in K.C: out.append((n, K.C[n][0], K.C[n][1], sorted(K.C[n][2]), K.PRIO.get(n), K.VALUE.get(n)))
    else: out.append((n, "NOT IN K.C"))
for o in out: print(o)
