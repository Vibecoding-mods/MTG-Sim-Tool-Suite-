"""The user's list vs spell-copying creatures and enchantment duplicators, with the stacking pilot on.
Creatures: Elite Arcanist (3U), Rootha, Mercurial Artist (1UR), Dualcaster Mage (1RR), Naru Meha (2WU).
Duplicators: Copy Enchantment (2U), Mirrormade (1UU), Estrid's Invocation (2U), Strionic Resonator (2), Lithoform Engine (4).
Model:
  - several Arcane Bombardments each trigger on the first instant/sorcery and keep their own pile
  - Resonator / Lithoform ({2},T) copy the biggest Bombardment trigger, else Kykar's Spirit trigger
  - Lithoform {3},T also copies an extra turn / finisher; Rootha {2} + bounce copies one, then gets recast
  - enchantment copiers become Bombardment > Anointed Procession (x4 tokens with two) > Impact Tremors > Rhystic Study,
    held in hand until one of those is out (after round 9 they copy whatever is best)
  - Elite Arcanist imprints Big Score > Counterspell > Arcane Denial > Brainstorm > Frantic Search > any instant;
    a counter imprint answers once per round on opponents' turns, a value imprint is cast once per our turn
  - spot removal on a duplicated enchantment only kills one copy
Usage: python kykar_copiers.py N POD   (POD = random | known | known2)"""
import sys, statistics
CO_N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
CO_POD = sys.argv[2] if len(sys.argv) > 2 else "random"
exec(open("kykar_stack.py", encoding="utf8").read().split(chr(10) + "N = SK_N")[0])
SK = True

ARC, ROO, DUAL, NARU = "Elite Arcanist", "Rootha, Mercurial Artist", "Dualcaster Mage", "Naru Meha, Master Wizard"
CENCH, MIRR, ESTR, RESO, LITHO = "Copy Enchantment", "Mirrormade", "Estrid's Invocation", "Strionic Resonator", "Lithoform Engine"
PROC, TREM, RHY = "Anointed Procession", "Impact Tremors", "Rhystic Study"
K.card(ARC, 4, "creature", "arcanist"); K.card(ROO, 3, "creature", "rootha"); K.card(NARU, 4, "creature", "naru")
for e in (CENCH, MIRR, ESTR): K.card(e, 3, "ench", "enchcopy")
K.card(RESO, 2, "art", "reso"); K.card(LITHO, 4, "art", "reso")
for n, p in [(ARC, 24), (ROO, 26), (CENCH, 21), (MIRR, 21), (ESTR, 21), (RESO, 22), (LITHO, 30)]:
    K.PRIO[n] = p; K.VALUE[n] = 100 - p
K.PRIO[NARU] = 30; K.VALUE[NARU] = 70
ECOPY = (CENCH, MIRR, ESTR)
COPIERS = ("Reverberate", "Galvanic Iteration", "Expansion // Explosion", DUAL, NARU)
ARC_PICK = ["Big Score", "Counterspell", "Arcane Denial", "Brainstorm", "Frantic Search"]

co_init = K.Game.__init__
def co_init2(s, *a, **k):
    s.piles = []; s.arc_card = None; s.arc_used = False; s.reso_used = set(); s.bombs_max = 0
    co_init(s, *a, **k)
K.Game.__init__ = co_init2

def co_mult(s):
    return 2 ** s.bf["Mondrak, Glory Dominus"] * 2 ** s.bf[PROC]
K.Game.mult = co_mult

co_tokens = K.Game.tokens
def co_tokens2(s, n, power, fly):
    co_tokens(s, n, power, fly)
    if s.bf[TREM] > 1 and n > 0: s.hurt_all(n * s.mult() * (s.bf[TREM] - 1), "tremors")
K.Game.tokens = co_tokens2

def co_target(s, late=False):
    for t in (BOMB, PROC, TREM, RHY):
        if s.bf[t]: return t
    if late:
        for t in ("Warleader's Call", "Propaganda", "Ghostly Prison", "Kindred Discovery", "Intangible Virtue"):
            if s.bf[t]: return t
    return None

