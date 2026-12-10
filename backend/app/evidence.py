"""Checks that a quote an agent cites really appears where it says.

Matching is fuzzy (whitespace, case and small OCR-style differences are tolerated)
but a paraphrase or an invented sentence fails.
"""

import re

from rapidfuzz import fuzz

MATCH_THRESHOLD = 88
RUPEE = chr(0x20B9)  # the rupee sign, kept out of the source as a literal


def normalise(text: str) -> str:
    text = text.lower().replace(RUPEE, "rs ")
    text = re.sub(r"[^a-z0-9%.,/ ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


NUMBER = re.compile(r"\d[\d,.]*\d|\d")


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in NUMBER.findall(text)}


def quote_in_text(quote: str, text: str, threshold: int = MATCH_THRESHOLD) -> bool:
    """True if the quote appears in the text. Wording may differ slightly; numbers may not:
    '18,500 farmers' never matches a page that says '1,850 farmers'."""
    q, t = normalise(quote), normalise(text)
    if len(q) < 4:
        return False
    if not _numbers(q) <= _numbers(t):
        return False
    if q in t:
        return True
    return fuzz.partial_ratio(q, t) >= threshold


def parse_ref(ref: str) -> tuple[str, int | None]:
    """'page:3' -> ('page', 3); 'source:2' -> ('source', 2); 'none' -> ('none', None)."""
    ref = (ref or "").strip().lower()
    if ref == "none":
        return "none", None
    match = re.fullmatch(r"(page|source)\s*:\s*(\d+)", ref)
    if not match:
        return "invalid", None
    return match.group(1), int(match.group(2))
