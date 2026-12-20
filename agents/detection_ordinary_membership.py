"""Run the verified ordinary Haiku membership recovery inside a single RFQ."""

from agents.detection_version import DETECTION_1117
from base64 import b64decode, standard_b64encode
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from decimal import Decimal
import hashlib
from itertools import combinations
import json
import re
import time
from threading import Lock

from agents import anthropic_adapter as adapter
from agents import detection_membership_coverage as coverage
from agents.detection_local_context import local_lines
from agents.detection_dimension_anchors import dimension_anchors
from agents.schemas.detection_registry_schema import requires_technical_attachment
from agents.detection_page_images import render_detection_pdf_view_crops
from agents.detection_view_text import ANNOTATION_MEMBERSHIP_INSTRUCTION
from agents.prompt_loader import load_detection_v5_review_prompt
from config import CLAUDE_HAIKU_MODEL
from use_cases.cycle_facts.references import resolve_reference


BATCH_SIZE = 3
ROLE_RULE = (
    "First decide whether the target is a fabricated item depiction, building context, or annotations alone. "
    "A whole floor, multiple rooms or suites, circulation with doors, architectural walls and room tags are building "
    "context and must return document_context even with construction dimensions, section marks or furniture outlines. "
    "A cluster or strip of dimensions, numbers, or labels without drawn fabricated parts also returns document_context. "
    "A real cabinet plan, small technical section, or detail showing physical parts can be object evidence even "
    "when small or dimensioned. A dimensioned top view centered on a particular fabricated unit remains "
    "object evidence when room walls or doors also appear. For a room-scale plan with identifiable product "
    "footprints keep its plan representation so Membership can attach local product evidence. A crop's boundary by itself cannot create a new depiction. "
    "Keep each visual_witness to one sentence of at most 150 characters.\n\n"
)
PRIMARY_RULE = """Compare every queued pair using identifiers, topology,
geometry, dimensions and construction. Check supported cross-page relations.
For matching_topology, unique_geometry and direct_shared_structure use
strength standard. A distinctive visual fact can be corroborated by
independent runtime measurements. For source_fact_ids copy only issued technical view IDs,
their registry_view:<ID> references or localized fact IDs in the inventory. S rectangles,
X/Q pairs, item numbers, context-only readings and dimension values cannot be cited as proof IDs.
Record the strongest facts you can see.

Return one presentation_render_decisions row for each attachment-only View.
Use attach with matching_topology or unique_geometry and a visible shared
configuration. Use no_match when the configuration is absent and unresolved
when the images prevent comparison. For either, provide a blank technical
View ID and evidence_type none. Keep these Views out of technical hypotheses.
"""
PAIR_RULE = (
    "Review every fabrication sheet in order. The fixed Views and all required pairs are in the inventory. "
    "For each pair compare identifiers, topology, geometry, dimensions and construction. "
    "Record same-page object identity in same_page_witnesses, using one row per positively supported pair. "
    "Use exactly the two Q endpoints in view_ids. Describe the same distinctive arrangement of components in topology, "
    "and the same distinctive measured outline, return, openings or spans in geometry. Each must be visible in both Views. "
    "Use an empty string for any unavailable witness. At least one concrete witness is required to emit a pair. "
    "Choose the strongest witnesses and keep checking every page after the first match. "
    "Independent products may share a sheet, dimensions or material. Preserve them separately. "
    "Cite only bare source tokens before the equals sign or exact registry_view:<ID> tokens. "
    "Q labels enumerate comparisons and never serve as evidence. Keep all View IDs, roles and boxes fixed. "
    "Review only same-page evidence. Leave cross_page_hypotheses and presentation_render_decisions empty. "
    "Compare features across elevations, plans and sections with allowance for the difference in viewpoint. "
    "Find visually corresponding components even when the two crops show different overall silhouettes."
)
if DETECTION_1117:
    LOCAL_RULE = """Resolve only the listed pairs, using the page as context and each supplied crop as a fixed view.
Check each candidate against every member and the assembled construction together.
Use the complete assembly to interpret each view. A different projection or a missing feature alone cannot contradict ownership. Existing groups are comparison context. Only answer the requested pairs.
Answer each P slot only for its printed pair. Use same, different, reference or unresolved.
Set both_visible true only when the two endpoint crops themselves show your evidence.
For same, describe corresponding distinctive topology or geometry in both crops.
If support is unclear, use unresolved. Do not copy identifiers into the observations.
For a reference explain the callout. Different requires a specific contradiction; unresolved means evidence is insufficient.
Dimensions on different physical axes can differ. A shared plan can reference multiple items.
Keep independent products separate. Never infer ownership from a shared page or a single number."""
else:
    LOCAL_RULE = """Resolve only the listed pairs, using the page as context and each supplied crop as a fixed view.
Check each candidate against every member and the assembled construction together.
Existing groups are comparison context. Only answer the requested pairs.
Answer each P slot only for its printed pair. Use same, different, reference or unresolved.
Set both_visible true only when the two endpoint crops themselves show your evidence.
For same, describe corresponding distinctive topology or geometry in both crops.
If support is unclear, use unresolved. Do not copy identifiers into the observations.
For a reference explain the callout. Different requires a specific contradiction; unresolved means evidence is insufficient.
Dimensions on different physical axes can differ. A shared plan can reference multiple items.
Keep independent products separate. Never infer ownership from a shared page or a single number."""
ABSENT_PROOF = re.compile(
    r"\b(?:no|without)\s+(?:visible\s+)?(?:matching|shared|common|corresponding)\b"
    r"|\b(?:no|insufficient)\s+(?:positive\s+)?evidence\b"
    r"|\b(?:cannot|can't|does not|do not)\s+(?:visually\s+)?(?:establish|confirm|prove|verify)\b",
    re.IGNORECASE,
)
VIEW_IMAGE_LABEL = re.compile(r"^Object View (.+), PDF page (\d+)$")
IMAGE_PAGE = re.compile(r"PDF page (\d+)\b")
VIEW_ROW = re.compile(r"^([^|]+)\|P(\d+)\|K=([^|]+)\|")
CONTEXT_ROW = re.compile(r"^P(\d+)\|")
QUEUE_ROW = re.compile(r"^Q\d+\|A=([^|]+)\|B=([^|]+)$")
DISPLAY_SOURCE = re.compile(r'\[(SF\d+)\] ("(?:[^"\\]|\\.)*")')
CALLBACK_KEYS = {"max_stream_seconds", "on_stream_phase", "cancel_requested"}


