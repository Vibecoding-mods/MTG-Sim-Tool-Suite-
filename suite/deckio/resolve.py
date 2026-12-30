"""Name resolution against a CardLibrary (anything with get/has/all_names).

Tiers, in order: exact -> normalized (case, accents, quotes, '/' vs '//') -> punctuation-free ->
face (front/back/split half of 'A // B'). Anything else is UNKNOWN and gets difflib suggestions.
A near-miss is NEVER accepted (regression: Forge turned 'Snowman Starfield' into 'Starfield of Nyx').
"""
import difflib
import re
import unicodedata
from dataclasses import dataclass, field

EXACT, NORMALIZED, FACE, UNKNOWN, AMBIGUOUS = "exact", "normalized", "face", "unknown", "ambiguous"


def norm(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("`", "'").replace("\u00b4", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = re.sub(r"\s*/+\s*", " // ", s)
    return " ".join(s.split()).casefold()


def loose(s):
    """Punctuation-free key."""
    return re.sub(r"[^a-z0-9]+", "", norm(s))


@dataclass
class Resolution:
    query: str
    status: str
    name: str = None                       # canonical library name when resolved
    suggestions: list = field(default_factory=list)

    @property
    def ok(self):
        return self.status in (EXACT, NORMALIZED, FACE)


class Resolver:
    def __init__(self, library):
        self.lib = library
        self.names = list(library.all_names())
        self._exact = set(self.names)
        self._norm, self._loose, self._face = {}, {}, {}
        for n in self.names:
            self._norm.setdefault(norm(n), []).append(n)
            self._loose.setdefault(loose(n), []).append(n)
            parts = [p.strip() for p in n.split(" // ")]
            if len(parts) > 1:
                for p in parts:
                    self._face.setdefault(norm(p), []).append(n)
                    self._face.setdefault(loose(p), []).append(n)
        self._norm_keys = list(self._norm)

    def _pick(self, query, cands, status):
        cands = sorted(set(cands))
        if len(cands) == 1:
            return Resolution(query, status, cands[0])
        return Resolution(query, AMBIGUOUS, None, cands[:5])

    def resolve(self, query):
        q = query.strip()
        if q in self._exact:
            return Resolution(q, EXACT, q)
        k = norm(q)
        if k in self._norm:
            return self._pick(q, self._norm[k], NORMALIZED)
        lk = loose(q)
        if lk and lk in self._loose:
            return self._pick(q, self._loose[lk], NORMALIZED)
        for key in (k, lk):
            if key and key in self._face:
                return self._pick(q, self._face[key], FACE)
        close = difflib.get_close_matches(k, self._norm_keys, n=3, cutoff=0.6)
        sug = [self._norm[c][0] for c in close]
        return Resolution(q, UNKNOWN, None, sug)
