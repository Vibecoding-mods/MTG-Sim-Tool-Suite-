"""Deck loader: parse deck text/JSON, resolve names against the card library, validate for Commander."""
from .parser import parse_deck_text, RawDeck, RawCard
from .resolve import Resolver, Resolution, norm
from .deck import Deck, Entry, build_deck, load_deck_text, load_deck_file, to_text
from .validate import validate, Report
from .forge import to_forge_dict, write_forge_json, raw_from_forge_json
