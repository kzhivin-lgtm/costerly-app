"""Each model answers a different question. A failed search is never an empty search."""
from functools import partial

from use_cases.labor13 import router
from use_cases.labor13.requests import decode
from . import VERSION
from .measurements import prepare_drawings
from .requests import FRONT, UNDERSTANDING, geometry_schema, request


def read(pack, invoke):
    from use_cases.estimation_parts_check_runtime import PartsCheckRequestError

    oid = pack["card"]["object_id"]
    warnings, unknown = [], False

    def ask(stage, schema, **context):
        nonlocal unknown
        try:
            return invoke(f"labor14_{stage}:{oid}", request(pack, stage=stage, **context),
                          partial(decode, schema=schema))
        except PartsCheckRequestError as exc:
            warnings.append(f"{stage} unavailable ({exc.reason})")
            unknown |= exc.usage_unavailable

    description = ask("understanding", UNDERSTANDING) or dict(
        product="standard", description="", views=[], stocks=[], members=[])
    route = router.select(description["product"], description["members"])
    front = ask("front", FRONT, description=description, route=route)
    spatial = ask("geometry", geometry_schema(pack, front), description=description, route=route, front=front)
    return description, route, front, spatial, warnings, unknown


def interpret(pack, invoke):
    from .structure import inventory

    description, route, front, spatial, warnings, unknown = read(pack, invoke)
    doc = inventory(description, front, spatial, pack, route)
    return doc, route, front, warnings, unknown


def build_report(**kwargs):
    from use_cases.labor13.runtime import physical_report

    return physical_report(reader=interpret, version=VERSION, prepare_drawings=prepare_drawings, **kwargs)
