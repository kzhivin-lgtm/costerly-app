# Labor V4.1: Processing presentation and progress

Owner approved implementation and publication on 29 November 2026 after reviewing
the inline sketch. Existing work 3.17.4.6 continues; V4.1 is the owner-selected
release version, not a new hierarchical work block.

Baseline: production V3.12 runtime9919392ee963084139985bbd10916de0087cf59d,
preserved with partial owner acceptance. Last fully accepted checkpoint V3.11
and all accepted surrounding behavior remain protected. No database/model change.

## Approved scope and scenario matrix

| Scenario | Required visible behavior and boundary | Verification |
|---|---|---|
| File selected, native transfer pending | One immediate zero-origin Processing shell; Reading your file...; Identifying items for your estimate followed by mm:ss, same18px/font/weight/color; no RFQ, Elapsed or (F...) | Browser fixture, production owner pass |
| OCR before a concrete plan | Existing page-shaped bounded progress; elapsed continues; one visible fill, no reset | Controlled browser clock |
| Ordinary and multiple Discovery stages | File-specific plan/real receipts; gradual catch-up and movement within the current unfinished stage; monotonic and below100 | Same-clock before/after and browser fixture |
| Fast stage or a long provider wait | No instantaneous completed-stage jump or exhausted hard phase cap; progress does not claim completion | Fast/slow controlled browser cases |
| Server replaces stage DOM | Visible upload shell/fill identity remains stable, timer and progress retained | Browser replacement case |
| Successful Processing, review DOM still arriving | Existing run-scoped cover remains;100 only when the matching File Review is ready; do not delay readiness for animation | Matching/stale review browser case |
| Processing failure or unconfirmed upload | Existing recovery/error releases the shell and stops its timer, no false success | Browser failure/timeout cases |
| New upload/repeat cycle | New run state begins at zero; no old timer/progress carryover | Browser second-cycle case |
| Narrow view | Caption/time may wrap naturally, no horizontal overflow; equal typography | Desktop/mobile browser geometry |

The owner approved the layout and smoothing direction in chat. This table makes
the already-approved unchanged failure/readiness boundaries explicit, without
adding product states. Presentation is scoped to Processing. Existing interval
remains200ms, starts with accepted file selection, ends on completion/failure/
runtime disposal. No additional timer, poll, observer, request, worker or rerun.
The existing completion animation and native upload recovery are preserved.
Internal forecast/history remain available; File Review metrics are unchanged.

## Verification and release

[verified] Published exact runtime `dbaf688e4d1ecd13b30765bbd4c756d8fc28077f`, build `labor-v4.1-b20261129101036-processing-progress-detection-v8.4.29`.
Normal publisher rechecked the actual strict trusted Actions/no-bypass main
ruleset before publishing. Full clean local1266/11 passed654.62s;
exact clean remote1266/11 passed622.3s,
[run46251637160/job141310945500](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/46251637160/job/141310945500).
Official artifact15307030198 SHA256 `ad1fed82177df18ec44c93db4710228c9589c344bf5071195a5d31575764403b` verified
against GitHub digest, ZIP CRC, clean exact SHA and all required exits.
New Processing browser suite covers7 controlled scenarios; focused9 Python
checks passed before the full gate. Source-scope verification confirms only
Processing presentation/controller plus build metadata runtime changes;
Estimating, Detection, SQL and unrelated browser handlers are unchanged.

Identical-clock comparison: before,8.8s stationary tail and40.35-point fast-stage
receipt jump; after, no hard-cap stationary tail or instantaneous receipt jump.
These are controlled inputs, not a production timing measurement. Initial
fixture probes exposed wall-clock drift and insecure about:blank crypto scope;
the final test freezes its clock on an offline localhost origin and uses the
actual completion-before-review order. No product handoff repair was introduced.

Fresh anonymous served check `2026-11-29T10:39:05.831Z` verified actual Core DOM,
wrapper metadata/executed telemetry, uncached version.json and health200 all
match V4.1. This anonymous check verifies delivery separately. The owner then
completed the ordinary Processing-to-File-Review cycle on29 November and stated
that it worked well and the new design was liked. His screenshot confirms the
File Review destination. That ordinary cycle and design are accepted; universal
provider timings or a new full preservation checkpoint are not claimed.
Existing V3.12 filename/logout manual checks remain deferred; V3.11 checkpoint
is still the last fully accepted checkpoint. No new checkpoint requested.
Legacy Workers check141311856141 failed separately; Pages and UI gate succeeded.
It remains the existing deferred integration task, not a repaired part of V4.1.

Permanent receipts:
`/Users/qb/Documents/ChatGPT/Costerly/outputs/labor-v4.1-processing-20261129/`.
Validated precommit backup5191566bytes, unchanged5MiB guard, source bytes agree
with runtime candidate. Full live paid Detection/estimation was not rerun solely
for this UI change. No business-data writes or model/financial-engine changes.
Prior71 local journal lines and node_modules symlink must remain uncommitted.
Rollback is a new stamped forward revert through the same gate/publisher.
