"""Current Kykar list + 'prepared' creatures (Secrets of Strixhaven / Fallen Remnant Academy), vs the playgroup models.
Prepared: while prepared you may cast a copy of the creature's spell (paying its cost); that unprepares it.
Casting the copy is casting a spell: Kykar, Veyran, magecraft, Storm-Kiln and Bombardment all see it."""
import sys
PP_N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
exec(open("kykar_group2.py", encoding="utf8").read().split(chr(10) + "CUR = load(")[0])

SAN, CON, SPI, DIR, SKY, IDE = ("Sanar, Unfinished Genius", "Emeritus of Conflict", "Spiritcall Enthusiast",
                                "Dirgur Focusmage", "Inspired Skypainter", "Emeritus of Ideation")
PP = {  # creature: (creature mv, spell name, spell mv, spell type, enters prepared)
    SAN: (2, "Wild Idea", 5, "sorc", True),
    CON: (2, "Lightning Bolt", 1, "inst", False),
    SPI: (3, "Scrollboost", 2, "inst", False),
    DIR: (3, "Braingeyser", 2, "sorc", False),     # X added at cast time
    SKY: (2, "Maestro's Gift", 5, "sorc", True),
    IDE: (5, "Ancestral Recall", 1, "inst", True),
}
for cr_, (mv, sp, smv, st, _) in PP.items():
    K.card(cr_, mv, "creature", "prep")
    K.card(sp, smv, st, "prepspell") if sp != "Wild Idea" else K.card(sp, smv, st, "prepspell", "tutor")
    K.PRIO[cr_] = 15; K.VALUE[cr_] = 85
K.PRIO[IDE] = 18

pp_init = K.Game.__init__
def pp_init2(s, *a, **k):
    s.pp = {}; s.pp_casts = 0; s.pp_boost = 0; s.pp_sick = set(); s.pp_used = 0
    pp_init(s, *a, **k)
K.Game.__init__ = pp_init2

def pp_ready(s, n): s.pp[n] = True

pp_enter = K.Game.enter_permanent
def pp_enter2(s, name):
    pp_enter(s, name)
    if name in PP:
        s.pp_sick.add(name)
        if PP[name][4]: pp_ready(s, name)
K.Game.enter_permanent = pp_enter2

pp_cost = K.Game.cost
def pp_cost2(s, name):
    c = pp_cost(s, name)
    if s.bf[DIR] and C[name][1] in K.SPELL and C[name][0] >= 2: c -= 1   # Dirgur: instants/sorceries cost 1 less
    return c
K.Game.cost = pp_cost2

pp_oncast = K.Game.on_cast
def pp_oncast2(s, name, copy=False):
    pp_oncast(s, name, copy)
    if copy: return
    s.pp_casts += 1
    if s.pp_casts == 3 and s.bf[CON]: pp_ready(s, CON)          # third spell each turn
K.Game.on_cast = pp_oncast2

pp_cast = K.Game.cast
def pp_cast2(s, name, sac_ok=False, x=0):
    ok = pp_cast(s, name, sac_ok, x)
    if ok and s.bf[DIR] and C[name][1] in K.SPELL and "prepspell" not in C[name][2] and C[name][0] + 3 * x >= 5:
        pp_ready(s, DIR)                                         # inst/sorc with mana value 5+ from hand
    return ok
K.Game.cast = pp_cast2

pp_tokens = K.Game.tokens
def pp_tokens2(s, n, power, fly):
    pp_tokens(s, n, power, fly)
    if n > 0 and s.bf[SPI]: pp_ready(s, SPI)                     # tokens entered
K.Game.tokens = pp_tokens2

pp_res = K.Game.resolve
def pp_res2(s, name, copy=False):
    pp_res(s, name, copy)
    if name == "Lightning Bolt":
        t = s.target()
        if t: s.hurt(t, 3, "prepared")
    elif name == "Scrollboost": s.pp_boost += 4                  # two creatures +2/+2 this turn
    elif name == "Braingeyser": s.draw(s.pp_x)
    elif name == "Maestro's Gift": s.tokens(1, 3, True)          # hasty token copy, modelled as a 3-power flier
    elif name == "Ancestral Recall": s.draw(3)
K.Game.resolve = pp_res2

