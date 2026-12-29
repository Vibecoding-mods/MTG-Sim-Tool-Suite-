"""Kykar CURRENT list (DeckCheck 2026-12-27, kykar_cur.txt): new enchantments / creatures from the enchantment+combo report, each swapped for one weak slot.
Chain = kykar_wizsim.py (-> kykar_sokka.py ...). Oracle text read from Scryfall 2026-12-27. All my names start NW_ / nw_ (chained exec modules collide otherwise).
Added to the model (the chain had none of these):
 Wizard's Staff {1}{U}: equip Wizard {1} on Kykar once (pays 1 from the pool): Kykar's token trigger fires one extra time.
 Rumor Gatherer {1}{W}{W} Wizard: each creature entering (tokens too, x Prodigy/Throne) is an Alliance trigger; the 2nd resolution each turn draws 1.
 Caretaker's Talent {2}{W}: first token entry each turn draws 1. Lvl2 ({W}, leftover pool): a Spirit copy. Lvl3 ({3}{W}, leftover pool, >=5 creatures): tokens +2/+2.
 Enduring Innocence {1}{W}{W}: first entry of a power<=2 creature each turn draws 1; survives wipes as an enchantment. Body not modelled.
 Shark Typhoon {5}{U}: noncreature spell -> X/X flying Shark (X = MV). Non-Spirit flyers live in s.nsf (cannot be sacrificed to Kykar).
 Artist's Talent {1}{R}: loot on noncreature spells (discard a land when flooded / a weak card). Lvl2 ({2}{R}, leftover pool): noncreature MV>=2 cost 1 less.
   Lvl3 ({2}{R}, leftover pool): non-combat damage +2 per damage instance (Tremors/Warleader's Call count as ONE instance per call: a little low).
 Fiery Inscription {2}{R}: instant/sorcery -> 2 damage to each opponent (x Veyran).
 Balmor, Battlemage Captain {U}{R} 2/2 flyer Wizard: each instant/sorcery gives creatures +1/+0 for the turn, T = wz_T triggers (Wizard).
   Modelled as +pump damage per attacking flyer (ground trample not counted).
 Mysidian Elder {2}{R} Wizard: ETB makes k (Prodigy/Throne) 0/1 Wizard tokens; each pings 1 per noncreature spell, x T.
 Drogskol Captain {1}{W}{U} 2/2 flyer: Spirits (the 1/1 fliers) get +1 power in combat.
 Terror of the Peaks {3}{R}{R} 5/5 flyer: every other creature entering deals its power (with anthems) to the weakest opponent.
 Alchemist's Talent {3}{R}: two tapped Treasures (usable next turn); Lvl2 ({1}{R}, leftover pool): all Treasures make 2 mana (modelled as doubling).
 Fortune Teller's Talent {U}: Lvl2 ({3}{U}, leftover pool): first spell each turn also draws 1 (play from top, optimistic). Lvl1/3 not modelled.
 Gossip's / Builder's / Leader's / Blacksmith's Talent NOT modelled (low impact here).
 Archangel of Thune {3}{W}{W} 3/4 flying lifelink: each combat it connects = +1/+1 counter on every creature (s.bonus). Akroma's Will interplay NOT modelled.
Usage: python kykar_new.py N part nparts weak | add <slots.txt>   (env NWLIST=a|b restricts the cards)"""
import sys, os
from collections import Counter
_FGO = os.environ.get("FG_OFF", "").split(",")      # FG_OFF=talent,artist,... switches the 2026-12-29 Forge-audit fixes off (see kykar_fg.py)
os.chdir(os.path.dirname(os.path.abspath(__file__)))
ARGS2 = sys.argv[:]
src2 = open("kykar_wizsim.py", encoding="utf8").read().split("BASE = []", 1)[0]
sys.argv = ["x", ARGS2[1], ARGS2[2] if len(ARGS2) > 2 else "0", ARGS2[3] if len(ARGS2) > 3 else "1", "weak"]
exec(src2)

NW_STAT = Counter()
def nw_card(n, mv, typ, tag, prio):
    K.card(n, mv, typ, *tag.split()); K.PRIO[n] = prio; K.VALUE[n] = 100 - prio
