"""Deck text parser. Pure text -> RawDeck (no library needed).

Handles: 'N Card', 'Nx Card', 'N Card (SET) 123 [*F*]', section headers (Commander, Deck, Sideboard, ...),
a blank-line-separated leading commander block, CRLF/LF, BOM, '//' or '#' comment lines (line start only),
'SB: 1 Card' sideboard lines, and Forge deck JSON (see forge.py).
"""
import re
from dataclasses import dataclass, field

# header text (lowercased, trailing ':' and '(N)' removed) -> section
SECTION_ALIASES = {
    "commander": "commander", "commanders": "commander", "command zone": "commander",
    "deck": "main", "main": "main", "mainboard": "main", "main deck": "main", "maindeck": "main",
    "sideboard": "side", "side": "side", "side board": "side", "maybeboard": "side",
    "maybe board": "side", "maybe": "side", "considering": "side", "companion": "side",
    "tokens": "side",
}
# decklist category headings that only group cards inside the main deck
IGNORED_HEADERS = {
    "creature", "creatures", "land", "lands", "instant", "instants", "sorcery", "sorceries",
    "artifact", "artifacts", "enchantment", "enchantments", "planeswalker", "planeswalkers",
    "battle", "battles", "other", "ramp", "draw", "removal", "mana", "spells", "noncreature",
}

_QTY_LINE = re.compile(r"^(\d+)\s*[xX]?\s+(\S.*)$")
_SET_SUFFIX = re.compile(
    r"\s+[\(\[]([A-Za-z0-9]{2,6})[\)\]](?:\s+([A-Za-z0-9\-\u2605]+))?(?:\s+\*[A-Za-z]+\*)?\s*$")
_TRAILING_TAGS = re.compile(r"\s+(?:#\S+\s*)+$|\s+\^[^^]*\^\s*$")
_HEADER = re.compile(r"^[\[\(\*#=\-\s]*([A-Za-z][A-Za-z ']*?)\s*(?:\(\d+\))?\s*[:\]\)\*=\-]*\s*$")
_INLINE_HEADER = re.compile(r"^(commander|commanders)\s*:\s*(\S.*)$", re.I)


@dataclass
class RawCard:
    name: str
    qty: int = 1
    section: str = "main"       # commander | main | side
    set: str = None
    number: str = None
    line_no: int = 0


@dataclass
class RawDeck:
    cards: list = field(default_factory=list)
    commander_source: str = "none"   # header | block | first_line | none
    warnings: list = field(default_factory=list)


def clean_card_name(text):
    """Strip set code / collector number / foil marker / tags from a card text. Returns (name, set, number)."""
    text = text.strip()
    text = _TRAILING_TAGS.sub("", text)
    set_code = number = None
    m = _SET_SUFFIX.search(text)
    # only treat as set suffix if something remains and the code is not a plain word inside the name
    if m and m.start() > 0:
        set_code, number = m.group(1), m.group(2)
        text = text[:m.start()].rstrip()
    return text, set_code, number


def _header_section(line):
    """If line is a section header, return ('commander'|'main'|'side'|'ignore', inline_card_text or None)."""
    m = _INLINE_HEADER.match(line)
    if m:
        return "commander", m.group(2)
    if _QTY_LINE.match(line):
        return None, None
    m = _HEADER.match(line)
    if not m:
        return None, None
    key = m.group(1).strip().lower()
    if key in SECTION_ALIASES:
        return SECTION_ALIASES[key], None
    if key in IGNORED_HEADERS:
        return "ignore", None
    return None, None


def parse_deck_text(text):
    """Parse deck text into a RawDeck."""
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    raw = RawDeck()
    section = None          # None until a header is seen
    saw_header = False
    blocks = [[]]           # blank-line separated groups of cards (indices into raw.cards)
    for i, line in enumerate(text.split("\n"), 1):
        s = line.strip()
        if not s:
            if blocks[-1]:
                blocks.append([])
            continue
        if s.startswith("//") or s.startswith("#"):
            continue
        sec, inline = _header_section(s)
        if sec is not None:
            saw_header = True
            if sec == "ignore":
                continue
            section = sec
            if inline:
                s = inline
            else:
                continue
        side_prefix = False
        if s.upper().startswith("SB:"):
            side_prefix = True
            s = s[3:].strip()
        m = _QTY_LINE.match(s)
        if m:
            qty, rest = int(m.group(1)), m.group(2)
        else:
            qty, rest = 1, s
            raw.warnings.append(f"line {i}: no quantity, assumed 1: {s!r}")
        name, set_code, number = clean_card_name(rest)
        if not name:
            raw.warnings.append(f"line {i}: could not read a card name: {line!r}")
            continue
        if qty < 1:
            raw.warnings.append(f"line {i}: quantity 0 skipped: {s!r}")
            continue
        card = RawCard(name, qty, "side" if side_prefix else (section or "main"), set_code, number, i)
        raw.cards.append(card)
        blocks[-1].append(card)
    blocks = [b for b in blocks if b]

    if any(c.section == "commander" for c in raw.cards):
        raw.commander_source = "header"
    elif raw.cards:
        first = blocks[0]
        # leading small block followed by a big block = commander block
        if len(blocks) >= 2 and not saw_header and len(first) <= 2 and sum(c.qty for c in first) <= 2 \
                and sum(c.qty for c in blocks[1]) > 5:
            for c in first:
                c.section = "commander"
            raw.commander_source = "block"
        else:
            main = [c for c in raw.cards if c.section == "main"]
            if main:
                main[0].section = "commander"
                raw.commander_source = "first_line"
                raw.warnings.append(
                    f"no Commander header: assumed the first card is the commander ({main[0].name})")
    return raw
