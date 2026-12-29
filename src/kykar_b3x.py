"""The user's DeckCheck 'Considering' five vs the current list (no Adeline), mixed pool:
Hullbreaker Horror, Mausoleum Wanderer, Hit the Mother Lode, Ruby Medallion, Sapphire Medallion.
Hullbreaker combo counted: Kykar + Hullbreaker + two of (Sensei's Top, Skullclamp, Sol Ring) on the battlefield or in hand
+ Impact Tremors or Warleader's Call out, with 1 mana spare = we win on the spot (bounce-recast loop, a Spirit per cast).
Usage: python kykar_b3x.py N part nparts"""
import sys
N, PART, NP = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
sys.argv = ["x", str(N), "0", "1"]
exec(open("kykar_b3w.py", encoding="utf8").read().rsplit("def sw2(d, pairs):", 1)[0])
exec(open("kykar_b3s.py", encoding="utf8").read().split("def sw2(d, pairs):")[0].split("exec(src)", 1)[1].split('print(', 1)[0]
     if False else "")
# Mausoleum Wanderer (from kykar_b3s): on their turn it is a 1/1, so they pay 1 about 70% of the time
MW = "Mausoleum Wanderer"
K.card(MW, 1, "creature", "wanderer"); K.PRIO[MW] = 30; K.VALUE[MW] = 70
x_an = K.Game.answer
def x_answer(s, kind, spell=True):
    c = x_an(s, kind, spell)
    if c: return c
    if spell and s.bf[MW] and kind in ("wipe", "combo"):
        s.bf[MW] -= 1; s.to_gy(MW)
        if s.r.random() < .3: return MW
    return None
K.Game.answer = x_answer

LOOP = ("Sensei's Divining Top", "Skullclamp", "Sol Ring")
COMBO = [True]
x_mp = K.Game.main_phase
def x_main(s):
    x_mp(s)
    if s.result or not COMBO[0]: return
    if s.kykar and s.bf[HB] and (s.bf["Impact Tremors"] or s.bf["Warleader's Call"]) and s.avail(True) >= 1:
        have = sum(1 for c in LOOP if s.bf[c] or c in s.hand)
        if have >= 2:
            s.hb_combo = 1
            for o in s.alive_opps(): s.hurt(o, 999, "hullbreaker loop")
K.Game.main_phase = x_main

def sw2(d, pairs):
    d = d[:]
    for cut, add in pairs: d.remove(cut); d.append(add)
    return d
AV_, RE_ = "Akroma's Vengeance", "Remove Enchantments"
V = [("Your list", NOW, True)]
for add in (HB, MW, LODE, RUBY, SAPH):
    V.append((f"{add} for Vengeance", sw2(NOW, [(AV_, add)]), True))
V.append(("Hullbreaker for Vengeance, NO combo", sw2(NOW, [(AV_, HB)]), False))
V += [("Hullbreaker + Sapphire (Vengeance, Rem. Ench.)", sw2(NOW, [(AV_, HB), (RE_, SAPH)]), True),
      ("Sapphire + Ruby (Vengeance, Rem. Ench.)", sw2(NOW, [(AV_, SAPH), (RE_, RUBY)]), True),
      ("Hullbreaker + Lode (Vengeance, Rem. Ench.)", sw2(NOW, [(AV_, HB), (RE_, LODE)]), True)]
V = [v for i, v in enumerate(V) if i % NP == PART]
K.ARCH.clear(); K.ARCH.update({**LOGGED, **PRECONS})
for label, d, combo in V:
    COMBO[0] = combo
    G = []; pl = K.Game.play
    def pl2(s, _p=pl):
        g = _p(s); G.append(g); return g
    K.Game.play = pl2
    r = K.run(N, deck=d); K.Game.play = pl
    f = lambda k: sum(getattr(g, k, 0) for g in G) / N
    print(f"{label}\t{100*r['res']['win']/N:.2f}\tcombo wins {100*f('hb_combo'):.1f}%  saved mana {f('w_saved'):.1f}", flush=True)
