"""Monte Carlo sim: Kykar spellslinger deck vs 3 bracket-3 archetype opponents.

Our deck is played card by card with a greedy heuristic pilot. Opponents are
abstract archetype models (board power curve, evasion, wipes, spot removal,
counterspells, combo hazard) with hand-picked parameters, not real decklists.
"""
import random, statistics, sys
from collections import Counter, defaultdict

# name: (mv, type, tags)
C = {}
def card(name, mv, typ, *tags):
    C[name] = (mv, typ, set(tags))

for n in ["Command Tower","Path of Ancestry","Karn's Bastion","Raugrin Triome","Mystic Monastery",
          "Steam Vents","Hallowed Fountain","Sacred Foundry","Spirebluff Canal","Seachrome Coast",
          "Inspiring Vantage","Sulfur Falls","Glacial Fortress","Clifftop Retreat","Shivan Reef",
          "Adarkar Wastes","Battlefield Forge","Riverpyre Verge","Floodfarm Verge","Reliquary Tower"]:
    card(n, 0, "land")
LANDS_BASIC = 13

card("Sol Ring",1,"rock","mana2"); card("Arcane Signet",2,"rock","mana1")
card("Talisman of Creativity",2,"rock","mana1"); card("Talisman of Progress",2,"rock","mana1")
card("Izzet Signet",2,"rock","mana1"); card("Mindsplice Apparatus",4,"art","mindsplice")      # Oracle {3}{U} = 4
card("Skullclamp",1,"art","clamp")
# extra turns
card("Beacon of Tomorrows",8,"sorc","xturn","beacon"); card("Alchemist's Gambit",7,"sorc","xturn")
card("Time Warp",5,"sorc","xturn"); card("Ral Zarek",4,"pw","ralzarek")
# copy
card("Jin-Gitaxias, Progress Tyrant",7,"creature","jin"); card("Reverberate",2,"inst","copy")
card("Dualcaster Mage",3,"creature","copy","flashcopy"); card("Thousand-Year Storm",6,"ench","tys")
card("Expansion // Explosion",2,"inst","copy","expansion"); card("Arcane Bombardment",6,"ench","bombard")
card("Ral, Storm Conduit",4,"pw","ralsc")
# copy payoffs
card("Veyran, Voice of Duality",3,"creature","veyran"); card("Archmage Emeritus",4,"creature","archmage")
card("Storm-Kiln Artist",4,"creature","stormkiln")
# token makers / multipliers
card("Young Pyromancer",2,"creature","pyro"); card("Third Path Iconoclast",2,"creature","icon")
card("Monastery Mentor",3,"creature","mentor"); card("Talrand, Sky Summoner",4,"creature","talrand")
card("Mondrak, Glory Dominus",4,"creature","doubler"); card("Anointed Procession",4,"ench","doubler")
card("Intangible Virtue",2,"ench","virtue"); card("Cathars' Crusade",5,"ench","crusade")
# damage
card("Impact Tremors",2,"ench","tremors"); card("Warleader's Call",3,"ench","tremors","anthem")
card("Goblin Bombardment",2,"ench","gobbomb"); card("Hellrider",4,"creature","hellrider")
card("Akroma's Will",4,"inst","protect","akroma"); card("Crackle with Power",2,"sorc","crackle")   # {X}{X}{X}{R}{R}: MV 2 in hand/library (X=0), pays 3X+2 (see Game.cast)
card("Reverse the Sands",8,"sorc","sands"); card("Deflecting Palm",2,"inst","redirect")
card("Reflect Damage",5,"inst","redirect"); card("Blue Sun's Twilight",2,"sorc","bluesun")
# mana / treasure
card("Mystical Tutor",1,"inst","tutor"); card("Big Score",4,"inst","bigscore")
card("Brass's Bounty",7,"sorc","brass")
# draw
card("Rhystic Study",3,"ench","rhystic"); card("Mystic Remora",1,"ench","remora")
card("Kindred Discovery",5,"ench","kindred"); card("Mentor of the Meek",3,"creature","meek")
for n in ["Brainstorm","Ponder","Preordain"]: card(n,1,"inst" if n=="Brainstorm" else "sorc","cantrip")
card("Fact or Fiction",4,"inst","fof"); card("Experimental Augury",2,"inst","cantrip","prolif")
# counters
card("Counterspell",2,"inst","counter"); card("Arcane Denial",2,"inst","counter")
card("Fierce Guardianship",3,"inst","counter","fierce"); card("Dovin's Veto",2,"inst","counter")
card("An Offer You Can't Refuse",1,"inst","counter")
# protection
card("Boros Charm",2,"inst","protect"); card("Flawless Maneuver",3,"inst","protect","flawless")
card("Clever Concealment",4,"inst","protect","convoke"); card("Guardian of Faith",3,"creature","protect","guardian")
card("Slip Out the Back",1,"inst","slip")
# removal
for n,mv in [("Swords to Plowshares",1),("Path to Exile",1),("Chaos Warp",3),("Wear // Tear",2),("Fateful Absence",2)]:
    card(n,mv,"inst","removal")

DECK = [n for n in C] + ["Basic"] * LANDS_BASIC
C["Basic"] = (0, "land", set())
assert len(DECK) == 99, len(DECK)
C["Kykar"] = (4, "creature", set())
card("Ghostly Prison",3,"ench","prison"); card("Propaganda",3,"ench","prison")
card("Temporal Manipulation",5,"sorc","xturn"); card("Temporal Mastery",7,"sorc","xturn","miracle")
card("Mind Stone",2,"rock","mana1"); card("Fellwar Stone",2,"rock","mana1")
card("Saheeli, Sublime Artificer",2,"pw","saheeli"); card("Electrostatic Field",2,"creature","efield")
card("Firebrand Archer",2,"creature","archer")
card("Esper Sentinel",1,"art","sentinel"); card("Tocasia's Welcome",3,"ench","tocasia")
card("Niv-Mizzet, Parun",6,"creature","niv")
card("Idyllic Tutor",3,"sorc","tutor_ench"); card("Solve the Equation",3,"sorc","tutor_spell")
card("Merchant Scroll",2,"sorc","tutor_blue")
BASE_DECK = DECK[:]
def build(adds=(), cuts=()):
    d = BASE_DECK[:]
    for c in cuts: d.remove(c)
    d += list(adds); assert len(d) == 99, len(d); return d

