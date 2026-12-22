"""Dispatch persisted inventory formats independently of the active pilot."""
from use_cases.labor12 import INVENTORY_VERSIONS as PRIOR_INVENTORIES
from use_cases.labor13 import VERSION as CURRENT

LABOR13_VERSIONS = ("labor13", "labor13.1", "labor13.2", CURRENT)
INVENTORY_VERSIONS = (*PRIOR_INVENTORIES, *LABOR13_VERSIONS)
