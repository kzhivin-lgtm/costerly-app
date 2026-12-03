# Labor V5.10, historical File Review and waiting states

Status: technically verified and published. Fresh owner acceptance remains pending. Owner explicitly approved the three-part package and final file-level structure. Work3.17.4.13 continues the existing3.17.4 block; waiting copy continues3.17.4.6. Protected accepted checkpoint remainsV5.4, current productionV5.9 runtimeecd2e770f148496ef9f47f4f06efc835b15bb5dd.

## Approved result

Keep the current All Projects presentation and its existing columns. All Projects / Grouped by Partner, then Partner→Project→File→Versions→Subversions. The File level remains even for one PDF. No Calculation group. Open File Review at each saved version. Only versions with subversions get an arrow,22px child indent. Saved per-version objects/quantities, amount/date/PDF/XLS stay attached to that snapshot.

Only All Projects Open File Review establishes a revision lineage. Opening V4 or V4.1 creates an independent working RFQ/estimate and the next issued result is V4.n. No deeper decimal tree. A freshly uploaded full calculation creates the next major version of the source file. Save Changes saves the working draft, Generate Proposal creates an immutable issued revision. Ordinary paths never manufacture restore provenance. Existing issued records/documents and source run are never updated by opening.

## Implementation and evidence

Lineage lives in the existing immutable project_versions.snapshot. Internal unique integer version_number is preserved. Display numbering is separate and shared by history, PDF and XLS. An idempotent restore RPC clones the frozen estimate/objects/lines/material plan and manual overrides in one transaction. Exact included names/quantities come from the frozen calculation. New snapshots freeze complete File Review too; old snapshots recover ignored membership from the saved scope, while historical ignored names/secondary Detection metadata were not separately frozen and use the persisted source.

Presentation crops are server-copied to the new run before the database transaction, with bounded4way joining, no timer or background job. Retry accepts an existing copy only after byte equality. Parts Check is read by its saved source hash and rebound to new draft/input IDs. Immutable input/result provenance remains explicit, with source Detection/OCR constrained to company and issuance cutoff. No model call occurs merely on opening. Actual material/object-scope edits retain the existing recalculation pipeline.

A pristine restored calculation skips automatic current-norm refresh. Its commercial policy is frozen from the issued source; an actual cost/plan change rejoins the existing cost path. Ordinary RFQs retain their original path and incur no extra restore query.

Waiting uses shared CSS-only suffix clipping, fixed geometry and reduced-motion support. Approving unchanged, Saving spinner retained and Calculating removed. Last Estimate has action-specific Opening Last Estimate. Local catalog/price updates and retained Loading Object Detail follow the dots rule. No punctuation timer/observer/network loop.

Read-only preflight verified the live finalization function body against the prior tracked migration. Hashce6ac551dc91b9f9f19dd92b62ae12b29df52e12edbf0f216ae53cb732fdcfef. Only custom trigger on cloned tables is project_canonical_object_name, which reads the cloned detected objects. New SQL was subsequently applied and verified in the publication receipt below. Migration preserves the old runtime's integer display contract during rolling deployment.

Transaction-local real AddaV4 replay passed:2objects/35lines, costs/overrides, frozen names/QTY, ignored selection, V4.1→V4.2→V4.3, fresh uploadV5, retry and cross-company rejection. Original issued snapshot unchanged, production writes0. Actual Project loader under deliberately different current policy preserves frozen prices and total. Receipt: /Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.10/sql-restore-replay.json.

## Intermediate failures and verification status

Initial targeted run169passed,2assertions encoded superseded Calculation/no-button requirements. Updated only those explicit owner supersessions and retained history/download/security checks. Further targeted run179passed.

Temporary SQL fixture required excluding generated columns and scoping pricing_overrides through owning estimates, because that existing table has no company_id. Those were fixture setup errors, not production data writes. A test then exposed stale File Review widgets across restoration; the callback now clears those object-specific browser values before applying saved edits.