SPELL = ("inst", "sorc")
FLOOR = {}      # card name -> number of coloured pips (cost reducers that only take generic mana cannot go below this)
try:
    import json as _fl_json, re as _fl_re, os as _fl_os
    for _n, _v in _fl_json.load(open(_fl_os.path.join(_fl_os.path.dirname(_fl_os.path.abspath(__file__)) if "__file__" in globals() else ".", "kykar_colors.json"), encoding="utf8")).items():
        FLOOR[_n] = max(1, sum(1 for _t in _fl_re.findall(r"\{([^}]*)\}", _v.get("mana_cost", "")) if not (_t.isdigit() or _t == "X")))
    FLOOR["Kykar"] = FLOOR.get("Kykar, Wind's Fury", 1)
except Exception:
    pass
TOKEN_ENGINE_TAGS = {"pyro","icon","mentor","talrand"}

# ---------------- opponents ----------------
ARCH = {
    # early growth, late growth, evasive share, our fliers blocked, wipe, removal, counter, combo, combo from turn
    "Edgar Markov":        dict(g1=2.0, g2=3.2, ev=.25, fb=.15, wipe=.015, rem=.12, ctr=.00, combo=.00, ct=99, gain=1),
    "The Ur-Dragon":       dict(g1=0.8, g2=4.5, ev=.85, fb=.45, wipe=.02,  rem=.10, ctr=.03, combo=.02, ct=9,  gain=0),
    "Atraxa, Praetors' Voice": dict(g1=1.0, g2=2.5, ev=.40, fb=.25, wipe=.06, rem=.18, ctr=.10, combo=.03, ct=8, gain=0),
    "Yuriko, the Tiger's Shadow": dict(g1=1.5, g2=2.2, ev=.85, fb=.20, wipe=.02, rem=.15, ctr=.12, combo=.02, ct=9, gain=0, burn=3),
    "Krenko, Mob Boss":    dict(g1=1.0, g2=1.8, ev=.05, fb=.05, wipe=.02,  rem=.10, ctr=.00, combo=.03, ct=7,  gain=0, exp=.25),
}

class Opp:
    def __init__(s, name, strength):
        s.name, s.a, s.k = name, ARCH[name], strength
        s.life, s.P, s.alive = 40, 0.0, True

