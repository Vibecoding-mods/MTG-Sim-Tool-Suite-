"""Duskmourn Rooms in Kykar Flow (current list = kykar_newlist.py: DeckCheck + Crusade + Perch), one cut at a time.
A Room is one card. Casting either door is a noncreature spell (Kykar Spirit, Mentor, Iconoclast, Guttersnipe ...).
The other door unlocks later at sorcery speed for its cost (no cast, no Kykar trigger). Entering with a door
unlocked counts as unlocking it. Rooms are enchantments: creature wipes and the base spot-removal model miss them.
  Dollmaker's Shop {1}{W}: each combat we attack a player -> a 1/1 Toy (ground, not a Spirit: Kykar can't sac it).
  Porcelain Gallery {4}{W}{W}: our creatures' base P/T = number of creatures we control (combat: every attacker N/N).
  Mirror Room {2}{U}: token copy of our best creature: Guttersnipe > Storm-Kiln > Mentor > Iconoclast > Prodigy,
    else a Spirit token. The copy's triggers fire once more; a wipe kills it.
  Fractured Realm {5}{U}{U}: our permanents' triggers fire twice: every cast trigger (Kykar, Mentor, Iconoclast,
    Guttersnipe, Storm-Kiln, Ascendancy, Ral, Throne/Prodigy extras), Tremors/Warleader's pings, Crusade counters,
    Arcane Bombardment, Rhystic Study / Remora draws. (Jin's copy and Hullbreaker bounce not doubled.)
  Roaring Furnace {1}{R}: damage = hand size to an opponent's creature. The base sim gives Swords/Path no board
    effect, so this is kept small: the biggest board (P >= 10) loses 15% when we hold 3+ cards.
  Steaming Sauna {3}{U}{U}: no maximum hand size, draw a card at our end step.
AI: cheap doors after the normal main phase with leftover mana; the big doors (Gallery with 4+ creatures,
Realm with Kykar or an engine out, Sauna turn 5+) before it.
Usage: python kykar_rooms.py N part nparts [quick]"""
import sys
RM_N, RM_PART, RM_NP = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
RM_QUICK = len(sys.argv) > 4
sys.argv = ["x", "1", "0", "1"]
exec(open("kykar_crusade.py", encoding="utf8").read().split("CUTS =", 1)[0])
PRT_BEST = False
pt = open("kykar_perch.py", encoding="utf8").read()
exec(pt[pt.index('PRT = "Perch'):pt.index("CUTS =")])
NEWL = list(DC)
for c in ("Akroma's Vengeance", "Blue Sun's Twilight"): NEWL.remove(c)
NEWL += [CRU, PRT]

DOLL, MIRR, FURN = ("Dollmaker's Shop // Porcelain Gallery", "Mirror Room // Fractured Realm",
                    "Roaring Furnace // Steaming Sauna")
# door name, cost
DOORS = {DOLL: (("shop", 2), ("gallery", 6)), MIRR: (("mirror", 3), ("realm", 7)), FURN: (("furnace", 2), ("sauna", 5))}
for n in DOORS:
    K.card(n, 2, "ench", "room"); K.PRIO[n] = 18; K.VALUE[n] = 75
MIR_PICK = ["Guttersnipe", "Storm-Kiln Artist", "Monastery Mentor", "Third Path Iconoclast", "Harmonic Prodigy"]


def rm_open(s, door):
    return door in getattr(s, "rm_doors", ())


rm_w = K.Game.wants
def rm_wants(s, name):
    if name in DOORS: return False          # rooms are handled by rm_main
    return rm_w(s, name)
K.Game.wants = rm_wants


def rm_unlock(s, door):
    s.rm_doors = getattr(s, "rm_doors", set()) | {door}
    s.rm_log = getattr(s, "rm_log", set()) | {door}
    if door == "mirror":
        pick = next((c for c in MIR_PICK if s.bf[c]), None)
        if pick in ("Third Path Iconoclast", "Harmonic Prodigy"): s.bf[pick] += 1; s.mir_bf = pick
        elif pick: s.mir = pick
        else: s.tokens(1, 1, True)
        s.mir_what = pick or "token"
    if door == "furnace":
        al = s.alive_opps()
        if al and not s.goldfish:
            o = max(al, key=lambda o: o.P)
            if o.P >= 10 and len(s.hand) >= 3: o.P *= .85; s.rm_burn = 1