nw_card("Wizard's Staff", 2, "art", "nwstaff", 17)
nw_card("Rumor Gatherer", 3, "creature", "nwrg", 20)
nw_card("Caretaker's Talent", 3, "ench", "nwtal", 15)
nw_card("Enduring Innocence", 3, "creature", "nwinn", 17)
nw_card("Shark Typhoon", 6, "ench", "nwshark", 18)
nw_card("Artist's Talent", 2, "ench", "nwart", 15)
nw_card("Fiery Inscription", 3, "ench", "nwfiery", 16)
nw_card("Balmor, Battlemage Captain", 2, "creature", "nwbalmor", 16)
nw_card("Mysidian Elder", 3, "creature", "nwelder", 18)
nw_card("Drogskol Captain", 3, "creature", "nwcaptain", 17)
nw_card("Terror of the Peaks", 5, "creature", "nwterror doubler", 15)
nw_card("Archangel of Thune", 5, "creature", "nwthune", 17)
nw_card("Alchemist's Talent", 4, "ench", "nwalch", 16)
nw_card("Fortune Teller's Talent", 1, "ench", "nwfort", 16)
NW_ALL = ["Caretaker's Talent", "Intangible Virtue", "Enduring Innocence", "Shark Typhoon", "Artist's Talent", "Fiery Inscription",
          "Balmor, Battlemage Captain", "Drogskol Captain", "Terror of the Peaks", "Mysidian Elder", "Archangel of Thune",
          "Alchemist's Talent", "Fortune Teller's Talent"]
WZ_BODIES += ["Rumor Gatherer", "Balmor, Battlemage Captain", "Mysidian Elder"]
NW_BODY = {"Balmor, Battlemage Captain": 2, "Terror of the Peaks": 5, "Archangel of Thune": 3, "Drogskol Captain": 2}
NW_POW = {"Roaming Throne": 4, "Jin-Gitaxias, Progress Tyrant": 5, "Hullbreaker Horror": 7, "Harmonic Prodigy": 1, "Mysidian Elder": 2,
          "Rumor Gatherer": 2, "Enduring Innocence": 2, "Balmor, Battlemage Captain": 2, "Terror of the Peaks": 5, "Archangel of Thune": 3,
          "Drogskol Captain": 2}

def nw_reset(s):
    if s.__dict__.get("nw_t") != s.turn:
        s.nw_t = s.turn; s.nw_rg = 0; s.nw_rgd = False; s.nw_td = False; s.nw_id = False; s.nw_pump = 0; s.nw_ftd = False
        if s.__dict__.get('nw_defer'): s.treas += s.nw_defer; s.nw_defer = 0

def nw_nsf(s):
    if "nsf" not in s.__dict__: s.nsf = [0, 0.0, 0, 0.0]     # ready n, ready power, new n, new power
    return s.nsf

def nw_anth(s):
    return (1 if s.bf["Intangible Virtue"] else 0) + (1 if s.bf["Warleader's Call"] else 0) + s.bonus + (2 if (s.__dict__.get("nw_tl3") and "talent" in _FGO) else 0)       # FG fix 4: with the fix the +2/+2 is added to s.bonus for the whole combat (kykar_fg.fg_combat)

def nw_copy_token(s):
    """Caretaker's Talent level 2: 'create a token that's a copy of target token you control' = copy the best token (highest average base power) instead of a vanilla Spirit."""
    if "talent" in _FGO: s.tokens(1, 1, True); return
    best = None
    for key, b in (("fly", s.fly), ("sfly", s.sfly), ("gr", s.gr), ("sgr", s.sgr)):
        if b[0] > 0 and (best is None or b[1] / b[0] > best[1]): best = (key, b[1] / b[0])
    q = nw_nsf(s)
    for b in ((q[0], q[1]), (q[2], q[3])):
        if b[0] > 0 and (best is None or b[1] / b[0] > best[1]): best = ("nsf", b[1] / b[0])
    if best is None: return
    key, avg = best
    if key == "nsf": nw_add_nsf(s, 1, avg)
    else: s.tokens(1, avg, key in ("fly", "sfly"))

