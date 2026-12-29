"""kykar_trace.py - decision tracer + choice aggregator for the live Kykar sim (kykar_bonus.py chain). READ-ONLY: it loads the
whole chain exactly like `python kykar_bonus.py eval ...` (same deck file, same layers, same FG fixes), then wraps Game methods on top
to RECORD what happens. It never calls the game's random generator and never mutates game state, so a traced game is identical to an
untraced one (python kykar_trace.py selftest N proves it).

Game identity = (pod name, index i) = the i-th game of the eval stream `pl_run(N, deck, pool, weights)` (seed 1, same pod draw, same game rng).
So  "TTS 1234"  is exactly game 1234 of `kykar_bonus.py eval` on the TTS pod.

Usage (never cd; run with absolute path; deck default = Decks/Kykar Flow.txt):
  python kykar_trace.py trace TTS 1234 [Top100 77 ...]      print readable play-by-play of those games
  python kykar_trace.py sample SEED [NGAMES]                 pick NGAMES (default 15) random indices with random.Random(SEED), write i-1, i, i+1 traces
                                                             to forge/audit/decision_traces/
  python kykar_trace.py agg POD N [PART NPARTS]              run N games of POD recording every tutor / choice / sequencing decision -> agg_POD_PART.json
  python kykar_trace.py selftest N                           traced vs untraced: result / round / damage must match for N games per pod
Env KTRACE=TTS:12,Top100:5 : with `trace` and no arguments, trace those games.
"""
import sys, os, io, contextlib, random, json, collections, re, time
# The sim breaks ties between equal-PRIO cards by iterating a set() of card-name strings, so its result depends on Python's string-hash seed:
# the SAME game seed gives a different game in every process unless PYTHONHASHSEED is fixed. Re-run ourselves with PYTHONHASHSEED=0 so that
# "TTS 1248" always means the same game (and so the traces / aggregates here can be reproduced).
if "PYTHONHASHSEED" not in os.environ:
    import subprocess
    sys.exit(subprocess.call([sys.executable] + sys.argv, env=dict(os.environ, PYTHONHASHSEED="0")))
HERE = os.path.dirname(os.path.abspath(__file__))
DECK_DEFAULT = os.path.join(os.path.dirname(HERE), "decks", "kykar_flow.txt")
OUT = os.path.join(os.path.dirname(HERE), "results", "decision_traces")

# ------------------------------------------------------------------ loading
def load(deck_path=DECK_DEFAULT):
    os.chdir(HERE); sys.path.insert(0, HERE)
    argv0 = sys.argv
    sys.argv = ["x", "eval", "1", "0", "1", deck_path]          # N=1: the loader itself plays 2 throw-away games
    src = open(os.path.join(HERE, "kykar_bonus.py"), encoding="utf8").read()
    g = {"__name__": "ktrace_load", "__file__": os.path.join(HERE, "kykar_bonus.py")}
    err = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
        exec(compile(src, os.path.join(HERE, "kykar_bonus.py"), "exec"), g)
    sys.argv = argv0
    G = g["G_"]
    return G, G["K"], G["uni_deck"](deck_path)

class Ctx: pass
C_ = Ctx()
def init(deck_path=DECK_DEFAULT):
    C_.G, C_.K, C_.deck = load(deck_path)
    C_.pools = {"TTS": (C_.G["PL_TTS"], C_.G["PL_TTSW"]), "Top100": (C_.G["PL_T100"], None)}
    install(C_.K, C_.G)
    return C_

def stream_game(pod_name, idx, deck=None):
    """build (not play) game number idx of the eval stream, exactly as pl_run does"""
    pool, w8 = C_.pools[pod_name]
    rng = random.Random(1); names = list(pool); w = [w8.get(x, 0) if w8 else 1 for x in names]
    pod = grng = None
    for i in range(idx + 1):
        pod = []
        while len(pod) < 3:
            c = rng.choices(names, w)[0]
            if c not in pod: pod.append(c)
        grng = random.Random(rng.random())
    return pod, grng

def make_game(pod_name, idx, record):
    pod, grng = stream_game(pod_name, idx)
    K = C_.K
    K.Game._ktr_record = record          # consumed by the __init__ wrapper
    try:
        s = K.Game(pod, 1.0, False, grng, C_.deck)
    finally:
        K.Game._ktr_record = False
    s._pod_name = pod_name; s._idx = idx; s._podlist = pod
    return s

# ------------------------------------------------------------------ helpers
def short(n):
    if n == "Approach of the Second Sun": return "Approach"
    if n.startswith("Dollmaker"): return "Dollmaker's Shop"
    if n.startswith("Sink into"): return "Sink into Stupor"
    return n.split(",")[0] if "," in n and not n.startswith("Kykar") else n
