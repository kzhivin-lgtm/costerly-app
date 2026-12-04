# Labor V5.17: source-grounded Detection geometry

Work3.17.4.29, owner-approved implementation/test release,4December2026.
Runtime publication and full owner acceptance are separate; deployment evidence
is appended after the required exact-SHA gate and actual delivery checks.

## Objective and protected behavior

Prevent the reported bbox/core_bbox mismatch from terminating the user cycle.
Repair the earliest invalid Discovery boundary before any Membership crop.
Preserve complete physical views, object IDs, page coordinates, classifications,
commercial grouping, source evidence and all V5.16 Estimation/UI behavior.
The initial Discovery prompt/schema/model and all Estimation source are unchanged.
No SQL migration, company catalog/settings writes, historical PDF/XLS rewrite,
new UI notice, timer, polling or background worker.

## Implementation

- One document-scoped guard validates page/frame, integer nonnegative positive
  boxes and relational containment before downstream crops. Single, batch and
  coverage recovery share it; model-derived scan inventory uses the same guard.
  Source-authored native graphic maps remain immutable with their existing strict
  source validation, no new model-based coordinate rewriting.
- Automatic recovery changes only the outer envelope, using a unique same-page
  Mistral graphic source candidate containing both original boxes. Candidate must
  fit the source frame and overlap no neighbouring physical core. Physical core,
  IDs, roles and other groups are retained. No broad source union or core clipping.
- Missing/ambiguous source support allows at most one corrective model completion
  per document across all guarded phases. It sees affected original pages, source
  frames, neighbours and precise errors. Exact group-ID/count contract allows only
  bbox/core_bbox changes. Existing input/output budgets apply. Corrected output
  must revalidate and cannot newly claim a neighbouring physical core.
- Repeated invalid output exhausts the budget and retains the existing controlled
  failure. There is no endless retry, guessed successful estimate or silent view
  removal. This reduces the observed failure class, not a guarantee against all
  recognition failures.
- Existing usage diagnostics retain original/canonical coordinates, source IDs,
  correction result, provider request ID, request/image/response hashes and cost.
  All new completion tokens are counted on success and failure.

## Source evidence and verification

Source furniture_corr.pdf SHA256:
14114e33885e8b378d0a95a46d3ec92d172f74fb5d3454c2c24c58922afac07e.

[verified] Exact persisted failed Discovery from event
38770d63-2db5-45cd-86eb-efc62b1b3970 recovers G-P1-01 envelope from
CR-P001-001=(368,361,1908,1559), preserving physical core
(380,367,1900,1417). No corrective model call is needed. Fresh Membership keeps
one commercial object. NEW local immutable Estimation handoff includes front
and top regions. Fresh Estimation completes:52parts/8material lines,
raw material4720.15168ILS, no unresolved material demands. Local full canonical
cost with read-only company080 settings, blocked network and persist=False:
materials4841.54/labor1078.27/net6547.79/total7726.39ILS, partial=true.
Detection was saved and reused after a local test-reference-format error;
no repeated paid Detection was used to fix that operator error. Test references
use the private evidence URI format but were not uploaded or written to DB.

[verified] Independent fresh Discovery/Membership plus fresh Estimation with
frozen original OCR/router completes130.72s:1object/53parts/6material lines.
The new guard actually triggers on a1px title-block containment error, makes one
corrective call and proceeds. Both physical front/top regions stay intact.
Canonical local cost is positive:materials3414.16/labor950.27/net4917.86/
total5803.07ILS. Calculation remains partial:main worktop material30mm has no
resolved family/quantity. Model interpretation and broader Estimation quality
are not accepted by this Detection release; this is retained under .25-.27.
No claim of a complete fabrication-ready BOM or all-source-operation pricing.

[verified] Saved valid Adda8groups and Lev2 4groups pass unchanged with zero
extra requests. Measured guard times0.00035s/0.000254s on these saved inputs.
Targeted128tests pass (single/batch, source capability, evidence/frame contracts).
Final guard suite37tests additionally covers source-degraded inventory success,
one correction and repeated-invalid accounting. Existing helper tests remain;
no original check/timeout/assertion was removed or weakened.

[verified] An extended non-required test_agent_timing run has one pre-existing
literal assertion failure in test_last_estimate_uses_its_native_callback_without_outer_transition_shell.
Both that test and ui/js_guards.py are byte-identical to published V5.16.
Receipt extended-suite-baseline-equivalence.json records this. The existing
required release suite is retained and must pass; the unrelated assertion was
not edited to manufacture a green result.

Artifacts: local .artifact-work/labor-v5.17 contains failed-discovery/fresh
provider outputs, new local handoffs, Parts/material/full-cost results,
frozen-source-controls.json and all local/official release receipts.
The incident directory retains original events and source/prototype evidence.

[verified] Final local Python contract1932passed,34warnings,6subtests.
Local full browser and clean exact-SHA remote gate passed; no existing required
assertion, workflow, timeout or publication barrier was weakened.

## Rollback and publication

Remote annotated tag labor-v5.16-before-v5.17 targets the exact published
cb2bd4508dc77d577ccbe25831399388cdadf5cc. It is a technical rollback source;
full owner-accepted product checkpoint remains V5.4. furniture_2_corr commercial
partition/Section-only blocker3.17.4.20 remains outside this task.

Publish only with tools/promote_ui_release.py after the exact SHA passes the
full required GitHub UI gate; verify official archive/shards, strict main rule,
Railway title/ACTIVE and actual Core/wrapper/reload/secondary-tab/handoff.
Runtime title: Labor V5.17: source-grounded Detection geometry.

## Verified publication

[verified] Runtime `bcc586418e3c5e7886dfca9a069c9f7d72ade992`, build `labor-v5.17-b20261204082843-source-grounded-detection-geometry`. Final local1932Python/6subtests and all11browser suites passed (full local677.399s; final expanded unit33.011s). Clean exact-SHA GitHub1932Python/11browser/4shards passed318.495s. [UI gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47298884727/job/144927943830). Official artifact15824171773, SHA256 `b430777ab98206c8ae28b07ecc4da5ce6105add02b2f6c549831d4681f8dd96e`, CRC/shard hashes/reaggregation verified. Protected strict main/no-bypass publisher passed. Railway ACTIVE/success `0df82efa-ce09-44a7-8af8-f0fe52e6183e`, title `Labor V5.17: source-grounded Detection geometry`. Actual Core/meta/executed wrapper/version.json/reload/secondary-tab/zero-Core-before-grant/handoff passed2026-12-04T08:45:36.238Z. No SQL migration, company catalog/settings writes or historical issued-file regeneration. Technical rollback remote tag labor-v5.16-before-v5.17 retained; full accepted product checkpointV5.4 unchanged. Owner acceptance of this test release and full Estimation quality remains pending.

Separate legacy Workers Builds: costerly-app check failed again. Its output only links the external build and contains no diagnostic error; underlying cause unknown. Required UI gate, Pages, Railway and actual public delivery are independently verified. The existing deferred Workers item remains deferred.