Initial full unit1757passed/1failed: an inserted synthetic scenario matched the wrong history_path occurrence and broke fixture indentation. Corrected the placement, then a full unit passed. Initial browser startup lacked an installed Playwright headless shell; use the existing COSTERLY_CHROME setting, no dependency change. Navigation and Calculation passed. The new Objects restore/failure/retry path completed, but its final assertion incorrectly waited for an intentionally hidden marker to become visible. Changed it to attached plus a separate visible detected-title assertion; the deadline was not extended.

Final local unit1759 and all11browser suites passed. The full browser run began on the runtime-frozen first candidate; the final candidate only changed the test measurement synchronization and this protocol. The clean exact-SHA GitHub gate passed1759Python/11browser suites, with4shards reaggregated and archive hashes/CRC verified. Public Core-wrapper delivery also passed. A real authenticated owner editing/issuing flow remains untested by this technical rollout: the accessible browser inventory had no authenticated production session, so synthetic UI and transaction-local real-data evidence are reported separately. No test suite, original assertion outside approved UI supersessions, timeout, gate or remote rule is weakened. Fresh owner acceptance remains separate.

## Publication and rollback

Final promoted Git subject starts Labor V5.10. Apply only the exact checked migration, verify grants and unchanged old issued snapshots, then use the protected publisher after exact-SHA GitHub gate and local complete coverage. Check actual Core/meta/executed wrapper/version.json, reload and handoff. No direct unchecked main push. Rollback restores the previous runtime through the same gate; keep issued snapshots/documents and new working drafts, no destructive reverse migration. The old runtime cannot render new decimal history labels, so rollback is an operational fallback, not acceptance of its display of new revisions.


Candidate62a91f994906d8576fadad71e68ad25b9252a481: clean GitHub unit1759passed and navigation group passed. Calculation failed on the pre-existing File Review closing-gap check immediately after viewport5120x2800→1758x933: measured14.421875px vs required26, while content gap28 was correct. File Review markup/styles are unchanged, and local Navigation/Calculation pass. The leading explanation is a stale pre-resize scroll offset, not a confirmed product CSS cause. The measurement now awaits a layout frame before scrolling and, if the container is still short of its current scroll end, reapplies that end once before measuring. Existing26px/28px assertions,2px tolerance and deadlines remain unchanged. This is a bounded test synchronization experiment; no product spacing/style is adjusted. Failed run47104226874, job144245679809, artifact15718790048 (0ecd95bfae727fbb10bb1ea56dfacbb060aa350b455e4b9f263f5ceb3e48fa4a), excerpt retained in the release artifact folder.

## Published technical release

Work3.17.4.13 and waiting-copy3.17.4.6, Labor V5.10. Runtime `dd1909f170c63a3f7c2a69e2a54ae3c53e5d1a99`, build `labor-v5.10-b20261203115546-project-version-restore`. Promoted by `tools/promote_ui_release.py` through the active exact-SHA gate, never an unchecked main push. Git subject: Labor V5.10: saved File Review, project history and waiting states. Gate [47105332179](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47105332179/job/144252565106); official artifact15721250271, SHA256 `70b097a5fec109739ccd5b301bffeec452bbedece2197e43ea0d5dc1d65fbb46`. Local1759unit/11browser and clean remote1759unit/11browser passed. No assertions/tolerances/timeouts were weakened, no product File Review CSS changed. The initial resize failure mechanism remains a likely measurement race, not a confirmed historical product cause.

Exact migration SQL SHA256 `47ff8ba314d4743f82911d422196adf711928fb9ff3d89e446f7f61f30db8735` applied. Both live function bodies match the checked source; restore execute is service_role only, anon/authenticated false. All9existing issued rows are byte-equivalent as JSON before/after the DDL. Railway succeeded; public Core/meta/executed wrapper/version.json all equal the expected build at2026-12-03T12:32:47.205Z. Reload, secondary-tab suppression with zero early Core requests, and handoff passed. Evidence root: `/Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.10`.

Owner acceptance is pending. Recommended next action: open an existing Adda version in All Projects, edit the isolated File Review, then issue its next Vn.m proposal. The previous accepted full checkpointV5.4 is unchanged. Existing snapshots/PDF/XLS remain preserved. No paid recognition was run for this verification.