co_wants = K.Game.wants
def co_wants2(s, name):
    if name in ECOPY: return co_target(s, s.round >= 9) is not None
    if name == NARU: return False                              # held with flash to copy a key spell
    if name == ARC: return any(c in s.hand for c in ARC_PICK) or s.round >= 7
    if name in (ROO, RESO, LITHO): return True
    return co_wants(s, name)
K.Game.wants = co_wants2

co_enter = K.Game.enter_permanent
def co_enter2(s, name):
    if name in ECOPY:
        t = co_target(s, True)
        if t:
            s.bf[name] -= 1; s.bf[t] += 1
            co_enter(s, t); return
    co_enter(s, name)
    if name == ARC:
        inst = [c for c in s.hand if C[c][1] == "inst"]
        pick = next((c for c in ARC_PICK if c in inst), None) or (max(inst, key=lambda c: K.VALUE.get(c, 1)) if inst else None)
        if pick: s.hand.remove(pick); s.arc_card = pick
K.Game.enter_permanent = co_enter2

def co_hand_copies(s, n):
    """Every copy we can buy for the key spell n: hand copy spells, Galvanic flashback, Rootha, Lithoform."""
    k = 0
    for cp in COPIERS:
        while cp in s.hand and (cp != "Expansion // Explosion" or C[n][0] <= 4) and s.avail(True) >= s.cost(cp):
            s.pay(s.cost(cp), True); s.hand.remove(cp); s.on_cast(cp)
            if cp in (DUAL, NARU): s.bf[cp] += 1; co_enter(s, cp)
            else: s.to_gy(cp)
            k += 1
    if "Galvanic Iteration" in s.gy and s.avail(True) >= 3:
        s.pay(3, True); s.gy.remove("Galvanic Iteration"); s.on_cast("Galvanic Iteration"); k += 1
    if s.bf[ROO] and s.avail(True) >= 2:
        s.pay(2, True); s.bf[ROO] -= 1; s.hand.append(ROO); k += 1
    if s.bf[LITHO] and LITHO not in s.reso_used and s.avail(True) >= 3:
        s.pay(3, True); s.reso_used.add(LITHO); k += 1
    s.sk_extra += k
    return k
sk_hand_copies = co_hand_copies          # sk_cast looks this name up at call time

def co_trigger(s, pile):
    """One Bombardment trigger: exile a random instant/sorcery into this pile, then cast a copy of each card in it."""
    pool = [g for g in s.gy if C[g][1] in SPELL]
    if pool:
        g = s.r.choice(pool); s.gy.remove(g); pile.append(g)
    cps = [g for g in pile if "copy" in C[g][2]]; rest = [g for g in pile if "copy" not in C[g][2]]
    for g in cps: s.on_cast(g)
    for g in rest:
        if s.result: return
        s.on_cast(g)
        if "crackle" in C[g][2]: s.crackle(0)      # free cast: X = 0
        else: s.resolve(g)
    s.st_cp += len(pile); s.st_tcp += len(pile)
    cands = rest + ([s.sk_trig] if s.sk_trig in C and C[s.sk_trig][1] in SPELL else [])
    best = max(cands, key=sk_rank, default=None)
    if not best or sk_rank(best) == 0: return
    for _ in range(len(cps) + (co_hand_copies(s, best) if sk_rank(best) == 4 else 0)):
        if s.result: return
        sk_copy_once(s, best)

def co_bomb(s):
    while len(s.piles) < s.bf[BOMB]: s.piles.append([])
    while len(s.piles) > s.bf[BOMB]: s.piles.remove(min(s.piles, key=len))
    if not s.piles: return
    s.bomb_pool = s.piles[0]
    s.bombs_max = max(s.bombs_max, len(s.piles))
    for pile in list(s.piles):
        if s.result: return
        co_trigger(s, pile)
    for r in (RESO, LITHO):                                     # copy the biggest trigger once more
        if s.result: return
        if s.bf[r] and r not in s.reso_used and s.avail(True) >= 2:
            s.pay(2, True); s.reso_used.add(r)
            co_trigger(s, max(s.piles, key=len))
K.Game.bombardment = co_bomb

