"""8.8 mechanical consumer for Detection 16. Never infer a replacement group."""

import json
import re
from collections import defaultdict
from itertools import combinations

from jsonschema import Draft202012Validator

from agents.membership_input import parse_answer


class Violation(ValueError):
    def __init__(self, code, detail=""):
        super().__init__(code + (" " + str(detail) if detail else ""))
        self.code = code


def check(ok, code, detail=""):
    if not ok:
        raise Violation(code, detail)


def parse(text):
    try:
        return parse_answer(text)
    except json.JSONDecodeError as err:
        code = {
            "Duplicate Membership field": "duplicate_key",
            "Non-finite Membership number": "invalid_number",
        }.get(err.msg, "json")
        raise Violation(code, err.msg) from err


def unique(xs, label):
    check(len(xs) == len(set(xs)), "duplicate_" + label)


def check_strings(value):
    if isinstance(value, str):
        check(value.strip(), "empty_string")
    elif isinstance(value, list):
        for v in value:
            check_strings(v)
    elif isinstance(value, dict):
        for v in value.values():
            check_strings(v)


def resolve_region(source, region, addr):
    if region is None:
        return None
    if isinstance(region, list):
        check(len(region) == 4 and all(type(x) is int for x in region), "region_shape")
        x, y, r, b = region
        check(0 <= x < r <= 1000 and 0 <= y < b <= 1000, "region_bounds")
        check(source in addr["frames"], "no_source_frame")
        l, t, z, w = addr["frames"][source]
        a, c = (z - l) / 1000, (w - t) / 1000
        return {
            "region": region,
            "page_box": [
                round(v, 3) for v in (l + x * a, t + y * c, l + r * a, t + b * c)
            ],
        }
    matches = []
    for text, fid in addr["readings"][source]:
        if region in text:
            # Overlapping matches are ambiguous too, e.g. "22" in "222".
            check(
                text.find(region) == text.rfind(region),
                "ambiguous_text_fragment",
                source,
            )
            matches.append(fid)
    check(matches, "unavailable_text_fragment", source)
    check(len(matches) == 1, "ambiguous_text_fragment", source)
    return {"region": region, "fact_ids": matches}


def rid(spec):
    return spec if isinstance(spec, str) else spec["source_id"]


