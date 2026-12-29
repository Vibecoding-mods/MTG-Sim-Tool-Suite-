"""Second Wizard batch: the top ten of ALL W/U/R Wizards on Scryfall (860 cards; 274 touch noncreature spells / tokens / copies / cost / graveyard).
Chain = kykar_wizsim.py (which chains kykar_sokka.py). Oracle text read from Scryfall 2026-12-27. Bodies are not modelled except tokens.
 Hermes, Overseer of Elpis {3}{U}: noncreature spell -> 1/1 flying Bird, T times (scry not modelled).
 Archmage of Runes {3}{U}{U}: instants/sorceries cost {1} less; draw a card per instant/sorcery cast, T times.
 Tellah, Great Sage {3}{U}{R}: noncreature spell -> 1/1 Hero token (ground), T times; if the spell had MV 4+, draw 2 (the 8+ sacrifice is ignored).
 Murmuring Mystic {3}{U} and Talrand {2}{U}{U}: already in the chain (Mystic gets Prodigy's extra; Talrand gets the extra added here).
 Deekah, Fractal Theorist {4}{U}: instant/sorcery -> ground Fractal token with power = that spell's MV, T times.
 Tomik, Izzet Sparkmage {1}{R}: every noncombat damage to an opponent is +1 (each ping instance).
 Jori En, Ruin Diver {1}{U}{R}: the second spell each turn draws a card (k times, k = 1 + Prodigy + Throne).
 Gandalf the Grey {3}{U}{R}: instant/sorcery -> modes not yet chosen this turn: 3 damage to each opponent, then a copy of the spell.
 Poppet Stitcher {2}{U}: instant/sorcery -> 2/2 decayed Zombie (modelled as a 1-power ground token because decayed tokens die after attacking).
Usage: python kykar_wizsim2.py N part nparts slots.txt"""
import sys, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
ARGS2 = sys.argv[:]
src2 = open("kykar_wizsim.py", encoding="utf8").read().split("MODE = ARGS[4]", 1)[0]
sys.argv = ["x", ARGS2[1], ARGS2[2], ARGS2[3], "weak"]
exec(src2)

W2 = {"Hermes, Overseer of Elpis": (4, "hermes", 15), "Archmage of Runes": (5, "runes", 14), "Tellah, Great Sage": (5, "tellah", 17),
      "Deekah, Fractal Theorist": (5, "deekah", 19), "Tomik, Izzet Sparkmage": (2, "tomik", 16), "Jori En, Ruin Diver": (3, "jori", 16),
      "Gandalf the Grey": (5, "gandalf", 18), "Poppet Stitcher // Poppet Factory": (3, "poppet", 18)}
for n, (mv, tg, p) in W2.items():
    K.card(n, mv, "creature", tg); K.PRIO[n] = p; K.VALUE[n] = 100 - p
W2_NAMES = list(W2) + ["Murmuring Mystic", "Talrand, Sky Summoner"]
if os.environ.get("W2LIST"): W2_NAMES = os.environ["W2LIST"].split("|")
WZ_BODIES += list(W2) + ["Murmuring Mystic", "Talrand, Sky Summoner"]

w2_cost0 = K.Game.cost
def w2_cost(s, name):
    mv = w2_cost0(s, name)
    if s.bf["Archmage of Runes"] and K.C[name][1] in K.SPELL and mv >= 2 and name != "Kykar":
        mv = max(1, mv - 1)
    return mv
K.Game.cost = w2_cost

w2_hurt0 = K.Game.hurt
def w2_hurt(s, o, x, src):
    if s.bf["Tomik, Izzet Sparkmage"] and x > 0 and src != "combat": x += 1
    w2_hurt0(s, o, x, src)
K.Game.hurt = w2_hurt

w2_oc0 = K.Game.on_cast
def w2_on_cast(s, name, copy=False):
    w2_oc0(s, name, copy)
    if s.result or copy: return
    typ = K.C[name][1]; noncre = typ != "creature"; spell = typ in K.SPELL; mv = K.C[name][0]
    T = wz_T(s, typ); k = wz_k(s)
    if getattr(s, "w2_ts", 0) != s.turn: s.w2_ts = s.turn; s.w2_n = 0; s.w2_gand = 0
    s.w2_n += 1
    if noncre:
        if s.bf["Hermes, Overseer of Elpis"]: s.tokens(T, 1, True)
        if s.bf["Tellah, Great Sage"]:
            s.tokens(T, 1, False)
            if mv >= 4: s.draw(2 * T)
    if spell:
        if s.bf["Archmage of Runes"]: s.draw(T)
        if s.bf["Deekah, Fractal Theorist"]: s.tokens(T, max(1, mv), False)
        if s.bf["Poppet Stitcher // Poppet Factory"]: s.tokens(T, 1, False)
        if s.bf["Talrand, Sky Summoner"] and k > 1: s.tokens(k - 1, 2, True)
        if s.bf["Gandalf the Grey"]:
            for _ in range(T):
                if s.w2_gand == 0: s.w2_gand = 1; s.hurt_all(3, "gandalf")
                elif s.w2_gand == 1:
                    s.w2_gand = 2; s.on_cast(name, copy=True); s.resolve(name, copy=True)
    if s.bf["Jori En, Ruin Diver"] and s.w2_n == 2:
        for _ in range(k): s.draw(1)
K.Game.on_cast = w2_on_cast

def swap(base, cuts, adds):
    d = list(base)
    for c in cuts: d.remove(c)
    return d + adds
SLOTS = [l.strip() for l in open(ARGS2[4], encoding="utf8") if l.strip()]
V = [("final list", FINAL)] + [(f"{w} for {c}", swap(FINAL, [c], [w])) for w in W2_NAMES + ["Basic"] for c in SLOTS]
JJ = [(p, v) for v in V for p in (("TTS", PL_TTS, PL_TTSW), ("Top100", PL_T100, None))]
N, P, NP = int(ARGS2[1]), int(ARGS2[2]), int(ARGS2[3])
for i, ((pn, pool, w8), (lab, d)) in enumerate(JJ):
    if i % NP != P: continue
    assert len(d) == 99, (lab, len(d))
    try: r = pl_run(N, d, pool, w8)[0]
    except Exception as e: print(f"{pn}\t{lab}\tERR {type(e).__name__}: {e}", flush=True); continue
    print(f"{pn}\t{lab}\t{100*r['win']/N:.2f}", flush=True)
