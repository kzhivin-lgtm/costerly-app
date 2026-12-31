"""Preserve one directed observation for each substantiated source and target group."""

import re
from collections import defaultdict

from .contract import GEO, MEDIA


def supported_uses(rows, tasks, ctx, owners, queued_sources, unresolved):
    """A directed observation is a candidate. Require corroboration per owner.
    Use the directed fact once and retain corroborating IDs. No inferred ownership via photo pairs.
    """
    cat = ctx["catalog"]
    links = defaultdict(lambda: defaultdict(list))
    seen = []
    for k, row in rows.items():
        for f in row["facts"]:
            if "source_id" not in f:
                continue
            s, t = f["source_id"], f["target_id"]
            record = {
                "source": s,
                "target": t,
                "task": k,
                "decision": "open",
                "proof": [],
            }
            seen.append(record)
            if s not in unresolved:
                record["decision"] = "previously resolved or disputed"
            elif t not in owners or s in owners:
                record["decision"] = "target outside established technical owners"
            else:
                links[s][owners[t]].append((t, k, f, record))
    proposed = {}
    for s, variants in links.items():
        allowed = []
        for group, claims in variants.items():
            proof = []
            evidence = []
            if cat.get(s, {}).get("representation_kind") in MEDIA:
                # Check the text separately from proposed owners. Require an explicit
                # visual correspondence for THIS technical group, not just a nomination.
                for k, pair in tasks.pairs.items():
                    if s not in pair or not group.intersection(pair) or k not in rows:
                        continue
                    for obs in rows[k]["facts"]:
                        if (
                            obs["criterion"] == GEO
                            and obs["kind"] == "correspondence"
                            and obs.get("source_id", s) == s
                        ):
                            proof.append(k)
                            evidence.append(obs["observation"])
            elif s not in cat or not any(
                f["kind"] == "contradiction" for f in rows[s]["facts"]
            ):
                for t, k, f, _ in claims:
                    if f["kind"] == "correspondence" or (
                        s not in cat and f["kind"] == "scope"
                    ):
                        proof.append(k)
                        evidence.append(f["observation"])
            if s in cat and s not in queued_sources and not proof:
                # Test only a source-backed multi-span case. Compare the author's printed
                # readings from the same sheet to actual target occurrences, without scale guesses.
                target_values = defaultdict(dict)
                for y in ctx["inventory"]:
                    if (
                        y["group_id"] in group
                        and cat[y["group_id"]]["page_number"] == cat[s]["page_number"]
                    ):
                        for v in y["occurrences"]:
                            if v.get("value_mm") is not None:
                                target_values[y["group_id"]][v["original_text"]] = v[
                                    "occurrence_id"
                                ]
                printed = {
                    v["text"].strip(): v["fact_id"]
                    for v in ctx["provisional"].readings
                    if v.get("ocr_kind") == "dimensions"
                    and s in v.get("island_ids", ())
                }
                values = {}
                for t, _, f, _ in claims:
                    tokens = set(
                        re.findall(r"(?<![\w.-])\d+(?:\.\d+)?(?!\w)", f["observation"])
                    )
                    for number in sorted(
                        tokens & printed.keys() & target_values[t].keys()
                    ):
                        values[number] = (printed[number], target_values[t][number])
                if len(values) >= 2 and len(
                    {x for v in values.values() for x in v}
                ) == 2 * len(values):
                    proof = [x for v in values.values() for x in v]
                    evidence = [f["observation"] for _, _, f, _ in claims]
            if any(f["kind"] == "contradiction" for f in rows[s]["facts"]) or any(
                f["kind"] == "contradiction"
                for k, p in tasks.pairs.items()
                if k in rows and s in p and group.intersection(p)
                for f in rows[k]["facts"]
            ):
                proof = []
            for t, k, f, rec in claims:
                rec["proof"] = proof
                rec["decision"] = (
                    "corroborated" if proof else "no corroboration for owner"
                )
            if proof:
                chosen = next((rec for rec in claims if rec[1] in proof), claims[0])
                t, k, f, _ = chosen
                allowed.append(
                    (t, k, " | ".join(dict.fromkeys([f["observation"], *evidence])))
                )
        # Withhold a partially supported shared source rather than claiming complete scope.
        all_claims = [x for x in seen if x["source"] == s]
        if (
            allowed
            and len(allowed) == len(variants)
            and all(x["proof"] for x in all_claims)
        ):
            proposed[s] = allowed
        else:
            for rec in all_claims:
                if rec["decision"] == "corroborated":
                    rec["decision"] = "incomplete multi-owner scope"
    return proposed, seen
