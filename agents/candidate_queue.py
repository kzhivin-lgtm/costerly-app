"""7.8 and 7.10. All local comparisons, one stable key per retained pair."""

from collections import Counter, defaultdict
from itertools import combinations

from agents.detection_page_fusion import valid
from agents.membership_inventory import is_membership_view
from agents.schemas.detection_registry_schema import requires_technical_attachment


def _aligned(a, b):
    if not a or not b:
        return False
    for i in (0, 1):
        j = 1 - i
        if (
            a[i] <= (b[i] + b[i + 2]) / 2 <= a[i + 2]
            and b[i] <= (a[i] + a[i + 2]) / 2 <= b[i + 2]
            and (a[j + 2] <= b[j] or b[j + 2] <= a[j])
        ):
            return True
    return False


def finalize_detection_same_page_membership_queue(*, visual_groups):
    """Visit every local pair. A spatial reference grants no right to create an item."""
    pages = defaultdict(dict)
    for g in visual_groups:
        if not isinstance(g, dict) or not g.get("group_id"):
            continue
        try:
            page = int(g.get("page_number"))
        except (TypeError, ValueError):
            continue
        pages[page][str(g["group_id"])] = g
    counts = {}
    comparisons = Counter()
    references = []
    pairs = []
    for p, groups in sorted(pages.items()):
        members = {u for u, g in groups.items() if is_membership_view(g)}
        tech = {
            u
            for u in members
            if not requires_technical_attachment(groups[u].get("representation_kind"))
        }
        boxes = {
            u: valid(g.get("core_bbox") or g.get("bbox")) for u, g in groups.items()
        }
        if members:
            counts[str(p)] = len(members)
        for a, b in combinations(sorted(groups), 2):
            if a in members and b in members:
                pairs.append((a, b))
            if a in tech and b in tech:
                comparisons["technical"] += 1
                continue
            left, right = groups[a], groups[b]
            context = "Document Context" in (left.get("role"), right.get("role"))
            comparisons["context" if context else "support"] += 1
            parent = left.get("detail_parent") == b or right.get("detail_parent") == a
            if parent or _aligned(boxes[a], boxes[b]):
                references.append((a, b, "parent" if parent else "aligned"))
    return pairs, dict(
        basis="post_discovery_retained_object_evidence",
        object_evidence_count=sum(counts.values()),
        counts_by_page=counts,
        compared=dict(comparisons),
        evidence_references=references,
        required_same_page_pair_count=len(pairs),
        required_same_page_pairs=[dict(group_id_a=a, group_id_b=b) for a, b in pairs],
    )


class CandidatePairQueue:
    """Combine evidence by unordered endpoint IDs. Only Q and X are serialized."""

    def __init__(self, groups, local, remote, comparisons):
        pages = {g["group_id"]: g["page_number"] for g in groups}
        technical = {
            g["group_id"]
            for g in groups
            if is_membership_view(g)
            and not requires_technical_attachment(g.get("representation_kind"))
        }

        def key(a, b, across):
            if (
                a == b
                or a not in pages
                or b not in pages
                or (pages[a] != pages[b]) != across
            ):
                raise ValueError("Invalid candidate endpoints or page scope")
            if across and not (a in technical and b in technical):
                raise ValueError("Cross-sheet candidate requires two technical views")
            return (a, b) if a < b else (b, a)

        self.pairs = {}
        self.local = sorted(
            {key(a, b, False) for a, b in local}, key=lambda e: (pages[e[0]], e)
        )
        for i, e in enumerate(self.local, 1):
            self.pairs[e] = dict(token=f"Q{i:03d}", reasons=["local"])
        for i, hint in enumerate(comparisons):
            if hint["grade"] == "review":
                continue
            for a, b in combinations(sorted(hint["views"]), 2):
                if (a, b) in self.pairs:
                    self.pairs[a, b].setdefault("projection_indices", []).append(i)
        merged = {}
        for row in remote:
            e = key(row["a"], row["b"], True)
            dest = merged.setdefault(e, dict(a=e[0], b=e[1], score=None))
            for field in ("score", "author_mark", "plan", "elevation"):
                value = row.get(field)
                if value is None:
                    continue
                if dest.get(field) is not None and dest[field] != value:
                    raise ValueError(f"Conflicting candidate {field}")
                dest[field] = value
            for field in ("reasons", "source_fact_ids", "witness_ids"):
                if row.get(field):
                    dest.setdefault(field, set()).update(row[field])
        self.cross = {}

        def order(e):
            # Existing geometric and caption nominations precede new projection-only pairs.
            return (set(merged[e]["reasons"]) == {"item_number", "projection"}, e)

        for i, e in enumerate(sorted(merged, key=order), 1):
            row = merged[e]
            for field in ("reasons", "source_fact_ids", "witness_ids"):
                if field in row:
                    row[field] = sorted(row[field])
            if any(u not in technical or u in e for u in row.get("witness_ids", ())):
                raise ValueError("Invalid candidate witness")
            if "plan" in row and row["plan"] not in e:
                raise ValueError("Invalid plan endpoint")
            token = f"X{i}"
            self.pairs[e] = row
            self.cross[token] = row

    def cross_lines(self):
        for token, row in self.cross.items():
            line = (
                f"{token} {row['a']} {row['b']} fingerprint={row['score']} mark={row.get('author_mark', '')}"
                f" via={','.join(row['reasons'])}"
            )
            if row.get("witness_ids"):
                line += " witness=" + ",".join(row["witness_ids"])
            if "plan" in row:
                line += f" plan_to_elevation={row['plan']}/{row['elevation']}"
            yield line