def cnt(l): return collections.Counter(l)
def fmt_list(l, maxn=40):
    c = collections.Counter(l); out = []
    for k in sorted(c, key=lambda x: (-1 if x == "Basic" else 0, x)):
        out.append(short(k) + (f"x{c[k]}" if c[k] > 1 else ""))
    return ", ".join(out[:maxn]) + (" ..." if len(out) > maxn else "")
def mvof(n):
    try: return C_.K.C[n][0]
    except Exception: return 0
def typ(n):
    try: return C_.K.C[n][1]
    except Exception: return "?"
ENGINE = ["Impact Tremors", "Purphoros, God of the Forge", "Warleader's Call", "Anointed Procession", "Arcane Bombardment", "Cathars' Crusade",
          "Harmonic Prodigy", "Roaming Throne", "Jin-Gitaxias, Progress Tyrant", "Third Path Iconoclast", "Monastery Mentor", "Vraska, Soul of Stone",
          "Starfield of Nyx", "Arcane Adaptation", "Stormchaser's Talent", "Artist's Talent", "Jeskai Ascendancy", "Roaming Throne", "Rhystic Study"]
PAYOFF = ["Impact Tremors", "Purphoros, God of the Forge", "Warleader's Call"]       # damage per creature entering
def engine_n(s): return sum(1 for e in set(ENGINE) if s.bf[e])
def spirits(s): return int(s.fly[0] + s.sfly[0])
def rocks(s): return [n for n in list(s.bf) if s.bf[n] and typ(n) == "rock"] + [n for n in ("Sol Ring", "Thought Vessel", "Sapphire Medallion") if s.bf[n] and typ(n) != "rock"]
def bf_list(s):
    return [(n, s.bf[n]) for n in sorted(s.bf) if s.bf[n] and n != "Reliquary Tower"]
def snap(s):
    return dict(hand=cnt(s.hand), lib=cnt(s.lib), gy=cnt(s.gy), bf=cnt({n: s.bf[n] for n in s.bf if s.bf[n]}), spirits=spirits(s), gr=int(s.gr[0] + s.sgr[0]))
def diff(a, b):
    """Counter b - a split into added/removed lists"""
    add = list((b - a).elements()); rem = list((a - b).elements()); return add, rem
def state(s):
    ap_hand = "Approach of the Second Sun" in s.hand
    ap_lib = "Approach of the Second Sun" in s.lib
    return dict(turn=s.turn, rnd=s.round, hand=list(s.hand), lands=s.lands, rocks=rocks(s), pool=int(s.pool), treas=int(s.treas), spirits=spirits(s),
                spirits_sick=int(s.sfly[0]), gr=int(s.gr[0] + s.sgr[0]), kykar=bool(s.kykar), tax=s.tax, eng=engine_n(s), ap_hand=ap_hand, ap_lib=ap_lib,
                ap_n=int(getattr(s, "ap_n", 0)), life=int(s.life), lib=len(s.lib), gy=len(s.gy),
                bf=bf_list(s), opps=[(o.name, int(o.life), round(o.P, 1), o.alive) for o in s.opps], avail=int(s.avail(True)))

def castable_opts(s):
    """cards in hand the main loop could cast right now: wants + affordable + colours (read-only replica of Game.main_phase's test)"""
    K = C_.K; out = []
    reserve = 0
    try: reserve = s.reserve()
    except Exception: pass
    for name in sorted(set(s.hand), key=lambda c: K.PRIO.get(c, 99)):
        if K.C[name][1] == "land": continue
        try:
            if not s.wants(name): continue
            need = s.cost(name); sac = name in K.SAC_OK
            room = s.avail(sac) - (0 if K.PRIO.get(name, 99) < 40 else reserve)
            if need <= room and s.colors_ok(name, sac): out.append((name, need, K.PRIO.get(name, 99)))
        except Exception:
            pass
    return out
def held_cards(s):
    K = C_.K
    return [c for c in s.hand if K.C[c][1] != "land" and (K.C[c][2] & {"counter", "protect", "redirect", "slip", "copy"} or c in ("Seething Song", "Remove Enchantments", "Render Silent"))]

TUTORS = {"Gamble", "Enlightened Tutor", "Idyllic Tutor", "Replenish", "Improvisation Capstone", "Brainstorm", "Ponder", "Opt", "Consider", "Confounding Riddle"}
ENTER_TUT = {"Spellseeker", "Snapcaster Mage"}

