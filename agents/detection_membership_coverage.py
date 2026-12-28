"""Accounting for every technical view without inferring ownership from omissions."""
from observability import model_calls
from agents.detection_version import DETECTION_1117
from collections import Counter
from copy import deepcopy

import json

from agents.detection_local_context import local_lines
from agents.schemas.detection_registry_schema import requires_technical_attachment

FIELDS = ("standalone_view_ids", "uncertain_view_ids")
PENDING = {"missing", "uncertain", "conflict", "unsupported"}
RULE = """Account for each listed technical View exactly once. Include it in a supported
object_hypothesis, or copy its exact ID into standalone_view_ids (independent item)
or uncertain_view_ids (insufficient evidence). Omit neither independent nor uncertain
Views. Both arrays are required, empty if unused. Never group to fill a gap.
Do not make hypotheses for presentation renders or shared context.
Technical IDs: """


def add_contract(request, ids):
    # Exact IDs are checked locally. No per-view branches or duplicated enums.
    schema = request["output_config"]["format"]["schema"]
    for key in FIELDS:
        schema["properties"][key] = {"type": "array", "items": {"type": "string"}}
        schema["required"].append(key)
    request["system"][0]["text"] = request["system"][0]["text"].replace("Omit standalone Views. ", "") + "\n\n" + RULE + ", ".join(ids)


def classify(views, canonical, components, payload):
    """Actual ownership takes precedence. A rejected proposal cannot close a gap."""
    owned = {v for group in components if len(group) > 1 for v in group}
    ids = {v for v, (_, role) in views.items() if not requires_technical_attachment(role)}
    counts = []
    invalid = 0
    for field in FIELDS:
        rows = payload.get(field, [])
        if not isinstance(rows, list):
            invalid += 1
            rows = []
        counts.append(Counter(v for v in rows if isinstance(v, str) and v in ids))
        invalid += len(rows) - sum(counts[-1].values())
    standalone, uncertain = counts
    proposed = {v for h in payload.get("object_hypotheses", []) if h.get("evidence") for v in h["group_ids"]}
    status, conflicts = {}, []
    for v in sorted(ids):
        n = standalone[v] + uncertain[v]
        conflict = n > 1 or (n and v in proposed)
        if conflict:
            conflicts.append(v)
        if canonical.get(v) in owned:
            status[v] = "grouped"
        elif conflict:
            status[v] = "conflict"
        elif standalone[v]:
            status[v] = "standalone"
        elif uncertain[v]:
            status[v] = "uncertain"
        else:
            status[v] = "unsupported" if v in proposed else "missing"
    return dict(status=status, conflicts=conflicts, invalid_ids=invalid)


def nominate(status, questions, usage, canonical, views):
    """Use the existing question inventory, never an all-pairs scan."""
    gaps = {v for v, state in status.items() if state in PENDING}
    pairs = {pair for questions_on_page in questions.values() for pair in questions_on_page
             if gaps.intersection(pair)}
    reverse = {canonical[v]: v for v in status if v in canonical}
    cross = {frozenset((row["a"], row["b"])) for row in
             (usage.get("cross_sheet_review") or {}).get("pairs", [])
             if row.get("response_status") in {"missing", "duplicate"}}
    for row in usage["dimension_graph_audit"]["dimension_similarity_candidates"]:
        if row.get("dimension_similarity_score", 0) < 95:
            continue
        a, b = (reverse.get(row[k]) for k in ("group_id_a", "group_id_b"))
        if (a and b and a != b and gaps.intersection((a, b)) and
                (views[a][0] == views[b][0] or frozenset((canonical[a], canonical[b])) in cross)):
            pairs.add(tuple(sorted((a, b))))
    return sorted(pairs)


def target_ids(status, pairs, hypotheses, views):
    """Retain the rest of an unproven projection set. Never expand transitively."""
    pending = {v for v, result in status.items() if result in PENDING}
    targets = pending.intersection(v for pair in pairs for v in pair)
    for group in hypotheses:
        members = set(group["group_ids"])
        if not group.get("evidence") or not members <= status.keys():
            continue
        for a, b in pairs:
            if a in members and b in members:
                pages = {views[a][0], views[b][0]}
                targets.update(v for v in members & pending if views[v][0] in pages)
    return targets


