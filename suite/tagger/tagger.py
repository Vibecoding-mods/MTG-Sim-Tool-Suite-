"""Auto-tagger: infer simulation tags from a card record (Oracle text + type line), conservatively.

    tag_card(record) -> {type, tags, confidence, needs_module, notes, attrs}

Design (see SCHEMA.md for the vocabulary):
  * Every ability line of the card must be EXPLAINED by a rule. One unexplained line makes the
    card needs_module=True with confidence 0.0 (never a guess).
  * A global scan for interacting mechanics (cast triggers, copies, "additional time", replacement
    effects, cost modification, X spells, modal choices, alternate wins, animation, free casts,
    delayed triggers, random effects, recursion, special layouts) also forces needs_module=True,
    even when every line was recognised (confidence capped at 0.5): those cards need a hand-written
    behaviour module because their value comes from interaction with other cards.
  * Pure stdlib. No card names are special-cased; everything comes from the text.
"""
import re

# --------------------------------------------------------------------------------------------
# vocabulary: single source of truth (SCHEMA.md is generated from this)
# --------------------------------------------------------------------------------------------
TYPES = {
    "land": "Land (including artifact lands and basic lands)",
    "creature": "Creature (including artifact/enchantment creatures)",
    "pw": "Planeswalker",
    "inst": "Instant",
    "sorc": "Sorcery",
    "ench": "Enchantment (non-creature, non-saga)",
    "rock": "Artifact that taps for mana",
    "art": "Other artifact (equipment, vehicles, ...)",
    "battle": "Battle (always needs_module)",
    "other": "Could not be classified (always needs_module)",
}

VOCAB = {
    # lands
    "land_basic": "Basic land.",
    "land_tapped": "Land that always enters tapped.",
    "land_check": "Check land: enters tapped unless you control one of two named basic land types.",
    "land_fast": "Fast land: enters tapped unless you control two or fewer other lands.",
    "land_slow": "Slow land: enters tapped unless you control two or more other lands.",
    "land_shock": "Shock land: may pay 2 life, otherwise enters tapped.",
    "land_pain": "Painland: coloured mana costs 1 life (deals 1 damage to you).",
    "land_verge": "Verge: second colour only if you control a matching basic land type.",
    "land_triome": "Triome: three basic land types, enters tapped.",
    "land_conditional": "Enters tapped unless a stated condition holds (other than check/fast/slow).",
    "land_utility": "Land with an extra non-mana ability (listed in attrs.extras).",
    "mana_commander_colors": "Taps for any colour in your commander's colour identity.",
    "mana_any_color": "Taps for one mana of any colour.",
    # mana
    "rock": "Mana artifact (tap for mana); attrs.mana_net says how much net mana.",
    "rock_filter": "Mana artifact that needs mana to activate (Signet style).",
    "rock_pain": "Mana artifact whose coloured mana deals 1 damage to you (Talisman).",
    "mana_dork": "Creature that taps for mana.",
    "ritual": "Instant/sorcery that adds mana.",
    "ramp_land": "Puts a basic land onto the battlefield (search).",
    "treasure_maker": "Creates Treasure tokens.",
    "etb_tapped": "Non-land permanent that enters tapped.",
    # card flow
    "draw": "Draws cards (attrs.draw = count).",
    "cantrip": "Cheap instant/sorcery that replaces itself with card draw (plus optional selection).",
    "loot": "Draw then discard (or discard then draw).",
    "selection": "Library manipulation: scry, surveil, look-at-top.",
    "tutor": "Searches the library (attrs.tutor_filter).",
    "tutor_hand": "Tutor to hand.",
    "tutor_top": "Tutor to top of library.",
    "tutor_battlefield": "Tutor to battlefield.",
    # interaction
    "removal": "Single-target removal (attrs.targets).",
    "removal_exile": "Removal that exiles.",
    "removal_destroy": "Removal that destroys.",
    "removal_bounce": "Removal that returns to hand.",
    "wipe": "Mass removal (attrs.wipe_hits).",
    "counter": "Counterspell.",
    "counter_hard": "Unconditional counter.",
    "counter_soft": "Counter unless controller pays.",
    "counter_conditional": "Counter restricted to some spell types.",
    "protect": "Protects permanents (hexproof/indestructible/protection/phasing).",
    "instant_speed": "Instant or has flash.",
    "attack_tax": "Creatures cannot attack you unless their controller pays.",
    # threats and value
    "token_maker": "Creates creature tokens (attrs.tokens).",
    "burn": "Deals damage to a player (any target / each opponent).",
    "burn_creature": "Deals damage to creatures only.",
    "drain": "Each opponent loses life.",
    "lifegain": "Gains life.",
    "extra_turn": "Extra turn.",
    "anthem": "Static +N/+N for your creatures.",
    "pump_team": "Temporary team pump.",
    "equipment": "Equipment with equip cost.",
    "cycling": "Has cycling or landcycling.",
    "etb_effect": "Has a recognised enters-the-battlefield effect.",
    "activated_effect": "Has a recognised activated ability (non-mana).",
    "creature_vanilla": "Creature with no abilities beyond evasion/combat keywords.",
    "evasion": "Flying, menace, trample-free evasion keywords.",
    "planeswalker_abilities": "Planeswalker whose loyalty abilities are all recognised (attrs.loyalty_abilities).",
    "flash": "Flash.",
}

