"""Kykar v5 + second engines. Harmonic Prodigy doubles Shaman/Wizard triggers: Kykar (Bird Wizard), Young
Pyromancer, Storm-Kiln Artist, Archmage Emeritus, Guttersnipe, Kessig Flamebreather, Murmuring Mystic, Veyran's own copies."""
import sys, statistics
ARGN = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
WHICH = sys.argv[2] if len(sys.argv) > 2 else "singles"
exec(open("kykar_pw.py", encoding="utf8").read().split("V4 = load(")[0])
C = K.C
card("Harmonic Prodigy", 2, "creature", "prodigy")
card("Guttersnipe", 3, "creature", "snipe")
card("Kessig Flamebreather", 2, "creature", "kessig")
card("Murmuring Mystic", 4, "creature", "mystic")
card("Divine Visitation", 5, "ench", "visit", "doubler")
card("Jeskai Ascendancy", 3, "ench", "asc")
card("Fiery Inscription", 3, "ench", "fiery")
card("Thermo-Alchemist", 2, "creature", "thermo")
for n, p in (("Harmonic Prodigy", 14), ("Guttersnipe", 16), ("Kessig Flamebreather", 16), ("Murmuring Mystic", 17),
             ("Divine Visitation", 13), ("Jeskai Ascendancy", 13), ("Fiery Inscription", 16), ("Thermo-Alchemist", 17)):
    K.PRIO[n] = p; K.VALUE[n] = 100 - p

en_cast = K.Game.on_cast
def en_on_cast(s, name, copy=False):
    en_cast(s, name, copy)
    if s.result: return
    typ = C[name][1]; spell = typ in K.SPELL; noncre = typ != "creature"
    v = 2 if (spell and s.bf["Veyran, Voice of Duality"]) else 1
    p = s.bf["Harmonic Prodigy"]
    if p:   # extra triggers for the Shaman/Wizard engines already in the base sim
        if not copy and noncre and s.kykar: s.tokens(v * p, 1, True)
        if spell and not copy and s.bf["Young Pyromancer"]: s.tokens(v * p, 1, False)
        if spell and s.bf["Archmage Emeritus"]: s.draw(v * p)
        if spell and s.bf["Storm-Kiln Artist"]: s.treasure(v * p)
    k = 1 + p
    if spell and not copy:
        if s.bf["Guttersnipe"]: s.hurt_all(2 * v * k, "pingers")
        if s.bf["Fiery Inscription"]: s.hurt_all(2 * v, "pingers")
        if s.bf["Thermo-Alchemist"]: s.hurt_all(1, "pingers")
        if s.bf["Murmuring Mystic"]: s.tokens(v * k, 1, True)
    if noncre and not copy:
        if s.bf["Kessig Flamebreather"]: s.hurt_all(v * k if spell else k, "pingers")
        if s.bf["Jeskai Ascendancy"]:
            s.asc += 1
            if s.hand: s.draw(1); s.discard_worst()
K.Game.on_cast = en_on_cast

en_tok = K.Game.tokens
def en_tokens(s, n, power, fly):
    if s.bf["Divine Visitation"]: power, fly = 4, True   # (they are Angels, so Kykar can't sac them for mana)
    en_tok(s, n, power, fly)
K.Game.tokens = en_tokens

en_combat = K.Game.combat
def en_combat2(s):
    b = s.bonus; s.bonus += s.asc
    en_combat(s)
    s.bonus = b + (s.bonus - b - s.asc)
K.Game.combat = en_combat2

en_turn = K.Game.our_turn
def en_turn2(s):
    s.asc = 0
    if s.bf["Thermo-Alchemist"]: s.hurt_all(1, "pingers")
    en_turn(s)
K.Game.our_turn = en_turn2

en_enter = K.Game.enter_permanent
def en_enter2(s, name):
    en_enter(s, name)
    if s.engine_turn is None and s.kykar and C[name][2] & {"prodigy", "snipe", "kessig", "mystic", "visit", "asc", "fiery"}:
        s.engine_turn = s.turn
K.Game.enter_permanent = en_enter2

en_init = K.Game.__init__
def en_init2(s, *a, **k):
    s.asc = 0; en_init(s, *a, **k)
K.Game.__init__ = en_init2

V5 = load("kykar_final_v5.txt")
SINGLES = ["Harmonic Prodigy", "Guttersnipe", "Kessig Flamebreather", "Murmuring Mystic", "Divine Visitation",
           "Jeskai Ascendancy", "Fiery Inscription", "Thermo-Alchemist", "Talrand, Sky Summoner", "Goblin Bombardment",
           "Saheeli, Sublime Artificer", "Thousand-Year Storm", "Cathars' Crusade", "Talisman of Creativity"]
if WHICH == "singles":
    VARS = [("v5 (current)", V5)] + [(f"+ {n} (cut Consider)", swap(V5, [n], ["Consider"])) for n in SINGLES]
else:
    exec(open(WHICH, encoding="utf8").read())   # defines VARS from V5 / swap
N = ARGN
print(f"{N} games; win% random pods / popular pod / neutral targeting; engine online by turn 6", flush=True)
for label, d in VARS:
    assert len(d) == 99, (label, len(d))
    out = []
    for fair, pod in [(False, None), (False, ["Edgar Markov", "The Ur-Dragon", "Atraxa, Praetors' Voice"]), (True, None)]:
        K.FAIR = fair; r = K.run(N, pod=pod, deck=d); out.append(100 * r["res"]["win"] / N)
        if fair is False and pod is None: e6 = 100 * r["eng6"] / N
    K.FAIR = False
    g = K.run(N // 2, goldfish=True, deck=d); gw = sorted(g["win_turns"])
    print(f"  {label:52s} {out[0]:5.1f}  {out[1]:5.1f}  {out[2]:5.1f}   goldfish rnd {statistics.median(gw)}  by rnd 9 {100*sum(x<=9 for x in gw)/len(gw):4.1f}%  eng6 {e6:4.1f}%", flush=True)