def nw_entry(s, made, pw, src):
    nw_reset(s); tok = src is None
    if s.bf["Rumor Gatherer"] - (1 if src == "Rumor Gatherer" else 0) > 0:
        s.nw_rg += int(made) * wz_k(s)
        if s.nw_rg >= 2 and not s.nw_rgd: s.nw_rgd = True; NW_STAT["gatherer draw"] += 1; s.draw(1)
    if s.result: return
    if tok and s.bf["Caretaker's Talent"] and not s.nw_td: s.nw_td = True; NW_STAT["talent draw"] += 1; s.draw(1)
    if s.result: return
    if s.bf["Enduring Innocence"] and pw <= 2 and not s.nw_id and src != "Enduring Innocence":
        s.nw_id = True; NW_STAT["innocence draw"] += 1; s.draw(1)
    if s.result: return
    if s.bf["Terror of the Peaks"] - (1 if src == "Terror of the Peaks" else 0) > 0:
        t = s.target()
        if t: NW_STAT["terror dmg"] += made * (pw + nw_anth(s)); s.hurt(t, made * (pw + nw_anth(s)), "nwterror")

def nw_add_nsf(s, n, p):
    """non-Spirit flying tokens (Sharks): mirror what Game.tokens does for Cathars / Tremors / Warleader's Call."""
    n *= s.mult()
    if n <= 0: return
    q = nw_nsf(s); q[2] += n; q[3] += n * p
    if s.bf["Cathars' Crusade"]: s.bonus = min(s.bonus + n, 30)
    t = (1 if s.bf["Impact Tremors"] else 0) + (1 if s.bf["Warleader's Call"] else 0)
    if t: s.hurt_all(n * t, "tremors")
    s.enter_small += n
    if not s.result: nw_entry(s, n, p, None)

nw_tk0 = K.Game.tokens
def nw_tokens(s, n, power, fly):
    b = s.creatures(); nw_tk0(s, n, power, fly)
    made = s.creatures() - b
    if made > 0 and not s.result: nw_entry(s, made, power, None)
K.Game.tokens = nw_tokens

def nw_equip(s):
    if s.bf["Wizard's Staff"] and s.kykar and not s.__dict__.get("nw_eq") and s.avail(True) >= 1:
        s.pay(1, True); s.nw_eq = True; NW_STAT["staff equip"] += 1

nw_oc0 = K.Game.on_cast
def nw_on_cast(s, name, copy=False):
    nw_reset(s)
    if not s.kykar: s.nw_eq = False
    nw_oc0(s, name, copy)
    if s.result: return
    typ = K.C[name][1]; noncre = typ != "creature"; spell = typ in K.SPELL
    v = 2 if (spell and s.bf["Veyran, Voice of Duality"]) else 1
    if noncre and not copy:
        if s.kykar and s.__dict__.get("nw_eq"): NW_STAT["staff trig"] += 1; s.tokens(v, 1, True)
        if s.result: return
        if s.bf["Shark Typhoon"]: NW_STAT["shark"] += 1; nw_add_nsf(s, v, K.C[name][0])
        if s.result: return
        w = s.__dict__.get("nw_wtok", 0)
        if w: s.hurt_all(w * wz_T(s, typ), "nwelder")
        if s.result: return
        if s.bf["Artist's Talent"] and len(s.hand) >= 2:
            for _ in range(v):
                c = [h for h in s.hand if (K.C[h][1] == "land" and s.lands >= 5) or (K.C[h][1] != "land" and K.VALUE.get(h, 1) <= 45)]
                if not c: break
                h = min(c, key=lambda x: K.VALUE.get(x, 1)); s.hand.remove(h); s.to_gy(h); NW_STAT["loot"] += 1; s.draw(1)
    if s.__dict__.get('nw_fl2') and not copy and not s.nw_ftd and K.C[name][1] != 'land':
        s.nw_ftd = True; NW_STAT['fortune draw'] += 1; s.draw(1)
    if spell and not copy:
        if s.bf["Fiery Inscription"]: NW_STAT["fiery"] += 2 * v; s.hurt_all(2 * v, "nwfiery")
        if s.bf["Balmor, Battlemage Captain"]: s.nw_pump += wz_T(s, typ)
K.Game.on_cast = nw_on_cast

