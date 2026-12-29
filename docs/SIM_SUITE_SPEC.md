# Sim Suite Tool: spec (draft, 2026-12-29)

Status: SPEC ONLY. No code has been written or changed for this. Everything under "Current state" was read from the files named; numbers marked "(counted)" were counted on 2026-12-29.

---

## 0. One-page summary (read this first)

**What it is.** One command-line tool, the "Sim Suite Tool" (`suite`), that can simulate *any* of the owner's Commander decks against *any* pod, fast (thousands of games in minutes), and keeps itself honest by being checked against the real Forge engine.

**What you would do with it.**
- `suite sim --deck "Decks/Kykar Flow.txt" --pod tts --games 10000` gives a win rate, loss causes, card flow, short summary in chat plus files.
- `suite swap --deck ... --out "Caretaker's Talent" --in "Sink into Stupor"` is a paired A/B test with a "real change / noise" verdict.
- `suite audit`, `suite replay`, `suite record`, `suite profile` are the "check the sim against Forge" commands.

**Why not just use what exists.** Today the sim works for Kykar only. The Kykar sim is a chain of about 31 to 35 Python files that execute each other as text (counted: 31 files, about 5,200 lines, about 280 KB found by tracing from `kykar_bonus.py`), and every card is described by hand. The owner's other decks each got their own copy-pasted sim file (16 `*_sim.py` files, about 3.1 MB in total, counted). That does not scale and cannot be trusted for a new deck.

**The plan in five ideas.**
1. **Card library.** One cache of every card's Oracle text (Scryfall) plus the Forge card script. Decks are just lists of names resolved against it.
2. **Auto-tagger + override file.** Most cards (lands, rocks, cantrips, removal, plain creatures) get their behaviour inferred from text. Engine/combo cards (Kykar, Prodigy, Bombardment) are hand-written *behaviour modules* kept in a small reusable library. Each deck gets one override file.
3. **Clean engine.** One turn loop with a proper "trigger" system that handles the Kykar/Prodigy/Throne/Staff "extra trigger" logic as general rules, not special cases.
4. **Pilot plugins.** A generic baseline pilot plays any deck; a per-deck plugin adds the deck's real play patterns (today's Kykar policy becomes the Kykar plugin).
5. **Measured opponents.** Each opposing deck is measured in Forge (goldfish/pod runs) and turned into a numeric *profile* that the fast sim consumes. We do not re-implement opponent cards. Optional full Forge pod games calibrate the result.

**The trust rule.** A new deck is not "supported" until it passes a gate: every card audited in Forge, recorded real games replayed, thresholds met, regression tests green (Section 4). Any later sim change re-runs the gate.

**Honest limits** (details in Section 5). Forge's AI is a weak pilot, so Forge pod win rates measure the AI, not the deck. Seeds do not reproduce games in Forge. The sim's opponents will always be models, not real players. Small win-rate differences (under about 3 points of win rate) are noise and the tool will say so.

**Recommended first phase** (Section 6): a golden-master safety net around today's Kykar results *before* touching any structure, then the card library + deck loader. About 1 to 2 working days, light CPU.

---

## 1. Goals and non-goals

