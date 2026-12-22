"""Dispatch persisted inventory formats independently of the active pilot."""
from use_cases.labor12 import INVENTORY_VERSIONS as PRIOR_INVENTORIES
from use_cases.labor13 import VERSION as CURRENT

INVENTORY_VERSIONS = (*PRIOR_INVENTORIES, CURRENT)