# --------------------------------------------------------------------------------------------
# text normalisation
# --------------------------------------------------------------------------------------------
BASIC_TYPES = ("plains", "island", "swamp", "mountain", "forest")
NUMWORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "x": None}
KEYWORDS = {
    "flying", "vigilance", "haste", "trample", "lifelink", "deathtouch", "first strike", "double strike",
    "reach", "menace", "hexproof", "indestructible", "flash", "defender", "prowess", "shroud", "fear",
    "intimidate", "skulk", "infect",
}
EVASION = {"flying", "menace", "fear", "intimidate", "skulk", "shadow"}


def _faces(record):
    """(type_line, oracle_text, mana_cost, name, power, toughness) of the front face."""
    faces = record.get("faces") or []
    layout = record.get("layout", "normal")
    if layout != "normal" and faces:
        f = faces[0]
        return (f.get("type_line") or record.get("type_line") or "", f.get("oracle_text") or "",
                f.get("mana_cost") or record.get("mana_cost") or "", f.get("name") or record.get("name") or "",
                f.get("power"), f.get("toughness"))
    return (record.get("type_line") or "", record.get("oracle_text") or "", record.get("mana_cost") or "",
            record.get("name") or "", record.get("power"), record.get("toughness"))


def _normalise(text, names):
    t = text.replace("\u2212", "-").replace("\u2014", "-").replace("\u2013", "-").replace("\u2022", "*")
    t = t.replace("\u2019", "'")
    for n in sorted({x for x in names if x}, key=len, reverse=True):
        t = re.sub(re.escape(n), "~", t, flags=re.I)
    t = re.sub(r"\([^)]*\)", "", t)                       # reminder text
    t = t.lower()
    t = re.sub(r"\bthis (land|creature|artifact|enchantment|spell|permanent|equipment|planeswalker|class|vehicle|token)\b", "~", t)
    return t


def _split_lines(text):
    out = []
    for ln in text.split("\n"):
        ln = ln.strip().lstrip("*").strip()
        if ln:
            out.append(re.sub(r"\s+", " ", ln).rstrip("."))
    return out


def _sentences(text):
    text = text.strip().rstrip(".")
    return [s.strip() for s in re.split(r"\.\s+", text) if s.strip()]


def _num(word):
    if word is None:
        return None
    if word.isdigit():
        return int(word)
    return NUMWORDS.get(word)


# --------------------------------------------------------------------------------------------
# global interaction flags -> needs_module
# --------------------------------------------------------------------------------------------
FLAGS = [
    ("cast_trigger", r"\b(whenever|when) (you|a player|an opponent|each player|another player|you or an opponent)( cast| casts|\scast or copy)|whenever you cast|whenever an opponent casts|whenever a player casts|you cast or copy"),
    ("copy", r"\bcopy\b|\bcopies\b"),
    ("copy_keyword", r"\b(storm|cascade|casualty|replicate|ripple|magecraft|conspire|demonstrate|rebound|paradigm|buyback|spree|fuse|entwine|escalate|gift|convoke|flashback|alliance)\b"),
    ("extra_trigger", r"additional time|twice that many|double the|\bdoubles?\b|an additional (combat|phase)|additional combat"),
    ("replacement", r"\bwould\b|\binstead\b"),
    ("cost_modification", r"cost \{[^}]+\} (less|more)|costs? (less|more) to cast|spells? (you cast )?cost|cost less|cost more"),
    ("x_spell", r"\bx\b"),
    ("modal", r"choose (one|two|three|up to|any number|a creature type|a color|a basic|a card type)|escalate"),
    ("alt_win", r"win the game|lose the game|loses the game"),
    ("monarch_initiative", r"\bmonarch\b|\binitiative\b|\bdaybound\b|\bnightbound\b|\bit becomes (day|night)\b"),
    ("animate", r"is a creature in addition|are creatures in addition|becomes? a .*creature|in addition to (its|their) other types|in addition to their other types"),
    ("free_cast", r"without paying (its|their|that|the)|you may cast .* (from|spells from)|you may play (it|that|them)|cast it|may cast (that|the) card"),
    ("delayed_trigger", r"at the beginning of|at the end of"),
    ("random", r"at random|flip a coin|roll a"),
    ("recursion", r"from your graveyard|from a graveyard|from the graveyard|gains? flashback"),
    ("layout", r"\bdoor\b|\broom\b|\blevel\b|\bchapter\b|\btransform\b|\bmeld\b|\bdisturb\b"),
    ("devotion", r"\bdevotion\b"),
    ("static_trigger_other", r"^(whenever|when) "),   # refined below: only non-ETB triggers
]


