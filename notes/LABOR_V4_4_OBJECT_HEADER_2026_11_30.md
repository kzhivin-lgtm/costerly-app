# Labor V4.4: approved Object header, nested origins and Profile button typography

Owner approved the final desktop sketch and implementation/publication on
30 November 2026. Existing work 3.17.4.6, next release Labor V4.4; no new block.
Baseline: runtime 24f7f019, preserved V4.3 partial checkpoint. The fully accepted
V3.11 checkpoint remains intact. Do not resume deferred glass/mirror pricing,
filename/logout acceptance or unrelated backlog tasks.

Approved reference: object-header-900999.html in this chat's visualization folder.
The 900999 example is synthetic typography data, not a product price limit.

## Before / after and protected behavior

Before: name/quantity and preview occupy separate header columns; Self Cost and
actions follow all cost bands. After: shared Object/menu row remains, followed
by one white card with preview left, black uppercase name/black quantity middle,
and Self Cost right. Three equal actions span the content immediately below.
This explicitly supersedes the former terminal Self Cost/action placement and
lilac object-name styling. Keep the fixed Privacy clearance at the page end.

Card padding16px; preview145px square containing the unchanged saved source crop.
Name24px/700, Self Cost16px/700 in normal case; metric labels11px on one line,
each right aligned with its amount. Amounts16px/400, Total24px/700, baseline
aligned;40px between desktop columns. Natural name wrapping handles2/3+ lines.
Do not clamp names or replace editable quantity with a decorative mock control.

Desktop nested text starts at the point/centre axis of the nearest parent's filled
triangle. Front panels and material names share that axis, source C/I/A badges
remain beside them. The native Front panels picker fits the widest actual
option, including source text, using intrinsic browser layout; no new request,
worker, timer, observer or option-name hardcode. Narrow views retain compact
summary indents while reflowing the selector and keeping sibling labels aligned. Common parts and other element
lists start at their parent arrow axis. Preserve numeric meaning and rows.
Leaf operations without actual details have no disclosure arrow, universally.

APPROVED uses the same success background/text/border tokens as Saved. Clear the
Save success emphasis when server-approved; keep pending APPROVING, error/retry,
no duplicate writes, save locks and unchanged approval/navigation paths. No
success before persistence acknowledgement. Profile buttons use IBM Plex Mono
throughout, retaining each role's current sizes/weights, layout and save logic.

## Additive interaction / verification matrix

| Scenario | Required result and evidence |
|---|---|
| Initial completed Object, missing crop, partial amounts | One real header quantity and one Self Cost group; preserved preview/placeholder and unknown values. Browser + Python render checks. |
| Long2/3-line name, six-digit amounts | No overlap/clipping at desktop;40px gaps, common caption/baseline, right axes, accepted fonts. Existing Calculation browser suite. |
| Category disclosure, Front preview/Save receipt | Origins correct; widest/source option visible; native selection, open groups/focus and stable nodes retained. Same Calculation suite. |
| File preparation or another empty leaf | No triangle/no fake expansion; editable hours and totals retained. Calculation + existing hierarchy checks. |
| Common parts and other nonempty elements | Correct left origin, actual tables and quantity/data unchanged. Calculation suite. |
| Save success/failure/new edit, Back Stay/Leave | All earlier actual write, draft, error, retry, lock and persistence scenarios remain. Existing suite. |
| Direct Approve, late receipt, failure, reopen APPROVED | Immediate pending retained, green only after accepted result, Save neutral, unchanged approved click does not write again. Existing suite. |
| Profile all tabs and Save states | Actual button/label font IBM Plex Mono including main and small actions; sizes and write/success/recovery stay. Existing Profile suites. |
| Narrow layout, all8 cost collapse combinations | Controls reflow and stay usable; no footer overlap, no cost/focus changes, header remains before bands. Existing coverage updated only for the approved placement change. |

The full tools/run_ui_contract.py gate, exact-SHA trusted remote gate and
normal tools/promote_ui_release.py publisher remain mandatory. Verify actual
Core/wrapper build delivery after publication. Automated evidence and manual
production acceptance are separate; record remaining owner acceptance honestly.

## Local implementation verification

Build: `labor-v4.4-b20261130085402-object-header-nested-origins-detection-v8.4.29`.
Full official local gate passed on30November2026:1489 Python checks (28 existing
warnings) and all11 browser suites,671.229s. Report and browser evidence:
`/Users/qb/.codex/visualizations/2026/11/29/01a226a6-3c6e-78c1-9017-007d7ecf2f10/labor-v4.4-verification/local/`.
This is a dirty-tree development gate; clean exact-SHA remote verification and
public Core/wrapper delivery remain required before publication.

