"""Seven candidate cards on the CURRENT list (Throne, Adaptation, Brought Back, Spellseeker), politics on.
Jeska's Will (2R): Kykar out -> both modes: R per card in the fullest opponent hand + exile top 3, play them this turn
  (unplayed ones are lost after the main phase). No Kykar: exile mode only.
Mizzix's Mastery (3R / overload 5RRR): copy + cast free one extra-turn spell from the graveyard, or (overload) every
  instant/sorcery there; spells that need a target are cast for their triggers only.
Improvisation Capstone (5RR): exile from the top until total MV >= 4, cast the nonland ones free; Paradigm repeats it
  at the start of each of our main phases.
Expropriate (7UU): our time vote + each opponent votes time (SV_TIME) or money (we steal their best permanent).
Pyretic Ritual / Seething Song: +3 / +5 R; cast only when the mana enables a card or a payoff (Guttersnipe, Storm-Kiln,
  Kykar with no counter held) is out. Ritual mana is gone at end of turn (not counter mana).
Nexus of Fate (5UU instant): extra turn, shuffles back into the library instead of the graveyard.
Usage: python kykar_seven.py one|pack N part nparts"""
import sys
SV_PACKF = sys.argv[5] if len(sys.argv) > 5 else "sv_pack.txt"
SV_MODE = sys.argv[1]; N_SV, SV_PART, SV_NP = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
sys.argv = ["x", str(N_SV), "0", "1"]
sv_src = open("kykar_recur.py", encoding="utf8").read().split("def rc_sw", 1)[0]
exec(sv_src)
SV_CUR = [x for x in PL_NEWL if x != "Reverberate"] + [RC_BB]
JW, MZ, CP, EX, PY, SS, NX = ("Jeska's Will", "Mizzix's Mastery", "Improvisation Capstone", "Expropriate",
                              "Pyretic Ritual", "Seething Song", "Nexus of Fate")
SV_NEW = [JW, MZ, CP, EX, PY, SS, NX]
K.card(JW, 3, "sorc", "jeska"); K.card(MZ, 4, "sorc", "mizzix"); K.card(CP, 7, "sorc", "capstone")
K.card(EX, 9, "sorc", "xturn", "expro"); K.card(PY, 2, "inst", "ritual"); K.card(SS, 3, "inst", "ritual")
K.card(NX, 7, "inst", "xturn")
for c, p in ((JW, 28), (MZ, 60), (CP, 13), (EX, 32), (PY, 98), (SS, 98), (NX, 31)):
    K.PRIO[c] = p; K.VALUE[c] = 100 - p if p < 90 else 40
K.VALUE[MZ] = 60; K.VALUE[CP] = 85
for c in (CP, EX, NX): K.SAC_OK.add(c)
SV_RIT = {PY: 3, SS: 5}
SV_TIME = .4
SV_DEAD = {"counter", "protect", "redirect", "slip", "removal", "copy", "crackle", "swat"}

# --- counters treat the new big spells as key spells
sv_cc = K.Game.counter_check
def sv_counter(s, name):
    if name in (CP, MZ, EX) and not s.goldfish:
        p = 1.0
        for o in s.alive_opps(): p *= (1 - o.a["ctr"] * o.k)
        return s.r.random() > p
    return sv_cc(s, name)
K.Game.counter_check = sv_counter

# --- exile / shuffle instead of the graveyard
sv_gy = K.Game.to_gy
def sv_to_gy(s, name):
    if name in (CP, EX, MZ) and not getattr(s, "sv_gy_ok", False): return
    if name == NX: s.lib.insert(s.r.randrange(len(s.lib) + 1), NX); return
    sv_gy(s, name)
K.Game.to_gy = sv_to_gy

def sv_free(s, c):
    """Cast c from outside the hand without paying its cost (full cast logic)."""
    s.hand.append(c); s.pool += s.cost(c)
    if not s.cast(c, sac_ok=False):
        s.hand.remove(c)