REASON_DOCS = {
    "cast_trigger": "triggers when spells are cast (engine card)",
    "copy": "copies spells/permanents/abilities",
    "copy_keyword": "keyword with copy/alternate-cost/graveyard behaviour (storm, cascade, buyback, convoke, flashback, spree, fuse, gift, ...)",
    "extra_trigger": "doubles triggers/tokens/phases ('an additional time', 'twice that many')",
    "replacement": "replacement effect ('would ... instead')",
    "cost_modification": "changes spell costs",
    "x_spell": "has X in cost or text",
    "modal": "modal choice (choose one/two, creature type, colour)",
    "alt_win": "alternate win/lose condition",
    "monarch_initiative": "monarch, initiative, day/night",
    "animate": "turns permanents into creatures / adds types",
    "free_cast": "casts spells for free or from exile/library",
    "delayed_trigger": "upkeep/end-step or delayed triggers",
    "random": "random effect",
    "recursion": "interacts with the graveyard (return, flashback)",
    "layout": "level/door/chapter/transform text",
    "devotion": "devotion-dependent",
    "layout:<x>": "non-normal layout (split, modal_dfc, adventure, transform, ...): only the front face is read",
    "type:<x>": "saga, class, room, aura, vehicle, battle or background type",
    "cast_restriction": "legendary spell with a casting restriction",
    "unclassified_type": "type line not understood",
    "unrecognised_ability": "at least one ability line was not explained by any rule (confidence 0.0)",
}


def _flag_scan(norm_text, mana_cost):
    reasons = []
    for name, pat in FLAGS:
        if name == "static_trigger_other":
            continue
        if re.search(pat, norm_text, flags=re.M):
            reasons.append(name)
    if "{x}" in (mana_cost or "").lower():
        if "x_spell" not in reasons:
            reasons.append("x_spell")
    return reasons


# --------------------------------------------------------------------------------------------
# context
# --------------------------------------------------------------------------------------------
class _Ctx:
    def __init__(self, record):
        self.record = record
        self.tags = []
        self.attrs = {}
        self.notes = []
        self.reasons = []        # needs_module reasons
        self.unknown = []        # lines nobody explained
        self.waive = set()       # flag names a recogniser has explained away
        self.type = "other"
        self.riders = 0          # number of heuristic riders accepted (lowers confidence a little)

    def tag(self, *ts):
        for t in ts:
            if t not in VOCAB:
                raise KeyError("unknown tag " + t)
            if t not in self.tags:
                self.tags.append(t)


# --------------------------------------------------------------------------------------------
# mana parsing
# --------------------------------------------------------------------------------------------
_SYM = re.compile(r"\{([^}]+)\}")


def _parse_add(s):
    """Parse the text after 'add ' -> dict(amount, colors, any, commander, choice) or None."""
    s = s.strip().rstrip(".")
    if re.search(r"any color in your commander'?s? color identity", s):
        return {"amount": 1, "colors": [], "any": False, "commander": True, "choice": True}
    m = re.match(r"(one|two|three|an?)\s+mana of any (one )?colou?r", s)
    if m:
        return {"amount": _num(m.group(1)), "colors": [], "any": True, "commander": False, "choice": True}
    opts = [o.strip() for o in re.split(r",?\s+or\s+|,\s*", s) if o.strip()]
    if not opts:
        return None
    colors, amount = set(), 0
    for o in opts:
        syms = _SYM.findall(o)
        if not syms or "".join("{%s}" % x for x in syms) != o.replace(" ", ""):
            return None
        amount = max(amount, len(syms))
        for x in syms:
            if x in ("w", "u", "b", "r", "g", "c"):
                colors.add(x.upper())
            else:
                return None
    return {"amount": amount, "colors": sorted(colors), "any": False, "commander": False, "choice": len(opts) > 1}


def _cost_generic(cost):
    n = 0
    for s in _SYM.findall(cost):
        if s.isdigit():
            n += int(s)
        elif s in ("w", "u", "b", "r", "g", "c"):
            n += 1
    return n


# --------------------------------------------------------------------------------------------
# sentence-level effect recognisers (spell text, ETB text, activated text, loyalty text)
# --------------------------------------------------------------------------------------------
_COUNT = r"(a|an|one|two|three|four|five|six|seven|\d+)"
_TARGET_WORDS = set("""creature creatures artifact artifacts enchantment enchantments planeswalker planeswalkers permanent
nonland noncreature nonartifact nonblack nonwhite nonblue nonred nongreen nonbasic tapped untapped attacking blocking
or and spell opponent's an opponent controls target land legendary token nontoken battle""".split())


