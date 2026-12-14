"""Validate a group assertion against frozen sources without inventing new owners."""

from collections import defaultdict
from itertools import combinations
import re

from agents.detection_shared_sources import PLAN_KINDS, is_context_plan, rectangle
from agents.detection_projections import near
from agents.detection_view_coverage import overlap, area
from agents.schemas.detection_registry_schema import derive_detection_proof_components


def number(value):
    text = str(value or "").strip().strip("[] -–").lstrip("0")
    return text if text.isdecimal() else None


def verified_fields(readings, marks):
    facts = {f["fact_id"]: f for f in readings}
    fields = defaultdict(set)
    for page, rows in marks.items():
        for row in rows:
            value, label = (facts.get(row.get(k), {}) for k in ("value_ref", "label_ref"))
            mark = number(row["mark"])
            if (
                mark
                and value.get("page_number") == label.get("page_number") == int(page)
                and number(value.get("text")) == mark
                and value != label
                and all(f.get("coordinate_basis") != "unlocalized" for f in (value, label))
            ):
                fields[int(page), mark].add(row["label_ref"])
    return {key: next(iter(labels)) for key, labels in fields.items() if len(labels) == 1}


def grounded_captions(captions, readings, fields, pages):
    facts = {f["fact_id"]: f for f in readings}
    result = {}
    for v, c in captions.items():
        page, mark = pages.get(v), number(c.get("mark"))
        f = facts.get(c.get("fact_id"), {})
        if (
            (page, mark) in fields
            and c.get("label")
            and c["page"] == f.get("page_number") == page
            and f.get("text") == c["text"]
            and f.get("coordinate_basis") != "unlocalized"
        ):
            result[v] = ((page, fields[page, mark]), mark)
    return result


def partition_rows(row, members, labels, captions=None):
    """Partition cited projections by verified mark, keeping their own caption IDs only."""
    refs = row.get("source_fact_ids", [])
    views = {ref.removeprefix("registry_view:") for ref in refs} & members
    cited = views & labels.keys()
    caption_ids = {v: (captions or {}).get(v, {}).get("fact_id") for v in cited}
    # Unrecognized facts must still pass the ordinary endpoint validator.
    recognized = set(caption_ids.values()) | views | {"registry_view:" + v for v in views}
    if (
        row.get("evidence_type") != "explicit_document_relation"
        or "group_id_a" in row
        or not cited
        or "group_id_b" in row
        or row.get("structural_witness")
        or not set(refs) <= recognized
        or len({labels[v][0] for v in cited}) != 1
        or len({labels[v][1] for v in cited}) == 1
    ):
        yield row
        return
    for label in sorted({labels[v] for v in cited}):
        subset = {v for v in cited if labels[v] == label}
        if len(subset) < 2:
            continue
        own_facts = {caption_ids[v] for v in subset}
        yield dict(row, source_fact_ids=[ref for ref in refs
                    if ref.removeprefix("registry_view:") in subset or ref in own_facts])


def endpoints(row):
    return tuple(sorted((row["group_id_a"], row["group_id_b"])))


def spans(row):
    return {
        f["left_mm"] for f in row.get("features", ()) if f.get("left_mm") and f["left_mm"] == f.get("right_mm")
    }


def conflict(group, labels):
    seen = {}
    for v in group:
        if v in labels:
            namespace, mark = labels[v]
            if seen.setdefault(namespace, mark) != mark:
                return True
    return False


def protect_partition(edges, labels, trace, negatives=()):
    """Check every newly connected pair, including indirect bridges, exactly once."""
    blocked = {tuple(sorted(pair)) for pair in negatives}
    owners = {}
    rejected = set()
    checked = 0
    for e in sorted(edges, key=lambda r: not all(v in labels for v in endpoints(r))):
        if e["relationship"] != "same_object_view":
            continue
        a, b = endpoints(e)
        left, right = owners.get(a, {a}), owners.get(b, {b})
        if left is right:
            continue
        conflicts = []
        for x in sorted(left):
            for y in sorted(right):
                checked += 1
                pair = tuple(sorted((x, y)))
                if pair in blocked or conflict(pair, labels):
                    conflicts.append(pair)
        if conflicts:
            rejected.add((a, b))
            reason = "negative_pair" if any(p in blocked for p in conflicts) else "conflicting_numbers"
            trace.append(dict(action=reason, pair=[a, b], conflicts=conflicts))
            continue
        merged = left | right
        for v in merged:
            owners[v] = merged
    if checked and negatives:
        trace.append(dict(action="group_comparisons", checked=checked))
    return [e for e in edges if e["relationship"] != "same_object_view" or endpoints(e) not in rejected]


