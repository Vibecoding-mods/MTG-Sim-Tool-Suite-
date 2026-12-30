"""Scryfall fetcher: only requested cards, never the bulk database."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.scryfall.com"
USER_AGENT = "SimSuiteTool/0.1"
DELAY = 0.12
BATCH = 75
RETRIES = 4

_last_call = [0.0]


def _sleep_gap():
    gap = DELAY - (time.time() - _last_call[0])
    if gap > 0:
        time.sleep(gap)
    _last_call[0] = time.time()


def _request(url, payload=None):
    """GET/POST JSON with delay and backoff. Returns (status, obj). 404 -> (404, obj)."""
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    for attempt in range(RETRIES):
        _sleep_gap()
        req = urllib.request.Request(url, data=data, headers={
            "User-Agent": USER_AGENT, "Accept": "application/json;q=0.9,*/*;q=0.8",
            "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                try:
                    return 404, json.loads(e.read().decode("utf-8"))
                except Exception:
                    return 404, {}
            if e.code in (429, 500, 502, 503, 504) and attempt < RETRIES - 1:
                time.sleep(2 ** attempt)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt < RETRIES - 1:
                time.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError("unreachable")


def fetch_collection(names):
    """Batch lookup. Returns (found_scryfall_objs, not_found_names)."""
    found, missing = [], []
    names = list(names)
    for i in range(0, len(names), BATCH):
        chunk = names[i:i + BATCH]
        status, obj = _request(API + "/cards/collection",
                               {"identifiers": [{"name": n} for n in chunk]})
        found.extend(obj.get("data", []))
        for ident in obj.get("not_found", []):
            missing.append(ident.get("name"))
    return found, missing


def fetch_fuzzy(name):
    """Single fuzzy lookup; returns object or None."""
    status, obj = _request(API + "/cards/named?fuzzy=" + urllib.parse.quote(name))
    if status == 404 or obj.get("object") != "card":
        return None
    return obj


def fetch_cards(names):
    """Fetch requested names. Returns (scryfall_objs, failed_names)."""
    found, missing = fetch_collection(names)
    failed = []
    for n in missing:
        obj = fetch_fuzzy(n)
        if obj is None:
            failed.append(n)
        else:
            found.append(obj)
    return found, failed


def _face(f):
    return {
        "name": f.get("name", ""),
        "mana_cost": f.get("mana_cost", "") or "",
        "type_line": f.get("type_line", "") or "",
        "oracle_text": f.get("oracle_text", "") or "",
        "power": f.get("power"),
        "toughness": f.get("toughness"),
        "colors": list(f.get("colors") or []),
    }


def to_record(c):
    """Convert a Scryfall card object to a library record (see SCHEMA.md)."""
    faces_src = c.get("card_faces") or []
    faces = [_face(f) for f in faces_src] if faces_src else [_face(c)]
    if faces_src:
        oracle = " // ".join(f["oracle_text"] for f in faces)
        mana = c.get("mana_cost") or " // ".join(f["mana_cost"] for f in faces)
        # Use top-level type_line (always "A // B" for multi-face) when present
        type_line = c.get("type_line") or " // ".join(f["type_line"] for f in faces)
        colors = c.get("colors")
        if colors is None:
            colors = sorted({x for f in faces for x in f["colors"]})
        power = c.get("power", faces[0]["power"])
        toughness = c.get("toughness", faces[0]["toughness"])
        loyalty = c.get("loyalty") or faces_src[0].get("loyalty")
    else:
        oracle = c.get("oracle_text", "") or ""
        mana = c.get("mana_cost", "") or ""
        type_line = c.get("type_line", "") or ""
        colors = c.get("colors") or []
        power, toughness = c.get("power"), c.get("toughness")
        loyalty = c.get("loyalty")
    # front-face type decides is_land / is_creature for MDFCs: either face counts
    front_type = faces[0]["type_line"] or type_line
    all_types = type_line + " " + front_type
    legal = (c.get("legalities") or {}).get("commander", "not_legal")
    return {
        "name": c["name"],
        "layout": c.get("layout", "normal"),
        "mana_cost": mana,
        "cmc": float(c.get("cmc", 0.0)),
        "type_line": type_line,
        "oracle_text": oracle,
        "faces": faces,
        "colors": list(colors),
        "color_identity": list(c.get("color_identity") or []),
        "produced_mana": list(c.get("produced_mana") or []),
        "keywords": list(c.get("keywords") or []),
        "power": power,
        "toughness": toughness,
        "loyalty": loyalty,
        "legalities_commander": legal,
        "game_changer": bool(c.get("game_changer", False)),
        "scryfall_id": c.get("id", ""),
        "is_land": "Land" in front_type.split(" // ")[0],
        "is_creature": "Creature" in front_type.split(" // ")[0],
        "is_commander_legal": legal in ("legal", "restricted"),
    }
