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


# A signal retains a note for ownership review. It does not infer a material.
@lru_cache(maxsize=1)
def _manufacturing_pattern():
    terms = {normalize_hebrew(word) for term in reference()["terms"]
             if term["category"] in {"material","finish","part","assembly","equipment","lighting","mounting","function"}
             for word in [*term["hebrew"],term["english"],*term.get("aliases",()),*term.get("calculation_aliases",())]}
    return re.compile(r"(?<!\w)(?:[והבלכ]{0,2})?(?:"+
                      "|".join(sorted(re.escape(t) for t in terms if len(t)>1))+r")(?!\w)")


_SIGNAL = re.compile(
    r"\b(?:фанер|шпон|мдф|лдсп|дсп|стекл|дуб|фасад|полк|двер|ящик|навес|петл|штанг|детал|"
    r"корпус|шкаф|комод|тумб|цокол|кромк|креп|отделк|тониров|лакир|покрыт|покрас|лак|монтаж|"
    r"сборк|сверл|фрезер|установк|материал|работ|фурнитур|ниша|облицов|столешниц)\w*\b"
    r"|\b(?:materials?|mount(?:ing)?|installation|finish(?:es)?|coating|lacquer|fabrication|hardware|"
    r"plywood|veneer|cabinet|wardrobe|shelf|shelves|drawer|niche|worktop|countertop|item|unit|part|"
    r"חומרי?ם?|גמר|ציפוי|התקנה|ארון|פריט|נגרות|מדף|דלת|עבודות|פירזול)\b"
    r"|(?<!\w)[a-zа-яא-ת]{1,6}[-– ]?\d{1,6}(?!\w)|\d\s*(?:mm|мм|cm|см|ממ)\b", re.I)


def manufacturing_signal(text):
    value = normalize_hebrew(text)
    return bool(_SIGNAL.search(value) or _manufacturing_pattern().search(value))