def pp_cast_copy(s, cr_):
    """Cast the prepared copy of cr_'s spell if worth it now. The copy never stays in a graveyard."""
    sp = PP[cr_][1]
    s.pp_x = 0
    if sp == "Braingeyser":
        x = min(5, s.avail() - 2)
        if x < 2: return False
        s.pp_x = x
    if sp == "Scrollboost" and s.fly[0] + s.gr[0] < 2: return False
    if sp == "Lightning Bolt" and not s.alive_opps(): return False
    if s.cost(sp) + s.pp_x > s.avail(): return False
    s.hand.append(sp)
    if not pp_cast(s, sp, x=s.pp_x):
        s.hand.remove(sp); return False
    while sp in s.gy: s.gy.remove(sp)
    for b in list(s.bomb_pool):
        if b == sp: s.bomb_pool.remove(b)
    s.pp[cr_] = False; s.pp_used += 1
    return True

pp_main = K.Game.main_phase
def pp_main2(s):
    s.kykar_ready = s.kykar
    for cr_ in PP:                                              # prepared copies first: they are cheap value
        if s.result: return
        if s.bf[cr_] and s.pp.get(cr_): pp_cast_copy(s, cr_)
    pp_main(s)
    for _ in range(4):
        if s.result: return
        did = False
        for cr_ in PP:
            if s.bf[cr_] and s.pp.get(cr_) and pp_cast_copy(s, cr_): did = True
        if not did: break
        pp_main(s)
    if s.bf[SAN] and SAN not in s.pp_sick and s.spells_this_turn: s.treasure(1)   # Sanar: T: Treasure
K.Game.main_phase = pp_main2

pp_combat = K.Game.combat
def pp_combat2(s):
    if s.pp_boost: s.fly[1] += s.pp_boost
    had = s.fly[0]
    try: r = pp_combat(s)
    finally:
        if s.pp_boost: s.fly[1] = max(0.0, s.fly[1] - s.pp_boost); s.pp_boost = 0
    if s.bf[SKY] and had: pp_ready(s, SKY)                       # Spirit tokens connected
    if s.bf[IDE] and IDE not in s.pp_sick and not s.pp.get(IDE) and len(s.gy) >= 10:
        for _ in range(8): s.gy.pop(0)                           # exile eight cards: prepared again
        pp_ready(s, IDE)
    return r
K.Game.combat = pp_combat2

pp_turn = K.Game.our_turn
def pp_turn2(s):
    s.pp_casts = 0; s.pp_sick = set()
    pp_turn(s)
K.Game.our_turn = pp_turn2

# Prepared creatures are removal targets: after Kykar, Veyran, Jin and Mondrak
pp_rem = K.Game.removal
def pp_rem2(s):
    on = [c for c in (SAN, IDE, DIR, CON, SKY, SPI) if s.bf[c]]
    if on and not s.kykar and not s.bf["Veyran, Voice of Duality"] and not s.bf["Jin-Gitaxias, Progress Tyrant"] \
            and not s.bf["Mondrak, Glory Dominus"]:
        if s.answer("removal"): return
        s.bf[on[0]] = 0; s.to_gy(on[0]); s.pp.pop(on[0], None); return
    pp_rem(s)
K.Game.removal = pp_rem2

CUR = load("kykar_current.txt")
CUTS = ["Wear // Tear", "Slip Out the Back", "Tocasia's Welcome", "Mindsplice Apparatus", "Clever Concealment", "Fateful Absence"]
VARS = [("OG (current list)", CUR)]
for cr_ in PP: VARS.append((f"+ {cr_.split(',')[0]} (cut Wear // Tear)", swap(CUR, [cr_], CUTS[:1])))
VARS += [("Top 2: Sanar + Conflict", swap(CUR, [SAN, CON], CUTS[:2])),
         ("Top 3: + Spiritcall", swap(CUR, [SAN, CON, SPI], CUTS[:3])),
         ("All 6 picks", swap(CUR, list(PP), CUTS))]
N = PP_N
print(f"{N} games each. win% random 3 of 6 archetypes / Ur-Dragon+Niv+Tovolar / Sythis+Toph+Silverquill | prepared copies cast per game | median win round", flush=True)
print("cuts in order: " + ", ".join(CUTS), flush=True)
for label, d in VARS:
    assert len(d) == 99, (label, len(d))
    pp_tot = [0]
    pp_play = K.Game.play
    def pp_play2(s, _p=pp_play):
        g = _p(s); pp_tot[0] += s.pp_used; return g
    K.Game.play = pp_play2
    a = K.run(N, deck=d); b = K.run(N, deck=d, pod=KNOWN); c = K.run(N, deck=d, pod=KNOWN2)
    K.Game.play = pp_play
    wt = sorted(a["win_turns"])
    print(f"  {label:36s} {100*a['res']['win']/N:5.1f}  {100*b['res']['win']/N:5.1f}  {100*c['res']['win']/N:5.1f}   "
          f"copies {pp_tot[0]/(3*N):4.2f}   rnd {wt[len(wt)//2] if wt else '-'}", flush=True)