def _eff_sentence(ctx, s, where):
    """Try to explain one sentence of effect text. Returns True if explained."""
    s = s.strip()
    s = re.sub(r"^(you may |then )", "", s)
    s = re.sub(r"^then ", "", s)

    # --- counters
    m = re.match(r"^counter target (?P<what>[a-z' ,]*?)spell(?P<rest>.*)$", s)
    if m:
        what, rest = m.group("what").strip(), m.group("rest").strip()
        ctx.tag("counter")
        if rest == "":
            if what:
                ctx.tag("counter_conditional"); ctx.attrs["counter_targets"] = what
            else:
                ctx.tag("counter_hard")
            return True
        mm = re.match(r"^unless its controller pays \{(\d+)\}$", rest)
        if mm:
            ctx.tag("counter_soft"); ctx.attrs["counter_tax"] = int(mm.group(1))
            if what:
                ctx.tag("counter_conditional"); ctx.attrs["counter_targets"] = what
            return True
        return False
    if s == "its controller can't cast spells this turn":
        ctx.attrs["counter_rider"] = "no_more_spells"; ctx.riders += 1
        return True
    mm = re.match(r"^(its controller may draw up to (\w+) cards?|you draw (a|\w+) cards?) at the beginning of the next turn's upkeep$", s)
    if mm and "counter" in ctx.tags:
        ctx.waive.add("delayed_trigger"); ctx.attrs["counter_rider"] = "delayed_draw"; ctx.riders += 1
        return True

    # --- single target removal
    m = re.match(r"^(destroy|exile) target (?P<t>[a-z' ]+)$", s)
    if m:
        t = m.group("t").strip()
        words = set(re.split(r"\s+", t.replace(",", " ")))
        if "you" not in words and "control" in words and "opponent" not in t:
            return False
        if not words <= _TARGET_WORDS or "card" in words:
            return False
        ctx.tag("removal", "removal_exile" if m.group(1) == "exile" else "removal_destroy")
        ctx.attrs["targets"] = t
        return True
    m = re.match(r"^return target (?P<t>[a-z' ]+?) to its owner's hand$", s)
    if m and "you control" not in m.group("t"):
        t = m.group("t").strip()
        words = set(re.split(r"\s+", t.replace(",", " ")))
        if words <= _TARGET_WORDS:
            ctx.tag("removal", "removal_bounce"); ctx.attrs["targets"] = t
            return True
    if re.match(r"^its controller gains life equal to its power$", s):
        ctx.attrs["removal_rider"] = "controller_gains_life"; ctx.riders += 1
        return True
    if re.match(r"^its controller may search their library for a basic land card, put that card onto the battlefield tapped, then shuffle$", s):
        ctx.attrs["removal_rider"] = "controller_fetches_basic"; ctx.riders += 1
        return True

    # --- mass removal
    m = re.match(r"^(destroy|exile) all (?P<t>[a-z', ]+?)$", s)
    if m:
        ctx.tag("wipe"); ctx.attrs["wipe_hits"] = re.sub(r"\band\b", "", m.group("t")).replace(",", " ").split()
        return True
    m = re.match(r"^~ deals (\d+) damage to each creature( and each planeswalker)?$", s)
    if m:
        ctx.tag("wipe"); ctx.attrs["wipe_hits"] = ["creatures"] + (["planeswalkers"] if m.group(2) else [])
        ctx.attrs["wipe_damage"] = int(m.group(1))
        return True

    # --- draw / selection / loot
    m = re.match(r"^draw " + _COUNT + r" cards?$", s)
    if m:
        n = _num(m.group(1))
        ctx.tag("draw"); ctx.attrs["draw"] = ctx.attrs.get("draw", 0) + (n or 0)
        return True
    m = re.match(r"^draw " + _COUNT + r" cards?, then (discard " + _COUNT + r" cards?)$", s)
    if m:
        ctx.tag("draw", "loot"); ctx.attrs["draw"] = ctx.attrs.get("draw", 0) + (_num(m.group(1)) or 0)
        return True
    m = re.match(r"^draw " + _COUNT + r" cards?, then put (a|one|two|three|\d+) cards? from your hand on top of your library in any order$", s)
    if m:
        ctx.tag("draw", "selection"); ctx.attrs["draw"] = ctx.attrs.get("draw", 0) + (_num(m.group(1)) or 0)
        ctx.attrs["put_back"] = _num(m.group(2))
        return True
    m = re.match(r"^discard " + _COUNT + r" cards?, then draw " + _COUNT + r" cards?$", s)
    if m:
        ctx.tag("draw", "loot"); ctx.attrs["draw"] = ctx.attrs.get("draw", 0) + (_num(m.group(2)) or 0)
        return True
    if re.match(r"^(scry|surveil) \d+$", s):
        ctx.tag("selection"); return True
    if re.match(r"^look at the top (\w+) cards? of your library, then put them back in any order$", s) or s == "you may shuffle" or s == "shuffle":
        ctx.tag("selection"); return True

    # --- tutor
    m = re.match(r"^search your library for (?P<q>an?|up to \w+|\w+) (?P<f>.+?)(?: cards?)?(?P<rest>(, | and |$).*)$", s)
    if m and "library" in s:
        f, rest = m.group("f").strip(), m.group("rest")
        f = re.sub(r"\s+card$", "", f)
        ctx.tag("tutor"); ctx.attrs["tutor_filter"] = f
        if re.search(r"put (it|that card|them) into your hand", rest):
            ctx.tag("tutor_hand")
        elif re.search(r"put (that card|it) on top|and put that card on top", rest):
            ctx.tag("tutor_top")
        elif re.search(r"onto the battlefield", rest):
            ctx.tag("tutor_battlefield")
            if "basic land" in f:
                ctx.tag("ramp_land")
        else:
            return False
        if not re.fullmatch(r"(, (reveal it|reveal that card))?(, (put (it|that card) into your hand|then shuffle and put that card on top|put that card onto the battlefield( tapped)?))?(, then shuffle| then shuffle|,? and shuffle)?(, then shuffle)?|(, reveal (it|that card))?, then shuffle and put that card on top|.*", rest):
            return False
        return True

    # --- tokens
    m = re.match(r"^create " + _COUNT + r" (?P<pt>\d+/\d+) (?P<desc>[a-z' ,-]+?) creature tokens?(?P<rest>.*)$", s)
    if m:
        rest = m.group("rest").strip()
        ok = rest in ("", "with flying", "with vigilance", "with prowess")
        if ok:
            n = _num(m.group(1)); p, t = m.group("pt").split("/")
            ctx.tag("token_maker")
            ctx.attrs.setdefault("tokens", []).append({"count": n, "power": int(p), "toughness": int(t),
                                                       "desc": m.group("desc").strip(), "flying": "flying" in rest or "flying" in m.group("desc"),
                                                       "extra": rest})
            return True
        return False
    m = re.match(r"^create " + _COUNT + r" treasure tokens?$", s)
    if m:
        ctx.tag("treasure_maker"); ctx.attrs["treasures"] = _num(m.group(1)); return True

    # --- damage / life
    m = re.match(r"^~ deals (\d+) damage to (any target|target player|target opponent|each opponent|target player or planeswalker|target opponent or planeswalker)$", s)
    if m:
        ctx.tag("burn"); ctx.attrs["burn"] = int(m.group(1)); return True
    m = re.match(r"^~ deals (\d+) damage to (target creature|target creature or planeswalker|target attacking creature)$", s)
    if m:
        ctx.tag("burn_creature"); ctx.attrs["burn_creature"] = int(m.group(1)); return True
    m = re.match(r"^each opponent loses (\d+) life$", s)
    if m:
        ctx.tag("drain"); ctx.attrs["drain"] = int(m.group(1)); return True
    m = re.match(r"^you gain (\d+) life$", s)
    if m:
        ctx.tag("lifegain"); return True
    if re.fullmatch(r"(target player |you )?takes? an extra turn after this one", s):
        ctx.tag("extra_turn"); return True

    # --- mana from spells
    m = re.match(r"^add (?P<m>.+)$", s)
    if m and where in ("spell",):
        a = _parse_add(m.group("m"))
        if a:
            ctx.tag("ritual"); ctx.attrs["mana_added"] = a["amount"]; ctx.attrs["colors"] = a["colors"]
            return True

    # --- protection
    if re.match(r"^(target creature|creatures you control|target permanent you control|permanents you control|you and permanents you control) (gains?|has) (hexproof|indestructible|protection from [a-z ]+|shroud)( until end of turn)?$", s):
        ctx.tag("protect"); return True
    if re.match(r"^(any number of )?target (nonland )?permanents? you control phase out$|^all permanents you control phase out$", s):
        ctx.tag("protect"); ctx.attrs["phase"] = True; return True

    # --- pump / anthem
    m = re.match(r"^creatures you control get \+(\d+)/\+(\d+)( until end of turn)?$", s)
    if m:
        if m.group(3):
            ctx.tag("pump_team")
        else:
            ctx.tag("anthem")
        return True
    return False


