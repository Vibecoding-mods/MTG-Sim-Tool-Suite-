"""Kykar Flow: Wizard creatures, each swapped in for one of the 10 weakest spells. Model chain = kykar_sokka.py (has Prodigy, Throne,
Adaptation, Veyran, Archmage). Base list = Kykar Flow.txt + the 4 swaps (Expropriate -> Electrostatic Field etc., see kykar_red.py).
Oracle text for every card read from Scryfall 2026-12-26. All names/globals here start WZ_ / wz_ (chained exec modules collide otherwise).

Wizard triggers fire T = v + k - 1 times, v = 2 if Veyran (instant/sorcery cast) else 1, k = 1 + (Prodigy out) + (Throne out): additive stacking.
Models (bodies of non-Spirit creatures are NOT modelled; only their abilities, so creature-heavy cards are a little low):
 Exalted Sunborn {3}{W}{W}: all tokens x2 (static, not doubled by Prodigy). Warp not modelled.
 Whispering Wizard {3}{U}: first noncreature spell each turn -> 1 Spirit (once per turn, so Prodigy/Veyran add nothing).
 Goblin Electromancer {U}{R} / Baral {1}{U}: instants/sorceries cost {1} less (min 1, only MV>=2). Baral's loot not modelled.
 Coruscation Mage {1}{R}: each noncreature spell -> 1 damage to each opponent, T times.
 Kykar, Zephyr Awakener {2}{W}{U}: noncreature spell -> a Spirit token (modal; blink mode ignored), T times.
 Raff {W}{U}: instant/sorcery -> tap 2 creatures, draw (T times, needs 2 creatures each; lost attacks not charged = generous).
 Spectral Arcanist {3}{U} (a Spirit): ETB T times, free instant/sorcery from gy with MV <= Spirits, exiled afterwards.
 Stingcaster Mage {1}{R}: ETB T times, best instant/sorcery in gy gets flashback for its mana cost (pay it, exile).
 Dreadhorde Arcanist {1}{R}: from the turn after it lands, attacks: T times free MV<=1 instant/sorcery from gy (exiled).
 Spellseeker {2}{U}: ETB T times, tutor best instant/sorcery MV<=2.
 Hurkyl {1}{U}{U}: end step, if a noncreature spell was cast: top 5, one card of each noncreature type cast (T = k triggers).
 Massimo {U}{R}{W}: each creature entering (tokens too) exiles one MV1 instant/sorcery from gy; 70% a connecting creature
   casts a free copy next combat.
 Wizard's Lightning {2}{R}: costs {R} with a Wizard out (Kykar counts); 3 damage to the opponent with the most life... lowest life.
 Veyran, Archmage Emeritus: already modelled in the chain.
Usage: python kykar_wizsim.py N part nparts weak | wiz <slots.txt>"""
import sys, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
ARGS = sys.argv[:]
src = open("kykar_sokka.py", encoding="utf8").read().split("def swap(base", 1)[0]
sys.argv = ["x", ARGS[1], ARGS[2] if len(ARGS) > 2 else "0", ARGS[3] if len(ARGS) > 3 else "1"]
exec(src)

WZ_CARDS = {   # name: (mv, tags)
    "Exalted Sunborn": (5, "sunborn"), "Whispering Wizard": (4, "whisper"), "Goblin Electromancer": (2, "electro"),
    "Baral, Chief of Compliance": (2, "baral"), "Coruscation Mage": (2, "coru"), "Kykar, Zephyr Awakener": (4, "kzeph"),
    "Raff, Weatherlight Stalwart": (2, "raff"), "Spectral Arcanist": (4, "sarc"), "Stingcaster Mage": (2, "sting"),
    "Dreadhorde Arcanist": (2, "dread"), "Spellseeker": (3, "seeker"), "Hurkyl, Master Wizard": (3, "hurkyl"),
    "Massimo, the Magician": (3, "massimo"),
}
WZ_PRIO = {"Exalted Sunborn": 15, "Whispering Wizard": 16, "Goblin Electromancer": 13, "Baral, Chief of Compliance": 13,
           "Coruscation Mage": 17, "Kykar, Zephyr Awakener": 14, "Raff, Weatherlight Stalwart": 17, "Spectral Arcanist": 18,
           "Stingcaster Mage": 18, "Dreadhorde Arcanist": 17, "Spellseeker": 20, "Hurkyl, Master Wizard": 18, "Massimo, the Magician": 15}
for n, (mv, tg) in WZ_CARDS.items():
    K.card(n, mv, "creature", tg); K.PRIO[n] = WZ_PRIO[n]; K.VALUE[n] = 100 - WZ_PRIO[n]
