# furniture_corr, Detection core bbox validation failure,4December2026

Work3.17.4.29. Original diagnosis below preserved as historical evidence.
Owner-approved Labor V5.17 implementation and downstream results are recorded
in LABOR_V5_17_IMPLEMENTATION_2026_12_04.md. No company-data write or schema change.

[verified] Wooden Heart/company080, event38770d63-2db5-45cd-86eb-efc62b1b3970,
file furniture_corr.pdf,09:21 local,4December2026. Event has no run_id.
Detection single_pass, batching inactive, five discovered visual groups.
G-P1-01 is the front elevation. Model proposal and final registry audit preserve
identical inconsistent boxes in the3309x2339 Fusion coordinate frame:
- bbox=(375,567,1717,1547)
- core_bbox=(380,367,1900,1417)
Core escapes200px above and183px right. Strict validation stops Detection before
Estimation. This is not rounding, Estimation geometry or Hebrew decoding.

[verified] V5.15 runtime ec988a08 and published V5.16 cb2bd450 have identical
agents/Detection source, prompts, dependency locks and upload entry points.
Only observability build stamp changes alongside Estimation files. Remote
main cb2bd450 / branch83831715 were checked; .28 is last assigned objective,
.29 absent from authoritative TODO/Done/Release records. This incident is a
separate outcome from .20 wardrobe commercial grouping/Section-only failure.

[verified] Existing _v644_validate_batch_core_geometry repairs a valid escaping
core by replacing it with bbox, but runs only on batched/recovery paths. This
single-pass response bypasses it and reaches the common strict normalizer.
Offline replay of the saved payload reproduces the exact error; invoking the
existing repair on a copy passes geometry validation with outer bbox/IDs
unchanged. This proves the boundary mechanism only, not successful full
Detection or correct visual ownership.

[likely] Visual inspection of the original PDF raises a substantive concern:
the outer envelope begins below the upper physical extent of the elevation,
while core includes that extent. Blind core-to-envelope fallback can therefore
make validation pass while cutting real source geometry. Do not treat the
existing batch fallback as an accepted fix for this incident without spatial
verification. Alternatives for discussion: source-grounded bounded correction
or a justified deterministic envelope reconstruction; preserve original boxes,
source IDs, page frame and audit. Do not weaken the validator or silently lose
source evidence. Full corrected Detection/Estimation remains unverified.

Evidence: local artifact-work/detection-core-bbox-20261204 contains original
failure-events.json, geometry-replay.json and rendered source-page.png.

## Previous successful response comparison

[verified] Successful event eb3eb119-8b70-475d-a565-9bdf5d18efa9,
3December22:35 local: bbox=(375,217,1908,1550), core=(380,370,1900,1417).
All five cores fit their envelopes. Failed4December09:21 response keeps almost
the same physical core but shrinks its envelope: top217->567, right1908->1717.
Containment therefore fails in the new response. Discovery model claude-haiku-5-5,
prompt version, output budget8192, prompt/context lengths3828/3556, input8713tokens,
image bytes198416, candidate regions and coordinate frames match in persisted
metadata. [unknown] Full byte-identical API request and provider-internal cause
of output variation were not established. Identical model names/parameters do
not establish deterministic provider output. Comparison receipt is saved as
previous-success-comparison.json. This is not evidence of a Detection code change.

## Source-supported correction proposal, owner discussion

[verified] The original Mistral candidate CR-P001-001 is
bbox=(368,361,1908,1559). It contains BOTH returned boxes, and is the unique
same-page candidate that does so. It contains no other discovered group's core.
The available source therefore already supports a complete outer envelope.
The model's proposal shrank the envelope despite this input. The inconsistent
coordinates are already in proposal_model_payload and survive unchanged into
registry_decision_audit. No between-stage coordinate conversion introduced them.
The prompt names Fusion as the common frame and defines bbox as core plus
attached evidence. JSON schema checks scalar/structural shape, while relational
containment is checked late by runtime. The single-pass path proceeds to
conflict handling/membership crops before reaching that strict check.

[verified] Offline prototype changes ONLY G-P1-01 bbox to this existing source
candidate. All five groups then pass strict geometry validation. Physical core,
other groups, classifications and document scope are unchanged. This is not a
full corrected Membership/Detection/Estimation result. Receipt:
source-anchored-prototype.json. No model call or production/runtime write.

