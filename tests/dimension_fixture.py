"""Treat each test fixture as a complete document in isolated graph checks."""

from collections import Counter, defaultdict
from decimal import Decimal

from agents.dimension_fingerprint import DimensionWeights
from agents.schemas.detection_registry_schema import compile_detection_v5_dimension_graph


def score_fixture(views, **kwargs):
    positions = defaultdict(set)
    for view in views:
        for row in view.get("occurrences", ()):
            if row.get("value_mm") is not None:
                key = row.get("ambiguity_key") or row["occurrence_id"]
                positions[view["group_id"], key].add(Decimal(str(row["value_mm"])))
    weights = DimensionWeights.from_positions(positions.values(), Counter())
    return compile_detection_v5_dimension_graph(views, weights=weights, **kwargs)
