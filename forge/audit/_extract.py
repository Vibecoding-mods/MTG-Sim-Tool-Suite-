import re, subprocess, os, sys
deck = open(os.path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "..", "decks", "kykar_flow.txt"), encoding="utf8").read().splitlines()
names = []
for l in deck:
    m = re.match(r"\d+ (.*)", l)
    if m: names.append(m.group(1).strip())
skip = {"Island","Plains","Mountain"}
files = []
for n in names:
    if n in skip: continue
    f = n.lower().replace("'", "").replace(",", "").replace(" // ", "_").replace(" ", "_").replace("-", "_") + ".txt"
    files.append((n, f))
sh = "cd /build/forge/forge-gui/res/cardsfolder; for f in " + " ".join(f for _, f in files) + "; do p=$(echo $f | cut -c1)/$f; if [ -f $p ]; then echo \"=====FILE $f\"; cat $p; else echo \"=====MISSING $f\"; fi; done"
out = subprocess.run(["docker","run","--rm","--name","audit-script-ex","--entrypoint","sh","mtg-harness-test:eb-469287f366d4","-c",sh],capture_output=True).stdout.decode("utf8","replace")
open(os.path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "scripts", "all_scripts.txt"),"w",encoding="utf8").write(out)
print(len(files), out.count("=====FILE"), [l for l in out.splitlines() if l.startswith("=====MISSING")])
