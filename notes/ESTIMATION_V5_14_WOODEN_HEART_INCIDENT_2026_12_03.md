# Estimation failures on Labor V5.14, Wooden Heart

Work3.17.4.20. Requested diagnosis completed,3December2026. Implementation,
new AI requests, production writes and deploys were not authorized or performed.
Before assignment remote maind7feb209/branch3080fb6c and records checked: .19 was
latest distinct work, .20 free, same3.17.4block. Current production remains exact
V5.11 rollbackd7feb209, full accepted checkpointV5.4 unchanged.

## Confirmed incidents

All three runs are company080 Wooden-heart, confirmed by persisted server build
labor-v5.14-b20261203161414-price-source-review-safety. Times below are Israel
GMT+2. Detection, OCR and Naming succeeded in all three.

1.18:37, furniture_2_corr.pdf, run_20d96df48d05443f90334fd23538da94,
estimate run_20d96df48d05443f90334fd23538da94_estimate_20261203163628.
Parts Check stops at island-map invalid_response. Saved model response covers
both view-001/002 with accepted projection values, but understanding omits
object-002. Actual validator requires exact coverage of all accepted objects.
Offline replay recovers ValueError: Island Map must classify each input Island
and object. This is not a failed Detection or unreadable PDF.

2.18:38, same bytes/file, run_24100675158d4914894747e0ffe47ea1,
estimate run_24100675158d4914894747e0ffe47ea1_estimate_20261203163759.
All three request responses validate. Model calls view-001 Front elevation and
view-002 Section. The latter is the sole view owned by object-002. Section is
accepted by Island Map, but is not in ELEVATION_PROJECTIONS. orthographic_blocks
therefore passes an empty elevations list into build_report. The shared guard
raises unique elevation IDs are required for either emptiness or duplicates.
There are no duplicate IDs in this failure. The log originally kept only
ValueError, hiding this distinction; exact offline replay recovered the message
and call chain. Do not automatically relabel a real Section as Front or change
Detection identity merely to suppress the exception.

3.18:44, Lev 2.pdf, run_dbde5ede672b441f8ce8352b3ce7a0d4,
estimate run_dbde5ede672b441f8ce8352b3ce7a0d4_estimate_20261203164231.
Parts Check succeeds and its report is persisted. During material allocation
cost persistence, _full_cost_summary -> upsert_rfq_estimate_lines -> PostgREST
execute returns503 with body Service temporarily unavailable. Current handling
marks object failed on this transient persistence error. Authenticated Railway
V5.14 deployment92cf0f21-20c2-4431-91d0-5a4b3d761b62 logs confirm the complete
stack. This is a database/API availability failure, not model JSON generation;
APIErrorFromJSON is the SDK attempting to parse the plain-text503 response.
Underlying reason for the service's503 is unknown, no vendor-incident claim.

## Reproduction and release attribution

Original furniture_2_corr.pdf SHA256
`a90dc365759cd1e4ea0d3e2afa71058cac6d0a896ce03a8787fec4e8e09c7df0`,119214bytes,
retrieved read-only through the existing company-bound integrity-checked loader.
Both runs' frozen inputs, Detection/OCR and provider responses were read from
production. Offline replay on currentV5.11 code with network socket connections
blocked reproduces both failures. All6 effective request fingerprints match the
production requests byte-for-byte. No fresh provider request, no AI cost.

Git blob comparisons prove10actual failure-path files identical in original
V5.11 5fec2628 and V5.14 62613905, including Parts Check request/validator/native
block builders, Estimation runtime, cost persistence and repository. This shows
both Parts Check failures remain possible onV5.11 with the same inputs/responses.
No V5.14-specific causal change is established. It does not prove every unrelated
V5.12–V5.14 change harmless or diagnose the vendor's internal503 cause.

Lev2 source SHA256
`b69e132814531862c1abbf2ea3910e0221ab013dd2d0fb184400149d6ec02b1d`
is identical for failedV5.14 and post-rollback
run_768c6d38d52d4669af9980a28fbf7cfd. The latter reaches review_required /
material_plan_needs_review without technical failure. That is a calculated
reviewable result, not a claim that all pricing assumptions are approved.
furniture_corr.pdf run_5e93d93f938145c881a88a062048afda reached review_required
onV5.14 between the failed attempts, but follow-up work3.17.4.21 established its
total was0. The earlier status-only assessment was incomplete: this was technical
completion with empty parts, not evidence of a useful calculated result. See
[zero-cost diagnosis](ESTIMATION_V5_11_ZERO_WOODEN_HEART_2026_12_03.md). Therefore
this was not a complete technical outage, but this file did not price correctly. No successful post-rollback retry
of furniture_2_corr.pdf was present in the inspected snapshot; replay establishes
that rollback alone cannot remove these two failures.