class Game:
    def __init__(s, pod, strength=1.0, goldfish=False, rng=None, deck=None):
        s.r = rng or random.Random()
        s.goldfish = goldfish
        s.opps = [Opp(n, strength) for n in pod]
        lib = (deck or DECK)[:]; s.r.shuffle(lib); s.lib = lib
        s.miracle = False; s.tocasia_used = False
        s.hand, s.gy, s.bf = [], [], Counter()
        s.life = 40; s.lands = 0; s.rock = 0; s.treas = 0; s.oil = 0
        s.kykar = False; s.tax = 0; s.kykar_turn = None
        s.fly = [0, 0.0]; s.gr = [0, 0.0]     # ready: count, base power
        s.sfly = [0, 0.0]; s.sgr = [0, 0.0]   # summoning sick
        s.bonus = 0.0                        # Cathars' counters per creature (approx)
        s.remora_age = 0; s.ralz = 0; s.ralsc = 0; s.ralsc_copy = False
        s.pool = 0; s.turn = 0; s.round = 0; s.xturns = 0
        s.bomb_pool = []; s.spells_this_turn = 0; s.jin_used = False
        s.enter_small = 0; s.dmg = Counter(); s.result = None; s.cause = None
        s.wipes = 0; s.wipes_saved = 0; s.sands = 0; s.redirects = 0; s.countered = False; s.engine_turn = None; s.kd_draws = 0
        for _ in range(7): s.draw()
        s.mulligan()

    # ---------- basics ----------
    def draw(s, n=1):
        for _ in range(int(n)):
            if not s.lib:
                s.result, s.cause = "loss", "decked"; return
            s.hand.append(s.lib.pop())
            if s.bf["Niv-Mizzet, Parun"] and s.opps:
                t = s.target()
                if t: s.hurt(t, 1, "niv")
    def mulligan(s):
        lands = sum(1 for c in s.hand if C[c][1] == "land")
        if lands < 2 or lands > 5:   # one free mulligan (commander), then keep
            s.lib += s.hand; s.hand = []; s.r.shuffle(s.lib); s.draw(7)
    def alive_opps(s): return [o for o in s.opps if o.alive]
    def has(s, tag): return any(tag in C[n][2] and k for n, k in s.bf.items())
    def mult(s): return (2 if s.bf["Mondrak, Glory Dominus"] else 1) * (2 if s.bf["Anointed Procession"] else 1)
    def creatures(s): return s.fly[0] + s.gr[0] + s.sfly[0] + s.sgr[0]

    def hurt(s, o, x, src):
        if not o.alive or x <= 0: return
        o.life -= x; s.dmg[src] += x
        if o.life <= 0: o.alive = False
        if not s.alive_opps() and s.result is None: s.result = "win"
    def hurt_all(s, x, src):
        for o in s.alive_opps(): s.hurt(o, x, src)

    # ---------- tokens ----------
    def tokens(s, n, power, fly):
        n *= s.mult()
        if n <= 0: return
        bucket = s.sfly if fly else s.sgr
        bucket[0] += n; bucket[1] += n * power
        if s.bf["Cathars' Crusade"]:
            c0 = s.creatures() - n
            s.bonus += n * 1.0                  # each creature already there gets +n
            s.bonus = min(s.bonus, 30)
        t = (1 if s.bf["Impact Tremors"] else 0) + (1 if s.bf["Warleader's Call"] else 0)
        if t: s.hurt_all(n * t, "tremors")
        s.enter_small += n
        if s.bf["Tocasia's Welcome"] and not s.tocasia_used:
            s.tocasia_used = True; s.draw(1)
        if fly and power == 1 and s.bf["Kindred Discovery"]:   # Spirits
            d = min(n, max(0, 3 - s.kd_draws)); s.kd_draws += d; s.draw(d)
    def treasure(s, n): s.treas += n * s.mult()
    def monks(s, n):
        """Monastery Mentor's Monk tokens (1/1 prowess): counted so combat can add prowess (kykar_fx.fx_combat)"""
        b = s.creatures(); s.tokens(n, 1, False); s.fx_monks = getattr(s, "fx_monks", 0) + max(0, s.creatures() - b)

    # ---------- mana ----------
    def avail(s, sac_ok=False):
        return s.pool + s.treas + ((s.fly[0] + s.sfly[0]) if (sac_ok and s.kykar) else 0)
    def pay(s, x, sac_ok=False):
        if x > s.avail(sac_ok): return False
        a = min(s.pool, x); s.pool -= a; x -= a
        b = min(s.treas, x); s.treas -= b; x -= b
        while x > 0:   # sacrifice Spirits for R
            # a sacrificed Spirit takes its +1/+1 counters (Cathars' Crusade) with it: remove the bucket's AVERAGE power, not a flat 1
            b = s.sfly if s.sfly[0] else s.fly
            if b[0] <= 0: break
            avg = b[1] / b[0]; b[0] -= 1; b[1] = max(0.0, b[1] - avg) if b[0] else 0.0
            x -= 1
        return True
    def cost(s, name):
        mv, typ, tags = C[name]
        if name == "Kykar": return 4 + s.tax
        if name == "Temporal Mastery" and s.miracle: return 2
        if typ in SPELL and s.bf["Mindsplice Apparatus"]:
            mv = max(FLOOR.get(name, 1), mv - s.oil)          # "{1} less" only removes GENERIC mana: never below the coloured pips (FLOOR filled from kykar_colors.json by kykar_fx.py)
        return mv

    # ---------- spell triggers ----------
    def on_cast(s, name, copy=False):
        typ = C[name][1]
        spell = typ in SPELL
        noncre = typ != "creature"
        v = 2 if (spell and s.bf["Veyran, Voice of Duality"]) else 1
        if not copy and noncre:
            if s.kykar: s.tokens(v, 1, True)
            if s.bf["Third Path Iconoclast"]: s.tokens(v * s.bf["Third Path Iconoclast"], 1, False)
            if s.bf["Monastery Mentor"]: s.monks(v)
            if s.bf["Saheeli, Sublime Artificer"]: s.tokens(v, 1, False)
            if s.bf["Firebrand Archer"]: s.hurt_all(v, "pingers")
        if spell:
            if not copy:
                if s.bf["Young Pyromancer"]: s.tokens(v, 1, False)
                if s.bf["Niv-Mizzet, Parun"]: s.draw(v)
                if s.bf["Talrand, Sky Summoner"]: s.tokens(v, 2, True)
                s.spells_this_turn += 1
            if s.bf["Archmage Emeritus"]: s.draw(v)
            if s.bf["Electrostatic Field"] and not copy: s.hurt_all(v, "pingers")
            if s.bf["Storm-Kiln Artist"]: s.treasure(v)
            if s.ralsc:
                tgt = s.target()
                if tgt: s.hurt(tgt, v, "ral")

    def resolve(s, name, copy=False):
        tags = C[name][2]
        if "xturn" in tags: s.pending_x += 1
        if "cantrip" in tags: s.draw(1)
        if "fof" in tags: s.draw(s.r.choice([2, 3]))
        if "bigscore" in tags:
            s.discard_worst(); s.draw(2); s.treasure(2)
        if "brass" in tags: s.treasure(s.lands)
        if "crackle" in tags: pass   # handled at cast time (X)

    def counter_check(s, name):
        """Opponents' counterspells and Jin-style taxes on our key spells."""
        if s.goldfish: return False
        tags = C[name][2]
        if not (tags & {"xturn","jin","tys","bombard","crackle","sands","doubler","approach"}): return False
        p = 1.0
        for o in s.alive_opps(): p *= (1 - o.a["ctr"] * o.k)
        return s.r.random() > p

    def cast(s, name, sac_ok=False, x=0):
        c = s.cost(name) + (3 * x if "crackle" in C[name][2] else x)     # Crackle with Power {X}{X}{X}{R}{R}: 3X + 2
        if not s.pay(c, sac_ok): return False
        if name != "Kykar": s.hand.remove(name)
        typ, tags = C[name][1], C[name][2]
        if name == "Kykar":
            s.on_cast(name)
            s.kykar = True; s.kykar_turn = s.kykar_turn or s.turn
            return True
        s.on_cast(name)
        s.countered = False
        if s.counter_check(name):
            s.countered = True; s.to_gy(name); return True
        copies = 0
        if typ in SPELL or typ in ("art", "rock"):
            if s.bf["Jin-Gitaxias, Progress Tyrant"] and not s.jin_used:
                s.jin_used = True; copies += 1
        if typ in SPELL:
            if s.bf["Thousand-Year Storm"]: copies += s.spells_this_turn - 1
            if s.ralsc_copy: s.ralsc_copy = False; copies += 1
            # hold-up copy spells: copy our extra turns / finishers
            if tags & {"xturn","crackle","bigscore","brass","fof","capstone","burndown","iter","ritual"}:
                for cp in ("Reverberate","Dualcaster Mage","Expansion // Explosion"):
                    if cp in s.hand and (cp != "Expansion // Explosion" or C[name][0] <= 4) \
                            and s.avail(True) >= s.cost(cp):
                        s.pay(s.cost(cp), True); s.hand.remove(cp); s.on_cast(cp)
                        if cp == "Dualcaster Mage": s.bf[cp] += 1
                        else: s.to_gy(cp)
                        copies += 1
                        break
        if "crackle" in tags:
            for _ in range(1 + copies): s.crackle(x)
            s.to_gy(name); return True
        if typ in SPELL:
            for _ in range(1 + copies):
                if _ > 0: s.on_cast(name, copy=True)
                s.resolve(name, copy=(_ > 0))        # copies are not cards (Approach must not go to the library twice)
        if typ in SPELL:
            if s.bf["Arcane Bombardment"] and s.spells_this_turn == 1:
                s.bombardment()
            if "beacon" in tags: s.lib.append(name); s.r.shuffle(s.lib)
            else: s.to_gy(name)
        else:
            for _ in range(1 + copies):
                s.bf[name] += 1
                s.enter_permanent(name)
        return True

    def bombardment(s):
        pool = [g for g in s.gy if C[g][1] in SPELL]
        if pool:
            g = s.r.choice(pool); s.gy.remove(g); s.bomb_pool.append(g)
        for g in list(s.bomb_pool):
            s.on_cast(g)               # copies are cast: they trigger Kykar etc.
            if "crackle" in C[g][2]: s.crackle(0); continue        # free cast: X = 0 -> no damage
            s.resolve(g)

    def crackle(s, x):
        tg = sorted(s.alive_opps(), key=lambda o: o.life)[:x]
        for o in tg: s.hurt(o, 5 * x, "crackle")

    def to_gy(s, name): s.gy.append(name)
    def discard_worst(s):
        if not s.hand: return
        lands = [c for c in s.hand if C[c][1] == "land"]
        c = lands[0] if lands and s.lands >= 5 else min(s.hand, key=lambda c: VALUE.get(c, 1))
        s.hand.remove(c); s.to_gy(c)

    def enter_permanent(s, name):
        tags = C[name][2]
        if "mana2" in tags: s.rock += 2; s.pool += 2 if name == "Sol Ring" else 0
        if "mana1" in tags:
            s.rock += 1
            # Signets/Talismans/Thought Vessel/Stones enter untapped (artifacts have no summoning sickness): usable the turn they land.
            # Izzet Signet is {1},{T}: add {U}{R} = net +1 and needs 1 spare mana.
            if name == "Izzet Signet": s.pool += 1 if s.pool >= 1 else 0
            else: s.pool += 1
        if "remora" in tags: s.remora_age = 0
        if "ralzarek" in tags: s.ralz = 4
        if "ralsc" in tags: s.ralsc = 4
        if C[name][1] == "creature":
            s.gr[0] += 0  # engine creatures are counted separately; tokens drive combat
        if s.engine_turn is None and s.kykar and (tags & {"tremors","doubler","veyran","bombard","tys","jin","kindred","hellrider","archer","efield","saheeli","pyro","icon","mentor","talrand"}):
            s.engine_turn = s.turn

    # ---------- targeting ----------
    def target(s):
        al = s.alive_opps()
        if not al: return None
        big = max(al, key=lambda o: o.P)
        if big.P >= 25: return big
        return min(al, key=lambda o: o.life)

    # ---------- our turn ----------
    def play_land(s):
        """land drop (kykar_fg.py replaces this with the Forge-script rules: enter tapped, check lands, shocks, colours)"""
        for c in s.hand:
            if C[c][1] == "land":
                s.hand.remove(c); s.lands += 1; s.pool += 1; break
    def colors_ok(s, name, sac_ok=False):
        """can the coloured pips of `name` be paid? (colour-blind here; kykar_fg.py overrides)"""
        return True
    clamp_end = True       # legacy end-step Skullclamp loop (kykar_fg.py turns it off: kykar_fx.fx_main already spends the mana in the main phase)
    def rhystic(s, o):
        """Rhystic Study: draw when an opponent casts a spell and does not pay {1}. Flat 45% per opponent turn here (kykar_fg.py: per-spell model)."""
        if s.bf["Rhystic Study"] and s.r.random() < .45: s.draw()
    def our_turn(s):
        s.turn += 1
        s.tocasia_used = False
        s.jin_used = False; s.spells_this_turn = 0; s.kd_draws = 0; s.enter_small = 0
        s.pending_x = 0
        # untap
        s.fly = [s.fly[0] + s.sfly[0], s.fly[1] + s.sfly[1]]; s.sfly = [0, 0.0]
        s.gr = [s.gr[0] + s.sgr[0], s.gr[1] + s.sgr[1]]; s.sgr = [0, 0.0]
        if s.bf["Mindsplice Apparatus"]: s.oil += 1
        s.pool = s.lands + s.rock
        if s.bf["Mystic Remora"]:
            s.remora_age += 1
            if s.remora_age > 3: s.bf["Mystic Remora"] = 0; s.to_gy("Mystic Remora")
            else: s.pool -= min(s.pool, s.remora_age)
        s.miracle = False
        if s.turn > 1 or s.r.random() < FIRST_DRAW:       # RR fix draw1 (2026-12-29d): every player draws on its first turn in Commander; kykar_rr.py sets FIRST_DRAW = 1.0 (the .75 is the old behaviour, RR_OFF=draw1)
            s.draw()
            if s.hand and s.hand[-1] == "Temporal Mastery": s.miracle = True
        if s.result: return
        # land
        s.play_land()
        if s.ralz:
            s.pool += 1; s.ralz += 1
            if s.ralz >= 7:
                s.ralz = 0; s.bf["Ral Zarek"] = 0; s.to_gy("Ral Zarek")
                s.pending_x += sum(s.r.random() < .5 for _ in range(5))
        s.ralsc_copy = False          # "-2: when you next cast an instant or sorcery THIS TURN" expires at end of turn
        if s.ralsc:
            # Ral, Storm Conduit: ONE loyalty ability per turn. -2 (copy the next instant/sorcery) only with 4+ loyalty and a copy-worthy spell in hand, else +2 (scry 1).
            if s.ralsc >= 4 and any(C[c][2] & {"xturn","crackle","bigscore","brass","fof","capstone","burndown","iter","ritual"} for c in s.hand): s.ralsc -= 2; s.ralsc_copy = True
            else: s.ralsc += 2
        s.main_phase()
        if s.result: return
        s.combat()
        if s.result: return
        s.end_step()

    def main_phase(s):
        s.kykar_ready = s.kykar
        if NULL: return
        progress = True
        while progress and not s.result:
            progress = False
            # lethal checks first
            if s.try_finish(): progress = True; continue
            low = LOWPROFILE and s.turn < 6 and not any(C[c][2] & {"protect","counter"} for c in s.hand)
            if not s.kykar and s.avail() >= 4 + s.tax and not low and s.colors_ok("Kykar"):
                s.cast("Kykar"); progress = True; continue
            reserve = s.reserve()
            for name in sorted(sorted(set(s.hand)), key=lambda c: PRIO.get(c, 99)):      # POL: sorted() first = same tie-break order in every Python process (was set order = depends on PYTHONHASHSEED)
                if C[name][1] == "land": continue
                if not s.wants(name): continue
                if low and C[name][2] & {"pyro","icon","mentor","talrand","doubler","tremors","hellrider"}: continue
                need = s.cost(name)
                high = PRIO.get(name, 99) < 40
                sac = name in SAC_OK
                room = s.avail(sac) - (0 if high else reserve)
                if need <= room and s.colors_ok(name, sac):
                    if s.cast(name, sac_ok=sac):
                        progress = True; break

    def reserve(s):
        if s.goldfish or s.turn < 4: return 0
        held = [c for c in s.hand if C[c][2] & {"counter","protect","redirect","slip"}]
        if not held: return 0
        if s.kykar and any(c in ("Fierce Guardianship","Flawless Maneuver") for c in held): return 0
        return min(s.cost(c) for c in held)

    def wants(s, name):
        tags = C[name][2]; typ = C[name][1]
        if tags & {"counter","protect","redirect","slip"}: return False   # held for opponents' turns
        if "copy" in tags and "flashcopy" not in tags: return False       # held to copy key spells
        if name == "Dualcaster Mage": return False
        if "removal" in tags:
            return not s.goldfish and any(o.P >= 10 for o in s.alive_opps())
        if "crackle" in tags or "sands" in tags: return False             # handled in try_finish
        if "bluesun" in tags: return not s.goldfish and s.avail() >= 7 and any(o.P >= 10 for o in s.alive_opps())
        if "brass" in tags: return s.lands >= 5
        if "remora" in tags: return s.turn <= 4
        if "tutor" in tags: return True
        if "xturn" in tags: return s.kykar or s.creatures() >= 3 or s.turn >= 7
        if "gobbomb" in tags: return s.creatures() >= 2
        if "clamp" in tags: return s.kykar or s.creatures() > 0
        return True

    def try_finish(s):
        al = s.alive_opps()
        if not al: return False
        # Crackle with Power: X targets, 5X damage each; cast when it kills someone
        if "Crackle with Power" in s.hand:
            m = s.avail(True) - s.cost("Crackle with Power")     # cost() = 2 ({R}{R}); each X costs 3
            best = (0, 0)
            for x in range(1, max(0, m) // 3 + 1):
                tg = sorted(al, key=lambda o: o.life)[:x]
                kills = sum(o.life <= 5 * x for o in tg)
                if kills > best[0]: best = (kills, x)
            if best[0] and s.colors_ok("Crackle with Power", True):
                if s.cast("Crackle with Power", sac_ok=True, x=best[1]): return True        # (a refused cast, e.g. no RR, must not loop the main phase)
        # Explosion: X damage + draw X
        if "Expansion // Explosion" in s.hand:
            m = s.avail(True) - 4
            weakest = min(al, key=lambda o: o.life)
            if m >= 6 or (m >= 1 and weakest.life <= m):
                s.pay(4 + m, True); s.hand.remove("Expansion // Explosion"); s.on_cast("Expansion // Explosion")
                s.hurt(weakest, m, "explosion"); s.draw(min(m, 4)); s.to_gy("Expansion // Explosion")
                return True
        # Reverse the Sands when behind
        if "Reverse the Sands" in s.hand and not s.goldfish:
            hi = max(al, key=lambda o: o.life)
            if s.life <= 15 and hi.life >= s.life + 15 and s.avail(True) >= s.cost("Reverse the Sands") and s.cast("Reverse the Sands", sac_ok=True):
                if not s.countered:
                    s.life, hi.life = hi.life, s.life; s.sands += 1
                return True
        # Mystical Tutor: fetch the best spell
        return False

    def combat(s):
        tgt = s.target()
        if not tgt: return
        anth = (1 if s.bf["Intangible Virtue"] else 0) + (1 if s.bf["Warleader's Call"] else 0) + s.bonus
        n_fly, p_fly = s.fly[0], s.fly[1] + s.fly[0] * anth
        if s.kykar and s.kykar_ready: n_fly += 1; p_fly += 3
        n_gr, p_gr = s.gr[0], s.gr[1] + s.gr[0] * anth
        attackers = n_fly
        fb = 0 if s.goldfish else tgt.a["fb"]
        dmg = p_fly * (1 - fb)
        if s.bf["Akroma's Will"] or False: pass
        send_ground = s.goldfish or tgt.P * tgt.k < p_gr * 0.5
        if send_ground:
            attackers += n_gr
            dmg += p_gr * (1 if s.goldfish else max(0.2, 1 - tgt.P / (p_gr + 1)))
        if s.bf["Hellrider"]: s.hurt(tgt, attackers, "hellrider")
        if s.bf["Kindred Discovery"] and n_fly:
            d = min(n_fly, 4); s.draw(d)
        s.hurt(tgt, dmg, "combat")
        if not s.goldfish:
            lost = int(round(n_fly * fb * 0.4))
            if lost and s.fly[0]:
                avgp = s.fly[1] / s.fly[0]; s.fly[0] -= lost; s.fly[1] -= lost * avgp
        # Goblin Bombardment to finish someone
        if s.bf["Goblin Bombardment"]:
            n = s.creatures()
            for o in sorted(s.alive_opps(), key=lambda o: o.life):
                if o.life <= n - 2:
                    k = int(o.life) + 1; s.sac_tokens(k); s.hurt(o, k, "bombardment"); n -= k

    def sac_tokens(s, k):
        for b in (s.sgr, s.gr, s.sfly, s.fly):
            while k and b[0]:
                avgp = b[1] / b[0]; b[0] -= 1; b[1] -= avgp; k -= 1

    def end_step(s):
        # Mentor of the Meek / Skullclamp with leftover mana
        if s.bf["Mentor of the Meek"]:
            d = min(s.enter_small, s.pool, 3); s.pool -= d; s.draw(d)
        if s.bf["Skullclamp"] and s.clamp_end:
            for _ in range(2):
                if s.pool >= 1 and s.creatures() > 2 and len(s.hand) < 6:
                    s.pool -= 1; s.sac_tokens(1); s.draw(2)
        while len(s.hand) > 7 and not s.bf["Reliquary Tower"]:
            s.discard_worst()
        s.open_mana = s.pool + s.treas

    # ---------- interaction on opponents' turns ----------
    def answer(s, kind, spell=True):
        """kind: 'wipe' | 'removal' | 'combo'. Returns True if we stopped it."""
        free = s.kykar
        opts = []
        if kind == "wipe":
            opts = ["Flawless Maneuver", "Fierce Guardianship", "Clever Concealment", "Boros Charm",
                    "Akroma's Will", "Guardian of Faith", "An Offer You Can't Refuse", "Counterspell",
                    "Arcane Denial", "Dovin's Veto"]
        elif kind == "removal":
            opts = ["Slip Out the Back", "Fierce Guardianship", "An Offer You Can't Refuse", "Counterspell",
                    "Arcane Denial", "Dovin's Veto"]
        else:
            opts = ["Fierce Guardianship", "An Offer You Can't Refuse", "Counterspell", "Arcane Denial", "Dovin's Veto"]
        for c in opts:
            if c not in s.hand: continue
            cost = s.cost(c)
            if c in ("Flawless Maneuver", "Fierce Guardianship") and free: cost = 0
            if c == "Clever Concealment": cost = max(0, cost - s.creatures())
            if cost <= s.open_mana:
                s.open_mana -= cost
                s.hand.remove(c); s.to_gy(c)
                if c == "Guardian of Faith": s.bf[c] += 1
                return c
        return None

    def wipe(s):
        """Returns 'countered' (nobody's board dies), 'protected' (ours survives) or None."""
        s.wipes += 1
        c = s.answer("wipe")
        if c: 
            s.wipes_saved += 1
            return "countered" if "counter" in C[c][2] else "protected"
        s.fly = [0, 0.0]; s.gr = [0, 0.0]; s.sfly = [0, 0.0]; s.sgr = [0, 0.0]; s.bonus = 0
        for n in list(s.bf):
            if C[n][1] == "creature" and s.bf[n]:
                s.bf[n] = 0; s.to_gy(n)
        if s.kykar: s.kykar = False; s.tax += 2
        return None

    def removal(s):
        if s.answer("removal"): return
        if s.kykar: s.kykar = False; s.tax += 2; return
        for n in ["Veyran, Voice of Duality","Jin-Gitaxias, Progress Tyrant","Mondrak, Glory Dominus",
                  "Impact Tremors","Warleader's Call","Anointed Procession","Arcane Bombardment",
                  "Thousand-Year Storm","Hellrider","Talrand, Sky Summoner","Rhystic Study"]:
            if s.bf[n]: s.bf[n] = 0; s.to_gy(n); return

    def opp_turn(s, o):
        a = o.a; t = s.round
        g = (a["g1"] if t <= 3 else a["g2"]) * o.k
        if "exp" in a and t >= 4: g += a["exp"] * o.P
        o.P = min(60, o.P + max(0, s.r.gauss(g, g * .4)))
        o.life += a["gain"] * (1 if t >= 3 else 0)
        # Rhystic / Remora draws for us during their turn
        s.rhystic(o)
        if s.bf["Mystic Remora"] and s.r.random() < .7: s.draw()
        if s.bf["Esper Sentinel"] and s.r.random() < (.55 if t <= 5 else .3): s.draw()
        s.tocasia_used = False
        if s.result: return
        jin = s.bf["Jin-Gitaxias, Progress Tyrant"]
        # board wipe
        if t >= 5 and s.r.random() < a["wipe"] * o.k:
            if not (jin and s.r.random() < .6):
                if s.wipe() != "countered":
                    for p in s.alive_opps(): p.P *= (.4 if p is o else .15)
        # spot removal at us (weighted by our threat)
        threat = s.creatures() + 5 * s.kykar
        if threat and s.r.random() < a["rem"] * o.k * min(1.5, .5 + threat / 10):
            if not (jin and s.r.random() < .6): s.removal()
        # combo / big turn
        if t >= a["ct"] and s.r.random() < a["combo"] * o.k:
            stopped = (jin and s.r.random() < .6) or s.answer("combo") or s.r.random() < .4
            if not stopped:
                s.result, s.cause = "loss", f"combo:{o.name}"; return
        # attack
        others = [("me", None)] + [("o", p) for p in s.alive_opps() if p is not o]
        my_threat = 1 + .08 * (s.fly[1] + s.gr[1] + 3 * s.kykar) if FAIR else             1 + .12 * (s.fly[1] + s.gr[1] + s.creatures() * 0.5) + (3 if s.kykar else 0)
        weights = [my_threat] + [1 + .08 * p.P for _, p in others[1:]]
        weights[0] *= .7 ** (s.bf["Ghostly Prison"] + s.bf["Propaganda"])
        kind, p = s.r.choices(others, weights)[0]
        swing = o.P * s.r.uniform(.5, .9)
        prisons = s.bf["Ghostly Prison"] + s.bf["Propaganda"]
        if "burn" in a and t >= 4: swing += a["burn"] * o.k
        if kind == "me":
            swing *= (.6 if t <= 8 else .75) ** prisons
            evasive = swing * a["ev"]; ground = swing - evasive
            blockers = s.gr[0] + s.sgr[0] + (s.fly[0] + s.sfly[0]) * .5 + 2 * s.bf["Electrostatic Field"]
            ground = max(0, ground - blockers * 2.0)
            evasive = max(0, evasive - (s.fly[0] + s.sfly[0]) * 1.0)
            dmg = evasive + ground
            if dmg >= 8 or dmg >= s.life:
                for c in ("Deflecting Palm", "Reflect Damage"):
                    if c in s.hand and s.cost(c) <= s.open_mana:
                        s.open_mana -= s.cost(c); s.hand.remove(c); s.to_gy(c)
                        s.hurt(o, dmg, "redirect"); s.redirects += 1; dmg = 0; break
            s.life -= dmg
            if s.life <= 0: s.result, s.cause = "loss", f"combat:{o.name}"
        else:
            p.life -= swing * .6
            if p.life <= 0: p.alive = False
            if not s.alive_opps(): s.result = "win"

    # ---------- game loop ----------
    def play(s, max_rounds=25):
        seat = s.r.randrange(4)
        order = ["me"] + list(range(3)); order = order[seat:] + order[:seat]
        s.open_mana = 0
        while s.round < max_rounds and s.result is None:
            s.round += 1
            for who in order:
                if s.result: break
                if who == "me":
                    s.our_turn()
                    while s.result is None and s.pending_x > 0:
                        s.xturns += 1
                        px = s.pending_x - 1
                        s.our_turn(); s.pending_x += px
                elif s.opps[who].alive and not s.goldfish:
                    s.opp_turn(s.opps[who])
        if s.result is None: s.result, s.cause = "timeout", "timeout"
        return s

FIRST_DRAW = .75
FAIR = False
LOWPROFILE = False
NULL = False
PRIO = {
    "Sol Ring": 1, "Arcane Signet": 2, "Talisman of Creativity": 2, "Talisman of Progress": 2, "Izzet Signet": 3,
    "Mystic Remora": 4, "Rhystic Study": 5, "Veyran, Voice of Duality": 10, "Impact Tremors": 11,
    "Warleader's Call": 11, "Mondrak, Glory Dominus": 12, "Anointed Procession": 12,
    "Arcane Bombardment": 13, "Jin-Gitaxias, Progress Tyrant": 14, "Thousand-Year Storm": 15,
    "Young Pyromancer": 16, "Third Path Iconoclast": 16, "Monastery Mentor": 16, "Talrand, Sky Summoner": 17,
    "Skullclamp": 18, "Mentor of the Meek": 19, "Kindred Discovery": 19, "Storm-Kiln Artist": 20,
    "Archmage Emeritus": 20, "Hellrider": 21, "Intangible Virtue": 22, "Cathars' Crusade": 23,
    "Goblin Bombardment": 24, "Mindsplice Apparatus": 25, "Ral, Storm Conduit": 26, "Ral Zarek": 26,
    "Ghostly Prison": 9, "Propaganda": 9, "Saheeli, Sublime Artificer": 15, "Electrostatic Field": 15,
    "Firebrand Archer": 15, "Mind Stone": 2, "Fellwar Stone": 2,
    "Temporal Manipulation": 30, "Temporal Mastery": 30,
    "Esper Sentinel": 3, "Tocasia's Welcome": 18, "Niv-Mizzet, Parun": 20,
    "Idyllic Tutor": 26, "Solve the Equation": 35, "Merchant Scroll": 35,
    "Time Warp": 30, "Alchemist's Gambit": 31, "Beacon of Tomorrows": 32, "Blue Sun's Twilight": 33,
    "Big Score": 41, "Brass's Bounty": 42, "Fact or Fiction": 43, "Experimental Augury": 44,
    "Ponder": 45, "Preordain": 45, "Brainstorm": 46, "Mystical Tutor": 47,
    "Swords to Plowshares": 50, "Path to Exile": 50, "Fateful Absence": 51, "Wear // Tear": 52, "Chaos Warp": 53,
}
SAC_OK = {"Temporal Manipulation", "Temporal Mastery", "Time Warp", "Alchemist's Gambit", "Beacon of Tomorrows", "Jin-Gitaxias, Progress Tyrant",
          "Arcane Bombardment", "Thousand-Year Storm", "Mondrak, Glory Dominus", "Anointed Procession"}
VALUE = {c: 100 - p for c, p in PRIO.items()}

# Mystical Tutor: put the best spell for the situation on top (modeled as into hand)
_orig_resolve = Game.resolve
def _resolve(s, name, copy=False):
    _orig_resolve(s, name, copy)
    if "tutor" in C[name][2]:
        want = ["Time Warp", "Alchemist's Gambit", "Crackle with Power", "Big Score"] if s.kykar else ["Big Score", "Time Warp"]
        for w in want:
            if w in s.lib: s.lib.remove(w); s.hand.append(w); break
    tags = C[name][2]
    pick = None
    if "tutor_ench" in tags:
        pick = ["Arcane Bombardment", "Impact Tremors", "Anointed Procession", "Warleader's Call", "Rhystic Study", "Ghostly Prison"]
    if "tutor_spell" in tags:
        pick = ["Time Warp", "Temporal Manipulation", "Crackle with Power", "Big Score"]
    if "tutor_blue" in tags:
        pick = ["Mystical Tutor", "Fierce Guardianship", "Counterspell"]
    if pick:
        for w in pick:
            if w in s.lib and not s.bf[w]: s.lib.remove(w); s.hand.append(w); break
Game.resolve = _resolve

# ---------------- runner ----------------
def run(n, strength=1.0, goldfish=False, seed=1, pod=None, deck=None):
    rng = random.Random(seed)
    res = Counter(); causes = Counter(); win_turns = []; loss_turns = []; xt = []; ky = []; eng6 = 0
    dmg = Counter(); wipes = saved = 0; vs = defaultdict(lambda: [0, 0]); sands = red = 0
    names = list(ARCH)
    for i in range(n):
        p = pod or rng.sample(names, 3)
        g = Game(p, strength, goldfish, random.Random(rng.random()), deck).play()
        res[g.result] += 1; causes[g.cause] += 1
        if g.result == "win": win_turns.append(g.round)
        if g.result == "loss": loss_turns.append(g.round)
        xt.append(g.xturns); ky.append(g.kykar_turn or 99)
        if g.engine_turn and g.engine_turn <= 6: eng6 += 1
        dmg.update(g.dmg); wipes += g.wipes; saved += g.wipes_saved; sands += g.sands; red += g.redirects
        for o in p:
            vs[o][0] += 1; vs[o][1] += g.result == "win"
    return dict(n=n, res=res, causes=causes, win_turns=win_turns, loss_turns=loss_turns, xt=xt, ky=ky, eng6=eng6,
                dmg=dmg, wipes=wipes, saved=saved, vs=vs, sands=sands, red=red)

def report(title, r):
    n = r["n"]
    print(f"\n=== {title} ({n} games) ===")
    for k in ("win", "loss", "timeout"):
        print(f"  {k:8s} {100 * r['res'][k] / n:5.1f}%")
    if r["win_turns"]:
        wt = sorted(r["win_turns"])
        print(f"  win round: median {statistics.median(wt)}, 25%-75% {wt[len(wt)//4]}-{wt[3*len(wt)//4]}")
    if r["loss_turns"]:
        print(f"  loss round: median {statistics.median(r['loss_turns'])}")
    ky = [k for k in r["ky"] if k < 99]
    print(f"  Kykar cast: median our turn {statistics.median(ky) if ky else '-'}; engine online by turn 6: {100*r['eng6']/n:.0f}%")
    print(f"  extra turns per game: mean {statistics.mean(r['xt']):.2f}, games with >=1: {100*sum(x>0 for x in r['xt'])/n:.0f}%")
    tot = sum(r["dmg"].values()) or 1
    print("  damage share: " + ", ".join(f"{k} {100*v/tot:.0f}%" for k, v in r["dmg"].most_common()))
    if r["wipes"]:
        print(f"  wipes faced {r['wipes']/n:.2f}/game, survived with protection/counter {100*r['saved']/r['wipes']:.0f}%")
    print(f"  Reverse the Sands used in {100*r['sands']/n:.0f}% of games, damage redirected {r['red']/n:.2f}/game")
    losses = {k: v for k, v in r["causes"].items() if k and k not in ("timeout",)}
    if losses:
        print("  loss causes: " + ", ".join(f"{k} {100*v/n:.1f}%" for k, v in sorted(losses.items(), key=lambda kv: -kv[1])))
    if any(v[0] for v in r["vs"].values()):
        print("  win% in pods containing:")
        for o, (g, w) in sorted(r["vs"].items(), key=lambda kv: kv[1][1] / max(1, kv[1][0])):
            print(f"    {o:28s} {100*w/g:5.1f}%  ({g} games)")

V1 = (["Ghostly Prison", "Propaganda"], ["Brainstorm", "Dovin's Veto"])
V2 = (["Temporal Manipulation", "Temporal Mastery", "Mind Stone", "Fellwar Stone"],
      ["Beacon of Tomorrows", "Alchemist's Gambit", "Ponder", "Preordain"])
V3 = (["Saheeli, Sublime Artificer", "Electrostatic Field", "Firebrand Archer"],
      ["Cathars' Crusade", "Thousand-Year Storm", "Kindred Discovery"])
def combo(*vs): return (sum((v[0] for v in vs), []), sum((v[1] for v in vs), []))
def summary(label, r, g):
    n = r["n"]; w = 100 * r["res"]["win"] / n
    lt = statistics.median(r["loss_turns"]) if r["loss_turns"] else "-"
    gw = statistics.median(g["win_turns"])
    print(f"{label:42s} win {w:5.1f}%  lose rnd {lt:>4}  goldfish kill rnd {gw:>4}  engine by T6 {100*r['eng6']/n:3.0f}%  xturns/game {statistics.mean(r['xt']):.2f}", flush=True)
DRAW = (["Esper Sentinel", "Tocasia's Welcome", "Niv-Mizzet, Parun"], ["Reflect Damage", "Hellrider", "Talrand, Sky Summoner"])
TUT = (["Idyllic Tutor", "Solve the Equation", "Merchant Scroll"], ["Goblin Bombardment", "Dualcaster Mage", "Arcane Denial"])
if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[2] == "draw":
    N = int(sys.argv[1]); BEST = combo(V1, V2, V3)
    for title, fair, pod in [("Random pods, threat-based targeting", False, None),
                             ("Popular pod (Edgar / Ur-Dragon / Atraxa)", False, ["Edgar Markov", "The Ur-Dragon", "Atraxa, Praetors' Voice"]),
                             ("Neutral targeting", True, None)]:
        FAIR = fair
        print(f"{title}, {N} games each", flush=True)
        for label, v in [("Current list", ([], [])), ("Tested build (1a + 2 + 3)", BEST),
                         ("Tested build + card draw", combo(V1, V2, V3, DRAW)),
                         ("Tested build + tutors", combo(V1, V2, V3, TUT)),
                         ("Tested build + draw + tutors", combo(V1, V2, V3, DRAW, TUT))]:
            d = build(*v); summary(label, run(N, pod=pod, deck=d), run(N // 2, goldfish=True, deck=d))
    sys.exit()
if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[2] == "variants":
    N = int(sys.argv[1])
    print(f"Random pods, threat-based targeting, {N} games each")
    for label, v, lp in [("Current list", ([], []), False),
                         ("1a: + Ghostly Prison, Propaganda", V1, False),
                         ("1b: cautious pilot (no deck change)", ([], []), True),
                         ("2: cheaper extra turns + 2 rocks", V2, False),
                         ("3: cheap engines", V3, False),
                         ("1a + 2 + 3 together", combo(V1, V2, V3), False),
                         ("1a + 2 + 3 + cautious pilot", combo(V1, V2, V3), True)]:
        LOWPROFILE = lp
        d = build(*v)
        summary(label, run(N, deck=d), run(N // 2, goldfish=True, deck=d))
    LOWPROFILE = False
    print("Popular pod (Edgar / Ur-Dragon / Atraxa):")
    pod = ["Edgar Markov", "The Ur-Dragon", "Atraxa, Praetors' Voice"]
    for label, v in [("Current list", ([], [])), ("1a + 2 + 3 together", combo(V1, V2, V3))]:
        d = build(*v); summary(label, run(N, pod=pod, deck=d), run(N // 2, goldfish=True, deck=d))
    print("Neutral targeting:")
    FAIR = True
    for label, v in [("Current list", ([], [])), ("1a + 2 + 3 together", combo(V1, V2, V3))]:
        d = build(*v); summary(label, run(N, deck=d), run(N // 2, goldfish=True, deck=d))
    sys.exit()
if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[2] == "calib":
    N = int(sys.argv[1])
    NULL = True; report("CALIBRATION: we cast nothing", run(N)); NULL = False
    FAIR = True; report("Neutral targeting (we are not the archenemy)", run(N)); FAIR = False
    sys.exit()
if __name__ == "__main__":
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
    report("Goldfish (opponents do nothing, 40 life each)", run(N, goldfish=True))
    report("4-player pod, random 3 of 5 archetypes", run(N))
    report("Popular pod: Edgar / Ur-Dragon / Atraxa", run(N, pod=["Edgar Markov", "The Ur-Dragon", "Atraxa, Praetors' Voice"]))
    report("Stress test: opponents 25% stronger", run(N, strength=1.25))