# ------------------------------------------------------------------ wrappers
def install(K, G):
    if getattr(K.Game, "_ktr_installed", False): return
    K.Game._ktr_installed = True
    Game = K.Game
    BXS = G["BXS"]

    def ev(s, **kw):
        l = s.__dict__.get("_ev")
        if l is not None: l.append(kw)
    def on(s): return s.__dict__.get("_ev") is not None

    o_init = Game.__init__
    def w_init(s, *a, **k):
        if getattr(Game, "_ktr_record", False):
            s._ev = []; s._depth = 0; s._ctx = None; s._in_main = False; s._turn_start = False
        o_init(s, *a, **k)
    Game.__init__ = w_init

    o_mull = Game.mulligan
    def w_mull(s):
        if not on(s): return o_mull(s)
        h0 = list(s.hand); l0 = sum(1 for c in h0 if typ(c) == "land")
        o_mull(s)
        ev(s, k="open", h0=h0, h1=list(s.hand), mull=(h0 != list(s.hand)), l0=l0, l1=sum(1 for c in s.hand if typ(c) == "land"))
    Game.mulligan = w_mull

    o_draw = Game.draw
    def w_draw(s, n=1):
        if not on(s): return o_draw(s, n)
        h0 = cnt(s.hand); g0 = cnt(s.gy); l0 = len(s.lib)
        o_draw(s, n)
        add, _ = diff(h0, cnt(s.hand))
        if add or n: ev(s, k="draw", n=int(n), cards=add, depth=s._depth, lib0=l0)
    Game.draw = w_draw

    o_disc = Game.discard_worst
    def w_disc(s):
        if not on(s): return o_disc(s)
        h0 = list(s.hand); g0 = len(s.gy)
        o_disc(s)
        if len(s.gy) > g0: ev(s, k="discard", card=s.gy[-1], hand=h0, why="worst-value")
    Game.discard_worst = w_disc

    o_pl = Game.play_land
    def w_pl(s):
        if not on(s): return o_pl(s)
        lands_in_hand = sorted(set(c for c in s.hand if typ(c) == "land"))
        n0 = s.lands; fl0 = len(s.__dict__.get("fg_lands", []))
        o_pl(s)
        fl = s.__dict__.get("fg_lands", [])
        info = fl[-1] if len(fl) > fl0 else None
        ev(s, k="land", opts=lands_in_hand, played=(info["name"] if info else None), cols=(info["cols"] if info else None), tapped=(info["tapped"] if info else None),
           n=s.lands, nhand_lands=len(lands_in_hand))
    Game.play_land = w_pl

    o_pay = Game.pay
    def w_pay(s, x, sac_ok=False):
        if not on(s): return o_pay(s, x, sac_ok)
        n0 = spirits(s); p0 = int(s.pool + s.treas); r = o_pay(s, x, sac_ok); d = n0 - spirits(s)
        if r and s._depth == 0: ev(s, k="pay0", cost=x, pool0=p0, pool1=int(s.pool + s.treas), in_main=s._in_main)
        if d > 0: ev(s, k="sac", n=int(d), cost=x)
        return r
    Game.pay = w_pay

    o_cast = Game.cast
    def w_cast(s, name, sac_ok=False, x=0):
        if not on(s): return o_cast(s, name, sac_ok, x)
        top = (s._depth == 0 and s._in_main)
        opts = castable_opts(s) if top else None
        pre = dict(pool=int(s.pool), treas=int(s.treas), spirits=spirits(s), hand_n=len(s.hand), avail=int(s.avail(True)), turn=s.turn, kykar=s.kykar,
                   eng=engine_n(s), ap_hand="Approach of the Second Sun" in s.hand, ap_lib="Approach of the Second Sun" in s.lib, ap_n=int(getattr(s, "ap_n", 0)),
                   creatures=s.creatures(), lands=s.lands, rocks=len(rocks(s)))
        try: pre["cost"] = int(s.cost(name) + (3 * x if "crackle" in C_.K.C[name][2] else x))
        except Exception: pre["cost"] = None
        e = dict(k="cast", name=name, ok=None, x=x, top=top, depth=s._depth, opts=opts, pre=pre, pool1=None, treas1=None, countered=False, sac=bool(sac_ok))
        s._ev.append(e)
        saved = s._ctx; s._ctx = dict(pre, card=name)
        s._depth += 1
        try: ok = o_cast(s, name, sac_ok, x)
        finally: s._depth -= 1; s._ctx = saved
        e.update(ok=bool(ok), pool1=int(s.pool), treas1=int(s.treas), countered=bool(getattr(s, "countered", False)) and bool(ok), spirits1=spirits(s))
        return ok
    Game.cast = w_cast

    o_res = Game.resolve
    def w_res(s, name, copy=False):
        if not on(s) or name not in TUTORS:
            return o_res(s, name, copy)
        a = snap(s); pre = dict(s._ctx or {})
        pre.update(dict(hand_n=len(s.hand), turn=s.turn, kykar=bool(s.kykar), eng=engine_n(s), lib_n=len(s.lib), nxt=int(s.lands + s.rock + 1 + (spirits(s) if s.kykar else 0)),
                        payoff=sum(1 for e in PAYOFF if s.bf[e]), spirits=spirits(s), creatures=s.creatures(), lands=s.lands, rocks=len(rocks(s)), gy_ench=sum(1 for g in s.gy if typ(g) == "ench"),
                        opp_min=int(min((o.life for o in s.alive_opps()), default=0)), opp_P=round(max((o.P for o in s.alive_opps()), default=0), 1), copy=bool(copy)))
        e = dict(k="resolve", name=name, copy=bool(copy), pre=pre, hand_add=[], hand_rem=[], lib_taken=[], lib_put=[], gy_add=[], gy_rem=[], bf_add=[], hand0=list(a["hand"].elements()),
                 lib_has=sorted(a["lib"].elements()), gy0=sorted(a["gy"].elements()), depth=s._depth)
        s._ev.append(e)
        top0 = s.lib[-1] if s.lib else None
        o_res(s, name, copy)
        b = snap(s)
        e["top_after"] = s.lib[-1] if s.lib else None; e["top_before"] = top0
        if name == "Enlightened Tutor" and e["top_after"] is not None and (e["top_after"] != top0 or True): e["tutored_top"] = e["top_after"]
        h_add, h_rem = diff(a["hand"], b["hand"]); l_add, l_rem = diff(a["lib"], b["lib"]); g_add, g_rem = diff(a["gy"], b["gy"]); f_add, _ = diff(a["bf"], b["bf"])
        e.update(hand_add=h_add, hand_rem=h_rem, lib_taken=l_rem, lib_put=l_add, gy_add=g_add, gy_rem=g_rem, bf_add=f_add)
    Game.resolve = w_res

    o_ep = Game.enter_permanent
    def w_ep(s, name):
        if not on(s) or name not in ENTER_TUT and not (s._turn_start and typ(name) == "ench"):
            return o_ep(s, name)
        a = snap(s); pre = dict(s._ctx or {})
        pre.update(dict(hand_n=len(s.hand), turn=s.turn, kykar=bool(s.kykar), eng=engine_n(s), lib_n=len(s.lib), nxt=int(s.lands + s.rock + 1 + (spirits(s) if s.kykar else 0)),
                        payoff=sum(1 for e in PAYOFF if s.bf[e]), spirits=spirits(s), creatures=s.creatures(), lands=s.lands, rocks=len(rocks(s)),
                        opp_min=int(min((o.life for o in s.alive_opps()), default=0)), upkeep=bool(s._turn_start)))
        e = dict(k="enter", name=name, kind=("starfield" if s._turn_start else name), pre=pre, hand_add=[], lib_taken=[], gy_add=[], gy_rem=[], bf_add=[], hand0=list(a["hand"].elements()),
                 lib_has=sorted(a["lib"].elements()), gy0=sorted(a["gy"].elements()), depth=s._depth)
        s._ev.append(e)
        o_ep(s, name)
        b = snap(s)
        h_add, h_rem = diff(a["hand"], b["hand"]); l_add, l_rem = diff(a["lib"], b["lib"]); g_add, g_rem = diff(a["gy"], b["gy"]); f_add, _ = diff(a["bf"], b["bf"])
        e.update(hand_add=h_add, lib_taken=l_rem, gy_add=g_add, gy_rem=g_rem, bf_add=f_add)
    Game.enter_permanent = w_ep

    o_turn = Game.our_turn
    def w_turn(s):
        if not on(s): return o_turn(s)
        s._turn_start = True; s._bxs0 = dict(BXS)
        ev(s, k="turn_begin", hand=list(s.hand), turn=s.turn + 1, rnd=s.round, xt=int(s.xturns), pending=int(getattr(s, "pending_x", 0)),
           open_mana=int(getattr(s, "open_mana", 0)), life=int(s.life))
        h0 = list(s.hand)
        o_turn(s)
        s._turn_start = False; s._in_main = False
        ev(s, k="turn_end", hand=list(s.hand), pool=int(s.pool), treas=int(s.treas), open_mana=int(getattr(s, "open_mana", 0)), spirits=spirits(s), life=int(s.life),
           opps=[(o.name, int(o.life), round(o.P, 1), o.alive) for o in s.opps])
    Game.our_turn = w_turn

    o_main = Game.main_phase
    def w_main(s):
        if not on(s): return o_main(s)
        s._turn_start = False; first = not s._in_main
        if s._in_main: return o_main(s)          # re-entry by a layer (e.g. Skullclamp second pass): do not re-open the section
        s._in_main = True
        st = state(s); b0 = dict(BXS)
        ev(s, k="main", st=st, held=held_cards(s), opts=castable_opts(s))
        i0 = len(s._ev); h_start = cnt(s.hand); pool_start = int(s.pool + s.treas)
        try: o_main(s)
        finally: s._in_main = False
        d = {}
        for k2, v in BXS.items():
            dv = v - b0.get(k2, 0)
            if dv: d[k2[1]] = dv
        logged = cnt([x["name"] for x in s._ev[i0:] if x["k"] == "cast" and x.get("ok")]) + cnt([x["card"] for x in s._ev[i0:] if x["k"] == "discard"]) + cnt([x["card"] for x in s._ev[i0:] if x["k"] == "land" and False])
        logged = logged + cnt([c for x in s._ev[i0:] if x["k"] == "resolve" for c in x.get("gy_add", [])])
        gone = (h_start - cnt(s.hand)) - logged
        gone = [c for c in gone.elements() if typ(c) != "land"]
        ev(s, k="main_end", pool=int(s.pool), treas=int(s.treas), hand=list(s.hand), spirits=spirits(s), counts=d, left_opts=castable_opts(s), kykar=bool(s.kykar), unlogged=gone,
           pool_start=pool_start, logged_cast_n=len([x for x in s._ev[i0:] if x["k"] == "cast" and x.get("ok")]))
    Game.main_phase = w_main

    o_comb = Game.combat
    def w_comb(s):
        if not on(s): return o_comb(s)
        l0 = [(o.name, o.life, o.alive) for o in s.opps]; d0 = dict(s.dmg); sp0 = spirits(s); gr0 = int(s.gr[0])
        o_comb(s)
        d1 = {k2: s.dmg[k2] - d0.get(k2, 0) for k2 in s.dmg if s.dmg[k2] - d0.get(k2, 0) > 0.01}
        ev(s, k="combat", dmg=d1, lives=[(o.name, int(o.life), o.alive) for o in s.opps], depth=s._depth, spirits=sp0, gr=gr0, was_main=False)
    Game.combat = w_comb

    o_ans = Game.answer
    def w_ans(s, kind, spell=True):
        if not on(s): return o_ans(s, kind, spell)
        opts = [c for c in s.hand if typ(c) != "land" and (C_.K.C[c][2] & {"counter", "protect", "slip", "redirect"})]
        om = int(getattr(s, "open_mana", 0))
        r = o_ans(s, kind, spell)
        ev(s, k="answer", kind=kind, held=opts, open_mana=om, used=r)
        return r
    Game.answer = w_ans

    o_wipe = Game.wipe
    def w_wipe(s):
        if not on(s): return o_wipe(s)
        sp = spirits(s); gr = int(s.gr[0] + s.sgr[0]); eng = engine_n(s); ky = s.kykar
        r = o_wipe(s)
        ev(s, k="wipe", result=r, spirits=sp, gr=gr, eng=eng, kykar=ky)
        return r
    Game.wipe = w_wipe
    o_rem = Game.removal
    def w_rem(s):
        if not on(s): return o_rem(s)
        ky = s.kykar; bf0 = cnt({n: s.bf[n] for n in s.bf if s.bf[n]})
        r = o_rem(s)
        bf1 = cnt({n: s.bf[n] for n in s.bf if s.bf[n]})
        ev(s, k="removal", kykar_before=ky, kykar_after=bool(s.kykar), lost=list((bf0 - bf1).elements()))
        return r
    Game.removal = w_rem

    o_opp = Game.opp_turn
    def w_opp(s, o):
        if not on(s): return o_opp(s, o)
        P0 = o.P; life0 = s.life; sp0 = spirits(s); ol0 = {x.name: x.life for x in s.opps}; h0 = len(s.hand)
        o_opp(s, o)
        ev(s, k="opp", name=o.name, P0=round(P0, 1), P1=round(o.P, 1), my_life0=int(life0), my_life1=int(s.life), spirits0=sp0, spirits1=spirits(s), hand_drawn=len(s.hand) - h0,
           lives=[(x.name, int(x.life), x.alive) for x in s.opps], res=s.result, cause=s.cause)
    Game.opp_turn = w_opp

    o_end = Game.end_step
    def w_end(s):
        if not on(s): return o_end(s)
        h0 = len(s.hand); hl = list(s.hand); g0 = len(s.gy)
        o_end(s)
        if len(s.gy) > g0 or len(s.hand) < h0: ev(s, k="end_discard", cards=s.gy[g0:], hand_before=hl)
    Game.end_step = w_end