## Product consequence and next decisions

Current failure handling turns an incomplete model response, a supported
projection without an applicable downstream route, or one transient DB error
into technical Failed. The third case loses the successful user-visible result
although expensive Parts Check work is already available. These boundaries need
separate acceptance criteria before a repair, not a blanket model retry or
another blind rollback. Proposed repairs are recorded as unapproved pending
items in the authoritative TODO. Do not re-enable withdrawnV5.12–V5.14 features.

Evidence: .artifact-work/estimation-v5.14-incident-20261203, failed-runs.json,
failure-details-and-comparison.json, frozen parts-replay-packets.json, original
PDF, replay_parts.py, offline-replay-results.json, per-run island-audit.json,
failure-path-source-comparison.json, railway-log-evidence.json and diagnosis-
summary.json. Private source/model payloads stay local; no commit or upload.

## Owner clarification and causal reassessment

The owner clarified after the mechanical diagnosis that furniture contains one
physical/commercial object, whereas Detection published two. Treat this as the
owner's expected identity, not as independently completed visual adjudication.
The failed furniture_2_corr runs contain locked object-001 Wardrobe and
object-002 Wardrobe interior. Estimation is bound to that partition and requires
both object results. Thus missing object-002 understanding / Section-only
object-002 can be downstream manifestations of an incorrect initial split.
The prior diagnosis proved the immediate rejection and exception paths; it did
not establish that two independent objects were the correct source truth.

Withdraw the inference that response repair forcing a second object should be
the first fix. First verify Detection grouping / expected identity for this
source, then the handoff contract and supported Section route. Do not invent a
second physical item, reclassify Section as Front, or weaken object coverage.
Keep the third Lev2 Supabase503 incident independent.

There is no failure-specific reason to selectV5.11 as the repair base: it is
merely current production after the owner's rollback. Current scope is diagnosis
and clarification; the withdrawnV5.12–V5.14 features stay withdrawn. Original
failure-path parity and all6matching replay fingerprints remain valid.

Version distinction: V5.12 changes whole-sheet attribution between display
scopes/shared0, exact financial input/rounding presentation, canonical title
projections, file-version source labels, Contacts/PDF and spacing. It does not
change the Parts Check object-construction pipeline. V5.13 changes late Naming
persistence/Project projection and branding/PDF contacts. V5.14 changes Price
Sources ready-to-Review guards. Detection recognition, Parts Check and the
failure-path construction/persistence functions compared above are unchanged.
The V5.12 purchasing-attribution change is a real financial-layer change, so do
not describe every kind of calculation as byte-identical.

## Provided originals and confirmed source identity

Owner supplied Desktop/SAMPLES/Lev/furniture_2_corr.pdf and furniture_corr.pdf.
Both hash-match the respective production originals already inspected. Poppler
rendered both complete relevant pages. furniture_2_corr shows one wardrobe,
labelled exterior view (מבט חוץ) and interior view (מבט פנים). This confirms
that Wardrobe / Wardrobe interior are two views of one commercial object, not
two independent furniture items. Detection's split is a confirmed grouping
error for the owner's intended estimate. The stage-2 Section classification
also does not describe a separate object needing its own facade.

furniture_corr is a separate one-object built-in reception/cabinet composition,
with elevation/plan and reference render. The inspected V5.14 saved estimate
run_5e93d93f938145c881a88a062048afda has one Reception counter and reached
review_required, not a persisted technical Failed. Do not conflate this snapshot
with the two failed furniture_2_corr runs or Lev2's independent database failure.
A later run_0cd383e7bc344716aae66b7733d5fe3b has no estimate in the inspected
snapshot, which alone does not establish an Estimation exception.

Cycle failure for furniture_2_corr: frozen Detection has2objects; Estimation
requires complete output for2IDs; missing second understanding or unsupported
Section-only second object rejects the report; wrapper returnsNone; parent marks
both estimatesFailed. This explains the incomplete cycle. It does not prove a
corrected1object input will produce a fully correct successful calculation; that
needs its own accepted fresh run. No synthetic merge, model repair or deploy was
performed. Why Detection chose the split remains a separate pending diagnosis.
