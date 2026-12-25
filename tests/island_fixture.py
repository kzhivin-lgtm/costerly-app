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
            ev=[],
            cr=[],
            visual_description="One rectangular cabinet with a pair of doors and two inset panels.",
        ),
        **extra,
    )


def sheet(*cards, p=1, excluded=()):
    return dict(p=p, islands=list(cards), excluded=list(excluded))


def mock_response(value, model, reason="end_turn"):
    return NS(
        content=[NS(type="text", text=pack(value))] if value is not None else [],
        model=model,
        id="local",
        stop_reason=reason,
        usage=NS(
            input_tokens=11, output_tokens=7, cache_creation_input_tokens=0, cache_read_input_tokens=0
        ),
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
        False,
    )
