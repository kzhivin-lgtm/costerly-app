"""Local fixtures for the live Discovery and verification boundary. No network clients."""

from types import SimpleNamespace as NS
from io import BytesIO
from PIL import Image
from agents import anthropic_adapter as aa
from agents.island_inventory import pack
from agents.island_discovery import discover


def image(size=(400, 300)):
    out = BytesIO()
    Image.new("RGB", size, "white").save(out, "PNG")
    return out.getvalue()


def card(t="front_elevation", b=(20, 20, 120, 120), **extra):
    return dict(
        dict(
            t=t,
            core_bbox=list(b),
            bbox=list(b),
        ),
        **extra,
    )


def near_duplicate(view=None):
    """Force a genuinely ambiguous pair for tests of model checks and rollback."""
    v = view or card()
    x, y, u, d = v["core_bbox"]
    return dict(v, core_bbox=[x, y, u - 1, d])


def sheet(*cards, p=1, excluded=()):
    return dict(p=p, islands=list(cards), excluded=list(excluded))


def observation(task, *facts, pairs=()):
    return dict(task_id=task, facts=list(facts),pair_refs=list(pairs))


def fact(kind, text, criterion="Geometric & Visual Compatibility", **fields):
    return dict(kind=kind, observation=text,criterion=criterion, refs=[], **fields)


def solo_membership(group_id):
    from agents.membership16.request import alias
    from agents.detection_version import STAGED_MEMBERSHIP

    if STAGED_MEMBERSHIP:
        return dict(orders={"S" + alias(group_id).split(".")[0]: [
            dict(mark="-", caption="-", source=alias(group_id), regions=[], views=[alias(group_id)],
                 criteria=["G"], witnesses=[], options=[], basis="Complete independent elevation.")]},
                    support_only=[], uncertain=[])
    return dict(pair_decisions=[], items=[
        dict(item_id="I01", technical_views=[alias(group_id)], pair_refs=[], supporting_evidence=[],
             annotations=[], basis="Complete dimensioned elevation with no competing view.")
    ], unrelated=[], review_required=[])


def mock_response(value, model, reason="end_turn"):
    # Fixtures use the local representation with Python's page and zone IDs.
    # Convert only the provider side to the actual keyed wire format.
    if isinstance(value, dict) and any(isinstance(value.get(k), list) for k in ("sheets", "checks")):
        field = "sheets" if "sheets" in value else "checks"
        key = "p" if field == "sheets" else "z"
        pairs = []
        for row in value[field]:
            name = f"p{row['p']}" if key == "p" else row["z"]
            item = {k: v for k, v in row.items() if k != key}
            patch = item.get("patch")
            if isinstance(patch, dict) and name.startswith(f"p{patch.get('p')}z"):
                item["patch"] = {k: v for k, v in patch.items() if k != "p"}
            pairs.append(pack(name) + ":" + pack(item))
        # Serialize pairs directly so duplicate page and zone keys reach the parser.
        fields = [pack(k) + ":" + pack(v) for k, v in value.items() if k != field]
        fields.append(pack(field) + ":{" + ",".join(pairs) + "}")
        payload = "{" + ",".join(fields) + "}"
    else:
        payload = pack(value)
    return NS(
        content=[NS(type="text", text=payload)] if value is not None else [],
        model=model,
        id="local",
        stop_reason=reason,
        usage=NS(input_tokens=11, output_tokens=7, cache_creation_input_tokens=0, cache_read_input_tokens=0),
    ), dict(request_started_at="2026-10-16T00:00:00+00:00", request_finished_at="2026-10-16T00:00:01+00:00")


def run(
    monkeypatch, answers, *, n=1, regions=(), facts=(), frames=None, package=None, images=None, calls=None
):
    answers = iter(answers)
    monkeypatch.setattr(aa, "get_anthropic_client", lambda: object())

    def provider(client, **request):
        if calls is not None:
            calls.append(request)
        answer = next(answers)
        if callable(answer):
            answer = answer(request)
        return mock_response(answer, request["model"])

    return discover(
        package or {},
        facts,
        regions,
        frames or {i: dict(width=400, height=300) for i in range(1, n + 1)},
        images or [image()] * n,
        provider,
        None,
    )