# Soft packing budget for independent follow-ups. A connected set is never cut.
RECOVERY_VIEW_BUDGET = 14


def recovery_plan(status, questions, usage, canonical, views, queue, hypotheses, components):
    """An independent label alone cannot close a strong unresolved projection set."""
    reverse = {canonical[v]: v for v in status if v in canonical}
    proposed = {v for h in hypotheses if h.get("evidence") for v in h["group_ids"]}
    free = {v for v in status if status[v] != "grouped" and v not in proposed}
    counts = Counter(views[v][0] for v in free)
    reopened = set()
    strong_pages = set()
    for row in usage["dimension_graph_audit"]["dimension_similarity_candidates"]:
        a, b = (reverse.get(row[k]) for k in ("group_id_a", "group_id_b"))
        if (a not in free or b not in free or a == b or views[a][0] != views[b][0]
                or row.get("dimension_similarity_score", 0) < 95 or frozenset((a, b)) not in queue):
            continue
        # An isolated pair already has its own comparison path.
        if counts[views[a][0]] > 2:
            strong_pages.add(views[a][0])
            reopened.update(v for v in (a, b) if status[v] == "standalone")
    pending = {v: "uncertain" if v in reopened else s for v, s in status.items()}
    pairs = nominate(pending, questions, usage, canonical, views)
    # Recover isolated uncertain projections that received no local question.
    # Only use issued same-sheet comparisons. Never reopen an independent owner
    # or infer ownership from the fact that these views share a sheet.
    if not DETECTION_1117:
        isolated = {v for v, state in pending.items() if state in PENDING}
        isolated.difference_update(v for pair in pairs for v in pair)
        extra = set()
        for edge in queue:
            if len(edge) != 2 or not isolated.intersection(edge) or not edge <= status.keys():
                continue
            a, b = sorted(edge)
            if views[a][0] == views[b][0] and all(pending[v] != "standalone" for v in edge):
                extra.add((a, b))
        pairs = sorted(set(pairs) | extra)
    targets = target_ids(pending, pairs, hypotheses, views)
    # Use the same local context for an uncertain set as for a reopened one.
    # A strong pair nominates views for inspection, never for automatic ownership.
    reopened_pages = {views[v][0] for v in reopened}
    targets.update(v for v in free if views[v][0] in strong_pages
                   and (status[v] in PENDING or views[v][0] in reopened_pages))
    return reopened, recovery_batches(pairs, targets, views, canonical, components)


def recovery_batches(pairs, targets, views, canonical, components):
    """Keep pages joined by a question or the same confirmed owner together."""
    if not pairs:
        return []
    ids = targets.union(v for pair in pairs for v in pair)
    page = {v: views[v][0] for v in ids}
    adjacent = {p: set() for p in page.values()}
    for a, b in pairs:
        adjacent[page[a]].add(page[b])
        adjacent[page[b]].add(page[a])
    by_id = {canonical[v]: page[v] for v in ids}
    for group in components:
        linked = {by_id[v] for v in group if v in by_id}
        for p in linked:
            adjacent[p].update(linked)

    # Prioritize explicit complementary projections over ambiguous repetitions.
    complementary = {page[a] for a, b in pairs if views[a][1] != views[b][1]
                     and "unknown" not in (views[a][1], views[b][1])}
    batches = []
    seen = set()
    batch = set()
    for first in sorted(adjacent, key=lambda p: (p not in complementary, p)):
        if first in seen:
            continue
        pages = set()
        stack = [first]
        while stack:
            p = stack.pop()
            if p not in pages:
                pages.add(p)
                stack.extend(adjacent[p] - pages)
        seen.update(pages)
        block = {v for v in ids if page[v] in pages}
        if batch and len(batch) + len(block) > RECOVERY_VIEW_BUDGET:
            batches.append(batch)
            batch = set()
        batch.update(block)
    batches.append(batch)
    return [([pair for pair in pairs if pair[0] in block], targets & block) for block in batches]