def request_hash(request):
    stable = {key: value for key, value in request.items() if key not in CALLBACK_KEYS}
    return hashlib.sha256(json.dumps(stable, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def is_technical_request(request):
    schema = request.get("output_config", {}).get("format", {}).get("schema", {})
    fields = schema.get("properties", {})
    return set(fields) in ({"object_hypotheses"}, {"object_hypotheses", *coverage.FIELDS}) or (
        set(fields) == {"object_hypotheses", "conflict_pair_decisions"}
        and "evidence" not in fields["conflict_pair_decisions"]["items"]["properties"]
    )


def kind_of(request):
    props = request.get("output_config", {}).get("format", {}).get("schema", {}).get("properties", {})
    if "object_hypotheses" in props:
        return "membership"
    if "decisions" in props and "independent visual conflict resolver" in str(request.get("system")):
        return "role"
    return "discovery"


def ordered_inventory(request):
    prepared = deepcopy(request)
    blocks = prepared["messages"][0]["content"]
    image_pairs = list(zip(blocks[:-1:2], blocks[1:-1:2], strict=True))
    image_pairs.sort(key=lambda pair: int(IMAGE_PAGE.search(pair[0]["text"])[1]))
    inventory = DISPLAY_SOURCE.sub(r"\1=\2", blocks[-1]["text"])
    prepared["messages"][0]["content"] = [
        block for pair in image_pairs for block in pair
    ] + [{"type": "text", "text": inventory}]
    return prepared


def primary_request(request, *, views=None, conflict_matrix=None):
    """Combined review for conflicts or renders with no local technical owner."""
    prepared = ordered_inventory(request)
    prompt = load_detection_v5_review_prompt() + "\n\n" + PRIMARY_RULE
    local_renders = same_sheet_render_ids(prepared, views=views)
    if local_renders:
        prompt += (
            "\n\nSame-sheet render ownership is handled in its own visual comparison. "
            "Omit these render IDs from presentation_render_decisions and technical hypotheses: "
            + ", ".join(sorted(local_renders))
            + ". Apply the render rule above only to the remaining render IDs."
        )
    schema = prepared["output_config"]["format"]["schema"]
    if "source_links" in schema["properties"]:
        from agents.detection_shared_sources import LINK_INSTRUCTION
        prompt += "\n" + LINK_INSTRUCTION
    if "annotation_assignments" in schema["properties"]:
        prompt += "\n\n" + ANNOTATION_MEMBERSHIP_INSTRUCTION
    if "conflict_pair_decisions" in schema["properties"]:
        marker = "V7.14 TARGETED CONFLICT-ADMISSION MEMBERSHIP MATRIX:"
        if not conflict_matrix:
            raise ValueError("Conflict decision schema is missing its required matrix.")
        prompt += "\n\n" + marker + "\n" + conflict_matrix.rstrip()
    prepared["system"] = [{"type": "text", "text": prompt}]
    return prepared


def inventory_of(request):
    blocks = request["messages"][0]["content"]
    views = {
        match[1]: (int(match[2]), match[3])
        for line in blocks[-1]["text"].splitlines() if (match := VIEW_ROW.match(line))
    }
    queue = {
        frozenset(match.groups())
        for line in blocks[-1]["text"].splitlines() if (match := QUEUE_ROW.fullmatch(line))
    }
    return views, queue


FOCUSED_LIMIT = 6


def local_admission_questions(questions, usage, views, canonical, components):
    """A recovered pair is already examined in the primary same-sheet queue.
    Route only unjoined endpoints to the existing local reader, exactly once.
    """
    audit = usage.get("v7_14_conflict_membership", {})
    if audit.get("route") != "focused":
        return
    owners = {v: i for i, group in enumerate(components) for v in group}
    labels = usage.get("membership_view_labels", {})
    for row in audit["required_pairs"]:
        a, b = sorted(labels.get(row[k], row[k]) for k in ("group_id_a", "group_id_b"))
        if a == b or a not in views or b not in views or views[a][0] != views[b][0]:
            continue
        ids = (canonical.get(a), canonical.get(b))
        if all(x in owners for x in ids) and owners[ids[0]] != owners[ids[1]]:
            questions.setdefault(views[a][0], {}).setdefault((a, b), "Two recovered technical views")


def pair_slots(questions):
    if not 1 <= len(questions) <= FOCUSED_LIMIT:
        raise ValueError("Focused review requires a bounded nonempty pair set")
    slots = {f"P{i}": pair for i, pair in enumerate(questions, 1)}
    fields = {"verdict": {"type": "string", "enum": ["same", "different", "reference", "unresolved"]},
              "both_visible": {"type": "boolean"}, "topology": {"type": "string"}, "geometry": {"type": "string"}}
    answer = {"type": "object", "additionalProperties": False, "required": list(fields), "properties": fields}
    return slots, {"type": "object", "additionalProperties": False,
                   "required": list(slots), "properties": dict.fromkeys(slots, answer)}


def pair_answers(data, slots, issued, visible, decisions):
    """Bind the two issued crop references in code only for witnessed observations."""
    positive = []
    for key, pair in slots.items():
        row = data.get(key) if isinstance(data, dict) else None
        if row is None:
            continue
        receipt = decisions[pair]
        if (not isinstance(row, dict) or set(row) != {"verdict", "both_visible", "geometry", "topology"}
                or row["verdict"] not in ("same", "different", "reference", "unresolved")
                or not all(isinstance(row[k], str) for k in ("geometry", "topology"))
                or type(row["both_visible"]) is not bool):
            receipt.update(status="invalid_slot", verdict="unresolved")
            continue
        witness = row["topology"].strip() or row["geometry"].strip()
        refs = ["registry_view:" + v for v in pair]
        if row["verdict"] != "unresolved" and (
            not row["both_visible"] or not witness or not set(pair) <= visible or not set(refs) <= issued
            or (row["verdict"] == "same" and ABSENT_PROOF.search(witness))
        ):
            receipt.update(status="incomplete", verdict="unresolved")
            continue
        receipt.update(status="answered", verdict=row["verdict"], witness=witness, slot=key)
        if row["verdict"] == "same":
            positive.append(dict(view_ids=list(pair), source_fact_ids=refs,
                                 topology=row["topology"], geometry=row["geometry"]))
    return positive


def focused_page_questions(usage, views, canonical, queue, components):
    """Select unresolved, evidenced questions over the frozen same-sheet queue."""
    owners = {view: index for index, group in enumerate(components) for view in group}
    dimensions = {tuple(sorted(edge_endpoints(row))): row for row in usage["dimension_graph_audit"]["dimension_similarity_candidates"]}
    marks = (usage.get("cross_sheet_review") or {}).get("printed_item_marks", {})
    blocked = {tuple(sorted(edge_endpoints(row))) for row in (usage.get("v7_14_conflict_membership") or {}).get("decisions", [])
               if row["disposition"] == "different_objects"}
    from itertools import combinations
    from agents.detection_projections import supported_triangle
    projection_pairs = {tuple(sorted((canonical[a], canonical[b])))
                        for hint in usage.get("projection_review", {}).get("comparisons", [])
                        if supported_triangle(hint) and set(hint["views"]) <= canonical.keys()
                        for a,b in combinations(hint["views"], 2)}
    # A contradictory witness can flag an existing, independently supported
    # question. It cannot nominate a new question, reverse a veto or prove a link.
    disputed = {frozenset(canonical.get(v, v) for v in issue["endpoints"])
                for issue in usage.get("scoped_reference_issues", ())
                if issue.get("reason") == "third_witness_is_endpoint"}
    if not DETECTION_1117:
        page_counts = Counter(p for v, (p, kind) in views.items()
                              if canonical.get(v) in owners and not requires_technical_attachment(kind))
    questions = defaultdict(dict)
    for left, right in sorted(sorted(pair) for pair in queue):
        a, b = canonical.get(left), canonical.get(right)
        if a not in owners or b not in owners or owners[a] == owners[b]:
            continue
        endpoints = tuple(sorted((a, b)))
        if endpoints in blocked:
            continue
        page, kind = views[left]
        other_page, other_kind = views[right]
        if DETECTION_1117:
            if page != other_page or "presentation_render" in (kind, other_kind):
                continue
        else:
            if page != other_page or any(map(requires_technical_attachment, (kind, other_kind))):
                continue
        row = dimensions.get(endpoints, {})
        if DETECTION_1117:
            if endpoints in projection_pairs:
                reason = "Complementary projections with two authored callouts"
            elif row.get("dimension_similarity_score", 0) >= 25:
                reason = "Corresponding measured spans"
            elif row.get("pixel_outline", {}).get("match") or row.get("pixel_horizontal_span", {}).get("match"):
                reason = "Corresponding drawn outline"
            elif len(marks.get(page, marks.get(str(page), []))) == 1 and kind != other_kind:
                reason = "Single printed product mark and complementary projections"
            else:
                continue
        else:
            if endpoints in projection_pairs:
                reason = "Complementary projections with two authored callouts"
            elif row.get("dimension_similarity_score", 0) >= 25:
                reason = "Corresponding measured spans"
            elif row.get("pixel_outline", {}).get("match") or row.get("pixel_horizontal_span", {}).get("match"):
                reason = "Corresponding drawn outline"
            elif len(marks.get(page, marks.get(str(page), []))) == 1 and page_counts[page] == 2:
                reason = "Single printed product mark and two object views"
            elif len(marks.get(page, marks.get(str(page), []))) == 1 and kind != other_kind:
                reason = "Single printed product mark and complementary projections"
            else:
                continue
        if frozenset(endpoints) in disputed:
            reason += ". Compare the two views directly. No independent third view was established."
        questions[page][(left, right)] = reason
    return questions


def same_sheet_render_ids(request, *, views=None):
    if views is None:
        views, _ = inventory_of(request)
    crop_ids = {
        match[1] for block in request["messages"][0]["content"][:-1:2]
        if (match := VIEW_IMAGE_LABEL.fullmatch(block["text"]))
    }
    technical_pages = {
        page for view_id, (page, role) in views.items()
        if view_id in crop_ids and role != "presentation_render"
    }
    return {
        view_id for view_id, (page, role) in views.items()
        if view_id in crop_ids and role == "presentation_render" and page in technical_pages
    }


def batch_request(request, pages, views):
    prepared = deepcopy(request)
    blocks = prepared["messages"][0]["content"]
    lines = []
    if DETECTION_1117:
        for line in blocks[-1]["text"].splitlines():
            if (view := VIEW_ROW.match(line)) and int(view[2]) not in pages:
                continue
            if (context := CONTEXT_ROW.match(line)) and int(context[1]) not in pages:
                continue
            if (pair := QUEUE_ROW.fullmatch(line)) and not all(g in views and views[g][0] in pages for g in pair.groups()):
                continue
            lines.append(line)
    else:
        for line in local_lines(blocks[-1]["text"], pages, views):
            if (view := VIEW_ROW.match(line)) and int(view[2]) not in pages:
                continue
            if (context := CONTEXT_ROW.match(line)) and int(context[1]) not in pages:
                continue
            if (pair := QUEUE_ROW.fullmatch(line)) and not all(g in views and views[g][0] in pages for g in pair.groups()):
                continue
            lines.append(line)
    images = [
        block
        for label, image in zip(blocks[:-1:2], blocks[1:-1:2], strict=True)
        if int(IMAGE_PAGE.search(label["text"])[1]) in pages
        for block in (label, image)
    ]
    prepared["messages"][0]["content"] = [*images, {"type": "text", "text": "\n".join(lines)}]
    prepared["system"] = [{"type": "text", "text": PAIR_RULE}]
    schema = prepared["output_config"]["format"]["schema"]
    original = schema["properties"]
    hypothesis = original["object_hypotheses"]["items"]["properties"]
    view_ids = deepcopy(hypothesis["group_ids"])
    source_ids = deepcopy(hypothesis["evidence"]["items"]["properties"]["source_fact_ids"])
    if not view_ids["items"].get("enum") or not source_ids["items"].get("enum"):
        raise ValueError("Membership batch requires the parent's issued reference inventories")
    fields = {"view_ids": view_ids, "topology": {"type": "string"},
              "geometry": {"type": "string"}, "source_fact_ids": source_ids}
    schema["properties"] = {
        "same_page_witnesses": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "properties": fields, "required": list(fields),
        }},
        "cross_page_hypotheses": original["object_hypotheses"],
    }
    if "presentation_render_decisions" in original:
        schema["properties"]["presentation_render_decisions"] = original["presentation_render_decisions"]
    schema["required"] = list(schema["properties"])
    prepared["membership_stage"] = "focused"
    for key in CALLBACK_KEYS:
        prepared.pop(key, None)
    return prepared