WL = "Wizard's Lightning"
K.card(WL, 3, "inst", "wlight"); K.PRIO[WL] = 24; K.VALUE[WL] = 76
WZ_ALL = list(WZ_CARDS) + [WL, "Veyran, Voice of Duality", "Archmage Emeritus"]
WZ_BODIES = list(WZ_CARDS) + ["Harmonic Prodigy", "Snapcaster Mage", "Veyran, Voice of Duality", "Archmage Emeritus"]
WZ_BAD = {"counter", "protect", "slip", "redirect", "xturn", "crackle", "beacon", "removal"}


def wz_T(s, typ):
    v = 2 if typ in K.SPELL and s.bf["Veyran, Voice of Duality"] else 1
    k = 1 + min(1, s.bf["Harmonic Prodigy"]) + min(1, s.bf["Roaming Throne"])
    return v + k - 1

def wz_wiz(s): return s.kykar or any(s.bf[n] for n in WZ_BODIES)

def wz_free(s, g, copy_only=False):
    """cast graveyard card g (or a copy of an exiled card) for free; it is exiled afterwards."""
    if not copy_only and g in s.gy: s.gy.remove(g)
    s.on_cast(g); s.resolve(g)

def wz_gy_pick(s, cap):
    c = [g for g in s.gy if K.C[g][1] in K.SPELL and K.C[g][0] <= cap and not (K.C[g][2] & WZ_BAD)]
    return max(c, key=lambda g: K.VALUE.get(g, 1)) if c else None

wz_cost0 = K.Game.cost
def wz_cost(s, name):
    if name == WL:
        mv = 1 if wz_wiz(s) else 3
    else:
        mv = wz_cost0(s, name)
    if K.C[name][1] in K.SPELL and mv >= 2 and name != "Kykar":
        red = (1 if s.bf["Goblin Electromancer"] else 0) + (1 if s.bf["Baral, Chief of Compliance"] else 0)
        mv = max(1, mv - red)
    return mv
K.Game.cost = wz_cost

wz_mult0 = K.Game.mult
K.Game.mult = lambda s: wz_mult0(s) * (2 if s.bf["Exalted Sunborn"] else 1)

wz_oc0 = K.Game.on_cast
def wz_on_cast(s, name, copy=False):
    wz_oc0(s, name, copy)
    if s.result: return
    typ = K.C[name][1]; noncre = typ != "creature"; spell = typ in K.SPELL
    if noncre and not copy:
        T = wz_T(s, typ)
        if not hasattr(s, "wz_ts") or s.wz_ts != s.turn: s.wz_ts = s.turn; s.wz_ww = False; s.wz_types = set()
        s.wz_types.add(typ)
        if s.bf["Whispering Wizard"] and not s.wz_ww: s.wz_ww = True; s.tokens(1, 1, True)
        if s.bf["Coruscation Mage"]: s.hurt_all(T, "pingers")
        if s.bf["Kykar, Zephyr Awakener"]: s.tokens(T, 1, True)
        if s.result: return
    if spell and not copy:
        T = wz_T(s, typ)
        if s.bf["Raff, Weatherlight Stalwart"]:
            for _ in range(T):
                if s.creatures() >= 2: s.draw(1)
    if name == WL and not copy:
        al = s.alive_opps()
        if al: s.hurt(min(al, key=lambda o: o.life), 3, "wlight")
K.Game.on_cast = wz_on_cast

wz_tok0 = K.Game.tokens
def wz_tokens(s, n, power, fly):
    before = s.creatures()
    wz_tok0(s, n, power, fly)
    made = s.creatures() - before
    if s.bf["Massimo, the Magician"] and made > 0 and not s.result:
        for _ in range(int(made) * wz_k(s)): wz_massimo(s)
K.Game.tokens = wz_tokens

def wz_k(s): return 1 + min(1, s.bf["Harmonic Prodigy"]) + min(1, s.bf["Roaming Throne"])

def wz_massimo(s):
    c = [g for g in s.gy if K.C[g][1] in K.SPELL and K.C[g][0] == 1 and not (K.C[g][2] & WZ_BAD)]
    if not c: return
    g = max(c, key=lambda x: K.VALUE.get(x, 1)); s.gy.remove(g)
    s.wz_mq = getattr(s, "wz_mq", []) + [g]

