"""Hullbreaker Horror as a plain expensive card, NO infinite loop counted (user's theory: it wins as a 7-drop, not as a combo).
Model (from kykar_b3u.py, names prefixed hz_): 7/8 ground body; each spell we cast with it out bounces a permanent off the biggest opposing
board (-10%, up to 4 a turn); on their turn a cheap instant from hand bounces their wipe / removal / combo spell (can't be countered).
Variants: final list (Horror in), Horror -> Basic. Prints win % and, per Horror-in-deck run, how often Horror was cast and the win rate then.
Usage: python kykar_hz.py N part nparts"""
import sys, os
from collections import Counter
ARGS3 = sys.argv[:]
sys.argv = ["x", ARGS3[1], "0", "1", "none"]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "kykar_new.py"), encoding="utf8").read())
HZ = "Hullbreaker Horror"
HZ_CHEAP = ("Opt", "Consider", "Brainstorm", "Swords to Plowshares", "Path to Exile", "Frantic Search",
            "Arcane Denial", "Counterspell", "Render Silent", "Clever Concealment", "Sink into Stupor")
HZ_STAT = Counter()

def hz_bounce_spell(s):
    if not s.bf[HZ]: return False
    for c in sorted((c for c in s.hand if c in HZ_CHEAP), key=lambda c: s.cost(c)):
        if s.cost(c) <= s.open_mana:
            s.open_mana -= s.cost(c); s.hand.remove(c); s.to_gy(c)
            if "cantrip" in K.C[c][2]: s.draw(1)
            HZ_STAT["bounced their spell"] += 1
            return True
    return False

hz_wp = K.Game.wipe
def hz_wipe(s):
    if hz_bounce_spell(s): s.wipes += 1; s.wipes_saved += 1; return "countered"
    return hz_wp(s)
K.Game.wipe = hz_wipe
hz_an = K.Game.answer
def hz_answer(s, kind, spell=True):
    if kind in ("removal", "combo") and hz_bounce_spell(s): return HZ
    return hz_an(s, kind, spell)
K.Game.answer = hz_answer

hz_ep = K.Game.enter_permanent
def hz_enter(s, name):
    hz_ep(s, name)
    if name == HZ: s.gr[0] += 1; s.gr[1] += 7; s.hz_in = True; HZ_STAT["horror cast"] += 1
K.Game.enter_permanent = hz_enter

hz_oc = K.Game.on_cast
def hz_on_cast(s, name, copy=False):
    hz_oc(s, name, copy)
    if s.result or copy or not s.bf[HZ]: return
    # FG fix (Hullbreaker): Arcane Adaptation makes the Kraken Horror a Wizard, so Harmonic Prodigy / Roaming Throne add one more cast trigger (= one more bounce) each.
    n = 1 + ((min(1, s.bf["Harmonic Prodigy"]) + min(1, s.bf["Roaming Throne"])) if (s.bf["Arcane Adaptation"] and "hz" not in os.environ.get("FG_OFF", "").split(",")) else 0)
    for _ in range(n):
        t = s.hz_t if getattr(s, "hz_t", (0, 0))[0] == s.turn else (s.turn, 0)
        if t[1] >= 4: s.hz_t = t; return
        s.hz_t = (s.turn, t[1] + 1)
        al = s.alive_opps()
        if al: max(al, key=lambda o: o.P).P *= .9
K.Game.on_cast = hz_on_cast

HZ_G = []
hz_pl = K.Game.play
def hz_play(s):
    g = hz_pl(s)
    HZ_G.append((bool(getattr(s, "hz_in", False)), s.result)); return g
K.Game.play = hz_play

HZ_V = [("final list (Horror, no loop)", FINAL), ("Horror -> Basic", swap(FINAL, [HZ], ["Basic"]))]
if __name__ == "__main__":
    N, P, NP = int(ARGS3[1]), int(ARGS3[2]), int(ARGS3[3])
    JJ2 = [(p, v) for v in HZ_V for p in (("TTS", PL_TTS, PL_TTSW), ("Top100", PL_T100, None))]
    for i, ((pn, pool, w8), (lab, d)) in enumerate(JJ2):
        if i % NP != P: continue
        HZ_G.clear(); HZ_STAT.clear()
        r = pl_run(N, d, pool, w8)[0]
        inn = [x for x in HZ_G if x[0]]; out = [x for x in HZ_G if not x[0]]
        w = lambda L: 100 * sum(1 for x in L if x[1] == "win") / max(1, len(L))
        print(f"{pn}\t{lab}\t{100*r['win']/N:.2f}\tgames={len(HZ_G)}\thorror_cast={len(inn)}\twin_when_cast={w(inn):.1f}\twin_not_cast={w(out):.1f}\tbounced={HZ_STAT['bounced their spell']}", flush=True)