def rm_cast(s, room, door, cost):
    if not s.pay(cost, True): return False
    s.hand.remove(room); s.on_cast(room)
    if s.result: return True
    s.bf[room] += 1; s.enter_permanent(room)
    s.rm_rooms = getattr(s, "rm_rooms", set()) | {room}
    rm_unlock(s, door)
    return True


def rm_try(s, early):
    did = True
    while did and not s.result:
        did = False
        for room, ((d1, c1), (d2, c2)) in DOORS.items():
            have = room in getattr(s, "rm_rooms", ())
            if early:
                # big doors first
                if d2 == "gallery": want2 = s.creatures() + s.kykar >= 4
                elif d2 == "realm": want2 = s.kykar or any(s.bf[c] for c in MIR_PICK)
                else: want2 = s.turn >= 5 and len(s.hand) <= 4
                if want2 and not rm_open(s, d2) and s.avail(True) >= c2 + (0 if have else 0):
                    if have: s.pay(c2, True); rm_unlock(s, d2); did = True
                    elif room in s.hand and s.turn >= 4: did = rm_cast(s, room, d2, c2)
                if did: break
            else:
                if room in s.hand:
                    if d1 == "mirror":
                        ok = any(s.bf[c] for c in MIR_PICK) or (s.turn >= 7 and s.kykar)
                    elif d1 == "furnace":
                        ok = s.kykar or s.turn >= 3
                    else: ok = True
                    if ok and s.avail() >= c1: did = rm_cast(s, room, d1, c1)
                elif have and not rm_open(s, d1) and s.avail() >= c1 + 2 and (d1 != "mirror" or any(s.bf[c] for c in MIR_PICK)):
                    s.pay(c1); rm_unlock(s, d1); did = True
                if did: break


rm_mp = K.Game.main_phase
def rm_main(s):
    s.kykar_ready = s.kykar
    rm_try(s, True)
    if s.result: return
    rm_mp(s)
    if s.result: return
    rm_try(s, False)
K.Game.main_phase = rm_main


# ---- Mirror Room copy: one more trigger of the copied engine ----
def rm_mirror_trig(s, name, copy):
    m = getattr(s, "mir", None)
    if not m or not s.bf[m]: return
    typ = K.C[name][1]; spell = typ in K.SPELL; noncre = typ != "creature"
    v = 2 if (spell and s.bf["Veyran, Voice of Duality"]) else 1
    k = 1 + min(1, s.bf["Harmonic Prodigy"])
    if m == "Guttersnipe" and spell and not copy: s.hurt_all(2 * v * k, "pingers")
    if m == "Storm-Kiln Artist" and spell: s.treasure(v * k)
    if m == "Monastery Mentor" and noncre and not copy: s.tokens(v, 1, False)

rm_oc = K.Game.on_cast
def rm_on_cast1(s, name, copy=False):
    rm_oc(s, name, copy)
    if not s.result: rm_mirror_trig(s, name, copy)
K.Game.on_cast = rm_on_cast1

# ---- Fractured Realm: every trigger again ----
rm_oc2 = K.Game.on_cast
def rm_on_cast2(s, name, copy=False):
    rm_oc2(s, name, copy)
    if rm_open(s, "realm") and not s.result:
        st = s.spells_this_turn
        rm_oc2(s, name, copy)
        s.spells_this_turn = st
        s.rm_dbl = getattr(s, "rm_dbl", 0) + 1
K.Game.on_cast = rm_on_cast2

rm_tk = K.Game.tokens
def rm_tokens(s, n, power, fly):
    before = s.creatures()
    rm_tk(s, n, power, fly)
    if rm_open(s, "realm") and not s.result:
        made = s.creatures() - before
        t = (1 if s.bf["Impact Tremors"] else 0) + (1 if s.bf["Warleader's Call"] else 0)
        if t and made: s.hurt_all(made * t, "tremors")
        if made: cr_counters(s, made)
K.Game.tokens = rm_tokens

rm_bb = K.Game.bombardment
def rm_bomb(s):
    rm_bb(s)
    if rm_open(s, "realm") and not s.result: rm_bb(s)
K.Game.bombardment = rm_bomb

