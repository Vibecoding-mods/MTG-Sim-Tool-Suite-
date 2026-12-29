"""Make-everything-a-Wizard package on the user's current list, mixed pool, full Hullbreaker loop counted.
Arcane Adaptation (2U ench) / Leyline of Transformation (2UU, free from the opening hand) / Maskwood Nexus (4 art):
  all your creatures are Wizards, so Harmonic Prodigy (and Roaming Throne) also double
  Third Path Iconoclast, Monastery Mentor (tokens) and Jin-Gitaxias (extra copy).
  Guttersnipe and Storm-Kiln are Shamans: Prodigy already doubles them; Throne only does once they are Wizards.
Roaming Throne (4, artifact creature, name Wizard): another Wizard's trigger happens one more time (stacks with Prodigy).
Hullbreaker's doubled bounce is NOT modelled (the loop already counts as a win).
Usage: python kykar_wiz.py N part nparts"""
import sys
N_WZ, WZ_PART, WZ_NP = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
src = open("kykar_hbfull.py", encoding="utf8").read().split("def hbf_swap", 1)[0]
src = src.replace("N, HBF_PART, HBF_NP = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])\n", "")
OLD_INF = 'or s.bf["Harmonic Prodigy"] or s.bf["Anointed Procession"]'
assert OLD_INF in src
src = src.replace(OLD_INF, OLD_INF + ' or s.bf["Roaming Throne"]')
N = N_WZ; sys.argv = ["x", str(N_WZ), "0", "1"]
exec(src)
assert "en_on_cast" in globals(), "Prodigy hook missing"
PRO, ADA, LEY, MASK, THR = "Harmonic Prodigy", "Arcane Adaptation", "Leyline of Transformation", "Maskwood Nexus", "Roaming Throne"
K.card(ADA, 3, "ench", "adapt"); K.card(LEY, 4, "ench", "adapt"); K.card(MASK, 4, "art", "adapt"); K.card(THR, 4, "creature", "throne")
for n, p in ((ADA, 15), (LEY, 15), (MASK, 16), (THR, 14)): K.PRIO[n] = p; K.VALUE[n] = 100 - p

def wz_adapt(s): return s.bf[ADA] or s.bf[LEY] or s.bf[MASK]
def wz_extra(s): return min(1, s.bf[PRO]) + min(1, s.bf[THR])

wz_oc = K.Game.on_cast
def wz_on_cast(s, name, copy=False):
    wz_oc(s, name, copy)
    if s.result: return
    typ = K.C[name][1]; spell = typ in K.SPELL; noncre = typ != "creature"
    v = 2 if (spell and s.bf["Veyran, Voice of Duality"]) else 1
    t, a, e = min(1, s.bf[THR]), wz_adapt(s), wz_extra(s)
    if t:
        if not copy and noncre and s.kykar: s.tokens(v, 1, True)
        if spell and s.bf["Archmage Emeritus"]: s.draw(v)
        if a:
            if spell and s.bf["Storm-Kiln Artist"]: s.treasure(v)
            if spell and not copy and s.bf["Guttersnipe"]: s.hurt_all(2 * v, "pingers")
    if a and e and not copy and noncre:
        s.wz_on = 1
        if s.bf["Third Path Iconoclast"]: s.tokens(v * e * s.bf["Third Path Iconoclast"], 1, False)
        if s.bf["Monastery Mentor"]: s.monks(v * e)
K.Game.on_cast = wz_on_cast

wz_c = K.Game.cast
def wz_cast(s, name, sac_ok=False, x=0):
    before = s.jin_used
    ok = wz_c(s, name, sac_ok, x)
    # FG fix 2 (2026-12-29): Forge's Jin-Gitaxias trigger has ActivationLimit$ 1, so Harmonic Prodigy / Roaming Throne (Panharmonicon effects) add NO extra copy
    # (StaticAbilityPanharmonicon skips triggers with an activation limit). The old loop gave 2-3 copies under Arcane Adaptation. FG_JIN_EXTRA=1 restores it.
    if ok and not before and s.jin_used and not s.result and not getattr(s, "countered", False) and wz_adapt(s):
        typ = K.C[name][1]
        for _ in range(wz_extra(s) if __import__("os").environ.get("FG_JIN_EXTRA") == "1" else 0):
            s.wz_jin = getattr(s, "wz_jin", 0) + 1
            if typ in K.SPELL and "crackle" not in K.C[name][2]:
                s.on_cast(name, copy=True); s.resolve(name, copy=True)
            elif typ in ("art", "rock"):
                s.bf[name] += 1; s.enter_permanent(name)
    return ok
K.Game.cast = wz_cast

wz_mu = K.Game.mulligan
def wz_mull(s):
    wz_mu(s)
    if LEY in s.hand: s.hand.remove(LEY); s.bf[LEY] += 1; s.enter_permanent(LEY)
K.Game.mulligan = wz_mull

def wz_sw(d, cuts, adds):
    d = d[:]
    for c in cuts: d.remove(c)
    return d + adds
SW, CC = "Deflecting Swat", "Clever Concealment"
V = [("Your list", NOW),
     ("Arcane Adaptation for Swat", wz_sw(NOW, [SW], [ADA])),
     ("Leyline of Transformation for Swat", wz_sw(NOW, [SW], [LEY])),
     ("Maskwood Nexus for Swat", wz_sw(NOW, [SW], [MASK])),
     ("Roaming Throne for Swat", wz_sw(NOW, [SW], [THR])),
     ("Arcane Adaptation + Roaming Throne for Swat + Clever Concealment", wz_sw(NOW, [SW, CC], [ADA, THR])),
     ("Esper Sentinel for Swat (reference)", wz_sw(NOW, [SW], ["Esper Sentinel"]))]
for i, (label, d) in enumerate(V):
    if i % WZ_NP != WZ_PART: continue
    G = []; pl = K.Game.play
    def pl2(s, _p=pl):
        g = _p(s); G.append(g); return g
    K.Game.play = pl2
    r = K.run(N_WZ, deck=d); K.Game.play = pl
    on = sum(getattr(g, "wz_on", 0) for g in G) / N_WZ
    jin = sum(1 for g in G if getattr(g, "wz_jin", 0)) / N_WZ
    print(f"{label}\t{100*r['res']['win']/N_WZ:.2f}\tWizard package live in {100*on:.1f}% of games, extra Jin copy in {100*jin:.1f}%", flush=True)