def candidate_hypotheses(payload, pages, views, queue):
    hypotheses = []
    for row in payload["same_page_witnesses"]:
        pair = [group if group in views else group.removeprefix("registry_view:")
                for group in row["view_ids"]]
        if len(pair) != 2 or frozenset(pair) not in queue:
            continue
        if any(views[group][0] not in pages or views[group][1] == "presentation_render" for group in pair):
            continue
        if views[pair[0]][0] != views[pair[1]][0]:
            continue
        evidence = [
            {"evidence_type": kind, "strength": "standard", "observation": row[key],
             "source_fact_ids": row["source_fact_ids"]}
            for key, kind in (("topology", "matching_topology"), ("geometry", "unique_geometry"))
            if row[key].strip() and not ABSENT_PROOF.search(row[key])
        ]
        if evidence:
            hypotheses.append({
                "group_ids": pair, "hypothesis_reason": " ".join(row["observation"] for row in evidence),
                "evidence": evidence,
            })
    return hypotheses


def normalize_local_membership_hypotheses(hypotheses, marked, aliases):
    """Resolve request labels before checking proof from both endpoint views."""
    grounded = []
    for hypothesis in hypotheses:
        if not marked.intersection(hypothesis["group_ids"]):
            continue
        restored = adapter.restore_detection_membership_view_ids(hypothesis, aliases)
        required_sources = {f"registry_view:{group}" for group in restored["group_ids"]}
        for row in restored["evidence"]:
            row["source_fact_ids"] = [resolve_reference(ref, required_sources) or ref
                                      for ref in row["source_fact_ids"]]
        if required_sources <= set(restored["evidence"][0]["source_fact_ids"]):
            grounded.append(restored)
    return grounded


def improve_local_crops(request, pdf_bytes, ocr, usage, page_number):
    """Render the same fixed crop boxes at a higher local review resolution."""
    frame = next((page.get("dimensions") for page in ocr["pages"] if page["page_number"] == page_number), None)
    if not frame:
        return  # Use the original review crops for a page without OCR dimensions.
    audit_by_id = {
        row["group_id"]: row["source_bbox"] for row in usage["v5_9_review_crop_audit"]
        if row.get("page_number") == page_number and row.get("source_bbox")
    }
    blocks = request["messages"][0]["content"]
    audit_by_id.update({
        label: audit_by_id[raw_id]
        for raw_id, label in usage.get("membership_view_labels", {}).items()
        if raw_id in audit_by_id
    })
    images_by_id = {
        match[1]: image
        for label, image in zip(blocks[:-1:2], blocks[1:-1:2], strict=True)
        if (match := VIEW_IMAGE_LABEL.fullmatch(label["text"])) and match[1] in audit_by_id
    }
    crops = render_detection_pdf_view_crops(
        pdf_bytes, page_number, frame, {group_id: audit_by_id[group_id] for group_id in images_by_id},
    )
    for group_id, jpeg in crops.items():
        images_by_id[group_id]["source"]["data"] = standard_b64encode(jpeg).decode("ascii")


ITEM_REVIEW_BUDGETS = (4096, 8192)