wz_ep0 = K.Game.enter_permanent
def wz_enter(s, name):
    wz_ep0(s, name)
    if s.result: return
    t = K.C[name][2]; k = wz_k(s)
    if "massimo" in t:
        for _ in range(k): wz_massimo(s)
    if "dread" in t: s.wz_dturn = s.turn
    if "sarc" in t:
        s.sfly[0] += 1; s.sfly[1] += 3
        for _ in range(k):
            spirits = s.fly[0] + s.sfly[0]
            g = wz_gy_pick(s, spirits)
            if g: wz_free(s, g)
    if "sting" in t:
        for _ in range(k):
            g = wz_gy_pick(s, 6)
            if g and s.avail(True) >= s.cost(g):
                s.pay(s.cost(g), True); wz_free(s, g)
    # Spellseeker's tutor lives ONLY in _b3o_new.o_enter (this branch fetched a second card per ETB; removed 2026-12-28)
K.Game.enter_permanent = wz_enter

wz_cb0 = K.Game.combat
def wz_combat(s):
    if s.bf["Dreadhorde Arcanist"] and getattr(s, "wz_dturn", 99) < s.turn:
        for _ in range(wz_k(s)):
            g = wz_gy_pick(s, 1)
            if g: wz_free(s, g)
    wz_cb0(s)
    if s.result: return
    q = getattr(s, "wz_mq", [])
    for g in q:
        if s.r.random() < .7:
            s.on_cast(g); s.resolve(g)
            if s.result: return
    s.wz_mq = []
K.Game.combat = wz_combat

wz_end0 = K.Game.end_step
def wz_end(s):
    if s.bf["Hurkyl, Master Wizard"] and getattr(s, "wz_ts", 0) == s.turn and getattr(s, "wz_types", None):
        for _ in range(min(2, wz_k(s))):
            top = [s.lib.pop() for _ in range(min(5, len(s.lib)))]
            for ty in sorted(s.wz_types):
                c = [g for g in top if K.C[g][1] == ty]
                if c:
                    g = max(c, key=lambda x: K.VALUE.get(x, 1)); top.remove(g); s.hand.append(g)
            s.r.shuffle(top); s.lib[:0] = top
    wz_end0(s)
K.Game.end_step = wz_end

def swap(base, cuts, adds):
    d = list(base)
    for c in cuts: d.remove(c)
    return d + adds

BASE = []
for ln in open(r"C:/Users/bruhm/Desktop/MTG/Decks/Kykar Flow.txt", encoding="utf8").read().splitlines():
    q, n = ln.split(" ", 1)
    if n == "Kykar, Wind's Fury": continue
    BASE += ["Basic" if n in ("Island", "Plains", "Mountain") else n] * int(q)
FINAL = swap(BASE, ["Expropriate", "Reliquary Tower"], ["Electrostatic Field", "Basic"])
assert len(FINAL) == 99 and not [n for n in FINAL if n not in K.C]
KEEP = {"Gamble", "Perch Protection", "Opt", "Hullbreaker Horror", "Ghostly Prison", "Vanishing", "Remove Enchantments", "Guttersnipe",
        "Greater Auramancy", "Jin-Gitaxias, Progress Tyrant", "Arcane Bombardment", "Storm-Kiln Artist", "Counterspell", "Render Silent",
        "Sol Ring", "Roaming Throne", "Harmonic Prodigy", "Arcane Adaptation", "Wizard's Staff", "Electrostatic Field"}
CUTS = sorted(set(n for n in FINAL if K.C[n][1] != "land" and n not in KEEP))
MODE = ARGS[4] if len(ARGS) > 4 else "weak"
if MODE == "weak":     # each cuttable spell replaced by a Basic: the ones that cost least when removed are the weakest
    V = [("final list", FINAL)] + [(f"CUT {c}", swap(FINAL, [c], ["Basic"])) for c in CUTS]
else:
    SLOTS = [l.strip() for l in open(ARGS[5], encoding="utf8") if l.strip()]
    if os.environ.get("WZLIST"): WZ_ALL = os.environ["WZLIST"].split("|")
    V = [("final list", FINAL)] + [(f"{w} for {c}", swap(FINAL, [c], [w])) for w in WZ_ALL for c in SLOTS]
JJ = [(p, v) for v in V for p in (("TTS", PL_TTS, PL_TTSW), ("Top100", PL_T100, None))]
N, P, NP = int(ARGS[1]), int(ARGS[2]), int(ARGS[3])
for i, ((pn, pool, w8), (lab, d)) in enumerate(JJ):
    if i % NP != P: continue
    assert len(d) == 99, (lab, len(d))
    try: r = pl_run(N, d, pool, w8)[0]
    except Exception as e: print(f"{pn}\t{lab}\tERR {type(e).__name__}: {e}", flush=True); continue
    print(f"{pn}\t{lab}\t{100*r['win']/N:.2f}", flush=True)