def structural_member(members, anchor, row, accepted, roles, dimensions, packages):
    # The independent localized facts must account for every other member.
    if (
        anchor not in members
        or len(members) < 3
        or row["evidence_type"] != "direct_shared_structure"
        or row["structural_witness"].get("kind") != "third_view_shows_both"
    ):
        return
    same = {v for v in members if roles[v] == roles[anchor]}
    if (
        len(same) < 2
        or same == members
        or any(
            roles[v]
            in {
                "presentation_render",
                "isometric_technical",
                "location_plan",
                "architectural_plan",
                "floor_plan",
            }
            for v in members
        )
    ):
        return
    facts = [
        f
        for f in accepted
        if f["evidence_type"] == row["evidence_type"]
        and f["observation"] == row["observation"]
        and set(endpoints(f)) <= members
        and (f.get("structural_witness") or {}).get("witness_view_id") == anchor
    ]
    if {v for f in facts for v in endpoints(f)} != members - {anchor}:
        return

    def codes(text):
        return set(re.findall(r"\b[A-Z]{2,}[-‐–]\d+\b", text.upper()))

    common = codes(row["structural_witness"].get("connection") or "")
    for v in members:
        common &= {
            code
            for f in packages.get(v, ())
            if f.get("coordinate_basis") != "unlocalized"
            for code in codes(f["text"])
        }
    if not common:
        return
    supported = [
        dimensions.get(pair, {}) for pair in combinations(sorted(members), 2) if same.intersection(pair)
    ]
    if all(len(spans(r)) >= 2 for r in supported) and any(
        dimensions[tuple(sorted((v, anchor)))].get("dimension_similarity_score") == 100 for v in same - {anchor}
    ):
        return sorted(common)


def plan_marks(facts):
    marks = defaultdict(list)
    for f in facts:
        t, b = f["text"].strip(), rectangle(f.get("bbox"))
        value = number(t)
        if not value or not b or f.get("coordinate_basis") == "unlocalized":
            continue
        if t.startswith("[") and t.endswith("]"):
            marks[value].append(f["fact_id"])
        elif t.endswith(("-", "–")):
            for right in facts:
                z = rectangle(right.get("bbox"))
                if (
                    right["text"].strip() == "]"
                    and z
                    and right.get("coordinate_basis") != "unlocalized"
                    and f.get("source") == right.get("source")
                    and max(abs(z[1] - b[1]), abs(z[0] - b[2])) < (b[3] - b[1]) / 2
                ):
                    marks[value].extend([f["fact_id"], right["fact_id"]])
    return marks