Agent recommendation, not approved implementation:
1. Centralize the geometry contract immediately after Discovery, before any
   membership crops/relationship work, consistently across request paths.
2. For an escaping core, reconstruct the evidence envelope only when an
   unambiguous same-page source candidate supports it, both boxes remain covered,
   source frame/page bounds agree and no other Island core is claimed. Preserve
   the physical core, IDs and original source/audit. Do not blindly shrink core
   to the invalid envelope or expand envelopes without source support.
3. If source support is missing/ambiguous, one bounded corrective request for
   invalid groups with the original page/context and precise validation feedback.
   No extra calls on ordinary valid requests, no retry loop or new UI controls.
4. Revalidate the entire contract; unresolved invalid geometry must remain a
   controlled failure, not a false successful estimate with cropped evidence.
5. Test this source, prior accepted controls, batch and single-pass paths;
   verify source completeness and downstream membership, not only JSON validity.

[unknown] Provider-internal cause of the particular coordinate choice cannot be
established from these persisted records. Same metadata is not a byte-identical
request proof. This proposal handles observed output variation without claiming
its provider-internal cause diagnosed. Work remains3.17.4.29, owner decision pending.

## Proposed release: Labor V5.17

Owner explicitly corrected the requested label from Labor V9.17 to Labor V5.17.
Continue Labor work and3.17.4.29; no new major/block or reuse of historical
Estimation9.17. This confirms the release name, not implementation approval.

Proposed objective: recover source-supported Discovery geometry inconsistencies
before any downstream crop/ownership review while preserving complete physical
views, existing valid responses, object identity and V5.16 Estimation behavior.

1. Use one geometry validation/reconciliation entry point immediately after
   Discovery on single-pass and batched paths, before crops and Membership.
   Page/frame, numeric shape, positive area and core-within-envelope are checked
   together. Keep the downstream strict check as an invariant, not a late repair.
2. Treat source-anchored correction as a bounded exception: only a unique
   same-page source region containing both proposed boxes, preserving page bounds
   and not newly claiming another physical core can reconstruct the envelope.
   Automatic correction preserves core/IDs/classifications; do not clip core or
   blindly union unrelated regions. Source support is proved
   on the frozen failure, but a generic implementation remains pending.
3. When source support is missing or ambiguous, allow at most one corrective
   model call for the invalid regions, with original page/context and validation
   error. Valid ordinary requests get no extra calls; use existing job/timeouts
   and cancellation, no background worker, polling loop or new UI controls.
4. Revalidate corrected output before Membership. If still invalid, retain the
   existing controlled failure instead of silently dropping physical evidence
   or producing a misleading successful estimate.
5. Extend existing diagnostics with original/canonical boxes, source candidate,
   applied rule, provider request ID and reproducible request/image hashes.
   Keep source/audit, no new storage subsystem or database migration proposed.
6. Acceptance: saved failure recovers full front extent; valid single/batch
   controls remain equivalent; ambiguous/neighbor/out-of-page cases do not
   auto-expand; one-call bound is respected; fresh furniture_corr completes
   Detection and reaches Estimation. Run accepted Adda/Lev2 and mandatory exact-SHA
   release gate; verify Railway/Core/wrapper after an approved implementation.
   A geometry-contract-only pass is insufficient for acceptance.

Suggested runtime title: Labor V5.17: source-grounded Detection geometry.
The broader one-box model-output redesign remains an alternative for later
consideration, not approved work in this proposal. Wardrobe commercial identity
and Section-only failure (.20), and unfinished Estimation recipes (.25-.27)
remain their own outcomes. No runtime source, models or deployment changed.

## Implementation authorization

Owner approved the proposed Labor V5.17 recovery and bounded correction flow on4December2026, with user-visible failure avoidance as the product objective. Work remains3.17.4.29. Preserve exact published V5.16 cb2bd450 via remote annotated rollback tag labor-v5.16-before-v5.17. Full accepted product checkpoint remains V5.4. Runtime changes below are experimental until relevant checks, complete downstream evidence and required release gate pass.