def _effect_text(ctx, text, where):
    ok = True
    for s in _sentences(text):
        if not _eff_sentence(ctx, s, where):
            ok = False
            ctx.unknown.append(s[:80])
    return ok


# --------------------------------------------------------------------------------------------
# line handlers
# --------------------------------------------------------------------------------------------
def _is_keyword_line(ctx, line):
    parts = [p.strip() for p in re.split(r",|;", line) if p.strip()]
    if not parts:
        return False
    kws = []
    for p in parts:
        p2 = re.sub(r"\s+\{[^}]*\}$", "", p)
        if p2 in KEYWORDS:
            kws.append(p2)
        elif re.match(r"^(ward|equip|cycling|[a-z]+cycling) ", p) or re.match(r"^equip (a|an|[a-z]+) ", p):
            kws.append(p)
        else:
            return False
    for k in kws:
        if k == "flash":
            ctx.tag("flash", "instant_speed")
        if k in EVASION:
            ctx.attrs["evasion"] = True
        if "cycling" in k:
            ctx.tag("cycling")
        if k.startswith("equip"):
            ctx.tag("equipment")
        if k == "prowess":
            ctx.attrs.setdefault("keywords_extra", []).append("prowess")
    ctx.attrs.setdefault("keyword_lines", []).extend(kws)
    return True


