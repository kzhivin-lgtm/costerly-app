"""Project the unchanged island catalog into a stage-specific drawing packet."""

import base64
import re
from collections import defaultdict
from copy import deepcopy
from dataclasses import dataclass
from io import BytesIO
from types import SimpleNamespace

from jsonschema import Draft202012Validator
from PIL import Image

from agents import membership_routing
from agents.membership_evidence.structure import edge
from agents.membership_inventory import is_membership_view
from agents.membership_observations import corner, joint, native, recover
from agents.schemas.detection_registry_schema import requires_technical_attachment

from . import recipes
from .contract import CRITERIA
from .output import check, check_strings, unique
from .request import digest, enc, require


def preview(image, cap):
    src = image["source"]
    raw = base64.b64decode(src["data"], validate=True)
    with Image.open(BytesIO(raw)) as pic:
        if cap and max(pic.size) > cap:
            pic.thumbnail((cap, cap), Image.Resampling.LANCZOS)
            buf = BytesIO()
            pic.convert("RGB").save(buf, format="JPEG", quality=86)
            src = dict(
                src,
                media_type="image/jpeg",
                data=base64.b64encode(buf.getvalue()).decode(),
            )
        return dict(image, source=src), pic.size


@dataclass
class Task:
    stage: str
    prompt: str
    schema: dict
    blocks: list
    sizes: list
    targets: list

    def image_bytes(self):
        return sum(len(base64.b64decode(b["source"]["data"])) for b in self.blocks if b["type"] == "image")

    def request(self, model):
        Draft202012Validator.check_schema(self.schema)
        require(len(set(self.targets)) == len(self.targets), "duplicate task")
        return {
            "membership_stage": self.stage,
            "model": model,
            "max_tokens": min(
                32000,
                max(
                    4096,
                    1024 + (156 if self.stage == "technical_groups" else 320) * len(self.targets),
                ),
            ),
            "system": [{"type": "text", "text": self.prompt}],
            "messages": [{"role": "user", "content": deepcopy(self.blocks)}],
            "output_config": {"format": {"type": "json_schema", "schema": deepcopy(self.schema)}},
        }

    def check(self, wire):
        require(
            wire["system"] == [{"type": "text", "text": self.prompt}]
            and wire["messages"] == [{"role": "user", "content": self.blocks}]
            and wire["output_config"].get("effort") == "low"
            and wire["output_config"]["format"] == {"type": "json_schema", "schema": self.schema},
            "Membership delivery changed",
        )
        return {
            "stage": self.stage,
            "targets": self.targets,
            "prompt_sha256": digest(self.prompt),
            "image_sha256": [
                digest(base64.b64decode(b["source"]["data"])) for b in self.blocks if b["type"] == "image"
            ],
            "schema_sha256": digest(enc(self.schema)),
            "text_sha256": digest(self.blocks[-1]["text"]),
        }


