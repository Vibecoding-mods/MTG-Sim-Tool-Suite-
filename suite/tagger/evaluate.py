"""Compare the auto-tagger with the hand-written Kykar sim tags and write docs/TAGGER_EVAL.md.

Usage:  python -m suite.tagger.evaluate [--deck decks/kykar_flow.txt] [--out docs/TAGGER_EVAL.md] [--refresh]

Hand-written tags come from src/kykar_unified.py's card table (suite/tagger/kykar_handtags.json, produced by
dump_handtags.py in a subprocess; the sim itself is never modified). '--refresh' regenerates that JSON.

VOCABULARY MAPPING (hand sim -> tagger). Anything not in the table is a CARD-SPECIFIC sim rule
(an engine/combo card that the sim codes by hand); an auto-tagger result for such a card is only
acceptable if the tagger says needs_module.
"""
import argparse
import collections
import glob
import json
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from suite.library import CardLibrary          # noqa: E402
from suite.tagger import tag_card              # noqa: E402
from suite.tagger.decklist import read_deck    # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
HAND_JSON = os.path.join(HERE, "kykar_handtags.json")

# hand-sim card type -> tagger type (same names on purpose; 'Basic' is the sim's basic-land slot)
TYPE_MAP = {"land": "land", "rock": "rock", "art": "art", "inst": "inst", "sorc": "sorc",
            "ench": "ench", "creature": "creature", "pw": "pw"}

# hand-sim generic tag -> tagger class (compared). Several sim tags collapse onto one class.
TAG_MAP = {
    "counter": "counter",
    "cantrip": "cantrip",
    "removal": "removal",
    "protect": "protect",
    "tutor_ench": "tutor",
    "tutor": "tutor",
    "ritual": "ritual",
    "prison": "attack_tax",
    "anthem": "anthem",
    "akroma_v": "wipe",       # Akroma's Vengeance: the sim's own name for a destroy-all
    "seeker": "tutor",        # Spellseeker: ETB tutor of an instant/sorcery
}
# hand tags that mean "a mana rock giving N net mana" (type 'rock' + attrs.mana_net)
MANA_TAGS = {"mana1": 1, "mana2": 2}
# tagger tags that belong to a compared class (tagger side of the mapping)
TAGGER_CLASSES = ["counter", "cantrip", "removal", "protect", "tutor", "ritual", "attack_tax", "anthem", "wipe"]


def tagger_classes(res):
    return {c for c in TAGGER_CLASSES if c in res["tags"]}


def hand_classes(hand):
    return {TAG_MAP[t] for t in hand["tags"] if t in TAG_MAP}


def hand_specific(hand):
    return [t for t in hand["tags"] if t not in TAG_MAP and t not in MANA_TAGS]


def load_hand(deck, refresh):
    if refresh or not os.path.exists(HAND_JSON):
        subprocess.run([sys.executable, os.path.join(HERE, "dump_handtags.py"), deck, HAND_JSON], check=True)
    with open(HAND_JSON, encoding="utf-8") as f:
        return json.load(f)


def evaluate(deck, refresh=False):
    lib = CardLibrary()
    hand = load_hand(deck, refresh)
    rows = []
    for name, count in read_deck(deck):
        rec = lib.get(name)
        res = tag_card(rec)
        h = hand.get(name)
        row = {"name": name, "count": count, "res": res, "hand": h}
        # comparisons
        if h is None:
            row["hand_type"] = None
            row["verdict"] = "not in hand-written table"
        else:
            row["hand_type"] = h["type"]
        rows.append(row)
    return rows


