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

Pending. Full local and exact-SHA remote gate, normal publisher, actual served
Core/wrapper parity and owner production acceptance remain separate outcomes.
Prior71 local journal lines and node_modules symlink must remain uncommitted.
Rollback is a new stamped forward revert through the same gate/publisher.
