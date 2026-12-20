"""Deterministic project-level material purchasing plans.

The Material Engine is intentionally independent of OCR, visual interpretation
and catalog identity matching.  It receives already-resolved material demands
and compatible purchasable candidates, aggregates every compatible demand in
one estimate, and chooses the least-cost complete purchase plan.  This keeps
sheet nesting and stock rounding at estimate scope rather than on individual
objects or parts.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from typing import Literal, Mapping, Sequence


PurchaseKind = Literal["sheet", "area_direct", "linear_stock", "linear_cut", "volume_direct", "piece", "direct"]
PlanStatus = Literal["planned", "needs_review"]
_MAX_SHEET_SPLIT_PIECES_PER_FINISHED_PART = 256
_APPROXIMATE_SHEET_WASTE_FACTOR = Decimal("1.10")


class MaterialEngineError(ValueError):
    """Raised when a caller gives the deterministic engine an invalid fact."""


def _decimal(value: Decimal | int | float | str, field: str) -> Decimal:
    if isinstance(value, bool):
        raise MaterialEngineError(f"{field} must be numeric")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise MaterialEngineError(f"{field} must be numeric") from exc
    if not result.is_finite():
        raise MaterialEngineError(f"{field} must be finite")
    return result


def _positive(value: Decimal | int | float | str, field: str) -> Decimal:
    result = _decimal(value, field)
    if result <= 0:
        raise MaterialEngineError(f"{field} must be positive")
    return result


def _whole(value: Decimal, field: str) -> int:
    if value != value.to_integral_value():
        raise MaterialEngineError(f"{field} must be a whole number")
    return int(value)


@dataclass(frozen=True)
class MaterialDemand:
    """One physical requirement produced by one estimate part.

    ``selection_key`` is built by the Material Resolver from the material
    family and its completed Pricing Key.  It deliberately keeps product
    selection out of the Estimation Agent and makes only truly compatible
    demands eligible for consolidation.
    """

    demand_id: str
    object_id: str
    material_family: str
    selection_key: str
    quantity: Decimal | int | float | str
    unit: str
    compatible_candidate_ids: tuple[str, ...]
    part_id: str | None = None
    material_requirement_id: str | None = None
    length_mm: Decimal | int | float | str | None = None
    width_mm: Decimal | int | float | str | None = None
    area_mm2: Decimal | int | float | str | None = None
    linear_length_mm: Decimal | int | float | str | None = None
    volume_mm3: Decimal | int | float | str | None = None
    rotation_allowed: bool = True


@dataclass(frozen=True)
class MaterialSupplyCandidate:
    """A concrete purchase option pre-filtered by Material Resolver.

    ``price_per_purchase_unit`` is always ex VAT and in the purchase unit
    represented by ``purchase_kind``.  Converting source offer units into this
    value belongs at the Resolver boundary, before the Engine compares basket
    totals.
    """

    candidate_id: str
    material_family: str
    selection_key: str
    purchase_kind: PurchaseKind
    price_per_purchase_unit: Decimal | int | float | str
    currency: str = "ILS"
    purchasable_dimensions: Mapping[str, Decimal | int | float | str] | None = None
    package_quantity: Decimal | int | float | str = Decimal("1")
    kerf_mm: Decimal | int | float | str = Decimal("0")
    authority: Literal["company", "israel_reference", "assumption"] = "company"
    display_name: str = ""
    offer_id: str | None = None
    reference_price_id: str | None = None
    label_specifications: Mapping[str, object] | None = None


@dataclass(frozen=True)
class MaterialAllocation:
    demand_id: str
    purchase_index: int
    object_id: str
    material_requirement_id: str | None = None
    length_mm: Decimal | None = None
    width_mm: Decimal | None = None
    area_mm2: Decimal | None = None
    volume_mm3: Decimal | None = None
    quantity: Decimal | None = None
    rotated: bool = False
    part_id: str | None = None


def allocation_part_id(allocation: Mapping[str, object]) -> str | None:
    """Read physical identity independently of purchase/candidate identity.

    New snapshots carry the Demand's explicit part_id. The decoder is only
    for existing snapshots, whose ordinary and Assumption demand IDs differed.
    """
    if allocation.get("part_id"):
        return str(allocation["part_id"])
    prefix = str(allocation.get("object_id") or "") + ":"
    demand_id = str(allocation.get("demand_id") or "")
    if prefix == ":" or not demand_id.startswith(prefix):
        return None
    return demand_id[len(prefix):].removesuffix(":assumption") or None


@dataclass(frozen=True)
class MaterialPurchaseLine:
    selection_key: str
    candidate_id: str
    purchase_kind: PurchaseKind
    purchase_quantity: Decimal
    price_per_purchase_unit: Decimal
    total_cost: Decimal
    currency: str
    allocations: tuple[MaterialAllocation, ...]
    purchase_quantity_is_manual: bool = False


@dataclass(frozen=True)
class MaterialPlan:
    status: PlanStatus
    lines: tuple[MaterialPurchaseLine, ...]
    unresolved_demand_ids: tuple[str, ...] = ()
    reason_codes: tuple[str, ...] = ()
    algorithm_version: str = "material_engine_v2"


@dataclass(frozen=True)
class _CandidatePlan:
    line: MaterialPurchaseLine | None
    reason_code: str | None = None


def _candidate_dimensions(candidate: MaterialSupplyCandidate) -> tuple[Decimal, Decimal | None]:
    dimensions = dict(candidate.purchasable_dimensions or {})
    length = _positive(dimensions.get("length_mm"), "purchasable_dimensions.length_mm")
    width_value = dimensions.get("width_mm")
    width = _positive(width_value, "purchasable_dimensions.width_mm") if width_value is not None else None
    return length, width


def _demand_dimensions(demand: MaterialDemand) -> tuple[Decimal, Decimal]:
    if demand.length_mm is None or demand.width_mm is None:
        raise MaterialEngineError("sheet demand requires length_mm and width_mm")
    return (
        _positive(demand.length_mm, "demand.length_mm"),
        _positive(demand.width_mm, "demand.width_mm"),
    )


def _demand_quantity(demand: MaterialDemand, *, whole: bool = False) -> Decimal:
    quantity = _positive(demand.quantity, "demand.quantity")
    if whole:
        _whole(quantity, "demand.quantity")
    return quantity


def _demand_area(demand: MaterialDemand) -> Decimal | None:
    if demand.area_mm2 is None:
        return None
    return _positive(demand.area_mm2, "demand.area_mm2")


def _demand_linear_length(demand: MaterialDemand) -> Decimal | None:
    if demand.linear_length_mm is None:
        return None
    return _positive(demand.linear_length_mm, "demand.linear_length_mm")


def _demand_volume(demand: MaterialDemand) -> Decimal | None:
    if demand.volume_mm3 is None:
        return None
    return _positive(demand.volume_mm3, "demand.volume_mm3")


def _ceil(value: Decimal) -> Decimal:
    return value.to_integral_value(rounding=ROUND_CEILING)


def _split_sheet_part(
    *, length: Decimal, width: Decimal, sheet_length: Decimal, sheet_width: Decimal,
    kerf: Decimal,
) -> tuple[tuple[Decimal, Decimal], ...]:
    """Validate that a finished panel fits one physical purchasable sheet.

    A material plan is not allowed to silently turn one finished panel into
    fictional joinable cut-parts. If no C/I sheet fits, the adapter supplies a
    dimension-compatible Assumption Fallback as a separately disclosed price.
    """
    usable_length, usable_width = sheet_length - kerf, sheet_width - kerf
    if usable_length <= 0 or usable_width <= 0:
        raise MaterialEngineError("sheet dimensions must exceed kerf")
    if length > usable_length or width > usable_width:
        raise MaterialEngineError("finished_part_exceeds_purchasable_sheet")
    return ((length, width),)


def _validate_candidate(candidate: MaterialSupplyCandidate) -> None:
    if not candidate.candidate_id or not candidate.selection_key or not candidate.material_family:
        raise MaterialEngineError("candidate id, family and selection key are required")
    _positive(candidate.price_per_purchase_unit, "candidate.price_per_purchase_unit")
    _positive(candidate.package_quantity, "candidate.package_quantity")
    kerf = _decimal(candidate.kerf_mm, "candidate.kerf_mm")
    if kerf < 0:
        raise MaterialEngineError("candidate.kerf_mm cannot be negative")
    if candidate.purchase_kind in {"sheet", "linear_stock"}:
        _candidate_dimensions(candidate)


def cnc_sized_sheet_quantity(candidate, demands, area_quantity):
    sizing = (candidate.label_specifications or {}).get("cnc_sheet_sizing")
    if not sizing:
        return area_quantity
    from use_cases.wood_cnc_calculation import Blank, StockBatch, layout_joinable_sheet

    length, width = _candidate_dimensions(candidate)
    locked = set(sizing["locked_part_ids"])
    blanks = []
    for demand in demands:
        if demand.length_mm is None or demand.width_mm is None:
            continue
        pieces = _ceil(_demand_quantity(demand))
        blanks.append(Blank(
            demand.demand_id, float(demand.length_mm), float(demand.width_mm), int(pieces),
            rotation_allowed=demand.demand_id not in locked,
        ))
    if not blanks:
        return area_quantity
    batch = StockBatch(
        candidate.candidate_id, "sheet", float(length), float(width), sizing["thickness_mm"], tuple(blanks),
        common_cut=candidate.material_family == "melamine_faced_particleboard",
    )
    layout = layout_joinable_sheet(batch)
    count = Decimal(layout["stock_count"])
    # Fully placed stock already includes trim, kerf and actual offcuts.
    # Keep the area floor for legacy, mixed and incomplete purchases.
    if (sizing.get("layout_primary") and not layout["unplaced"] and count > 0
            and len(blanks)==len(demands) and all(
                str(d.unit or "").strip().casefold() not in {"sheet","sheets"} and _demand_area(d) is None
                for d in demands)):
        return count
    return max(area_quantity, count)


def _place_sheet_parts(
    *, demands: Sequence[MaterialDemand], candidate: MaterialSupplyCandidate
) -> _CandidatePlan:
    sheet_length, sheet_width = _candidate_dimensions(candidate)
    if sheet_width is None:
        raise MaterialEngineError("sheet candidate requires width_mm")
    total_area = Decimal("0")
    direct_sheet_quantity = Decimal("0")
    allocations: list[MaterialAllocation] = []
    for demand in demands:
        if str(demand.unit or "").strip().casefold() in {"sheet", "sheets"}:
            quantity = _whole(_demand_quantity(demand, whole=True), "demand.quantity")
            direct_sheet_quantity += Decimal(quantity)
            allocations.append(MaterialAllocation(
                demand_id=demand.demand_id, purchase_index=1, object_id=demand.object_id,
                material_requirement_id=demand.material_requirement_id, part_id=demand.part_id,
                area_mm2=quantity * sheet_length * sheet_width, quantity=Decimal(quantity),
            ))
            continue
        area = _demand_area(demand)
        if area is not None:
            total_area += area
            allocations.append(MaterialAllocation(
                demand_id=demand.demand_id, purchase_index=1, object_id=demand.object_id,
                material_requirement_id=demand.material_requirement_id, part_id=demand.part_id, area_mm2=area,
            ))
            continue
        # A sheet-form Company offer is not compatible with a discrete demand
        # such as a complete door system. Reject only this candidate so a
        # cleared piece candidate can still supply the same requirement.
        if demand.length_mm is None or demand.width_mm is None:
            return _CandidatePlan(line=None, reason_code="sheet_geometry_required")
        quantity = _whole(_demand_quantity(demand, whole=True), "demand.quantity")
        length, width = _demand_dimensions(demand)
        area = length * width * quantity
        total_area += area
        allocations.append(MaterialAllocation(
            demand_id=demand.demand_id, purchase_index=1,
            object_id=demand.object_id,
            material_requirement_id=demand.material_requirement_id, part_id=demand.part_id,
            length_mm=length, width_mm=width, area_mm2=area, quantity=Decimal(quantity),
        ))

    price = _positive(candidate.price_per_purchase_unit, "candidate.price_per_purchase_unit")
    quantity = direct_sheet_quantity + _ceil(
        total_area * _APPROXIMATE_SHEET_WASTE_FACTOR / (sheet_length * sheet_width)
    )
    quantity = cnc_sized_sheet_quantity(candidate, demands, quantity)
    return _CandidatePlan(line=MaterialPurchaseLine(
        selection_key=candidate.selection_key,
        candidate_id=candidate.candidate_id,
        purchase_kind="sheet",
        purchase_quantity=quantity,
        price_per_purchase_unit=price,
        total_cost=price * quantity,
        currency=candidate.currency,
        allocations=tuple(allocations),
    ))


def _plan_area_direct(*, demands, candidate):
    allocations = []
    for demand in demands:
        area = _demand_area(demand)
        if area is None:
            if demand.length_mm is None or demand.width_mm is None:
                return _CandidatePlan(line=None, reason_code="area_geometry_required")
            length, width = _demand_dimensions(demand)
            area = length * width * _demand_quantity(demand, whole=True)
        allocations.append(MaterialAllocation(
            demand_id=demand.demand_id, purchase_index=1, object_id=demand.object_id,
            material_requirement_id=demand.material_requirement_id, part_id=demand.part_id, area_mm2=area,
        ))
    quantity = sum(row.area_mm2 for row in allocations) / Decimal("1000000")
    price = _positive(candidate.price_per_purchase_unit, "candidate.price_per_purchase_unit")
    return _CandidatePlan(line=MaterialPurchaseLine(
        selection_key=candidate.selection_key, candidate_id=candidate.candidate_id,
        purchase_kind="area_direct", purchase_quantity=quantity, price_per_purchase_unit=price,
        total_cost=quantity * price, currency=candidate.currency, allocations=tuple(allocations),
    ))


def _place_linear_stock(
    *, demands: Sequence[MaterialDemand], candidate: MaterialSupplyCandidate
) -> _CandidatePlan:
    stock_length, _unused_width = _candidate_dimensions(candidate)
    kerf = _decimal(candidate.kerf_mm, "candidate.kerf_mm")
    cuts: list[tuple[Decimal, MaterialDemand, int]] = []
    aggregate_demands: list[tuple[MaterialDemand, Decimal]] = []
    for demand in demands:
        aggregate_length = _demand_linear_length(demand)
        if aggregate_length is not None:
            aggregate_demands.append((demand, aggregate_length))
            continue
        quantity = _whole(_demand_quantity(demand, whole=True), "demand.quantity")
        if demand.length_mm is None:
            raise MaterialEngineError("linear-stock demand requires length_mm")
        length = _positive(demand.length_mm, "demand.length_mm") + kerf
        for index in range(quantity):
            cuts.append((length, demand, index))
    cuts.sort(key=lambda cut: (-cut[0], cut[1].demand_id, cut[2]))
    remaining: list[Decimal] = []
    allocations: list[MaterialAllocation] = []
    for length, demand, _index in cuts:
        if length > stock_length:
            return _CandidatePlan(line=None, reason_code="demand_exceeds_purchasable_stock")
        selected = next((index for index, free in enumerate(remaining) if free >= length), None)
        if selected is None:
            remaining.append(stock_length - length)
            selected = len(remaining) - 1
        else:
            remaining[selected] -= length
        allocations.append(MaterialAllocation(
            demand_id=demand.demand_id, purchase_index=selected + 1,
            object_id=demand.object_id,
            material_requirement_id=demand.material_requirement_id, part_id=demand.part_id,
            length_mm=length - kerf, quantity=Decimal("1"),
        ))

    for demand, aggregate_length in aggregate_demands:
        outstanding = aggregate_length
        for stock_index, free_length in enumerate(remaining, start=1):
            if outstanding <= 0:
                break
            used = min(outstanding, free_length)
            if used <= 0:
                continue
            remaining[stock_index - 1] -= used
            outstanding -= used
            allocations.append(MaterialAllocation(
                demand_id=demand.demand_id, purchase_index=stock_index,
                object_id=demand.object_id,
                material_requirement_id=demand.material_requirement_id, part_id=demand.part_id,
                length_mm=used,
            ))
        while outstanding > 0:
            used = min(outstanding, stock_length)
            remaining.append(stock_length - used)
            outstanding -= used
            allocations.append(MaterialAllocation(
                demand_id=demand.demand_id, purchase_index=len(remaining),
                object_id=demand.object_id,
                material_requirement_id=demand.material_requirement_id, part_id=demand.part_id,
                length_mm=used,
            ))
    price = _positive(candidate.price_per_purchase_unit, "candidate.price_per_purchase_unit")
    quantity = Decimal(len(remaining))
    return _CandidatePlan(line=MaterialPurchaseLine(
        selection_key=candidate.selection_key,
        candidate_id=candidate.candidate_id,
        purchase_kind="linear_stock",
        purchase_quantity=quantity,
        price_per_purchase_unit=price,
        total_cost=price * quantity,
        currency=candidate.currency,
        allocations=tuple(allocations),
    ))


def _place_linear_cut(*, demands: Sequence[MaterialDemand], candidate: MaterialSupplyCandidate) -> _CandidatePlan:
    total_length = Decimal("0")
    allocations: list[MaterialAllocation] = []
    for demand in demands:
        length = _demand_linear_length(demand)
        if length is None:
            length = _positive(demand.length_mm, "demand.length_mm") * _demand_quantity(demand, whole=True)
        total_length += length
        allocations.append(MaterialAllocation(demand_id=demand.demand_id, purchase_index=1,
            object_id=demand.object_id, material_requirement_id=demand.material_requirement_id, part_id=demand.part_id, length_mm=length))
    quantity = total_length / Decimal("1000")
    price = _positive(candidate.price_per_purchase_unit, "candidate.price_per_purchase_unit")
    return _CandidatePlan(line=MaterialPurchaseLine(selection_key=candidate.selection_key,
        candidate_id=candidate.candidate_id, purchase_kind="linear_cut", purchase_quantity=quantity,
        price_per_purchase_unit=price, total_cost=price * quantity, currency=candidate.currency,
        allocations=tuple(allocations)))


def _place_volume_direct(*, demands: Sequence[MaterialDemand], candidate: MaterialSupplyCandidate) -> _CandidatePlan:
    allocations, total = [], Decimal("0")
    for demand in demands:
        volume = _demand_volume(demand)
        if volume is None:
            return _CandidatePlan(line=None, reason_code="demand_volume_required")
        total += volume
        allocations.append(MaterialAllocation(demand_id=demand.demand_id, purchase_index=1,
            object_id=demand.object_id, material_requirement_id=demand.material_requirement_id, part_id=demand.part_id, volume_mm3=volume))
    quantity = total / Decimal("1000000000")
    price = _positive(candidate.price_per_purchase_unit, "candidate.price_per_purchase_unit")
    return _CandidatePlan(line=MaterialPurchaseLine(selection_key=candidate.selection_key,
        candidate_id=candidate.candidate_id, purchase_kind="volume_direct", purchase_quantity=quantity,
        price_per_purchase_unit=price, total_cost=price * quantity, currency=candidate.currency,
        allocations=tuple(allocations)))


def _plan_piece_or_direct(
    *, demands: Sequence[MaterialDemand], candidate: MaterialSupplyCandidate
) -> _CandidatePlan:
    total = sum((_demand_quantity(demand) for demand in demands), Decimal("0"))
    package_quantity = _positive(candidate.package_quantity, "candidate.package_quantity")
    if candidate.purchase_kind == "piece":
        purchase_quantity = _ceil(total / package_quantity)
    else:
        purchase_quantity = total / package_quantity
    price = _positive(candidate.price_per_purchase_unit, "candidate.price_per_purchase_unit")
    allocations = tuple(
        MaterialAllocation(
            demand_id=demand.demand_id,
            purchase_index=1,
            object_id=demand.object_id,
            material_requirement_id=demand.material_requirement_id, part_id=demand.part_id,
            quantity=_demand_quantity(demand),
        )
        for demand in demands
    )
    return _CandidatePlan(line=MaterialPurchaseLine(
        selection_key=candidate.selection_key,
        candidate_id=candidate.candidate_id,
        purchase_kind=candidate.purchase_kind,
        purchase_quantity=purchase_quantity,
        price_per_purchase_unit=price,
        total_cost=price * purchase_quantity,
        currency=candidate.currency,
        allocations=allocations,
    ))


def _plan_candidate(
    *, demands: Sequence[MaterialDemand], candidate: MaterialSupplyCandidate
) -> _CandidatePlan:
    _validate_candidate(candidate)
    if candidate.purchase_kind == "sheet":
        return _place_sheet_parts(demands=demands, candidate=candidate)
    if candidate.purchase_kind == "area_direct":
        return _plan_area_direct(demands=demands, candidate=candidate)
    if candidate.purchase_kind == "linear_stock":
        return _place_linear_stock(demands=demands, candidate=candidate)
    if candidate.purchase_kind == "linear_cut":
        return _place_linear_cut(demands=demands, candidate=candidate)
    if candidate.purchase_kind == "volume_direct":
        return _place_volume_direct(demands=demands, candidate=candidate)
    return _plan_piece_or_direct(demands=demands, candidate=candidate)


def plan_material_purchases(
    *, demands: Sequence[MaterialDemand], candidates: Sequence[MaterialSupplyCandidate]
) -> MaterialPlan:
    """Build a deterministic, estimate-wide purchase plan.

    The caller supplies only candidates already cleared by Material Resolver.
    A candidate must cover every demand in its ``selection_key`` group.  The
    winner is the lowest complete purchasable basket cost, then candidate id,
    so an inexpensive unit price cannot win if it requires more sheets or
    stock bars.
    """
    demands_by_key: dict[str, list[MaterialDemand]] = {}
    seen_demands: set[tuple[str, str]] = set()
    for demand in demands:
        if not demand.demand_id or not demand.object_id or not demand.material_family or not demand.selection_key:
            raise MaterialEngineError("demand id, object id, family and selection key are required")
        if not demand.compatible_candidate_ids:
            raise MaterialEngineError("demand must have compatible candidate ids")
        identity = demand.object_id, demand.demand_id
        if identity in seen_demands:
            raise MaterialEngineError("physical demand ids must be unique within an object")
        seen_demands.add(identity)
        demands_by_key.setdefault(demand.selection_key, []).append(demand)
    candidate_by_id = {candidate.candidate_id: candidate for candidate in candidates}
    if len(candidate_by_id) != len(candidates):
        raise MaterialEngineError("candidate ids must be unique")

    lines: list[MaterialPurchaseLine] = []
    unresolved: list[str] = []
    reasons: set[str] = set()
    for selection_key in sorted(demands_by_key):
        group = tuple(demands_by_key[selection_key])
        common_ids = set(group[0].compatible_candidate_ids)
        for demand in group[1:]:
            common_ids.intersection_update(demand.compatible_candidate_ids)
        possible: list[MaterialPurchaseLine] = []
        group_reasons: set[str] = set()
        for candidate_id in sorted(common_ids):
            candidate = candidate_by_id.get(candidate_id)
            if candidate is None or candidate.selection_key != selection_key:
                continue
            try:
                plan = _plan_candidate(demands=group, candidate=candidate)
            except MaterialEngineError as exc:
                # A C/I candidate may be physically unusable for an incomplete
                # source fact. Keep evaluating the mandatory A candidate in
                # the same group instead of aborting the whole estimate.
                group_reasons.add(str(exc))
                continue
            if plan.line is not None:
                possible.append(plan.line)
            elif plan.reason_code:
                group_reasons.add(plan.reason_code)
        if not possible:
            unresolved.extend(demand.demand_id for demand in group)
            reasons.update(group_reasons or {"no_complete_purchase_candidate"})
            continue
        # The accepted commercial rule is company-first, then Israel, then a
        # priced Assumption Fallback. Price is compared only inside the first
        # authority lane that can supply the complete group.
        company_possible = [
            line for line in possible
            if candidate_by_id[line.candidate_id].authority == "company"
        ]
        israel_possible = [
            line for line in possible
            if candidate_by_id[line.candidate_id].authority == "israel_reference"
        ]
        assumption_possible = [
            line for line in possible
            if candidate_by_id[line.candidate_id].authority == "assumption"
        ]
        eligible = company_possible or israel_possible or assumption_possible
        currencies = {line.currency for line in eligible}
        if len(currencies) > 1:
            unresolved.extend(demand.demand_id for demand in group)
            reasons.add("candidate_currency_conflict")
            continue
        lines.append(min(eligible, key=lambda line: (line.total_cost, line.candidate_id)))

    return MaterialPlan(
        status="planned" if not unresolved else "needs_review",
        lines=tuple(lines),
        unresolved_demand_ids=tuple(sorted(unresolved)),
        reason_codes=tuple(sorted(reasons)),
    )