class Compiler:
    def __init__(self, index, schema, addresses):
        Draft202012Validator.check_schema(schema)
        self.validator = Draft202012Validator(schema)
        self.index = index
        self.addr = addresses
        self.full = addresses["inverse"]
        check(
            set(self.full) == set(index["islands"] + index["notes"]), "source_catalog"
        )
        unique(list(self.full.values()), "full_id")
        keys = list(index["pairs"])
        node = schema["properties"]["pair_decisions"]
        check(node["type"] == "array", "schema_worklist")
        if keys:
            check(
                node["items"] == {"$ref": "#/$defs/decision"}
                and schema["$defs"]["pair_id"].get("enum") == keys
                and "pair_id" in schema["$defs"]["decision"]["required"]
                and schema["$defs"]["decision"]["properties"]["pair_id"] == {"$ref": "#/$defs/pair_id"},
                "schema_worklist",
            )
        check(schema["$defs"]["island_id"]["enum"] == index["islands"], "schema_roster")
        if index["notes"]:
            check(
                schema["$defs"]["source_id"]["enum"]
                == index["islands"] + index["notes"],
                "schema_notes",
            )
        unique([tuple(sorted(e)) for e in index["pairs"].values()], "edge")
        for k, (a, b) in index["pairs"].items():
            check(
                a != b and a in index["islands"] and b in index["islands"],
                "endpoint",
                k,
            )
            check(
                k.startswith("Q")
                if a.split(".")[0] == b.split(".")[0]
                else k.startswith("X"),
                "sheet_scope",
                k,
            )

    def compile(self, text):
        return self.compile_payload(parse(text))

    def compile_payload(self, out, *, assemblies=None):
        error = next(self.validator.iter_errors(out), None)
        if error is not None:
            raise Violation("schema", error.json_path + " / " + str(error.validator))
        check_strings(out)
        pairs = self.index["pairs"]
        rows = out["pair_decisions"]
        check(pairs or not rows, "pair_coverage", "empty queue")
        # Preserve the raw reply for diagnostics. Index only after checking each ID.
        decisions = {}
        for row in rows:
            key = row["pair_id"]
            check(key not in decisions, "duplicate_pair_id", key)
            decisions[key] = {k: v for k, v in row.items() if k != "pair_id"}
        missing = pairs.keys() - decisions.keys()
        check(not missing, "pair_coverage", sorted(missing))
        ids = [v["item_id"] for v in out["items"]]
        unique(ids, "item")
        if assemblies is not None:
            check(set(ids) == assemblies.keys(), "assembly_roster")
        check(
            all(re.fullmatch(r"I[0-9]{2,}", i) and int(i[1:]) > 0 for i in ids),
            "item_id",
        )
        unique([int(i[1:]) for i in ids], "item_number")
        full = self.full
        proof = {}
        direct = {}
        same = {}
        incompatible = set()
        for k, (a, b) in pairs.items():
            d = decisions[k]
            verdict = d["verdict"]
            unique(d["criteria"], "criterion")
            unique(d["refs"], "witness")
            check(d["criteria"] or verdict == "no_direct_link", "missing_criterion", k)
            check({a, b}.isdisjoint(d["refs"]), "endpoint_as_witness", k)
            if verdict == "same_item":
                same[k] = (a, b)
            elif verdict == "incompatible":
                incompatible.add(frozenset((a, b)))
            elif verdict == "a_supports_b":
                direct[k] = (a, b)
            elif verdict == "b_supports_a":
                direct[k] = (b, a)
            proof[k] = dict(d, endpoints=[full[a], full[b]], refs=[full[u] for u in d["refs"]])
        groups = {}
        owners = defaultdict(set)
        technical = defaultdict(list)
        uses = defaultdict(list)
        group_links = set()
        single = []
        items = []
        for row in out["items"]:
            i = row["item_id"]
            vs = [rid(e) for e in row["technical_views"]]
            check(vs, "empty_item", i)
            if assemblies is not None:
                # Multiple disjoint occurrences of the same source belong to a single logical view.
                # Compare the full set with the original, normalized claims before collapsing IDs.
                expected = sorted((r["view"], tuple(r["region"])) for r in assemblies[i].get("regions", ()))
                actual = sorted((rid(v), tuple(v["region"])) for v in row["technical_views"] if isinstance(v, dict))
                check(expected == actual, "assembly_regions", i)
                vs = list(dict.fromkeys(vs))
            else:
                unique(vs, "view")
            unique(row["pair_refs"], "pair_ref")
            group = set(vs)
            groups[i] = group
            adjacency = {u: set() for u in vs}
            for k in row["pair_refs"]:
                check(k in same, "wrong_identity_verdict", k)
                a, b = same[k]
                check({a, b} <= group, "identity_target", k)
                check(k not in group_links, "reused_identity", k)
                group_links.add(k)
                adjacency[a].add(b)
                adjacency[b].add(a)
            seen = {vs[0]}
            stack = [vs[0]]
            while stack:
                for v in adjacency[stack.pop()] - seen:
                    seen.add(v)
                    stack.append(v)
            if assemblies is None:
                check(seen == group, "unproven_group", i)
            else:
                proposal = assemblies[i]
                check(
                    vs == proposal["views"] and proposal["basis"] == row["basis"] and proposal["criteria"],
                    "assembly_evidence",
                    i,
                )
                opts = proposal["options"]
                parts = {u: j for j, part in enumerate(opts) for u in part}
                check(
                    len(parts) == sum(map(len, opts))
                    and parts.keys() <= group
                    and all(opts)
                    and len(opts) != 1,
                    "assembly_options",
                )
                for token in row["pair_refs"]:
                    left, right = same[token]
                    check(
                        left not in parts or right not in parts or parts[left] == parts[right],
                        "cross_option_link",
                        token,
                    )
            check(
                all(frozenset(e) not in incompatible for e in combinations(vs, 2)),
                "conflicting_group",
                i,
            )
            if len(vs) == 1:
                single.append(full[vs[0]])
            members = []
            for spec in row["technical_views"]:
                u = rid(spec)
                part = None if isinstance(spec, str) else spec["region"]
                geometry = resolve_region(u, part, self.addr)
                previous = technical[u]
                check(
                    not previous or (part and all(p and p != part for p in previous)),
                    "duplicate_technical_owner",
                    u,
                )
                previous.append(part)
                owners[u].add(i)
                members.append({"source_id": full[u], "location": geometry})
            items.append(
                dict(
                    item_id=i,
                    technical_views=members,
                    pair_refs=row["pair_refs"],
                    basis=row["basis"],
                    supporting_evidence=[],
                    annotations=[],
                )
            )
            if assemblies is not None:
                items[-1].update(
                    options=[[full[v] for v in part] for part in opts],
                    criteria=proposal["criteria"],
                    witnesses=[full[v] for v in proposal["witnesses"]],
                )
        check(set(same) == group_links, "unused_identity")
        for key, (u, v) in direct.items():
            check(v in technical and u != v, "support_target", key)
        known = set()
        annotation_uses = defaultdict(list)
        for row, item in zip(out["items"], items, strict=True):
            i = item["item_id"]
            group = groups[i]
            for slot in ("supporting_evidence", "annotations"):
                for claim in row[slot]:
                    p = claim.get("pair_id")
                    if p is not None:
                        check(p in direct, "wrong_support_verdict", p)
                        u, v = direct[p]
                        check(v in group, "wrong_support_direction_or_owner", p)
                    else:
                        u = claim["source_id"]
                        check(
                            not any(u == a and b in group for a, b in direct.values()),
                            "repeat_direct_evidence",
                            u,
                        )
                    region = claim.get("region")
                    check(
                        u not in technical or region is not None,
                        "unscoped_reuse_of_view",
                        u,
                    )
                    check(
                        all(frozenset((u, v)) not in incompatible for v in group),
                        "conflicting_use",
                        u,
                    )
                    key = (i, u, json.dumps(region, ensure_ascii=False))
                    check(key not in known, "duplicate_use", u)
                    known.add(key)
                    for prior in uses[u]:
                        if prior["item_id"] == i:
                            check(
                                region is not None and prior["location"] is not None,
                                "whole_partial_overlap",
                                u,
                            )
                    scope = claim.get("scope", "whole")
                    location = resolve_region(u, region, self.addr)
                    if slot == "annotations":
                        annotation_uses[u, json.dumps(region)].append((scope, i))
                    owners[u].add(i)
                    new = {"source_id": full[u], "scope": scope, "location": location}
                    if p:
                        new.update(pair_id=p, target_id=full[direct[p][1]])
                    else:
                        new["basis"] = claim["basis"]
                    item[slot].append(new)
                    uses[u].append(dict(new, item_id=i, kind=slot))
        for k, (u, v) in direct.items():
            check(
                any(
                    claim.get("pair_id") and v in groups[claim["item_id"]]
                    for claim in uses[u]
                ),
                "missing_direct_use",
                k,
            )
        for (u, _), values in annotation_uses.items():
            scopes = {s for s, i in values}
            check(len(scopes) == 1, "mixed_annotation_scopes", u)
            if "shared" in scopes:
                check(len(values) > 1, "shared_without_other_owner", u)
            if "item" in scopes:
                check(len(values) == 1, "repeated_item_note", u)
        exclusions = {}
        for row in out["unrelated"]:
            u = row["source_id"]
            check(u not in exclusions and not owners.get(u), "overlapping_exclusion", u)
            exclusions[u] = row["reason"]
        reviews = []
        disputed = set()
        reviewed = set()
        for issue in out["review_required"]:
            ids = issue["affected_ids"]
            unique(ids, "affected_id")
            check(ids and not set(ids) & exclusions.keys(), "review_scope")
            variants = {v.strip().casefold() for v in issue["alternatives"]}
            check(
                len(variants) >= 2 and len(variants) == len(issue["alternatives"]),
                "alternatives",
            )
            ident = (tuple(sorted(ids)), issue["question"].strip().casefold())
            check(ident not in reviewed, "duplicate_review")
            reviewed.add(ident)
            disputed.update(ids)
            reviews.append(dict(issue, affected_ids=[full[u] for u in ids]))
        missing = set(full) - owners.keys() - exclusions.keys() - disputed
        check(not missing, "unaccounted_source", sorted(missing))
        status = {
            full[u]: (
                "Member"
                if owners.get(u)
                else "Unrelated"
                if u in exclusions
                else "Need Review"
            )
            for u in full
        }
        shared = {full[u]: sorted(o) for u, o in owners.items() if len(o) > 1}
        return dict(
            items=items,
            pair_decisions=proof,
            shared_sources=shared,
            original_labels={
                full[u]: {"type": v[0], "role": v[1]}
                for u, v in self.addr.get("labels", {}).items()
            },
            island_statuses={full[u]: status[full[u]] for u in self.index["islands"]},
            note_statuses={full[u]: status[full[u]] for u in self.index["notes"]},
            single_view_ids=single,
            unrelated={full[u]: s for u, s in exclusions.items()},
            review_required=reviews,
            coverage=dict(
                expected_pairs=len(pairs),
                answered_pairs=len(proof),
                islands=len(self.index["islands"]),
                independent_notes=len(self.index["notes"]),
                accounted=len(status),
                pending=sum(v == "Need Review" for v in status.values()),
                questions=len(reviews),
                review_sources=len(disputed),
            ),
        )