def judge(rows):
    """Fill row['verdict'] and aggregate statistics."""
    stats = {c: collections.Counter() for c in TAGGER_CLASSES}   # per class tp/fp/fn on confident cards
    miss_all = {c: 0 for c in TAGGER_CLASSES}                    # hand has class but tagger marked needs_module
    type_ok = type_bad = 0
    disagreements, special = [], []
    for r in rows:
        res, h = r["res"], r["hand"]
        r["flags"] = []
        if res["needs_module"]:
            if h:
                for c in hand_classes(h):
                    miss_all[c] += 1
            r["verdict"] = "module" + ("" if h is None or hand_specific(h) else " (hand sim treats it as generic)")
            continue
        # confident card
        if h is None:
            r["verdict"] = "confident; no hand tags (sim: not in table)"
            r["flags"].append("not_in_sim_table")
            continue
        ok = True
        if TYPE_MAP.get(h["type"]) != res["type"]:
            ok = False; type_bad += 1
            r["flags"].append(f"type hand={h['type']} auto={res['type']}")
        else:
            type_ok += 1
        hc, tc = hand_classes(h), tagger_classes(res)
        for c in TAGGER_CLASSES:
            if c in hc and c in tc:
                stats[c]["tp"] += r["count"]
            elif c in tc and c not in hc:
                stats[c]["fp"] += r["count"]; ok = False
                r["flags"].append(f"auto has {c}, hand does not")
            elif c in hc and c not in tc:
                stats[c]["fn"] += r["count"]; ok = False
                r["flags"].append(f"hand has {c}, auto does not")
        mana = [MANA_TAGS[t] for t in h["tags"] if t in MANA_TAGS]
        if mana or res["type"] == "rock":
            net = res["attrs"].get("mana_net")
            if not mana or net != mana[0] or res["type"] != "rock":
                ok = False; r["flags"].append(f"mana hand={mana} auto net={net}")
        sp = hand_specific(h)
        if sp:
            special.append((r["name"], sp))
            r["flags"].append("sim has card-specific rule: " + ",".join(sp))
        r["verdict"] = "AGREE" if ok and not sp else ("AGREE (but sim has a special rule)" if ok else "DISAGREE")
        if not ok:
            disagreements.append(r["name"])
    return stats, miss_all, type_ok, type_bad, disagreements, special


def pr(tp, fp, fn):
    p = f"{tp / (tp + fp):.2f}" if tp + fp else "n/a"
    rc = f"{tp / (tp + fn):.2f}" if tp + fn else "n/a"
    return p, rc


