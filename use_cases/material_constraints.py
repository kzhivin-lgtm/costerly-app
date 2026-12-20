"""Preserve explicit stock and runner requirements before the purchasing optimizer."""
import re
from dataclasses import replace
from decimal import Decimal, InvalidOperation

_SPECIES = {
    "birch": r"birch|бер[её]з\w*|ליבנה|בירץ",
    "pine": r"pine|softwood|сосн\w*|хвойн\w*|אורן",
    "okoume": r"okoume|окуме|אוקומה|אוקמה",
    "poplar": r"poplar|топол\w*|צפצפה",
    "eucalyptus": r"eucalyptus|эвкалипт\w*|אקליפטוס",
    "bamboo": r"bamboo|бамбук\w*|במבוק",
    "oak": r"oak|дуб\w*|אלון",
    "beech": r"beech|бук\w*|בוק",
    "walnut": r"walnut|орех\w*|אגוז",
    "maple": r"maple|кл[её]н\w*|מייפל",
    "ash": r"ash|ясен\w*|מילה",
    "spruce": r"spruce|елов\w*|אשוח",
    "meranti": r"meranti|меранти|מרנטי",
    "mixed": r"combi[- ]core|mixed hardwood|смешанн\w*",
}
_MOUNT = {"undermount": r"under[ -]?mount|concealed|скрыт\w*|נסתר\w*",
          "side": r"side[ -]?mount|roller|боков\w*|роликов\w*|צידי\w*"}
_CLOSING = {"soft": r"soft[ -]?close|доводчик\w*|טריקה שקטה",
            "standard": r"non[ -]?soft[ -]?close|без доводчика|ללא טריקה שקטה"}
_BRANDS = {"blum": r"blum|блюм|בלום", "hettich": r"hettich|хеттих|הטיך",
           "grass": r"grass|грасс|גראס"}


def _traits(text, patterns):
    return {k for k,v in patterns.items() if re.search(r"\b(?:" + v + r")\b", text, re.I)}


def stock_traits(text):
    return _traits(text, _SPECIES)


def _runner(text):
    closing = _traits(text, _CLOSING)
    if "standard" in closing:
        closing.discard("soft")
    return dict(mount=_traits(text, _MOUNT), closing=closing, brand=_traits(text, _BRANDS))


def constraints_for(row, family, notes):
    attrs = {}
    if family in {"plywood","plywood_special","timber_solid_wood_panel"}:
        attrs["species"] = stock_traits(" ".join(notes))
    if row.get("role") in {"drawer_slide","pull_out_shelf_slide"}:
        attrs.update(_runner(" ".join([row.get("material_hint") or "", *notes, *(
            r["quote"] for r in row.get("manufacturing_requirements", ())
            if r["kind"] == "hardware" and r["polarity"] == "required")])))
    return {k: "|".join(sorted(values)) for k, values in attrs.items() if values}


def fixed_thickness(dim):
    basis = dim.get("basis") or ""
    return bool(dim.get("mm") and basis and basis not in {"unknown","scaled_projection"} and
                "assumption" not in basis and "default" not in basis)


def match(wanted, name, spec):
    """Return missing attributes for a broader match, or None for a contradiction."""
    text = " ".join([name, *(str(spec.get(k) or "") for k in
                    ("species","wood_species","mount","mounting","mechanism","brand","closing"))])
    actual = _runner(text) if "mount" in wanted or "closing" in wanted or "brand" in wanted else {}
    if "species" in wanted:
        actual["species"] = stock_traits(text)
        if not actual["species"]:
            # Unknown qualifiers may name a different species. Only a plainly
            # generic label is a safe parent of explicitly named stock.
            remainder = re.sub(r"\b(?:plywood|sheet|raw|plain|panel|timber|wood|solid|фанер\w*|לביד|סנדוויץ|"
                               r'interior|dry|grade|[abc]+/[abc]+|\d+(?:\.\d+)?\s*(?:mm|мм|מ[״"]?מ)?)\b',
                               "", name, flags=re.I)
            if spec.get("species") or spec.get("wood_species") or re.search(r"[^\W\d_]", remainder):
                return None
    missing = []
    for key, value in wanted.items():
        if key == "thickness_mm":
            thickness = spec.get("thickness_mm") or spec.get("thickness")
            try:
                if not thickness or Decimal(str(value)) != Decimal(str(thickness)):
                    return None
            except InvalidOperation:
                return None
        elif "|" in value or (actual[key] and actual[key] != {value}):
            return None
        elif not actual[key]:
            missing.append(key)
    return sorted(missing)


def prefer_compatible(options, wanted, key):
    ranked = []
    for candidate in options:
        missing = match(wanted, candidate.display_name, candidate.label_specifications or {})
        if missing is not None:
            ranked.append((len(missing), candidate))
    best = min((rank for rank,_ in ranked), default=None)
    selected = tuple(c for rank,c in ranked if rank == best)
    # Nominal thickness already participates in the stock key. Do not separate
    # identical sheets merely because some thicknesses were explicitly drawn.
    suffix = "".join(f"|{k}={v}" for k,v in sorted(wanted.items()) if k != "thickness_mm")
    if not suffix:
        return key, selected
    key += suffix
    return key, tuple(replace(c, selection_key=key, candidate_id=c.candidate_id+suffix) for c in selected)
