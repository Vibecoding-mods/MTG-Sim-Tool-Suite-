"""CardLibrary: JSON-cache-backed card store. See SCHEMA.md for the record format."""
import json
import os

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEFAULT_CACHE = os.path.join(REPO_ROOT, "data", "card_library.json")

SCHEMA_FIELDS = [
    "name", "layout", "mana_cost", "cmc", "type_line", "oracle_text", "faces",
    "colors", "color_identity", "produced_mana", "keywords", "power", "toughness",
    "loyalty", "legalities_commander", "game_changer", "scryfall_id",
    "is_land", "is_creature", "is_commander_legal",
]
FACE_FIELDS = ["name", "mana_cost", "type_line", "oracle_text", "power", "toughness", "colors"]


def _norm(name):
    return " ".join(name.replace("\u2019", "'").split()).lower()


class CardLibrary:
    def __init__(self, path=None):
        self.path = path or DEFAULT_CACHE
        self.cards = {}      # canonical name -> record
        self._index = {}     # normalized alias -> canonical name
        self.load()

    # ---- persistence ----
    def load(self):
        self.cards, self._index = {}, {}
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            for rec in data.get("cards", {}).values():
                self._put(rec)

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"version": 1, "cards": {k: self.cards[k] for k in sorted(self.cards)}},
                      f, indent=1, ensure_ascii=False)
        os.replace(tmp, self.path)

    def _put(self, rec):
        name = rec["name"]
        self.cards[name] = rec
        self._index[_norm(name)] = name
        parts = [p.strip() for p in name.split(" // ")]
        if len(parts) > 1:
            for p in parts:
                self._index.setdefault(_norm(p), name)
        for face in rec.get("faces", []):
            if face.get("name"):
                self._index.setdefault(_norm(face["name"]), name)

    # ---- lookup ----
    def get(self, name):
        """Record for name (case-insensitive; front face, back face, full 'A // B', split half) or None."""
        key = self._index.get(_norm(name))
        return self.cards[key] if key else None

    def has(self, name):
        return self.get(name) is not None

    def all_names(self):
        return sorted(self.cards)

    def __len__(self):
        return len(self.cards)

    def __contains__(self, name):
        return self.has(name)

    # ---- fetching ----
    def add_from_scryfall(self, names, save=True):
        """Fetch names not already cached. Returns list of names that could not be resolved."""
        from . import fetch
        todo, seen = [], set()
        for n in names:
            k = _norm(n)
            if k and k not in seen and not self.has(n):
                seen.add(k)
                todo.append(n)
        if not todo:
            return []
        objs, failed = fetch.fetch_cards(todo)
        for o in objs:
            self._put(fetch.to_record(o))
        # names that resolved to something else (fuzzy) still must resolve via has()
        failed += [n for n in todo if n not in failed and not self.has(n)]
        if save:
            self.save()
        return failed


def load_library(path=None):
    return CardLibrary(path)


def parse_deck_names(path):
    """Card names from a 'N Name' deck text file (ignores blanks and # comments)."""
    names = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("//"):
                continue
            parts = line.split(None, 1)
            if len(parts) == 2 and parts[0].rstrip("x").isdigit():
                line = parts[1]
            names.append(line)
    return names


def check_record(rec):
    """Return list of missing schema fields (empty means OK)."""
    missing = [f for f in SCHEMA_FIELDS if f not in rec]
    for fc in rec.get("faces", []):
        missing += ["faces." + f for f in FACE_FIELDS if f not in fc]
    return missing