# ------------------------------------------------------------------ rendering
def mana_str(st):
    r = f"{st['lands']} lands" + (f" + rocks[{', '.join(short(x) for x in st['rocks'])}]" if st['rocks'] else "")
    return r + f" | pool {st['pool']}" + (f" + {st['treas']} treasure" if st['treas'] else "") + f" | Spirits {st['spirits']}" + (f" ({st['spirits_sick']} summoning-sick)" if st['spirits_sick'] else "")
def oshort(n):
    m = re.match(r"^([^(\[]+)", n); return m.group(1).strip()
def render(s, title=""):
    """compact play-by-play: one block per our turn, one line per group of opponent turns"""
    out = []; P = out.append
    P(f"##### {title}  pod={s._pod_name}[{s._idx}]  opponents={[oshort(x) for x in s._podlist]}")
    P(f"##### RESULT={s.result} cause={s.cause} rounds={s.round} our_turns={s.turn} extra_turns={s.xturns}")
    opened = False; pend_draw = []; opp_buf = []; ind = "    "
    def flush_opp():
        if opp_buf:
            P("  theirs: " + "; ".join(opp_buf)); opp_buf.clear()
    for e in s._ev:
        k = e["k"]
        if k == "open":
            opened = True
            P(f"OPEN 7: {fmt_list(e['h0'])} [{e['l0']} lands]" + (f" -> MULLIGAN (free) to: {fmt_list(e['h1'])} [{e['l1']} lands]" if e["mull"] else " -> keep"))
        elif k == "draw":
            if opened:
                pend_draw.append(f"{e['n']}:{fmt_list(e['cards']) if e['cards'] else '-'}" if e['depth'] == 0 else f"({fmt_list(e['cards'])})")
        elif k == "turn_begin":
            flush_opp()
            P(f"T{e['turn']} (rd {e['rnd']}) life {e['life']}")
            pend_draw = []
        elif k == "land":
            if e["played"]:
                pend_land = f"land {short(e['played'])}({e['cols']}{',TAPPED' if e['tapped'] else ''}) of [{fmt_list(e['opts'])}]"
            else: pend_land = "no land" + (f" (had {fmt_list(e['opts'])})" if e["opts"] else "")
            e["_s"] = pend_land
            P(f"{ind}drew {' '.join(pend_draw)}; {pend_land}"); pend_draw = []
        elif k == "main":
            st = e["st"]
            P(f"{ind}hand: {fmt_list(st['hand'])}")
            P(f"{ind}mana {st['lands']}L{'+' + ','.join(short(x) for x in st['rocks']) if st['rocks'] else ''} pool {st['pool']}{'+%dT' % st['treas'] if st['treas'] else ''} spirits {st['spirits']} (max spend {st['avail']}) | Kykar {'ON' if st['kykar'] else 'cmd(tax %d)' % st['tax']} | engine {st['eng']} | Approach {'hand' if st['ap_hand'] else ('lib' if st['ap_lib'] else 'gone')}x{st['ap_n']}")
            P(f"{ind}board: {', '.join(short(n) + (f'x{c}' if c > 1 else '') for n, c in st['bf']) or '-'} | tokens ground {st['gr']} | opp: " + ", ".join(f"{oshort(n)} {l}/P{p}{'' if a else ' DEAD'}" for n, l, p, a in st["opps"]))
            if e["held"]: P(f"{ind}holding: {fmt_list(e['held'])}")
            P(f"{ind}castable: " + (", ".join(f"{short(n)}({c})" for n, c, pr in e["opts"]) or "none"))
        elif k == "cast":
            d = ind + "  " * (e["depth"] + 1)
            if not e["ok"]: P(f"{d}cast {short(e['name'])} FAILED"); continue
            pre = e["pre"]
            sac = 0
            alt = ""
            if e["top"] and e["opts"] and len(e["opts"]) > 1:
                alt = "  over: " + ", ".join(f"{short(n)}({c})" for n, c, pr in e["opts"] if n != e["name"])
            P(f"{d}{'CAST' if e['top'] else 'cast~'} {short(e['name'])}{' X=%d' % e['x'] if e['x'] else ''} mv{mvof(e['name'])} pool {pre['pool']}>{e['pool1']}{' COUNTERED' if e['countered'] else ''}{alt}")
        elif k in ("resolve", "enter"):
            d = ind + "  " * (e["depth"] + 2)
            nm = e["name"]; pre = e["pre"]
            if k == "resolve" and nm in ("Brainstorm", "Ponder", "Opt", "Consider", "Confounding Riddle"):
                P(f"{d}{short(nm)}: +[{fmt_list(e['hand_add'])}] back/gy [{fmt_list(e['hand_rem'])}|{fmt_list(e['gy_add'])}]"); continue
            lab = short(nm) if k == "resolve" else (e.get("kind") + ":" + short(nm))
            took = fmt_list(e['lib_taken']) if e['lib_taken'] else ''
            if e.get('tutored_top'): took = 'to TOP of library: ' + short(e['tutored_top'])
            P(f"{d}TUTOR {lab}: took [{took}] bf+[{fmt_list(e['bf_add'])}] disc/gy+[{fmt_list(e['gy_add'])}] (mana-next {pre.get('nxt')}, hand {pre.get('hand_n')}, lib-notable: {notable_in_lib(nm, e['lib_has'])[:150]})")
        elif k == "pay0":
            P(f"{ind}  PAID {e['cost']} mana outside cast() (layer code: Room door / activated ability / etc.), pool {e['pool0']}>{e['pool1']}")
        elif k == "sac":
            P(f"{ind}      (paid {e['n']} of the cost by sacrificing Spirit(s) for R)")
        elif k == "discard":
            P(f"{ind}  discard {short(e['card'])}")
        elif k == "main_end":
            c = e["counts"]
            extra = f" effects {dict(c)}" if c else ""
            if e.get("unlogged"): extra += f" ** played by layer code (not via cast()): {fmt_list(e['unlogged'])}"
            P(f"{ind}end main: pool {e['pool']}{'+%dT' % e['treas'] if e['treas'] else ''} hand {len(e['hand'])}" + (f" LEFT-CASTABLE {', '.join(short(n) for n, _, _ in e['left_opts'])}" if e["left_opts"] else "") + extra)
        elif k == "combat":
            if e["dmg"]:
                P(f"{ind}combat: " + ", ".join(f"{a} {round(v,1)}" for a, v in e["dmg"].items()) + " | opp life " + ", ".join(f"{oshort(n)} {l}{'' if a else 'X'}" for n, l, a in e["lives"]))
        elif k == "end_discard":
            P(f"{ind}end-step discard: {fmt_list(e['cards'])}")
        elif k == "turn_end":
            P(f"{ind}open mana for their turn {e['open_mana']}, hand {len(e['hand'])}")
        elif k == "answer":
            opp_buf.append(f"[answer {e['kind']}: held {fmt_list(e['held']) or '-'} open {e['open_mana']} -> {e['used']}]")
        elif k == "wipe":
            opp_buf.append(f"[WIPE -> {e['result']}; lost spirits {e['spirits']}, ground {e['gr']}, engine {e['eng']}, Kykar {e['kykar']}]")
        elif k == "removal":
            opp_buf.append(f"[spot removal: Kykar {e['kykar_before']}>{e['kykar_after']} lost {fmt_list(e['lost'])}]")
        elif k == "opp":
            opp_buf.append(f"{oshort(e['name'])} P{e['P0']}>{e['P1']} (me {e['my_life0']}>{e['my_life1']})" + (f" **{e['res']} {e['cause']}" if e["res"] else ""))
    flush_opp()
    return "\n".join(out)

