"""One session, one active Detection. No module-level cache or persistence."""
from decimal import Decimal, InvalidOperation

from .lab import require


def selection(user, company, run, file_name, item, row):
    try:
        qty = Decimal(str(row.get("quantity")))
        if not qty.is_finite() or qty <= 0 or qty != qty.to_integral_value():
            return None
    except (InvalidOperation, ValueError):
        return None
    return dict(user=user, company=company, run=run, file=file_name, item=item,
                name=str(row.get("name") or "").strip(), quantity=int(qty))


def activate(previous, user, company, run, file_name, blob, choices):
    key = user, company, run, file_name
    if not previous or previous.get("key") != key or previous.get("blob") != blob:
        return dict(key=key, blob=blob, generation=None, cards={}, combined={}, pending=None)
    def valid(card):
        scope = card["scope"]
        item = scope["item"]
        return item in choices and selection(*key, item, choices[item]) == scope
    for item, card in list(previous["cards"].items()):
        if not valid(card):
            del previous["cards"][item]
            previous["combined"] = None
    if previous["pending"] and not valid(previous["pending"]):
        previous["pending"] = None
    return previous


def generation(card):
    meta = card["meta"]
    return tuple(meta[k] for k in ("company", "run", "source_sha256", "registry_sha256", "ocr_event_id"))


def prepare(state, card):
    scope = card["scope"]
    require(tuple(scope[k] for k in ("user", "company", "run", "file")) == state["key"]
            and scope["company"] == card["meta"]["company"]
            and scope["item"] == card["meta"]["object"], "foreign preview")
    revision = generation(card)
    if state["generation"] != revision:
        state.update(generation=revision, cards={}, combined={})
    # Only the currently selected object can have an unconsumed paid request.
    state["pending"] = card


def finish(state, card, result):
    require(card is state["pending"] and generation(card) == state["generation"]
            and "body" not in card, "superseded preview")
    card["result"] = result
    if result.get("error") or "stages" not in result:
        return
    require(result["stages"]["packet"]["source"]["package"] == card["meta"]["package_sha256"],
            "wrong preview result")
    state["cards"][card["scope"]["item"]] = card
    state.update(pending=None, combined=None)


def snapshot(state):
    # Re-evaluate from immutable per-card evidence only after a change, never
    # on a view/overlay switch. A third competing view can revoke a prior link.
    if state["combined"] is None:
        from .document_blocks import reconcile
        state["combined"] = reconcile(state["cards"])
    return state["combined"]