def _etb_tapped_line(ctx, line):
    """Return True if the line was an ETB/tapped statement for lands and other permanents."""
    if re.fullmatch(r"~ enters tapped", line):
        if ctx.type == "land":
            ctx.tag("land_tapped"); ctx.attrs["etb"] = "tapped"
        else:
            ctx.tag("etb_tapped")
        return True
    if ctx.type != "land":
        return False
    if re.fullmatch(r"as ~ enters, you may pay 2 life\. if you don't, it enters tapped", line):
        ctx.tag("land_shock"); ctx.attrs["etb"] = "shock"; return True
    m = re.fullmatch(r"~ enters tapped unless you control (?:an?|two or fewer other|two or more other|a basic) ?(?P<rest>.*)", line)
    if m:
        if "two or fewer other lands" in line:
            ctx.tag("land_fast"); ctx.attrs["etb"] = "fast"; return True
        if "two or more other lands" in line:
            ctx.tag("land_slow"); ctx.attrs["etb"] = "slow"; return True
        mm = re.fullmatch(r"~ enters tapped unless you control an? (\w+) or an? (\w+)", line)
        if mm and mm.group(1) in BASIC_TYPES and mm.group(2) in BASIC_TYPES:
            ctx.tag("land_check"); ctx.attrs["etb"] = "check"; ctx.attrs["check_types"] = [mm.group(1), mm.group(2)]
            return True
        return False
    if re.fullmatch(r"~ enters tapped unless you have two or more opponents", line):
        ctx.tag("land_conditional"); ctx.attrs["etb"] = "conditional"; ctx.attrs["etb_condition"] = "two or more opponents"
        ctx.notes.append("untapped only in multiplayer (2+ opponents): treated as conditional")
        return True
    return False


def _mana_ability(ctx, line):
    """'{cost}: add ...' lines for lands, rocks, dorks. Returns True when explained."""
    m = re.match(r"^(?P<cost>[^:]*\{t\}[^:]*): add (?P<rest>.+)$", line)
    if not m:
        return False
    cost, rest = m.group("cost"), m.group("rest")
    sents = _sentences(rest)
    a = _parse_add(sents[0])
    if not a:
        return False
    extra_cost = re.sub(r"\{t\},?\s*", "", cost).strip(", ")
    generic = _cost_generic(extra_cost) if extra_cost else 0
    if extra_cost and not re.fullmatch(r"(\{[^}]+\},?\s*)+", extra_cost):
        return False
    pain = False
    cond_basic = None
    for rs in sents[1:]:
        if re.fullmatch(r"~ deals 1 damage to you", rs):
            pain = True
        elif re.fullmatch(r"when that mana is spent to cast a creature spell that shares a creature type with your commander, scry 1", rs):
            ctx.attrs.setdefault("extras", []).append("scry_on_commander_type_spell")
        elif re.fullmatch(r"activate only if you control an? (\w+) or an? (\w+)", rs):
            mm = re.fullmatch(r"activate only if you control an? (\w+) or an? (\w+)", rs)
            if mm.group(1) in BASIC_TYPES and mm.group(2) in BASIC_TYPES:
                cond_basic = [mm.group(1), mm.group(2)]
            else:
                return False
        else:
            return False
    mp = ctx.attrs.setdefault("_mana", [])
    mp.append({"amount": a["amount"], "colors": a["colors"], "any": a["any"], "commander": a["commander"],
               "choice": a["choice"], "cost_generic": generic, "pain": pain, "cond": cond_basic})
    return True


def _finish_mana(ctx):
    mp = ctx.attrs.pop("_mana", None)
    if not mp:
        return
    colors = set()
    best_net = 0
    for a in mp:
        colors |= set(a["colors"])
        best_net = max(best_net, a["amount"] - a["cost_generic"])
        if a["any"]:
            ctx.tag("mana_any_color")
        if a["commander"]:
            ctx.tag("mana_commander_colors")
    ctx.attrs["mana_net"] = best_net
    ctx.attrs["colors"] = sorted(colors)
    if any(a["cond"] for a in mp):
        ctx.attrs["verge_condition"] = [a["cond"] for a in mp if a["cond"]][0]
    if ctx.type == "land":
        if any(a["pain"] for a in mp):
            ctx.tag("land_pain")
        if any(a["cond"] for a in mp):
            ctx.tag("land_verge")
    elif ctx.type in ("rock", "art", "creature"):
        if any(a["pain"] for a in mp):
            ctx.tag("rock_pain" if ctx.type != "creature" else "mana_dork")
        if any(a["cost_generic"] for a in mp):
            ctx.tag("rock_filter")


