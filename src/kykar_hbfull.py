"""Hullbreaker loop, full version, on the user's current list (Hullbreaker, Sapphire, Thought Vessel in), mixed pool.
Kykar + Hullbreaker on the battlefield + 1 mana + any two loop pieces (battlefield or hand) =
  win if Impact Tremors / Warleader's Call is out (infinite damage), or
  win if the loop is infinite mana (Sol Ring is a piece, or Harmonic Prodigy / Anointed Procession out) and
    Crackle with Power in hand, or Reiterate + Time Warp in hand, or Skullclamp is a piece (draw the deck, find a finisher).
Mode 'old' = the b3x check (Top/Clamp/Sol Ring + Tremors/Warleader's only).
Usage: python kykar_hbfull.py N part nparts"""
import sys
N, HBF_PART, HBF_NP = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
src = open("kykar_b3x.py", encoding="utf8").read().rsplit("def sw2(d, pairs):", 1)[0]
src = src.replace("N, PART, NP = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])\n", "")
sys.argv = ["x", str(N), "0", "1"]
exec(src)
K.ARCH.clear(); K.ARCH.update({**LOGGED, **PRECONS})
HBF_PIECES = ("Sol Ring", "Sensei's Divining Top", "Skullclamp", "Arcane Signet", "Izzet Signet",
              "Talisman of Creativity", "Talisman of Progress", "Thought Vessel")
HBF_MODE = ["full"]
COMBO[0] = False      # switch off the b3x check; ours replaces it
hbf_mp = K.Game.main_phase
def hbf_main(s):
    hbf_mp(s)
    if s.result or HBF_MODE[0] == "none": return
    if not (s.kykar and s.bf[HB] and s.avail(True) >= 1): return
    dmg = s.bf["Impact Tremors"] or s.bf["Warleader's Call"]
    if HBF_MODE[0] == "old":
        have = [c for c in ("Sensei's Divining Top", "Skullclamp", "Sol Ring") if s.bf[c] or c in s.hand]
        win = dmg and len(have) >= 2; how = "damage"
    else:
        have = [c for c in HBF_PIECES if (s.bf[c] or c in s.hand)]
        if len(have) < 2: return
        inf = "Sol Ring" in have or s.bf["Harmonic Prodigy"] or s.bf["Anointed Procession"]
        how = None
        if dmg: how = "damage"
        elif inf and "Crackle with Power" in s.hand: how = "crackle"
        elif inf and "Reiterate" in s.hand and "Time Warp" in s.hand: how = "turns"
        elif inf and "Skullclamp" in have: how = "clamp"
        win = how is not None
    if win:
        s.hb_combo = 1; s.hb_how = how; s.hb_round = s.round
        for o in s.alive_opps(): s.hurt(o, 999, "hullbreaker loop")
K.Game.main_phase = hbf_main
def hbf_swap(d, cut, add):
    d = d[:]; d.remove(cut); d.append(add); return d
V = [("Your list, no Hullbreaker loop", NOW, "none"),
     ("Your list, old check (Sol Ring/Top/Clamp + Tremors)", NOW, "old"),
     ("Your list, full loop (any 2 of 8 pieces, all payoffs)", NOW, "full"),
     ("Akroma's Vengeance back for Hullbreaker", hbf_swap(NOW, HB, "Akroma's Vengeance"), "full")]
for i, (label, d, mode) in enumerate(V):
    if i % HBF_NP != HBF_PART: continue
    HBF_MODE[0] = mode
    G = []; pl = K.Game.play
    def pl2(s, _p=pl):
        g = _p(s); G.append(g); return g
    K.Game.play = pl2
    r = K.run(N, deck=d); K.Game.play = pl
    cw = [g for g in G if getattr(g, "hb_combo", 0)]
    hows = {h: sum(1 for g in cw if g.hb_how == h) for h in ("damage", "crackle", "turns", "clamp")}
    rnd = sum(g.hb_round for g in cw) / max(1, len(cw))
    t6 = sum(1 for g in cw if g.hb_round <= 6)
    print(f"{label}\t{100*r['res']['win']/N:.2f}\tloop wins {100*len(cw)/N:.1f}% (by turn 6: {100*t6/N:.1f}%), avg turn {rnd:.1f}, {hows}", flush=True)