def recovery_request(request, pairs, views, canonical, components, target):
    """One scoped read. Include entire confirmed groups as immutable context."""
    from agents.detection_ordinary_membership import IMAGE_PAGE, VIEW_IMAGE_LABEL, VIEW_ROW, CONTEXT_ROW, QUEUE_ROW
    scope = set(target) | {v for pair in pairs for v in pair}
    touched = {canonical[v] for v in scope}
    context = [sorted(v for v in views if canonical.get(v) in group)
               for group in components if len(group) > 1 and touched.intersection(group)]
    scope.update(v for group in context for v in group)
    pages = {views[v][0] for v in scope}
    prepared = deepcopy(request)
    content = prepared["messages"][0]["content"]
    filtered = []
    for label, image in zip(content[:-1:2], content[1:-1:2], strict=True):
        page = IMAGE_PAGE.search(label["text"])
        view = VIEW_IMAGE_LABEL.fullmatch(label["text"])
        if page and int(page[1]) in pages and (not view or view[1] in scope):
            filtered.extend((label, image))
    if not filtered:
        raise ValueError("No image for unresolved technical views")
    lines = []
    if DETECTION_1117:
        for line in content[-1]["text"].splitlines():
            if (m := VIEW_ROW.match(line)) and m[1] not in scope:
                continue
            if (m := CONTEXT_ROW.match(line)) and int(m[1]) not in pages:
                continue
            if (m := QUEUE_ROW.fullmatch(line)) and not set(m.groups()) <= scope:
                continue
            lines.append(line)
    else:
        for line in local_lines(content[-1]["text"], pages, views):
            if (m := VIEW_ROW.match(line)) and m[1] not in scope:
                continue
            if (m := CONTEXT_ROW.match(line)) and int(m[1]) not in pages:
                continue
            if (m := QUEUE_ROW.fullmatch(line)) and not set(m.groups()) <= scope:
                continue
            lines.append(line)
    lines.extend(["Unresolved comparisons (candidates only): " + json.dumps(pairs),
                  "Confirmed groups, do not split or join them: " + json.dumps(context)])
    prepared["messages"][0]["content"] = [*filtered, dict(type="text", text="\n".join(lines))]
    prompt = prepared["system"][0]["text"].partition(RULE)[0]
    prepared["system"][0]["text"] = (prompt + "Only resolve the targets below. Consider their complete "
        "assembly. The previous pass did not establish ownership. Compare the actual drawings. "
        "Where possible cite two independent observations per link, with both exact endpoint IDs. "
        "Other IDs are context only and may be cited as supporting members.\n" + RULE + ", ".join(sorted(target)))
    return prepared, scope, sorted(pages)


