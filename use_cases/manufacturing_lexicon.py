"""Versioned Hebrew manufacturing reference. Unknown source text always survives."""
from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata

VERSION = "manufacturing_he_v1"
MAX_CONTEXT_TERMS = 64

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

@lru_cache(maxsize=1)
def _index():
    def pattern(row, alias):
        # Unit abbreviations such as ל must not parse כבל (cable) as litres.
        if row["category"] == "dimension" and len(alias) <= 2:
            return re.compile(r"(?<!\w)\d+(?:[.,]\d+)?\s*" + re.escape(alias) + r"(?!\w)")
        return re.compile(r"(?<!\w)(?:[והבלכ]{0,2})?" + re.escape(alias) + r"(?!\w)")
    return [(row, [(a, pattern(row, a))
                   for a in sorted({normalize_hebrew(a) for a in [*row["hebrew"], row["english"]]}, key=lambda a: (-len(a), a)) if a])
            for row in reference()["terms"]]

def lookup(text):
    """Return all possible concepts. Polysemy is intentional, never pick the first."""
    observed = normalize_hebrew(text)
    matches = []
    for term, aliases in _index():
        hits = [a for a, pattern in aliases if pattern.search(observed)]
        if hits:
            matches.append({"id": term["id"], "category": term["category"], "meaning": term["english"],
                            "matched": max(hits, key=len)})
    return sorted(matches, key=lambda r: (-len(r["matched"]), r["id"]))

def relevant_context(text):
    matches = lookup(text)
    ref = reference()
    categories = {row["category"] for row in matches[:MAX_CONTEXT_TERMS]}
    return {"version": VERSION, "revision": ref.get("revision", VERSION),
            "taxonomy": {k:v for k,v in ref.get("taxonomy", {}).items() if k in categories},
            "terms": matches[:MAX_CONTEXT_TERMS],
            "audit": {"matched": len(matches), "supplied": min(len(matches), MAX_CONTEXT_TERMS),
                      "limit": MAX_CONTEXT_TERMS, "omitted_reference_only": max(0, len(matches)-MAX_CONTEXT_TERMS)},
            "policy": reference()["policy"]}