def notable_in_lib(name, lib):
    K = C_.K
    if name in ("Gamble",):
        keep = [c for c in sorted(set(lib)) if typ(c) != "land" and mvof(c) >= 0 and c != "Basic"]
        return f"{len(lib)} cards in library, {len(keep)} distinct nonland (any card legal)"
    if name in ("Enlightened Tutor", "Idyllic Tutor"):
        return ", ".join(short(c) for c in sorted(set(lib)) if typ(c) == "ench" or (name == "Enlightened Tutor" and typ(c) in ("art", "rock")))
    if name == "Spellseeker":
        return ", ".join(short(c) for c in sorted(set(lib)) if typ(c) in ("inst", "sorc") and mvof(c) <= 2)
    return ""

# ------------------------------------------------------------------ commands
def run_traced(pod, idx):
    s = make_game(pod, idx, True)
    s.play()
    return s
def cmd_trace(args):
    if not args and os.environ.get("KTRACE"):
        args = []
        for it in os.environ["KTRACE"].split(","): p, i = it.split(":"); args += [p, i]
    for j in range(0, len(args), 2):
        s = run_traced(args[j], int(args[j + 1]))
        print(render(s, f"trace {args[j]} {args[j+1]}")); print()

def cmd_sample(args):
    seed = int(args[0]); n = int(args[1]) if len(args) > 1 else 15
    rng = random.Random(seed)
    pods = ["TTS"] * ((n + 1) // 2) + ["Top100"] * (n // 2); rng.shuffle(pods)
    os.makedirs(OUT, exist_ok=True)
    index = []; k = 0
    for pod in pods:
        i = rng.randrange(1, 9999)
        for off, lab in ((-1, "before"), (0, "MAIN"), (1, "after")):
            k += 1
            s = run_traced(pod, i + off)
            tid = f"{pod}_{i+off:05d}"
            txt = render(s, f"trace {k:02d} ({lab} of sample game {pod}[{i}])")
            fn = os.path.join(OUT, f"trace_{k:02d}_{tid}.txt")
            open(fn, "w", encoding="utf8").write(txt + "\n")
            index.append(dict(n=k, id=tid, role=lab, pod=pod, idx=i + off, result=s.result, cause=s.cause, rounds=s.round, file=os.path.basename(fn)))
    json.dump(dict(sample_seed=seed, picks=index), open(os.path.join(OUT, "index.json"), "w"), indent=1)
    print(f"wrote {k} traces to {OUT}")

# ---- aggregation
def detect(s, rec):
    """sequencing detectors computed on the event list of one game"""
    K = C_.K; evs = s._ev; det = rec["det"]
    turn_main = None
    for e in evs:
        if e["k"] == "main": turn_main = e
        if e["k"] == "cast" and e["top"] and e["ok"]:
            n = e["name"]; opts = [o[0] for o in (e["opts"] or [])]; pre = e["pre"]
            if n == "Kykar":
                # a rock castable with net gain left uncast: Sol Ring (net +1), Signets/Talismans/Vessel/Medallion (cost 2 net -1 now but +1/turn)
                if "Sol Ring" in opts and pre["avail"] < 6: det["kykar_before_solring"] = det.get("kykar_before_solring", 0) + 1
            if n == "Gamble":
                rec.setdefault("gamble_cast", []).append(dict(turn=pre["turn"], hand_n=pre["hand_n"], avail=pre["avail"]))
    return rec

def cmd_agg(args):
    pod = args[0]; N = int(args[1]); part = int(args[2]) if len(args) > 2 else 0; nparts = int(args[3]) if len(args) > 3 else 1
    pool, w8 = C_.pools[pod]
    names = list(pool); w = [w8.get(x, 0) if w8 else 1 for x in names]
    rng = random.Random(1); K = C_.K
    recs = []; games = []; t0 = time.time()
    for i in range(N):
        pod_l = []
        while len(pod_l) < 3:
            c = rng.choices(names, w)[0]
            if c not in pod_l: pod_l.append(c)
        grng = random.Random(rng.random())
        if i % nparts != part: continue
        K.Game._ktr_record = True
        try: s = K.Game(pod_l, 1.0, False, grng, C_.deck)
        finally: K.Game._ktr_record = False
        s.play()
        g = dict(i=i, res=s.result, cause=s.cause, rnd=s.round, turns=s.turn, evs=[])
        for e in s._ev:
            k = e["k"]
            if k in ("resolve", "enter"):
                e2 = dict(e); e2.pop("lib_has", None); e2.pop("gy0", None)
                e2["lib_has_n"] = len(e["lib_has"])
                e2["lib_flags"] = {c: (c in e["lib_has"]) for c in ("Approach of the Second Sun", "Crackle with Power", "Sol Ring", "Impact Tremors", "Arcane Bombardment", "Purphoros, God of the Forge",
                                                                 "Warleader's Call", "Anointed Procession", "Cathars' Crusade", "Burn Down the House", "Rhystic Study", "Counterspell", "Replenish")}
                e2["lib_ench"] = sorted(set(c for c in e["lib_has"] if typ(c) == "ench"))
                e2["lib_land_n"] = sum(1 for c in e["lib_has"] if typ(c) == "land")
                e2["gy0"] = sorted(c for c in e["gy0"] if typ(c) == "ench")
                e2["hand0"] = e["hand0"]
                g["evs"].append(e2)
            elif k == "cast" and e["top"]:
                g["evs"].append(dict(k="cast", name=e["name"], ok=e["ok"], opts=e["opts"], pre=e["pre"], pool1=e["pool1"], countered=e["countered"]))
            elif k in ("main", "main_end", "land", "open", "wipe", "removal", "answer", "sac", "pay0", "opp", "combat", "discard"):
                e2 = dict(e)
                if k == "opp": e2.pop("lives", None)
                if k == "combat": e2.pop("lives", None)
                if k == "main": e2["st"] = {kk: vv for kk, vv in e["st"].items() if kk not in ("bf", "opps")}; e2["bf"] = e["st"]["bf"]
                g["evs"].append(e2)
        games.append(g)
        if len(games) % 500 == 0: print(f"{pod} part {part}: {len(games)} games, {time.time()-t0:.0f}s", flush=True)
    os.makedirs(OUT, exist_ok=True)
    hs = os.environ.get("PYTHONHASHSEED", "0")
    fn = os.path.join(OUT, f"agg_{pod}_{part}of{nparts}.json" if hs == "0" else f"agg_{pod}_{part}of{nparts}_hash{hs}.json")
    json.dump(games, open(fn, "w"))
    print(f"wrote {fn} ({len(games)} games, {time.time()-t0:.0f}s)")

def cmd_selftest(args):
    """traced game vs untraced game: same result / round / turns / damage for N games per pod"""
    N = int(args[0]); K = C_.K; bad = 0; tot = 0
    for pod in ("TTS", "Top100"):
        pool, w8 = C_.pools[pod]; names = list(pool); w = [w8.get(x, 0) if w8 else 1 for x in names]
        rng = random.Random(1)
        for i in range(N):
            p = []
            while len(p) < 3:
                c = rng.choices(names, w)[0]
                if c not in p: p.append(c)
            seed = rng.random()
            outs = []
            for rec in (False, True):
                K.Game._ktr_record = rec
                try: s = K.Game(p, 1.0, False, random.Random(seed), C_.deck)
                finally: K.Game._ktr_record = False
                s.play()
                outs.append((s.result, s.cause, s.round, s.turn, s.xturns, round(sum(s.dmg.values()), 3), len(s.hand), len(s.lib), int(s.life)))
            tot += 1
            if outs[0] != outs[1]:
                bad += 1
                if bad <= 5: print("MISMATCH", pod, i, outs)
    print(f"selftest: {tot} games, {bad} mismatches")

if __name__ == "__main__":
    cmd = sys.argv[1]; args = sys.argv[2:]
    init()
    {"trace": cmd_trace, "sample": cmd_sample, "agg": cmd_agg, "selftest": cmd_selftest}[cmd](args)
