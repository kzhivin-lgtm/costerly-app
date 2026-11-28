# Labor V3.11: cancel empty numeric edits

Continuation work3.17.4.6, baseline V3.10 runtime0a99c988, last immutable full
owner-accepted checkpoint V3.8. Owner28November2026 accepts faster unchanged
Back and purple percentages, considers overall navigation acceptable and stops
further fundamental transition optimization for now. Fresh timings are retained
in the existing timing audit, including APPROVE's unimproved end-to-end result.

Owner requests empty blur/Tab and Escape to restore the number present at focus
entry, explicitly including Profile. Typing0 is a real edit under existing field
validation. A prior unsaved value is the cancellation target, not necessarily
the durable baseline. Existing explicit Save, approval/proposal protection,
validation/ranges/precision, failure/retry and independent drafts remain.

This deliberately supersedes clearing an optional numeric Profile value toNULL
by leaving it empty. An initially empty optional value remains empty, and backend
NULL support/omitted PDF terms are retained. No new clearing control is added.
Text, contact, identifier and password fields keep their existing semantics.

Implementation extends existing numeric handlers and existing Profile feedback
controller. Native Profile numeric fields use their machinery kind=number schema
and exact financial field suffixes; no label/format heuristic or global text
rule. Focus snapshots are ephemeral, scope to the field/document, and listeners
are cleaned up with the existing owner. No timer/observer/request/write/poll/
callback/rerun is added. All navigation code/progress timing remains unchanged.

Pre-edit verification matrix: Project price empty blur/Escape without an RPC;
Project/Object quantity empty/Escape restores the entry; Object positive hours,
zero and earlier unsaved edit cancel without loss of other drafts; explicit zero
still saves/reopens; Profile overhead/pricing/optional advance and native machinery
numeric fields cancel; saved Profile0 survives clear/reopen. Retain all old full
gates, change only the explicitly superseded optional-clear UI expectation.

Status: implementation active. Full local/exact clean CI/normal publisher and
actual deployed Core/wrapper remain required. No production delivery claimed.

Focused native browser replay passed14.399s: Object hours, earlier unsaved hours,
Object quantity, Project price with no RPC, Profile overhead/pricing and native
machinery number cancellation. Full exact gates remain pending. Build:
labor-v3.11-b20261128200109-numeric-cancel-detection-v8.4.29.

First exact candidate8015e5c3 was blocked by CI run46184380358/job141100869662:
Project Escape retained9123 instead of1300. Local full execution passed that
case, so the CI failure was investigated rather than ignored. An isolated
controlled same-turn blur/refocus experiment confirmed the existing zero-delay
blur cleanup callsactive.blur() on the new edit of the same node. The earlier
probe shared the running full gate's port and was invalid; the valid experiment
used8889/8896 and failed the active-focus assertion. Small repair: defer selection
cleanup while ANY editable field is active, including the same field. No new
timer or focus handler. Permanent Project case holds that new focus through
cleanup and then verifies Escape/no price RPC. No assertion/limit is weakened.
The failed candidate was not published; production remains V3.10.

Diagnostic refinement: early isolated probes edited while the transition cover
was still active, and one used an incorrect fixed1300 expectation instead of
actual1324. They are invalid, not product counterexamples. Ready-state pointer
entry bypasses the old timer; the meaningful distinction is keyboard reentry
after pointerdown outside the price. The final controlled first-candidate run
records the extra blur stack at the original timeout callback, same connected
DOM node, active BODY and unintended9123 price write. This confirms the timer
mechanism; the final same-condition after run is required before a new candidate.

[verified] Final same-condition after experiment passes: no timeout-driven blur,
the same input remains active, Escape returns its actual entry number. New
helper performs real pointer entry for readiness and explicitly exercises the
separate keyboard blur/refocus path. First candidate's full local passed629.029s
but cannot authorize publication because its CI failed. Corrected build:
labor-v3.11-b20261128201824-numeric-cancel-focus-detection-v8.4.29.

Corrected code f52282bb CI run46185752658/job141105158171 failed Navigation
Profile ready after two Core document navigations (restored_document), not its
first ordinary Profile. Current/old-wrapper/mobile paths had passed. No server
exception was recorded. Official failed artifact15278928669 digest
70acf55d926ad55388af655406b183b0f3ec22475e332bd0189f424758c6fed4 verified.
Profile runtime source is byte-identical to8015e5c3, whose full remote Navigation
passed. The exact f52282bb local Navigation also passed132.418s. Cause unknown,
no claim of a harmless flake or a Profile repair. Preserve artifact and retry
full remote gate once with this documentation-only receipt; runtime/tests are
unchanged. If this same Profile failure repeats, stop blind retry and obtain
ready-protocol evidence. No failed/pending candidate permits publication.
