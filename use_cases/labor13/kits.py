"""Quantities per physical component. An explicit quantity replaces only its own allowance."""
from .members import FITTINGS


def hinge_count(height):
    return 2 if height <= 900 else 3 if height <= 1600 else 4 if height <= 2400 else 5


def kit(m, height):
    kind, flags = m["kind"], m["features"]
    result = {}
    if kind == "door" and "fixed" not in flags:
        if "sliding" in flags:
            result["track"] = 1
        elif "lift_up" in flags:
            result.update(hinge=2, gas_lift=2)
        else:
            result["hinge"] = hinge_count(height)
    if kind in {"tray", "drawer"} and "includes_slides" not in flags:
        result["slide"] = 2
    if "handle" in flags and "handleless" not in flags:
        result["handle"] = 1
    if "push" in flags:
        result["push_latch"] = 1
    if "wall_hung" in flags:
        result["mount"] = 1
    if kind == "led_strip":
        result.update(profile=1, driver=1)
    return result


def fitting_role(kind, owner):
    if kind == "slide" and owner == "tray":
        return "pull_out_shelf_slide"
    return FITTINGS[kind]
