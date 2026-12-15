"""Versioned Hebrew manufacturing reference. Unknown source text always survives."""
from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata

VERSION = "manufacturing_he_v1"
MAX_CONTEXT_TERMS = 64
_HEBREW_LETTER = re.compile(r"[\u05d0-\u05ea\u05ef-\u05f2]")

def normalize_hebrew(text):
    text = unicodedata.normalize("NFKC", str(text)).casefold()
    text = re.sub(r"[\u0591-\u05bd\u05bf-\u05c7\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", text)
    text = re.sub(r"[’‘׳'״\"]", "", text)
    return " ".join(re.sub(r"[^\w.%²³]+", " ", text).split())

@lru_cache(maxsize=1)
def reference():
    value = json.loads((Path(__file__).resolve().parents[1] / "data/manufacturing_he_v1.json").read_text())
    ids = [t["id"] for t in value["terms"]]
    if value["version"] != VERSION or len(ids) != len(set(ids)):
        raise ValueError("Invalid manufacturing reference identity")
    return value

@lru_cache(maxsize=2)
def _index(calculation=False):
    def pattern(row, alias):
        # Unit abbreviations such as ל must not parse כבל (cable) as litres.
        if row["category"] == "dimension" and len(alias) <= 2:
            return re.compile(r"(?<!\w)\d+(?:[.,]\d+)?\s*" + re.escape(alias) + r"(?!\w)")
        return re.compile(r"(?<!\w)(?:[והבלכ]{0,2})?" + re.escape(alias) + r"(?!\w)")
    return [(row, [(a, pattern(row, a))
                   for a in sorted({normalize_hebrew(a) for a in [*row["hebrew"], row["english"], *row.get("aliases", ()),
                       *(row.get("calculation_aliases", ()) if calculation else ())]}, key=lambda a: (-len(a), a)) if a])
            for row in reference()["terms"] if calculation or not row.get("calculation_only")]

def lookup(text, *, calculation=False):
    """Return all possible concepts. Polysemy is intentional, never pick the first."""
    observed = normalize_hebrew(text)
    matches = []
    for term, aliases in _index(calculation):
        hits = [a for a, pattern in aliases if pattern.search(observed)]
        if hits:
            matches.append({"id": term["id"], "category": term["category"], "meaning": term["english"],
                            "matched": max(hits, key=len)})
    return sorted(matches, key=lambda r: (-len(r["matched"]), r["id"]))

@lru_cache(maxsize=1)
def _view_caption_aliases():
    return {
        normalize_hebrew(alias): row["english"]
        for row in reference()["terms"]
        if row["id"] in {"document.exterior_view", "document.interior_view"}
        for alias in [row["english"], *row["hebrew"]]
    }


def lookup_view_caption(text):
    """Match a whole drawing caption, preserving ordinary interior/exterior prose."""
    return _view_caption_aliases().get(normalize_hebrew(text))


def relevant_context(text, *, categories=None, hebrew_only=False):
    has_hebrew = bool(_HEBREW_LETTER.search(unicodedata.normalize("NFKC", str(text))))
    if hebrew_only and not has_hebrew:
        return None
    matches = [row for row in lookup(text) if categories is None or row["category"] in categories]
    ref = reference()
    matched_categories = {row["category"] for row in matches[:MAX_CONTEXT_TERMS]}
    return {"version": VERSION, "revision": ref.get("revision", VERSION),
            **({"source_language": "hebrew"} if has_hebrew else {}),
            "taxonomy": {k:v for k,v in ref.get("taxonomy", {}).items() if k in matched_categories},
            "terms": matches[:MAX_CONTEXT_TERMS],
            "audit": {"matched": len(matches), "supplied": min(len(matches), MAX_CONTEXT_TERMS),
                      "limit": MAX_CONTEXT_TERMS, "omitted_reference_only": max(0, len(matches)-MAX_CONTEXT_TERMS)},
            "policy": reference()["policy"]}
