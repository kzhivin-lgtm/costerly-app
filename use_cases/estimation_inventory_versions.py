"""Dispatch persisted inventory formats independently of the active pilot."""
from use_cases.labor12 import INVENTORY_VERSIONS as PRIOR_INVENTORIES
from use_cases.labor14 import VERSION as CURRENT

LABOR13_VERSIONS = ("labor13", "labor13.1", "labor13.2", "labor13.3")
PHYSICAL_BILL_VERSIONS = (*LABOR13_VERSIONS, "labor14", "labor14.1", CURRENT)
INVENTORY_VERSIONS = (*PRIOR_INVENTORIES, *PHYSICAL_BILL_VERSIONS)