def _loyalty(ctx, line):
    m = re.match(r"^(?P<c>[+-]?(\d+|x)): (?P<e>.+)$", line)
    if not m:
        return False
    sub = _Ctx(ctx.record)
    sub.type = ctx.type
    ok = _effect_text(sub, m.group("e"), "loyalty")
    ctx.attrs.setdefault("loyalty_abilities", []).append({"cost": m.group("c"), "text": m.group("e")[:120],
                                                           "recognised": ok, "tags": sub.tags})
    for t in sub.tags:
        ctx.tag(t)
    ctx.waive |= sub.waive
    return ok


def _static_line(ctx, line):
    if re.fullmatch(r"creatures can't attack you unless their controller pays \{(\d+)\} for each creature they control that's attacking you", line):
        ctx.tag("attack_tax"); return True
    m = re.fullmatch(r"creatures you control get \+(\d+)/\+(\d+)", line)
    if m:
        ctx.tag("anthem"); return True
    if re.fullmatch(r"\{\d+\}, \{t\}: proliferate", line) and ctx.type == "land":
        ctx.attrs.setdefault("extras", []).append("proliferate"); return True
    if line == "you have no maximum hand size":
        ctx.attrs.setdefault("extras", []).append("no_max_hand_size"); return True
    m = re.fullmatch(r"equipped creature gets ([+-]\d+)/([+-]\d+)", line)
    if m and "equipment" in ctx.tags:
        return True
    return False


def _equip_line(ctx, line):
    if re.match(r"^equip( [a-z]+)? \{[^}]+\}$", line):
        ctx.tag("equipment")
        return True
    return False


def _etb_trigger(ctx, line):
    m = re.match(r"^when ~ enters(?: the battlefield)?,\s*(?P<e>.+)$", line)
    if not m:
        return False
    sub = _Ctx(ctx.record)
    sub.type = ctx.type
    ok = _effect_text(sub, m.group("e"), "etb")
    if ok:
        for t in sub.tags:
            ctx.tag(t)
        for k, v in sub.attrs.items():
            ctx.attrs[k] = v
        ctx.tag("etb_effect")
        ctx.waive |= sub.waive
    return ok


def _activated(ctx, line):
    m = re.match(r"^(?P<c>[^:]+): (?P<e>.+)$", line)
    if not m or re.match(r"^(when|whenever|at|if|as|choose)\b", line):
        return False
    sub = _Ctx(ctx.record)
    sub.type = ctx.type
    if not _effect_text(sub, m.group("e"), "activated"):
        return False
    for t in sub.tags:
        ctx.tag(t)
    ctx.tag("activated_effect")
    return True


# --------------------------------------------------------------------------------------------
# main entry
# --------------------------------------------------------------------------------------------
def _classify_type(ctx, type_line, lines):
    tl = type_line.lower().replace("\u2014", "-")
    types = tl.split("-")[0]
    if "land" in types:
        ctx.type = "land"
    elif "creature" in types:
        ctx.type = "creature"
    elif "planeswalker" in types:
        ctx.type = "pw"
    elif "battle" in types:
        ctx.type = "battle"
    elif "instant" in types:
        ctx.type = "inst"
    elif "sorcery" in types:
        ctx.type = "sorc"
    elif "artifact" in types:
        ctx.type = "art"
        if any(re.match(r"^[^:]*\{t\}[^:]*: add ", l) for l in lines):
            ctx.type = "rock"
    elif "enchantment" in types:
        ctx.type = "ench"
    else:
        ctx.type = "other"


