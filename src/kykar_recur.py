"""White recursion on the current list (Throne + Adaptation), politics ON, TTS pool (weighted) and top-100 precons.
Brought Back (WW instant): after an opponent's turn kills our permanents, return the best two that died this turn
  (held up like a counter; cast on their turn, so Kykar/Bombardment/Guttersnipe trigger if they survived).
Unearth (W sorcery): at the start of our main phase, return a creature of MV <= 3 from the graveyard (Prodigy, Mentor,
  Iconoclast, Guttersnipe, Spellseeker, Snapcaster); no target and late game: cycle it for 2.
Usage: python kykar_recur.py N part nparts"""
import sys
N_RC, RC_PART, RC_NP = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
rc_src = open("kykar_politics.py", encoding="utf8").read().split("PL_RUNS = []", 1)[0]
rc_src = rc_src.replace("N_PL, PL_PART, PL_NP = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])\n", "")
N_PL = N_RC; sys.argv = ["x", str(N_RC), "0", "1"]
exec(rc_src)
PL_POL[0] = True
RC_BB, RC_UN = "Brought Back", "Unearth"
K.card(RC_BB, 2, "inst", "protect"); K.card(RC_UN, 1, "sorc", "protect")
for rc_n in (RC_BB, RC_UN): K.PRIO[rc_n] = 20; K.VALUE[rc_n] = 70
RC_BEST = ["Jin-Gitaxias, Progress Tyrant", "Hullbreaker Horror", THR, "Harmonic Prodigy", "Arcane Bombardment",
           "Monastery Mentor", "Third Path Iconoclast", "Impact Tremors", "Warleader's Call", "Anointed Procession",
           "Jeskai Ascendancy", "Stormchaser's Talent", "Rhystic Study", "Guttersnipe", "Storm-Kiln Artist", ADA,
           "Greater Auramancy", "Propaganda", "Ghostly Prison", "Mystic Remora", "Mindsplice Apparatus", "Skullclamp",
           "Sensei's Divining Top", "Spellseeker", "Snapcaster Mage"]
RC_UNT = ["Harmonic Prodigy", "Monastery Mentor", "Third Path Iconoclast", "Guttersnipe", "Spellseeker", "Snapcaster Mage"]

rc_ot = K.Game.opp_turn
def rc_opp(s, o):
    before = {n: s.bf[n] for n in RC_BEST if s.bf[n]}
    rc_ot(s, o)
    if s.result or RC_BB not in s.hand or s.open_mana < 2: return
    died = [n for n in RC_BEST if n in before and s.bf[n] < before[n] and n in s.gy]
    if not died: return
    s.open_mana -= 2; s.hand.remove(RC_BB); s.on_cast(RC_BB); s.to_gy(RC_BB)
    for n in died[:2]:
        s.gy.remove(n); s.bf[n] += 1; s.enter_permanent(n)
    s.rc_bb = getattr(s, "rc_bb", 0) + len(died[:2])
K.Game.opp_turn = rc_opp

rc_mp = K.Game.main_phase
def rc_main(s):
    if RC_UN in s.hand and not s.result:
        t = next((n for n in RC_UNT if n in s.gy), None)
        if t and s.pay(1):
            s.hand.remove(RC_UN); s.on_cast(RC_UN); s.to_gy(RC_UN)
            s.gy.remove(t); s.bf[t] += 1; s.enter_permanent(t); s.rc_un = getattr(s, "rc_un", 0) + 1
        elif not t and s.turn >= 7 and s.avail() >= 4 and s.pay(2):
            s.hand.remove(RC_UN); s.to_gy(RC_UN); s.draw()
    return rc_mp(s)
K.Game.main_phase = rc_main

def rc_sw(d, cuts, adds):
    d = d[:]
    for c in cuts: d.remove(c)
    return d + adds
CS, BST = "Counterspell", "Blue Sun's Twilight"
RC_V = [("Current list", PL_NEWL),
        ("Brought Back for Counterspell", rc_sw(PL_NEWL, [CS], [RC_BB])),
        ("Unearth for Counterspell", rc_sw(PL_NEWL, [CS], [RC_UN])),
        ("Both for Counterspell + Blue Sun's Twilight", rc_sw(PL_NEWL, [CS, BST], [RC_BB, RC_UN]))]
RC_JOBS = [(p, v) for p in (("TTS decks", PL_TTS, PL_TTSW), ("Top 100 precons", PL_T100, None)) for v in RC_V]
for rc_i, ((rc_pn, rc_pool, rc_w), (rc_l, rc_d)) in enumerate(RC_JOBS):
    if rc_i % RC_NP != RC_PART: continue
    assert len(rc_d) == len(PL_NEWL)
    RC_G = []; rc_pl = K.Game.play
    def rc_pl2(s, _p=rc_pl):
        g = _p(s); RC_G.append(g); return g
    K.Game.play = rc_pl2
    rc_res = pl_run(N_RC, rc_d, rc_pool, rc_w)[0]; K.Game.play = rc_pl
    bb = sum(getattr(g, "rc_bb", 0) for g in RC_G) / N_RC; un = sum(getattr(g, "rc_un", 0) for g in RC_G) / N_RC
    print(f"{rc_pn}\t{rc_l}\t{100*rc_res['win']/N_RC:.2f}\tBrought Back returned {bb:.2f}/game\tUnearth returned {un:.2f}/game", flush=True)
