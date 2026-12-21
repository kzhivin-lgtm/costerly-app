"""Resolve material pricing fields for the active catalog contracts."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from use_cases.estimation_v3_material_contract import SPECIFICATION_KEYS
from use_cases.material_identity_status import pricing_key_fact_fields, pricing_policy_by_family_code


def _pricing_key_fields_by_resolver_family(
    *, families: set[str], material_families: Sequence[Mapping[str, Any]],
    material_pricing_policies: Sequence[Mapping[str, Any]],
) -> dict[str, tuple[str, ...]]:
    """Expose the existing policy's source facts to V3 extraction.

    This is a retrieval aid only. The model may return an attribute only when
    the preview proves it, while Material Resolver retains sole authority over
    whether the completed facts form a usable Pricing Key.
    """
    policies = pricing_policy_by_family_code(material_pricing_policies, families=material_families)
    result: dict[str, tuple[str, ...]] = {}
    for family in families:
        policy = policies.get(family)
        if policy is None:
            continue
        fields = tuple(dict.fromkeys(
            field
            for code in policy.get("pricing_key_attribute_codes") or ()
            for field in pricing_key_fact_fields(str(code))
            if field in SPECIFICATION_KEYS
        ))
        result[family] = fields
    return result
