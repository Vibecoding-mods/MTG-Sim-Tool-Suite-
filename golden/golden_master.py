"""Golden master + determinism + timing harness for the Kykar sim chain (entry kykar_bonus.py; layers fx/fg/pol/rr on top of kykar_unified).

READ-ONLY with respect to the sim: it only runs  python <sims>/kykar_bonus.py ...  in child processes and records what comes out.
Nothing in the sim, tests or decks is modified.

Subcommands (PYTHONHASHSEED is always pinned for the child sims; default 0):
  record      [--out golden_baseline.json]   run every fixed case, store wins, counters, full output lines, source hashes, python version
  check       [--baseline golden_baseline.json] [--sims DIR]   re-run every case; PASS only if every number is identical
  determinism                                 same seeds under PYTHONHASHSEED 0,1,23,99999 and twice in separate processes; reports any difference
  timing      [--out timing_baseline.json]    wall time, games/s and peak memory (1 process 2000 games/pod; 2 processes 10000 games/pod)

Seeds: the sim hard-codes seed 1 in pl_run (kykar_politics.py:167).  For other seeds the child replaces random.Random by a subclass that maps the
int seed 1 to the requested seed (inner game seeds are floats, never equal to the int 1).  Seed 1 therefore is byte for byte the real, unpatched run.
"""
import sys, os, json, hashlib, subprocess, time, tempfile, platform, collections
sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
SIMS_DEFAULT = os.environ.get("GM_SIMS", "C:/Users/bruhm/Desktop/MTG/Decks/sims")
DECK_DEFAULT = os.environ.get("GM_DECK", "C:/Users/bruhm/Desktop/MTG/Decks/Kykar Flow.txt")
HASHSEED = "0"

# ---------------------------------------------------------------- cases
# base: eval of the current list, both pods in one run (output has one line per pod)
BASE_N = 2000
SWAP_N = 1000
# (case name, slot in the current list, replacement card).  Every add run also prints the control "list" and "Basic for <slot>".
SWAPS = [
    ("swap1", "Seething Song", "Aggravated Assault"),
    ("swap2", "Wear // Tear", "Generous Gift"),
    ("swap3", "Render Silent", "Anthropological Mission"),
    ("swap4", "Mindsplice Apparatus", "Opalescence"),
    ("swap5", "Spellseeker", "Full Throttle"),
    ("swap6", "Clever Concealment", "Bonus Round"),
]
BASE_SEEDS = (1, 2)

def case_list():
    cs = [dict(name="base_s%d" % s, mode="eval", n=BASE_N, seed=s) for s in BASE_SEEDS]
    cs += [dict(name=n, mode="add", n=SWAP_N, seed=1, slot=a, card=b) for n, a, b in SWAPS]
    return cs

# ---------------------------------------------------------------- child
def child_main(argv):
    """python golden_master.py --child SEED SIMS_DIR ARGS...  : run kykar_bonus.py in this process with the seed shim and file logging."""
    import random, builtins, runpy
    seed = int(argv[0]); sims = os.path.abspath(argv[1]); args = argv[2:]
    orig = random.Random
    unseeded = [0]
    class Shim(orig):
        def __init__(self, x=None):
            if x is None: unseeded[0] += 1
            if type(x) is int and x == 1: x = seed
            super().__init__(x)
    random.Random = Shim
    opened = set(); real_open = builtins.open
    simsn = os.path.normcase(sims) + os.sep
    def logged_open(f, *a, **k):
        try:
            if isinstance(f, (str, bytes, os.PathLike)):
                p = os.path.normcase(os.path.abspath(os.fsdecode(f)))
                if p.startswith(simsn): opened.add(p)
        except Exception: pass
        return real_open(f, *a, **k)
    builtins.open = logged_open
    sys.path.insert(0, sims)      # as when the script is started from the sims folder (the chain does `import precons` etc.)
    entry = os.path.join(sims, "kykar_bonus.py")
    sys.argv = [entry] + args
    t0 = time.perf_counter()
    try:
        runpy.run_path(entry, run_name="__main__")
    finally:
        wall = time.perf_counter() - t0
        for m in list(sys.modules.values()):          # imported modules (import does not go through open())
            f = getattr(m, '__file__', None)
            if f and os.path.normcase(os.path.abspath(f)).startswith(simsn): opened.add(os.path.normcase(os.path.abspath(f)))
        peak = None
        try:
            import ctypes
            from ctypes import wintypes
            class PMC(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                            ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
            pmc = PMC(); pmc.cb = ctypes.sizeof(PMC)
            k32 = ctypes.WinDLL("kernel32", use_last_error=True); ps = ctypes.WinDLL("psapi", use_last_error=True)
            k32.GetCurrentProcess.restype = wintypes.HANDLE
            ps.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
            if ps.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb): peak = pmc.PeakWorkingSetSize
        except Exception: pass
        print("GMMETA " + json.dumps({"files": sorted(opened), "unseeded_rng": unseeded[0], "inproc_wall": wall, "peak_ws_bytes": peak}), file=sys.stderr)