The real desktop screenshot was inspected: one white header, unchanged source
crop on the left, neutral name/QTY, right-aligned Self Cost, three equal actions
below, then the existing bands. Calculation passed the six-digit/long-name
geometry,40px desktop gaps, native picker/source sizing, category/parts origins,
leaf arrows, write/error/retry and soft APPROVED/Saved transitions. Both Profile
suites passed actual button typography and persistence/recovery scenarios.
No new event listener, timer, callback, API request, storage schema or model
workflow was introduced. The selector uses only intrinsic browser layout.

Targeted diagnostics first identified stale placement assertions, an anchor-span
selector in the new name-color assertion, a one-pixel table-border contribution,
and a more-specific worker-button font rule. The tests were corrected only for
the approved placement/reflow and the actual name node; the table origin and
worker font were fixed in source. The complete final gate above passed after
these corrections. Old financial, draft, save-lock, failure, source ownership,
keyboard, navigation and recovery coverage remains.

The default deflate pre-commit archive was rejected at6433956bytes by the
unchanged5242880byte guard and automatically removed by the helper. Inspection
of the previous V4.3 archive and retained backup script confirmed the established
V3.12/V4.3 lossless per-file compression method. Reuse that method through the
same create_backup helper, with every source file, exclusions and limit retained;
verify CRC and exact staged bytes separately. No oversized archive is accepted.

The lossless compact attempt was also rejected,5250727bytes,7847bytes over
the same limit. The generated untracked .pytest_cache was moved intact into
the local gate evidence folder before packaging again. No tracked source,
record or staged byte was removed, and the helper/guard remain unchanged.

## Published exact-SHA release

Published30November2026 via the normal promote_ui_release publisher, runtime
`78fe2fbef8cc349f2de637e474ab4dcf81a5e565`, build
`labor-v4.4-b20261130085402-object-header-nested-origins-detection-v8.4.29`.
The main ref was independently read after publication and matched this SHA.

- Clean exact-SHA [UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/46387851573/job/141742591978):
  run46387851573/job141742591978,1489 Python and all11 browser suites passed,
  575.810s. No dirty working tree in the official report.
- Official artifact15362126930,2011620bytes, SHA256
  `6e27954222c13689f9bcb30ce63d13221897bc45751bc87c35a4aee3dc2992d6`.
  Digest, ZIP CRC, clean exact SHA, every stage exit0,11 suites and retained
  File Review/Material-group receipts were independently validated.
- Candidate source backup5220292bytes, unchanged5MiB guard and exclusions,
  ZIP CRC and all16 staged files byte-identical. SHA256
  `0fbab86f963dd725838f07cd86bdd6953144e10835349e40430c28c50c9fa07e`.
  Owner journal71 lines and node_modules preserved outside the commit.
- Ruleset27499066 remains active/strict, trusted GitHub Actions App15368,
  no bypass actors, main deletion/non-fast-forward protections. Actual remote
  enforcement was checked before and independently after publication.
- Core deployment8161676576, provider label costerly / staging, success at
  09:21:40UTC. Provider naming alone is not proof of production delivery.
  Fresh public CUA load showed exactly V4.4 in Core DOM and wrapper meta,
  iframe is-ready, visible Sign in. Anonymous delivery, not authenticated
  owner acceptance. First existing connection still had V4.3 and was explicitly
  reloaded after provider success before recording delivery.
- Public version.json (no-cache) and Core health returned200 with exact V4.4
  and ok at09:23:04UTC. Earlier cache-busted HTTP probe returned403 and was
  not counted as success; actual browser build evidence and subsequent endpoint
  results are retained separately.
- Separate legacy Workers Builds check141744497480 failure exposes only a
  Cloudflare build link, annotations0, no cause in GitHub output. Pages/UI gate
  passed; actual Core/wrapper delivery confirmed. This existing deferred issue
  is not claimed fixed and no unrelated repair was started.

Evidence root: this chat's labor-v4.4-verification folder, including local,
official-ui-contract, official-gate-verification.json, candidate-backup.json,
remote-checks/ruleset, post-publish-remote and public-delivery receipts.

Implementation and publication are technically complete. Owner approved the
mockup and release, but fresh authenticated Object/Profile production acceptance
remains open in the same TODO entries. No new fully accepted checkpoint is
claimed. Preserve fully accepted V3.11 and partial V3.12/V4.3 checkpoints and
all existing deferrals. Release records do not resume another workstream.