co_main = K.Game.main_phase
def co_main2(s):
    co_main(s)
    if s.result: return
    if s.bf[ARC] and s.arc_card and not s.arc_used and "counter" not in C[s.arc_card][2] \
            and s.avail() >= C[s.arc_card][0] + (2 if s.round >= 4 else 0):
        s.pay(C[s.arc_card][0]); s.arc_used = True
        s.on_cast(s.arc_card); s.resolve(s.arc_card); s.st_cp += 1; s.st_tcp += 1
    for r in (RESO, LITHO):                                     # no Bombardment trigger to copy: copy Kykar's
        if s.bf[r] and r not in s.reso_used and s.kykar and s.spells_this_turn and s.avail(True) >= 2:
            s.pay(2, True); s.reso_used.add(r); s.tokens(1, 1, True)
K.Game.main_phase = co_main2

co_turn = K.Game.our_turn
def co_turn2(s):
    s.arc_used = False; s.reso_used = set()
    co_turn(s)
K.Game.our_turn = co_turn2

co_answer = K.Game.answer
def co_answer2(s, kind, spell=True):
    if s.bf[ARC] and s.arc_card and "counter" in C[s.arc_card][2] and not s.arc_used and s.open_mana >= C[s.arc_card][0]:
        s.open_mana -= C[s.arc_card][0]; s.arc_used = True
        return s.arc_card
    return co_answer(s, kind, spell)
K.Game.answer = co_answer2

ENCH_NAMES = [n for n in C if C[n][1] == "ench"]
co_opp = K.Game.opp_turn
def co_opp2(s, o):
    before = {n: s.bf[n] for n in ENCH_NAMES if s.bf[n]}
    co_opp(s, o)
    gone = [n for n in before if not s.bf[n]]
    if len(gone) == 1 and before[gone[0]] > 1:                 # spot removal kills one copy, not all
        s.bf[gone[0]] = before[gone[0]] - 1
K.Game.opp_turn = co_opp2

DECK0 = DECK
SINGLES = [ARC, ROO, DUAL, NARU, CENCH, MIRR, ESTR, RESO, LITHO]
CUTS = ["Mindsplice Apparatus", "Reflect Damage", "Fateful Absence", "Esper Sentinel", "Expressive Iteration",
        "Solve the Equation", "Brainstorm", "Frantic Search", "Firebrand Archer"]
VARS = [("your list", DECK0)] + [(f"+ {n.split(',')[0]}", swap(DECK0, [n], CUTS[:1])) for n in SINGLES]
VARS += [("+ all 4 creatures", swap(DECK0, SINGLES[:4], CUTS[:4])),
         ("+ all 5 duplicators", swap(DECK0, SINGLES[4:], CUTS[:5])),
         ("+ Arcanist, Dualcaster, Resonator, Copy Ench", swap(DECK0, [ARC, DUAL, RESO, CENCH], CUTS[:4])),
         ("+ all 9", swap(DECK0, SINGLES, CUTS))]
POD = {"random": None, "known": KNOWN, "known2": KNOWN2}[CO_POD]
N = CO_N
print(f"pod {CO_POD}, {N} games/row | win% | idle% (turns 1-12, no spell or creature) | extra turns/game | copies/game | "
      "best turn 90th/max | longest chain max | games with 2+ Bombardments", flush=True)
for label, d in VARS:
    assert len(d) == 99, (label, len(d))
    G = []
    co_play = K.Game.play
    def co_play2(s, _p=co_play):
        g = _p(s); G.append(g); return g
    K.Game.play = co_play2
    f0 = dict(F)
    r = K.run(N, deck=d, pod=POD)
    K.Game.play = co_play
    idle = 100 * (F["idle"] - f0["idle"]) / max(1, F["turns"] - f0["turns"])
    xt = [g.xturns for g in G]; cp = [g.st_cp for g in G]; best = sorted(g.st_best for g in G)
    print(f"  {label:46s} {100*r['res']['win']/N:5.1f}  idle {idle:4.1f}  xt {statistics.mean(xt):.2f}  "
          f"copies {statistics.mean(cp):5.2f}  best {best[int(.9*N)]}/{best[-1]}  chain {max(g.st_maxchain for g in G)}  "
          f"2+bomb {100*sum(g.bombs_max >= 2 for g in G)/N:.1f}%", flush=True)
