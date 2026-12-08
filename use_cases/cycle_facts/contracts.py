"""Explicit compatibility for immutable source inputs with/without a registry."""
LEGACY_INPUT_CONTRACT = "estimation_input_v4"
REGISTRY_INPUT_CONTRACT = "estimation_input_v5_cycle_facts"
SUPPORTED_INPUT_CONTRACTS = frozenset({LEGACY_INPUT_CONTRACT, REGISTRY_INPUT_CONTRACT})
