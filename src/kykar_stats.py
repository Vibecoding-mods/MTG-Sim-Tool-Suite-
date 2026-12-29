"""The user's list (newest + Greater Auramancy, Clever Concealment cut): extra turns and spell copies per game,
and the biggest single turn, overall and on turns with Arcane Bombardment in play."""
import sys, statistics
ST_N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
exec(open("kykar_aura.py", encoding="utf8").read().split(chr(10) + "BASE = load(")[0])
DECK = swap(load("kykar_prepared_sim.txt"), [GA], ["Clever Concealment"])
BOMB = "Arcane Bombardment"

st_init = K.Game.__init__
def st_init2(s, *a, **k):
    s.st_cp = 0; s.st_tcp = 0; s.st_best = 0; s.st_bbest = 0; s.st_bomb_turns = 0
    s.st_lastx = 0; s.st_chain = 0; s.st_maxchain = 0; s.st_bchain = 0; s.st_pp_seen = 0
    st_init(s, *a, **k)
K.Game.__init__ = st_init2

st_oncast = K.Game.on_cast
def st_oncast2(s, name, copy=False):
    if copy: s.st_cp += 1; s.st_tcp += 1          # Jin, Thousand-Year Storm, Reverberate, Dualcaster, Expansion
    st_oncast(s, name, copy)
K.Game.on_cast = st_oncast2

st_bomb = K.Game.bombardment
def st_bomb2(s):
    st_bomb(s)
    s.st_cp += len(s.bomb_pool); s.st_tcp += len(s.bomb_pool)   # every exiled card is copied and cast
K.Game.bombardment = st_bomb2

def st_close(s):
    pp_new = s.pp_used - s.st_pp_seen; s.st_pp_seen = s.pp_used     # prepared copies cast this turn
    s.st_cp += pp_new; s.st_tcp += pp_new
    s.st_best = max(s.st_best, s.st_tcp)
    if s.st_bombturn: s.st_bbest = max(s.st_bbest, s.st_tcp)

st_turn = K.Game.our_turn
def st_turn2(s):
    extra = s.xturns > s.st_lastx; s.st_lastx = s.xturns
    s.st_chain = s.st_chain + 1 if extra else 0
    s.st_maxchain = max(s.st_maxchain, s.st_chain)
    s.st_tcp = 0
    s.st_bombturn = bool(s.bf[BOMB])
    st_turn(s)
    s.st_bombturn = s.st_bombturn or bool(s.bf[BOMB])
    if s.st_bombturn:
        s.st_bomb_turns += 1; s.st_bchain = max(s.st_bchain, s.st_chain)
    st_close(s)
K.Game.our_turn = st_turn2

for label, pod in [("random pods", None), ("Ur-Dragon + Niv + Tovolar", KNOWN), ("Sythis + Toph + Silverquill", KNOWN2)]:
    G = []
    st_play = K.Game.play
    def st_play2(s, _p=st_play):
        g = _p(s); G.append(g); return g
    K.Game.play = st_play2
    r = K.run(ST_N, deck=DECK, pod=pod)
    K.Game.play = st_play
    xt = [g.xturns for g in G]; cp = [g.st_cp for g in G]
    bg = [g for g in G if g.st_bomb_turns]
    best = sorted(g.st_best for g in G); bbest = sorted(g.st_bbest for g in bg)
    ch = sorted(g.st_maxchain for g in G)
    print(f"\n{label}, {ST_N} games, win {100*r['res']['win']/ST_N:.1f}%")
    print(f"  extra turns per game: mean {statistics.mean(xt):.2f}, games with 1+: {100*sum(x>0 for x in xt)/ST_N:.0f}%, "
          f"max in one game {max(xt)}")
    print(f"  longest extra-turn chain in a row: median {ch[len(ch)//2]}, 90th pct {ch[int(.9*len(ch))]}, max {ch[-1]}")
    print(f"  spell copies per game: mean {statistics.mean(cp):.1f}, median {sorted(cp)[ST_N//2]}")
    print(f"  most copies in one turn (per game): median {best[ST_N//2]}, 90th pct {best[int(.9*ST_N)]}, max {best[-1]}")
    if bg:
        bc = sorted(g.st_bchain for g in bg)
        print(f"  Bombardment in play in {100*len(bg)/ST_N:.0f}% of games; best Bombardment turn: median {bbest[len(bg)//2]} copies, "
              f"90th pct {bbest[int(.9*len(bg))]}, max {bbest[-1]}; extra turns in a row with it out: "
              f"median {bc[len(bc)//2]}, max {bc[-1]}", flush=True)