# ---------------------------------------------------------------- parent helpers
def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f: h.update(f.read().replace(b"\r\n", b"\n"))   # line-ending agnostic: same hash on Windows (CRLF) and Linux (LF)
    return h.hexdigest()

def clean_env(hashseed):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("UNI_", "FG_", "POL_", "RR_", "BX_", "NW", "W2", "WZ", "HBF", "PYTHON"))}
    env["PYTHONHASHSEED"] = str(hashseed)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env

def parse(stdout, stderr, n):
    res = []
    for ln in stdout.splitlines():
        p = ln.split("\t")
        if len(p) == 3 and p[0] in ("TTS", "Top100"):
            try: pct = float(p[2])
            except ValueError: res.append({"pod": p[0], "label": p[1], "error": p[2]}); continue
            wins = round(pct * n / 100.0)
            ok = abs(wins * 100.0 / n - pct) < 0.0051
            res.append({"pod": p[0], "label": p[1], "pct": p[2], "wins": wins, "wins_exact": ok})
    out = {"results": res, "stdout_lines": stdout.splitlines()}
    other = []; meta = None
    for ln in stderr.splitlines():
        if ln.startswith("BXL "): out["BXL"] = json.loads(ln[4:])
        elif ln.startswith("BXW "): out["BXW"] = json.loads(ln[4:])
        elif ln.startswith("BXT "): out["BXT"] = json.loads(ln[4:])
        elif ln.startswith("GMMETA "): meta = json.loads(ln[7:])
        else: other.append(ln)
    out["stderr_other"] = other
    return out, meta