def plan_links(source, owners, *, page, catalog, token, captions, fields, readings, packages, roles):
    """Whole-source references. Require both ends of each printed callout."""
    if source not in token or not owners or not owners <= captions.keys():
        return []
    letters = {v: captions[v]["label"].casefold() for v in owners}
    if len(set(letters.values())) != len(letters) or any(
        sum(
            c["page"] == page and c["kind"] == captions[v]["kind"] and c["label"] == letters[v]
            for c in captions.values()
        )
        != 1
        for v in owners
    ):
        return []
    if len({captions[v]["kind"] for v in owners}) != 1:
        return []
    by_mark = defaultdict(list)
    for v in sorted(owners):
        mark = number(captions[v].get("mark"))
        by_mark[mark].append(v)
    if len(by_mark) > 1 and None not in by_mark and roles.get(source) in PLAN_KINDS:
        facts = packages.get(source, [])
        marks = plan_marks(facts)
        if set(marks) != set(by_mark):
            return []
        links = []
        for mark, group in by_mark.items():
            refs = list(marks[mark])
            for v in group:
                seen = [
                    f["fact_id"]
                    for f in facts
                    if f["text"].strip().casefold() == letters[v]
                    and rectangle(f.get("bbox"))
                    and f.get("coordinate_basis") != "unlocalized"
                ]
                if not seen:
                    return []
                refs.extend([captions[v]["fact_id"], *seen])
            links.append((token[source], group[0], mark, refs))
        return links
    numbers = [mark for pg, mark in fields if pg == page]
    if len(numbers) != 1 or set(by_mark) - {None, numbers[0]}:
        return []
    mark = numbers[0]
    small = rectangle(catalog[token[source]]["bbox"])
    options = []
    for key, g in catalog.items():
        if not is_context_plan(g) or g["page_number"] != page:
            continue
        main = rectangle(g["bbox"])
        if not 0 < overlap(small, main) < 0.5 * area(small):
            continue
        tokens = [
            f
            for f in readings
            if near(main, f) and number(f["text"]) == mark and f["text"].strip().endswith(("-", "–", "]"))
        ]
        if not tokens:
            continue
        x, y, r, b = rectangle(tokens[0]["bbox"])
        if min(abs(u - v) for u, v in zip(main, small)) > min(r - x, b - y):
            continue
        locations = set()
        refs = [tokens[0]["fact_id"]]
        for letter in letters.values():
            hits = [
                (f["fact_id"], near(main, f))
                for f in readings
                if f["text"].strip().casefold() == letter and (near(main, f) or near(small, f))
            ]
            if len({where for _, where in hits}) != 1:
                break
            locations.add(hits[0][1])
            refs.extend(ref for ref, _ in hits)
        else:
            if len(locations) == 2:
                options.append([(s, min(owners), mark, refs) for s in (key, token[source])])
    return options[0] if len(options) == 1 else []


def context_callouts(page, catalog, captions, readings, fields):
    """A uniquely located plan can explain directions without owning any view."""
    numbers = [n for pg, n in fields if pg == page]
    if len(numbers) != 1:
        return {}
    local = {v: c for v, c in captions.items() if c.get("page") == page}
    if len(local) < 2 or len({c.get("kind") for c in local.values()}) != 1:
        return {}
    facts = {f["fact_id"]: f for f in readings if f["page_number"] == page}
    directions = {}
    for v, c in sorted(local.items()):
        label = (c.get("label") or "").strip().casefold()
        caption = facts.get(c.get("fact_id"))
        if (not label or label in directions or not caption or caption["text"] != c.get("text")
                or caption.get("coordinate_basis") == "unlocalized"
                or (c.get("mark") and number(c["mark"]) != numbers[0])):
            return {}
        directions[label] = v
    options = []
    for token, source in catalog.items():
        if source["page_number"] != page or not is_context_plan(source):
            continue
        bounds = rectangle(source["bbox"])
        calls = defaultdict(list)
        for key, f in facts.items():
            label = f["text"].strip().casefold()
            if label in directions and near(bounds, f) and key != local[directions[label]]["fact_id"]:
                calls[directions[label]].append(key)
        if len(calls) >= 2:
            options.append(dict(source=token, page=page, mark=numbers[0],
                                calls={v: sorted(keys) for v, keys in sorted(calls.items())}))
    return options[0] if len(options) == 1 else {}


def separate_extensions(hypotheses, aliases, captions, pages, catalog, fields, readings):
    """When a plan extension is cited too, do not make it the hub of a facade star."""
    tokens = {row["group_id"]: key for key, row in catalog.items()}
    for group in hypotheses:
        members = set(group["group_ids"])
        facades = members & captions.keys()
        if (
            len(facades) < 2
            or len(members - facades) != 1
            or not members <= pages.keys()
            or len({pages[v] for v in members}) != 1
            or len(group["evidence"]) != 1
        ):
            continue
        row = group["evidence"][0]
        source = next(iter(members - facades))
        refs = row.get("source_fact_ids", [])
        if (
            row.get("evidence_type") != "explicit_document_relation"
            or "group_id_a" in row
            or {ref.removeprefix("registry_view:") for ref in refs} != members
            or any(captions[v].get("mark") for v in facades)
        ):
            continue
        page = pages[source]
        token = tokens.get(aliases.get(source, source))
        if not token:
            continue
        links = plan_links(
            source,
            facades,
            page=page,
            catalog=catalog,
            token={source: token},
            captions=captions,
            fields=fields,
            readings=[f for f in readings if f["page_number"] == page],
            packages={},
            roles={},
        )
        if links:
            row["source_fact_ids"] = [ref for ref in refs if ref.removeprefix("registry_view:") != source]


