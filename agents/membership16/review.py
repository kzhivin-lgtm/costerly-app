"""Scope provider mistakes to issued IDs. The internal 8.8 compiler remains strict."""

from collections import Counter, defaultdict
from copy import deepcopy

from jsonschema import Draft202012Validator

from . import recipes, structure
from .output import Violation, check, check_strings, resolve_region


def envelope(reply, schema):
    # Without the task envelope there is no reliable interpretation of the rows.
    fields = schema["properties"].keys()
    check(isinstance(reply, dict) and reply.keys() == fields
          and all(isinstance(reply[k], list) for k in fields), "reply_schema")


def strings(value):
    return [u for u in value if isinstance(u, str)] if isinstance(value, list) else []


def valid(row, validator):
    if not validator.is_valid(row):
        return False
    try:
        check_strings(row)
    except Violation:
        return False
    return True


class Review:
    """Only representable questions enter the compiler. Retain the original answers separately."""

    def __init__(self, assembly):
        self.a = assembly
        self.questions = []
        self.details = {}
        self.unmapped = []

    def ask(self, code, ids, *, scope="island", owners=(), pairs=(), question=None, alternatives=None):
        ids = self.a.order_views(set(ids) & self.a.full.keys() - self.a.admin)
        if not ids:
            self.unmapped.append(code)
            return
        if question is None:
            if scope == "item":
                question = "Which technical views form this product?"
                alternatives = ["keep the proposed group", "revise the product boundary"]
            else:
                question = "How should this source be used?"
                alternatives = ["assign the verified portion", "leave it outside the product"]
            question = code + ". " + question
        key = (tuple(ids), question.strip().casefold())
        if key not in self.details:
            self.questions.append(dict(affected_ids=ids, question=question, alternatives=alternatives))
            self.details[key] = dict(reason=code, scope=scope, item_ids=[], pair_ids=[])
        row = self.details[key]
        row["item_ids"] = sorted(set(row["item_ids"]).union(owners))
        row["pair_ids"] = sorted(set(row["pair_ids"]).union(pairs))

    def unknown(self, code):
        # Never manufacture a source for an unissued ID. The original row is in observations.
        self.unmapped.append(code)

    def questions_from(self, rows, *, technical):
        validator = Draft202012Validator(recipes.QUESTION)
        eligible = self.a.full.keys() - self.a.admin if technical else set(self.a.targets)
        for row in rows:
            ids = strings(row.get("affected_ids")) if isinstance(row, dict) else []
            known = set(ids) & eligible
            if not known:
                self.unknown("unissued_question")
                continue
            if (not valid(row, validator) or len(known) != len(ids)
                    or len(set(x.strip().casefold() for x in row["alternatives"])) != len(row["alternatives"])
                    or len(row["alternatives"]) < 2):
                self.ask("invalid_question", known)
                continue
            self.ask("technical_question" if technical else "ownership_question", known,
                     question=row["question"], alternatives=row["alternatives"])

    def technical(self, reply):
        envelope(reply, recipes.TECHNICAL)
        self.questions_from(reply["uncertain"], technical=True)
        groups = []
        allowed = self.a.catalog.keys() - self.a.admin
        validator = Draft202012Validator(recipes.GROUP)
        for row in reply["groups"]:
            views = strings(row.get("views")) if isinstance(row, dict) else []
            known = set(views) & allowed
            if not known:
                self.unknown("empty_group" if not views else "unissued_view")
                continue
            if not valid(row, validator) or not row["criteria"]:
                self.ask("invalid_group", known, scope="item")
                continue
            proposal = deepcopy(row)
            if set(views) != known:
                self.ask("unissued_view", known, scope="item")
            if len(set(views)) != len(views):
                self.ask("duplicate_view", known, scope="item")
            proposal["views"] = self.a.order_views(known)
            for field in ("witnesses", "criteria"):
                if len(set(row[field])) != len(row[field]):
                    self.ask("duplicate_" + field, known, scope="item")
                proposal[field] = list(dict.fromkeys(row[field]))
            if set(row["witnesses"]) - self.a.catalog.keys():
                self.ask("unissued_witness", known, scope="item")
                proposal["witnesses"] = self.a.order_views(set(row["witnesses"]) & self.a.catalog.keys())
            groups.append(proposal)

        support = strings(reply["support_only"])
        if len(support) != len(reply["support_only"]) or set(support) - allowed:
            self.unknown("unissued_support")
        counts = Counter([v for g in groups for v in g["views"]] + support)
        disputed = {v for v, n in counts.items() if n > 1 and v in allowed}
        for v in self.a.order_views(disputed):
            self.ask("conflicting_view", [v])
        for group in groups:
            group["views"] = [v for v in group["views"] if v not in disputed]
        assigned = set(counts)
        held = {v for q in self.questions for v in q["affected_ids"]}
        for v in self.a.order_views(set(self.a.tech) - assigned - held):
            self.ask("missing_view", [v])
        # An explicit doubt about a target takes precedence over a support-only vote.
        support = self.a.order_views((set(support) & allowed) - held - disputed)
        return dict(groups=[g for g in groups if g["views"]], support_only=support, uncertain=self.questions)

    def options(self, members, parts):
        if len(parts) == 1 and sorted(parts[0]) == sorted(members):
            self.a.reports.setdefault("single_option_claims", []).append(members)
        flat = [v for part in parts for v in part]
        error = None
        if (len(parts) == 1 or not all(parts) or len(set(flat)) != len(flat)
                or not set(flat) <= set(members)):
            error = "invalid_options"
        inferred = self.a.partitions(members)
        if inferred and not error:
            if parts and set(map(frozenset, parts)) != set(map(frozenset, inferred)):
                error = "different_options"
            elif not parts:
                self.a.reports.setdefault("recovered_options", []).append(inferred)
                parts = inferred
        option = {v: j for j, p in enumerate(parts) for v in p}
        conflicts = []
        for k in sorted(self.a.limits):
            a, b = self.a.idx["pairs"][k]
            if a in members and b in members and (a not in option or b not in option or option[a] == option[b]):
                conflicts.append(k)
        for k in sorted(self.a.complementary):
            a, b = self.a.idx["pairs"][k]
            if a in option and b in option and option[a] != option[b]:
                conflicts.append(k)
                error = "section_across_options"
        if error or conflicts:
            code = error or "unresolved_partition"
            self.ask(code, members, scope="item", pairs=conflicts,
                     question=code + ". Which views belong to each alternative?",
                     alternatives=["separate options of one product", "independent products"])
            # Keep the draft set, withhold all internal identity edges, including indirect bridges.
            self.a.unresolved.update(members)
            return []
        return parts

    def ownership(self, reply):
        a = self.a
        schema = recipes.ownership_schema(a.targets, list(a.groups))
        envelope(reply, schema)
        self.questions_from(reply["uncertain"], technical=False)
        validator = Draft202012Validator(schema["properties"]["assignments"]["items"])
        by_source = defaultdict(list)
        for row in reply["assignments"]:
            s = row.get("source") if isinstance(row, dict) else None
            if not isinstance(s, str) or s not in a.targets:
                if isinstance(s, str) and s in a.full and s not in a.admin:
                    self.ask("unexpected_assignment", [s])
                else:
                    self.unknown("unexpected_assignment")
                continue
            by_source[s].append(row)

        result = []
        for s in a.targets:
            rows = by_source[s]
            if not rows:
                if not any(s in q["affected_ids"] for q in self.questions):
                    self.ask("missing_ownership", [s])
                continue
            recipients = {i for r in rows for i in strings(r.get("owners")) if i in a.groups}
            if any(r.get("kind") == "unrelated" for r in rows):
                if len(rows) != 1 or any(s in q["affected_ids"] for q in self.questions):
                    self.ask("overlapping_exclusion", [s], owners=recipients)
                elif "owners" in rows[0] or "region" in rows[0]:
                    self.ask("owned_exclusion", [s], owners=recipients)
                elif not valid(rows[0], validator):
                    self.ask("invalid_exclusion", [s])
                else:
                    result.append(rows[0])
                continue
            uses = []
            for row in rows:
                try:
                    check(valid(row, validator), "invalid_assignment")
                    owners = row["owners"]
                    check(owners, "empty_owners")
                    check(not any(structure.foreign_without_reference(a, s, i) for i in owners),
                          "unverified_cross_sheet")
                    check(len(set(owners)) == len(owners), "duplicate_owner")
                    check(row["kind"] != "shared" or len(owners) > 1, "shared_without_other_owner")
                    check(row["kind"] != "item" or len(owners) == 1, "repeated_item_note")
                    region = row.get("region")
                    resolve_region(s, region, a.addr)
                except Violation as error:
                    self.ask(error.code, [s], owners=recipients)
                    continue
                uses.append(row)
            # A whole assignment and a portion cannot both determine who gets that portion.
            # Disjoint, independently addressed uses of the same crop remain usable.
            whole = any("region" not in row for row in rows)
            repeated = Counter(str(r.get("region")) for r in uses)
            for row in uses:
                if whole and len(rows) > 1 and any("region" in r for r in rows):
                    self.ask("whole_partial_overlap", [s], owners=recipients)
                elif repeated[str(row.get("region"))] > 1:
                    self.ask("duplicate_use", [s], owners=recipients)
                else:
                    result.append(row)
        return dict(assignments=result, uncertain=[])

    def receipt(self):
        a = self.a
        rows = []
        for q in self.questions:
            ids = q["affected_ids"]
            detail = self.details[tuple(ids), q["question"].strip().casefold()]
            item_ids = set(detail["item_ids"]) | {a.owner[u] for u in ids if u in a.owner}
            scope = detail["scope"]
            if detail["reason"] == "technical_question" and item_ids:
                scope = "item"
            rows.append(dict(detail, scope=scope, item_ids=sorted(item_ids)))
        a.reports["review_context"] = rows
        if self.unmapped:
            a.reports["unmapped_observations"] = self.unmapped