def sv_useful(c):
    t = K.C[c]
    return t[1] != "land" and not (t[1] in K.SPELL and (t[2] & SV_DEAD))

def sv_dig(s):
    total, ex = 0, []
    while total < 4 and s.lib:
        c = s.lib.pop(); ex.append(c); total += K.C[c][0]
    s.sv_dig = getattr(s, "sv_dig", 0) + 1
    for c in sorted(ex, key=lambda c: K.PRIO.get(c, 99)):
        if s.result: return
        if sv_useful(c): sv_free(s, c)

sv_res = K.Game.resolve
def sv_resolve(s, name, copy=False):
    sv_res(s, name, copy)
    tags = K.C[name][2]
    if "jeska" in tags:
        if s.kykar:
            hs = [s.r.randint(1, 5) if s.round <= 5 else s.r.randint(0, 4) for _ in s.alive_opps()]
            m = max(hs) if hs else 0
            s.pool += m; s.rit_mana = getattr(s, "rit_mana", 0) + m
        top = [s.lib.pop() for _ in range(min(3, len(s.lib)))]
        s.hand += top; s.jw_ex = getattr(s, "jw_ex", []) + top
    if "ritual" in tags:
        s.pool += SV_RIT[name]; s.rit_mana = getattr(s, "rit_mana", 0) + SV_RIT[name]
    if "expro" in tags:
        for o in s.alive_opps():
            if s.r.random() < SV_TIME: s.pending_x += 1
            else:
                o.P = max(0.0, o.P - o.a["g2"] * o.k * 1.5); s.sgr[0] += 1; s.sgr[1] += 4
    if "capstone" in tags:
        s.cap_par = True; s.cap_turn = s.turn
        sv_dig(s)
K.Game.resolve = sv_resolve