nw_cost0 = K.Game.cost
def nw_cost(s, name):
    mv = nw_cost0(s, name)
    if s.__dict__.get("nw_al2") and K.C[name][1] not in ("creature", "land") and name != "Kykar":
        if "artist" in _FGO:
            if mv >= 2: mv -= 1
        elif s.bf["Artist's Talent"] and mv > K.FLOOR.get(name, 1): mv -= 1       # FG fix 11: "{1} less" only removes GENERIC mana (never below the coloured pips); gone when the Class is gone
    return mv
K.Game.cost = nw_cost

nw_tr0 = K.Game.treasure
def nw_treasure(s, n):
    nw_tr0(s, n * (2 if s.__dict__.get('nw_al2t') else 1))
K.Game.treasure = nw_treasure

nw_hurt0 = K.Game.hurt
def nw_hurt(s, o, x, src):
    if x > 0 and s.__dict__.get("nw_al3") and src not in ("combat", "hellrider"):
        if "artist" in _FGO: x += 2
        elif s.bf["Artist's Talent"]:
            # FG fix 11: Forge's DoubleDamage replacement is +2 per damage EVENT. Tremors / Warleader's Call deal 1 per trigger (x triggers), Purphoros 2 per trigger.
            if "tremors" in src or "warleader" in src: x += 2 * x
            elif "purphoros" in src: x += x
            else: x += 2
    nw_hurt0(s, o, x, src)
K.Game.hurt = nw_hurt

nw_ep0 = K.Game.enter_permanent
def nw_enter(s, name):
    nw_ep0(s, name)
    if s.result: return
    nw_reset(s)
    tg = K.C[name][2]
    if "nwstaff" in tg: nw_equip(s)
    if "nwalch" in tg:
        n = 2 * s.mult(); s.nw_defer = s.__dict__.get("nw_defer", 0) + n * (2 if s.__dict__.get("nw_al2t") else 1); NW_STAT["alch treasure"] += n
    if "nwelder" in tg:
        for _ in range(wz_k(s)):
            b = s.creatures(); s.tokens(1, 0, False); s.nw_wtok = s.__dict__.get("nw_wtok", 0) + (s.creatures() - b)
    if name in NW_BODY:
        q = nw_nsf(s); q[2] += 1; q[3] += NW_BODY[name]
    if "nwthune" in tg: s.nw_thune = s.turn
    if K.C[name][1] == "creature" and not s.result: nw_entry(s, 1, NW_POW.get(name, 2), name)
K.Game.enter_permanent = nw_enter

nw_mp0 = K.Game.main_phase
def nw_main(s):
    nw_reset(s)
    if not s.kykar: s.nw_eq = False
    nw_equip(s)
    nw_mp0(s)
    if s.result: return
    nw_equip(s)
    if s.bf["Caretaker's Talent"]:
        if not s.__dict__.get("nw_tl2") and s.pool >= 1 and s.creatures() >= 1:
            s.pool -= 1; s.nw_tl2 = True; nw_copy_token(s)
        if s.__dict__.get("nw_tl2") and not s.__dict__.get("nw_tl3") and s.pool >= 4 and s.creatures() >= 5: s.pool -= 4; s.nw_tl3 = True
    if s.bf["Alchemist's Talent"] and not s.__dict__.get("nw_al2t") and s.pool >= 2:
        s.pool -= 2; s.nw_al2t = True; s.treas *= 2; s.nw_defer = s.__dict__.get('nw_defer', 0) * 2
    if s.bf["Fortune Teller's Talent"] and not s.__dict__.get("nw_fl2") and s.pool >= 4: s.pool -= 4; s.nw_fl2 = True
    if s.bf["Artist's Talent"]:
        if not s.__dict__.get("nw_al2") and s.pool >= 3: s.pool -= 3; s.nw_al2 = True
        elif s.__dict__.get("nw_al2") and not s.__dict__.get("nw_al3") and s.pool >= 3: s.pool -= 3; s.nw_al3 = True
K.Game.main_phase = nw_main

