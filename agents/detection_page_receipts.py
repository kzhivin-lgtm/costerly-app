"""Read review flags from saved run metadata."""


def review_pages(usage):
    gaps = usage.get("discovery_coverage_gaps", {}) if isinstance(usage,dict) else {}
    return sorted({p for p in gaps.get("review_pages", []) if type(p) is int and p > 0})
