# Labor 7.2.2: Document Units and Purchase Price Saves

Status: published and technically verified9December2026. Fresh model-output
and owner acceptance of the full Estimation benchmark remain pending.
Work3.17.4.43 (shared facts), existing3.17.4.11/12/.38 (Object save/prices/UI).
Branchcodex/labor-v7-2-2-units-object-prices. Runtime checkpoint90df4b79/Labor7.2.1.
Protect unrelated7.1.10 release-note changes and the node_modules link.

## Agreed behavior and changes

Reuse the established Detection unit inference. Its final resolved unit is stored
in the cycle-scoped registry and consumed when normalizing semantic dimensions.
Do not re-infer a unit for each caption or demand a correctly OCR-read abbreviation
after the unit is resolved. Explicit local units retain precedence. Unknown or
conflicting units, ranges and other dimensional quantities remain local unresolved
claims; independent dimensions in the same sentence/block survive. Original text,
normalized typography, source IDs and inheritance reasons remain available.

Shared quote normalization handles spacing, Unicode quotes and dash variants.
Anchor resolution still requires the exact physical value, owned scope and a
code-issued source/reference or its existing unambiguous alias. Numeric/source
identity and cross-run/company/hash integrity checks remain strict. No new unit
inference algorithm, generic OCR call, cross-run cache or model retry is introduced.
Other uncertain source text remains available to interpretation; this is not a
claim that arbitrary spelling or numeric errors can always be corrected safely.

Object Unit Price saving uses the existing price-only write and dependent-cost
projection. Actual7.2.1 runcc69266 records3TypeError failures in that path.
The saved JSON contains labor_hours as text, and reprice_overhead_materials compared
it to integer0. Converting that accepted numeric value at the comparison fixes
the reproduced failure, without recalculating unchanged Labor/Coating/monthly
allocations. Existing integer prices, manual offer propagation, purchasing,
input styling, catalogs and issued history remain protected.

Workflow step labels now read Save Prices / Save Project, matching the existing
buttons. No new UI, pending state, timer, observer or request is added.

## Verification

Before repair, persisted-hours regression fails with the same str-versus-int
TypeError; the live numeric fixture passes. After repair the targeted160tests
pass, including real first-launch handoff and missing/wrong hash rejection.
Additional cases cover independent dimensions after a range, conflicting unit
context and typography without changing reference/value/owner identity.

Offline actual saved Furniture1 responses through the real Parts pipeline restore
1900x460x40 and1110x360x40 worktop surfaces and1900x200x40 shelf. All7archived
responses validate, with0new model calls. Other3inventory reconciliation findings
remain. This proves the deterministic dimensional repair, not fresh recognition
or full source/financial completeness. Evidence:
/private/tmp/labor722-verification/{registry.json,report.json,stages.json,replay.log}.

Saved actual price snapshot reproduces the old exception and, after repair,
passes the real incremental allocation/save/receipt/reopen path with identical
Labor/Coating and unchanged purchasing. DB/catalog boundaries use local in-memory
stores; no production financial write or paid recognition run was made. Evidence:
/private/tmp/labor722-verification/{save-price.py,save-price.json,save-price.log}.

Runtime candidate88858bf2787c0b38cacb136df146c1f98873a031, build
labor-v7.2.2-b20261209071953-units-purchase-prices. Full local Python2296tests and
6subtests passed. First local browser attempt stopped during Navigation with
ENOSPC at47MiB free. Cleared only the regenerable temporary dependency download
cache after verifying the installed environment had no symlinks into it. APFS
shared blocks meant only22MiB was reclaimed. Second complete attempt passed
Python and Navigation, then Calculation screenshot writing failed with ENOSPC.
Keep both failed-attempt reports, do not retry again until space is available.
No test, assertion or deadline is weakened. Remaining local browser suites and
actual public delivery are unverified. Owner asked asynchronously to free1–2GB.
Evidence:/private/tmp/labor722-local-gate and /private/tmp/labor722-local-gate-retry.

Clean exact-SHA GitHub gate passed all4shards,2296Python/6subtests/11browser
suites,366.465s. Run:
https://github.com/kzhivin-lgtm/costerly-app/actions/runs/48251431228
Official artifact16259585872 SHA256
a87d25809caa3e42700607a1863930b48ad659c58d7eb953a0f4abf7f809522b,
191files CRC verified,4report digests verified and independently reaggregated.
Evidence:/private/tmp/labor722-verification/{verified-gate.json,official-artifact/}.
Remote success does not convert the incomplete local run into a pass.
Main remains90df4b79/Labor7.2.1; no publisher or deployment was initiated.

## Publication contract

Use synchronized Core/wrapper/version markers and the commit title
Labor 7.2.2: Reuse Document Units and Preserve Purchase Prices.
Publish only with tools/promote_ui_release.py after the exact SHA passes the
trusted UI release gate and current non-bypass main ruleset validation.
Then verify Railway delivery and actual public Core/wrapper/version/reload/tab
handoff. Local tests, offline recognition replay and owner acceptance are separate.


## Disk blocker resolved,9December2026

Owner explicitly authorized removal of old backups and archival artifacts, retaining
rollback only for the last few days. Removed78backup folders and302old generated
artifacts dated before6December. Retained4checkpoints from6–8December, manifest/
metadata fingerprints unchanged. Actual free-space gain7.57GB, available13.2GB.
Working repositories, current Python environment, original documents and chat
history retained. Audit:/Users/qb/Documents/ChatGPT/Costerly/notes/STORAGE_CLEANUP_2026_12_09.json.
This external-state change justifies resuming the unchanged full local gate;
previous failed reports are preserved. No product/test/deadline changes.


## Published verification,9December2026

Candidate/runtime88858bf2787c0b38cacb136df146c1f98873a031 was published through
tools/promote_ui_release.py after the successful trusted GitHub gate and strict
non-bypass main ruleset validation. The source commit title is exactly
Labor 7.2.2: Reuse Document Units and Preserve Purchase Prices.

After the disk condition changed, the unchanged full local gate passed2296Python,
6subtests and all11browser suites in752.052s. No assertion/suite/deadline changes.
Report:/private/tmp/labor722-local-gate-space-resolved/gate-report.json. The local
report also contains server-start/cleanup lifecycle entries; auxiliary checking
was corrected to count the exact unit/browser stage names rather than assuming
the entire stages array had12entries. The gate reports themselves passed.
Runtime worktree matches the published SHA; remaining dirty files are notes.

Railway deployment8403397998 success08:08:28UTC, GitHub environment label
costerly / staging. Actual public browser08:09:27UTC (10:09Jerusalem) verified
Core build, wrapper meta, executed wrapper message and version.json all equal
labor-v7.2.2-b20261209071953-units-purchase-prices. Reload passed. Secondary tab
has0buttons and0Core requests before grant; automatic handoff after primary-tab
closure passed. Thus actual public delivery is checked independently of the
deployment environment's label. Evidence:/private/tmp/labor722-verification/
{verified-local.json,publish-preflight.json,deployments.json,verified-public.json}.

No paid model request or production financial write was made during verification.
The new unit path meets the3-surface dimensional benchmark in archived-response
replay; this does not establish fresh recognition, full inventory ownership or
complete financial acceptance. Owner should make a fresh Furniture1 run next.
The existing run and issued history were not regenerated.
