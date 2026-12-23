"""Stock and fitting identities shared by both per-unit report formats."""
from use_cases.estimation_front_panels import FRONT_MATERIALS

BOARDS = {
    **FRONT_MATERIALS,
    "hpl_one_sided": ("MDF HPL with backing", "mdf_hdf",
                      {"board_type": "mdf", "surface": "hpl_one_sided", "construction": "hpl_faced"}),
    "stone": ("Natural stone slab", "natural_stone_slab", {}),
    "sandwich": ("Sandwich panel", "lightweight_sandwich_panel", {}),
    "engineered_stone": ("Engineered stone", "engineered_stone_slab", {}),
    "solid_wood": ("Solid wood panel", "timber_solid_wood_panel", {}),
    "glass": ("Glass", "glass", {}),
    "mirror": ("Mirror", "mirror", {}),
    "metal": ("Sheet metal", "sheet_metal", {}),
}
FITTINGS = {
    "hinge": ("Standard concealed hinge, 110 degree, full overlay", "hardware_hinge"),
    "gas_lift": ("Gas lift", "hardware_lift_system"),
    "wardrobe_rail": ("Wardrobe rail", "hardware_storage_system"),
    "handle": ("Handle", "hardware_handle"),
    "drawer_slide": ("Drawer slide", "hardware_drawer_slide"),
    "pull_out_shelf_slide": ("Drawer slide", "hardware_drawer_slide"),
    "mounting_kit": ("Mounting kit", "hardware_mounting_part"),
    "light_fixture": ("Light fixture", "hardware_electrical_component"),
    "support_leg": ("Furniture leg", "hardware_leg_caster"),
}