### 1.1 Goals
| # | Goal | How we will know it is met |
|---|---|---|
| G1 | Swap the simulated **deck** with one argument | A second deck (not Kykar) runs end to end with no engine edits, only an override file |
| G2 | Swap the **pod** with one argument (owner's TTS pod, Top 100 preset, or any 3 Forge deck files) | `--pod` accepts a preset name or a list of deck files |
| G3 | A **card library** so the sim "understands" cards | Any card name in any deck resolves; unknown cards are reported, never silently ignored |
| G4 | **Fast**: thousands of games in minutes | 10,000 games per pod on one core in about 1 to 2 minutes for Kykar-size decks (today's rule of thumb: about 10,000 games per minute; to be re-measured in Phase 0) |
| G5 | **Accurate and trustworthy**, continuously checked against Forge | Per-card audit, replay test, regression gate (Section 4) |
| G6 | Compare **mechanics and group statistics**, not just "played and won" | Reports include cards cast together, tutor targets, tokens, mana, loss causes (Section 3.7) |
| G7 | **Faithful real opponents** | Measured profiles per opponent deck (Section 3.6), refreshed from Forge |
| G8 | **Phone-friendly**: one command, results in files, short summary | Every command prints a <= 15 line summary and writes full output to a dated folder |

### 1.2 Non-goals (say them out loud)
- **Not a full rules engine.** Forge is the rules engine. This tool is a fast approximation that is checked against Forge. We will not re-implement the comprehensive rules.
- **Not a card-quality judge.** It will not say "card X is good because it was played in won games" (Section 5).
- **Not a replacement for the owner's taste.** The owner picks cards for fun and play pattern. The tool informs; it never decides. Cards the owner has marked protected (see memory file `kykar-protected-cards.md`) are never auto-suggested for cuts.
- **Not real-opponent AI.** Opponents are profiles, not thinking players.
- **Not a rewrite on day one.** Kykar results must stay reproducible throughout (golden master, Section 6).
- **No GUI.** CLI plus files plus short chat summary only.

---

## 2. Current state (what exists, what is fragile)

All paths below are under `<repo>/src/` unless stated.

### 2.1 The Kykar sim chain
- `kykar_sim.py` (793 lines, 43,780 bytes) is the base. It defines `card(name, mv, typ, *tags)` which fills the global dict `C[name] = (mv, typ, set(tags))`, the opponent archetype table `ARCH`, `class Opp`, `class Game` (the whole turn loop, lines ~113 to 640), `PRIO` (card priority: lower number is cast first, line 644) and `VALUE = 100 - PRIO` (keep value for discards).
- `kykar_bonus.py` (481 lines, 27,869 bytes) is the entry point the tests and audits use. It reads `kykar_unified.py` as **text**, then splices four more text layers into it and `exec`s the result: `kykar_fx.py` (200 lines), `kykar_fg.py` (321), `kykar_pol.py` (254), `kykar_rr.py` (190) (line counts via `wc -l`).
- `kykar_unified.py` (235 lines) `exec`s `kykar_new.py`, which `exec`s `kykar_wizsim.py`, which `exec`s `kykar_sokka.py`, then `kykar_b3new.py`, `kykar_rooms.py`, `kykar_crusade.py`, `kykar_hp.py`, `kykar_seven.py`, `kykar_recur.py`, `kykar_politics.py`, `kykar_wiz.py`, ... down to `kykar_b3i.py`, and finally `kykar_sim.py`. Some files read a *fragment* of another file (`.split("def swap(base", 1)[0]`) and exec only that part.
- Size of the chain (counted by tracing `exec(open(...))` references): **31 files, about 5,240 lines, about 284 KB**; the owner's count is about 35 modules. The directory has 110 `kykar_*.py` files and 287 `.py` files in total, most of them old experiments and one-off reports.
- Each layer *monkey-patches* the layer below (for example `Game.resolve = _resolve` in `kykar_sim.py` itself). Later layers replace functions defined earlier, so reading one file never tells you what runs.
- Layer switches are env variables: `FG_OFF`, `POL_OFF`, `RR_OFF` (and `UNI_COMBO`, `UNI_HORROR`). Good idea, keep it.

### 2.2 How cards are defined today
- Every card is a hand-written `K.card("Name", mv, "type", "tag", ...)` line, for example `card("Rhystic Study",3,"ench","rhystic")`. Tags are free-text strings that other code checks with `"tutor" in C[name][2]`.
- Pilot ordering is the hand-written `PRIO` dict; keep-value is `VALUE`. New cards get `nw_card(n, mv, typ, tag, prio)` in `kykar_new.py`.
- Lands are a hard-coded list; basics are an integer (`LANDS_BASIC = 13`). Colours live in `kykar_colors.json` (colours, generic, mana cost per card); costs in `kykar_fg_costs.json` (generated from Forge scripts by `forge/audit/_fg_costs.py`); Oracle text in `oracle_cur.json` (name -> mana_cost, type, text, pt). So a partial card library already exists, just not as the source of truth.
- `kykar_unified.py` has a `cover` mode that prints "modelled with a rule / generic, no special rule / NOT in the sim" for a deck: a primitive version of the auto-tagger report we want.

### 2.3 Opponents and pods today
- `K.ARCH` (in `kykar_sim.py`): one dict per opponent archetype with keys `g1` (early board growth per turn), `g2` (late growth), `ev` (share of evasive damage), `fb` (our fliers blocked), `wipe`, `rem` (removal rate), `ctr` (counter rate), `combo` + `ct` (combo hazard and from which turn), `gain`, `burn`, `exp`, `volt`. These are **hand-picked numbers**, not measured.
- `kykar_politics.py` builds `PL_TTS` (the owner's TTS pod; weights `PL_TTSW` such as Sythis 33, Thurid 9), `PL_T100` (Top 100 commanders: name, win rate, archetype template, growth scaled by `(win_rate/25)^0.5`) and `PL_POL` (table politics). Several TTS entries are labelled in the file "estimates from commander + seat history, not decklists".
- Pods are sampled: three opponents drawn per game from the weighted table.
- The replay report's own words: the sim's opponents are abstract archetypes, not the pod's actual decks.

### 2.4 Where the pilot (decision policy) lives
Spread across files, no single place: `kykar_sim.py` `Game.main_phase` (greedy "cast best castable by PRIO"), `kykar_fg.py` (answers, Forge-script fixes), `kykar_pol.py` (policy fixes with ids `discard mull2 kcap defence spirit replenish gamble rooms landlate`), `kykar_new.py` / `kykar_b3*.py` (per-card handlers: Gamble, Idyllic Tutor, Mystical Tutor target lists). Tutor targets are "first affordable card from a fixed list", which `forge/audit/DECISION_AUDIT.md` flagged (37 of 45 traced games had at least one wrong-looking decision; Gamble fetched only 8 to 9 distinct cards).

### 2.5 The Forge side (what already exists)
| Piece | File | What it does |
|---|---|---|
| Rules scenarios | `forge/scenario.js`, `forge/RESULTS.md` | Build a board with `apply_state`, cast scripted spells, read result. 7 scenarios checked (Karlach extra combats, Bombardment+Approach, Starfield+Adaptation+Prodigy, ...) |
| Phase 0 benchmark | `forge/phase0.js`, `phase0_results.jsonl` | 4-player AI games: timing, crashes, deck loading |
| Per-card differential audit | `forge/audit/forge_audit.js`, `sim_audit.py`, `diff.py`, `cards.json` (73 cards), `boards.json` (3 boards), `SCHEMA.md` | Same scripted scenario in Forge and in the sim, same measurements, diff table. Last diff: 219 card x board pairs, 83 disagreements, 23 after excluding known harness artifacts (`diff_after.md`) |
| Goldfish A/B | `forge/phase2.js`, `PHASE2.md` | 60 paired seeds, scripted pilot, passive opponent. Own seeded shuffle so two lists get identical draws. About 33 s per game |
| Pod calibration | `forge/phase3.js`, `PHASE3.md` | 24 all-AI pods: Kykar 9 of 24 = 37.5% (95% interval 21 to 57%). About 166 s per game |
| Recorder | `forge/record.js`, `forge/replay/RecServer.java`, `replay/SCHEMA.md` | Records every Forge game event (casts, draws, tutors, tokens, damage, per-turn state). 15 recorded games (seeds 400 to 414) |
| Replay test | `kykar_replay.py` (55,598 bytes), `kykar_replay_report.py` | Forces the sim to take Forge's exact draws and plays, compares end-of-own-turn state. Result: 84 of 139 own turns clean before first divergence (60.4%); `forge/replay/RESULTS_after_fixes.md` |
| Decision traces | `kykar_trace.py` + reports, `forge/audit/decision_traces/` | Play-by-play of sim games plus flag detectors |
| Forge deck JSON | `forge/decks/*.json` (6 files: 2 Kykar lists, Urza, Party Time, Riders of Rohan, +1) | Input for Forge games, made by `forge/make_deck.js` from txt |
| Tests | `kykar_bonus_tests.py` (217 tests), `kykar_audit_tests.py` (55 tests) | The only automatic regression net today |

How Forge is driven: Docker images `mtg-harness-test:eb-*` from repo `<MTG_TTS_DIR>`. Each Node driver (`phase0.js`, `phase2.js`, `phase3.js`, `forge_audit.js`, `record.js`) starts one JVM container per worker, speaks a line protocol (`start`, `prompt`, `snapshot`, `submit`, `end`) to `HeadlessGameServer` (or the recording copy `RecServer.java`), runs 2 containers at once with `--cpus 2` each. The engine does **not** reproduce a game from a seed (same seed gave different winners).

### 2.6 What is fragile (the honest list)
| # | Fragility | Why it hurts |
|---|---|---|
| F1 | Chained `exec` of 31+ text modules, later layers monkey-patch earlier ones | Cannot reason about behaviour; one edit can silently change others; no stack traces that point at one file |
| F2 | Global names (`K`, `C`, `FINAL`, `PL_TTS`, `BXS`, plus layer-prefixed names `bx_ fx_ fg_ nw_ pol_ rr_`) and `os.chdir` / relative-path file reads | Cannot run two decks in one process; importing breaks; tests load via `exec` |
| F3 | Monolithic `Game` turn loop (about 530 lines) plus patches | Mana is mostly a count, not coloured pools; no real stack; triggers are ad hoc |
| F4 | Hand-written per-card tags in free text | Typos silently do nothing; a new deck means hours of tagging; no "unknown card" alarm by default |
| F5 | "Additional trigger" logic (Prodigy, Throne, Staff, Panharmonicon-style) done card by card (`bx_ext`, `bx_animated`, `BX_NOANIM`) | Each new doubler needs new special cases |
| F6 | Opponents are hand-picked numbers | Opponent strength is a guess; the biggest accuracy gap versus Forge |
| F7 | Per-deck copy-pasted sims (16 files) | Each repeats the same engine with small differences; fixes do not propagate |
| F8 | Reproducibility: a game seed gives a different game in each process (iteration over a set of card-name strings depends on `PYTHONHASHSEED`) | Found in `DECISION_AUDIT.md`. Partly fixed by sorting in `main_phase` and `fg_answer`; the suite must pin `PYTHONHASHSEED=0` and never iterate unordered sets |
| F9 | Forge side is a set of one-off drivers with duplicated container code | Works, but each phase re-implements start/stop/prompt handling |
| F10 | Replay harness is Kykar-specific (55 KB) | Cannot replay another deck without a rewrite |

---

## 3. Target architecture

### 3.1 Overview diagram (text)

```
                         +------------------------------+
   Deck file (txt /      |  DECK LOADER                 |
   DeckCheck paste /  -->|  name resolution, MDFC/split |
   Forge .json           |  commander, validation       |
                         +--------------+---------------+
                                        |
        +-------------------------------v------------------------------+
        |  CARD LIBRARY  (data, not code)                              |
        |  scryfall_oracle.json  +  forge_scripts_index.json           |
        |  + behaviour_modules/ (hand-written engine/combo cards)      |
        +-------------------------------+------------------------------+
                                        |
                         +--------------v---------------+
                         |  AUTO-TAGGER                 |
                         |  text/script -> tags         |
                         |  + decks/<name>/overrides    |
                         |  -> report: tagged / generic |
                         |     / UNKNOWN (must be 0)    |
                         +--------------+---------------+
                                        |  compiled deck (list of Card objects)
  +-------------------+     +-----------v-----------+     +--------------------+
  | PILOT PLUGINS     |<--->|  ENGINE CORE          |<--->| POD BUILDER        |
  | baseline pilot    |     |  turn loop, coloured  |     | opponent PROFILES  |
  | + deck plugin     |     |  mana, stack-lite,    |     | (measured in Forge)|
  | (Kykar = today's  |     |  trigger/multiplier   |     | presets: tts, top100|
  |  policy)          |     |  system, RNG per game |     +---------+----------+
  +-------------------+     +-----------+-----------+               ^
                                        | events                    |
                         +--------------v---------------+   +-------+---------+
                         |  EVENT LOG (common schema)   |   | FORGE LAB       |
                         |  same schema as Forge record |   | profile / audit |
                         +--------------+---------------+   | replay / record |
                                        |                   | (Docker + JVM)  |
                         +--------------v---------------+   +-------+---------+
                         |  REPORTING                   |<----------+
                         |  swap test, card flow, loss  |   Forge events use the same
                         |  causes, discrepancy list    |   schema -> diffable
                         +------------------------------+
                                        |
                              CLI:  suite sim|swap|audit|replay|record|profile
```

### 3.2 Card library

Two data sources, one merged record per card.

| Source | What we take | Update rule |
|---|---|---|
| Scryfall oracle JSON (bulk "oracle cards" or per-name fetch, cached on disk) | name, faces, mana_cost, cmc, colors, color identity, type_line, oracle_text, power/toughness/loyalty, keywords, `layout` (normal, split, modal_dfc, adventure, transform), produced_mana | Fetch once per new name; refresh by hand with `suite lib refresh` |
| Forge card scripts (the `.txt` card definitions inside the Forge image, already extracted to `forge/audit/scripts/all_scripts.txt` for the Kykar list) | `A:`/`T:`/`S:`/`R:` lines (activated, triggered, static, replacement abilities), `SVar` (costs, counts), `ManaCost`, `ActivationLimit` | Extracted by a script run inside the Docker image; one index file keyed by name |

Merged record schema (`library/cards/<normalized_name>.json`, plus one big index for speed):
```
{
 "name": "Rhystic Study",              // exact Oracle front name, plus "faces": [...] for MDFC/split
 "layout": "normal",
 "cmc": 3, "mana_cost": "{2}{U}", "colors": ["U"], "type_line": "Enchantment",
 "oracle_text": "...", "pt": null,
 "forge": {"found": true, "script_hash": "...", "triggers": [...], "abilities": [...], "svars": {...}},
 "tags": ["draw_engine", ...],         // output of the auto-tagger
 "tag_source": "auto" | "module:rhystic" | "override:<deck>",
 "behaviour": "module name or null",
 "needs_review": false,
 "audit": {"status": "pass|fail|never", "date": "...", "forge_scenarios": ["bare","engine"]}
}
```

Rules:
- **Name resolution** is exact-Oracle first, then normalised (case, punctuation, Unicode, "//" vs "/"), then front-face-only for MDFC/split (the Phase 2 deck check already found that `Dollmaker's Shop // Porcelain Gallery` and `Wear // Tear` need this). Forge fuzzy-matches typos, so the loader prints "resolved X -> Y" for any non-exact match and refuses ambiguous ones.
- Every record carries an `audit` stamp, so "which cards have never been checked against Forge" is a query, not a memory.
- Reuse what exists: `oracle_cur.json`, `kykar_colors.json`, `kykar_fg_costs.json` and `forge/audit/scripts/all_scripts.txt` are the seed data for the first 93 cards.

### 3.3 Deck loader
Accepts, in this order of detection:
1. Plain text "`1 Card Name`" lines (the format of `Decks/Kykar Flow.txt`), with optional `Commander:` header or the first line as commander.
2. DeckCheck paste format (as in `Kykar Flow (DeckCheck paste 2026-12-29).txt`); the normaliser already used on 2026-12-29 is the starting point.
3. Forge deck JSON (`forge/decks/*.json`: id, label, commander, `cards[{name,count,set,cardNumber}]`).
4. MTGO/Arena style lines with set codes, ignoring set codes.

Output: a compiled deck object (`commander`, `99` card list, basic land counts per type) and a **load report**: counts, resolved/unresolved names, MDFC faces, non-singleton warnings, colour identity violations, cards not in the library. Unresolved cards are a hard error unless `--allow-unknown` is given, and then they are counted as generic blanks and listed in the final summary.

Output to Forge: the same object writes `forge/decks/<id>.json` (replaces `make_deck.js`), so sim and Forge always see the same list.

### 3.4 Auto-tagger

Goal: turn "write tags by hand for 93 cards" into "review a report for 5 to 15 cards".

**Inferred from Oracle text / type line / Forge script (high confidence):**
| Tag | Rule (sketch) |
|---|---|
| `land`, `land_basic`, `land_etb_tapped`, `land_untapped_if` (shock/check/fast/triome), `land_pain`, `land_colours` | Type line "Land"; Forge `ETBTapped`/replacement; Oracle "enters tapped", "pay 2 life", "deals 1 damage to you"; produced colours from `produced_mana` |
| `rock_mana(n, colours)` | Artifact with `{T}: Add ...`, Signets/Talismans via cost-then-add pattern |
| `cantrip`, `draw(n)`, `loot` | "draw a card", "draw N cards", "then discard" |
| `removal_spot`, `removal_exile`, `wipe` | "destroy/exile target", "destroy all", "each creature" |
| `counter` | "counter target" |
| `burn(n)`, `drain` | "deals N damage to any target / each opponent", "loses N life" |
| `tutor(type, zone)` | "search your library" with the type filter and destination |
| `token_maker(n, power)` | "create N ... token" |
| `creature_plain(power, toughness, keywords)` | Creature with only keywords |
| `x_spell`, `extra_turn`, `ramp_land` | Pattern-based |

**Needs a hand-written behaviour module (engine/combo cards), flagged `behaviour_required` by the tagger:**
Any card whose text contains: copy a spell, "whenever you cast ... create/trigger", doubling ("an additional time", "twice that many"), cost modification, replacement effects of tokens/damage/life, "each combat", flip/transform, Class/Saga/Room levels, alternate win conditions, animate-permanent effects (Opalescence/Starfield), monarch/initiative. In the Kykar list these are the roughly 40 cards today carrying special tags (Kykar, Prodigy, Throne, Adaptation, Bombardment, Jin-Gitaxias, Cathars' Crusade, Thousand-Year Storm, Approach, Capstone, Talents, Starfield, Karlach, ...).

Behaviour modules live in `library/behaviours/<card_or_group>.py`, each a small class with: `matches(card)`, hooks it registers (Section 3.5), tests, and a link to the Forge scenario that checks it. A module can serve several cards (for example a generic "spell-copy" module for Reverberate/Dualcaster/Expansion). Many "engine" cards are really the same few mechanics (token doubler, spell copier, extra-trigger enabler, cast trigger); the first job of the module library is to express those mechanics once.

**Override file per deck** (`decks/<deck_id>/overrides.yaml`): force a tag, force a behaviour module, set priority, mark "never cast" (the Phase 2 pilot excluded counters and wraths), mark protected cards, set pilot notes. Overrides are the only per-deck data; everything else comes from the library. The tagger writes `tag_report.md`: tagged count, generic count, behaviour-required list, UNKNOWN list. **Rule: UNKNOWN must be zero and every behaviour-required card must have a module or an explicit "treat as vanilla" override** before the deck can be run.

### 3.5 Engine core

One engine package, no globals, no `exec`. Everything is an object passed around (`Game`, `Player`, `Deck`).

- **Turn loop:** untap, upkeep (with hook list), draw, main 1, combat (extra combats supported), main 2, end step, cleanup. Each phase is a function that calls registered hooks; no phase-specific special cases inside the loop.
- **Mana with colours:** a mana pool per spell cast with coloured/generic/X payment, land and rock colours, painland/Talisman damage, treasure, Spirit-sacrifice style mana as a "mana ability" object. Replaces today's integer-plus-colour-check patches in `kykar_fg.py` (`fg_colors_ok`, painland rules in `kykar_rr.py`).
- **Stack-lite:** an ordered list of spells/abilities with copy and counter support. Not full priority passing: one response window per spell for the opponents' counter/removal profile rolls, and our held instants (Akroma's Will, counters) get a window. This is where "copy a spell" cards (Bombardment, Reverberate, Jin) live.
- **Trigger and multiplier system (generalises the Kykar/Prodigy/Throne/Staff logic):**
  - Every card or token registers `Trigger(event, filter, effect)` objects (event types: `cast`, `etb`, `dies`, `attack`, `damage`, `draw`, `end_step`, `token_created`).
  - **Multipliers** are separate objects that modify triggers rather than copy code: `ExtraTrigger(source_filter, extra_count, condition)`. Harmonic Prodigy and Roaming Throne register `ExtraTrigger` for "Wizard or Mage" sources (Throne: chosen type); Arcane Adaptation registers `AddCreatureType`; Starfield/Opalescence register `Animate(enchantments -> creatures)`; Anointed Procession/Mondrak register `TokenMultiplier`. The engine computes the trigger count as `1 + sum(extra counts that apply)`, so "animated Impact Tremors under Prodigy and Throne triggers three times" falls out of the rules and is checked by the existing Forge scenarios (`forge/RESULTS.md`: Tremors with Starfield + Adaptation = 2, with Prodigy = 4).
  - This replaces the card-by-card `bx_ext` / `bx_animated` / `BX_NOANIM` code and gives one place to test.
- **Combat:** creature objects (or buckets of identical tokens for speed, with explicit rules for splitting) so that non-token attackers such as Harmonic Prodigy can attack and carry lifelink, which the current sim cannot (replay game 404).
- **Opponent model:** consumes a profile (3.6); no opponent cards.
- **RNG:** one `random.Random(seed)` per game, no module-level randomness, no iteration over unordered sets (fixes F8). `PYTHONHASHSEED=0` is set by the CLI.
- **Speed:** bucketed tokens and precompiled trigger tables keep the loop near today's speed. Target: within 2x of today's per-game time (to be measured in Phase 0 and enforced by a perf test).

### 3.6 Pilot plugins
| Layer | Purpose | Source today |
|---|---|---|
| Baseline pilot | Plays any deck decently: land drop with colour need, cast by tag-derived priority (ramp > engines > card draw > threats > interaction held), keep/mulligan on land count and colours, attack when safe, hold counters/removal for threats | Generalises `Game.main_phase` + `PRIO` |
| Deck plugin | The deck's real play pattern: tutor target logic, when to go off (Approach with 14+ mana), when to hold Akroma's Will, Spirit-sacrifice reserve, discard choices, combo detection | Kykar plugin = `kykar_pol.py` + per-card handlers in `kykar_new.py` / `kykar_b3*.py` + `kykar_fg.py` answers |
| Plugin interface | `choose_land`, `choose_cast_order`, `choose_target`, `choose_tutor(candidates)`, `choose_discard`, `mulligan`, `attack`, `respond`, each returning a decision plus a short reason string for the decision trace | New |

Policy toggles keep the existing id scheme (`POL_OFF=discard,mull2,...`), moved into plugin config so every policy can still be A/B tested. The decision-trace flag detectors (F1 to F17 in `kykar_trace_flags.py`) become the pilot's regression checks. The pilot is where decisions differ from Forge's AI by design (Forge's AI is the weak one for this deck); the replay report classifies such mismatches as POLICY, not bugs.

### 3.7 Pod builder and opponent profiles

**Principle (agreed with owner):** measure each opposing deck in Forge and feed *measured profiles* to the fast sim. We do not re-implement the opponents' cards.

Profile schema (`profiles/<deck_id>.json`), one per opponent deck, measured, with sample sizes and intervals:
```
{
 "deck_id": "clb_party_time", "commander": "...", "measured_at": "...", "forge_image": "eb-...",
 "samples": {"goldfish_games": 60, "pod_games": 24},
 "board_power_by_turn":   [t1..t10 mean + p10/p90],   // total power of creatures at end of its own turn
 "evasive_share": .xx,          // damage from fliers/unblockable / total
 "damage_to_us_by_turn":  [ ... ],
 "life_total_trace":      [ ... ],                     // for lifegain/drain decks
 "removal_rate": {"spot_per_turn": .xx, "targets": "creature|any|enchantment"},
 "wipe_rate_by_turn": [ ... ],
 "counter_rate": .xx,            // fraction of our key spells countered
 "draw_denial": {"discard_per_turn": .xx, "tax_effects": [...]},
 "combo_kill": {"p_by_turn": [ ... ]},                // deck-specific win attempts
 "global_effects": {"monarch_p_per_turn": .06, "initiative": ..., "tax": ...},   // flagged, see Section 5
 "life_loss_on_our_turn": {"mean": ..., "source": "Zulaport-style drain"},
 "confidence": "measured|template"
}
```
Today's `ARCH` keys (`g1 g2 ev fb wipe rem ctr combo ct gain burn exp volt`) map onto this schema; the first release converts them 1:1 with `confidence: template`, so nothing breaks.

How a profile is measured in Forge (new `suite profile --deck X`):
1. **Goldfish run:** the deck alone against a passive deck, 8 to 10 of its own turns, 40 to 60 seeds. Reads: board power by turn, damage by turn, mana, cards in hand. About 25 s per game with 2 containers (Phase 0/2 measured about 22 to 33 s median/mean) so 60 games is about 12 to 15 minutes.
2. **Pod run (optional):** the deck in a Forge pod against the *simulated deck's* list (or a neutral list), AI everywhere, 20 to 30 games. Reads: removal events aimed at us, wipes, counters, drain on our turn, monarch/initiative events. About 166 s per game (Phase 3 average) so 24 games is about 1 hour on 2 containers.
3. **Aggregate** with the same event schema as the recorder (3.8) so the code is shared.
4. Mark which numbers are from goldfish (own development speed, no interaction) and which from pod (includes being attacked and interacted with), because pod damage is lower.

Presets:
| Preset | Contents | Source |
|---|---|---|
| `tts` | The owner's TTS pod: today's `PL_TTS` entries with weights `PL_TTSW`. Entries with a real list in `Decks/` or the mtg-tts decks folder get a measured profile; the rest stay `template` and are labelled | `kykar_politics.py`, `Decks/*.txt` |
| `top100` | The 100 commanders in `PL_TOP`: archetype template scaled by win rate today; later measured one by one from public lists if the owner wants | `kykar_politics.py` |
| `forge3` | Urza, Party Time, Riders of Rohan (the three decks in `forge/decks/`) | Phase 3 pod; measured immediately |
| custom | `--pod fileA.txt,fileB.txt,fileC.txt` | Loader + profile cache |

Pod builder: picks 3 opponents per game (weighted, seeded), assigns seats and turn order, applies **table politics** (today `PL_POL`) as a separate optional module, and reports the pod composition in the output.

### 3.8 Event logging: one schema for Forge and the sim
Use the existing replay schema `replay/1` (`forge/replay/SCHEMA.md`) as the single common schema, extended where the sim needs to say things Forge's log cannot.

Core events (all with `turn, seat, seat_turn, phase`): `turn_begin, mulligan, land_played, cast{kind,card,cmc,targets}, resolved, zone_move{from,to,how,cause,action}, token_created{power,toughness,cause}, attackers, blockers, damage_player, damage_card, life, counters, scry, shuffle`; plus per-turn `turn_states` (life, hand, library, lands tapped, creatures, tokens, total_power, noncreature permanents).

Additions for the suite (all optional on the Forge side):
| Addition | Why |
|---|---|
| `mana_spent{card, pool}` | Forge's record does not have it (listed in its MISSING_FIELDS); the sim knows it. Derived for Forge from tapped-land deltas |
| `tutor{card, found, candidates_seen}` | Group stat "tutor targets" |
| `group_id` for cards cast in the same turn/chain | Group stat "cards played together" |
| `loss_cause` on game end | Defined below |
| `decision{kind, chosen, reason}` | Sim only; feeds decision traces |

**Loss-cause taxonomy** (computed the same way for sim and Forge records, from the event stream so it is comparable): killed by commander damage; killed by combat from board; killed by burn/drain/direct life loss; killed by combo (opponent win condition); decked; out-of-resources stall then died to board; died with wipe in hand (held too long); died after our key spell was countered; died after our board was wiped. Rules documented in code comments; every category must be derivable from events, no free text.

**Group statistics** produced from events: cards cast in the same turn (pair/triple counts), cast order, tutor targets by situation, tokens by source and turn, mana available vs spent per turn, first Kykar-style engine turn, turns with zero plays, cards stuck in hand at death.

### 3.9 Reporting
| Report | Content | File |
|---|---|---|
| `summary.txt` | <= 15 lines: win %, interval, loss causes top 3, speed, noise statement, verdict; written first so a phone chat can just read it | per run folder |
| Swap test | Paired A/B: same seed, same shuffle (the phase2 trick: permutation of 99 positions so a swapped card keeps its slot), difference with 95% interval, "real / inside noise" verdict, number of seeds where the games actually differed | `swap_<a>_<b>.md` |
| Card flow | For each card: cast rate, turn first cast, in-hand-at-death rate, tutor frequency, damage/tokens attributed by source; explicitly not "won when played" | `cardflow.md` |
| Loss-cause table | Taxonomy above, by pod, by opponent | `losses.md` |
| Discrepancy list | Every place the sim differs from Forge (audit mismatches, replay first-divergence by class) with class tags `HARNESS / POLICY / MODEL GAP / RULE / OPPONENT INPUT / UNEXPLAINED` (the replay report's classes) | `discrepancies.md` |
| Raw | `games.jsonl` (one line per game), `events/` (only if `--trace N`) | per run folder |

Run folder: `runs/YYYY-MM-DD_HHMM_<deck>_<pod>_<cmd>/` with `config.json` (full arguments, library version hash, engine version, git or file hash, Forge image tag, seed) so any number can be re-produced.

### 3.10 CLI

One entry point `suite` (a Python module run as `python suite.py ...`, a `suite.bat` wrapper for the PC). All commands write a run folder and print a short summary.

```
suite lib add "Decks/Kykar Flow.txt"            # resolve names, build/refresh library records, print tag report
suite lib report <deck>                         # tagged / generic / behaviour-required / UNKNOWN
suite sim    --deck "Decks/Kykar Flow.txt" --pod tts --games 10000 [--seed 1] [--goldfish]
suite swap   --deck <deck> --out "Caretaker's Talent" --in "Sink into Stupor" --pod tts --games 10000
suite swap   --deck <deck> --pairs swaps.txt --pod top100 --games 6000      # many swaps, one table
suite audit  --deck <deck> [--cards A|B] [--boards bare,engine,engine_wiz]  # Forge vs sim per card
suite replay --deck <deck> --records forge/replay/                          # forced replay test
suite record --deck <deck> --pod forge3 --games 15 --seed 400               # record Forge pod games
suite profile --deck <opponent deck> --goldfish 60 [--pod 24]               # measure an opponent
suite gate   --deck <deck>                                                  # whole validation gate (Section 4)
suite regress                                                               # golden masters + tests
```

Example phone workflow: owner types "run swap Talent for Stupor on TTS 10k"; agent runs `suite swap ...`, replies with the 10-line `summary.txt`, files stay in `runs/`.

---

## 4. Validation pipeline for onboarding a NEW deck

### 4.1 Steps
| Step | Command | What it does | Reuses |
|---|---|---|---|
| 1 Load + auto-tag | `suite lib add deck.txt` | Resolve names, build records, tag, produce `tag_report.md` | new loader/tagger; `cover` mode idea in `kykar_unified.py` |
| 2 Write behaviour modules / overrides | manual (agent assisted) | One module per engine/combo card the tagger flags; overrides file | module library |
| 3 Card audit in Forge | `suite audit --deck` | Every non-basic card: same scripted scenario in Forge and sim on 3 boards (`bare`, `engine`, `engine_wiz`-style boards chosen from the deck's own engine cards), diff | `forge/audit/forge_audit.js`, `sim_audit.py`, `diff.py`, `boards.json` generalised (boards become deck-defined) |
| 4 Record real games | `suite record --deck --pod --games 15` | 15+ all-AI Forge pods with the deck, full event record | `forge/record.js`, `RecServer.java` |
| 5 Replay test | `suite replay` | Force sim to Forge's draws and plays; compare end-of-own-turn state; classify first divergences | `kykar_replay.py` generalised |
| 6 Decision-trace review | `suite trace --games 45` | 45 traced sim games plus the F-flag detectors; human (or agent) reads flagged ones | `kykar_trace.py`, `kykar_trace_flags.py` |
| 7 Opponent profiles | `suite profile` for any pod deck lacking one | Measured profile | new |
| 8 Gate | `suite gate` | Applies thresholds below and writes `GATE.md`: PASS / CONDITIONAL / FAIL | new |

### 4.2 Acceptance thresholds (proposed; the owner should confirm, see Section 7)
| Check | Pass | Conditional | Fail | Today's Kykar number for reference |
|---|---|---|---|---|
| UNKNOWN cards after load | 0 | | any | cover mode lists unknowns |
| Behaviour-required cards without module or explicit override | 0 | | any | n/a |
| Card audit: unexplained mismatches (after known harness artifacts) | <= 5% of audited card x board pairs and every one has a written reason | 5 to 10% | > 10% or any unexplained mismatch on a win-condition card | 23 of 219 pairs = 10.5% (after fixes it was intended to fall; re-run needed) |
| Replay: clean own-turn share before first divergence | >= 70% and median >= 6 clean own turns | 55 to 70% | < 55% | 60.4% (84/139), median 5 |
| Replay: unexplained first divergences | <= 1 per 15 games, no "sim never does X" model gap on a card with a role | 2 to 3 | more | about 1 of 15 |
| Replay forced-action problems after first divergence (`draw_not_modelled`, `cannot_afford`) | 0 before first divergence | | any | 0 before divergence (2 each after) |
| Rule/behaviour tests | 100% pass; at least 1 test per behaviour module | | any failure | 217/217 and 55/55 |
| Sim vs Forge pod win rate | Sim estimate inside Forge's 95% interval with at least 24 games, or documented reason | | Outside with >= 60 Forge games | Sim TTS 35% / Top100 53% vs Forge 37.5% (21 to 57%): inside, but 24 games cannot tell them apart |
| Determinism | Same seed, same result across two processes | | any difference | known issue F8 |
| Speed | within 2x of baseline per game | | slower | measure |

Thresholds are intentionally not tied to win rate. A high replay-clean share means the *mechanics* match; it says nothing about win rate and the report will say so.

### 4.3 Regression gate on every sim change
`suite regress` runs automatically before any change to engine, library, plugin or profile code is accepted (the agent runs it; there is no CI server):
1. **Golden masters:** fixed-seed output of N games (for example 300 per pod) for each registered deck, compared byte-for-byte to the stored master. Intentional changes update the master with a changelog line (using the existing `SIM_FIX_LOG.md` habit). Uses the `golden-master-testing` skill's conventions.
2. **Unit tests:** every behaviour module test plus today's 217 + 55.
3. **Mini audit:** the 8 to 10 highest-risk cards on 2 boards in Forge (about 5 minutes) when a rule-affecting file changed.
4. **Replay smoke:** 3 recorded games, must stay at or above the recorded clean-turn counts.
5. **Win-rate drift report:** 2,000 games per pod before/after; flag any shift larger than 1 point (noise at 10,000 games is about +/-0.5 points) and require a one-line reason.
6. **Perf check:** games per second not worse than 2x baseline.
Cheap parts (1, 2, 5, 6) run every time (about 5 to 10 minutes); Forge parts (3, 4) run when the change touches rules.

---

## 5. Accuracy policy: what the tool will and will not claim

### 5.1 It will claim
- A win rate and loss-cause breakdown for a stated deck and pod, with the **sample size and a 95% interval** (binomial: at 10,000 games about +/-0.5 points; at 1,000 about +/-1.5 points; at 300 about +/-3 points).
- A swap result only with a **paired** test and the share of seeds where the games actually differed (Phase 2 showed a one-card swap changes only about 8% of seeds, so effective sample size is small; the tool reports that).
- A mechanics statement ("Prodigy + Adaptation animates N enchantments and triggers Tremors X times") only if a Forge scenario backs it; otherwise labelled **unverified**.
- Per card: audit status (pass / fail / never audited).

### 5.2 It will not claim
- **That a card is good because it was played in games that were won.** Survivorship and timing bias. Card judgement comes only from paired swap tests and mechanics checks, and even then it is "inside noise" or "moves win rate by X +/- Y", never a verdict on fun.
- **Absolute win rates as truth.** They depend on opponent profiles and pilot quality. Reports label them "sim estimate vs this pod model". The Phase 3 result shows the weakness: 24 Forge games (37.5%, interval 21 to 57%) cannot distinguish a 30% and a 48% sim estimate.
- **Anything from Forge-AI pilot win rates about deck power.** Forge's AI does not plan Replenish, Approach chains or holding Akroma's Will. Forge pod games are used for calibration of mechanics and opponent behaviour only.
- **Seed-reproduced Forge games.** The engine does not reproduce games from a seed; Forge seeds only label games. Pairing in Forge goldfish works by replacing the library order (Phase 2 method), not by the engine seed.

### 5.3 Noise rules (the owner's tolerance)
- **Win-rate differences inside 3 points are treated as "no difference"** and reported as such; **loss-rate differences inside 5 points** likewise (the owner's working tolerance: "inside 3 points of win / 5 of loss"). The tool prints both the raw difference and the verdict.
- A difference above tolerance but with a paired interval including 0 is "unproven", not "real".
- Differences under about 1 point in a staged A/B are always "noise" (as the replay-fix stage table already says).

### 5.4 Opponent-dependent and global rules are flagged
Rules whose effect depends on what opponents have, which a profile can only approximate, are flagged **ASSUMPTION** in the summary with the value used:
- **Monarch**: today `RR_MON_P = .06` per opposing turn (27 maker resolutions over 452 opposing turns in 15 recorded games). It moved the Kykar win rate by about +3 to +4 points (about 2/3 of the whole +4.1/+4.4 rule-fix gain), and without any opponent monarch the total gain was only +0.7/+0.2. The suite prints "monarch p = X (assumption)" whenever it is on, and offers `--monarch off` as the owner has used ("turn monarch off").
- Initiative, tax effects (Rhystic-style), life drain on our turn (Zulaport), stax, extra combats for opponents.
- Table politics (`PL_POL`).
- Anything in a profile with `confidence: template`.

Each such flag appears in `summary.txt` so a phone reader sees it without opening files.

---

## 6. Build plan

Estimates are agent working time on this PC (6 cores, Docker 29, 32 GB RAM). Forge containers: 2 at once at `--cpus 2` each, so at most 4 cores for Forge and never alongside a big Python sim batch (owner rule: do not run many heavy jobs at once).

### 6.1 Phases
| Phase | Work | Output | Agent time | CPU / wall | Depends on | Parallel? |
|---|---|---|---|---|---|---|
| **P0 Safety net** | Golden master of the current Kykar chain: fixed-seed outputs (TTS/Top100, several hundred games, plus the card-audit sim results and replay result files), test run, timing of games per second, `PYTHONHASHSEED=0` pinned. No refactor. | `golden/kykar_*`, baseline timing, list of what is not deterministic | 0.5 to 1 day | 15 to 30 min, one core | none | no (do first) |
| **P1 Library + loader** | Scryfall cache and Forge-script index builder; library schema; deck loader (txt, DeckCheck, Forge JSON); name resolution; load report; reuse `oracle_cur.json`, `kykar_colors.json`, `kykar_fg_costs.json`, `all_scripts.txt` | `library/`, `suite lib add/report` | 1 to 2 days | Scryfall fetch minutes, script extraction ~10 min Docker | P0 | yes with P2 research |
| **P2 Auto-tagger** | Rules in 3.4; `tag_report.md`; compare auto-tags against the hand-written Kykar tags as a test (agreement %, every disagreement reviewed) | tagger + agreement table | 1 to 2 days | light | P1 | with P3 |
| **P3 Common event schema + reporting** | Event emitter in current sim (wrapper only, no behaviour change); mapper from `replay/1`; loss-cause taxonomy; group stats; `summary.txt`; swap test report | `suite sim/swap` on the *old* engine via adapter | 1.5 days | light | P0 | yes with P1/P2 |
| **P4 Opponent profiles** | Profile schema; converter from `ARCH`; `suite profile` goldfish runs on the 3 Forge precons then on the owner's TTS pod decks that have lists; plug profiles into the sim's opponent model | `profiles/*.json`, profile plumbing | 2 to 3 days | Forge: 60 goldfish games per deck about 12 to 15 min; pod runs about 1 h per 24 games; 6 to 10 decks = 3 to 6 h of Forge wall time at 2 containers | P0; P3 for shared schema | mostly parallel to P5 |
| **P5 New engine core** | Package with no globals; turn loop; coloured mana; stack-lite; trigger/multiplier system; combat with real creatures; behaviour-module interface; port the Kykar cards as modules; Kykar pilot plugin; run both engines side by side until golden master matches (within explained, written differences) | new engine passing the Kykar golden master | 7 to 12 days (largest block) | tests are light; side-by-side 10k games: 2 to 4 min each | P1, P2, P3 | split into 3 builder agents (mana/stack, triggers/multipliers + modules, pilot plugin) plus 1 independent checker |
| **P6 Generalise Forge harness** | One shared Node/Python harness for start/stop/prompt/snapshot (replacing duplicated code in phase0/2/3, audit, record); deck-defined audit boards; generalise `kykar_replay.py` to any deck | `suite audit/replay/record` for any deck | 3 to 4 days | audit ~219 pairs took roughly an hour or two; record 15 games about 1 h | P1; P5 for replay of new engine | audit part parallel to P5 |
| **P7 Second deck onboarding (proof)** | Pick one non-Kykar deck, run the full Section 4 pipeline, record all friction, fix the tool | `GATE.md` for deck 2; list of tool fixes | 3 to 5 days | Forge about 3 to 5 h | P1 to P6 | no |
| **P8 Regression gate + presets** | `suite regress`, `suite gate`; `tts`, `top100`, `forge3` presets; retire per-deck forks (move 16 `*_sim.py` to `legacy/`); docs and a phone cheat sheet | gate, presets | 2 days | gate ~10 min per run | P5, P6 | partly parallel |

Total: roughly 20 to 30 agent-days of work, spread over several weeks of wall-clock. Cheapest useful stop points: after P0 + P1 + P3 (reports and loader on the old engine, about 4 days) and after P4 (measured opponents, which targets the biggest accuracy gap F6).

### 6.2 Agent plan (owner preference: builder + independent checker)
- Each phase: one builder agent (strongest model for engine, tagger and gate) and one independent checker (cheaper model for routine checks, strongest for engine and security-critical logic, per owner instructions).
- Run the `/jr-programmer-suite` on meaningful new code (engine core, tagger, loader).
- Parallel slots (max 2 heavy processes at a time): P1 || P3; P2 || P3; P4 (Forge) || P5 (design/code, light CPU). Never run the Forge profile batch while a 10,000-game sim sweep is running.
- Stop launching agents at 95% weekly usage (owner rule); check usage before each phase.

### 6.3 Risks
| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | **Restructuring the 31 to 35 module chain changes Kykar results silently** | High | High | P0 golden master first; side-by-side engines; every intentional difference written in the fix log; do not delete the old chain until P5 matches. Note the chain's own monkey-patching means "equivalent" is hard; accept a documented tolerance rather than byte-identical, but only after a first byte-identical port attempt of each layer |
| R2 | **Forge is slow**: about 25 to 33 s per goldfish game, about 166 s per pod game (one hit 594 s), big token boards much worse | Certain | Medium | Forge is used for audits, profiles, calibration only; never for 10,000-game sweeps; cap game length; cache profiles; run overnight batches; 2 containers |
| R3 | **Seeds do not reproduce Forge games** | Certain (measured) | Medium | Paired designs use library re-ordering (Phase 2 method), replay uses recorded draws; Forge seeds are labels only; sample sizes sized accordingly |
| R4 | **Auto-tagging is wrong for tricky cards, and wrong tags are silent** | Medium | High | Agreement test against hand tags; the gate requires a Forge audit per card; `needs_review` list; conservative default: unknown mechanic = `behaviour_required`, not "vanilla" |
| R5 | **Forge's AI is a weak pilot**, so recorded games show AI choices (loots, tutor targets, painland payment) the sim will rightly not copy | Certain | Medium | The replay classes POLICY / RULE-ADJACENT are reported, not counted as bugs; thresholds use the share of *mechanics* mismatches; the 40% divergences in the current replay are mainly policy, harness input, and 3 to 4 real model gaps, not variance |
| R6 | **Opponent profiles measured in goldfish overstate opponent speed** (no interaction), pod-measured numbers have wide intervals | High | Medium | Store both; use pod-measured where sample >= 24 else goldfish with a discount factor calibrated once against pod runs; show `confidence` |
| R7 | Scope creep: re-implementing opponents' cards or full rules | Medium | High | Non-goals; profile-only opponents; behaviour modules only for the deck being simulated |
| R8 | The engine rewrite (P5) is 7 to 12 days and could stall | Medium | Medium | Value is delivered earlier by P0 to P4 on the old engine; P5 can be cut to "wrap the old chain behind the new interface" if needed |
| R9 | Docker/image drift (the harness image tag `eb-*` changes, Forge scripts change) | Medium | Medium | Record the image tag in every run `config.json`; library stores script hashes; gate warns on drift |
| R10 | CPU contention on 6 cores slows everything and wrecks timing measurements | Medium | Low | Scheduler rule: one heavy job class at a time; perf tests run alone |

### 6.4 The five biggest risks (short list)
R1 (silent change to Kykar results during restructure), R2 (Forge is too slow for volume), R4 (wrong auto-tags that stay silent), R5 (Forge AI differences read as sim bugs, or the reverse), R6 (opponent profiles biased by goldfish measurement). R3 (seeds) is certain but already worked around.

---

## 7. Open decisions for the owner (recommended default in bold)

1. **Name and location.** Is `suite` inside `Decks/sims/suite/` fine, with the old chain kept in `legacy/` until proven? **Yes.**
2. **First proof deck (P7).** Which non-Kykar deck should be the second one? **A deck with an existing sim fork and a small combo core (for example Arcades or Azlask) so a comparison with its old sim exists.**
3. **Engine rewrite or wrap?** Rebuild the engine core cleanly (P5, 7 to 12 days) or wrap the old chain behind the new interface and only add library, profiles, reports? **Wrap first (P0 to P4), then rebuild only if wrapping blocks the second deck.**
4. **Acceptance thresholds** (4.2): replay clean-turn share >= 70%, audit unexplained mismatches <= 5%. **Accept as proposed; revisit after the second deck.**
5. **Monarch and other opponent-dependent rules** on by default? **Off in headline numbers, on as a labelled sensitivity run** (it moved Kykar by about 3 to 4 points, bigger than the owner's 3-point tolerance).
6. **Which opponent decks get measured?** Start with the 3 Forge precons (already have JSON), then TTS-pod decks for which a list exists. **Owner supplies lists for the top 6 TTS opponents by weight (Sythis 33, Thurid 9, Omnath 6, Exdeath 5, ...).** Where is the authoritative source for those lists (`Decks/` or mtg-tts `decks/`)?
7. **Top 100 preset:** keep archetype templates scaled by win rate, or measure from public decklists? **Keep templates and label as `template`; measure only if a result depends on a specific commander.**
8. **Full Forge pod calibration** (optional, about 1 hour per 24 games): how many games per deck onboarding? **24 on first onboarding, 60 before trusting an absolute win rate.**
9. **Protected cards.** Should the tool read the owner's protected-card list and never propose cutting those? **Yes, per-deck file `protected.txt`.**
10. **Where should run folders live** and how long to keep them? **`Decks/sims/suite/runs/`, keep last 30 runs, golden masters forever.**
11. **Retire the 16 per-deck `*_sim.py` files and about 100 old `kykar_*.py` experiments?** **Move, never delete, to `legacy/` after P8.**
12. **Pilot quality target.** Is "plays like the current Kykar policy" enough for deck 2, or should the baseline pilot be tuned per deck from decision-trace review? **Per deck, via the plugin, reviewed with 45 traces.**

---

## 8. Appendix

### 8.1 Proposed file layout
```
Decks/sims/suite/
  suite.py                    CLI entry (also suite.bat)
  README.md                   (short; phone cheat sheet)
  engine/                     no globals
    game.py  turn.py  mana.py  stack.py  triggers.py  combat.py  rng.py
  library/
    scryfall_oracle.json      cached bulk or per-name
    forge_scripts_index.json
    cards/                    merged records, one per card
    behaviours/               hand-written engine/combo modules + tests
    tagger.py  resolver.py
  decks/
    <deck_id>/
      deck.txt  overrides.yaml  protected.txt  tag_report.md  GATE.md
  pilots/
    baseline.py
    kykar.py                  today's policy (pol_*, fg answers, tutor lists)
  pods/
    profiles/<deck_id>.json   measured profiles
    presets/tts.yaml  top100.yaml  forge3.yaml
    builder.py  politics.py
  forge/                      generalised harness (from sims/forge/)
    harness.js                shared start/prompt/snapshot/end driver
    audit.js  record.js  profile.js  RecServer.java
    scenarios/  boards/
  events/
    schema.md                 replay/1 + additions
    reader_forge.py  writer_sim.py  loss_causes.py  groups.py
  reports/                    templates for summary, swap, cardflow, losses, discrepancies
  golden/                     fixed-seed masters per deck
  tests/                      unit + behaviour module tests
  runs/                       dated output folders (git-ignored equivalent)
  legacy/                     old kykar_* chain and *_sim.py forks (moved, not deleted)
```

### 8.2 Glossary
| Term | Meaning |
|---|---|
| Pod | The four-player game table: our deck plus three opponents |
| Profile | A table of numbers describing an opposing deck's behaviour (how fast, how much removal, how many wipes ...), measured in Forge |
| Archetype template | A hand-guessed profile used when we have no measurement |
| Card library | Stored data on every card (Oracle text plus Forge script) so the sim can look cards up |
| Auto-tagger | Code that reads card text and labels what it does (ramp, draw, removal ...) |
| Behaviour module | A hand-written piece of code for a card whose effect is too special to infer |
| Override file | Per-deck file that corrects or forces the tagger's choices |
| Trigger / multiplier | A trigger is "when X happens, do Y"; a multiplier changes how many times or how strongly triggers happen (Prodigy, Throne, Procession) |
| Pilot | The decision-making part: what to cast, when to attack, what to tutor |
| Pilot plugin | A deck-specific set of play rules added on top of the baseline pilot |
| Goldfish | Playing a deck alone (or against a passive opponent) to see how fast it develops |
| Golden master | Saved output of the current sim with fixed seeds; later versions must reproduce it so refactors do not change results by accident |
| Paired test (swap test) | Two lists played with the same shuffles so only the swapped card differs |
| Replay test | Making the sim follow a recorded Forge game's draws and plays and checking it ends each turn in the same state |
| First divergence | The first turn where the sim's state differs from Forge's during a replay; later turns are not counted as clean |
| Audit (per-card) | Same scripted scenario run in Forge and in the sim for one card, then compared |
| Harness | The code that starts Forge in Docker, sends commands and reads results |
| Event schema | Common format (`replay/1`) for "what happened" records from both Forge and the sim |
| Loss cause | The classified reason a game was lost (commander damage, combat, burn, combo, decked, ...) |
| Noise range | How far a result can move by chance alone; differences inside it are not evidence |
| MDFC | Modal double-faced card (two faces, one name with `//`) |
| ETB | Enters the battlefield |
| Forge | The open-source MTG rules engine used as the source of truth; the harness runs it headless in Docker |