nw_cb0 = K.Game.combat
def nw_combat(s):
    nw_reset(s)
    tgt = s.target()
    if tgt and not s.result:
        q = nw_nsf(s); anth = nw_anth(s)
        fb = 0 if s.goldfish else tgt.a["fb"]
        n, p = q[0], q[1] + q[0] * anth
        att = s.fly[0] + (1 if s.kykar and s.kykar_ready else 0) + n
        extra = s.nw_pump * att if s.nw_pump else 0
        if s.bf["Drogskol Captain"]: extra += s.fly[0]
        if n or extra:
            NW_STAT["nsf/extra combat dmg"] += (p + extra) * (1 - fb)
            s.hurt(tgt, (p + extra) * (1 - fb), "combat")
            if s.result: return
        if s.bf["Archangel of Thune"] and s.__dict__.get("nw_thune", 99) < s.turn and s.r.random() > fb:
            s.bonus = min(s.bonus + 1, 30); NW_STAT["thune counter"] += 1
    nw_cb0(s)
    q = nw_nsf(s); q[0] += q[2]; q[1] += q[3]; q[2] = 0; q[3] = 0.0
K.Game.combat = nw_combat

nw_wipe0 = K.Game.wipe
def nw_wipe(s):
    inn = s.bf["Enduring Innocence"]; tl = s.__dict__.get("nw_wtok", 0)
    r = nw_wipe0(s)
    if r is None:
        s.nsf = [0, 0.0, 0, 0.0]; s.nw_wtok = 0; s.nw_eq = False
        if inn:
            s.bf["Enduring Innocence"] = inn
            if "Enduring Innocence" in s.gy: s.gy.remove("Enduring Innocence")
    return r
K.Game.wipe = nw_wipe

nw_rm0 = K.Game.removal
def nw_removal(s):
    k0 = s.kykar; nw_rm0(s)
    if k0 and not s.kykar: s.nw_eq = False
K.Game.removal = nw_removal

# ---------------- decks ----------------
BASE = []
for ln in open("kykar_cur.txt", encoding="utf8").read().splitlines():
    q, n = ln.split(" ", 1)
    if n == "Kykar, Wind's Fury": continue
    BASE += ["Basic" if n in ("Island", "Plains", "Mountain") else n] * int(q)
FINAL = BASE
assert len(FINAL) == 99 and not [n for n in FINAL if n not in K.C], [n for n in FINAL if n not in K.C]
NW_KEEP = {"Reiterate", "Akroma's Will", "Roaming Throne", "Harmonic Prodigy", "Arcane Adaptation", "Wizard's Staff", "Sol Ring", "Monastery Mentor",
           "Third Path Iconoclast", "Arcane Bombardment", "Jeskai Ascendancy", "Cathars' Crusade", "Skullclamp", "Anointed Procession", "Impact Tremors",
           "Warleader's Call", "Counterspell", "Perch Protection", "Rhystic Study", "Mystic Remora", "Snapcaster Mage", "Vraska, Soul of Stone",
           "The Wandering Emperor", "Stormchaser's Talent", "Ral, Storm Conduit", "Gamble", "Enlightened Tutor"}
CUTS = sorted(set(n for n in FINAL if K.C[n][1] != "land" and n not in NW_KEEP))
MODE = ARGS2[4] if len(ARGS2) > 4 else "weak"
if MODE == "weak":
    V = [("final list", FINAL)] + [(f"CUT {c}", swap(FINAL, [c], ["Basic"])) for c in CUTS]
elif MODE == "add":
    SLOTS = [l.strip() for l in open(ARGS2[5], encoding="utf8") if l.strip()]
    cards = os.environ["NWLIST"].split("|") if os.environ.get("NWLIST") else NW_ALL
    V = [("final list", FINAL)] + [(f"{w} for {c}", swap(FINAL, [c], [w])) for w in cards + ["Basic"] for c in SLOTS]
V = locals().get("V", [])
JJ = [(p, v) for v in V for p in (("TTS", PL_TTS, PL_TTSW), ("Top100", PL_T100, None))]
N, P, NP = int(ARGS2[1]), int(ARGS2[2]), int(ARGS2[3])
if __name__ == "__main__" and MODE != "none":
    for i, ((pn, pool, w8), (lab, d)) in enumerate(JJ):
        if i % NP != P: continue
        assert len(d) == 99, (lab, len(d))
        try: r = pl_run(N, d, pool, w8)[0]
        except Exception as e: print(f"{pn}\t{lab}\tERR {type(e).__name__}: {e}", flush=True); continue
        print(f"{pn}\t{lab}\t{100*r['win']/N:.2f}", flush=True)