def run_child(sims, seed, args, n, hashseed=HASHSEED, timeout=3600):
    cmd = [sys.executable, os.path.abspath(__file__), "--child", str(seed), sims] + args
    t0 = time.perf_counter()
    p = subprocess.run(cmd, env=clean_env(hashseed), capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    wall = time.perf_counter() - t0
    out, meta = parse(p.stdout, p.stderr, n)
    out["returncode"] = p.returncode
    return out, meta, wall

def case_args(c, deck, tmp):
    if c["mode"] == "eval":
        return ["eval", str(c["n"]), "0", "1", deck]
    sl = os.path.join(tmp, c["name"] + "_slots.txt"); cd = os.path.join(tmp, c["name"] + "_cards.txt")
    with open(sl, "w", encoding="utf8", newline="\n") as f: f.write(c["slot"] + "\n")
    with open(cd, "w", encoding="utf8", newline="\n") as f: f.write(c["card"] + "\n")
    return ["add", str(c["n"]), "0", "1", deck, sl, cd]

def run_all_cases(sims, deck, workers=2):
    from concurrent.futures import ThreadPoolExecutor
    cases = case_list(); tmp = tempfile.mkdtemp(prefix="gm_cases_")
    def one(c):
        out, meta, wall = run_child(sims, c["seed"], case_args(c, deck, tmp), c["n"])
        return c, out, meta, wall
    with ThreadPoolExecutor(max_workers=workers) as ex: rs = list(ex.map(one, cases))
    files = set(); data = {}
    for c, out, meta, wall in rs:
        if meta: files.update(meta["files"]); out["unseeded_rng"] = meta["unseeded_rng"]
        out["case"] = {k: v for k, v in c.items()}
        data[c["name"]] = out
    return data, sorted(files)

def hash_sources(sims, files, deck):
    ents = {}
    for p in set(files) | {os.path.normcase(os.path.abspath(os.path.join(sims, "kykar_bonus.py")))}:
        if os.path.isfile(p): ents[os.path.relpath(p, os.path.normcase(os.path.abspath(sims))).replace("\\", "/").lower()] = sha(p)   # lower case: Windows normcase records names that way
    ents["DECK:" + os.path.basename(deck)] = sha(deck)
    return dict(sorted(ents.items()))

# ---------------------------------------------------------------- record / check
def cmd_record(out_path, sims, deck):
    t0 = time.time()
    data, files = run_all_cases(sims, deck)
    base = {"python_version": sys.version, "platform": platform.platform(), "pythonhashseed": HASHSEED,
            "base_n": BASE_N, "swap_n": SWAP_N, "deck": os.path.basename(deck), "sims_dir": sims,
            "source_sha256": hash_sources(sims, files, deck), "cases": data}
    with open(out_path, "w", encoding="utf8", newline="\n") as f: json.dump(base, f, indent=1, sort_keys=True)
    print("recorded %d cases, %d source files, %.0fs -> %s" % (len(data), len(base["source_sha256"]), time.time() - t0, out_path))
    bad = [k for k, v in data.items() if v["returncode"] or v["stderr_other"] or v.get("unseeded_rng") or any(not r.get("wins_exact", False) for r in v["results"])]
    if bad: print("WARNING: cases with non-zero return code / stderr / unseeded RNG / inexact wins:", bad)

def diff_case(name, a, b):
    """first difference between recorded case a and new case b, or None"""
    for key in ("stdout_lines", "results", "BXL", "BXW", "BXT", "stderr_other", "returncode", "unseeded_rng"):
        if a.get(key) != b.get(key):
            if isinstance(a.get(key), dict) and isinstance(b.get(key), dict): return dict_diff(key, a[key], b[key])
            return "%s.%s differs:\n  recorded: %s\n  now:      %s" % (name, key, json.dumps(a.get(key))[:600], json.dumps(b.get(key))[:600])
    return None

def dict_diff(key, a, b, path=""):
    for k in sorted(set(a) | set(b), key=str):
        va, vb = a.get(k, "<missing>"), b.get(k, "<missing>")
        if va != vb:
            if isinstance(va, dict) and isinstance(vb, dict): return dict_diff(key, va, vb, path + "/" + str(k))
            return "%s%s/%s: recorded=%s now=%s" % (key, path, k, json.dumps(va)[:300], json.dumps(vb)[:300])
    return None

def cmd_check(baseline_path, sims, deck):
    with open(baseline_path, encoding="utf8") as f: base = json.load(f)
    data, files = run_all_cases(sims, deck)
    srcnow = hash_sources(sims, files, deck)
    for name in sorted(base["cases"]):
        if name not in data: print("FAIL: case missing now:", name); return 1
    for name in sorted(base["cases"]):
        d = diff_case(name, base["cases"][name], data[name])
        if d:
            print("FAIL: first differing case %s" % name); print(" ", d.replace("\n", "\n  ")); return 1
    srcs = base["source_sha256"]; changed = sorted(k for k in set(srcs) | set(srcnow) if srcs.get(k) != srcnow.get(k))
    print("PASS: all %d cases identical (wins, counters, output lines). Sources: %s" % (len(base["cases"]), "identical hashes" if not changed else "CHANGED (numbers still identical): " + ", ".join(changed)))
    return 0

# ---------------------------------------------------------------- determinism
def cmd_determinism(sims, deck):
    tmp = tempfile.mkdtemp(prefix="gm_det_")
    plan = []   # (label, seed, args, n)
    for s in (1, 2, 3, 4):
        plan.append(("eval600_seed%d" % s, s, ["eval", "600", "0", "1", deck], 600))
    plan.append(("base2000_seed1", 1, ["eval", "2000", "0", "1", deck], 2000))
    c = dict(name="det_swap", mode="add", n=400, slot="Seething Song", card="Aggravated Assault")
    plan.append(("add400_seed1", 1, case_args(c, deck, tmp), 400))
    from concurrent.futures import ThreadPoolExecutor
    jobs = [(lab, s, a, n, hs, rep) for (lab, s, a, n) in plan for hs in (0, 1, 23, 99999) for rep in (1,)]
    jobs += [(lab, s, a, n, 0, 2) for (lab, s, a, n) in plan]       # second separate process with the same hash seed
    def one(j):
        lab, s, a, n, hs, rep = j
        out, meta, wall = run_child(sims, s, a, n, hashseed=hs)
        return j, out, meta
    with ThreadPoolExecutor(max_workers=2) as ex: rs = list(ex.map(one, jobs))
    groups = collections.defaultdict(list)
    for j, out, meta in rs: groups[j[0]].append((j[4], j[5], out, meta))
    ndiff = 0
    for lab, lst in groups.items():
        ref = lst[0]; print("%s: %d processes (hashseeds %s)" % (lab, len(lst), [x[0] for x in lst]))
        for hs, rep, out, meta in lst:
            if out["returncode"] or out["stderr_other"]: print("  note: rc=%s stderr=%s" % (out["returncode"], out["stderr_other"][:3])); ndiff += 1
            if meta and meta["unseeded_rng"]: print("  UNSEEDED RNG used %d times (hashseed %s)" % (meta["unseeded_rng"], hs)); ndiff += 1
            d = diff_case(lab, ref[2], out)
            if d: ndiff += 1; print("  DIFF hashseed=%s rep=%s vs hashseed=%s: %s" % (hs, rep, ref[0], d))
    print("DETERMINISM: " + ("IDENTICAL in all %d processes" % len(rs) if not ndiff else "%d DIFFERENCES FOUND" % ndiff))
    return 1 if ndiff else 0

# ---------------------------------------------------------------- timing
def cmd_timing(out_path, sims, deck):
    res = {"python_version": sys.version, "platform": platform.platform(), "cpu_count": os.cpu_count(), "pythonhashseed": HASHSEED, "runs": {}}
    # start-up cost (chain load) with 1 game
    out, meta, wall = run_child(sims, 1, ["eval", "1", "0", "1", deck], 1)
    res["startup_1game_both_pods_wall_s"] = round(wall, 2)
    # 1 process: each pod alone (part index selects the pod: job i%2)
    for pod, part in (("TTS", 0), ("Top100", 1)):
        out, meta, wall = run_child(sims, 1, ["eval", "2000", str(part), "2", deck], 2000)
        res["runs"]["1proc_2000_" + pod] = {"wall_s": round(wall, 2), "games_per_s_incl_startup": round(2000 / wall, 1),
            "games_per_s_excl_startup": round(2000 / max(wall - res["startup_1game_both_pods_wall_s"], 0.01), 1),
            "peak_working_set_mb": round(meta["peak_ws_bytes"] / 1048576, 1) if meta and meta["peak_ws_bytes"] else None,
            "win_pct": out["results"][0]["pct"] if out["results"] else None}
        print(pod, res["runs"]["1proc_2000_" + pod])
    # 2 processes at once: pod TTS and pod Top100, 10000 games each
    from concurrent.futures import ThreadPoolExecutor
    t0 = time.perf_counter()
    def one(part): return run_child(sims, 1, ["eval", "10000", str(part), "2", deck], 10000)
    with ThreadPoolExecutor(max_workers=2) as ex: rs = list(ex.map(one, (0, 1)))
    total = time.perf_counter() - t0
    for (pod, _), (out, meta, wall) in zip((("TTS", 0), ("Top100", 1)), rs):
        res["runs"]["2proc_10000_" + pod] = {"wall_s": round(wall, 2), "games_per_s_incl_startup": round(10000 / wall, 1),
            "peak_working_set_mb": round(meta["peak_ws_bytes"] / 1048576, 1) if meta and meta["peak_ws_bytes"] else None,
            "win_pct": out["results"][0]["pct"] if out["results"] else None}
        print(pod, res["runs"]["2proc_10000_" + pod])
    res["2proc_10000_both_total_wall_s"] = round(total, 2)
    res["2proc_aggregate_games_per_s"] = round(20000 / total, 1)
    with open(out_path, "w", encoding="utf8", newline="\n") as f: json.dump(res, f, indent=1, sort_keys=True)
    print("wrote", out_path)
    return 0

def main(argv):
    if argv and argv[0] == "--child": child_main(argv[1:]); return 0
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["record", "check", "determinism", "timing"])
    ap.add_argument("--out"); ap.add_argument("--baseline"); ap.add_argument("--sims", default=SIMS_DEFAULT); ap.add_argument("--deck", default=DECK_DEFAULT)
    a = ap.parse_args(argv)
    sims = os.path.abspath(a.sims); deck = os.path.abspath(a.deck)
    if a.cmd == "record": cmd_record(a.out or os.path.join(HERE, "golden_baseline.json"), sims, deck); return 0
    if a.cmd == "check": return cmd_check(a.baseline or os.path.join(HERE, "golden_baseline.json"), sims, deck)
    if a.cmd == "determinism": return cmd_determinism(sims, deck)
    if a.cmd == "timing": return cmd_timing(a.out or os.path.join(HERE, "timing_baseline.json"), sims, deck)

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