def sv_enables(s, name):
    """Does the ritual's mana let us cast something we'd skip otherwise?"""
    net = SV_RIT[name] - s.cost(name); a = s.avail()
    for c in set(s.hand):
        if c == name or c in SV_RIT or K.C[c][1] == "land" or c == "Crackle with Power": continue
        cc = 8 if c == MZ else s.cost(c)
        if c != MZ and not sv_wants(s, c): continue
        if a < cc <= a + net: return True
    if "Crackle with Power" in s.hand:
        al = s.alive_opps()
        def kills(m):
            best = 0
            for x in range(1, max(0, m) // 3 + 1):          # Crackle: 3X + {R}{R}
                best = max(best, sum(o.life <= 5 * x for o in sorted(al, key=lambda o: o.life)[:x]))
            return best
        m = s.avail(True) - s.cost("Crackle with Power")
        if kills(m + net) > kills(m): return True
    if s.bf["Guttersnipe"] or s.bf["Storm-Kiln Artist"]: return True
    if s.kykar and not any(K.C[c][2] & {"counter"} for c in s.hand): return True
    return False

sv_wants = K.Game.wants
def sv_w(s, name):
    if name == MZ: return False
    if name in SV_RIT:
        if getattr(s, "sv_in", False): return False
        s.sv_in = True
        try: return sv_enables(s, name)
        finally: s.sv_in = False
    if name == JW: return s.kykar or s.turn >= 6
    if name == CP: return True
    return sv_wants(s, name)
K.Game.wants = sv_w

def sv_mizzix(s):
    if MZ not in s.hand or s.result: return
    gs = [g for g in s.gy if K.C[g][1] in K.SPELL]
    xt = [g for g in gs if "xturn" in K.C[g][2]]
    useful = [g for g in gs if sv_useful(g)]
    over = s.avail(True) >= 8 and (len(useful) >= 4 or (xt and len(gs) >= 3))
    if not over and not (xt and s.avail(True) >= 4 and sv_wants(s, xt[0])): return
    s.pay(8 if over else 4, True); s.hand.remove(MZ)
    first = s.spells_this_turn == 0
    s.on_cast(MZ)
    s.sv_mz = getattr(s, "sv_mz", 0) + 1
    if s.counter_check(MZ):
        s.sv_gy_ok = True; s.to_gy(MZ); s.sv_gy_ok = False; return
    if s.bf["Arcane Bombardment"] and first: s.bombardment()
    targets = gs if over else [xt[0]]
    for g in targets:
        if s.result: return
        if g not in s.gy: continue
        s.gy.remove(g)
        if sv_useful(g):
            n0 = len(s.gy); sv_free(s, g)
            for i in range(len(s.gy) - 1, n0 - 1, -1):     # the copy doesn't stay: the card is exiled
                if s.gy[i] == g: del s.gy[i]; break
        else:
            s.on_cast(g)                                    # cast for its triggers, nothing to target

sv_mp = K.Game.main_phase
def sv_main(s):
    if getattr(s, "cap_par", False) and getattr(s, "cap_turn", -1) != s.turn:
        s.cap_turn = s.turn
        s.on_cast(CP)
        if not s.counter_check(CP): sv_dig(s)
        if s.result: return
    sv_mizzix(s)
    if s.result: return
    sv_mp(s)
    if s.result: return
    sv_mizzix(s)
    if s.result: return
    if getattr(s, "jw_ex", None):
        for c in s.jw_ex:
            if c in s.hand: s.hand.remove(c)
        s.jw_ex = []
K.Game.main_phase = sv_main

sv_ot = K.Game.our_turn
def sv_turn(s):
    s.rit_mana = 0
    sv_ot(s)
K.Game.our_turn = sv_turn
sv_es = K.Game.end_step
def sv_end(s):
    s.pool -= min(s.pool, getattr(s, "rit_mana", 0)); s.rit_mana = 0
    sv_es(s)
K.Game.end_step = sv_end

SV_CUTS = ["Wear // Tear", "Spellseeker", "Reiterate", "Time Warp", "Sensei's Divining Top", "Deflecting Swat",
           "Gamble", "Warleader's Call"]
POOLS = (("TTS", PL_TTS, PL_TTSW), ("Top100", PL_T100, None))
if SV_MODE == "one":
    SV_V = [("(Current list)", "", SV_CUR)] + [(n, c, [x for x in SV_CUR if x != c] + [n]) for n in SV_NEW for c in SV_CUTS]
else:   # pack: comma-separated files of "card<TAB>cut" lines, each file = one package
    SV_V = [("(Current list)", "", SV_CUR)]
    for f in SV_PACKF.split(","):
        sw = [l.split("	") for l in open(f, encoding="utf8").read().strip().splitlines()]
        d = SV_CUR[:]
        for n, c in sw: d.remove(c); d.append(n)
        SV_V.append(("PACK " + f, "", d))
SV_J = [(p, v) for p in POOLS for v in SV_V]
for sv_i, ((sv_pn, sv_pool, sv_w8), (sv_n, sv_c, sv_d)) in enumerate(SV_J):
    if sv_i % SV_NP != SV_PART: continue
    assert len(sv_d) == len(SV_CUR)
    SV_G = []; sv_pl = K.Game.play
    def sv_pl2(s, _p=sv_pl):
        g = _p(s); SV_G.append(g); return g
    K.Game.play = sv_pl2
    sv_r = pl_run(N_SV, sv_d, sv_pool, sv_w8)[0]; K.Game.play = sv_pl
    mz = sum(1 for g in SV_G if getattr(g, "sv_mz", 0)) / N_SV
    dig = sum(getattr(g, "sv_dig", 0) for g in SV_G) / N_SV
    print(f"{sv_pn}\t{sv_n}\t{sv_c}\t{100*sv_r['win']/N_SV:.2f}\tmizzix {100*mz:.1f}%\tdigs/game {dig:.2f}\t"
          f"xturns {sum(g.xturns for g in SV_G)/N_SV:.2f}", flush=True)
