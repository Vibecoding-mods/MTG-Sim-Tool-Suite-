"""Top 20 Commander precons by stock win rate (playgroup.gg, 2026-11-17), as archetypes for the Kykar / Mairsil sims.
Same fields as the logged decks: g1/g2 board growth early/late, ev evasive share, fb share of our fliers they block,
wipe/rem/ctr/combo per-turn chances, ct combo-from turn, gain life per turn, burn/exp optional.
Stock precons are Bracket 2-ish: growth is set lower than the playgroup's tuned decks. Estimates, not measurements."""
PRECONS = {
    "Guff (Planeswalker Party)":   dict(g1=0.6, g2=2.2, ev=.30, fb=.15, wipe=.04, rem=.13, ctr=.04, combo=.0, ct=99, gain=1, burn=2),
    "Dihada (Legends' Legacy)":    dict(g1=0.8, g2=2.3, ev=.35, fb=.20, wipe=.04, rem=.13, ctr=.00, combo=.0, ct=99, gain=1),
    "Quintorius (Lorehold Spirit)": dict(g1=0.8, g2=2.3, ev=.40, fb=.25, wipe=.04, rem=.10, ctr=.00, combo=.0, ct=99, gain=0, burn=1),
    "Omo (Tricky Terrain)":        dict(g1=0.7, g2=2.2, ev=.20, fb=.10, wipe=.02, rem=.08, ctr=.03, combo=.0, ct=99, gain=1, exp=.06),
    "Kasla (Divine Convocation)":  dict(g1=0.6, g2=2.3, ev=.60, fb=.35, wipe=.04, rem=.11, ctr=.02, combo=.0, ct=99, gain=1),
    "Ureni (Temur Roar)":          dict(g1=0.7, g2=2.6, ev=.45, fb=.30, wipe=.02, rem=.09, ctr=.03, combo=.0, ct=99, gain=0),
    "Nelly Borca (Blame Game)":    dict(g1=0.9, g2=2.1, ev=.20, fb=.10, wipe=.04, rem=.11, ctr=.00, combo=.0, ct=99, gain=0, burn=1),
    "Emmara/Trostani (Tokens)":    dict(g1=1.0, g2=2.2, ev=.15, fb=.10, wipe=.03, rem=.10, ctr=.00, combo=.0, ct=99, gain=2, exp=.08),
    "Jace/Nissa (Multiverse)":     dict(g1=0.6, g2=2.0, ev=.30, fb=.15, wipe=.04, rem=.12, ctr=.06, combo=.0, ct=99, gain=0),
    "Zhulodok (Eldrazi Unbound)":  dict(g1=0.5, g2=2.8, ev=.30, fb=.15, wipe=.03, rem=.12, ctr=.00, combo=.0, ct=99, gain=0),
    "Fantastic Four":              dict(g1=0.7, g2=2.2, ev=.30, fb=.20, wipe=.03, rem=.11, ctr=.04, combo=.0, ct=99, gain=0),
    "Mirko (Revenant Recon)":      dict(g1=0.6, g2=1.8, ev=.40, fb=.20, wipe=.03, rem=.12, ctr=.04, combo=.0, ct=99, gain=0),
    "Satya (Creative Energy)":     dict(g1=0.8, g2=2.2, ev=.35, fb=.20, wipe=.03, rem=.10, ctr=.03, combo=.0, ct=99, gain=0),
    "Aminatou (Miracle Worker)":   dict(g1=0.5, g2=1.8, ev=.40, fb=.25, wipe=.06, rem=.13, ctr=.08, combo=.0, ct=99, gain=1),
    "Giada (Calling All Angels)":  dict(g1=0.9, g2=2.6, ev=.80, fb=.45, wipe=.02, rem=.09, ctr=.00, combo=.0, ct=99, gain=2),
    "Ghalta (Tramplesaurus Rex)":  dict(g1=0.8, g2=2.8, ev=.20, fb=.10, wipe=.01, rem=.07, ctr=.00, combo=.0, ct=99, gain=0),
    "Anhelo (Maestros Massacre)":  dict(g1=0.6, g2=2.0, ev=.30, fb=.15, wipe=.04, rem=.13, ctr=.04, combo=.0, ct=99, gain=1, burn=1),
    "Rootha (Prismari Artistry)":  dict(g1=0.6, g2=1.9, ev=.30, fb=.15, wipe=.03, rem=.10, ctr=.05, combo=.0, ct=99, gain=0, burn=1),
    "Stella Lee (Quick Draw)":     dict(g1=0.6, g2=1.9, ev=.30, fb=.15, wipe=.03, rem=.11, ctr=.05, combo=.0, ct=99, gain=0, burn=1),
    "Pantlaza (Veloci-Ramp-Tor)":  dict(g1=0.7, g2=2.7, ev=.25, fb=.15, wipe=.02, rem=.09, ctr=.00, combo=.0, ct=99, gain=0),
}
assert len(PRECONS) == 20