def read_item_views(request, images, handoff, pages, schema, record_call):
    """Only retry an incomplete generation. Never parse partial evidence."""
    from anthropic import APIError
    from agents.detection_item_review import RULE, decode_owner_answer
    from observability.runtime import MembershipRequestRejected

    for attempt, budget in enumerate(ITEM_REVIEW_BUDGETS, start=1):
        try:
            response, diagnostics = adapter.create_claude_message_streamed(
                adapter.get_anthropic_client(), model=request["model"], max_tokens=budget, temperature=0,
                membership_stage="printed_item_review",
                system=[{"type":"text","text":RULE}],
                messages=[{"role":"user","content":[*images, {"type":"text","text":handoff}]}],
                output_config={"format":{"type":"json_schema","schema":schema}},
                **{k:request[k] for k in ("max_stream_seconds","cancel_requested") if k in request},
            )
        except MembershipRequestRejected as exc:
            # Do not resubmit an unchanged rejected schema or discard prior groups.
            return [], {"status": "request_rejected", "attempts": attempt,
                        "membership_request": exc.receipt}
        except APIError as exc:
            raise RuntimeError(type(exc).__name__) from exc
        summary = adapter.summarize_detection_provider_call(
            response=response, diagnostics=diagnostics, requested_model=request["model"],
            prompt_characters=len(RULE), context_characters=len(handoff), image_count=len(images)//2,
            image_bytes=sum(len(b["source"]["data"])*3//4 for b in images if b["type"]=="image"),
        )
        status = response.stop_reason
        record_call({"stage": "printed_item_review", "pages": pages, "message_id": response.id,
                     "attempt": attempt, "max_tokens": budget, "stop_reason": status, **summary})
        if status == "end_turn":
            rows, receipt = decode_owner_answer(adapter.extract_text_from_claude_response(response), schema)
            return rows, {**receipt, "attempts": attempt}
        if status != "max_tokens":
            break
    return [], {"status": status, "attempts": attempt}


def audit(result):
    return result[2]["raw_usage"]


def partition(usage):
    labels = {v["visual_group_id"]: v["page_view_ref"] for v in usage["view_evidence_packages"]}
    return sorted(sorted(labels[g] for g in group["visual_group_ids"])
                  for group in usage["proof_graph_components"])


def dimensional_review_context(usage, canonical_ids, views, queue, page, marked):
    """Supply same-run OCR corroboration without proposing identity."""
    raw_ids = {canonical: raw for raw, canonical in canonical_ids.items() if raw in views}
    ranked = defaultdict(list)
    for row in usage["dimension_graph_audit"]["dimension_similarity_candidates"]:
        if row["page_a"] != page or row["page_b"] != page:
            continue
        left, right = (raw_ids.get(canonical) for canonical in edge_endpoints(row))
        pair = frozenset((left, right))
        if pair not in queue or not pair.intersection(marked):
            continue
        features = sorted(row["features"], key=lambda feature: -feature["points"])
        if not features:
            continue
        if DETECTION_1117:
            spans = ", ".join(
                feature["left_mm"] if feature["left_mm"] == feature["right_mm"]
                else f"{feature['left_mm']} vs {feature['right_mm']}"
                for feature in features[:4]
            )
        else:
            spans = ", ".join(
                feature["left_mm"] if feature["left_mm"] == feature["right_mm"]
                else f"{feature['left_mm']} vs {feature['right_mm']}"
                for feature in features
            )
        item = (float(row["dimension_similarity_score"]), left, right, spans)
        for view_id in pair.intersection(marked):
            ranked[view_id].append(item)
    selected = {item for candidates in ranked.values() for item in sorted(candidates, reverse=True)[:2]}
    return "\n".join(f"{left} and {right}: {spans} mm" for _, left, right, spans in sorted(selected, reverse=True))


def edge_endpoints(edge):
    return edge["group_id_a"], edge["group_id_b"]


def unambiguous_recovery_edges(edges, components, *, allow_complete_clique=False, projection_sets=()):
    """Accept a shared anchor or an explicitly corroborated complete component."""
    roots = {member: members[0] for members in components for member in members}
    protected = {members[0] for members in components if len(members) > 1}
    projected = []
    originals = []
    for edge in edges:
        a, b = edge_endpoints(edge)
        left, right = roots[a], roots[b]
        if left == right:
            continue
        projected.append({"group_id_a": left, "group_id_b": right, "relationship": "same_object_view"})
        originals.append(edge)
    clusters = adapter.derive_detection_proof_components(
        projected, visual_group_ids={v for edge in projected for v in edge_endpoints(edge)},
    )
    accepted = []
    for cluster in clusters:
        members = set(cluster)
        rows = [(original, set(edge_endpoints(edge))) for original, edge in zip(originals, projected, strict=True)
                if set(edge_endpoints(edge)) <= members]
        if not rows or len(members & protected) > 1:
            continue
        shares_anchor = bool(set.intersection(*(endpoints for _, endpoints in rows)))
        approved_set = not members & protected and frozenset(members) in projection_sets
        complete = ((allow_complete_clique or approved_set)
                    and len({frozenset(endpoints) for _, endpoints in rows}) == len(members) * (len(members) - 1) // 2)
        if shares_anchor or complete:
            accepted.extend(original for original, _ in rows)
    return accepted


def dimension_recovery_edges(usage, eligible_ids, components):
    """Keep established rare proofs independent of weaker common-extent candidates."""
    proofs = dimension_anchors(usage, eligible_ids)
    rare = unambiguous_recovery_edges(
        [proof for proof in proofs if not proof["requires_common_extent"]], components,
    )
    rare_views = {view for proof in rare for view in edge_endpoints(proof)}
    reserved = {view for component in components if rare_views.intersection(component) for view in component}
    common = unambiguous_recovery_edges(
        [proof for proof in proofs if proof["requires_common_extent"]
         and not reserved.intersection(edge_endpoints(proof))],
        components,
    )
    return rare, common


class RegistryReplayError(RuntimeError):
    """A replay changed the input, existing evidence or a protected group."""


def apply_coverage_reply(payload, answer, ids, scope, candidates, info, *, canonical, views,
                         status, components, apply, errors):
    """Try the whole reply once. Isolate failures locally without another provider call."""
    info["answer"] = deepcopy(answer)
    info["added_edges"] = 0
    info["added_proposals"] = 0
    pending = {canonical[v] for v, state in status.items() if state in {"missing", "uncertain"}}
    pages = {canonical[v]: views[v][0] for v in status}
    groups = answer["object_hypotheses"]
    eligible = []
    for i, group in enumerate(groups):
        reason = coverage.proposal_error(group, ids, scope, candidates)
        if reason:
            info.setdefault("ignored", []).append(dict(index=i, reason=reason))
        else:
            eligible.append(i)

    def attempt(indices, targets):
        nonlocal payload
        try:
            part = dict(answer, object_hypotheses=[groups[i] for i in indices])
            enriched = coverage.supplement(payload, part, targets, scope, candidates)
            if indices:
                info["added_edges"] += apply(enriched, {canonical[v] for v in targets}, pending, pages)
            payload = enriched
            info["added_proposals"] += len(indices)
            return True
        except errors as exc:
            detail = dict(indices=indices, error_type=type(exc).__name__)
            if isinstance(exc, RegistryReplayError):
                detail["reason"] = str(exc)
            info.setdefault("rejections", []).append(detail)
            return False

    if attempt(eligible, ids):
        info["status"] = "answered"
        return payload

    blocks = coverage.independent_proposals([groups[i] for i in eligible], components, canonical)
    failures = []
    if len(blocks) > 1:
        for block in blocks:
            indices = [eligible[i] for i in block]
            targets = ids.intersection(v for i in indices for v in groups[i]["group_ids"])
            if not attempt(indices, targets):
                failures.extend(indices)
    else:
        failures = eligible
    # A failed proposal does not invalidate unrelated standalone decisions.
    other = ids.difference(v for i in eligible for v in groups[i]["group_ids"])
    if other and eligible:
        attempt([], other)
    if failures or not eligible:
        info["error_type"] = info["rejections"][-1]["error_type"]
        info["rejected_indices"] = sorted(failures)
        info["rejected_pages"] = sorted({views[v][0] for i in failures for v in groups[i]["group_ids"]})
        info["status"] = "partial" if info["added_proposals"] else "unavailable"
    else:
        info["status"] = "answered"
    return payload


def focused_exclusions(decisions, canonical):
    different, references = set(), set()
    for row in decisions:
        if row.get("status") != "answered":
            continue
        verdict = row.get("verdict")
        if verdict in {"different", "reference"}:
            pair = tuple(sorted(canonical[v] for v in row["views"]))
            (references if verdict == "reference" else different).add(pair)
    return different | references, different - references


def group_overrides(records, negatives, forbidden, *, different_pairs=frozenset()):
    """A pair verdict only yields inside a jointly inspected, independently grounded group."""
    from itertools import combinations

    overrides = set()
    for record in records:
        if record.get("status") != "end_turn" or not record.get("mark"):
            continue
        # review_split_items already checked the local fact, pixels, designation
        # and existing owners. Exclude rejected members and disconnected islands.
        links = [dict(group_id_a=a, group_id_b=b, relationship="same_object_view")
                 for a, b in record.get("accepted_pairs", [])]
        nodes = {v for link in links for v in edge_endpoints(link)}
        for group in adapter.derive_detection_proof_components(links, visual_group_ids=nodes):
            if len(group) < 3:
                # Only the very same pair can reopen a "different" verdict.
                # No transitive, shared-source or reference-only exception.
                if DETECTION_1117:
                    continue
                else:
                    pair = tuple(sorted(group))
                    if pair not in different_pairs or not any(
                        tuple(sorted(link)) == pair for link in record.get("independent_pairs", ())
                    ):
                        continue
            rows = [record["views"][v] for v in group]
            if (any(r["role"] not in {"depiction", "component"} or not r.get("fact")
                    or not r.get("feature", "").strip() for r in rows)
                    or len({r["fact"] for r in rows}) != len(group)):
                continue
            internal = set(combinations(sorted(group), 2))
            if internal.isdisjoint(forbidden):
                overrides.update(internal & negatives)
    return overrides


def partial_group_questions(hypotheses, usage, views, canonical, questions, deferred):
    """Prioritize a missing member against a cited peer, never credit an ID list as proof."""
    from collections import Counter

    if not deferred:
        return {}
    proposals = []
    for h in hypotheses:
        group = frozenset(h.get("group_ids", ()))
        if (not 3 <= len(group) <= FOCUSED_LIMIT or not group <= views.keys()
                or not group <= canonical.keys() or len({views[v][0] for v in group}) != 1
                or any(views[v][1] == "presentation_render" for v in group)):
            continue
        cited = {ref.removeprefix("registry_view:") for row in h.get("evidence", ())
                 if row.get("observation", "").strip() for ref in row.get("source_fact_ids", ())}
        core = cited & group
        if 2 <= len(core) < len(group):
            proposals.append((group, core))
    if not proposals:
        return {}
    scores = {frozenset(edge_endpoints(row)): row.get("dimension_similarity_score", 0)
              for row in usage["dimension_graph_audit"]["dimension_similarity_candidates"]}
    counts = Counter(v for h in hypotheses for v in set(h.get("group_ids", ())))
    context = {}
    for group, core in proposals:
        if any(counts[v] != 1 for v in group):
            continue
        page = views[min(group)][0]
        for member in sorted(group - core):
            options = []
            for row in deferred:
                pair = tuple(row["views"])
                if (row["page"] == page and member in pair and set(pair) & core
                        and row["reason"] == "no_unique_target"):
                    score = scores.get(frozenset(canonical[v] for v in pair), 0)
                    if score >= 95:
                        options.append((score, pair))
            if not options:
                continue
            best = max(score for score, _ in options)
            winners = [pair for score, pair in options if score == best]
            if len(winners) == 1 and len(questions.get(page, {})) < FOCUSED_LIMIT:
                pair = winners[0]
                questions.setdefault(page, {})[pair] = "Verify the missing projection against the proposed assembly"
                context[pair] = sorted(group)
    deferred[:] = [row for row in deferred if tuple(row["views"]) not in context]
    return context


def compatible_additions(base, additions, negatives, ledger):
    """Apply local exclusions to new links, preserving all previously accepted edges."""
    if not negatives or not additions:
        return additions
    from agents.detection_group_evidence import protect_partition
    trace = []
    kept = protect_partition([*base, *additions], {}, trace, negatives)
    ledger.setdefault("local_exclusions", []).extend(trace)
    accepted = {edge_endpoints(e) for e in kept if e["relationship"] == "same_object_view"}
    return [e for e in additions if edge_endpoints(e) in accepted]


def preserves_components(before, after, blocked):
    """Reject only new conflicts, including indirect joins through another component."""
    old = {v:i for i,g in enumerate(before) for v in g}
    new = {v:i for i,g in enumerate(after) for v in g}
    return (old.keys() == new.keys()
            and all(len({new[v] for v in group}) == 1 for group in before)
            and not any(a in new and b in new and old[a] != old[b] and new[a] == new[b] for a,b in blocked))


def run_ordinary_haiku_membership(run_registry, *, file_bytes, ocr_package, stage_callback):
    """Use current-run replies for deterministic recompilation only."""
    timings = {"recompilations": [], "crop_seconds": 0.0}
    records = defaultdict(list)
    token_counts = defaultdict(list)
    memberships = []
    structured = {}
    def capture_inventory(views, queue, matrix):
        structured.update(views=views, queue=queue, matrix=matrix)
    canonical_ids = {}
    lock = Lock()
    calls = []
    failures = []

    def capture_ids(visual_map):
        raw_ids = [group["group_id"] for group in visual_map["visual_groups"]]
        normalized = adapter.normalize_detection_visual_map_group_ids(visual_map)
        canonical_ids.update(zip(raw_ids, (g["group_id"] for g in normalized["visual_groups"]), strict=True))
        return normalized

    def observe(client, **request):
        stage = kind_of(request)
        prepared = request
        if adapter._claude_runtime_model(request.get("model")) == CLAUDE_HAIKU_MODEL:
            if stage == "role":
                prepared = deepcopy(request)
                for block in prepared["system"]:
                    block["text"] = block["text"].replace(
                        "For each supplied target crop, decide only",
                        ROLE_RULE + "For each supplied target crop, decide only", 1,
                    )
            if stage == "membership" and not is_technical_request(request):
                prepared = primary_request(request, views=structured["views"], conflict_matrix=structured["matrix"])
        try:
            response, diagnostics = adapter.create_claude_message_streamed(client, **prepared)
        except (RuntimeError, OSError, adapter.anthropic.APIError) as exc:
            # A failed optional reading must remain unavailable during recompilation.
            if request.get("membership_stage") == "ocr_dispute":
                with lock:
                    records[request_hash(request)].append((None, exc))
            raise
        if stage == "membership" and response.stop_reason == "end_turn":
            local_renders = same_sheet_render_ids(prepared, views=structured["views"])
            if local_renders:
                text = next((block for block in response.content if block.type == "text"), None)
                try:
                    payload = json.loads(text.text) if text is not None else None
                except ValueError:
                    payload = None
                rows = payload.get("presentation_render_decisions") if isinstance(payload, dict) else None
                if isinstance(rows, list):
                    payload["presentation_render_decisions"] = [
                        row for row in rows
                        if not isinstance(row, dict) or not isinstance(row.get("render_group_id"), str)
                        or row["render_group_id"] not in local_renders
                    ]
                    if rows != payload["presentation_render_decisions"]:
                        response = response.model_copy(update={"content": [
                            text.model_copy(update={"text": json.dumps(payload, ensure_ascii=False)}),
                        ]})
        key = request_hash(request)
        with lock:
            record_index = len(records[key])
            records[key].append((response, diagnostics))
            if stage == "membership":
                memberships.append((key, record_index, prepared, response))
        return response, diagnostics

    def count_input_tokens(*, client, **request):
        count = adapter._v641_count_input_tokens(client=client, **request)
        with lock:
            token_counts[request_hash(request)].append(count)
        return count

    # Page images belong to this RFQ. Recompilation reuses crops only when the
    # entire view inventory and its coordinate frames match the first pass.
    # File and rendered pages are immutable for this invocation. Discard
    # the cache with the record/replay log at the end of this single run.
    if not DETECTION_1117:
        frozen_evidence = {}
    crop_cache = {}
    def frozen_crops(*, page_images, visual_groups, coordinate_frames):
        key = adapter._canonical_json([visual_groups, coordinate_frames])
        if key not in crop_cache:
            started = time.perf_counter()
            crop_cache[key] = adapter.build_detection_v5_membership_view_crops(
                page_images=page_images, visual_groups=visual_groups, coordinate_frames=coordinate_frames,
            )
            timings["crop_seconds"] += round(time.perf_counter() - started, 4)
        return deepcopy(crop_cache[key])

    original_semantics = adapter.compile_detection_v5_semantic_facts
    original_merge = adapter.compile_detection_v5_merge_edges
    if DETECTION_1117:
        primary = run_registry(
            stage_callback=stage_callback,
            review_hooks=adapter.DetectionRegistryHooks(
                observe, capture_ids, original_semantics, original_merge, count_input_tokens,
                render_review_stream=observe, verify_render_roles=True, view_crop_builder=frozen_crops,
                membership_inventory=capture_inventory, defer_render_review=True,
            ),
        )
    else:
        primary = run_registry(
            stage_callback=stage_callback,
            review_hooks=adapter.DetectionRegistryHooks(
                observe, capture_ids, original_semantics, original_merge, count_input_tokens,
                render_review_stream=observe, verify_render_roles=True, view_crop_builder=frozen_crops,
                membership_inventory=capture_inventory, defer_render_review=True, frozen_evidence=frozen_evidence,
            ),
        )
    if not memberships:
        return primary

    membership_hash, membership_index, request, membership = memberships[-1]
    multilingual = audit(primary).get("v6_42_multilingual_evidence_fallback") or {}
    if multilingual.get("language_signal", {}).get("eligible"):
        return primary
    views, queue = structured["views"], structured["queue"]
    review_aliases = audit(primary).get("membership_view_labels", {})
    canonical_ids.update({
        label: canonical_ids[raw_id]
        for raw_id, label in review_aliases.items()
        if raw_id in canonical_ids
    })
    original_text = next(block for block in membership.content if block.type == "text")
    payload = json.loads(original_text.text)

    if not DETECTION_1117:
        initial_groups = {frozenset(h["group_ids"]): deepcopy(h["evidence"])
                          for h in payload.get("object_hypotheses", []) if isinstance(h, dict)
                          and isinstance(h.get("group_ids"), list) and isinstance(h.get("evidence"), list)}

    def recompile(candidate_payload, *, compile_semantics=original_semantics, compile_merge=original_merge,
                  render_owners=None):
        derived = membership.model_copy(update={"content": [
            original_text.model_copy(update={"text": json.dumps(candidate_payload, ensure_ascii=False)})
        ]})
        queues = {key: deque(enumerate(values)) for key, values in records.items()}
        count_queues = {key: deque(values) for key, values in token_counts.items()}

        def replay_input_count(*, client, **request):
            key = request_hash(request)
            with lock:
                values = count_queues.get(key)
                if not values:
                    raise RegistryReplayError("A token budget request changed during current-run recompilation.")
                return values.popleft()

        def replay(_client, **repeated_request):
            key = request_hash(repeated_request)
            with lock:
                queue = queues.get(key)
                if not queue:
                    raise RegistryReplayError("A registry request changed during current-run recompilation.")
                index, (response, diagnostics) = queue.popleft()
                if response is None and isinstance(diagnostics, Exception):
                    raise diagnostics
            return (derived if (key, index) == (membership_hash, membership_index) else response), diagnostics

        # Keep provenance outside the provider schema. Only the extra observations
        # of a repeated exact set can receive the bounded confirmation weight.
        if not DETECTION_1117:
            extra = set()
            for group in candidate_payload.get("object_hypotheses", []):
                members = frozenset(group["group_ids"])
                base = initial_groups.get(members)
                if base and group["evidence"][:len(base)] == base:
                    for f in group["evidence"][len(base):]:
                        cited = {ref.removeprefix("registry_view:") for ref in f["source_fact_ids"]}
                        participants = sorted(canonical_ids[v] for v in (members & cited) if v in canonical_ids)
                        for pair in combinations(participants, 2):
                            extra.add((pair, f["evidence_type"], f["observation"].strip()))

            def merge_confirmations(*args, **kwargs):
                return compile_merge(*args, **kwargs, coverage_confirmations=extra)

        def verify_inventory(views, queue, matrix):
            if structured != dict(views=views, queue=queue, matrix=matrix):
                raise RegistryReplayError("Discovery inventory changed during recompilation.")

        started = time.perf_counter()
        if DETECTION_1117:
            result = run_registry(
                stage_callback=None,
                review_hooks=adapter.DetectionRegistryHooks(
                    replay, adapter.normalize_detection_visual_map_group_ids, compile_semantics, compile_merge, replay_input_count,
                    render_review_stream=(replay if render_owners is None else adapter.create_claude_message_streamed),
                    verify_render_roles=True, view_crop_builder=frozen_crops, membership_inventory=verify_inventory,
                    defer_render_review=render_owners is None, render_owners=render_owners,
                ),
            )
        else:
            result = run_registry(
                stage_callback=None,
                review_hooks=adapter.DetectionRegistryHooks(
                    replay, adapter.normalize_detection_visual_map_group_ids, compile_semantics, merge_confirmations if extra else compile_merge, replay_input_count,
                    render_review_stream=(replay if render_owners is None else adapter.create_claude_message_streamed),
                    verify_render_roles=True, view_crop_builder=frozen_crops, membership_inventory=verify_inventory,
                    defer_render_review=render_owners is None, render_owners=render_owners, frozen_evidence=frozen_evidence,
                ),
            )
        timings["recompilations"].append({
            "seconds": round(time.perf_counter() - started, 4),
            "includes_render_review": render_owners is not None,
        })
        if any(queues.values()) or any(count_queues.values()):
            raise RegistryReplayError("Registry recompilation did not use all current-run replies.")
        return result

    focused_decisions = []
    if DETECTION_1117:
        negatives = set()
    else:
        negatives, different_pairs = set(), set()
    proposal_context = {}
    deferred_focus = []
    technical_only = is_technical_request(request)
    require_coverage = technical_only and all(field in request["output_config"]["format"]["schema"]["properties"]
                                              for field in coverage.FIELDS)
    receipt = {}
    coverage_pairs = set()
    def review(page, questions, usage):
        pages = {page}
        marked = {view for pair in questions for view in pair}
        requested = {frozenset(pair) for pair in questions}
        for candidate in usage.get("projection_review", {}).get("comparisons", []):
            support = set(candidate["views"])
            if candidate["page"] == page and any(pair <= support for pair in requested):
                marked.update(support)
        for pair in questions:
            marked.update(proposal_context.get(pair, ()))
        owners = technical_components(usage)
        selected = {canonical_ids[v] for v in marked}
        context = {v for group in owners if selected.intersection(group) for v in group}
        marked.update(v for v in views if canonical_ids.get(v) in context)
        pages.update(views[v][0] for v in marked)
        prepared = batch_request(request, pages, views)
        content = prepared["messages"][0]["content"]
        images = []
        for label, image in zip(content[:-1:2], content[1:-1:2], strict=True):
            crop = VIEW_IMAGE_LABEL.fullmatch(label["text"])
            if not crop or crop[1] in marked:
                images.extend((label, image))
        lines = [line for line in content[-1]["text"].splitlines() if not QUEUE_ROW.fullmatch(line)]
        fields = prepared["output_config"]["format"]["schema"]["properties"]["same_page_witnesses"]["items"]
        issued = set(fields["properties"]["source_fact_ids"]["items"]["enum"])
        slots, schema = pair_slots(questions)
        visible = {match[1] for label in images[::2] if (match := VIEW_IMAGE_LABEL.fullmatch(label["text"]))}
        for key, (a, b) in slots.items():
            if (a, b) in proposal_context:
                lines.append("Proposed group, unverified: " + ", ".join(proposal_context[a, b]))
            lines.append(f"{key}: Compare {a} and {b}: {questions[a, b]}.")
        for group in owners:
            members = sorted(v for v in marked if canonical_ids.get(v) in group)
            if len(members) > 1:
                lines.append("Confirmed group: " + ", ".join(members))
        lines.append(dimensional_review_context(usage, canonical_ids, views, requested, page, marked))
        prepared["messages"][0]["content"] = [*images, {"type": "text", "text": "\n".join(lines)}]
        prepared["system"] = [{"type": "text", "text": LOCAL_RULE}]
        prepared["output_config"]["format"]["schema"] = schema
        decisions = {pair: {"page": page, "views": list(pair), "reason": reason, "status": "missing"}
                     for pair, reason in questions.items()}
        step = "render_crops"
        try:
            improve_local_crops(prepared, file_bytes, ocr_package, usage, page)
            step = "request_or_response_validation"
            response, diagnostics = adapter.create_claude_message_streamed(adapter.get_anthropic_client(), **prepared)
            step = "record_response"
            content = prepared["messages"][0]["content"]
            summary = adapter.summarize_detection_provider_call(
                response=response, diagnostics=diagnostics, requested_model=prepared["model"],
                prompt_characters=len(prepared["system"][0]["text"]),
                context_characters=len(content[-1]["text"]), image_count=(len(content) - 1) // 2,
                image_bytes=sum(len(block["source"]["data"]) * 3 // 4 for block in content if block["type"] == "image"),
            )
            with lock:
                calls.append({"stage": "focused_pair_review", "pages": sorted(pages), "message_id": response.id, **summary})
            if response.stop_reason != "end_turn":
                for decision in decisions.values():
                    decision.update(status="incomplete")
                return []
            step = "decode_pair_rows"
            data = json.loads(adapter.extract_text_from_claude_response(response))
            positive = pair_answers(data, slots, issued, visible, decisions)
            hypotheses = candidate_hypotheses({"same_page_witnesses": positive}, pages, views, requested)
            return normalize_local_membership_hypotheses(hypotheses, marked, review_aliases)
        except (RuntimeError, ValueError, KeyError, OSError, adapter.anthropic.APIError) as exc:
            failure = {"stage": "focused_pair_review", "step": step, "pages": [page],
                       "pairs": sorted(questions), "error_type": type(exc).__name__,
                       "error": str(exc)[:240], "request_sha256": request_hash(prepared)}
            if isinstance(exc, adapter.MembershipRequestRejected):
                failure.update(membership_request=exc.receipt, output_schema=exc.schema)
            with lock:
                failures.append(failure)
            return []

        finally:
            with lock:
                focused_decisions.extend(decisions.values())

    final = primary
    final_recipe = (deepcopy(payload), original_semantics, original_merge)
    technical_ids = {
        canonical_ids[group] for group, (_, role) in views.items()
        if group in canonical_ids and role != "presentation_render"
    }

    def technical_components(usage):
        return [
            component for row in usage["proof_graph_components"]
            if (component := [group for group in row["visual_group_ids"] if group in technical_ids])
        ]

    prior_components = technical_components(audit(primary))
    eligible_ids = {group for component in prior_components for group in component}
    rare_anchors, common_anchors = dimension_recovery_edges(audit(primary), eligible_ids, prior_components)
    rare_anchor_pairs = {edge_endpoints(proof) for proof in rare_anchors}
    anchor_pairs = rare_anchor_pairs | {edge_endpoints(proof) for proof in common_anchors}

    def merge_with_dimensions(dimension_edges, semantics, **kwargs):
        return original_merge(dimension_edges, semantics, **kwargs, dimension_anchor_pairs=anchor_pairs)

    accepted_recovery = []
    unresolved = {}
    try:
        if anchor_pairs:
            old_groups = {
                group: i for i, component in enumerate(prior_components)
                if len(component) > 1 for group in component
            }
            attempts = [anchor_pairs]
            if common_anchors and rare_anchor_pairs:
                attempts.append(rare_anchor_pairs)
            for selected_pairs in attempts:
                anchor_pairs = selected_pairs
                candidate = recompile(payload, compile_merge=merge_with_dimensions)
                new_components = [row["visual_group_ids"] for row in audit(candidate)["proof_graph_components"]]
                if all(len({old_groups[g] for g in component if g in old_groups}) <= 1 for component in new_components):
                    final = candidate
                    final_recipe = (deepcopy(payload), original_semantics, merge_with_dimensions)
                    break
            if final is primary:
                anchor_pairs = set()

        intermediate_usage = audit(final)
        components = technical_components(intermediate_usage)
        unresolved = focused_page_questions(intermediate_usage, views, canonical_ids, queue, components)
        if technical_only:
            from agents.detection_membership_v11 import targeted_questions
            unresolved, deferred_focus = targeted_questions(unresolved, intermediate_usage, views, canonical_ids)
        local_admission_questions(unresolved, intermediate_usage, views, canonical_ids, components)
        if technical_only:
            proposal_context = partial_group_questions(
                payload.get("object_hypotheses", ()), intermediate_usage, views, canonical_ids,
                unresolved, deferred_focus,
            )
        if require_coverage:
            initial = coverage.classify(views, canonical_ids, components, payload)
            receipt = {"initial": initial, "followup": "not_needed"}
            reopened, batches = coverage.recovery_plan(
                initial["status"], unresolved, intermediate_usage, canonical_ids, views,
                queue, payload["object_hypotheses"], components)
            if batches:
                pairs = [pair for batch, _ in batches for pair in batch]
                receipt.update(targets=sorted(v for _, ids in batches for v in ids),
                               candidates=pairs, reopened=sorted(reopened), batches=[])
                if stage_callback:
                    stage_callback("Focused membership pair review")
                # Each read uses the same immutable snapshot. Only the main thread
                # replays the registry, in deterministic order, with prior proofs intact.
                snapshot = components
                errors = (ValueError, TypeError, KeyError, RuntimeError, OSError, adapter.anthropic.APIError)

                def read_batch(job):
                    candidates, ids = job
                    batch_calls = []
                    info = dict(targets=sorted(ids), candidates=candidates, status="unavailable")
                    try:
                        prepared, scope, pages = coverage.recovery_request(
                            request, candidates, views, canonical_ids, snapshot, ids)
                        info["pages"] = pages
                        reply = coverage.read_once(adapter, prepared, pages, batch_calls, info)
                        return info, batch_calls, scope, reply
                    except errors as exc:
                        info["error_type"] = type(exc).__name__
                        return info, batch_calls, set(), None

                if len(batches) == 1:
                    replies = [read_batch(batches[0])]
                else:
                    with ThreadPoolExecutor(max_workers=BATCH_SIZE) as pool:
                        replies = list(pool.map(read_batch, batches))

                def apply_proposals(enriched, targets, pending, pages):
                    nonlocal final, components, intermediate_usage
                    _, semantics, merge = final_recipe
                    checked = recompile(enriched, compile_semantics=semantics, compile_merge=merge)
                    revised = technical_components(audit(checked))
                    prior = {edge_endpoints(e) for e in intermediate_usage["accepted_merge_edges"]}
                    after = {edge_endpoints(e) for e in audit(checked)["accepted_merge_edges"]}
                    if not prior <= after:
                        raise RegistryReplayError(f"Lost confirmed edges: {sorted(prior - after)}")
                    reason = coverage.extension_error(components, revised, targets, pending=pending, pages=pages)
                    if reason:
                        raise RegistryReplayError(reason)
                    final = checked
                    intermediate_usage = audit(final)
                    components = revised
                    return len(after - prior)

                for (candidates, ids), (info, batch_calls, scope, answer) in zip(batches, replies, strict=True):
                    calls.extend(batch_calls)
                    receipt["batches"].append(info)
                    if answer is not None:
                        payload = apply_coverage_reply(
                            payload, answer, ids, scope, candidates, info, canonical=canonical_ids,
                            views=views, status=initial["status"], components=components,
                            apply=apply_proposals, errors=errors)
                        final_recipe = (deepcopy(payload), *final_recipe[1:])
                    if "error_type" in info:
                        failures.append({"stage": "membership_coverage", "error_type": info["error_type"],
                                         "pages": info.get("rejected_pages") or info.get("pages", [])})
                states = {info["status"] for info in receipt["batches"]}
                receipt["followup"] = states.pop() if len(states) == 1 else "partial"
                # Keep the existing focused route for unanswered comparisons.
                # Coverage-only candidates never create extra pair jobs.
                coverage_pairs = {tuple(sorted(canonical_ids[v] for v in pair)) for pair in pairs}
                unresolved = coverage.retain_open_questions(unresolved, components, canonical_ids)
                receipt["retained_questions"] = sorted(pair for rows in unresolved.values() for pair in rows)
        if unresolved:
            if stage_callback:
                stage_callback("Focused membership pair review")
            def review_local(item):
                page, questions = item
                try:
                    return review(page, questions, intermediate_usage)
                except (ValueError, KeyError, RuntimeError) as exc:
                    with lock:
                        failures.append({"stage": "focused_pair_review", "step": "prepare_pairs",
                                         "pages": [page], "pairs": sorted(questions),
                                         "error_type": type(exc).__name__, "error": str(exc)[:240]})
                        focused_decisions.extend({"page": page, "views": list(pair), "reason": reason,
                                                  "status": "prepare_failed"}
                                                 for pair, reason in questions.items())
                    return []

            # Bound each answer without dropping candidates from the document queue.
            jobs = []
            for page, questions in sorted(unresolved.items()):
                pairs = sorted(questions)
                for start in range(0, len(pairs), FOCUSED_LIMIT):
                    jobs.append((page, {pair: questions[pair] for pair in pairs[start:start+FOCUSED_LIMIT]}))
            if DETECTION_1117:
                with ThreadPoolExecutor(max_workers=BATCH_SIZE) as pool:
                    local = list(pool.map(review_local, jobs))
                negatives = {tuple(sorted(canonical_ids[v] for v in row["views"])) for row in focused_decisions
                             if row.get("status") == "answered" and row.get("verdict") in {"different", "reference"}}
            else:
                with ThreadPoolExecutor(max_workers=BATCH_SIZE) as pool:
                    local = list(pool.map(review_local, jobs))
                negatives, different_pairs = focused_exclusions(focused_decisions, canonical_ids)
            facts = []
            for rows in local:
                for hypothesis in rows:
                    left, right = sorted(canonical_ids[group] for group in hypothesis["group_ids"])
                    facts.extend({"group_id_a": left, "group_id_b": right, **fact} for fact in hypothesis["evidence"])

            if facts:
                local_validated = []
                local_components = components
                complete_projection_sets = {
                    frozenset(canonical_ids[v] for v in hint["views"])
                    for hint in intermediate_usage.get("projection_review", {}).get("comparisons", [])
                    if all(v in canonical_ids for v in hint["views"])
                }

                def validate_local(facts_from_primary, **kwargs):
                    base, ledger = original_semantics(facts_from_primary, **kwargs)
                    accepted, local_audit = original_semantics(facts, **kwargs)
                    local_validated[:] = accepted
                    ledger["local_membership_recovery"] = local_audit
                    return base, ledger

                def merge_local(dimension_edges, semantics, **kwargs):
                    base, ledger = merge_with_dimensions(dimension_edges, semantics, **kwargs)
                    pairs = {edge_endpoints(fact) for fact in local_validated}
                    local_dimensions = [edge for edge in dimension_edges if edge_endpoints(edge) in pairs]
                    local_graph, _ = original_merge(
                        local_dimensions, local_validated, **{**kwargs, "allow_batch_confirmation": False},
                    )
                    accepted_recovery[:] = unambiguous_recovery_edges(
                        [edge for edge in local_graph if edge["relationship"] == "same_object_view"],
                        local_components, projection_sets=complete_projection_sets,
                    )
                    accepted_recovery[:] = compatible_additions(base, accepted_recovery, negatives, ledger)
                    recovered_pairs = {edge_endpoints(edge) for edge in accepted_recovery}
                    ledger["local_membership_recovery"] = accepted_recovery
                    return [edge for edge in base if edge_endpoints(edge) not in recovered_pairs] + accepted_recovery, ledger

                candidate = recompile(payload, compile_semantics=validate_local, compile_merge=merge_local)
                if preserves_components(components, technical_components(audit(candidate)), negatives):
                    final = candidate
                    final_recipe = (deepcopy(payload), validate_local, merge_local)
                else:
                    accepted_recovery.clear()
                    failures.append({"stage":"focused_pair_review", "reason":"technical_partition_conflict"})
    except (RegistryReplayError, adapter.DetectionVisualRegistryValidationError) as exc:
        failures.append({"stage": "recompile", "error_type": type(exc).__name__})

    from agents.detection_item_review import review_split_items

    def record_item_call(summary):
        with lock:
            calls.append(summary)

    def read_mark(images, handoff, pages, schema):
        return read_item_views(request, images, handoff, pages, schema, record_item_call)

    item_edges, item_audit = review_split_items(usage=audit(final), request=request, views=views,
                                               canonical=canonical_ids, call=read_mark,
                                               directions=(((ocr_package or {}).get("evidence") or {}).get("paired_ocr") or {}).get("directions"))
    from agents.detection_shared_sources import reconcile_anchor_ownership
    forbidden, owner_edges = reconcile_anchor_ownership(
        audit(final).get("source_zones"), [*audit(final)["accepted_merge_edges"], *item_edges],
        (audit(final).get("cross_sheet_review") or {}).get("printed_item_marks", {}),
    )
    item_edges.extend(owner_edges)
    hard_conflicts = forbidden | {
        tuple(sorted(edge_endpoints(row)))
        for row in (audit(final).get("v7_14_conflict_membership") or {}).get("decisions", ())
        if row["disposition"] == "different_objects"
    }
    if DETECTION_1117:
        overrides = group_overrides(item_audit, negatives, hard_conflicts)
    else:
        overrides = group_overrides(item_audit, negatives, hard_conflicts, different_pairs=different_pairs)
    if item_edges or forbidden:
        saved_payload, saved_semantics, saved_merge = final_recipe
        def merge_item_edges(dimensions, semantics, prior_merge=saved_merge, **kwargs):
            base, ledger = prior_merge(dimensions, semantics, **kwargs)
            base = [e for e in base if e["relationship"] != "same_object_view" or edge_endpoints(e) not in forbidden]
            prior = {edge_endpoints(e) for e in base if e["relationship"]=="same_object_view"}
            added = [e for e in item_edges if edge_endpoints(e) not in prior | forbidden]
            added = compatible_additions(base, added, (negatives - overrides) | hard_conflicts, ledger)
            return [*base, *added], {**ledger, "printed_item_edges":added}

        try:
            candidate = recompile(saved_payload, compile_semantics=saved_semantics, compile_merge=merge_item_edges)
            previous = {edge_endpoints(e) for e in audit(final)["accepted_merge_edges"]}
            current = {edge_endpoints(e) for e in audit(candidate)["accepted_merge_edges"]}
            if (previous - forbidden <= current and not forbidden & current
                    and not any(set(pair) <= set(group) for pair in forbidden
                                for group in technical_components(audit(candidate)))):
                final = candidate
                final_recipe = (saved_payload, saved_semantics, merge_item_edges)
            else:
                failures.append({"stage":"printed_item_review","reason":"previous_proof_lost"})
        except (RegistryReplayError, adapter.DetectionVisualRegistryValidationError) as exc:
            failures.append({"stage":"printed_item_review","error_type":type(exc).__name__})

    from agents.detection_membership_followup import review_split_candidates, select_split_candidates

    final_audit = audit(final)
    components = technical_components(final_audit)
    technical_members = {view for component in components for view in component}
    crops = {}
    for label, image in zip(request["messages"][0]["content"][:-1:2], request["messages"][0]["content"][1:-1:2], strict=True):
        match = VIEW_IMAGE_LABEL.fullmatch(label["text"])
        view = canonical_ids.get(match[1]) if match else None
        if view in technical_members:
            crops[view] = b64decode(image["source"]["data"])
    conflict_verdicts = (final_audit.get("v7_14_conflict_membership") or {}).get("decisions", [])
    blocked = hard_conflicts | {
        tuple(sorted(edge_endpoints(row))) for row in conflict_verdicts if row["disposition"] == "different_objects"
    }
    confirmed = {v: i for i, group in enumerate(components) for v in group}
    restored = {pair for pair in overrides if pair[0] in confirmed and confirmed[pair[0]] == confirmed.get(pair[1])}
    blocked.update(negatives - restored)
    answered = {tuple(sorted(canonical_ids[vid] for vid in row["views"]))
                for row in focused_decisions if row["status"] == "answered"}
    # A deferred comparison is not a new question for a different retry queue.
    if technical_only:
        answered.update(tuple(sorted(canonical_ids[v] for v in row["views"])) for row in deferred_focus)
        answered.update(tuple(sorted(canonical_ids[v] for v in row["views"])) for row in focused_decisions)
    # Prevent a third path through split review, even after a provider error.
    attempted = answered | coverage_pairs
    remaining = [row for row in final_audit["dimension_graph_audit"]["dimension_similarity_candidates"]
                 if tuple(sorted(edge_endpoints(row))) not in attempted]
    selected, deferred = select_split_candidates(
        components, remaining, crops,
        threshold=95, same_page=True, blocked_pairs=blocked,
    )
    # Only revisit an explicitly nominated inter-sheet pair when its answer was
    # missing and it has strong independent dimensional or author evidence.
    nominations = {tuple(sorted((row["a"], row["b"]))): row
                   for row in (final_audit.get("cross_sheet_review") or {}).get("pairs", [])
                   if row.get("response_status") in {"missing", "duplicate"}}
    missing_cross = []
    for row in final_audit["dimension_graph_audit"]["dimension_similarity_candidates"]:
        item = nominations.get(tuple(sorted(edge_endpoints(row))))
        if (item and tuple(sorted(edge_endpoints(row))) not in coverage_pairs
                and (item.get("author_mark") or row["dimension_similarity_score"] >= 95)):
            missing_cross.append(row)
    extra, pending = select_split_candidates(components, missing_cross, crops, threshold=0,
                                             same_page=False, blocked_pairs=blocked)
    selected.extend(extra)
    deferred.extend(pending)
    printed_conflicts, _ = reconcile_anchor_ownership(
        final_audit.get("source_zones"), [*final_audit["accepted_merge_edges"], *selected],
        (final_audit.get("cross_sheet_review") or {}).get("printed_item_marks", {}),
    )
    blocked |= printed_conflicts
    printed_rejections = [{"pair": row, "status": "blocked_by_printed_marks"}
                          for row in selected if edge_endpoints(row) in printed_conflicts]
    selected = [row for row in selected if edge_endpoints(row) not in printed_conflicts]
    proof, pair_decisions, provider = review_split_candidates(
        selected, crops, final_audit["view_evidence_packages"], model=request["model"], components=components,
        stream=lambda **request: adapter.run_detection_split_pair_request(adapter.get_anthropic_client(), **request),
    )
    if provider:
        calls.append({"stage": "strong_dimension_pair_review",
                      "pages": sorted({page for row in selected for page in (row["page_a"], row["page_b"])}), **provider})
    pair_review = {"scope": "same_and_missing_cross_sheet", "decisions": [*printed_rejections, *pair_decisions], "deferred": deferred}
    if proof:
        saved_payload, saved_semantics, saved_merge = final_recipe
        validated = []

        def validate_pairs(facts, **kwargs):
            base, ledger = saved_semantics(facts, **kwargs)
            accepted, validation = original_semantics(proof, **kwargs)
            validated[:] = accepted
            pair_review["validation"] = validation
            return base, ledger

        def merge_pairs(dimension_edges, semantics, **kwargs):
            base, ledger = saved_merge(dimension_edges, semantics, **kwargs)
            pairs = {edge_endpoints(fact) for fact in validated}
            graph, _ = original_merge(
                [edge for edge in dimension_edges if edge_endpoints(edge) in pairs], validated,
                **{**kwargs, "allow_batch_confirmation": False},
            )
            supported = unambiguous_recovery_edges(
                [edge for edge in graph if edge["relationship"] == "same_object_view"], components,
                allow_complete_clique=True,
            )
            existing = {edge_endpoints(edge) for edge in base if edge["relationship"] == "same_object_view"}
            new_edges = [edge for edge in supported if edge_endpoints(edge) not in existing | blocked]
            new_edges = compatible_additions(base, new_edges, blocked, ledger)
            pair_review["proposed_edges"] = [edge_endpoints(edge) for edge in new_edges]
            return [*base, *new_edges], ledger

        try:
            blocked |= {edge_endpoints(entry["pair"]) for entry in pair_decisions
                        if entry["status"] == "reviewed" and entry["decision"]["verdict"] == "different"}
            candidate = recompile(saved_payload, compile_semantics=validate_pairs, compile_merge=merge_pairs)
            previous_edges = {edge_endpoints(edge) for edge in final_audit["accepted_merge_edges"]}
            current_edges = {edge_endpoints(edge) for edge in audit(candidate)["accepted_merge_edges"]}
            new_components = [set(row["visual_group_ids"]) for row in audit(candidate)["proof_graph_components"]]
            if previous_edges <= current_edges and preserves_components(components, new_components, blocked):
                final = candidate
                final_recipe = (saved_payload, validate_pairs, merge_pairs)
                pair_review["applied"] = sorted(current_edges - previous_edges)
            else:
                pair_review["reason"] = "existing_proof_or_negative_conflict"
        except (RegistryReplayError, adapter.DetectionVisualRegistryValidationError) as exc:
            pair_review["reason"] = type(exc).__name__

    # Only ordinary technical Membership reaches this point. Resolve the remaining
    # strong splits before renders acquire their owners, using the same fixed images.
    group_checks = []
    if technical_only:
        from agents.detection_group_review import review as review_groups, preserves_graph

        before = audit(final)
        exclusions = hard_conflicts | printed_conflicts | {
            tuple(sorted(edge_endpoints(row)))
            for row in (before.get("v7_14_conflict_membership") or {}).get("decisions", ())
            if row["disposition"] == "different_objects"
        }
        try:
            additions, group_checks = review_groups(
                before, request, views, canonical_ids, ocr_package or {}, exclusions, record_item_call, BATCH_SIZE,
            )
            if additions:
                group_payload, group_semantics, prior_compiler = final_recipe

                def merge_groups(dimensions, semantics, **kwargs):
                    base, ledger = prior_compiler(dimensions, semantics, **kwargs)
                    existing = {edge_endpoints(e) for e in base if e["relationship"] == "same_object_view"}
                    fresh = [e for e in additions if edge_endpoints(e) not in existing]
                    return [*base, *fresh], ledger

                candidate = recompile(group_payload, compile_semantics=group_semantics, compile_merge=merge_groups)
                if preserves_graph(before, audit(candidate), additions, exclusions, final[1], candidate[1]):
                    final = candidate
                    final_recipe = (group_payload, group_semantics, merge_groups)
                else:
                    failures.append({"stage": "group_review", "reason": "partition_or_proof_changed"})
        except (RegistryReplayError, adapter.DetectionVisualRegistryValidationError,
                ValueError, TypeError, KeyError, RuntimeError) as exc:
            failures.append({"stage": "group_review", "error_type": type(exc).__name__})

    if technical_only and audit(final).get("render_review_pending"):
        if stage_callback:
            stage_callback("Same-sheet render matching started")
        final_payload, final_semantics, final_merge = final_recipe
        owners = technical_components(audit(final))
        try:
            rendered = recompile(final_payload, compile_semantics=final_semantics, compile_merge=final_merge,
                                 render_owners=owners)
            if {frozenset(g) for g in technical_components(audit(rendered))} != {frozenset(g) for g in owners}:
                raise RegistryReplayError("A render changed the technical item partition.")
            final = rendered
        except (RegistryReplayError, adapter.DetectionVisualRegistryValidationError) as exc:
            failures.append({"stage": "render_review", "error_type": type(exc).__name__})

    usage = final[2]
    raw = audit(final)
    from agents.detection_shared_sources import retain_reviewed_plan_links
    retain_reviewed_plan_links(raw, focused_decisions, canonical_ids)
    owner_groups = technical_components(raw)
    for decision in focused_decisions:
        endpoints = {canonical_ids.get(view, view) for view in decision["views"]}
        decision["together_in_published_graph"] = any(endpoints <= set(group) for group in owner_groups)
    if require_coverage:
        checked = coverage.classify(views, canonical_ids, owner_groups, payload)
        shared = {row["source_id"] for row in (raw.get("source_zones") or {}).get("zones", [])}
        for v in checked["status"]:
            if canonical_ids.get(v) in shared:
                checked["status"][v] = "shared_reference"
        pending = [v for v, state in checked["status"].items() if state not in {"grouped", "standalone", "shared_reference"}]
        raw["membership_coverage"] = dict(receipt, final=checked, unresolved=pending,
            review_pages=sorted({views[v][0] for v in pending}), complete=not pending)
    raw["split_membership_followup"] = pair_review
    raw["ordinary_haiku_membership_recovery"] = {
        "timings": timings,
        "primary_group_count": len(prior_components),
        "primary_view_inventory": [{"id": view, "page": page, "role": role, "canonical_id": canonical_ids.get(view)}
                                   for view, (page, role) in sorted(views.items())],
        "primary_components": sorted(sorted(component) for component in prior_components),
        "primary_object_hypotheses": json.loads(original_text.text).get("object_hypotheses", []),
        "revisited_pages": [],
        "focused_decisions": sorted(focused_decisions, key=lambda row: (row["page"], row["views"])),
        "local_review_pages": sorted(unresolved),
        "deferred_focus": deferred_focus,
        "provider_calls": sorted(calls, key=lambda row: (row["stage"], row["pages"])),
        "dimension_anchor_pairs": sorted(anchor_pairs),
        "local_proven_edges": [edge_endpoints(edge) for edge in accepted_recovery],
        "printed_item_review": item_audit,
        "group_review": group_checks,
        "group_overrides": sorted(restored),
        "partial_group_checks": [dict(pair=list(pair), group=group) for pair, group in proposal_context.items()],
        "incompatible_mark_edges": sorted(forbidden),
        "failures": failures,
    }
    if calls:
        for field in ("input_tokens", "output_tokens"):
            usage[field] = raw[field] = int(usage[field]) + sum(int(call[field]) for call in calls)
        for field in ("input_cost_usd", "output_cost_usd", "total_cost_usd"):
            values = [usage.get(field), *(call[field] for call in calls)]
            usage[field] = (str(sum(Decimal(str(v)) for v in values).quantize(Decimal("0.000001")))
                            if all(v is not None for v in values) else None)
        raw["v5_9_total_provider_duration_seconds"] = round(
            float(raw["v5_9_total_provider_duration_seconds"])
            + sum(float(call.get("duration_seconds") or 0) for call in calls), 3,
        )
    return final