@model_calls.operation("membership.coverage")
def read_once(adapter, request, pages, calls, receipt):
    model_calls.bind(pages=pages)
    with adapter.get_anthropic_client().with_options(max_retries=0) as client:
        response, timing = adapter.create_claude_message_streamed(client, **request)
    content = request["messages"][0]["content"]
    summary = adapter.summarize_detection_provider_call(
        response=response, diagnostics=timing, requested_model=request["model"],
        prompt_characters=len(request["system"][0]["text"]), context_characters=len(content[-1]["text"]),
        image_count=(len(content)-1)//2,
        image_bytes=sum(len(block["source"]["data"])*3//4 for block in content if block["type"] == "image"),
    )
    calls.append(dict(stage="membership_coverage", pages=pages, **summary))
    receipt["stop_reason"] = response.stop_reason
    text = adapter.extract_text_from_claude_response(response)
    try:
        if response.stop_reason != "end_turn":
            raise ValueError("Incomplete coverage response")
        answer = json.loads(text)
        if not isinstance(answer, dict) or not isinstance(answer.get("object_hypotheses"), list):
            raise ValueError("Invalid coverage response")
        if any(not isinstance(answer.get(field, []), list) for field in FIELDS):
            raise ValueError("Invalid coverage statuses")
    except ValueError as exc:
        receipt.update(rejected_text=text, reason=str(exc)[:240])
        raise
    return answer


def proposal_error(group, targets, scope, pairs):
    ids = group.get("group_ids") if isinstance(group, dict) else None
    if not isinstance(ids, list) or not all(isinstance(v, str) for v in ids):
        return "invalid group IDs"
    members = set(ids)
    if not members <= scope:
        return "outside scope"
    if not members.intersection(targets):
        return "no target"
    if not group.get("evidence"):
        return "missing evidence"
    if not any(set(pair) <= members for pair in pairs):
        return "no issued comparison"
    return None


def _combine_confirmation(previous, group):
    """Keep the original root and add only newly grounded observations."""
    members = set(previous["group_ids"])

    def support(fact):
        refs = {v.removeprefix("registry_view:") for v in fact["source_fact_ids"]}
        return refs & members, refs - members, " ".join(fact["observation"].casefold().split())

    seen = [support(f) for f in previous["evidence"]]
    for fact in group["evidence"]:
        views, extra, text = support(fact)
        if len(views) < 2 or not text:
            continue
        # Neither a paraphrase nor another evidence type citing the same
        # inscription is an independent vote. A newly grounded pair is useful.
        if any(views <= old and (text == wording or extra & refs or
                                 (not extra and views == old and not refs))
               for old, refs, wording in seen):
            continue
        previous["evidence"].append(deepcopy(fact))
        seen.append((views, extra, text))


def supplement(payload, answer, targets, scope, pairs):
    """Only accept in-scope additions anchored to an issued comparison."""
    combined = deepcopy(payload)
    # An unanswered follow-up must not erase a previous explicit uncertainty.
    addressed = {v for field in FIELDS for v in answer.get(field, []) if isinstance(v, str)}
    for field in FIELDS:
        old = payload.get(field, [])
        new = answer.get(field, [])
        combined[field] = ([v for v in old if isinstance(v, str) and v not in targets.intersection(addressed)] +
                           [v for v in new if isinstance(v, str) and v in targets])
    for group in answer["object_hypotheses"]:
        if not proposal_error(group, targets, scope, pairs):
            members = set(group["group_ids"])
            for field in FIELDS:
                combined[field] = [v for v in combined[field] if v not in (members & targets) - addressed]
            if DETECTION_1117:
                combined["object_hypotheses"].append(group)
            else:
                previous = next((h for h in combined["object_hypotheses"]
                                 if set(h["group_ids"]) == members), None)
                if previous is None:
                    combined["object_hypotheses"].append(deepcopy(group))
                elif (len(members) == len(group["group_ids"]) and
                      not members.intersection(addressed) and group.get("hypothesis_reason")):
                    _combine_confirmation(previous, group)
    return combined


def retain_open_questions(questions, components, canonical):
    """Drop only comparisons already proved in the same technical component.

    A coverage reply cannot express plan references. Even two standalone
    declarations do not resolve whether a view is a source for the other.
    """
    owners = {v: i for i, group in enumerate(components) for v in group}
    remaining = {}
    for page, rows in questions.items():
        for pair, reason in rows.items():
            a, b = (canonical[v] for v in pair)
            if a not in owners or owners[a] != owners.get(b):
                remaining.setdefault(page, {})[pair] = reason
    return remaining


def extension_error(before, after, targets, *, pending=None, pages=None):
    """A local addition may grow one owner, never merge owners or split one."""
    old = {v: i for i, group in enumerate(before) for v in group}
    new = {v: i for i, group in enumerate(after) for v in group}
    if old.keys() != new.keys() or sum(map(len, after)) != len(new):
        return "technical inventory changed"
    if any(len({new[v] for v in group}) != 1 for group in before):
        return "confirmed group split"
    for group in after:
        owners = {old[v] for v in group}
        if len(owners) <= 1:
            continue
        active = targets.intersection(group)
        if not active:
            return "unrelated group changed"
        # A measurement can complete a local set beyond the direct question.
        # Only unresolved singletons on an actual target's sheet are eligible.
        local = {pages[v] for v in active} if pages else set()
        eligible = set(active)
        if pending and pages:
            eligible.update(v for v in group if v in pending and pages[v] in local)
        protected = {old[v] for v in group if len(before[old[v]]) > 1 or v not in eligible}
        if len(protected) > 1:
            return "independent owners joined"
    return None


def safe_extension(before, after, targets, **kwargs):
    return extension_error(before, after, targets, **kwargs) is None


def independent_proposals(groups, components, canonical):
    """Keep overlapping hypotheses and references to the same owner together."""
    owner = {v: i for i, component in enumerate(components) for v in component}
    blocks = []
    for i, group in enumerate(groups):
        keys = {owner[canonical[v]] for v in group["group_ids"]}
        indices = {i}
        for block in list(blocks):
            if keys.intersection(block[0]):
                keys.update(block[0])
                indices.update(block[1])
                blocks.remove(block)
        blocks.append((keys, indices))
    return [sorted(indices) for _, indices in sorted(blocks, key=lambda b: min(b[1]))]
