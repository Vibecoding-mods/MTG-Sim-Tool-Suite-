"""Smarter copy pilot vs the old one, on the user's list (Auramancy in, Clever Concealment out).
Old pilot: when casting an extra turn / finisher, use at most ONE copy spell from hand; copy spells in
Bombardment's pile do nothing.
New pilot (SK = True):
  - stacks every affordable copy spell from hand on the key spell (Reverberate, Galvanic Iteration, Expansion, Dualcaster),
  - flashes Galvanic Iteration back from the graveyard ({1}{U}{R}, then it is exiled),
  - Bombardment's pile: Galvanic/Reverberate/Expansion copies there copy the best spell in the pile or the spell
    that triggered Bombardment (extra turn > Crackle > Big Score > draw), and hand copy spells join in on an extra turn.
Each copy spell adds one copy (Galvanic copying Reverberate, or Reverberate copying Galvanic, also nets +1).
Alchemist's Gambit costs 7 in this sim = always cleaved, so its copies never lose the game."""
import sys, statistics
SK_N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
exec(open("kykar_stats.py", encoding="utf8").read().split(chr(10) + "for label, pod in")[0])
SPELL = K.SPELL
KEY = {"xturn", "crackle", "bigscore", "brass", "fof", "capstone", "burndown", "iter", "ritual"}      # + Improvisation Capstone, Burn Down the House, Expressive Iteration, Seething Song (any instant/sorcery worth copying)
COPIERS = ("Reverberate", "Galvanic Iteration", "Expansion // Explosion", "Dualcaster Mage")
SK = False

def sk_rank(n):
    t = C[n][2]
    return 4 if "xturn" in t else 3 if "crackle" in t else 2 if t & {"bigscore", "brass", "capstone", "burndown"} else 1 if t & {"fof", "iter", "ritual"} else 0

def sk_copy_once(s, n):
    s.on_cast(n, copy=True)
    if "crackle" in C[n][2]: s.crackle(getattr(s, "sk_x", 0) if n == s.sk_trig else 0)    # a copy of the cast Crackle keeps its X; a free cast from a pile has X = 0
    else: s.resolve(n, copy=True)

def sk_hand_copies(s, n):
    """Pay for every copy spell we can from hand + Galvanic flashback; return how many copies that buys."""
    k = 0
    for cp in COPIERS:
        while cp in s.hand and (cp != "Expansion // Explosion" or C[n][0] <= 4) and s.avail(True) >= s.cost(cp):
            s.pay(s.cost(cp), True); s.hand.remove(cp); s.on_cast(cp)
            if cp == "Dualcaster Mage": s.bf[cp] += 1
            else: s.to_gy(cp)
            k += 1
    if "Galvanic Iteration" in s.gy and s.avail(True) >= 3:
        s.pay(3, True); s.gy.remove("Galvanic Iteration"); s.on_cast("Galvanic Iteration"); k += 1   # flashback, exiled
    s.sk_extra += k
    return k

sk_cast_old = K.Game.cast
def sk_cast(s, name, sac_ok=False, x=0):
    s.sk_trig = name; s.sk_x = x
    ok = sk_cast_old(s, name, sac_ok, x)
    if not SK or not ok or s.countered or C[name][1] not in SPELL or not (C[name][2] & KEY): return ok
    for _ in range(sk_hand_copies(s, name)):        # the old pilot already used up to one; these are the rest
        if s.result: break
        if "crackle" in C[name][2]: s.on_cast(name, copy=True); s.crackle(x)
        else: sk_copy_once(s, name)
    return ok
K.Game.cast = sk_cast

sk_bomb_old = K.Game.bombardment          # stats wrapper around the original
def sk_bomb(s):
    if not SK: return sk_bomb_old(s)
    pool = [g for g in s.gy if C[g][1] in SPELL]
    if pool:
        g = s.r.choice(pool); s.gy.remove(g); s.bomb_pool.append(g)
    cps = [g for g in s.bomb_pool if "copy" in C[g][2]]
    rest = [g for g in s.bomb_pool if "copy" not in C[g][2]]
    for g in cps: s.on_cast(g)                        # cast free: Kykar etc. see them
    for g in rest:
        if s.result: return
        s.on_cast(g)
        if "crackle" in C[g][2]: s.crackle(0)      # free cast: X = 0
        else: s.resolve(g)
    s.st_cp += len(s.bomb_pool); s.st_tcp += len(s.bomb_pool)
    cands = rest + ([s.sk_trig] if s.sk_trig in C and C[s.sk_trig][1] in SPELL else [])
    best = max(cands, key=sk_rank, default=None)
    if not best or sk_rank(best) == 0: return
    n = len(cps) + (sk_hand_copies(s, best) if sk_rank(best) == 4 else 0)
    for _ in range(n):
        if s.result: return
        sk_copy_once(s, best)
K.Game.bombardment = sk_bomb

sk_init = K.Game.__init__
def sk_init2(s, *a, **k):
    s.sk_extra = 0; s.sk_trig = None
    sk_init(s, *a, **k)
K.Game.__init__ = sk_init2

N = SK_N
print(f"{N} games per row. win% | extra turns/game (games with 1+) | copies/game | most copies in one turn: 90th pct / max | "
      "longest extra-turn chain: 90th pct / max | extra copy spells stacked/game", flush=True)
for label, pod in [("random pods", None), ("Ur-Dragon + Niv + Tovolar", KNOWN), ("Sythis + Toph + Silverquill", KNOWN2)]:
    print(f"\n{label}")
    for sk in (False, True):
        SK = sk
        G = []
        sk_play = K.Game.play
        def sk_play2(s, _p=sk_play):
            g = _p(s); G.append(g); return g
        K.Game.play = sk_play2
        r = K.run(N, deck=DECK, pod=pod)
        K.Game.play = sk_play
        xt = [g.xturns for g in G]; cp = [g.st_cp for g in G]
        best = sorted(g.st_best for g in G); ch = sorted(g.st_maxchain for g in G)
        bg = [g for g in G if g.st_bomb_turns]; bb = sorted(g.st_bbest for g in bg)
        print(f"  {'stacking pilot' if sk else 'old pilot':15s} win {100*r['res']['win']/N:5.1f}  "
              f"xt {statistics.mean(xt):.2f} ({100*sum(v>0 for v in xt)/N:.0f}%)  copies {statistics.mean(cp):.2f}  "
              f"best turn {best[int(.9*N)]}/{best[-1]}  chain {ch[int(.9*N)]}/{ch[-1]}  "
              f"stacked {statistics.mean(g.sk_extra for g in G):.2f}  | Bombardment games {100*len(bg)/N:.0f}%: "
              f"best turn 90th {bb[int(.9*len(bb))] if bb else '-'} max {bb[-1] if bb else '-'}", flush=True)
