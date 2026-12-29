"""All-cards audit, PYTHON SIM side.  Writes sim_results.jsonl (one line per card x board, side:"sim") next to this file.
Usage: python sim_audit.py [--cards "A|B|C"] [--boards bare,engine]
Does NOT edit any sim file: it execs kykar_bonus.py exactly like kykar_bonus_tests.py does and drives the resulting K.Game.
Measures the SAME quantities as SCHEMA.md; see build()/measure().  Setup used (single opponent, 40 life, 10 lands = 10 mana, library = 30 Basic on top of a few named targets).
"""
import sys, os, io, re, json, glob, random, contextlib, traceback, collections

AUDIT = os.path.dirname(os.path.abspath(__file__))
SIMS = os.path.abspath(os.path.join(AUDIT, "..", ".."))
DECK_TXT = os.path.abspath(os.path.join(SIMS, "..", "Kykar Flow.txt"))
OUT = os.path.join(AUDIT, "sim_results.jsonl")
CARDS_JSON = os.path.join(AUDIT, "cards.json")
BOARDS_JSON = os.path.join(AUDIT, "boards.json")
SEED = 12345
KYKAR_FULL = "Kykar, Wind's Fury"
LIB_FILLER = 30
LIB_TARGETS = ["Counterspell", "Rhystic Study", "Impact Tremors", "Anointed Procession", "Arcane Bombardment",
               "Cathars' Crusade", "Crackle with Power", "Sol Ring"]       # bottom of the library; fillers (Basic) are on top (end of list = top)

# ---------------------------------------------------------------- load the sim exactly like kykar_bonus_tests.py
def load_sim():
    old = os.getcwd(); olda = sys.argv[:]
    os.chdir(SIMS); sys.path.insert(0, SIMS)
    sys.argv = ["x", "cover", "kykar_cur3.txt"]
    src = open(os.path.join(SIMS, "kykar_bonus.py"), encoding="utf8").read()
    G = {"__name__": "simaudit_load", "__file__": os.path.join(SIMS, "kykar_bonus.py")}
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(src, os.path.join(SIMS, "kykar_bonus.py"), "exec"), G)
    sys.argv = olda
    return G["G_"]
G = load_sim(); K = G["K"]; FINAL = G["FINAL"]; PL_TTS = G["PL_TTS"]
OR = json.load(open(os.path.join(SIMS, "oracle_cur.json"), encoding="utf8"))
BOARDS = json.load(open(BOARDS_JSON, encoding="utf8"))

# ---------------------------------------------------------------- card list + name resolution
def deck_names():
    out = []
    for ln in open(DECK_TXT, encoding="utf8"):
        m = re.match(r"\s*(\d+)\s+(.+?)\s*$", ln)
        if m and m.group(2) not in out: out.append(m.group(2))
    return out
BASIC_NAMES = {"Island", "Plains", "Mountain", "Swamp", "Forest"}
def resolve(name):
    """audit name (maybe a front-face name) -> K.C key or None"""
    if name in K.C: return name
    for k in K.C:
        if " // " in k and (k.split(" // ")[0] == name or k.split(" // ")[1] == name): return k
    for k in K.C:
        if k.split(",")[0] == name: return k
    return None
def card_list():
    if os.path.exists(CARDS_JSON):
        d = json.load(open(CARDS_JSON, encoding="utf8"))
        if isinstance(d, dict): d = d.get("cards", list(d))
        out = []
        for x in d:
            if isinstance(x, dict): x = x.get("name") or x.get("card")
            out.append(x)
        return out, "cards.json"
    out = []
    for n in deck_names():
        k = resolve(n)
        if n == KYKAR_FULL or n in BASIC_NAMES: continue
        if k and K.C[k][1] == "land" and n not in ("Reliquary Tower", "Karn's Bastion", "Training Center", "Path of Ancestry"): continue
        out.append(n)
    return out, "derived from Kykar Flow.txt"