rm_ot = K.Game.opp_turn
def rm_opp(s, o):
    r = rm_ot(s, o)
    if rm_open(s, "realm") and not s.result:
        if s.bf["Rhystic Study"] and s.r.random() < .45: s.draw()
        if s.bf["Mystic Remora"] and s.r.random() < .7: s.draw()
    return r
K.Game.opp_turn = rm_opp

# ---- wipes kill the Mirror copy ----
rm_wp = K.Game.wipe
def rm_wipe(s):
    r = rm_wp(s)
    if r is None: s.mir = None; s.mir_bf = None
    return r
K.Game.wipe = rm_wipe

# ---- Dollmaker's Shop + Porcelain Gallery in combat ----
rm_cb = K.Game.combat
def rm_combat(s):
    attack = s.fly[0] > 0 or (s.kykar and s.kykar_ready) or s.gr[0] > 0
    add = 0.0; nfly = s.fly[0]; ngr = s.gr[0]
    if rm_open(s, "gallery"):
        N = s.creatures() + (1 if s.kykar else 0)
        af = s.fly[0] * max(0, N - 1); ag = s.gr[0] * max(0, N - 1)
        ak = max(0, N - 3) if (s.kykar and s.kykar_ready) else 0
        s.fly[1] += af + ak; s.gr[1] += ag; add = af + ak
        s.rm_gal = max(getattr(s, "rm_gal", 0), N)
    rm_cb(s)
    if rm_open(s, "gallery"):
        s.fly[1] = max(float(s.fly[0]), s.fly[1] - add * s.fly[0] / max(1, nfly)) if s.fly[0] else 0.0
        s.gr[1] = max(float(s.gr[0]), s.gr[1] - ag * s.gr[0] / max(1, ngr)) if s.gr[0] else 0.0
    if rm_open(s, "shop") and attack and not s.result and s.alive_opps():
        s.tokens(1, 1, False); s.rm_toys = getattr(s, "rm_toys", 0) + s.mult()
K.Game.combat = rm_combat

# ---- Steaming Sauna ----
rm_es = K.Game.end_step
def rm_end(s):
    if rm_open(s, "sauna") and not s.result:
        s.draw(1); s.rm_sdraw = getattr(s, "rm_sdraw", 0) + 1
        had = s.bf["Reliquary Tower"]; s.bf["Reliquary Tower"] = max(1, had)
        rm_es(s); s.bf["Reliquary Tower"] = had
    else: rm_es(s)
K.Game.end_step = rm_end


if __name__ == "__main__" or True:
    CUTS = ["Gamble", "Reiterate", "Spellseeker", PRT, CRU, "Ghostly Prison", "Settle the Wreckage",
            "Sink into Stupor // Soporific Springs", "Consider", "Solve the Equation", "Idyllic Tutor"]
    for c in CUTS: assert c in NEWL, c
    if RM_QUICK: CUTS = CUTS[:2]
    V = [("Current list", "", NEWL)] + [(r, c, [x for x in NEWL if x != c] + [r]) for r in DOORS for c in CUTS]
    J = [(p, v) for p in (("TTS", PL_TTS, PL_TTSW), ("Top100", PL_T100, None)) for v in V]
    for i, ((pn, pool, w8), (lab, cut, d)) in enumerate(J):
        if i % RM_NP != RM_PART: continue
        assert len(d) == 99, (lab, cut, len(d))
        G = []; pl = K.Game.play
        def pl2(s, _p=pl):
            g = _p(s); G.append(g); return g
        K.Game.play = pl2
        r = pl_run(RM_N, d, pool, w8)[0]; K.Game.play = pl
        n = max(1, len(G))
        cast = sum(1 for g in G if getattr(g, "rm_rooms", None)) / n
        both = sum(1 for g in G if len(getattr(g, "rm_log", ())) >= 2) / n
        doors = {}
        for g in G:
            for dd in getattr(g, "rm_log", ()): doors[dd] = doors.get(dd, 0) + 1
        ds = " ".join(f"{k}:{100*v/n:.0f}%" for k, v in sorted(doors.items()))
        print(f"{pn}\t{lab.split(' //')[0]}\t{cut}\t{100*r['win']/RM_N:.2f}\tcast {100*cast:.0f}% both {100*both:.0f}%\t{ds}",
              flush=True)
