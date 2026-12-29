# Forge rules checks (2026-12-28)

Driver: `scenario.js` (this folder). It starts a headless Forge game (the mtg-tts harness image), builds an exact board with `apply_state`, casts a scripted list of spells, and reads the result. Run: `node scenario.js <name|all> [--verbose]`.
Opponent is a passive AI deck. Cards are created directly, so mana/lands are given.

| Scenario | What Forge did | Python sim assumption | Match |
|---|---|---|---|
| Karlach, one attacker, no Wizard help | 2 combat phases (1 extra) | 1 extra | yes |
| Karlach + Arcane Adaptation (Wizard) + Harmonic Prodigy | 3 combat phases | +1 per Prodigy | yes |
| Karlach + Adaptation + Prodigy + Roaming Throne (Wizard) | 4 combat phases | +1 per Prodigy and per Throne | yes |
| Arcane Bombardment copies Approach of the Second Sun (only card in graveyard) | Copy is cast (+7 life), original ends in exile, library unchanged (no Approach added), no win | Copy counts as a cast, adds nothing to library, cannot win | yes (this was the bug fixed earlier today) |
| Approach cast from hand | +7 life, library +1 (card goes into the library) | same | yes |
| Starfield of Nyx (5 enchantments) + Adaptation (Wizard) + Impact Tremors, one creature enters | Opponent loses 2 | 2 | yes |
| Same + Harmonic Prodigy on the battlefield | Opponent loses 4 (animated Tremors is a Wizard, trigger doubled) | doubled | yes |

Not checked in Forge (rules clear from Oracle text, or not yet scripted): Aggravated Assault (activated ability, no extra trigger), Jin-Gitaxias flip chapters, Wizard's Staff on animated enchantments, Solve + Approach.