# ---------------------------------------------------------------- static scan: is a card's tag / name referenced by any code besides its definition?
def build_refs():
    files = [f for f in glob.glob(os.path.join(SIMS, "kykar_*.py")) if not re.search(r"_tests\.py$|before_draw|kykar_bonus_tests", f)]
    lines = []
    for f in files:
        for ln in open(f, encoding="utf8", errors="replace"):
            lines.append(ln)
    return lines
REF_LINES = build_refs()
def refs(name, tags):
    nm = [l for l in REF_LINES if ('"%s"' % name in l or "'%s'" % name in l) and not re.search(r"\bcard\(|K\.card\(|PRIO|VALUE\[|NW_KEEP|^\s*#", l)]
    tg = {}
    for t in sorted(tags):
        tg[t] = sum(1 for l in REF_LINES if ('"%s"' % t in l or "'%s'" % t in l) and not re.search(r"\bcard\(\s*[\"']", l))
    return len(nm), tg

# ---------------------------------------------------------------- board building
def build(board, seed=SEED):
    s = K.Game(list(PL_TTS)[:1], 1.0, True, random.Random(seed), FINAL)      # ONE opponent, goldfish (no counterspells/wipes from the pod)
    s.hand = []; s.gy = []; s.bf.clear()
    s.kykar = False; s.tax = 0; s.kykar_turn = None
    for n in BOARDS["boards"][board]:
        if n == KYKAR_FULL: s.kykar = True; s.kykar_turn = 1
        else: s.bf[n] += 1
    s.lands = 10; s.rock = 0; s.pool = 10; s.turn = 5; s.treas = 0; s.life = 40; s.oil = 0
    s.fly = [0, 0.0]; s.sfly = [0, 0.0]; s.gr = [0, 0.0]; s.sgr = [0, 0.0]; s.bonus = 0
    s.result = None; s.spells_this_turn = 0; s.pending_x = 0; s.open_mana = 0; s.kykar_ready = s.kykar
    for o in s.opps: o.life = 40; o.alive = True; o.P = 0.0
    s.lib = ["Basic"] * 0 + list(LIB_TARGETS) + ["Basic"] * LIB_FILLER      # END of the list = top of the library
    return s

def count_buckets(s): return s.fly[0] + s.sfly[0] + s.gr[0] + s.sgr[0]
def creatures(s):
    return count_buckets(s) + sum(c for n, c in s.bf.items() if c and n in K.C and K.C[n][1] == "creature") + (1 if s.kykar else 0)
def permanents(s):
    return count_buckets(s) + s.treas + sum(c for n, c in s.bf.items() if c and n in K.C and K.C[n][1] != "land") + (1 if s.kykar else 0)
def snap(s):
    return dict(opp=sum(o.life for o in s.opps), life=s.life, cre=creatures(s), perm=permanents(s), hand=len(s.hand), lib=len(s.lib),
                gy=len(s.gy), pool=s.pool, lands=s.lands, rock=s.rock, treas=s.treas, bf=dict((n, c) for n, c in s.bf.items() if c))

# ---------------------------------------------------------------- token-kind instrumentation (instance-level wrapper around Game.tokens)
CARD_TOKEN = {"Stormchaser's Talent": "Otter", "The Wandering Emperor": "Samurai", "Dollmaker's Shop // Porcelain Gallery": "Toy",
              "Third Path Iconoclast": "Soldier", "Vraska, Soul of Stone": "Sculpture", "Burn Down the House": "Devil",
              "Perch Protection": "Bird"}
def instrument(s, cur):
    log = []; depth = [0]
    orig = s.tokens
    def tw(n, power, fly):
        top = depth[0] == 0
        b0 = (s.sfly[0], s.sgr[0], s.fly[0], s.gr[0])
        chain = []
        f = sys._getframe(1)
        while f and len(chain) < 8:
            chain.append(f.f_code.co_name); f = f.f_back
        depth[0] += 1
        try: r = orig(n, power, fly)
        finally: depth[0] -= 1
        if top:
            d = (s.sfly[0] - b0[0]) + (s.fly[0] - b0[2]) if fly else (s.sgr[0] - b0[1]) + (s.gr[0] - b0[3])
            if d:
                if "monks" in chain: kind = "Monk"
                elif fly: kind = "Spirit" if power == 1 else "Flier(p%s)" % power
                else: kind = CARD_TOKEN.get(cur, "Token(ground)")
                log.append(dict(kind=kind, n=d, power=power, fly=bool(fly), chain=chain[:4]))
        return r
    s.tokens = tw
    return log