def tag_card(record):
    """Infer tags for one card record. See module docstring and SCHEMA.md."""
    ctx = _Ctx(record)
    type_line, oracle, mana_cost, name, power, toughness = _faces(record)
    short = name.split(",")[0] if "," in name else name
    norm = _normalise(oracle, [name, record.get("name", ""), short])
    lines = _split_lines(norm)
    _classify_type(ctx, type_line, lines)
    layout = record.get("layout", "normal")
    tl = type_line.lower().replace("\u2014", "-")

    # --- structural reasons
    if layout != "normal":
        ctx.reasons.append("layout:" + layout)
    if any(w in tl for w in ("saga", "class", "room", "aura", "vehicle", "battle", "background")):
        ctx.reasons.append("type:" + next(w for w in ("saga", "class", "room", "aura", "vehicle", "battle", "background") if w in tl))
    if ctx.type in ("battle", "other"):
        ctx.reasons.append("unclassified_type")
    if "legendary" in tl and ctx.type in ("inst", "sorc"):
        ctx.reasons.append("cast_restriction")          # legendary sorcery: needs a legendary permanent

    # --- lines
    if ctx.type == "land" and "basic" in tl:
        ctx.tag("land_basic")
    if ctx.type == "land" and len(re.findall(r"plains|island|swamp|mountain|forest", tl.split("-")[-1] if "-" in tl else "")) == 3:
        ctx.tag("land_triome")

    explained_any = False
    for line in lines:
        if line in ("", "choose a background"):
            continue
        ok = (_is_keyword_line(ctx, line) or _etb_tapped_line(ctx, line) or _mana_ability(ctx, line)
              or _equip_line(ctx, line) or _static_line(ctx, line))
        if not ok and ctx.type == "pw":
            ok = _loyalty(ctx, line)
        if not ok and re.match(r"^(when ~ enters)", line):
            ok = _etb_trigger(ctx, line)
        if not ok and ctx.type in ("inst", "sorc"):
            ok = _effect_text(ctx, line, "spell")
            if not ok:
                # _effect_text already stored sentence fragments in ctx.unknown
                continue
        if not ok and ctx.type in ("creature", "art", "rock", "ench", "land", "pw") and re.match(r"^[^:]+: .+", line) \
                and not re.match(r"^(when|whenever|at|if|as)\b", line) and "{t}: add" not in line:
            ok = _activated(ctx, line)
        if ok:
            explained_any = True
        elif line not in " ".join(ctx.unknown) and not any(u in line for u in ctx.unknown):
            ctx.unknown.append(line[:80])
    _finish_mana(ctx)
    if ctx.type == "land" and not ctx.attrs.get("colors"):
        ctx.attrs["colors"] = sorted(set(record.get("produced_mana") or []))

    # land extras: a land with non-mana abilities is flagged utility
    if ctx.type == "land":
        if "activated_effect" in ctx.tags or ctx.attrs.get("extras"):
            ctx.tag("land_utility")

    # --- rocks and dorks
    if ctx.type == "rock":
        ctx.tag("rock")
    if ctx.type == "creature" and "mana_net" in ctx.attrs:
        ctx.tag("mana_dork")
    if ctx.type == "creature":
        ctx.attrs["power"], ctx.attrs["toughness"] = power, toughness
        extra_lines = [l for l in lines if not _kw_only(l)]
        if not extra_lines:
            ctx.tag("creature_vanilla")
        if ctx.attrs.get("evasion"):
            ctx.tag("evasion")

    # --- instants / sorceries: flash/instant speed, cantrip
    if ctx.type == "inst":
        ctx.tag("instant_speed")
    if ctx.type in ("inst", "sorc"):
        cmc = record.get("cmc")
        drawn = ctx.attrs.get("draw", 0)
        only_flow = set(ctx.tags) <= {"draw", "selection", "loot", "instant_speed", "cycling"}
        if drawn >= 1 and only_flow and "draw" in ctx.tags and (cmc is None or cmc <= 2) and not ctx.unknown:
            ctx.tag("cantrip")
        if ctx.type == "inst" and "removal" in ctx.tags:
            pass

    # --- interaction flags
    flags = _flag_scan(norm, mana_cost)
    flags = [f for f in flags if f not in ctx.waive]
    # lands: the pure mana/ETB lines can never carry an interaction; only extras can
    if ctx.type == "land" and not ctx.unknown and not any(f in flags for f in ("copy", "extra_trigger", "alt_win", "animate", "free_cast")):
        flags = [f for f in flags if f in ()]
    # triggers that are not ETB (dies, attack, cast...) are never auto-explained: they show up as unknown lines
    for f in flags:
        ctx.reasons.append(f)
    # prowess alone is a keyword, not an engine
    if "cast_trigger" in ctx.reasons and ctx.attrs.get("keywords_extra") == ["prowess"]:
        stripped = re.sub(r"prowess|noncreature", "", norm)
        if not re.search(FLAGS[0][1], stripped):
            ctx.reasons.remove("cast_trigger")

    if ctx.unknown:
        ctx.reasons.append("unrecognised_ability")
    reasons = list(dict.fromkeys(ctx.reasons))

    notes = list(ctx.notes)
    for r in reasons:
        notes.append("needs_module: " + r)
    for u in ctx.unknown:
        notes.append("unexplained: " + u)

    needs = bool(reasons)
    if ctx.unknown or ctx.type in ("other", "battle"):
        conf = 0.0
    elif needs:
        conf = 0.5
    else:
        conf = 1.0 if ctx.riders == 0 else 0.9
    if not lines and ctx.type in ("creature",):
        conf, needs = (1.0, False) if not reasons else (0.5, True)
    ctx.attrs.pop("_mana", None)
    if ctx.type == "pw" and ctx.attrs.get("loyalty_abilities") and all(a["recognised"] for a in ctx.attrs["loyalty_abilities"]) and not needs:
        ctx.tag("planeswalker_abilities")
    return {
        "type": ctx.type,
        "tags": sorted(ctx.tags),
        "confidence": conf,
        "needs_module": needs,
        "notes": notes,
        "attrs": ctx.attrs,
    }


def _kw_only(line):
    parts = [p.strip() for p in re.split(r",|;", line) if p.strip()]
    return bool(parts) and all(re.sub(r"\s+\{[^}]*\}$", "", p) in KEYWORDS or re.match(r"^(ward|equip|[a-z]*cycling) ", p) for p in parts)