def caption_questions(usage):
    """Nominate a missed complementary pair. Only the focused reader may establish membership."""
    text = usage.get("drawing_text") or {}
    captions = text.get("exterior_captions") or {}
    marks = (usage.get("cross_sheet_review") or {}).get("printed_item_marks") or {}
    readings = text.get("page_readings", [])
    pages = {
        p["visual_group_id"]: p["page_number"]
        for p in usage.get("view_evidence_packages", [])
        if "page_number" in p
    }
    labels = grounded_captions(captions, readings, verified_fields(readings, marks), pages)
    result = set()
    for row in usage["dimension_graph_audit"]["dimension_similarity_candidates"]:
        a, b = endpoints(row)
        if (
            a in labels
            and labels[a] == labels.get(b)
            and captions[a]["kind"] == captions[b]["kind"]
            and captions[a]["label"] != captions[b]["label"]
            and captions[a]["fact_id"] != captions[b]["fact_id"]
            and row.get("pixel_outline", {}).get("match")
            and spans(row)
        ):
            result.add((a, b))
    return result


def grounded_group_edges(hypotheses, members_by_group, groups, edges, owners, packets, labels,
                         negatives, shared, trace):
    """Promote existing strong pairs only when a group observation covers every owner."""
    if not any(len(members) >= 3 for members in members_by_group):
        return edges
    eligible = {g["group_id"]: g["page_number"] for g in groups
                if g.get("evidence_class") in (None, "object_evidence")
                and g["representation_kind"] not in {"presentation_render", "isometric_technical"}}
    fact_owner = {}
    for view, facts in packets.items():
        for fact in facts:
            key = fact.get("fact_id")
            if not key:
                continue
            if (not rectangle(fact.get("bbox")) or fact.get("coordinate_basis") == "unlocalized"
                    or fact.get("page_number") != eligible.get(view)
                    or fact_owner.setdefault(key, view) != view):
                fact_owner[key] = None

    strong = {endpoints(e): i for i, e in enumerate(edges) if e["relationship"] == "supporting_relation"
              and e.get("same_page") and e.get("dimension_similarity_score", 0) >= 95}
    upgrades = {}
    for h, members in zip(hypotheses, members_by_group):
        if (len(members) < 3 or len(members) != len(h["group_ids"])
                or not members <= eligible.keys() or members & shared
                or len({eligible[v] for v in members}) != 1
                or any(other & members for other in members_by_group if other is not members)
                or any(owners[v] - members for v in members)
                or conflict(members, labels) or any(set(pair) <= members for pair in negatives)):
            continue
        # Never join two already established objects or use a single bridge
        # to infer a missing comparison. Reuse the existing dimension graph.
        locked = {frozenset(owners[v]) for v in members if len(owners[v]) > 1}
        if len(locked) > 1 or frozenset(members) in locked:
            continue
        connected = set(next(iter(locked), ()))
        required = len(members) * (len(members) - 1) // 2 - len(connected) * (len(connected) - 1) // 2
        pairs = [p for p in strong if set(p) <= members and not set(p) <= connected]
        if len(pairs) != required or any(len(set(p) & members) == 1 for p in strong):
            continue
        for row in h["evidence"]:
            if (row.get("evidence_type") not in {"matching_topology", "unique_geometry"}
                    or not row.get("observation", "").strip() or row.get("structural_witness")
                    or "group_id_a" in row or "group_id_b" in row):
                continue
            refs = {key: fact_owner.get(key) for key in row.get("source_fact_ids", [])}
            if set(refs.values()) != members:
                continue
            # Retain only a spanning tree. Keep each edge's original score
            # and cite only facts owned by its two endpoints.
            pairs.sort(key=lambda p: (-edges[strong[p]]["dimension_similarity_score"], p))
            if not connected:
                connected.add(pairs[0][0])
            chosen = []
            while connected != members:
                pair = next(p for p in pairs if len(connected.intersection(p)) == 1)
                proof = dict(evidence_type=row["evidence_type"], observation=row["observation"],
                             evidence_pages=[eligible[pair[0]]],
                             source_fact_ids=sorted(k for k, v in refs.items() if v in pair))
                index = strong[pair]
                upgrades[index] = dict(edges[index], relationship="same_object_view",
                                       commercial_inseparability="Grounded group with matching projections.",
                                       evidence_facts=[*edges[index]["evidence_facts"], proof])
                connected.update(pair)
                chosen.append(list(pair))
            trace.append(dict(action="grounded_group", members=sorted(members), pairs=chosen,
                              fact_owners=refs))
            break
    return [upgrades.get(i, edge) for i, edge in enumerate(edges)] if upgrades else edges