def write_report(rows, out, deck_rel):
    stats, miss_all, type_ok, type_bad, disagreements, special = judge(rows)
    conf = [r for r in rows if not r["res"]["needs_module"]]
    mod = [r for r in rows if r["res"]["needs_module"]]
    n_cards = sum(r["count"] for r in rows)
    n_conf_cards = sum(r["count"] for r in conf)
    agree = [r for r in conf if r["verdict"].startswith("AGREE")]
    pure = [r for r in conf if r["verdict"] == "AGREE"]
    L = []
    L.append("# Tagger evaluation: auto-tags vs the hand-written Kykar sim tags\n")
    L.append(f"Generated by `python -m suite.tagger.evaluate` on `{deck_rel}`. Hand tags = the `K.card(...)` table of the full "
             "unified chain (`src/kykar_unified.py`, read in a subprocess, sim untouched).\n")
    L.append("## Result\n")
    L.append(f"- **{len(conf)} of {len(rows)} distinct entries ({n_conf_cards} of {n_cards} cards by copy count) are auto-tagged "
             f"confidently** (needs_module = False).")
    L.append(f"- **{len(mod)} entries need a behaviour module** (needs_module = True).")
    L.append(f"- Of the {len(conf)} confident entries: type agrees on {type_ok} of {type_ok + type_bad}; "
             f"{len(agree)} agree fully on type + tag classes + mana, {len(disagreements)} disagree"
             + (f" ({', '.join(disagreements)})" if disagreements else "") + ".")
    L.append(f"- {len(pure)} agree and the sim has no special rule for them; {len(special)} agree on the generic part "
             "but the sim carries an extra card-specific rule the tagger does not know (listed below).")
    L.append("")
    L.append("## Vocabulary mapping (hand sim -> tagger)\n")
    L.append("| Hand-sim | Tagger | Note |\n|---|---|---|")
    L.append("| type `land` / `rock` / `art` / `inst` / `sorc` / `ench` / `creature` / `pw` | same names | the tagger deliberately reuses the sim's type vocabulary |")
    L.append("| `Basic` (sim slot) | `land` + `land_basic` | basics are one slot in the sim |")
    for k, v in TAG_MAP.items():
        L.append(f"| tag `{k}` | class `{v}` | |")
    L.append("| tag `mana1` / `mana2` | type `rock` and `attrs.mana_net` = 1 / 2 | net mana per tap after activation cost (Signet = 1) |")
    L.append("| every other sim tag (`crusade`, `prodigy`, `mentor`, `slip`, `akroma_v`, ...) | none | card-specific sim rule: the tagger must say needs_module, or the card is reported below |")
    L.append("")
    L.append("## Precision and recall per tag class (confident cards only, weighted by copies)\n")
    L.append("Precision = of the cards the tagger gave the class, how many the hand sim also tagged. Recall = of the cards the "
             "hand sim tagged, how many the tagger found *among confident cards*. 'Lost to module' = hand-tagged cards the tagger "
             "refused to auto-tag (needs_module), i.e. the real coverage cost.\n")
    L.append("| class | TP | FP | FN | precision | recall (confident) | lost to module |\n|---|---|---|---|---|---|---|")
    for c in TAGGER_CLASSES:
        s = stats[c]
        p, rc = pr(s["tp"], s["fp"], s["fn"])
        L.append(f"| {c} | {s['tp']} | {s['fp']} | {s['fn']} | {p} | {rc} | {miss_all[c]} |")
    L.append("")
    L.append("Type agreement is reported above. Note the hand sim only tags what it models: a tagger class the sim does not model "
             "for a card (for example `draw` on Skullclamp, `wipe` on Akroma's Vengeance) is not compared.\n")
    if special:
        L.append("## Confident cards where the sim has an extra card-specific rule\n")
        for n, sp in special:
            L.append(f"- **{n}**: sim tags `{', '.join(sp)}`. The tagger's generic tags are right, but the sim code does more; "
                     "the orchestrator should keep a module/override for it.")
        L.append("")
    L.append("## Per-card table\n")
    L.append("`AUTO` = needs_module False. Status is the comparison with the hand sim.\n")
    L.append("| # | Card | auto type | hand type | status | conf | auto tags / reasons | hand tags | flags |\n|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        res, h = r["res"], r["hand"]
        if res["needs_module"]:
            why = ", ".join(n.replace("needs_module: ", "") for n in res["notes"] if n.startswith("needs_module"))
            st, tg = "MODULE", why
        else:
            st, tg = "AUTO " + r["verdict"], " ".join(res["tags"])
        L.append(f"| {r['count']} | {r['name']} | {res['type']} | {h['type'] if h else '-'} | {st} | {res['confidence']:.1f} | "
                 f"{tg} | {' '.join(h['tags']) if h else '-'} | {'; '.join(r['flags'])} |")
    L.append("")
    L.append("## Cards that need a module, grouped by reason\n")
    by = collections.defaultdict(list)
    for r in mod:
        for n in r["res"]["notes"]:
            if n.startswith("needs_module: "):
                by[n.split(": ", 1)[1]].append(r["name"])
    for k in sorted(by, key=lambda x: -len(by[x])):
        L.append(f"- `{k}` ({len(by[k])}): {', '.join(by[k])}")
    L.append("")
    return "\n".join(L), stats


def opponent_section(lib):
    out = ["## Opponent decks (forge/decks)\n",
           "| deck | distinct | auto | needs module | copies auto / total | not in library |\n|---|---|---|---|---|---|"]
    detail = []
    for f in sorted(glob.glob(os.path.join(ROOT, "forge", "decks", "*.json"))):
        base = os.path.basename(f)
        if base.startswith("kykar"):
            continue
        n_auto = n_mod = c_auto = c_all = 0
        miss = []
        mods = collections.Counter()
        for name, count in read_deck(f):
            rec = lib.get(name)
            if rec is None:
                miss.append(name); continue
            res = tag_card(rec)
            c_all += count
            if res["needs_module"]:
                n_mod += 1
                for n in res["notes"]:
                    if n.startswith("needs_module: "):
                        mods[n.split(": ", 1)[1]] += 1
            else:
                n_auto += 1; c_auto += count
        out.append(f"| {base} | {n_auto + n_mod} | {n_auto} | {n_mod} | {c_auto} / {c_all} | {len(miss)} |")
        detail.append((base, mods))
    out.append("")
    for base, mods in detail:
        out.append(f"- {base}: top reasons: " + ", ".join(f"{k} {v}" for k, v in mods.most_common(8)))
    out.append("")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", default=os.path.join(ROOT, "decks", "kykar_flow.txt"))
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "TAGGER_EVAL.md"))
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args(argv)
    rows = evaluate(a.deck, a.refresh)
    text, stats = write_report(rows, a.out, os.path.relpath(a.deck, ROOT).replace("\\", "/"))
    text += "\n" + opponent_section(CardLibrary())
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(text)
    print(text.split("## Vocabulary")[0])
    print("wrote", a.out)


if __name__ == "__main__":
    main()
