"""DeckCheck list 2026-11-30 (Capstone/Expropriate/Seething Song in, Akroma's Vengeance for Alchemist's Gambit)
vs the same with Palinchron for Hullbreaker Horror. Usage: python kykar_hp.py N part nparts"""
import sys
HP_N, HP_PART, HP_NP = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
sys.argv = ["x", "one", str(HP_N), "0", "1"]
exec(open("kykar_seven.py", encoding="utf8").read().split("SV_CUTS =", 1)[0])
pt = open("kykar_palin.py", encoding="utf8").read()
exec(pt[pt.index('PAL = "Palinchron"'):pt.index("PA_KEEP =")])
AV = "Akroma's Vengeance"
K.card(AV, 6, "sorc", "akroma_v"); K.PRIO[AV] = 34; K.VALUE[AV] = 55
hp_w = K.Game.wants
def hp_wants(s, name):
    if name == AV:
        al = s.alive_opps()
        engines = sum(s.bf[n] for n in list(s.bf) if s.bf[n] and K.C[n][1] in ("ench", "art"))
        return not s.goldfish and bool(al) and max(o.P for o in al) >= 25 and s.creatures() <= 3 and engines <= 2     # (engine guard: audit 2026-12-28; hp_wants had shadowed b3l's)
    return hp_w(s, name)
K.Game.wants = hp_wants
hp_res = K.Game.resolve
def hp_resolve(s, name, copy=False):
    hp_res(s, name, copy)
    if "akroma_v" in K.C[name][2]:
        s.hp_av = getattr(s, "hp_av", 0) + 1
        for o in s.alive_opps(): o.P *= .15
        s.fly = [0, 0.0]; s.gr = [0, 0.0]; s.sfly = [0, 0.0]; s.sgr = [0, 0.0]; s.bonus = 0
        for n in list(s.bf):
            if s.bf[n] and K.C[n][1] in ("creature", "ench", "art", "rock"):
                s.bf[n] = 0; s.to_gy(n)
        s.rock = 0
        if s.kykar: s.kykar = False; s.tax += 2
K.Game.resolve = hp_resolve
hp_mp = K.Game.main_phase
def hp_main(s):
    hp_mp(s)
    if s.result: return
    al = s.alive_opps()
    if AV in s.hand and s.turn >= 7 and s.avail() >= 3 and al and max(o.P for o in al) < 15:   # cycle it
        s.pay(3); s.hand.remove(AV); s.to_gy(AV); s.draw(1)
K.Game.main_phase = hp_main

DC = [x for x in SV_CUR]
for a, b in ((CP, "Sensei's Divining Top"), (EX, "Wear // Tear"), (SS, "Deflecting Swat"), (AV, "Alchemist's Gambit")):
    DC.remove(b); DC.append(a)
V = [("Old list", SV_CUR), ("DeckCheck list", DC), ("DeckCheck, Palinchron for Hullbreaker", [x for x in DC if x != HB] + [PAL])]
J = [(p, v) for p in (("TTS", PL_TTS, PL_TTSW), ("Top100", PL_T100, None)) for v in V]
for i, ((pn, pool, w8), (lab, d)) in enumerate(J):
    if i % HP_NP != HP_PART: continue
    assert len(d) == 99
    G = []; pl = K.Game.play
    def pl2(s, _p=pl):
        g = _p(s); G.append(g); return g
    K.Game.play = pl2
    r = pl_run(HP_N, d, pool, w8)[0]; K.Game.play = pl
    inf = sum(1 for g in G if getattr(g, "pa_inf", 0)) / HP_N
    pc = sum(1 for g in G if getattr(g, "pa_cast", 0) or getattr(g, "pa_inf", 0)) / HP_N
    av = sum(1 for g in G if getattr(g, "hp_av", 0)) / HP_N
    print(f"{pn}\t{lab}\t{100*r['win']/HP_N:.2f}\tpalin cast {100*pc:.1f}% inf {100*inf:.1f}%\tvengeance {100*av:.1f}%", flush=True)