def resolve_groups(
    *,
    hypotheses,
    mapping,
    aliases,
    groups,
    edges,
    accepted,
    dimensions,
    captions,
    marks,
    readings,
    packages,
    catalog,
    proposals,
    negatives=(),
    projections=(),
):
    """Restrict changes to explicit, isolated hypotheses. Keep the normal pair compiler authoritative elsewhere."""
    trace = []
    pages = {g["group_id"]: g["page_number"] for g in groups}
    roles = {g["group_id"]: g["representation_kind"] for g in groups}
    fields = verified_fields(readings, marks)
    labels = grounded_captions(captions, readings, fields, pages)
    edges = protect_partition(edges, labels, trace, negatives)
    components = derive_detection_proof_components(
        [e for e in edges if e["relationship"] == "same_object_view"], visual_group_ids=set(pages)
    )
    owners = {v: set(g) for g in components for v in g}
    packets = {p["visual_group_id"]: p["source_facts"] for p in packages}
    dims = {endpoints(d): d for d in dimensions}
    by_page = defaultdict(list)
    for f in readings:
        by_page[f["page_number"]].append(f)
    public = {v: aliases.get(k, k) for k, v in mapping.items()}
    ids = {**mapping, **{alias: v for v, alias in public.items()}}
    tokens = {ids.get(s["group_id"]): k for k, s in catalog.items() if s["group_id"] in ids}
    members_by_group = [{mapping.get(t) for t in h["group_ids"]} for h in hypotheses]
    attached = {endpoints(e) for e in edges if e["relationship"] == "same_object_view"}
    additions = []
    def supported_pair(a, b, reason, refs):
        pair = tuple(sorted((a, b)))
        if pair in attached or owners[a] == owners[b]:
            return
        attached.add(pair)
        additions.append(dict(
            group_id_a=a, group_id_b=b, page_a=pages[a], page_b=pages[b], same_page=True,
            relationship="same_object_view", commercial_inseparability=reason,
            evidence_facts=[dict(evidence_type="explicit_document_relation", observation=reason,
                                 evidence_pages=[pages[a]], source_fact_ids=sorted(set(refs)))],
        ))

    # comparison_sets already excludes competing triangles and shared spans on
    # all three views. A group still requires the model's own hypothesis.
    from agents.detection_projections import supported_triangle
    for hint in projections:
        if not supported_triangle(hint):
            continue
        members = {ids.get(v) for v in hint["views"]}
        if (None in members or len(members) != 3 or members not in members_by_group
                or not members <= pages.keys() or {pages[v] for v in members} != {hint["page"]}
                or conflict(members, labels)
                or any(set(pair) <= members for pair in negatives)
                or any(owners[v] - members for v in members)
                or any(g & members and g - members for g in members_by_group)):
            continue
        plan, = members - {ids[v] for v in hint["calls"]}
        if roles[plan] != "plan_view" or owners[plan] == members:
            continue
        # Two projections may share a type. Distinct labels, separate
        # callouts and three complementary spans are required by supported_triangle.
        left, right = (roles[v] for v in members - {plan})
        if "plan_view" in (left, right):
            continue
        if left == right and left not in {"section", "elevation"} and not left.endswith("_elevation"):
            continue
        sources = {f["fact_id"] for f in by_page[pages[plan]]
                   if f.get("bbox") and f.get("coordinate_basis") != "unlocalized"}
        if any(not set(call[1:]) <= sources for call in hint["calls"].values()):
            continue
        for v, (_, caption, arrow) in hint["calls"].items():
            supported_pair(plan, ids[v], "Complementary spans, caption and plan callout.", [caption, arrow])
        trace.append(dict(action="complementary_projections", members=sorted(members),
                          dimensions=hint["dimensions"], calls=hint["calls"]))

    for h, members in zip(hypotheses, members_by_group):
        if (
            None in members
            or len(members) < 3
            or len({pages[v] for v in members}) != 1
            or any(g & members and g - members for g in members_by_group)
            or any(roles[t] != "presentation_render" for v in members for t in owners[v] - members)
        ):
            continue
        page = pages[min(members)]
        for row in h["evidence"]:
            cited = {mapping.get(t.removeprefix("registry_view:")) for t in row.get("source_fact_ids", [])}
            if not cited or not cited <= members or not row.get("observation", "").strip():
                continue

            def link(a, b, reason):
                pair = tuple(sorted((a, b)))
                if pair in attached:
                    return
                attached.add(pair)
                additions.append(
                    dict(
                        group_id_a=a,
                        group_id_b=b,
                        page_a=page,
                        page_b=page,
                        same_page=True,
                        relationship="same_object_view",
                        commercial_inseparability=reason,
                        evidence_facts=[
                            dict(
                                evidence_type=row["evidence_type"],
                                observation=row["observation"],
                                evidence_pages=[page],
                                source_fact_ids=[
                                    "registry_view:" + v
                                    for v in sorted(
                                        cited if row["evidence_type"] == "direct_shared_structure" else pair
                                    )
                                ],
                            )
                        ],
                    )
                )

            if (
                cited == members
                and not conflict(members, labels)
                and not any(set(p) <= members for p in negatives)
            ):
                anchor = mapping.get((row.get("structural_witness") or {}).get("witness_view_id"))
                callouts = structural_member(members, anchor, row, accepted, roles, dims, packets)
                if callouts:
                    for v in sorted(members - {anchor}):
                        link(
                            anchor,
                            v,
                            "Cited structural witness independently supported by complementary projections.",
                        )
                    trace.append(
                        dict(
                            action="supported_witness",
                            members=sorted(members),
                            anchor=anchor,
                            callouts=callouts,
                        )
                    )
            if row["evidence_type"] != "explicit_document_relation" or "group_id_a" in row:
                continue
            facades = cited & captions.keys()
            if (
                len(facades) < 2
                or len(members - facades) != 1
                or len({captions[v]["fact_id"] for v in facades}) != len(facades)
            ):
                continue
            source = next(iter(members - facades))
            if owners[source] != {source} or source not in tokens:
                continue
            numbered = conflict(facades, labels)
            if numbered:
                if (
                    not facades <= labels.keys()
                    or len({labels[v][0] for v in facades}) != 1
                    or len({captions[v]["kind"] for v in facades}) != 1
                ):
                    continue
                for a, b in combinations(sorted(facades), 2):
                    pair = (a, b)
                    dim = dims.get(pair, {})
                    if (
                        labels[a] == labels[b]
                        and captions[a]["label"] != captions[b]["label"]
                        and spans(dim)
                        and dim.get("pixel_outline", {}).get("match")
                        and not any(set(p) <= owners[a] | owners[b] for p in negatives)
                    ):
                        link(a, b, "Cited projections share one confirmed number and corroborating outlines.")
            elif owners[min(facades)] != facades:
                continue
            links = plan_links(
                source,
                facades,
                page=page,
                catalog=catalog,
                token=tokens,
                captions=captions,
                fields=fields,
                readings=by_page[page],
                packages=packets,
                roles=roles,
            )
            if not links:
                continue
            seen = {r.get("source") for r in proposals if isinstance(r, dict)}
            if any(k in seen for k, _, _, _ in links):
                trace.append(dict(action="existing_plan_decision", source=source))
                continue
            graph = derive_detection_proof_components(
                [e for e in edges + additions if e["relationship"] == "same_object_view"],
                visual_group_ids=set(pages),
            )
            if not all(
                any(set(g) == {v for v in facades if not numbered or labels[v][1] == mark} for g in graph)
                for _, _, mark, _ in links
            ):
                continue
            proposals.extend(
                dict(source=k, anchor=public[v], mark=mark, witness=" ".join(refs))
                for k, v, mark, refs in links
            )
            trace.append(
                dict(action="whole_plan", sources=sorted({link[0] for link in links}), facades=sorted(facades))
            )
    # A whole plan is a source, not a bridge. Identify all its owners before
    # proposing any links, even when the reader never grouped it with a facade.
    for page in sorted({c["page"] for c in captions.values()}):
        local = {v for v in pages if pages[v] == page and roles[v] not in
                 {"presentation_render", "isometric_technical"}}
        facades = local & captions.keys()
        numbered = conflict(facades, labels)
        # A context-only plan has no physical View ID. Only already
        # established owners can receive a reference to it.
        if numbered and local == facades and facades <= labels.keys():
            parts = [{v for v in facades if labels[v] == mark} for mark in set(labels[v] for v in facades)]
            if (len({labels[v][0] for v in facades}) != 1
                    or any(owners[min(part)] != part for part in parts)):
                continue
            options = []
            for key, row in catalog.items():
                if not is_context_plan(row) or row["page_number"] != page:
                    continue
                bounds = rectangle(row["bbox"])
                facts = [f for f in by_page[page] if near(bounds, f)]
                links = plan_links(key, facades, page=page, catalog=catalog, token={key: key},
                                   captions=captions, fields=fields, readings=by_page[page],
                                   packages={key: facts}, roles={key: row["representation_kind"]})
                if links:
                    options.append((key, links))
            if len(options) == 1:
                key, links = options[0]
                if not any(isinstance(r, dict) and r.get("source") == key for r in proposals):
                    proposals.extend(dict(source=k, anchor=public[v], mark=m, witness=" ".join(refs))
                                     for k, v, m, refs in links)
                    trace.append(dict(action="confirmed_plan_owners", source=key, facades=sorted(facades)))
            continue
        if len(facades) < 2 or len(local - facades) != 1:
            continue
        source = next(iter(local - facades))
        if numbered:
            if (not facades <= labels.keys() or len({labels[v][0] for v in facades}) != 1
                    or roles[source] not in PLAN_KINDS or owners[source] != {source}):
                continue
            parts = [{v for v in facades if labels[v] == mark} for mark in sorted({labels[v] for v in facades})]
            if any(any(owners[v] - part for v in part) or any(set(p) <= part for p in negatives)
                   or (owners[min(part)] != part and part not in members_by_group) for part in parts):
                continue
        elif owners[min(facades)] not in (facades, local) or not owners[source] <= local:
            continue
        links = plan_links(source, facades, page=page, catalog=catalog, token=tokens,
                           captions=captions, fields=fields, readings=by_page[page], packages=packets, roles=roles)
        seen = {r.get("source") for r in proposals if isinstance(r, dict)}
        if not links or any(k in seen for k, *_ in links):
            continue
        if numbered:
            for _, anchor, mark, refs in links:
                for v in sorted(facades - {anchor}):
                    if labels[v] == labels[anchor]:
                        supported_pair(anchor, v, "Numbered projections confirmed by separate plan callouts.", refs)
        proposals.extend(dict(source=k, anchor=public[v], mark=mark, witness=" ".join(refs))
                         for k, v, mark, refs in links)
        trace.append(dict(action="confirmed_plan_owners", source=source, facades=sorted(facades)))
    if additions:
        edges = protect_partition(edges + additions, labels, trace, negatives)
        components = derive_detection_proof_components(
            [e for e in edges if e["relationship"] == "same_object_view"], visual_group_ids=set(pages)
        )
        owners = {v: set(g) for g in components for v in g}
    sources = {r.get("source") for r in proposals if isinstance(r, dict) and isinstance(r.get("source"), str)}
    shared = {v for v, token in tokens.items() if token in sources or is_context_plan(catalog[token])}
    return grounded_group_edges(hypotheses, members_by_group, groups, edges, owners, packets, labels,
                                negatives, shared, trace), trace