class Assembly:
    def __init__(
        self,
        packet,
        catalog,
        inventory,
        observations,
        context,
        notes,
        content,
        frames,
        unit,
        file_bytes=None,
    ):
        self.packet = packet
        self.idx = packet.index
        self.aliases = f = packet.aliases
        self.addr = packet.compiler.addr
        self.full = self.addr["inverse"]
        self.ev = observations
        self.route = membership_routing.route(packet.pairs, catalog, inventory, observations)
        self.catalog = cat = {f[u]: c for u, c in catalog.items()}
        self.tech = [
            u
            for u, c in cat.items()
            if is_membership_view(c) and not requires_technical_attachment(c["representation_kind"])
        ]
        self.admin = {f[n["annotation_id"]] for n in notes if n.get("administrative")}
        self.pages = {u: c["page_number"] for u, c in cat.items()}
        self.pages.update({f[n["annotation_id"]]: n["page_number"] for n in notes})
        self.pages_meta = {x["page"]: x for x in context["pages"]}
        self.dims = {
            f[r["group_id"]]: [s["value_mm"] for s in r["occurrences"] if s.get("value_mm") is not None]
            for r in inventory
        }
        self.images = {}
        self.order = defaultdict(list)
        for u in self.full:
            self.order[self.pages[u]].append(u)
        for label, img in zip(content[::2], content[1::2], strict=True):
            tag = label["text"]
            m = re.match(r"PDF page (\d+) ", tag)
            if m:
                key = int(m[1])
            else:
                m = re.search(r"(\d+\.\d+), PDF page (\d+)", tag)
                require(m and self.pages.get(m[1]) == int(m[2]), "unbound crop")
                key = m[1]
            require(
                key not in self.images and img["type"] == "image",
                "duplicate or missing image",
            )
            self.images[key] = img
        require(
            set(cat) == {u for u in self.images if isinstance(u, str)},
            "incomplete imagery",
        )
        self.reports = {"routing": self.route.receipt()}
        self.traces = {}
        self.pointers = defaultdict(set)
        for srcs in observations.outside.values():
            for src in srcs:
                if src["method"] == "scoped_pointer" and src["source"] in f and src["target"] in f:
                    self.pointers[f[src["source"]]].add(f[src["target"]])
        for a, b in self.route.support:
            self.pointers[f[a]].add(f[b])
        self.measured = {}
        self.limits = set()
        self.positions = {u: i for i, u in enumerate(self.full)}
        ctx = {"catalog": catalog, "provisional": observations}
        tech = {self.full[u] for u in self.tech}
        jobs = SimpleNamespace(
            technical=tech,
            sources=set(catalog) - tech,
            pairs=packet.pairs,
            by_edge={frozenset(uv): k for k, uv in packet.pairs.items()},
        )
        self.context, self.jobs, self.pdf = ctx, jobs, file_bytes
        state = SimpleNamespace(owners={}, links=[], pending=set(catalog), hard=set())
        readings = recover.grade_context(ctx, state)[0]
        with native.evidence(file_bytes, frames, {}) as (_, pdf):
            corners = joint.ownership_case(ctx, jobs, state, readings, joint.titles(catalog, readings), pdf)
        self.reports["corner_proofs"] = corners
        self.sets = []
        # Two independently labelled or measured drawings must locate the same complete
        # set of projections. A common page or a room plan alone never qualifies.
        for page, title in sorted(joint.titles(catalog, readings).items()):
            local = {u for u in self.tech if self.pages[u] == page}
            for source, targets in sorted(self.pointers.items()):
                if self.pages[source] != page or len(targets) < 2 or not targets <= local:
                    continue
                peers = [
                    k for k, vs in sorted(self.pointers.items()) if vs == targets and self.pages[k] == page
                ]
                if len(peers) < 2 or peers[0] != source or local - set(peers) != targets:
                    continue
                spans = {
                    t: sorted(
                        set(self.dims.get(t, ())).intersection(*(self.dims.get(k, ()) for k in peers)),
                        key=float,
                    )
                    for t in sorted(targets)
                }
                if not all(spans.values()) or len({ss[-1] for ss in spans.values()}) < 2:
                    continue
                if any(max(map(float, self.dims[t])) != float(ss[-1]) for t, ss in spans.items()):
                    continue
                self.sets.append({"drawing": title[0], "plans": peers, "spans_mm": spans})
        self.reports["coordinated_sets"] = self.sets
        self.status = {edge(a, b): s for a, b, s in observations.graph["status"]}
        codes = {label: c for c, (label, _) in CRITERIA.items()}
        for key, uv in packet.pairs.items():
            p = edge(*uv)
            if observations.rows[p]["partition"]:
                self.limits.add(key)
            proof = self.route.proofs.get(p)
            if proof:
                refs = {f[k] for row in proof[1] for k in row["source_ids"] if k in f and k not in uv}
                self.measured[key] = {
                    "criteria": sorted({codes[r["criterion"]] for r in proof[1]}),
                    "basis": ". ".join(
                        dict.fromkeys(
                            re.sub(
                                r"sheet-\d+-view-\d+",
                                lambda m: f[m[0]],
                                r["observation"],
                            )
                            for r in proof[1]
                        )
                    ),
                    "refs": sorted(refs),
                }
                self.traces[key] = proof[1]
        for c in corners:
            self.measured[c["pair"]] = {
                "criteria": ["D", "M", "S"],
                "basis": "Two registered levels, matching end depth, plan arrows and a continuous native corner.",
                "refs": [f[c["plan"]]],
            }
        self.reports["pair_facts"] = self.traces
        self.unit = unit
        self.frames = frames
        self.headings = defaultdict(list)
        # Preserve unassigned headings lost when OCR is filtered to island crops.
        for row in observations.readings:
            p = row["page_number"]
            box = row.get("bbox")
            if row.get("island_ids") or not box or p not in frames:
                continue
            size = frames[p]["fusion_dimensions"]
            if box["top_left_y"] > 0.25 * size["height"]:
                continue
            text = " ".join(row["text"].strip("# ").split())
            if not (1 < len(text) <= 100 and re.search(r"[^\W\d_]", text)):
                continue
            pos = round(50 * (box["top_left_x"] + box["bottom_right_x"]) / size["width"])
            self.headings[p].append((pos, text, row["fact_id"]))

    def words(self, u, limit):
        seen = set()
        selected = []
        for text, _ in self.addr["readings"].get(u, ()):
            t = " ".join(text.split())
            if t in seen or not re.search(r"[^\W\d_]", t):
                continue
            seen.add(t)
            selected.append(t)
        selected.sort(key=lambda t: -min(len(t), limit))
        return " / ".join(selected)[:limit]

    def line(self, u, focus):
        c = self.catalog.get(u, {})
        tag = c.get("representation_kind", "note")
        if c.get("detail_parent") in self.aliases:
            tag += " parent=" + self.aliases[c["detail_parent"]]
        body = [u, tag]
        if c and self.headings[self.pages[u]]:
            box = c["bbox"]
            x = round(
                50
                * (box["top_left_x"] + box["bottom_right_x"])
                / self.frames[self.pages[u]]["fusion_dimensions"]["width"]
            )
            body.append("center x=" + str(x) + "%")
        if u in focus:
            seq = self.dims.get(u, [])
            if seq:
                body.append("mm " + " ".join(seq))
            s = self.words(u, 165)
            if s:
                body.append(s)
        return " | ".join(body)

    def make(
        self,
        stage,
        targets,
        schema,
        prompt,
        extra,
        focus,
        previews,
        overview_pages,
        queue,
    ):
        blocks = []
        sizes = []

        def image(key, label, cap):
            block, size = preview(self.images[key], cap)
            blocks.extend([{"type": "text", "text": label}, block])
            sizes.append(size)

        for p, ids in sorted(self.order.items()):
            if p in overview_pages and p in self.images:
                image(p, f"Sheet {p} overview with short island IDs", None)
            for u in ids:
                if u in previews and u in self.images:
                    tag = "Island " + u
                    if stage == "ownership":
                        local = sorted({self.owner[v] for v in ids if v in self.owner})
                        tag = "TARGET " + u + " on sheet " + str(p) + " with local items " + enc(local)
                    image(u, tag, previews[u])
        lines = [
            "SHEET INVENTORY. Short ID | provisional type | selected dimensions in mm and OCR. Sheet codes are context, not proof. Read the drawings in their printed units."
        ]
        lines.append("Drawing unit: " + str(self.unit) + ". Measurements tagged mm are already normalized.")
        if stage == "ownership":
            lines = [
                "TARGET crops are labelled with the local items. Fixed views are already assigned. Values tagged mm are normalized. Original drawing unit "
                + str(self.unit)
            ]
        for p, ids in sorted(self.order.items()) if stage == "technical_groups" else ():
            stamp = self.pages_meta.get(p, {}).get("stamp_match") or {}
            lines.append("Sheet " + str(p) + " " + enc(stamp.get("text", "")))
            if self.headings[p]:
                kept = []
                for x, t, _ in sorted(self.headings[p], key=lambda k: -len(k[1])):
                    if not any(t in prior and abs(x - x0) <= 8 for x0, prior in kept):
                        kept.append((x, t))
                lines.append("Unassigned headings [horizontal center %, text] " + enc(sorted(kept[:12])))
            lines.extend(self.line(u, focus) for u in ids)
        if queue:
            lines.append("Candidate order [key,A,B]. A selection is not a decision.")
            lines.extend(enc([q, *uv]) for q, uv in queue.items())
        lines.extend(extra)
        lines.append(
            "Targets in sheet order. Account for each once."
            if stage == "technical_groups"
            else "Targets in sheet order. Account for each, including all applicable owners."
        )
        for p, ids in sorted(self.order.items()):
            if row := [u for u in ids if u in targets]:
                lines.append(enc(row))
        blocks.append({"type": "text", "text": "\n".join(lines)})
        return Task(stage, prompt, schema, blocks, sizes, targets)

    def technical(self):
        other = {
            u
            for u in self.catalog
            if u not in self.admin
            and self.catalog[u]["representation_kind"] in {"floor_plan", "architectural_plan", "plan_view"}
        }
        focus = set(self.tech) | other
        focus.update(self.pointers)
        pictures = {u: 640 if u in self.tech else 512 for u in focus}
        observations = ["Registered observations [key, criteria, evidence, additional sources]."]
        for k, t in self.measured.items():
            observations.append(enc([k, t["criteria"], t["basis"], t["refs"]]))
        observations.extend(
            [
                "Drawings addressing the same views with matching overall spans " + enc(self.sets),
                "Layout separates " + enc(sorted(self.limits)),
                "Complementary projections "
                + enc(sorted([self.aliases[x] for x in tri] for tri in self.ev.doc["tri"])),
                "Pointers or registered spans [source,views] "
                + enc([[s, sorted(v)] for s, v in sorted(self.pointers.items())]),
            ]
        )
        return self.make(
            "technical_groups",
            self.tech,
            recipes.TECHNICAL,
            recipes.TECHNICAL_PROMPT,
            observations,
            focus,
            pictures,
            set(self.order),
            self.idx["pairs"],
        )

    def validate(self, reply, schema):
        error = next(Draft202012Validator(schema).iter_errors(reply), None)
        check(error is None, "reply_schema", error.json_path if error else "")
        check_strings(reply)
        for issue in reply["uncertain"]:
            ids = issue["affected_ids"]
            unique(ids, "affected")
            check(ids and set(ids) <= self.full.keys(), "unissued_question")
            check(
                len({s.casefold().strip() for s in issue["alternatives"]}) >= 2,
                "alternatives",
            )

    def order_views(self, views):
        return sorted(views, key=self.positions.__getitem__)

    def partitions(self, views):
        """Extract alternatives only inside a single proposed product."""
        limits = [
            set(self.idx["pairs"][q]) for q in sorted(self.limits) if set(self.idx["pairs"][q]) <= set(views)
        ]
        if not limits:
            return []
        pages = {self.pages[v] for v in views}
        if len(pages) != 1:
            return []
        headings = defaultdict(dict)
        for x, t, source in self.headings[next(iter(pages))]:
            m = re.fullmatch(r"(.{2,30}?)\s+([\w]{1,2})", t)
            if m and re.fullmatch(
                r"(?i:option|alternative|variant|variante|alternativa|opci[oó]n|вариант|опция|אופציה|חלופה)",
                m[1],
            ):
                headings[m[1].casefold()][m[2]] = (x, source)
        # Require both complete aligned columns and repeated headings. Never use
        # dimensional similarity across alternatives as an identity edge.
        parts = [{u} for u in views]
        for key in self.measured:
            pair = set(self.idx["pairs"][key])
            if not pair <= set(views) or key in self.limits:
                continue
            neighbors = [z for z in parts if z & pair]
            parts = [z for z in parts if not z & pair] + [set.union(*neighbors)]
        if len(parts) < 2 or any(len(c) < 2 for c in parts) or any(uv <= c for c in parts for uv in limits):
            return []
        if any(not any(c & uv for uv in limits) for c in parts):
            return []
        layouts = {tuple(sorted(self.catalog[u]["representation_kind"] for u in c)) for c in parts}
        if len(layouts) != 1:
            return []

        def position(c):
            return sum(self.catalog[v]["bbox"]["top_left_x"] for v in c) / len(c)

        parts.sort(key=position)
        width = self.frames[self.pages[views[0]]]["fusion_dimensions"]["width"]
        for labels in headings.values():
            if len(labels) != len(parts):
                continue
            origins = [position(c) * 100 / width for c in parts]
            offsets = [x - o for (x, _), o in zip(sorted(labels.values()), origins)]
            if max(offsets) - min(offsets) > 5 or len(set(origins)) != len(parts):
                continue
            self.reports.setdefault("heading_matches", []).append(
                [
                    {"heading": h, "fact": fact, "views": self.order_views(c)}
                    for (h, (_, fact)), c in zip(sorted(labels.items(), key=lambda a: a[1]), parts)
                ]
            )
            return [self.order_views(c) for c in parts]
        return []

    def group(self, reply):
        self.validate(reply, recipes.TECHNICAL)
        self.questions = list(reply["uncertain"])
        assigned = [v for group in reply["groups"] for v in group["views"]] + reply["support_only"]
        unique(assigned, "view")
        check(set(assigned) <= self.catalog.keys() - self.admin, "unissued_view")
        # A model may ask whether two already assigned views should be joined.
        # Preserve that disagreement. Only independent conflicting marks and an
        # empty comparison can resolve this cross-sheet doubt at assembly.
        for issue in list(self.questions):
            ids = issue["affected_ids"]
            if len(ids) != 2 or not set(ids) <= set(assigned) - set(reply["support_only"]):
                continue
            if not re.search(
                r"\bsame (?:fabricated )?(?:product|item|assembly)\b",
                issue["question"],
                re.IGNORECASE,
            ):
                continue
            a, b = ids
            if not all(bool(set(ids) - set(g["views"])) for g in reply["groups"]):
                continue
            labels = {
                (self.pages_meta.get(self.pages[t], {}).get("stamp_match") or {}).get("text") for t in ids
            }
            p = edge(self.full[a], self.full[b])
            row = self.ev.rows.get(p)
            if (
                row
                and row["scope"] == "x"
                and len(labels) == 2
                and all(labels)
                and len({x.strip().casefold() for x in labels if x}) == 2
                and not any(row[k] for k in ("docs", "dims", "struct", "visual"))
            ):
                self.reports.setdefault("separate_marks", []).append({"issue": issue, "labels": sorted(labels)})
                self.questions.remove(issue)
        held = {u for q in self.questions for u in q["affected_ids"]}
        check(
            set(self.tech) <= set(assigned) | held,
            "missing_view",
            set(self.tech) - set(assigned) - held,
        )
        groups = []
        for proposal in reply["groups"]:
            members = self.order_views(proposal["views"])
            check(members and proposal["criteria"], "empty_group")
            unique(proposal["criteria"], "criterion")
            unique(proposal["witnesses"], "witness")
            check(set(proposal["witnesses"]) <= self.catalog.keys(), "unissued_witness")
            # Multiple coordinated portions on an overview need one scoped ownership
            # decision, regardless of the preliminary role or the proposed role.
            for case in self.sets:
                if set(case["spans_mm"]) <= set(members):
                    for v in set(case["plans"]) & set(members):
                        members.remove(v)
                        self.reports.setdefault("to_ownership", {})[v] = "coordinated location drawing"
            for v in members[:]:
                if (
                    v not in self.tech
                    and requires_technical_attachment(self.catalog[v]["representation_kind"])
                    and len(members) > 1
                ):
                    members.remove(v)
                    self.reports.setdefault("to_ownership", {})[v] = "attachment in a technical set"
            check(members, "empty_technical_group")
            parts = proposal["options"]
            flat = [v for p in parts for v in p]
            unique(flat, "alternative")
            check(
                len(parts) != 1 and all(parts) and set(flat) <= set(members),
                "invalid_options",
            )
            inferred = self.partitions(members)
            if inferred:
                if parts:
                    check(
                        set(map(frozenset, parts)) == set(map(frozenset, inferred)),
                        "different_options",
                    )
                else:
                    self.reports.setdefault("recovered_options", []).append(inferred)
                parts = inferred
            option = {v: j for j, p in enumerate(parts) for v in p}
            for k in self.limits:
                a, b = self.idx["pairs"][k]
                if a in members and b in members:
                    check(
                        a in option and b in option and option[a] != option[b],
                        "unresolved_partition",
                        k,
                    )
            witnesses = self.order_views(set(proposal["witnesses"]) - set(members))
            groups.append(dict(proposal, views=members, witnesses=witnesses, options=parts))
        groups.sort(key=lambda g: self.positions[g["views"][0]])
        self.groups = {f"I{i:02}": g for i, g in enumerate(groups, 1)}
        self.owner = {u: i for i, g in self.groups.items() for u in g["views"]}
        self.reports["conflicts"] = [
            k
            for k in self.measured
            if len({self.owner[v] for v in self.idx["pairs"][k] if v in self.owner}) > 1
        ]
        for k in self.reports["conflicts"]:
            a, b = self.idx["pairs"][k]
            self.questions.append(
                {
                    "affected_ids": [a, b],
                    "question": "Do the measured relationships cross an item boundary? "
                    + self.measured[k]["basis"],
                    "alternatives": ["separate items", "one assembly"],
                }
            )
        self.remaining = self.order_views(
            self.full.keys() - self.owner.keys() - self.admin - (held & set(self.tech))
        )
        self.reports["technical_groups"] = self.groups
        self.reports["retained_sources"] = len(self.full)

    def source_facts(self):
        """Evaluate existing source tests at their original resolution before preview reduction."""
        f = self.aliases
        ev = self.ev
        cat = self.context["catalog"]
        owner = {
            self.full[u]: frozenset(self.full[v] for v in self.groups[i]["views"])
            for u, i in self.owner.items()
        }
        tech = set(owner)
        draft = SimpleNamespace(owners=owner, links=[])
        readings, pages, titles, codes, attached = recover.grade_context(self.context, draft)
        heads = joint.titles(cat, readings)
        prior = {}
        facts = {}
        for source in self.remaining:
            s = self.full[source]
            if s not in cat:
                continue
            typ = cat[s]["representation_kind"]
            here = pages[cat[s]["page_number"]]
            neighbors = {u for p in self.packet.pairs.values() if s in p for u in p if u in tech}
            scope = recover.context_scope(s, "", cat, here, readings, titles, tech, codes)
            if scope:
                facts[s] = {"rule": scope[0], "refs": scope[1], "target": ""}
                continue
            if typ in recover.SECTION:
                proof = recover.section(s, here, readings, tech, owner)
                if proof:
                    facts[s] = {"rule": "paired section", "refs": proof[1], "target": proof[0]}
            if typ in recover.PLAN:
                proof = recover.projected(s, ev, readings, owner, attached, here)
                if proof:
                    facts[s] = {"rule": "measured triple", "refs": proof[1], "target": proof[0]}
            hold = recover.pending_scope(s, here, readings, tech, codes, pages, neighbors, cat)
            if hold:
                prior[s] = {"rule": hold[0], "refs": hold[1], "issued_answer": True}
        crops = {s: base64.b64decode(self.images[f[s]]["source"]["data"]) for s in prior if f[s] in self.images}
        with native.evidence(self.pdf, self.frames, crops) as (media, pdf):
            for case in self.reports["corner_proofs"] or [None]:
                if case and len({owner.get(v) for v in case["views"]}) != 1:
                    continue
                actions, measurements = corner.assess(
                    self.context,
                    self.jobs,
                    prior,
                    readings,
                    heads,
                    owner,
                    case,
                    media,
                    pdf.paths(case["page"]) if case else (),
                )
                self.reports.setdefault("source_measurements", {}).update(measurements)
                for s, row in actions.items():
                    facts[s] = {k: row[k] for k in ("rule", "target", "refs")}
        self.reports["source_facts"] = facts
        return {
            f[s]: row["rule"] + (" on " + self.owner[f[row["target"]]] if row["target"] else "")
            for s, row in facts.items()
        }

    def ownership(self):
        facts = self.source_facts()
        self.fixed = {}
        for s, r in self.reports["source_facts"].items():
            u = self.aliases[s]
            recipients = {self.owner[v] for v in self.pointers.get(u, ()) if v in self.owner}
            if r["target"]:
                item = self.owner[self.aliases[r["target"]]]
                if recipients - {item}:
                    continue
                owners = [item]
                kind = "item" if self.catalog[u]["representation_kind"] == "text_notes" else "evidence"
            else:
                if recipients:
                    continue
                owners = []
                kind = "unrelated"
            self.fixed[u] = {"source": u, "owners": owners, "kind": kind, "basis": r["rule"]}
        for group in self.sets:
            peers = {self.owner.get(v) for v in group["spans_mm"]}
            if len(peers) != 1 or None in peers:
                continue
            for s in group["plans"]:
                if s in self.remaining and s not in self.fixed:
                    self.fixed[s] = {
                        "source": s,
                        "owners": sorted(peers),
                        "kind": "evidence",
                        "basis": "Coordinated projection calls and overall spans on " + group["drawing"],
                    }
        self.reports["local_sources"] = self.fixed
        targets = self.targets = [u for u in self.remaining if u not in self.fixed]
        active = set(targets)
        evidence = ["FIXED ITEMS. Context only. Never copy a fixed view as a source."]
        for i, g in self.groups.items():
            marks = [
                (
                    p,
                    (self.pages_meta.get(p, {}).get("stamp_match") or {}).get("text", ""),
                )
                for p in sorted({self.pages[v] for v in g["views"]})
            ]
            evidence.append(i + " | sheets and marks " + enc(marks) + " | " + ", ".join(g["views"]))
        for p, ids in sorted(self.order.items()):
            relevant = active.intersection(ids)
            if not relevant:
                continue
            stamp = self.pages_meta.get(p, {}).get("stamp_match") or {}
            local = {self.owner[v] for v in ids if v in self.owner}
            evidence.append("Sheet " + str(p) + " " + enc(stamp.get("text", "")) + " TARGETS")
            for i in sorted(local):
                members = self.groups[i]["views"]
                evidence.append("Local assembly " + i + " uses " + enc([u for u in members if u in ids]))
                evidence.extend(self.line(u, set(members)) for u in members if u in ids)
                evidence.append(
                    "Established uses on this sheet "
                    + enc([s for s, r in self.fixed.items() if i in r["owners"] and s in ids])
                )
            for u in self.order_views(relevant):
                evidence.append(self.line(u, active))
                if u in facts:
                    evidence.append("Measured or printed: " + facts[u])
                recipients = [i for i, g in self.groups.items() if u in g["witnesses"]]
                if recipients:
                    evidence.append("Locates features of " + ",".join(recipients))
                if u in self.pointers:
                    evidence.append("Pointers and registered spans to " + enc(sorted(self.pointers[u])))
                box = self.catalog.get(u, {}).get("bbox")
                if not box:
                    continue
                for label in ids:
                    if (
                        label in self.admin
                        and label in self.catalog
                        and self.catalog[label]["representation_kind"] == "title_block"
                    ):
                        outer = self.catalog[label]["bbox"]
                        if all(outer[k] <= box[k] for k in ("top_left_x", "top_left_y")) and all(
                            outer[k] >= box[k] for k in ("bottom_right_x", "bottom_right_y")
                        ):
                            evidence.append("Fully contained in title block " + label)
                if not self.dims.get(u):
                    values = list(dict.fromkeys(t for t, _ in self.addr["readings"].get(u, ()) if t.isdigit()))
                    if values:
                        evidence.append("Printed readings in original units " + enc(values[:20]))
        previews = {u: 640 for u in targets if u in self.images}
        return self.make(
            "ownership",
            targets,
            recipes.ownership_schema(targets, list(self.groups)),
            recipes.OWNERSHIP_PROMPT,
            evidence,
            set(),
            previews,
            {self.pages[s] for s in targets},
            {},
        )

    def payload(self, reply):
        self.validate(reply, recipes.ownership_schema(self.targets, list(self.groups)))
        uses = {
            "uncertain": reply["uncertain"],
            "uses": [],
            "annotations": [],
            "unrelated": [],
        }
        for row in [*self.fixed.values(), *reply["assignments"]]:
            unique(row["owners"], "owner")
            s = row["source"]
            kind = row["kind"]
            check(s in self.remaining, "unexpected_assignment", s)
            if kind == "unrelated":
                check(not row["owners"] and "region" not in row, "owned_exclusion", s)
                uses["unrelated"].append({"source": s, "reason": row["basis"]})
                continue
            check(row["owners"], "empty_owners", s)
            for i in row["owners"]:
                entry = {"source": s, "item": i, "basis": row["basis"]}
                if "region" in row:
                    entry["region"] = row["region"]
                if kind != "evidence":
                    entry["scope"] = kind
                uses["uses" if kind == "evidence" else "annotations"].append(entry)
        reply = uses
        items = {
            i: {
                "item_id": i,
                "technical_views": g["views"],
                "basis": g["basis"],
                "pair_refs": [],
                "supporting_evidence": [],
                "annotations": [],
            }
            for i, g in self.groups.items()
        }
        comparisons = {}
        pair_scope = self.reports["pair_scope"] = {}
        for key, (a, b) in self.idx["pairs"].items():
            p = edge(*self.packet.pairs[key])
            row = self.ev.rows[p]
            signals = list(
                dict.fromkeys(
                    c for c, ok in zip("DMGS", [row["docs"], row["dims"], row["visual"], row["struct"]]) if ok
                )
            )
            same = a in self.owner and self.owner.get(b) == self.owner[a]
            opts = self.groups[self.owner[a]]["options"] if same else []
            across = any(a in x for x in opts) and any(b in x and a not in x for x in opts)
            pair_scope[key] = (
                "different_options"
                if across
                else "same_assembly"
                if same
                else "different_assemblies"
                if a in self.owner and b in self.owner
                else "source_comparison"
            )
            basis = "D/M/G/S screening: " + self.status[p] + ". No independent direct proof."
            if key in self.limits or across:
                basis = "Separate alternatives or layout partitions. No direct identity."
            elif same and key in self.measured:
                comparisons[key] = dict(pair_id=key, verdict="same_item", **self.measured[key])
                items[self.owner[a]]["pair_refs"].append(key)
                continue
            elif same:
                basis += " Membership established at assembly level only."
            elif key in self.measured:
                basis += " Candidate conflicts with assigned groups or role. See assembly audit."
            comparisons[key] = {
                "pair_id": key,
                "verdict": "no_direct_link",
                "criteria": signals,
                "basis": basis,
                "refs": [],
            }
        targets = set(self.remaining)
        assigned = set()
        for slot, field in [
            ("uses", "supporting_evidence"),
            ("annotations", "annotations"),
        ]:
            for use in reply[slot]:
                u, i = use["source"], use["item"]
                check(i in items, "unknown_item", i)
                check(u in targets, "unexpected_use", u)
                assigned.add(u)
                claim = {"source_id": u, "basis": use["basis"]}
                if slot == "annotations":
                    claim["scope"] = use["scope"]
                if "region" in use:
                    claim.update(region=use["region"])
                    if slot == "uses":
                        claim.update(scope="region")
                # Use a directed comparison only when a measured pointer explicitly identifies
                # an actual owner view. Never infer a random endpoint from group membership.
                if slot == "uses":
                    for k, (a, b) in self.idx["pairs"].items():
                        if u not in (a, b):
                            continue
                        v = b if a == u else a
                        if self.owner.get(v) != i or k in self.limits:
                            continue
                        direct = self.reports["source_facts"].get(self.full[u], {})
                        documented = direct.get("target") == self.full[v]
                        if v not in self.pointers.get(u, ()) and not documented:
                            continue
                        how = self.route.support.get((self.full[u], self.full[v]), "scoped_pointer")
                        if documented:
                            code = "G" if self.catalog[u]["representation_kind"] in recover.MEDIA else "D"
                            basis = direct["rule"]
                        else:
                            code = "M" if "span" in how else "D"
                            basis = how + ". " + use["basis"]
                        comparisons[k].update(
                            verdict="a_supports_b" if a == u else "b_supports_a",
                            basis=basis,
                            criteria=[code],
                        )
                        if "pair_id" not in claim:
                            claim.pop("source_id")
                            claim.pop("basis")
                            claim["pair_id"] = k
                items[i][field].append(claim)
        excluded = [{"source_id": x["source"], "reason": x["reason"]} for x in reply["unrelated"]]
        check(all(x["source_id"] in targets for x in excluded), "unexpected_exclusion")
        excluded.extend(
            {"source_id": u, "reason": "Administrative document context"} for u in self.order_views(self.admin)
        )
        issues = list(self.questions) + reply["uncertain"]
        pending = {u for q in reply["uncertain"] for u in q["affected_ids"]}
        check(
            pending <= set(self.targets) | self.owner.keys()
            and all(set(q["affected_ids"]) & set(self.targets) for q in reply["uncertain"]),
            "issue_target",
        )
        missing = targets - assigned - pending - {x["source_id"] for x in excluded}
        check(not missing, "missing_ownership", sorted(missing))
        self.reports["ownership_targets"] = self.targets
        self.reports["comparison_route"] = "Python measurement and scope checks, not provider pair verdicts"
        return {
            "items": list(items.values()),
            "pair_decisions": list(comparisons.values()),
            "unrelated": excluded,
            "review_required": issues,
        }
