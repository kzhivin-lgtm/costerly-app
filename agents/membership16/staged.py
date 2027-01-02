"""Project the unchanged island catalog into a stage-specific drawing packet."""

import base64
import re
from collections import Counter, defaultdict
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

from . import recipes, structure
from .contract import CRITERIA
from .output import check, check_strings, unique
from .request import digest, enc, require
from .review import Review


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
                    1024 + (156 * len(self.sizes) if self.stage == "technical_groups"
                            else 320 * len(self.targets)),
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
        titles = joint.titles(catalog, readings)
        self.product_marks = {entry[0] for entry in titles.values()}
        for page in self.pages_meta.values():
            if mark := recover.printed((page.get("stamp_match") or {}).get("text") or ""):
                self.product_marks.add(mark)
        self.context_sources = structure.nested_context(
            catalog, readings, {self.full[u] for u in self.admin}, self.product_marks
        )
        self.context_sources = {u: v for u, v in self.context_sources.items() if not self.pointers.get(f[u])}
        self.sets = []
        # Require the same complete set of referenced projections, not the entire
        # page roster. Independent candidates outside it must stay eligible.
        marks = structure.drawing_marks(titles, catalog, readings, self.pages_meta)
        for page, mark in sorted(marks.items()):
            local = {u for u in self.tech if self.pages[u] == page}
            for source, targets in sorted(self.pointers.items()):
                if self.pages[source] != page or len(targets) < 2 or not targets <= local:
                    continue
                peers = [
                    k for k, vs in sorted(self.pointers.items()) if vs == targets and self.pages[k] == page
                ]
                if len(peers) < 2 or peers[0] != source or targets.intersection(peers):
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
                self.sets.append({"drawing": mark, "plans": peers, "spans_mm": spans})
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
        self.centers = {}
        # Preserve page text outside the crops. Only explicit option labels drive partitions.
        for row in observations.readings:
            p = row["page_number"]
            box = row.get("bbox")
            if not box or p not in frames:
                continue
            text = " ".join(row["text"].split())
            size = frames[p]["fusion_dimensions"]
            pos = round(50 * (box["top_left_x"] + box["bottom_right_x"]) / size["width"])
            y = round(50 * (box["top_left_y"] + box["bottom_right_y"]) / size["height"])
            self.centers[row["fact_id"]] = (pos, y)
            # A separate heading island and free page OCR carry the same label.
            if row.get("island_ids") and not structure.OPTION_HEADING.fullmatch(text):
                continue
            if not self.literal(text):
                continue
            self.headings[p].append((pos, text, row["fact_id"]))

        self.maps = {f[m["source"]]: m for row in self.pages_meta.values()
                     for m in row.get("location_plans", ()) if m["source"] in f}
        self.reports["location_plans"] = self.maps
        self.position_index, self.registers = structure.position_index(self)
        self.reports["position_index"] = self.position_index
        self._prepare_structure(tech)

    def _prepare_structure(self, technical):
        """Route supported references before asking for product boundaries."""
        refs = structure.section_links(self.context["catalog"], self.ev.readings, technical)
        self.section_uses = {}
        self.complementary = set()
        self.reported_lines = set(self.limits)
        labelled_pages = {
            p for p, headings in self.headings.items()
            if any(len(labels) > 1 for labels in structure.option_labels(headings).values())
        }
        # A divider alone is not proof of mutually exclusive executions.
        self.limits = {q for q in self.limits if all(self.pages[v] in labelled_pages for v in self.idx["pairs"][q])}
        plans = {s for group in self.sets for s in group["plans"]}
        endpoints = {frozenset(v): k for k, v in self.packet.pairs.items()}
        potential = defaultdict(list)
        for link in refs:
            potential[link["cut"]].append(link)
        for cut, links in potential.items():
            if len(links) != 1:
                continue
            link = links[0]
            plan = link["plan"]
            u, v = self.aliases[plan], self.aliases[cut]
            if u in plans and v not in plans:
                self.section_uses[v] = dict(plan=u, label=link["label"], refs=link["refs"])
                continue
            q = endpoints.get(frozenset([plan, cut]))
            if cut not in technical or not q or q in self.limits:
                continue
            proof = structure.complementary_proof(link, self.ev.rows[edge(plan, cut)]["dims"])
            if proof:
                self.complementary.add(q)
                self.traces[q] = [*self.traces.get(q, []), *proof]
                prev = self.measured.get(q, {})
                self.measured[q] = dict(
                    criteria=list(dict.fromkeys([*prev.get("criteria", []), "D", "M"])),
                    basis=". ".join(z["observation"] for z in proof),
                    refs=prev.get("refs", []),
                )
        self.supports = plans | set(self.section_uses)
        self.reserved = self.supports | {self.aliases[k] for k in self.context_sources}
        self.tech = [v for v in self.tech if v not in self.reserved]
        self.option_layouts = []
        for p in sorted(labelled_pages):
            layout = self.partitions([v for v in self.tech if self.pages[v] == p], record=False)
            if layout:
                self.option_layouts.append(layout)
        self.reports.update(
            option_layouts=self.option_layouts,
            section_uses=self.section_uses,
            complementary_pairs=sorted(self.complementary),
            unconfirmed_lines=sorted(self.reported_lines - self.limits),
            reference_only=self.order_views(self.reserved),
        )

    @staticmethod
    def literal(text):
        # Bare measurements travel as spans. Keep printed prefixes and damaged
        # punctuation in identifiers even if OCR found no alphabetic characters.
        return bool(re.search(r"[^\W\d_]", text) or
                    (re.search(r"\d", text) and not re.fullmatch(r"[+-]?(?:[1-9]\d*|0)(?:[.,]\d+)?", text)))

    def words(self, u):
        """Keep complete, distinct text readings in the order supplied for this source."""
        seen = set()
        selected = []
        for text, fid in self.addr["readings"].get(u, ()):
            t = " ".join(text.split())
            pos = self.centers.get(fid)
            if (t, pos) in seen or not self.literal(t):
                continue
            seen.add((t, pos))
            selected.append((f"@{pos[0]},{pos[1]} " if pos else "") + t)
        return " / ".join(selected)

    def recipients(self, views):
        members = set(views)
        return {i for i, g in self.groups.items() if members.intersection(g["views"])}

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
            s = self.words(u)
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
                        local = sorted(self.recipients(ids))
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
        lines.append("OCR @x,y gives the text center as page percentages from top left.")
        for p, ids in sorted(self.order.items()) if stage == "technical_groups" else ():
            stamp = self.pages_meta.get(p, {}).get("stamp_match") or {}
            lines.append("Sheet " + str(p) + " " + enc(stamp.get("text", "")))
            if self.headings[p]:
                headings = sorted({(*self.centers.get(fid, (x,)), t) for x, t, fid in self.headings[p]})
                lines.append("Page text [x %, y % when available, text] " + enc(headings))
            lines.extend(self.line(u, focus) for u in ids)
        if queue:
            lines.append("Candidate order [key,A,B]. A selection is not a decision.")
            lines.extend(enc([q, *uv]) for q, uv in queue.items())
        lines.extend(extra)
        lines.append(
            "FINAL SHEET CHECKLIST. Inspect each drawing below. Make a complete orders row for every product on every drawing sheet. Include views outside Q/X."
            if stage == "technical_groups"
            else "Targets in sheet order. Account for each, including all applicable owners."
        )
        if stage == "verification":
            lines[-1] = "Issued source IDs by sheet." if targets else "Only the issued group question IDs are targets."
        if stage == "ownership":
            lines.append(f"Check all {len(targets)} targets. Continue after sheets with only unrelated sources.")
        for p, ids in sorted(self.order.items()):
            if stage == "technical_groups":
                stamp = (self.pages_meta.get(p, {}).get("stamp_match") or {}).get("text", "")
                row = f"S{p} Sheet {p} {enc(stamp)}:"
                for u in ids:
                    if u in self.catalog and u not in self.admin:
                        row += " " + u + " " + self.catalog[u]["representation_kind"] + ","
                if p in self.registers:
                    row += " Location index of repeated marks. Inspect for context."
                elif p in self.position_index:
                    row += " Recurring local code fragments: " + enc(sorted(self.position_index[p]))
                    if len(self.position_index[p]) > 1:
                        row += " Check each separate product across BOTH elevation and plan. Give the regional boxes."
                lines.append(row)
            elif row := [u for u in ids if u in targets]:
                lines.append(enc(row))
        if stage == "technical_groups":
            marks = [f"S{p} " + info["stamp_match"]["text"] for p, info in sorted(self.pages_meta.items())
                     if p in self.order and (info.get("stamp_match") or {}).get("text")]
            marks.extend(f"S{p} " + " / ".join(sorted(tokens)) for p, tokens in sorted(self.position_index.items()))
            lines.append(f"Read the complete package, S{min(self.order)} through S{max(self.order)}. "
                         + ("Start with all named orders: " + ", ".join(marks) + ". " if marks else "")
                         + "Give all corresponding views. Where orders share one view, regions are required for EACH order. "
                           "Keep all views of a repeated mark together.")
        blocks.append({"type": "text", "text": "\n".join(lines)})
        return Task(stage, prompt, schema, blocks, sizes, targets)

    def map_lines(self, active):
        """Give both tasks the same D references, never use them as a mandatory roster."""
        by_id = {r["fact_id"]: r for r in self.ev.readings if r.get("fact_id")}
        result = []
        for u, record in self.maps.items():
            if u not in active:
                continue
            p = self.pages[u]
            dims = self.frames[p]["fusion_dimensions"]
            def point(x, y):
                return [round(100*x/dims["width"], 1), round(100*y/dims["height"], 1)]
            labels = [[r["printed"], self.centers.get(r["fact_id"]), r["matching_pages"],
                       [point(*xy) for xy in r["possible_endpoints"]]]
                      for r in record["labels"] if r["matching_pages"] or r["possible_endpoints"]]
            result.append("Possible location plan " + u +
                          " D [text, label page %, candidate sheets, possible line ends page %] " + enc(labels))
            # Detached text can carry the only list of marks. Island text is already on its own line.
            free = [[self.centers.get(k), by_id[k]["text"]] for k in record["context_facts"]
                    if k in by_id and not by_id[k].get("island_ids") and self.literal(by_id[k]["text"])]
            if free:
                result.append("Unattached sheet text [page %, text] " + enc(free))
        return result

    def technical(self):
        focus = set(self.full)
        pictures = {u: 640 for u in self.catalog}
        observations = ["Registered observations [key, criteria, evidence, additional sources]."]
        for k, t in self.measured.items():
            observations.append(enc([k, t["criteria"], t["basis"], t["refs"]]))
        observations.extend(
            [
                "Drawings addressing the same views with matching overall spans " + enc(self.sets),
                "Possible locating drawings and their cuts. Verify their actual role. "
                + enc(self.order_views(self.supports)),
                "Paired section calls [cut, locating drawing, letter] "
                + enc([[k, v["plan"], v["label"]] for k, v in self.section_uses.items()]),
                "Headed layout boundaries [pair, views]. Verify the headings and each set of projections. "
                + enc([[k, *self.idx["pairs"][k]] for k in sorted(self.limits)]),
                "Parallel sets of matching projections under distinct option headings " + enc(self.option_layouts),
                "Complementary projections "
                + enc(sorted([self.aliases[x] for x in tri] for tri in self.ev.doc["tri"])),
                "Pointers or registered spans [source,views] "
                + enc([[s, sorted(v)] for s, v in sorted(self.pointers.items())]),
            ]
        )
        observations.extend(self.map_lines(focus))
        return self.make(
            "technical_groups",
            self.tech,
            recipes.technical_schema(self.order),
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

    def partitions(self, views, *, record=True):
        """Extract alternatives only inside a single proposed product."""
        limits = [
            set(self.idx["pairs"][q]) for q in sorted(self.limits) if set(self.idx["pairs"][q]) <= set(views)
        ]
        if not limits:
            return []
        pages = {self.pages[v] for v in views}
        if len(pages) != 1:
            return []
        headings = structure.option_labels(self.headings[next(iter(pages))])
        if not headings:
            return []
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
            if not record:
                return [self.order_views(c) for c in parts]
            self.reports.setdefault("heading_matches", []).append(
                [
                    {"heading": h, "fact": fact, "views": self.order_views(c)}
                    for (h, (_, fact)), c in zip(sorted(labels.items(), key=lambda a: a[1]), parts)
                ]
            )
            return [self.order_views(c) for c in parts]
        return []

    def group(self, reply):
        self.review = Review(self)
        self.unresolved = set()
        reply = self.review.technical(reply)
        self.validate(reply, recipes.TECHNICAL)
        self.questions = self.review.questions
        assigned = [v for group in reply["groups"] for v in group["views"]] + reply["support_only"]
        # Review has admitted repeated views only with distinct validated portions.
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
        for proposal in structure.regroup_options(self, reply["groups"]):
            members = self.order_views(proposal["views"])
            check(members and proposal["criteria"], "empty_group")
            unique(proposal["criteria"], "criterion")
            unique(proposal["witnesses"], "witness")
            check(set(proposal["witnesses"]) <= self.catalog.keys(), "unissued_witness")
            order = self.orders.get(proposal.get("order_key"))
            if len(members) == 1 and self.pages[members[0]] in self.registers and set(proposal["criteria"]) == {"D"}:
                self.reports.setdefault("to_ownership", {})[members[0]] = "multi-position register only"
                self.orders.pop(proposal["order_key"], None)
                continue
            # Permit type correction with a located position and physical projection evidence.
            supported = bool(order and order["source"] in members and
                             set(proposal["criteria"]).intersection("MGS"))
            # A proven locator or subordinate section still has an independent source test.
            for v in self.order_views(set(members) & self.reserved):
                members.remove(v)
                self.reports.setdefault("to_ownership", {})[v] = "reserved source"
            for v in members[:]:
                if (
                    len(members) > 1
                    and requires_technical_attachment(self.catalog[v]["representation_kind"])
                    and not (supported and order["source"] == v and "M" in proposal["criteria"])
                    and any(not requires_technical_attachment(self.catalog[u]["representation_kind"]) for u in members)
                ):
                    members.remove(v)
                    self.reports.setdefault("to_ownership", {})[v] = "attachment in a technical set"
            if not members:
                continue
            if not supported and all(requires_technical_attachment(self.catalog[v]["representation_kind"]) for v in members):
                self.review.ask("standalone_attachment", members)
                continue
            parts = self.review.options(members, proposal["options"])
            witnesses = self.order_views(set(proposal["witnesses"]) - set(members))
            regions = [r for r in proposal.get("regions", ()) if r["view"] in members]
            groups.append(dict(proposal, views=members, witnesses=witnesses, options=parts, regions=regions))
        # A whole disputed sheet otherwise loses its local recipient before
        # Ownership. Keep only independently supported, non-overlapping drafts.
        occupied = set(assigned) | {u for g in groups for u in g["views"]}
        self.disputed_orders = set()
        for q in self.questions:
            ids = q["affected_ids"]
            detail = self.review.details[tuple(ids), q["question"].strip().casefold()]
            if detail["reason"] != "technical_question" or occupied.intersection(ids):
                continue
            if draft := structure.disputed_set(self, ids):
                groups.append(draft)
                occupied.update(ids)
                self.disputed_orders.update(ids)
                self.unresolved.update(ids)
                self.reports.setdefault("provisional_orders", []).append(draft)
        self.held_views = (held & set(self.tech)) - occupied
        check(groups, "no_usable_technical_group")
        groups.sort(key=lambda g: self.positions[g["views"][0]])
        groups = structure.continuations(self, groups)
        self.groups = {f"I{i:02}": g for i, g in enumerate(groups, 1)}
        counts = Counter(v for g in self.groups.values() for v in g["views"])
        self.shared_views = {v for v, count in counts.items() if count > 1}
        # Whole-island comparisons can never prove claims about a subregion.
        self.scoped = {r["view"] for g in self.groups.values() for r in g.get("regions", ())}
        self.owner = {u: i for i, g in self.groups.items() for u in g["views"]}
        self.reports["conflicts"] = [
            k
            for k in self.measured
            if not self.scoped.intersection(self.idx["pairs"][k]) and len(self.recipients(self.idx["pairs"][k])) > 1
        ]
        for k in self.reports["conflicts"]:
            a, b = self.idx["pairs"][k]
            self.review.ask(
                "measured_split", [a, b], scope="item", pairs=[k],
                question="Do the measured relationships cross an item boundary? " + self.measured[k]["basis"],
                alternatives=["separate items", "one assembly"],
            )
        self.remaining = self.order_views(
            self.full.keys() - self.owner.keys() - self.admin - (held & set(self.tech)) - self.portion_claims.keys()
        )
        self._transfer_regions()
        self.reports["order_facts"] = {}
        for key, order in self.orders.items():
            page = self.pages[order["source"]]
            self.reports["order_facts"][key] = {
                field: [row["fact_id"] for row in self.ev.readings
                        if row["page_number"] == page and order[field] != "-"
                        and " ".join(row["text"].split()).casefold() == " ".join(order[field].split()).casefold()]
                for field in ("mark", "caption")
            }
        self.reports["technical_groups"] = self.groups
        self.reports["retained_sources"] = len(self.full)

    def _transfer_regions(self):
        """Keep references to order keys when IDs do not exist yet. Never fill gaps with a whole view."""
        from .review import separate_boxes

        self.owner_candidates, self.retained_parts = {}, {}
        keys = defaultdict(list)
        for i, g in self.groups.items():
            keys[g.get("order_key")].append(i)
        moves = self.reports.get("continuations", {})
        for s in self.remaining:
            claims = self.reports["view_claims"].get(s, {})
            if not claims:
                continue
            pending = {}
            for order, claim in claims.items():
                ids = keys.get(moves.get(order, order), [])
                if len(ids) == 1:
                    pending.setdefault(ids[0], []).extend(claim["regions"])
            if not pending:
                continue
            self.owner_candidates[s] = pending
            boxes = [box for parts in pending.values() for box in parts]
            if (len(pending) == len(claims) and all(pending.values()) and separate_boxes(boxes)
                    and not any(c["invalid"] for c in claims.values())
                    # Open questions remain on the source. They must not erase its scoped claims.
                    and not any(structure.foreign_without_reference(self, s, i) for i in pending)):
                self.retained_parts[s] = [
                    dict(source=s, owners=[i], kind="evidence", region=box, basis=self.groups[i]["basis"])
                    for i, parts in pending.items() for box in sorted(parts)
                ]
        self.reports["ownership_candidates"] = self.owner_candidates

    def source_facts(self):
        """Evaluate existing source tests at their original resolution before preview reduction."""
        f = self.aliases
        ev = self.ev
        cat = self.context["catalog"]
        owner = {
            self.full[u]: frozenset(self.full[v] for v in self.groups[i]["views"])
            for u, i in self.owner.items() if u not in self.scoped
        }
        tech = set(owner)
        draft = SimpleNamespace(owners=owner, links=[])
        readings, pages, titles, codes, attached = recover.grade_context(self.context, draft)
        heads = joint.titles(cat, readings)
        prior = {}
        facts = {k: v for k, v in self.context_sources.items() if f[k] in self.remaining}
        for source in self.remaining:
            s = self.full[source]
            if s not in cat or s in facts or source in self.supports:
                continue
            typ = cat[s]["representation_kind"]
            here = pages[cat[s]["page_number"]]
            neighbors = {u for p in self.packet.pairs.values() if s in p for u in p if u in tech}
            scope = recover.context_scope(s, "", cat, here, readings, titles, tech, codes)
            if scope:
                facts[s] = {"rule": scope[0], "refs": scope[1], "target": ""}
                continue
            if typ == "specification_table" and (heading := heads.get(cat[s]["page_number"])):
                local = sorted(here & tech)
                mark = heading[0]
                named = [r for r in readings[s] if recover.printed(r["text"]) == mark]
                competing = {recover.printed(r["text"]) for r in readings[s]} & self.product_marks
                if named and competing == {mark} and len({owner[v] for v in local}) == 1:
                    facts[s] = dict(rule="Schedule explicitly names local product " + mark.upper(),
                                    refs=[heading[2], named[0]["fact_id"]], target=local[0])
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
                if case and (not set(case["views"]) <= tech or len({owner[v] for v in case["views"]}) != 1):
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
        facts = {
            s: row for s, row in facts.items()
            if f.get(s) in self.remaining and (not row["target"] or row["target"] in tech)
        }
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
            if u in self.maps or u in self.owner_candidates or any(
                    self.pages[v] == self.pages[u] for v in self.scoped):
                continue
            recipients = self.recipients(self.pointers.get(u, ()))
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
            if self.scoped.intersection(group["spans_mm"]):
                continue
            peers = {self.owner.get(v) for v in group["spans_mm"]}
            if len(peers) != 1 or None in peers:
                continue
            uses = {s: "Coordinated projection calls and overall spans on " + group["drawing"]
                    for s in group["plans"]}
            for s, cut in self.section_uses.items():
                if cut["plan"] in group["plans"]:
                    uses[s] = "Section " + cut["label"] + " on coordinated drawing " + cut["plan"]
            for s, basis in uses.items():
                if s in self.remaining and s not in self.fixed and s not in self.maps and s not in self.owner_candidates:
                    self.fixed[s] = dict(source=s, owners=sorted(peers), kind="evidence", basis=basis)
        self.reports["local_sources"] = self.fixed
        targets = self.targets = [u for u in self.remaining if u not in self.fixed]
        active = set(targets)
        evidence = ["FIXED ITEMS. Context only. Never copy a fixed view as a source."]
        evidence.extend(self.map_lines(active))
        for u in self.order_views(active.intersection(self.owner_candidates)):
            evidence.append("Previous claims to recheck independently [source, item, proposed crop regions] " +
                            enc([[u, i, parts] for i, parts in self.owner_candidates[u].items()]))
        for i, g in self.groups.items():
            marks = [
                (
                    p,
                    (self.pages_meta.get(p, {}).get("stamp_match") or {}).get("text", ""),
                )
                for p in sorted({self.pages[v] for v in g["views"]})
            ]
            evidence.append(i + " | sheets and marks " + enc(marks) + " | " + ", ".join(g["views"])
                            + " | position and portions " + enc([self.orders.get(g.get("order_key")), g.get("regions", [])]))
        for p, ids in sorted(self.order.items()):
            relevant = active.intersection(ids)
            if not relevant:
                continue
            stamp = self.pages_meta.get(p, {}).get("stamp_match") or {}
            local = self.recipients(ids)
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
                if u in self.section_uses:
                    z = self.section_uses[u]
                    evidence.append("Paired section " + z["label"] + " on drawing " + z["plan"])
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
                        evidence.append("Printed readings in original units " + enc(values))
        previews = {u: (1568 if u in self.maps else 640) for u in targets if u in self.images}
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
        reply = self.review.ownership(reply)
        self.assignments = reply["assignments"]
        self.validate(reply, recipes.ownership_schema(self.targets, list(self.groups)))
        uses = {
            "uncertain": reply["uncertain"],
            "uses": [],
            "annotations": [],
            "unrelated": [],
        }
        for row in [*self.fixed.values(), *reply["assignments"]]:
            unique(row.get("owners", []), "owner")
            s = row["source"]
            kind = row["kind"]
            check(s in self.remaining, "unexpected_assignment", s)
            if kind == "unrelated":
                check(not row.get("owners") and "region" not in row, "owned_exclusion", s)
                if any(s in q["affected_ids"] for q in self.questions):
                    self.review.ask("overlapping_exclusion", [s])
                    continue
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
        def technical_views(g):
            portions = defaultdict(list)
            for row in g.get("regions", ()):
                portions[row["view"]].append(row["region"])
            return [dict(source_id=v, scope="region", region=box) if box else v
                    for v in g["views"] for box in sorted(portions[v]) or [None]]

        items = {
            i: {
                "item_id": i,
                "technical_views": technical_views(g),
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
            scoped = a in self.scoped or b in self.scoped
            same = not scoped and a in self.owner and self.owner.get(b) == self.owner[a]
            opts = self.groups[self.owner[a]]["options"] if same else []
            across = any(a in x for x in opts) and any(b in x and a not in x for x in opts)
            blocked = scoped or (same and a in self.unresolved)
            pair_scope[key] = (
                "regional_comparison"
                if scoped
                else "unresolved_partition"
                if blocked
                else "different_options"
                if across
                else "same_assembly"
                if same
                else "different_assemblies"
                if a in self.owner and b in self.owner
                else "source_comparison"
            )
            basis = "D/M/G/S screening: " + self.status[p] + ". No independent direct proof."
            if blocked or key in self.limits or across:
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
        uses_by_owner = defaultdict(int)
        for use in reply["uses"] + reply["annotations"]:
            uses_by_owner[use["source"], use["item"]] += 1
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
                if slot == "uses" and uses_by_owner[u, i] == 1 and "region" not in use:
                    for k, (a, b) in self.idx["pairs"].items():
                        if u not in (a, b):
                            continue
                        v = b if a == u else a
                        if v in self.scoped or self.owner.get(v) != i or k in self.limits:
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
                            claim = {"pair_id": k}
                items[i][field].append(claim)
        excluded = [{"source_id": x["source"], "reason": x["reason"]} for x in reply["unrelated"]]
        check(all(x["source_id"] in targets for x in excluded), "unexpected_exclusion")
        excluded.extend(
            {"source_id": u, "reason": "Administrative document context"} for u in self.order_views(self.admin)
        )
        issues = self.questions
        pending = {u for q in issues for u in q["affected_ids"]}
        self.review.receipt()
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