# ---------------------------------------------------------------- one measurement
def hold_note(tags):
    if tags & {"counter"}: return "counterspell: sim casts it with nothing to counter (cost + triggers only)"
    if tags & {"removal", "slip", "protect", "redirect", "copy"}: return "held-type card (%s): sim has no target/effect when cast on an empty table" % ",".join(sorted(tags & {"removal", "slip", "protect", "redirect", "copy"}))
    return ""

def run_one(name, board):
    rec = dict(card=name, board=board, side="sim", ok=True)
    key = resolve(name)
    s = build(board)
    setup = dict(seed=SEED, opponents=1, oppLife=40, lands=10, mana=10, libraryTop="%d Basic" % LIB_FILLER, libraryBottom=LIB_TARGETS, board=BOARDS["boards"][board])
    if key is None:
        rec.update(oppLife=0, myLife=0, creaturesDelta=0, permanentsDelta=0, handDelta=0, libDelta=0, gyDelta=0, exileDelta=None, tokens={},
                   note="no model: card not in the sim (K.C)", setup=setup, simDetail={"inSim": False}); return rec
    mv, typ, tags = K.C[key]
    nref, tref = refs(key, tags)
    detail = dict(inSim=True, simKey=key, simMV=mv, type=typ, tags=sorted(tags), nameRefs=nref, tagRefs=tref)
    if typ == "land":
        s.hand = [key]
        b = snap(s); s.hand.remove(key); s.lands += 1
        a = snap(s)
        rec.update(oppLife=0, myLife=0, creaturesDelta=0, permanentsDelta=0, handDelta=-1, libDelta=0, gyDelta=0, exileDelta=None, tokens={},
                   note="no model: land is generic mana in the sim (no land abilities)", setup=setup, simDetail=detail); return rec
    s.hand = [key]
    x = 0
    ora = OR.get(key) or OR.get(name) or {}
    if "crackle" in tags: x = max(0, (s.pool - K.Game.cost(s, key)) // 3)
    elif "{X}" in ora.get("mana_cost", ""): x = max(0, s.pool - K.Game.cost(s, key))
    log = instrument(s, key)
    b = snap(s)
    t0 = s.treas; bk0 = count_buckets(s)
    ok = s.cast(key, False, x)
    a = snap(s)
    if not ok: rec["note"] = "sim cast() returned False (could not pay: pool %d, cost %s)" % (b["pool"], s.cost(key))
    toks = collections.Counter()
    for e in log: toks[e["kind"]] += e["n"]
    if s.treas > t0: toks["Treasure"] += s.treas - t0
    untracked = (count_buckets(s) - bk0) - sum(e["n"] for e in log)
    added_cre = sum(max(0, c - b["bf"].get(n, 0)) for n, c in a["bf"].items() if n in K.C and K.C[n][1] == "creature")
    dup = 0
    if untracked > 0:
        dup = min(untracked, added_cre)               # the sim keeps a creature CARD's body in a bucket AND in bf (e.g. Hullbreaker Horror 7/8): count it once
        if untracked - dup > 0: toks["Token(untracked)"] += untracked - dup
    a["cre"] -= dup; a["perm"] -= dup
    detail.update(x=x, bodyInBucketDeduped=dup, tokenLog=log, poolDelta=a["pool"] - b["pool"], rockDelta=a["rock"] - b["rock"], landsDelta=a["lands"] - b["lands"],
                  bfAdded={n: c - b["bf"].get(n, 0) for n, c in a["bf"].items() if c != b["bf"].get(n, 0)},
                  dmgBySource=dict(s.dmg), countered=bool(getattr(s, "countered", False)), kykarOnBoard=s.kykar, result=s.result,
                  extraTurnsPending=s.pending_x, bonusCounters=s.bonus,
                  spiritsOnBoard=s.fly[0] + s.sfly[0], groundOnBoard=s.gr[0] + s.sgr[0])
    rec.update(oppLife=b["opp"] - a["opp"], myLife=a["life"] - b["life"], creaturesDelta=a["cre"] - b["cre"], permanentsDelta=a["perm"] - b["perm"],
               handDelta=a["hand"] - b["hand"], libDelta=a["lib"] - b["lib"], gyDelta=a["gy"] - b["gy"], exileDelta=None, tokens=dict(toks), setup=setup, simDetail=detail)
    notes = [rec.get("note", "")]
    notes.append(hold_note(tags))
    eff = (rec["oppLife"], rec["myLife"], rec["creaturesDelta"], rec["permanentsDelta"], rec["libDelta"], detail["poolDelta"], detail["rockDelta"])
    if nref == 0 and all(v == 0 for v in tref.values()):
        notes.append("tag only: no sim code references tag(s) %s or the card name; it behaves as a vanilla spell/permanent (triggers from the board still fire)" % sorted(tags))
    elif not any(eff) and not toks and not hold_note(tags) and typ not in ("ench", "art", "rock", "creature", "pw"):
        notes.append("no observable effect on an empty board (model may act at other times: combat/main phase/opponent turn)")
    if tags:
        pass
    if board != "bare" and key in ("Impact Tremors",) and False: pass
    if key in s.hand: notes.append("cast card is back in hand after resolving (sim buyback/recast model), no copy/target was available")
    # automatic Oracle cross-checks (flags, not verdicts)
    otype = ora.get("type", "")
    if otype:
        want = "creature" if "Creature" in otype else ("pw" if "Planeswalker" in otype else None)
        if want == "creature" and typ != "creature": notes.append("TYPE MISMATCH: Oracle type line is '%s' but the sim types it '%s' -> Kykar/Mentor noncreature-cast triggers wrongly fire" % (otype, typ))
        if want is None and typ == "creature": notes.append("TYPE MISMATCH: Oracle type line is '%s' but the sim types it 'creature'" % otype)
    otext = ora.get("text", "")
    if "token" in otext and "reate" in otext and not toks and (typ in ("sorc", "inst") or re.search(r"(enters|When you cast)[^\n]*\n?[^\n]*[Cc]reate", otext)):
        notes.append("ORACLE CREATES TOKENS on cast/ETB but the sim made none")
    if ora.get("mana_cost"):
        omv = sum(int(t) if t.isdigit() else (0 if t == "X" else 1) for t in re.findall(r"\{([^}]*)\}", ora["mana_cost"].split(" // ")[0]))
        if omv != mv and typ != "land": notes.append("MV MISMATCH oracle %d vs sim %d" % (omv, mv))
    if s.result: notes.append("sim result=%s" % s.result)
    rec["note"] = "; ".join(n for n in notes if n)
    return rec

def main():
    names, srcname = card_list()
    boards = ["bare", "engine", "engine_wiz"]
    only = None
    for i, a in enumerate(sys.argv):
        if a == "--cards": only = sys.argv[i + 1].split("|")
        if a == "--boards": boards = sys.argv[i + 1].split(",")
    if only: names = only
    n = 0; err = 0
    with open(OUT, "w", encoding="utf8") as f:
        for name in names:
            for board in boards:
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        rec = run_one(name, board)
                except BaseException as e:
                    if isinstance(e, KeyboardInterrupt): raise
                    err += 1
                    rec = dict(card=name, board=board, side="sim", ok=False, note="sim crash: %s: %s | %s" % (type(e).__name__, e, traceback.format_exc().strip().splitlines()[-3:]))
                f.write(json.dumps(rec, ensure_ascii=False) + "\n"); n += 1
    print("cards from %s: %d; records %d; crashes %d -> %s" % (srcname, len(names), n, err, OUT))
if __name__ == "__main__":
    main()
