"""User's rebuilt Kykar list vs the old list and the cantrip list, with diagnostic swap-backs."""
import sys, statistics, types
src = open("kykar_sim.py", encoding="utf8").read()
old = 'for cp in ("Reverberate","Dualcaster Mage","Expansion // Explosion"):'
assert old in src
src = src.replace(old, 'for cp in ("Reverberate","Dualcaster Mage","Expansion // Explosion","Galvanic Iteration"):')
src = src.replace('if __name__ == "__main__"', 'if False')
K = types.ModuleType("kykar_sim2"); exec(compile(src, "kykar_sim2", "exec"), K.__dict__)

card = K.card
card("Opt", 1, "inst", "cantrip"); card("Consider", 1, "inst", "cantrip")
card("Frantic Search", 3, "inst", "cantrip", "frantic")            # {2}{U}: draw 2, discard 2, untap up to three lands (see kykar_fx.fx_resolve)
card("Expressive Iteration", 2, "sorc", "cantrip", "iter")
card("Enlightened Tutor", 1, "inst", "tutor_ench")
card("Galvanic Iteration", 2, "inst", "copy")
card("Burn Down the House", 5, "sorc", "burndown")
card("Farewell", 6, "sorc", "farewell")
card("Cleansing Meditation", 3, "sorc", "cleansing")
card("Campus Renovation", 5, "sorc", "campus")
card("Training Center", 0, "land"); card("Sink into Stupor // Soporific Springs", 0, "land")   # MDFC, played as the land
for n, p in (("Opt", 45), ("Consider", 45), ("Frantic Search", 40), ("Expressive Iteration", 44), ("Enlightened Tutor", 26),
             ("Burn Down the House", 33), ("Farewell", 33), ("Cleansing Meditation", 60), ("Campus Renovation", 34)):
    K.PRIO[n] = p
K.VALUE.update({c: 100 - p for c, p in K.PRIO.items()})

def our_wipe(s):
    s.fly = [0, 0.0]; s.gr = [0, 0.0]; s.sfly = [0, 0.0]; s.sgr = [0, 0.0]; s.bonus = 0
    for n in list(s.bf):
        if K.C[n][1] == "creature" and s.bf[n]: s.bf[n] = 0; s.to_gy(n)
    if s.kykar: s.kykar = False; s.tax += 2
owants = K.Game.wants
def wants(s, name):
    tags = K.C[name][2]
    big = max((o.P for o in s.alive_opps()), default=0)
    mine = s.fly[1] + s.gr[1] + s.sfly[1] + s.sgr[1]
    if "farewell" in tags: return not s.goldfish and big >= 20 and mine < big * .5
    if "burndown" in tags: return True
    if "cleansing" in tags: return False          # only kills our own engines in this model
    if "campus" in tags: return True
    return owants(s, name)
K.Game.wants = wants
oresolve = K.Game.resolve
ENCH_BACK = ["Arcane Bombardment", "Anointed Procession", "Impact Tremors", "Warleader's Call", "Rhystic Study",
             "Mindsplice Apparatus", "Skullclamp", "Ghostly Prison", "Propaganda", "Intangible Virtue"]
def resolve(s, name, copy=False):
    oresolve(s, name, copy)
    tags = K.C[name][2]
    if name == "Expressive Iteration" and s.r.random() < .5: s.draw()
    if "farewell" in tags:
        our_wipe(s)
        for o in s.alive_opps(): o.P *= .15
    if "burndown" in tags:
        big = max((o.P for o in s.alive_opps()), default=0)
        if not s.goldfish and big >= 18 and s.creatures() <= 3:
            our_wipe(s)
            for o in s.alive_opps(): o.P *= .4
        else:
            s.tokens(3, 1, False)
    if "campus" in tags:
        for n in ENCH_BACK:
            if n in s.gy: s.gy.remove(n); s.bf[n] += 1; s.enter_permanent(n); break
        s.draw(2)
K.Game.resolve = resolve

def load(p):
    d = []
    for l in open(p):
        l = l.strip()
        if not l: continue
        n, name = l.split(" ", 1)
        if name == "Kykar, Wind's Fury": continue
        if name in ("Island", "Mountain", "Plains"): name = "Basic"
        d += [name] * int(n)
    assert len(d) == 99, (p, len(d))
    miss = [x for x in set(d) if x not in K.C]; assert not miss, miss
    return d
OLD, CANT, USER = load("kykar_final.txt"), load("kykar_cantrips.txt"), load("kykar_user.txt")
def swap(d, add, cut):
    d = d[:]
    for c in cut: d.remove(c)
    return d + add
VARS = [("Old list", OLD),
        ("My cantrip list", CANT),
        ("YOUR list", USER),
        ("Yours + Tremors & Warleader's back (cut Cleansing, Burn Down)",
         swap(USER, ["Impact Tremors", "Warleader's Call"], ["Cleansing Meditation", "Burn Down the House"])),
        ("Yours + 2 extra turns back (cut Farewell, Campus Renovation)",
         swap(USER, ["Temporal Manipulation", "Temporal Mastery"], ["Farewell", "Campus Renovation"])),
        ("Yours + all four back (cut those four)",
         swap(USER, ["Impact Tremors", "Warleader's Call", "Temporal Manipulation", "Temporal Mastery"],
              ["Cleansing Meditation", "Burn Down the House", "Farewell", "Campus Renovation"]))]
N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
print(f"{N} games; win% random pods / popular pod / neutral targeting", flush=True)
for label, d in VARS:
    out = []
    for fair, pod in [(False, None), (False, ["Edgar Markov", "The Ur-Dragon", "Atraxa, Praetors' Voice"]), (True, None)]:
        K.FAIR = fair; out.append(100 * K.run(N, pod=pod, deck=d)["res"]["win"] / N)
    K.FAIR = False
    g = K.run(N // 2, goldfish=True, deck=d); gw = sorted(g["win_turns"])
    print(f"  {label:62s} {out[0]:5.1f}  {out[1]:5.1f}  {out[2]:5.1f}   goldfish kill rnd {statistics.median(gw)}  by rnd 9 {100*sum(x<=9 for x in gw)/len(gw):4.1f}%", flush=True)
