"""Adeline re-check: 'direct' (her hit skips blockers, as in b3u) vs 'blockable' (she attacks as a ground creature
with power = our creature count, through the normal blocking model). Usage: python kykar_b3v.py N"""
import sys
N = int(sys.argv[1])
ADE_MODE = ["direct"]
head = open("kykar_b3u.py", encoding="utf8").read().rsplit("def sw2(d, pairs):", 1)[0]
old = '        s.hurt(tgt, s.creatures() * .5, "adeline")\n'
assert old in head
head = head.replace(old, '        if ADE_MODE[0] == "direct": s.hurt(tgt, s.creatures() * .5, "adeline")\n'
                         '        else: s.ade_p = s.creatures(); s.gr[0] += 1; s.gr[1] += s.ade_p\n')
old2 = '    if getattr(s, "moon", -1) != s.turn: return u_cb(s)\n'
assert old2 in head
head = head.replace(old2, '    if getattr(s, "moon", -1) != s.turn:\n'
                          '        u_cb(s)\n'
                          '        if getattr(s, "ade_p", 0) and s.gr[0]: s.gr[0] -= 1; s.gr[1] = max(s.gr[0], s.gr[1] - s.ade_p)\n'
                          '        s.ade_p = 0\n'
                          '        return\n')
head = head.replace("N = int(sys.argv[1])\n", "", 1)
exec(head)

def sw2(d, pairs):
    d = d[:]
    for cut, add in pairs: d.remove(cut); d.append(add)
    return d
K.ARCH.clear(); K.ARCH.update({**LOGGED, **PRECONS})
for mode in ("direct", "blockable"):
    ADE_MODE[0] = mode
    for lab, d in [("Your list", NOW)] + [(f"Adeline for {c}", sw2(NOW, [(c, ADE)])) for c in
                                         ("Guttersnipe", "Remove Enchantments", "Reiterate", "Akroma's Vengeance")]:
        if lab == "Your list" and mode == "blockable": continue
        r = K.run(N, deck=d); print(f"{mode:10s} {lab:38s}{100*r['res']['win']/N:7.2f}%", flush=True)
for pname, pool in (("logged", LOGGED), ("precons", PRECONS)):
    K.ARCH.clear(); K.ARCH.update(pool)
    for lab, d in (("Your list", NOW), ("Adeline for Guttersnipe", sw2(NOW, [("Guttersnipe", ADE)]))):
        r = K.run(N, deck=d); print(f"blockable {pname:8s} {lab:30s}{100*r['res']['win']/N:7.2f}%", flush=True)
