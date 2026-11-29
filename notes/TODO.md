# TODO

## Current queue, reconciled29November2026

This is the current actionable view of this same authoritative backlog. Dated
records below retain their original work numbers, experiments and evidence.
Their historical ACTIVE/PENDING labels are not a second current queue. A later
accepted release supersedes an earlier implementation task, without proving
that every historical diagnostic has been resolved. Unknown acceptance is
marked unknown rather than silently completed. No task is started by this view.

### MVP owner acceptance

- DEFERRED BY OWNER, P2, Labor V3.12: verify removal of a test employee with two
  open browser sessions, automatic logout, unsuccessful restoration of company
  access on fresh sign-in, and unaffected owner/other users. Implementation and
  automated real-session tests passed; owner postpones account/incognito setup.
- DEFERRED BY OWNER, P2, Labor V3.12: manually select a valid PDF/PNG with quoted,
  Cyrillic/Hebrew filename and confirm literal name/preview. Serializer/canary
  tests passed; owner postpones this visual check.
- COMPLETED/OWNER-VERIFIED29November2026, Labor V3.12: sale-price input removes
  minus, negative price cannot be entered, positive price and explicit0 accepted.
  DB catalog-write restrictions and negative/nonfinite constraints are technically
  verified; no separate owner SQL check is required.
  [Release and acceptance evidence](LABOR_V3_12_SECURITY_2026_11_28.md).

### Projects and commercial output

- PENDING, P1, USER REQUEST: suggest existing Partners/Projects while typing,
  scope by company/selected parent, bind stable IDs, preserve explicit creation,
  rank spelling/address token variants without automatic merging. V3.3 identity
  foundation is implemented. New work number remains unassigned.
- DEFERRED/AWAITING AGREEMENT, P1, USER REQUEST,3.16.5: Project Summary/XLS for
  ALL project materials AND work. Agree aggregation, duplicate merging, units,
  suppliers and export fields before implementing UI/export.
- DEFERRED/SCOPE UNCONFIRMED, P3: older separate "Add XLS proposal export"
  request. Confirm whether a commercial-proposal spreadsheet is wanted in
  addition to the purchasing summary; do not merge those different outcomes or
  mark one completed by implementing the other.
- DEFERRED BY OWNER, P2, remaining3.16.6 outcome: optional manual association of
  a nameless/partnerless file with an existing project. Fake Unknown Partner
  entities are cancelled; optional names and revision history already work.

### Calculation and manufacturing

- DEFERRED/AWAITING BOUNDARIES AND RATES, P1, USER REQUEST: automatic Additional
  Assembly for lighting/profile/wiring/glass/mirror work beyond existing Block
  Assembly. Existing manual hours are not a missing implementation. Preserve
  included supplier work and avoid double counting.
- PENDING DIAGNOSTIC, P2, USER REQUEST: Ada cabinet Packing has unresolved
  envelopes for B02/B07/closure-A05. Inspect saved evidence before proposing a
  recovery; do not fabricate dimensions or introduce new time norms.
- DEFERRED/AWAITING CALCULATION CONTRACT, P2, USER REQUEST: solid-wood/layup and
  coating extensions from the recorded discussion. Audio analysis is complete;
  calculation table/rates and future personnel-rate integration are not approved
  as an immediate implementation. Existing Part Coating is implemented.
- DEFERRED, P2, USER REQUEST: connector/cable quantities and electrical specs for
  lighting estimates, separate from the labor task above.
- PENDING SCOPE/DIAGNOSTIC, P2: improve isolated object previews when locked Ada
  boxes include a neighbouring view. Keep Naming and calculation evidence intact.

### Price sources and later product features

- PENDING, P2, USER REQUEST: wire Missing Objects/Search Again. Source inspection
  confirms screens/file_review.py currently renders a static placeholder.
- DEFERRED OWNER VALIDATION, P2,3.17.2.12: one legacy XLS import and one genuine
  Cancel extraction check on production. Parser/cancellation implementation is
  recorded; this is not an instruction to implement it again. Current bucket
  metadata already includes the legacy XLS MIME type.
- DEFERRED, P2, USER REQUEST,3.16.7: routing a scanned PDF containing several
  invoices. Ordinary price-source extraction was owner-accepted; do not reopen it
  from older "zero ready rows" records without a new witness.
- DEFERRED/CONTRACT FIRST, P1,3.17.2.8: versioned construction-scenario library
  and Staff Admin editor. Needs an agreed data/Estimation contract; no automatic
  invention of supplier SKU/prices/routes or rewriting completed estimates.
- DEFERRED, P1, USER REQUEST: separate Aluminium/PVC/glazing pilot catalog and
  Resolver rules, based on that pilot's supplier documents and real estimates.
  This is distinct from ordinary furniture-metal families.

### Deferred performance, UI and verification work

- DEFERRED BY OWNER, P2: further fundamental navigation/reload/APPROVE performance
  work; V3.10/V3.11 cycle is acceptable for now. Admin has the lowest priority.
- DEFERRED UNTIL RECURRENCE, P2: the15s Last Estimate failure, rare top-left
  Loading/Updating surface, and separate Profile-ready/slow-ready diagnostics.
  Preserve each witness and its trigger; no speculative repair or blind retry.
- DEFERRED UNTIL OWNER ENDS UI PHASE, P2: consolidate accepted UI rules into a
  complete rule -> scenario -> gate map. Current full release rule stays binding.
- DEFERRED, P2: separate legacy Workers Builds integration, outside the successful
  Railway/Core/Pages deployment. Do not report it fixed by a UI release.
- DEFERRED/UI POLISH, P3: older Profile feedback/error-state consistency and
  AI Confidence presentation requests. No unrequested notices/controls; current
  accepted geometry and APPROVED styling stay.

### Historical open work requiring status reconciliation before scheduling

- UNKNOWN CURRENT ACCEPTANCE: older Detection/Parts repeatability, Ada/Floor06
  membership/dimensions, stock-thickness/price coverage, catalogue resolver and
  CNC/Laser foundation records. They include many already shipped/superseded
  stages. Keep witnesses and work IDs, reconcile the specific outcome against
  latest implementation/evidence before calling any of them a current P0 bug.
- UNKNOWN/OLD MANUAL ACCEPTANCE: isolated PNG/PDF company-logo upload and older
  worker-to-Pricing-Cost/Profile routes. No fresh failure is reported here.
- OLD LOCAL ARTIFACT REVIEW: standalone Ada white/vector mockup visual acceptance
  is not separately recorded. The integrated proposal generator/history already
  has later owner-accepted checkpoints; do not reopen it from old mockup status.
- AGENT PROPOSALS, NOT APPROVED: investor-deck business refinements and further
  telemetry/abuse/security hardening beyond the owner's accepted MVP scope.

### Completed history, not an active development queue

PDF generation/download/version history/All Projects foundation; accepted
progress and navigation repairs; APPROVING/APPROVED and numeric cancellation;
Coating base and Preparation/Packing base; service-key rotation; former Profile,
auth, routing and observability foundations. Exact receipts remain below.
Current accepted full preservation is V3.11; V3.12's two manual checks above are
explicitly deferred. Closed duplicates are not new implementation tasks.

## Dated workstream records

Original dated entries follow. Preserve their evidence and assigned references;
use the reconciled queue above for present actionability.

## Workflow transitions

IMPLEMENTED/PUBLISHED, OWNER LIVE ACCEPTANCE PENDING, P1, Objects V2.7,
22November2026 Israel (21NovemberUTC):
Profile Loading after Add Worker -> Pricing Cost. Owner approved only the
diagnosed ready coordination repair, preservation of transition protection,
full local/exact-SHA GitHub gates and publication with a new deploy number.
Runtime071593fc is published after clean exact-commit local535/nine298.845s and
GitHub535/nine324.670s (376s job), run44955037159/job137001149815/artifact14726989350.
All7 forced Profile cases have one write/completion and zero uncovered samples;
142 original navigation transitions remain covered. Publisher reverified active
no-bypass27499066. Core7970127088 succeeded22:14:33UTC; actual versions agree
22:15:26UTC with enabled/recovery controller6a30e226ce88c9eb and compatible202.
Initial2c4ad23b was blocked on an asynchronous old color assertion, never
published. Only its test now observes the unchanged140ms CSS transition,
requiring the full prior unconfirmed color within1s; no pricing/input/style code
change. Retain the initial failure/CSS reproduction. Owner authenticated
Add Worker -> Pricing Cost -> Labor acceptance is still required.
[verified] The shared ready controller cancels a pending animation frame without
clearing its handle when a second run receipt replaces the candidate. A stale
receipt can also replace a valid candidate. A real-browser controlled overlap
reproduces the original10s Loading symptom after a successful worker write.
A diagnostic-only receipt-pool/tab-aware variant passed the same injection,
full Profile Save flow and all7 applicable cases in a17-case comparison.
The published repair uses one observer/frame check per transition, chooses the receipt
matching current render and selected Profile tab, and uses that accepted receipt
for completion/build state. Canonical Profile Save now includes7 deterministic
real-browser cases with continuous cover and exactly-one-write/ready assertions.
[likely] This explains the retained CI44950510955/job136987180726 and V2.4
Profile timeout; their exact historical signal ordering remains unknown.
Merge this evidence with the earlier after-worker timeout retained below,
do not treat another passing ordinary retry as a repair. Implemented outcome:
one protected DOM readiness check per transition, matching current render ID
and selected tab, with deterministic overlapping/out-of-order regression cases.
Keep protection, employee writes, all other mechanics and full release gate.
No new hierarchical work number or work block assigned for this continuation.
[Cause, evidence, replay and proposed repair](PROFILE_LOADING_DIAGNOSTIC_2026_11_21.md).
[Candidate scope and verification](OBJECTS_V2_7_RELEASE_2026_11_21.md).

Latest owner-requested full preservation checkpoint is Labor2.14,24November2026.
[Identity, evidence and restoration](LABOR_V2_14_PRODUCTION_CHECKPOINT_2026_11_24.md).

Previous Objects UI full preservation checkpoint is Objects V2.6,21November2026.
[Identity, evidence, limitations and restoration](OBJECTS_V2_6_PRODUCTION_CHECKPOINT_2026_11_21.md).
Checkpoint runtime82d55026 is unchanged; records tagobjects-v2.6-records-2026-11-21 resolves
the checkpoint records. Final archive integrity/restore/gate receipts are retained
in its verification directory. This does not turn unknown historical causes or
unreplayed authenticated production routes into verified acceptance.

Current production UI is Objects V2.7 (`071593fc`), preserving Object Details
V2.5, accepted Objects V2.4 body geometry and V2.2 protection. Public Login
confirms revision6a30e226ce88c9eb/enabled=true, matching Core/wrapper builds and
compatible/protocol1 storage acceptance. The full V2.4 presentation checkpoint
remains the restoration reference. Manual coverage of every authenticated route
is not claimed. V1.3.3 behavior and V3.2 costing remain protected.

ACTIVE OWNER ACCEPTANCE, P0, OBJECTS V2.2 DEPLOYED,21November2026.

[verified] Runtime `d02d3b58`, distinct public release Objects V2.2, build
`objects-v2.2-b20261121123415-compat-gate-estimation-v3.2-detection-v8.4.29`.
Unconfirmed/unsupported protocol now cancels the protected native page/tab event
and shows Update app / Keep working. A real user-activated top link can update
V1.2.23, which lacks both ACK and reload handlers. Editable pages require explicit
reload confirmation; active upload/calculation/save or unsaved browser auth block
reload. Existing input handlers are AST-identical to8df3721c, no pricing/costing/
layout or deferred Admin latency change. Recovery survives controller upgrades.
Exact historical fixture is SHA256 pinned; negative control restored the old
handler and failed on an actual unprotected Profile screen, not setup/network.
Full clean exact-SHA local gate531/nine265.169s and GitHub531/nine220.166s
passed (run44905529347/job136850228341/artifact14707014167).142 normal
transitions have zero uncovered/mixed frames; seven recovery cases pass.
Existing trusted publisher reverified active no-bypass ruleset27499066. First
push hit GitHub internal commit_refs_rules error, identical protected retry
advanced main8df3721c to d02d3b58, no rule changed or bypass used.
Core deployment7963610264 success12:53:39UTC; actual wrapper/Core/Login
revision7c34ff18617435dd/enabled=true match at12:54:43UTC. Durable production
workflow_protection/compatible/protocol1 event confirmed under the correct build.
V2.2 owner authenticated replay remains pending; previous accepted refreshed
V2.1 sample is preserved. No paid calls or new accepted checkpoint.
Evidence: .ui-artifacts/objects-v22-release/.

Earlier V2.1 diagnosis and owner evidence, retained as history. Restore
continuous shielding across all supported pages/Profile; Admin-entry latency
optimization remains deferred. Owner videos12:22:50/13:24:01 show unmasked
intermediate markup, including old Object Detail losing styles after Approve.
Separately reproduced defect: full Core-document navigation changes referrer to Core and can
remove obs_trace. The old controller then rejects the actual wrapper ACK and
stays disabled. Ordinary server-state-reset tests retain the original document
and did not cover this lifecycle. Old gate also required only some covered frames
and no mixed roots, rather than continuous protection until correlated ready.
Repair8df3721c retains verified per-tab UI origin/trace, uses actual browser
ancestor origin, preserves existing source/origin/trace/protocol ACK checks and
records the actual ready emit time. Input handlers, pricing/auth state, costing,
V2.1 layout and Admin latency unchanged. Negative control with the original
controller is rejected after a rendered Upload restores its document; no network
or setup failure counted as the negative result. A first full candidatec09b4b4f
was blocked by a new-test navigation race;8df3721c explicitly awaits the new URL
and document, with all coverage assertions retained.
Local full gate531/eight214.889s; exact-SHA CI531/eight220.613s. Navigation matrix
142 transitions (fresh/legacy/mobile/restored document), Profile tabs and all
header/footer/sign-out routes, delayed reads, zero uncovered frames before ready.
Publisher verified active no-bypass ruleset27499066 and promoted only8df3721c.
Railway7963076741 success12:06UTC, Pagesf54e43c1-bd48-40a4-8510-1a4344b64ca4;
actual Core/wrapper/meta/version endpoint match stamped navigation-shield build,
HTTP200 at12:08:29UTC. Anonymous production baseline before rollout reproduced
loss (revisiona1123c3f88dd4374, enabled=false, trace lost). After rollout both real
document reloads retain enabled=true and the original wrapper trace (new revision
4c6d0f78dce7133d). This verifies production bootstrap, not the owner's authenticated
project. Owner subsequently ran the deployed flow and still sees screen
fragments with no Loading/Opening cover. Acceptance failed;8df3721c is not a
verified repair of the owner's reported behavior. The documented bootstrap
defect and anonymous probe do not establish the cause of the remaining live
failure. Recheck the original V1.3.3 cover, click registration and reveal path
against the actual authenticated flow before another repair/publication claim.
No new accepted checkpoint. Do not treat a reload suggestion or passing
synthetic matrix as resolution of this live failure.
Latest live diagnosis, owner-authorized technical journal read21November2026:
tracec3588bdc-c5c7-4666-a15b-a14d591cfc1f (12:10-12:15UTC) still runs the
V1.2.23 wrapper against the current navigation-shield Core. Repeated explicit
browser.build_mismatch events cover Upload, File Review, Objects, Detail and
Profile. Exact V1.2.23 source582343a has no workflow-navigation-enabled ACK,
so the modern controller cannot enable its local cover. The fallback
transition_visible/transition_styled events in this trace confirm the uncovered
handler branch. Current legacy fixture is V1.3.0.1, which has the ACK; it did not
represent this older live wrapper. Fresh anonymous current/current probes
therefore did not test the owner's actual pair. Bounded validation completed:
owner performed Cmd+Shift+R, then confirmed the cover is visible on the requested
Profile/Projects/Profile and two Profile-tab transitions. New trace
e169881a-e6d1-4f4c-aeda-ae5704503e5b has matching wrapper/Core navigation-shield
builds. At12:23:18-12:23:42UTC all five clicks have matching transition-ready
IDs: Profile to Projects2411.0ms, Projects to Profile719.2ms, two Profile tabs
709.8/722.8ms, Profile to Upload813.2ms. Zero errors/timeouts/build mismatches
and zero fallback transition-visible/styled events. This is live acceptance of
the sampled refreshed flow, not a manual replay of every Object/Approve route.
Evidence: owner-refreshed-navigation.json and after-owner-refresh-summary.json.
Pre-protocol wrapper migration remains an uncovered compatibility case,
not a reason to weaken source/origin/trace checks or alter input mechanics.
Owner request21November2026: explain the failure and prevent recurrence.
APPROVED AND IMPLEMENTED, P0, Objects V2.2: extend the
existing controller's compatibility boundary so absent/unsupported wrapper
protocol never silently permits unshielded navigation. Compatible pairs retain
the current cover/ready flow; unsupported pairs retain a stable actionable
update/recovery state. Preserve sign-in, drafts, active transfers/calculation,
and the no-polling rule. Add the exact shipped V1.2.23 wrapper to cross-version
tests, including deliberately absent ACK; require supported navigation coverage
or the explicit recovery state, not upload success alone. Persist technical
protocol/ACK/cover-start/cover-end evidence with transition IDs so production
verification can distinguish completed navigation from a visibly covered one.
Owner approved the recovery button, safe update, stronger existing publication
gate and logging on21November2026; deployed and verified as recorded above.
Public deploy number must advance to Objects V2.2, never reuse V2.1.
Evidence: .ui-artifacts/navigation-shield-release/. No new work block/number.

PUBLISHED, OWNER LIVE TEST FAILED, ACTIVE DIAGNOSIS, P0, V2.9, 2026-11-19. Owner explicitly
requires automatic page refresh with login retained, rejects periodic build
polling, and assigns V2.9. Remove V2.8 client polling, retain its static file for legacy migration, send one build
event over existing Core connection, preserve active work and one-reload guard.
Confirmed SDK experiment: a default background refresh rotates SDK tokens while
Streamlit/browser keep older tokens and no browser write is queued. Disable
that independent writer; preserve explicit refresh and write its newest session
before announcing reload. Earlier successful synthetic byte-retention tests did
not cover this lifecycle. Acceptance: expiry/rotation -> automatic outer reload
-> a new server session still signed in, twice; old writes cannot overwrite
newer tokens; revoked sessions still rejected; zero version-file requests;
full UI gates and actual deployed build check. Provider rejection code from the
original V2.7 incident remains unknown; do not claim its full historical cause.
Auth regression uses production auth/ready/browser code and a stateful one-use
synthetic provider, without production calls or paid recognition. Targeted
checks and full local gate passed: 397 checks, seven browser suites, 162.503s.
Initial exact-SHA GitHub gate 44531868606 passed (137.604s tests), protected publisher
verified active mandatory enforcement and advanced main to 7aea0f6b. Railway
ACTIVE/Deployment successful, V2.9 title. Actual app.costerly.ai wrapper/Core
both match estimation-v2.9-b20261119130539-session-resume-detection-v8.4.29.
No version-file fetch in V2.9 wrapper. Compatibility file restored for already-
open V2.8 clients: the unchanged V2.8 wrapper test made one legacy request,
one full reload to V2.9 and no more version requests. Focused final check: 20
passed. Final runtime d7c0bb25, exact-SHA gate 44532998438 passed (131.175s),
protected publisher advanced main. Initial publish attempt hit a GitHub API
network timeout; retry passed with all validations retained. Final production
compatibility file verified, final Railway title ACTIVE/Deployment successful. Real owner authenticated production
acceptance remains pending. The existing Core channel announces a new build
when it connects to new Core, without a separate periodic version request.
Evidence in handoff workspace
outputs/auth-resume-v2.8/sdk-before.json and outputs/auth-resume-v2.9/.
Owner now requests a live test on their existing signed-in production tab.
Prepare a V2.9 control deployment with a new technical build stamp only, no
behavior changes, model run or new work number. Publish after the owner confirms
an idle signed-in Upload tab is ready. Pass: one automatic outer reload, no
manual refresh or credentials, still signed in; correlate wrapper/server events.
Do not count manual Cmd+R or an iframe-only navigation as this acceptance.
Control c46e9809 (same behavior, new -b20261119133205- stamp) published after
owner confirmed signed-in idle Upload. Local gate 397 checks/seven browser
suites passed, 158.341s; exact-SHA GitHub gate 44534470231 passed, 148.620s.
Protected publisher verified enforcement; Railway control deployment
4af57d84-f14b-4a30-b2b7-79c9b2b4b78a ACTIVE/Deployment successful, public stamp
verified. Owner then reports Login. Keep-login criterion FAILED, no accepted
checkpoint; actual outer-reload event and current auth rejection cause UNKNOWN.
Known owner trace 702f5960 has only the older V2.7 rejection, not this attempt.
General latest-telemetry query rejected by automatic approval review because
it could include other users; owner asked to approve a narrow last-five-minute
login-event query. Owner supplied current trace 0a99f9e6-994e-4414-bfbc-9c689c8e0d42, enabling
owner-only diagnostics without broad telemetry access. Exact evidence: V2.9
fast_resume_restored, then refresh_token_already_used/HTTP400 and Login at
14:03:12 UTC. Fresh sign-in/version-reload alone passed locally, so that common
path was not the missing case. A stale used cookie overriding a newer valid
per-tab session reproduced Login before the fix. Fix: one native bootstrap
rerun/read after cookie rejection, preserve workflow, validate tab session by
normal server auth; no polling, bypass or change to normal valid startup.
Focused before failed; after passed, including revocation and fresh sign-in.
This repairs a verified failure path; the origin of the stale production cookie
and the actual contents of this owner's tab storage remain unknown. Full gates
and new production acceptance pending. No Detection/calculation changes.
Artifacts:
outputs/auth-resume-v2.9/owner-control/ in handoff workspace.

SUPERSEDED BY V2.9, PUBLISHED HISTORY, P0, V2.8, 2026-11-19. Owner replaces
auth-dependent refresh acceptance with simple forced page refresh after deploy,
without ending sessions or clearing browser auth, and explicitly assigns V2.8.
Use one public static version check, no auth/Core/model request or upload gate.
Preserve ongoing work, one reload per target build, old-tab migration including
Login, retry/loop protection and unavailable-version-file recovery. Existing
provider session-refresh AuthApiError remains a separate unconfirmed cause;
this work does not authorize auth removal or new provider/credential changes.
Contract: notes/UI_GUIDELINES.md V2.8; exact-SHA publication gate retained.
Published runtime 1f1ed8dd. Local full gate: 396 checks, six browser suites,
11 deploy-refresh scenarios, 150.850s. Exact-SHA GitHub gate 44525457335 passed,
167.728s tests; protected publisher verified active remote enforcement and
advanced main. Railway 98d3da5c-b07c-485e-9537-744996bd04be ACTIVE, Deployment
successful, title V2.8: force page refresh after deployment without auth checks.
Actual public wrapper, embedded Core and /version.json all report
estimation-v2.8-forced-deploy-refresh-detection-v8.4.29. Observed initial older
Core connection during rollout; a fresh connection confirmed both V2.8.
No auth/Detection/calculation/data/credential changes. Refresh does not invoke
logout, clear auth storage or call an auth endpoint. Real owner-tab V2.8
acceptance remains pending; synthetic token preservation is separate evidence.
Evidence: handoff workspace outputs/version-refresh-v2.8/release.json and logs.

ACTIVE DIAGNOSIS, P0, USER REPORT, V2.6, 2026-11-19. First Lev1 succeeds,
second repeated upload appears stuck at 3s. Retained trace 2dae9bae shows
New Estimate/Upload ready, second drop 10:38:05.436 UTC and File Review ready
10:38:08.745, but no new upload accepted/queued/worker/stages or completed RFQ.
Original completed RFQ run_b7385e64ac514d6d9290e3f1ca068129 is preserved.
Unchanged production guard isolated DOM replay proves that a stale File Review
marker can falsely complete a new upload without any new Processing marker.
This fits the event sequence; original native callback loss remains UNKNOWN,
not a confirmed full transport root cause. Owner Cmd+R recovered Upload/auth;
new trace 702f5960 confirms wrapper/Core V2.6. Before refresh wrapper was V2.4,
but wrapper logic differs from V2.6 only by BUILD_VERSION. No model/runtime
patches or paid reruns. Additional deploy b61b8364 (owner-added future key)
preceded first success. Evidence in handoff workspace
`outputs/lev1-v2.6-freeze-2026-11-19/REPORT_RU.md`.

PUBLISHED, OWNER LIVE TEST FAILED, AUTH REPAIR IN V2.9, P1, V2.7, 2026-11-19. Ensure open
tabs update after deployment rather than starting new work with a different
wrapper version. Owner explicitly authorized automatic refresh on version
mismatch, retained login, no interruption of the current calculation, no
Detection changes, verification and publication in chat "Labor V2", turn
01a1f37e-cdac-7be2-9081-e2d39ed3232b. The subsequent attempt produced incoherent
chat output and was stopped by the owner before any runtime changes or
publication. Context recovered in the current chat; owner explicitly repeated the
implementation, verification and publication instruction. Published source 1ca24099. This supersedes the earlier pending-owner-decision status, not the
requirement to verify protected behavior before publication.
Extend the existing version/ready handshake (currently logs mismatch and
defers to manual refresh), no polling/model stage. Intended behavior: one full
reload on empty Upload before accepting a new file, retain auth, enable upload
only after matching versions. Defer during file transfer/Processing/unsaved
edits to a safe New Estimate boundary; no reload loop. Old wrapper compatibility
requires a bounded migration via the existing supported reload message.
Acceptance must cover matching/mismatched versions, retained login, active
calculation and unsaved edits, reload failure/loop prevention, local and
exact-SHA GitHub UI gates, and actual Core/wrapper builds after publication.
Owner assigned runtime V2.7; no separate major.block.task number assigned.
Local full gate passed: 396 checks, six browser suites, 156.650s. The first
Profile Save run timed out after adding a worker; isolated and subsequent full
runs passed without changing Profile. The original timeout cause remains
unknown. New synthetic-browser cases cover both deployment orders, real browser
auth-component token retention, processing/edits/file selection, expired auth,
missing acknowledgement, unavailable storage, loop prevention and manual retry.
The final upload-transfer guard adjustment passed all 10 dedicated cases;
exact-SHA CI must cover the final complete source. No paid model runs or
Detection/calculation/data changes. Authenticated production acceptance remains
pending; automated fixture success is not owner acceptance. Evidence in handoff
workspace outputs/version-refresh-v2.7/.
Exact-source GitHub gate 44519837605 attempt 2 passed, 164.129s test execution;
attempt 1 was cancelled during failed Ubuntu package downloads, before tests.
Publisher verified the active mandatory remote ruleset and advanced main to
1ca24099. Railway f27038ba-e893-4053-84bf-06ed816b2688 ACTIVE, Deployment
successful, title V2.7: safely refresh mismatched app versions. Actual public
wrapper and embedded Core both show estimation-v2.7-safe-version-refresh-detection-v8.4.29;
Sign in observed. Owner live test at 14:19:59-14:20:03 Israel failed to retain
login and did not update the wrapper. Same trace 702f5960: V2.6 wrapper selected
the file, new V2.7 Core read stored browser auth (storage_present=true,
browser_session_restored), then server.auth.session_refresh failed with
AuthApiError and Login rendered. No new wrapper_start/version_refresh transition
or server upload accepted/worker start in the retained incident events. Therefore
the client timer was not evidence of a started server calculation. Wrapper stayed
V2.6, Core V2.7. Immediate cause of Login is the failed session refresh; provider
rejection reason is UNKNOWN. Do not label it an automatic outer reload, a proven
V2.7 auth regression, or successful production acceptance. Synthetic token storage
retention did not cover this real session-refresh failure after server restart.
Auth diagnosis deferred while owner-directed V2.8 ships. Resume when the owner returns to session restoration or the provider error recurs on a current valid session; determine the rejection reason before selecting a repair.
Incident evidence: outputs/version-refresh-v2.7/owner-live-test/after-upload-events.json
in the handoff workspace. No runtime or auth settings changed by this diagnosis.

PENDING PROPOSAL, P1, USER QUESTION + AGENT SUGGESTION, 2026-11-21.
Prevent future Core/wrapper divergence: extend the existing publisher with
bounded release-time verification of the expected executable build served by
both production hosts. Treat mismatch/timeout as incomplete delivery. Synchronize
and test the stale diagnostic meta marker. No client polling or infrastructure
replacement. V3.2 currently has matching executable builds; this follow-up is not
a demonstrated production mismatch. Implementation is not yet owner-approved.
Checkpoint: notes/ESTIMATION_V3_2_SOURCE_BINDINGS_CHECKPOINT_2026_11_21.md.

DEFERRED PROPOSAL, P2, AGENT SUGGESTION, 2026-11-19. Clarify and repair or
retire the separate Workers Builds integration after owner scope approval.
It fails on both V2.6 fce5ffae and V2.7 1ca24099 while Cloudflare Pages succeeds.
Do not conflate it with the target Pages app or describe all external checks as
passing. Its intended role remains unknown; no integration was removed or
changed for V2.7. Reconfirmed23November on9.45/1f872f01 and9.46/c731f2ac:
Workers Builds failed, target Cloudflare Pages and exact live Core/wrapper/version
passed.9.46 Workers build668b5650, check137704875670; evidence in
outputs/estimation-v9.46/external-checks.json. Reconfirmed 25 November on Labor
2.14/fc3e5827 and 2.15/bae0e899: the separate Workers check fails on both,
while target Pages, Core deployment and exact served builds pass for 2.15.
Evidence: outputs/labor-v2.15-20261125/auxiliary-check-diagnosis.json.
Reconfirmed28November for V3.7: source-branch check140965117881 failed;
main-triggered check140967083454 was pending while target Pages, Core and actual
executed builds passed. Available check output supplies no failure reason;
no infrastructure investigation or change is included in V3.7. Evidence:
outputs/labor-v3.7-approval-20261128/release/secondary-workers-checks.json.
Status stays deferred, not reactivated.
V3.8/cb70b113: source check141026325169 failed; main check141028457284 was
pending at final observation. Target Pages, Railway and executed Core/wrapper
versions passed. No Workers integration change or new investigation is included.
This follow-up does not authorize infrastructure changes.

PENDING, P0, DIAGNOSTIC FOLLOW-UP, 2026-11-19. Bind upload completion to the
current upload/server result rather than a leftover File Review. The isolated
production-JS replay confirms false completion from an old result; exact
native callback loss in the original incident remains unknown. Track this
outcome separately from V2.7 version refresh: refresh alone does not establish
that the repeated-upload defect is fixed. Implementation scope remains to be
agreed; no new work number or model calls authorized for this follow-up.

COMPLETED IN V1.3.0.1, P0, owner acceptance on Lev1, 2026-11-17. Reveal a complete interactive destination when
switching screens. The 20:15:23 recording shows parts of the previous
screen alongside Upload and Objects and File Review before Continue.
In the recorded session Core V1.2.25 completed the callbacks and renders,
while the open V1.2.23 wrapper classified completed transitions as timeouts
under a different trace. A fresh matching V1.2.25 local session still
painted File Review before Continue. An isolated 1.25-second delay in the
saved Objects read stretched that gap to 1.24 seconds. The first recorded
Continue spent 1.24 seconds on auth access, including token refresh and
membership lookup. The first File Review render took 3.15 seconds.

V1.3.0 covers New Estimate, Last Estimate, Continue, Review/Done and both
return routes. Its controller waits for the matching Core render and the
target browser elements before revealing the page. The local Lev1 replay
sampled 604 frames with no mixed screen visible on the matched pair. One
estimate ID and zero Parts Check launches across the replay. Expired auth,
timeout with explicit recovery and double click passed. The existing
upload progress test passed. Mixed builds use the previous navigation
until both peers advertise the new protocol.
[Release record](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#labor-v130-stable-workflow-transitions).

Owner acceptance of V1.3.0 exposed a fresh Lev1 regression. Review appeared
with a saved price but had no native click handler until a full rerun.
The reload URL held only the run ID and returned an empty Objects screen.
V1.3.0.1 mounts the native controls before the live table and resolves the
saved estimate for a run-only reload. Local acceptance covered immediate
Review, reload and Continue with one estimate launch. The owner then
accepted the live workflow on run `run_77752a3b9f7a4797a53d342745d01f1a`.
The correlated production trace records first Review, approve, back,
Last Estimate and repeated Continue with one estimate and one Parts Check.
[Incident and verification](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#labor-v1301-first-review-and-reload).

COMPLETED IN V1.3.0.2, P1, 2026-11-17. Opening uses the same responsive
typography rule as Upload. Browser computed styles match at 1280, 390
and 320 px. Preserve the accepted V1.3.0.1 runtime tag and the full
V1.3.0.2 checkpoint before extending screen coverage.
[Checkpoint](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#labor-v1302-workflow-checkpoint).

COMPLETED, P1, V1.3.2 with V1.3.2.1 follow-up, owner accepted visual transitions
on 2026-11-17. Projects, Profile and Admin use the
shared ready/render mechanism, including return navigation and sign out.
The local desktop and delayed-mobile browser replay covered 52 transitions,
2,133 sampled frames, zero visible mixed screens and zero Parts Check
launches. Fourteen recovery scenarios covered read failure, empty Projects,
member permissions, revoked Admin access, expired auth and explicit reload
after timeout. Revoked or changed platform access now logs the failure and
offers Back to Upload. The owner confirmed that screen fragments no longer appear.
[Release record](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#labor-v132-projects-profile-and-admin-transitions).

The owner's 22:02:35 recording rejected full visual acceptance. At 3 seconds,
Projects appeared with the old Upload hero. The still-open V1.3.0.1 wrapper
kept trace `2fcd7751-7380-414e-a049-f98aadc53a85`, while the V1.3.2 Core
used a new trace. Core ready signals could no longer enable the cover.
Between 18 and 37 seconds, native Profile tab reruns also showed empty
content under the title. The original test matrix omitted those two cases.

V1.3.2.1 restores the host trace from the iframe's original navigation URL,
upgrades the cached controller after an active cover finishes, and covers
the eight main Profile tabs on their native pointerdown/keyboard events.
The expanded replay covers an old open wrapper, lost server state, a
controller upgrade during a transition, all tabs and saved Lev1 recovery.
The owner accepted the visual flow and requested a full checkpoint.
Tag `estimation-labor-v1.3.2.1-2026-11-17` pins `d2942be7`.
The full private archive preserves the source, controls, browser tests and the
accepted live trace. Profile latency is a separate open outcome.
[Video follow-up](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#labor-v1321-open-session-and-profile-tabs).

COMPLETED, owner acceptance and protected V1.3.3 checkpoint, P1, 2026-11-17. Prepare the remaining
Profile data after Overhead Expenses and update the tab region without
full-screen Opening. Company, members, machinery and owner-only employees
preload through three bounded workers. Existing Price Lists projections and
metrics caches remain in use. Successful mutations invalidate their prepared
read; sign out, changed company or changed role discards queued data.
Local Chromium checks passed 54 desktop, mobile and old-wrapper transitions,
with zero mixed screens, zero full-screen tab covers and unchanged saved Lev1.
Seven Save/reopen paths, failed Save/retry, keyboard, expiry and member access
passed with the real UI and production handlers on a simulated database.
316 focused checks passed. Controlled local warm tabs took 200–269 ms,
without another tab-data read. This is not a production speedup measurement.
The owner confirmed normal production operation and requested the full
checkpoint. Tag `estimation-labor-v1.3.3-2026-11-17` pins `46aef079`.
The independent bundle restore passes the same 316 checks and replays
historical Lev1/Adda. The accepted live trace has 12 completed transitions;
its initial 8-second startup fallback remains in the existing cold-start
task. Acceptance does not assert a measured production speedup. Admin is
the separate pending outcome below.
[Implementation and verification](COMPANY_PROFILE_CHECKPOINT.md#v133-profile-preloading-and-tab-updates).

COMPLETED, P1, owner-approved UI release gate,
2026-11-18. Persistent checks are tracked under tests/ui and the GitHub
workflow. GitHub ruleset 27499066 is active on main and the non-production
canary, requiring UI release gate from GitHub Actions (15368), with no
bypass actors and force-push/deletion protection. Publication verifies the
exact SHA and the active remote rule. Normal Git credentials suffice for
policy reads; the temporary admin token is only for initial installation.
Owner addition21November2026: the implementing agent owns exact-SHA CI
monitoring through its terminal outcome, reads failure logs directly and
continues with each corrected candidate without waiting for forwarded email.
Persisted in AGENTS.md and exercised with direct GitHub job/log reads during
V2.3. No separate notification system or scheduled task is introduced.

The first complete local run passed in 102.829 s. The first successful
Linux CI job took 167 s including setup (128.341 s test execution), run
44184256668 at 295d020d. It covered 332 Python checks before the final
publisher/evidence checks were added, 54 normal browser transitions, seven
Save paths and recovery cases. Final source includes 334 Python checks.
A real one-line Profile-ready-target defect at 53aca9e3 failed CI in
26.968 s (run 44183739240). GitHub rejected that fast-forward candidate
on canary with GH013, specifically because UI release gate failed.
The publisher also rejected it before push; main did not change. The
successful checked commit was accepted by the same protected canary.

The final gate retains reports/logs/state/screenshots on failure for 14 days;
artifact upload includes the hidden output directory and fails if evidence
is missing. All new changes, including this final candidate, require their
own successful check before promotion to main. Ordinary docs can use the
short path only when the cumulative diff from main contains no protected
contract/runtime change. An intentional behavior or gate change needs the
owner-approved impact report in UI_GUIDELINES; never silently weaken tests.
Existing cold-start diagnostics and Admin performance stay separate.
Final source `2f391d74` passed run 44185915943: 334 Python checks and all
browser suites, 126.191 s tests / 166 s whole job. It was promoted to main
by the checked publisher. Final failed source `3b341fe4` has its report,
logs and PNG in artifact 14375545186; the ZIP contents were independently
verified. Its canary push was rejected again by the named failed check.
Successful artifact 14373897775 was retained too. The normal application
source and production dependency versions match the accepted V1.3.3 tree.
Credential retention decision, 2026-11-18: the owner explicitly requested
keeping the separate local GITHUB_UI_GATE_ADMIN_TOKEN for future GitHub
work. It was restored and administrative access verified. Do not delete or
revoke it automatically after this task. Never commit its value or transfer
it to production; routine publication continues to use normal Git access.
[Procedure and scope](../tests/ui/README.md).

READ-ONLY DIAGNOSTIC REACTIVATED27November2026 by owner all-page timing request.
Admin optimization implementation remains deferred until measured proposal/approval.
Previous deferral,2026-11-18: do not prioritize Admin without a new owner request.
Historical baseline from 2026-11-17: live openings measured 8.345 s and
6.395 s; read-only dashboard RPC probes took 6.847 s and 5.174 s, while
staff access reads took 0.226 s and 0.309 s. If resumed, investigate
dashboard aggregation and agree a freshness/refresh contract before caching.
Preserve revoked-access handling.

DEFERRED, P1, V1.3.1. Extend fresh Upload/Processing transitions after the
accepted first stage. The owner selected V1.3.2 as the next stage.

## Service credentials

COMPLETED, P1, OWNER REQUEST, 2026-11-20. Anthropic Key2 rotation verified.
Exactly one fresh Ada OCR/Detection control selected ANTHROPIC_API_KEY_2 in
actual SDK client and passed:2 objects, exact02/03/05/07 +01/04/06/08, all8
Views/evidence retained, bbox IoU1.0,43.360s. No auth errors. Local canonical
ANTHROPIC_API_KEY now equals existing Key2; other Secrets fields/file mode
preserved. Railway canonical variable references ${{ANTHROPIC_API_KEY_2}};
exactly one change applied after passing control. Deployment
1c1e8d7a-3d23-4374-a289-40465f402d98 ACTIVE/Deployment successful; public
Core/wrapper still match V2.10. Runtime/model/schema unchanged, no new version.
Original key retired from active application configuration, not deleted/revoked
at provider. Values excluded from reports/Git/images. Keep the canonical
variable name to allow future credential rotation without source changes.
Evidence: /Users/qb/Documents/ChatGPT/Costerly/outputs/anthropic-key2-one-ada-20261119T201156Z/REPORT_RU.md,
rotation-receipt.json, local-rotation-receipt.json, adda/run-01/.


## Object presentation previews

DEPLOYED IN V1.3.4, P2, user request, 2026-11-18. Owner visual acceptance
pending. Use one isolated object-owned Island
crop in both Detection/File Review and Calculation/Object Detail. Prefer an
axonometric/isometric view, then a front elevation. Avoid top plans whenever
a suitable representative view exists. Do not replace full calculation evidence
with the UI crop. Owner approved implementation after a full protected checkpoint.

PRE-CHANGE AUDIT, verified by inspection and offline probes, 2026-11-18. Detection already
persists an asynchronously generated bbox crop, but `_select_presentation_view`
prefers front/elevation, then section, then detail; isometric and top-plan
representations share the fallback priority. The same selector supplies Naming
source crops, so changing its ordering globally would also change Naming input.
Calculation/Object Detail instead signs `parts_check[object_id].primary_preview_ref`,
which the active CB Material Demand builder takes from the first full-page
evidence artifact. Eight existing focused tests passed. No fresh paid run or
live visual acceptance was performed at that audit stage. Superseded by the
implementation and publication evidence below.

LOCAL VERIFICATION, V1.3.4. UI selection has its own priority within the existing
selector; Naming retains its exact previous default. Both screens resolve the
saved Detection crop. Object Detail performs one scoped presentation read
alongside its existing settings read, on the existing cached load path, without
new polling/reruns/model calls. Read failure is logged and keeps the placeholder.
81 focused tests passed. Frozen Lev1, Lev2 and both Adda objects select 3D crops;
Naming crop hashes, object counts and evidence-region counts match the protected
source. The complete local UI gate passed 358 Python checks and all browser
suites including 54 transitions in 118.005 seconds. Exact source `eb56dd4c`
passed GitHub run 44271468633: 358 checks and full browser suite, 104.611 seconds
tests / 138 seconds job. Artifact 14412342822 was downloaded and validated.
The protected publisher promoted that SHA to main. Railway deployment
2c888b11-e2a3-493c-aa8d-a64a634f19c1 and Cloudflare Pages succeeded. A production
browser confirmed matching V1.3.4 markers, Login and protocol 1. Read-only
production-data detail loading passed Lev1, Lev2 and both Adda objects with
original estimate IDs, prices and unchanged usage-event counts. These checks
do not claim a fresh recognition run or authenticated owner visual acceptance.

PENDING, P2, source-geometry diagnostic follow-up identified during visual
review; further implementation scope is not approved. Adda's
saved rectangular Island boxes overlap, leaving fragments of the neighbouring
view at crop edges even with zero padding. This release inherits those locked
boxes; it does not segment silhouettes or change Detection ownership. Record
this limitation in acceptance, and investigate a separate UI-only isolation
method before promising an exclusively single-object pixel crop. Do not alter
Naming or calculation evidence to hide this source-layout limitation.

## Objects Estimation workflow and proposal revisions

FULL PRESERVATION CHECKPOINT, VERIFIED SOURCE/RESTORE, P1, USER REQUEST26November2026,
Labor2.21, existing work3.17.4.6. Preserve exact runtimeb7902b42 and separate
records, source archive/bundle/tags, all release and failure receipts, independent
restore and frozen offline controls. Owner says generally appears correct but
has not checked everything: acceptance is partial, not a fully accepted matrix.
Reuse exact1098/ten release evidence; no new paid call or runtime deployment. Runtime archive859 files/4,917,112 bytes, independent byte comparison,
restored1098 Python and four network-blocked saved controls passed. Final refs,
records archive and integrity receipt in [checkpoint guide](LABOR_V2_21_PRODUCTION_CHECKPOINT_2026_11_26.md).

DEFERRED UNTIL AFTER CHECKPOINT, P2, USER REQUEST26November2026,
Profile action-button cosmetics. Machinery bottom action must say Save Machinery
and match accepted Profile Save typography/size and existing Saving/Saved flow.
Compare Price Lists Extract Prices styling to the same accepted action design;
owner notices a difference, inspect before changing. Preserve extraction,
persistence, draft and failure/retry behavior. No implementation or new release
number assigned now. Distinct from the older proposed Machinery transactional
RPC, whose scope/status is unchanged.

PUBLISHED LABOR2.21, OWNER ACCEPTANCE PARTIAL26November2026, P1,
USER REPORT26November2026,
navigation recovery (owner-selected release number),
existing work3.17.4.6. Runtimeb7902b42, exact GitHub1098/ten446.307s passed,
run45823691299, normal publisher and actual strict/no-bypass main verified.
Served Core/executed wrapper/meta/version parity15:16:02.733UTC, zero exceptions.
Local full and isolated completion-away/limit/gap/error-retry witnesses passed.
Preserved failed CI, test-readiness corrections and unexplained prior Privacy
sample in [release record](LABOR_V2_21_NAVIGATION_RECOVERY_2026_11_26.md).
Owner check: fresh calculation finishing during Profile/File Review navigation.
Owner accepted previews, immediate Project name, Advance
payment, Profile buttons and zoom gaps, but reported Project stuck45%/pending
after Profile/File Review navigation. Exact run_b10730a250624e53a5b46a6fe0528510,
estimate suffix20261126115535, routeEiTYFdrAYzxL. Durable object rows both
terminal100% by11:58:00UTC; screenshot11:59UTC still shows seeds. Same browser
session throughout. On return, a completed Future is consumed, then prepared
seed rows overwrite the dirty result cache and the non-live fragment stops
refreshing. Existing path since V5.8.1/7405e67, not a new Parts failure.
Repair only matching prepared navigation state at worker completion, preserving
worker, inputs, paid-call count, tenant ownership and existing timers. Verify
red/green terminal success/failure, browser completion while away, all protected
gates and exact served builds. No new paid cycle or production data write.
Also P1, user-requested UI: hide File Review input counters without removing
max_chars240/server validation; remove empty footer inside every Profile Save
card using the established layout, retain errors, Saving/Saved and fixed Privacy.
Evidence: private output/labor-v2.20-incident-20261126/saved-run.json.

PUBLISHED LABOR2.20, OWNER ACCEPTED FEATURE UI26November2026, P1,
USER APPROVED26November2026. Separate navigation incident repaired in2.21 above,
existing work3.17.4.6. Runtime deb8b8fe, exact GitHub1094/ten396.913s passed,
run45812741297; normal publisher, actual strict/no-bypass main protection and
served Core/executed wrapper/meta/version parity11:51:39.898UTC verified. Owner
checklist and preserved failed/cancelled evidence in
[release record](LABOR_V2_20_PROJECT_PROFILE_2026_11_26.md). No paid calls.
Base published runtime1aa19ed4/records04f190b7, owner reports generally correct2.19.
Project name must immediately reflect an acknowledged File Review rename on
Continue, including warm completed estimates; owner later confirms eventual
appearance, so investigate propagation latency, not assume failed persistence.
UI preview diagnostic confirmed current Ada run_cfa38f855e39448695baf061abe13529
classified its page1 views as isometric_technical_perspective, absent from the
UI priority aliases; page2 orthographic_elevation incorrectly wins. Restore
accepted axonometric priority only in UI, keep Detection/Naming unchanged.
Optional Advance payment integer0..100 below Default sale markup, NULL/blank
omits proposal payment terms; snapshot it with the existing final approval.
Owner applied additive nullable overhead_settings migration. No effect on costs.
Unify Profile primary Save/action button geometry/typography using Contacts/
Labor styling and current acknowledgement-driven Saving/Saved/failure flow.
At25/33% zoom eliminate viewport-stretched gaps on Project/Object, retain fixed
Privacy and ordinary viewport geometry. Preserve all earlier checks, exact-SHA
gate/publisher/parity, no paid calls. Deployment title must start Labor2.20 and
describe the full release, not an incidental technical correction.

PUBLISHED LABOR2.19, OWNER ACCEPTANCE PENDING, P1, USER APPROVED26November2026,
existing work3.17.4.6. Runtime1aa19ed4, exact GitHub1068/ten gate451.532s passed,
run45801323099; actual strict/no-bypass main enforcement, normal publisher and
Core/executed wrapper/meta/version parity10:37:05.304UTC verified. Owner requests
no repeat deployment. Next acceptance: owner Project input and Assembly card
review on saved Ada, no new paid cycle required.
Preservation2.18 source/restore verified:852 files/4,885,106 bytes; four offline
material controls and restored checks passed. Separate exact runtime/records tags,
source/bundle/evidence/manifest and independent restore; no2.19 runtime edit
before preservation. Owner reports generally working costing, with UI limits.
Project input correction: reuse Object Detail/Profile end-caret behavior for
pointer and keyboard entry, preserve active edits and acknowledged writes;
center Production time editing and accept whole positive days only. Match
Production time row/divider spacing to Delivery/Installation, lowercase helper
and object-description text, retain headings, proper names and stored business
data. For long Project names keep Project on the first line, name on the next.
Additional Assembly: one hour per actual finished glass box, mirror or LED
assembly as provisional owner-selected norm, not per glass piece/metre/roll;
Owner clarified physical LED zones: saved Ada Corner8+2+4=14h; Console1+1=2h.
These saved controls are not hardcoded universal counts. Add Hardware Fitting under Assembly, research
installation/adjustment scope and time evidence. Existing Block Assembly already
contains hardware work: partition it without double charge, preserve old norms
and saved override budgets. Use shared costing/editing/Overhead/SC/persistence
and shared compact details, no paid model calls or Detection changes.
Owner accepted hinge/plate2min, door fitting/adjustment5min; one drawer's slide
pair6min installation+5min adjustment, drawer front5min separately. Existing
planned-time coefficient remains; these are internal active-work norms.
Owner explicitly defers APPROVE acceleration and Profile redesign. UI uses shared end-caret, rejects
fractional days and preserves focused edits during old write reconciliation.
[2.19 scope/research](LABOR_V2_19_ASSEMBLY_INPUTS_2026_11_26.md). Publish2.19
only after all protected checks/exact GitHub gate and served build parity.
[2.18 checkpoint](LABOR_V2_18_PRODUCTION_CHECKPOINT_2026_11_26.md).


PUBLISHED LABOR2.18, OWNER ACCEPTANCE PENDING, P1, USER REQUEST,26November2026, Project title. Render
`Project <Project name>` using the saved File Review Project name, preserving
the entered spelling. For an absent/blank/Unknown name render only `Project`.
Reuse the existing metadata/cache/header path; no new read on every click or
change to object identity, durable routes, quantities, prices or navigation.
Owner authorized implementation in2.18, preserving the actual A3 value rather
than repairing recognition. [Scope and verification](LABOR_V2_18_MANAGEMENT_PRODUCTION_TIME_2026_11_26.md).

PUBLISHED LABOR2.18, OWNER ACCEPTANCE PENDING, P1, USER REQUEST,26November2026, Production time on Project and the
client proposal. Owner explicitly selected label `Production time`, positioned
before Delivery, with an ordinary editable numeric input in the existing
Delivery/Installation row design. Value is a whole number of working days from
receipt of payment until the project items are ready for delivery. Delivery and
installation are outside this duration. Fifteen production days means delivery
can start on working day16; this field does not book or promise that delivery
date. Compact copy: `Working days after payment` / `Delivery & installation excluded`
Owner's15/21-day examples are not an approved default. Persist the chosen term
with this project, retain through Review/Back/reopen/reload, and include exactly
that saved value in the client proposal. It is commercial metadata, not a price,
quantity, Labor estimate or calendar-date calculator; it must not enter totals.
Reuse existing acknowledged input persistence and navigation locks, no new
parallel writer/polling/route. Do not reinterpret this field as a payment-
percentage editor. Latest wording says after payment, without assuming70%.
Interactive Project sketch prepared in the thread visualization directory as
project-production-lead-time.html. Owner approved implementation in2.18 and
explicitly reconfirmed excluded delivery/installation, then applied the additive
field constraint. Candidate uses the existing acknowledged commercial writer.
Also approved Price/VAT figures matching Total's mono family/size, black regular,
while Total stays purple/bold. No final period in the affected UI copy.

COMPLETED LOCAL MOCKUP, P1, USER REQUEST, 25 November 2026, Ada presentation
file illustration. Source is the owner's Desktop/SAMPLES/Adda/Adda.pdf, first
page. A separate landscape crop shows only the corner display cabinet, with
English callouts substituted in the native PDF and original cabinet vector
geometry preserved. Deliverables: 2400x1350 PNG and scalable PDF in the previous
workspace's output/pdf/adda-corner-display-english.*; translation/source-hash
receipt and reproducible helper retained there and in tmp/pdfs. Original PDF
unchanged. Draft artifact, no new runtime version, costing/Detection change or
Canva edit. Visual review and PDF/PNG dimensions verified; owner design
acceptance is not inferred.

Owner revision, 25 November 2026: prepare a 350x450 presentation slot that
resembles a desktop PDF screenshot, rather than a mobile layout. Completed
local draft: a regular portrait technical sheet with the original corner
isometric view, the source front elevation/dimensions and English material
notes, shown inside a thin desktop PDF toolbar and page viewport. Both source
drawings retain native geometry. Owner's next revision adds a technical frame
with perimeter zones, revision strip and a fully visible architectural title
block: project ADA, fictional FORMA / Architecture & Interiors studio, drawing
ADA-01, discipline, scale, revision, units, format and sheet number. The complete
sheet now fits the viewport so the requested lower stamp is visible at350x450.
Exact 350x450 and 1050x1350 PNGs, underlying vector sheet/view and source-hash
receipt are in this workspace's output/pdf/adda-file-screenshot-* and
adda-english-technical-sheet.pdf. Reproducible helper:
tmp/pdfs/adda-slide/build_portrait.py. Both sizes visually reviewed; source
Adda.pdf remains unchanged. No application/Canva edit or new runtime release.
Latest owner revision removes the entire viewer toolbar, gray canvas and page
shadow. Delivered the white technical sheet alone, keeping its A4 proportions
and existing frame/title block: preview350x495 and full1050x1485 PNGs,
output/pdf/adda-technical-sheet-white*.png. Native PDF export, corners verified
white and preview visually reviewed. Previous framed screenshot variants remain
available; no drawing geometry was changed for this crop.

COMPLETED, P1, USER REQUEST, OWNER-ACCEPTED TEMPORARY LAYOUT, 25 November 2026,
urgent presentation asset. Owner accepted this version as satisfactory temporary
layout before returning to Ada diagnostics.
Temporary client-proposal A4 office document, scaled as a whole into a 350×450px
preview, plus 1050×1350 PNG and one-page A4 PDF. Latest client-commercial-proposal-a4
artifacts are in outputs/proposal-mockup-20261124 and supersede earlier drafts.
Owner-requested geometric orange furniture mark with Hebrew וואן wordmark and
custom-furniture subtitle spanning below the compact mark/name lockup. No orange
top stripe. The entire summary is right-aligned without a horizontal rule above
it. Project Total retains Costerly purple #7E47C4.
Attribution sits at right immediately below the footer horizontal rule: existing
Costerly mark and lowercase estimated with costerly ai in one horizontal line.
Commercial Proposal / הצעת מחיר title, Date label, no Kitchen
subtitle, TOTAL column heading. Delivery and
Installation show name and total only, without quantity or unit price.
Uses app fonts plus Noto Sans Hebrew, whole ILS amounts, Kitchen quantity 1/sale
amount and Project Price/VAT18%/Total. No Self Cost.
Company contacts, address, registration and banking details come from the exact
Project company Profile, read once with explicit owner authorization.
Owner revision, 25 November 2026: production lead time is 15 working days from
receipt of a 70% advance payment, shown above footer in English and Hebrew.
The new company logo is a local presentation mockup, not saved to Profile. Demo integer
total is 31779 ILS. Poppler PDF render and preview visually reviewed, including
RTL Hebrew and footer attribution. A4 size, both PNG dimensions, Profile field
presence, service-row columns, purple total, production terms and no cents verified.
No runtime/PDF-generator implementation, database changes or Canva edits.
Future client-PDF generation was outside the earlier local artifact request.
Owner activated production-generator planning below on27November2026.

OWNER-ACCEPTED MECHANISM, FULL LABOR V3.3 CHECKPOINT27NOVEMBER2026, V3.1 OWNER-ACCEPTED,
P1, USER REQUEST, 27November2026, release name Labor V3 PDF.
Outcome: existing Set Prices -> Generate Proposal produces a customer proposal
matching the approved Ada A4 visual style, with every variable element supplied
by saved Company Profile and the particular estimate. Owner approved implementation after the plan and clarified the first-download behavior.
Implementation and publication are verified; owner production acceptance remains pending.
Railway commit/release/deploy title must be human readable, proposed exact title:
Labor V3: генерация и скачивание PDF коммерческого предложения.
Release label is owner-approved; no new hierarchical work number assigned.
Existing continuation reference3.17.4.6 agrees between local records and the
GitHub main Project Map; this does not allocate a new task/block number.

Inspection verified existing screens/objects.py price-basis check and callback,
use_cases/final_approval.py, use_cases/proposal_pdf.py, immutable project_versions
snapshot and private project-proposals bucket. Existing builder needs the new
layout, company requisites, date, material descriptions and saved object crops.
Proposed field map: companies logo_url (header company text only inside logo), public contacts/address,
legal_name_hebrew/legal_name, registration/VAT numbers and bank/branch/account/
IBAN/SWIFT; rfq_runs project_name/client/design_partner; approved version date;
saved estimate rows name/materials/quantity/sale prices; project-level delivery/
installation; frozen summary/VAT; production_time_working_days; overhead_settings
advance_payment_percent. None of the sample names, amounts, logos, dates,15 days
or70% is a runtime default. Costerly attribution and labels are template assets.

Proposed plan: agree field/display contract; extend the existing JSON snapshot
with the whitelisted document/profile metadata and stable assets; render a
native-text/vector A4 PDF with embedded app/Hebrew fonts and white paper, retaining
only logo/small preview images; connect to existing publish/download path; verify
financial/content/layout/failure/idempotency and all protected UI contracts;
publish through exact release gate and verify matching Core/wrapper then owner
production acceptance. Existing PDFs/versions remain untouched. No new AI/OCR,
pricing calculation, workflow redesign, background worker or polling is proposed.
On retry, use the stored version snapshot and existing finished PDF, not new live
Profile values or a newly loaded snapshot. The legacy publish path read Profile/run
live and upserted the version PDF at initial inspection, so it did not yet meet
the full document-freeze criterion; V3 below implements that freeze. Logo replacement deletes the previous company-logo file: freeze its
bytes/stable copy for the proposal. Detection preview artifacts are content-hashed;
freeze their existing refs instead of making new recognition/crops. Detailed asset
persistence is an implementation choice to resolve within the approved existing
storage mechanisms, not a new bucket/service assumed approved by this plan.
Whole-ILS display reuses Project formatting while leaving exact saved prices and
VAT calculations intact; verify fractional/rounding cases explicitly.

OWNER-APPROVED DISPLAY/FLOW DECISIONS,27November2026, latest clarification:
In the document header place the uploaded company logo as a complete asset.
Do not separately typeset Company Name or a subtitle; those header texts appear
only when already contained in the uploaded logo. This supersedes the earlier
proposal to typeset Company Name alongside it. The latest owner correction
omits company legal names from the footer; registration/bank requisites come
from the saved Profile. No new subtitle field. Show Client and Partner only
when filled; omit social links.
Attribution order is literal estimated with followed by the complete existing
Costerly brand lockup (icon + costerly.ai wordmark together). Never insert the
estimated with words between the brand icon and its wordmark; do not rename the
brand based on the dictated Costly spelling. Latest owner layout correction:
right-align English/Hebrew commercial terms to the same physical edge; estimated
with is the upper row, the smaller intact brand is the lower row; registration/
bank details move immediately below the footer divider.
Owner final clarification: Generate Proposal creates, saves and initiates the FIRST
download in that same accepted action. After durable success, Download Proposal
becomes active and its PDF icon turns red for subsequent downloads, with no regeneration.
Owner places business-data validation at Set Prices: changes to the relevant
commercial basis invalidate confirmation and disable Generate Proposal. Avoid
repeating full estimate loads, review checks or calculations in Generate; consume
the confirmed basis. Server ownership and atomic protection against publishing a
stale/invalid confirmed basis remain data-integrity requirements, without a second
full validation pass. The accepted basis/invalidations need implementation review
before choosing any persistence change; do not claim existing session-only UI
invalidation alone proves cross-session or concurrent safety.
Owner then explicitly authorized building Labor V3. Current implementation status
and verification are recorded in LABOR_V3_PDF_2026_11_27.md; production acceptance is pending.
Implementation now includes the native PDF renderer, immutable document metadata/
logo, shared WebP previews, confirmed-basis reuse, first automatic download, red
repeat-download action and shared diagnostic spans. All1106 Python checks and
all ten local browser suites passed (466.850s), including final Objects first/
repeat/pending/error cases. Local candidate8ff9203f is committed with a validated
backup. Owner explicitly approved GitHub source/test transfer to kzhivin-lgtm/costerly-app
(codex/labor-v3-pdf) and gated main publication on27November2026 after the earlier
automatic approval rejection. That approval blocker is resolved. Exact-SHA remote
gate/publication/parity were pending at that stage.
Published runtime07a2f7d82bf6088a6c6fef407df18dba642f17a1 passed exact-SHA
UI gate45993203681/job140485978440:1107 Python and all ten browser suites in
418.380s, clean source. Publisher verified trusted gate and real active/strict
main ruleset27499066 with no bypass. Railway deployment8109119607 succeeded,
Core health200; rendered Core/executed wrapper/meta/uncached version.json all
match labor-v3-b20261127113432-proposal-pdf-detection-v8.4.29, zero exceptions.
CI artifact15194837776 SHA256826723ededc28dc35e6c70c6dff23ea4f684013f1b4c45c1f6f61ee11af8422b
verified and retained with browser/rollout receipts under outputs/labor-v3-pdf-20261127/
published-release. Anonymous parity is not owner authenticated acceptance.
The superseded8ff remote gate45991172599 failed at Profile logo after reload;
historical cause is unknown, artifacts retained. The unchanged current Profile
suite passed in76.230s. Owner footer revision passed44 focused Python checks
and native-coordinate/visual checks; the exact-SHA full gate above passed.
OWNER REPORTED FAILURE,27November2026: Generate Proposal returns an error and
no download. Existing traces confirm two failures14:20/14:22 Israel on
server.proposal_freeze (APIError), before rendering/upload; source reads succeed.
Run1ddd0dcceec14da5b6b13c365bc2cc33, estimate20261127120506, tracee01c6abd-8317-4507-842e-a856fe93be3e.
Existing immutable version count0. All object gates approved/priced; Partner is
unknown. Current SQL definition/guard needs live confirmation before repair.
The earlier local/CI passes did not establish owner end-to-end acceptance.
P1: repair actual generation failure with existing finalization/ownership/history
contracts retained. P2: owner also requests Project name wrapping around the
right-side technical dashboard; current long-title browser check omits admin
metrics and therefore does not test that overlap. Preserve short-title/menu/
dashboard/table geometry and test long names with metrics visible/collapsed,
member/no metrics, desktop/narrow widths. Screenshot attachment path is missing;
diagnosis proceeds from server evidence and reproducible local UI.
Owner latest clarification supersedes the old Unknown Partner group: Project
name, Partner and Client all optional; omit missing values everywhere in the PDF
and filename. Owner explicitly approved nullable existing metadata fields and
atomic finalization repair. Migration2026_11_27_final_approval_optional_metadata
applied12:34:18UTC; existing rows/counts/execute ACL unchanged. SQL real temp-table
matrix passes8 combinations/8 missing sentinels/versions/retry/ownership/approval.
Actual owner-case SQL finalization/retry now succeeds with rollback, real native
PDF185298 bytes/one preview built locally via read-only REST. No PDF was issued
or uploaded by replay. Title overlap reproduced with admin dashboard, corrected
using existing alignment callback, no added observer/timer/request. Original
Objects checks and new1280/901/390/1440 clearance pass. Labor V3.1 build
labor-v3.1-b20261127123416-proposal-optional-metadata-detection-v8.4.29 is preparing
for publication at that point. Now published runtime2faed17f57f2e9f4b921a292f9658f5a9c02cc6c
passed1119 Python/ten browser suites locally472.370s and exact-SHA GitHub gate
46000265646/job140509814086 in440.321s, clean remote source. No checks weakened.
Actual main ruleset27499066 active/strict/trusted gate/no bypass. Railway
8110139191 success, Core health200; real browser Core/executed wrapper/meta and
uncached version.json all equal the V3.1 build above, zero exceptions. CI artifact
15197519625 SHA2561f9bb2c7c792d98a10cd4676be9093b8feb92575fd3d065a2611db60cf064f57
verified. Durable receipts/control in outputs/labor-v3.1-20261127/. Owner subsequently confirmed all worked on27November2026. This accepts the V3.1
Generate/download repair; earlier checkpoints remain unchanged. No new archive/tag
checkpoint was requested.

V3.2 approved scope and validation history, owner request27November2026,
continuation3.17.4.6. Current published verification follows below:
P1 PDF: one terms block, English production time/payment-start and exclusion of
delivery/installation from that time, then both matching Hebrew translations.
Remove lead, duplicate Payment terms/remainder text and fixed Hebrew proposal
heading. Retain saved values/nullable settings/zero distinction, prices and old
issued PDFs. Normalize PDF logo height while reusing Profile upload normalization,
retaining full artwork/aspect/left anchor and adapting adjacent contacts to width.
P1 flow: after durable Generate success the same action becomes an enabled green
Download Proposal for the saved file, Set Prices loses confirmed green. First
automatic download, red secondary PDF, pending/error/retry, no regeneration and
ownership/snapshot/price invalidation remain. No new UI control/notice is added.
P1 spacing: owner screenshot14.57.28 shows File Review at50% with forced empty
space before closing actions. Existing viewport-fill/min-height:auto causes it;
old1500px exception omits File Review and misses the50% viewport. Closing actions
must follow content at every scale, fixed Privacy retained; free viewport may
remain below short content. This supersedes only short-page bottom pinning.
Protect all x/width/height, scroll-end26px footer clearance, inputs/nav/auth and
saved data. Verify normal/mobile and zoom-equivalent50/33/25% CSS viewports,
including the actual screenshot-size File Review, mounted invisible bridges,
Project/Object and old-wrapper scenarios. No new timer/observer/request/rerun.
Runtime label Labor V3.2, final build labor-v3.2-b20261127132831-pdf-download-spacing-detection-v8.4.29.
Deploy title Labor V3.2: PDF, Download Proposal и отступы при масштабировании.
61 focused Python checks and Objects33.583s/Calculation105.629s pass. New
File Review gap28px at all three zoom-equivalent heights (before248.40625px),
all three downloads identical/one generation, ordinary Set Prices after success.
Full local1123 Python checks passed, browser gate running. Native Chrome control
unavailable; actual Streamlit/wrapper CSS viewports verified, owner50% acceptance
remains open. One-page control from actual immutable owner snapshot,185342 bytes,
English-only heading and EN/EN/HE/HE terms verified visually. Old issued PDF is
unchanged; template applies to new generation. Validated883-file/5,140,347-byte
archive, exact-SHA remote gate/publication remain pending.
Owner then reported uneven English/Hebrew line leading before publication.
Measured15.36/15.04/20.36pt baseline gaps: the old terms loop included Hebrew's
HTML-box5pt safety padding, plus native/Story baseline offset. Both languages
now use the same existing shaping path, original faces and18pt grid; measured
18/18/18pt. New PDF regression passes, revised52 focused and1124 full Python
checks pass. Actual saved-snapshot control186939 bytes/one page, no write.
Candidate21a0b36f full local1123/ten481.849s and remote46005952467 pass are
superseded, never published. UI source is unchanged; exact revised full remote
gate is required. Current build labor-v3.2-b20261127132831-pdf-download-spacing-detection-v8.4.29.
Exact bd97465a gate46007694313 failed Calculation Continue: server log confirms
NameError scenario from6 chained fixture_labor_loader wrappers. The fixture
re-captured a previous script wrapper, whose globals Streamlit had cleared.
Actual-source deterministic regression reproduces that precise failure; retain
original production loader once in the fixture instead of wrapping prior scripts.
All19 release-check tests pass after repair. Product code/readiness/pricing,
12s timeout and all assertions remain intact. New Calculation/exact full gate
required. Failed CI artifact15202443614/99fef429caa31364b7a1996757771bc54124d1d79cd75da5675237c76d13bac4
retained. Runtime bd97465a remains unpublished, actual main is accepted V3.1.
Fixture-corrected Calculation113.004s passes original assertions/deadlines;
1125 Python checks pass26.80s. Validated883-file/5,143,350-byte archive. Final
candidate full remote gate required at that stage; no production algorithm was changed for CI.
[verified] Final exact runtime8f06b549e607ce854a8f281700ff217bcce73952 passed
GitHub46009101584/job140539715132:1125 Python,6 subtests,all10 browser suites,
445.267s,clean remote tree. Artifact15203247156 ZIP SHA256
25e227fb918ba5ac1d0fb6944cc241614830b3ea2ecf3e88eb6e15f1238a6eeb verified.
Published through the required publisher; actual main8f06b549 and remote ruleset
27499066 active/strict/trusted/no bypass independently confirmed. Railway exact
commit status success13:49:43UTC, provider deploymentc785f89c-723a-480d-b8ef-9fca502765e3.
GitHub deployment8111387111 bridge still said in_progress13:57UTC despite that
terminal provider success, retained as evidence. Core health200/ok, target
Cloudflare Pages success; live browser Core/executed-wrapper/meta and public
version.json all match the final build, no Streamlit exceptions on Sign in.
Legacy separate Workers Builds fails as before, existing deferred item retained.
Final real CI File Review gap28px/all3viewports, action56px; PDF baseline gaps
18/18/18pt in both languages. Permanent evidence and final186939-byte control
in outputs/labor-v3.2-20261127/. Old production PDF/snapshot/references untouched.
Owner new-PDF/50% acceptance pending, not a newly accepted checkpoint. Native
owner Chrome was unavailable; actual Streamlit/wrapper CSS viewports passed.
Records-only branch follow-up does not trigger a second main/runtime deployment.
OWNER-ACCEPTED MECHANISM, P1, FULL CHECKPOINT REQUESTED27NOVEMBER2026,
27November2026, same continuation3.17.4.6. Owner explicitly approved new public3.3.
Outcome: changed inputs revoke Set Prices and both download actions; reconfirm,
Generate and first-download the next immutable Vn. Technical retry keeps a number;
repeat download creates none. Reverted edit still reconfirms. Keep date in PDF/
metadata, omit date from filename. Keep existing issued files/nullable fields.
Approved architecture: optional Partner -> stable Project -> content-hash Source
Files -> independent object/calculation sets -> project-wide numbered proposals.
Same bytes/renamed file reuse identity; changed bytes create a new source within
that project, no name-based object merging. Add project_files and a nullable
source_file_id FK, full atomic calculation snapshots, immutable history/source
identity, service-only writes and company-scoped reads. Explicit future project
picker uses owned UUID; existing callers retain named/unnamed matching. Existing
All Projects now hosts history, with no separate page or CRUD. Original causes
verified: cached URL bypass and unique(company,estimate) returning only the first
PDF. SQL pg_temp checks passed1201 frozen lines, source identity, immutable
history and canonical-name projection. Exact runtime a077dd848db55a683ed8312ea5d31789e1b730cf
passed1159 Python/6subtests/all10 browser suites in GitHub458.863s, local423.238s.
Migration bbf849eb62ba51a4aba459bad3c9653dbd35e176a8e0b647839e74495e4bc933 applied
16:53:44UTC; existing3organizations/3projects/2versions byte-content digests
unchanged, no generated test history. Private RPC/table ACL and REST projections
verified. Publisher moved main after the trusted full gate; actual ruleset27499066
active/strict/trusted/no bypass confirmed. Railway69535f91 and Pages succeeded.
At16:56UTC real headless Chrome Core/executed wrapper/meta/version.json all match
labor-v3.3-b20261127154849-proposal-file-versions-detection-v8.4.29, health200/ok,
anonymous Sign in, zero exceptions. This is not owner-authenticated acceptance.
Evidence outputs/labor-v3.3-20261127/, including SHA-verified full CI ZIP, migration
and served-build receipts. Previous independent runtime8f06b549 remains preserved.
Owner approved softer compact EN paragraph then conversational-business Hebrew,
Installation as next sentence in same paragraph, no final full stop. UI label
Estimated production time, existing caption preliminary estimate in working days /
installation time not included; no new notice. Keep18pt leading/right alignment,
all earlier geometry/costing/persistence/auth/tenant/old-wrapper protections.
OWNER-ACCEPTED MECHANISM, ALL PROJECTS INTEGRATION, P1,
OWNER CLARIFICATION27November2026:
Use the existing All Projects page for Partner -> Project -> File -> Calculation
-> immutable proposal history and its objects/PDFs. Retain its header/navigation,
local native expanders, tenant/read protections and existing latest-project row.
No new page or project CRUD controls. Paginated/four-parallel reads and batched
PDF signing avoid per-version/accordion requests. Full exact browser gate confirms
all generated versions, identical-name distinct sources, old prices/PDF bytes,
partnerless/legacy/mobile and zero rerun on native history. File Review rename
then Continue/reconfirm/Generate createsV5 while V1 retains its old object name.
FULL CHECKPOINT, P1, OWNER REQUEST27November2026, same work3.17.4.6:
Exact baselinea077dd84, source880files/5142854bytes, independent restore1159 checks
and four network-blocked material controls passed. Source/records tags, bundle,
migration/release/CI/PDF evidence and verifier/manifest preserved separately.
Owner reports mechanism works; no claim of exhaustive manual UI acceptance.
Guide notes/LABOR_V3_3_PRODUCTION_CHECKPOINT_2026_11_27.md.
PUBLISHED VISUAL REFINEMENT, P1, OWNER NEW-PDF ACCEPTANCE PENDING,
OWNER REQUEST27November2026, same PDF objective:
After preserving baseline, three explicit rows in each EN/HE production block:
Preliminary production time estimate:, approximatelyX working days/payment,
until items ready for site delivery plus Installation time not included.
Owner explicitly retained Installation at end of row3. Keep fields dynamic,
NULL/zero handling,18pt leading/right alignment and no final full stop.
Offline saved-owner control1A4/188660bytes, three rows per language,18pt pitch
and63.79pt footer clearance. Full local1163/all10 passed550.498s; one earlier
10s recovery boot timeout retained, unchanged focused/full retries passed.
Exact final3136a583 passed GitHub1163/6subtests/all10 in461.836s, normal publisher
and actual strict/trusted/no-bypass main verified. Railway/target Pages success,
Core/executed wrapper/meta/version.json parity23:24:33UTC, health200/ok. New
format applies to next Generate, existing PDF bytes unchanged. First remote
002695e7 failed and masked its primary error while capturing a second-page
screenshot; original-preserving diagnostics added, final full gate passed.
All failed/passed evidence retained, no assertion/deadline weakened. Baseline
a077dd84 remains accepted/immutable; later visual acceptance pending.
COMPLETED, OWNER-ACCEPTED REAL CYCLE, P1, Labor V3.5,
OWNER REQUEST28November2026, continuation3.17.4.6. Owner accepted V3.4 improvement
but reported early/50-to60 jumps and a long83 pause. Latest real cycle80.347s;
exact83 phase/paint unknown. Pending refresh now uses the same owned worker's
accepted seeds rather than blocking on unrelated result reads; scoped terminal
reads/errors and foreign-worker fallback remain. New real weights5/8/40/50/65/
66/67/catalog74/material-plan82/layout88 retain Parts90 and final99. Catch-up
is2 points/s on the existing fragment, variable bands advance gradually and
never delay a ready result. No added timer/poll/worker/model/progress write.
Accepted quantities retain their receipt across seed renders until actual
server-rendered value agrees. Pricing/versions/failed writes/reopen/auth and all
prior scenarios preserved. Exact4f11834c passed clean GitHub1198/6subtests/all10
in437.451s; artifact hash/CRC/SHA verified. Local full1198/all10 in563.632s passed,
four frozen material controls unchanged/network blocked.1353 remote browser
frames have no regression/early100, largest3-point step, held material moves,
quantity2 persists to completion. Normal publisher, real strict/trusted/no-bypass
main verified. Railway874568b2/target Pages succeeded, served V3.5 Core/executed
wrapper/meta/version match08:18:57UTC, health200/ok. No paid run/production
calculation/quote/schema change. Source882files/5172711bytes backup validated.
Owner28November accepts the new real cycle as very smooth overall;70/71
brief pauses and93-to-ready jump are nonblocking. Old83 paint was not independently
captured or reproduced in production. Evidence and rollback:
notes/LABOR_V3_3_PERFORMANCE_AUDIT.md. Previous V3.4/PDF checkpoints retained.
COMPLETED FULL CHECKPOINT, P1, OWNER REQUEST28November2026, work3.17.4.6.
Exact4f11834c and separate records pinned, source882files/5171097bytes,
independent bundle restore1198 checks/four frozen controls passed. Official
full gate/artifact, source/records ZIPs/inventories/tags, manifest/verifier,
applied migration/current PDF evidence and protected unrelated TODO patch retained.
No runtime deployment or new paid run; accepted70/71 and93-to-ready observations
are not reopened as repairs. Guide notes/LABOR_V3_5_PRODUCTION_CHECKPOINT_2026_11_28.md.
COMPLETED TRANSITION TRIAGE, P1, OWNER REQUEST28November2026, after checkpoint:
Current grouped inventory, leave-alone/work candidates, timing provenance and
bounded solutions: notes/LABOR_V3_3_PERFORMANCE_AUDIT.md, Current transition triage.
Owner explicitly requests immediate visible startup feedback in place of the
empty grey mask, including initial entry, reload, hard reload and post-deploy
refresh. PUBLISHED V3.6, OWNER REAL-CYCLE SPEED ACCEPTANCE PENDING, P1: use the existing loading shell, show a
truthful loading message/indicator immediately and retain it until actual ready;
do not fabricate percentages or expose incomplete screens. This broadens the
previous deferred recovery-only3.15.26 request, which remains referenced below.
Startup feedback remains pending alongside the owner-selected customer loop
below; Admin is P3, lowest priority. Owner approved the whole packet28November.
Published Labor V3.6 continues the existing3.17.4.6 reference, without allocating
a new block/number. Runtime9ce04226 passed exact clean1212/6subtests/all10 remote
502.571s and local full648.274s. Normal publisher/real strict/trusted/no-bypass
main, Railway/Pages, served Core/executed wrapper/version/health verified.
OWNER-REFINED PLAN28November2026, P1: prepare the selected object's authoritative
Object Detail snapshot before exposing Review. Additional end-of-calculation
presentation preparation is acceptable; an active Review that still requires a
slow data load is not. Target approximately0.5s click to interactive card, to be
verified rather than promised. Reuse existing bounded prefetch/fragment paths,
do not restart in-flight work, preserve quantity/write/access/freshness guards.
Prepare per object, without making one card wait for all other cards. Cache
immutable source/run data; quantity and other dependency changes invalidate only
affected state. Progressive loading may cover noncritical presentation only,
never incomplete prices, edit readiness or unsafe actions. Active proposals:
Project -> Object Detail first; Project -> File Review cached return; Last
Estimate -> File Review cold/warm load; terminal Processing -> File Review;
APPROVE -> Project committed result reuse. Remove ordinary Back -> Project
(historical1.319s) and File Review -> Project(latest0.543s) from current repair
scope, retain as regression controls. Do not confuse1.32seconds with minutes.
Processing handoff means the interval after the job result, not Detection
duration. Current-code proposals and existing optimizations are distinguished
in the audit. V3.6 adds full Object/Labor/Overhead preparation before
Review, selected-Future reuse, same-slot Retry, the existing fragment's bounded
presentation refresh, parallel owned File Review reads and pending-local-worker
read avoidance. Simple approval preserves unchanged caches; shared-cost changes
retain invalidation. Four frozen network-blocked material controls passed.
Scoped cache/quantity/ownership/readiness checks and both full gates passed.
Object preparation stops only its native fragment timer, without an app rerun.
Local prepared Object clicks198-227ms; production target remains unaccepted.
Scope/evidence: notes/LABOR_V3_6_TRANSITIONS_2026_11_28.md.
Rare top-left Loading/Updating surface: DEFERRED pending owner screenshot/URL.
Please wait is explicitly rejected by owner. Exact surface not identified;
releaseDeployCover removes flex before160ms fade, a source-supported hypothesis,
not a confirmed reproduction. Owner authorizes including a confirmed correction
in the next deployment, not a separate speculative release or further hunt now.
V3.6 preserves centering through deploy-cover fade and verifies it in browser
tests. The exact rare surface described by owner is still unidentified; do not
claim that this proves the identity of the earlier top-left message.
CURRENT TRANSITION FOLLOW-UP, P1, 28 November 2026, work 3.17.4.6:
OWNER REVIEW OF V3.10, 28 November2026: unchanged Back and purple percentages
accepted; overall navigation considered acceptable for now. Further fundamental
transition optimization is DEFERRED BY OWNER, including APPROVE return. Fresh
Back n4 median0.969s (three0.765-1.095s, one refresh3.577s), compared with older
4.578s(n1). APPROVE10.213s(n1) is NOT an end-to-end improvement over7.067s(n1),
although return preparation decreased4.085->3.241s. Project full reload8.074s
cannot be directly compared with previous File Review11.517s. Small samples.
COMPLETED, OWNER-ACCEPTED V3.11, P1, USER REQUEST, 28November2026:
numeric Escape/empty blur cancellation in
Project/Object and explicitly Profile. Restore focus-entry value (including
prior unsaved draft), explicit0 remains real edit under existing validation.
Owner supersedes optional Profile clear-toNULL by blank blur; backend NULL and
initially blank optional fields remain supported. No navigation optimization,
new control/poll/request/write or text/contact/identifier change. Scope/scenarios:
notes/LABOR_V3_11_NUMERIC_CANCEL_2026_11_28.md.
Publication a4052c00, runtime f52282bb, clean CI1247/all10 passed581.478s and
source-equivalent full local633.740s. Numeric same-field keyboard blur race
confirmed/fixed and retained in permanent checks; failed first candidate not
published. Ordinary Markdown receipt is the only source/publication difference. Actual
Railway077aa986/Pages/Core/wrapper/version/health parity verified20:36:52 UTC.
COMPLETED FULL CHECKPOINT, OWNER REQUEST, P1, work3.17.4.6: owner accepts the current
V3.11 cycle and several hard reloads on different pages; remaining latency is
acceptable for now. APPROVED recolor was withdrawn, keep current styling.
Exact894 runtime files independently restored,1247 Python checks/four frozen
controls passed. Exact source/release receipts, runtime/records tags, bundle,
manifest and final remote verification are preserved in
notes/LABOR_V3_11_PRODUCTION_CHECKPOINT_2026_11_28.md and its checkpoint.json.

COMPLETED INITIAL INSPECTION, USER-REQUESTED SECURITY AUDIT, P1,28November2026:
owner clarified inspect/report only, discuss repairs later. Current code,
production ACL/RLS/RPC/storage metadata and safe local canaries inspected.
Runtime/schema/Auth settings unchanged, production reads/EXPLAIN only, no writes.
Findings, severity, evidence and untested limits are retained privately:
/Users/qb/Documents/ChatGPT/Costerly/outputs/labor-v3.11-security-inspection-20261128/report.md.
Detailed findings have not been published to GitHub.
PUBLISHED/VERIFIED, OWNER ACCEPTANCE PARTIAL, Labor V3.12,29November2026:
close shared-catalog browser writes, reject negative sale prices, keep filenames
as text. Owner explicitly rejects periodic authorization/membership checks and
added complexity for this small MVP. On successful employee-access removal,
reset that user's open app sessions; existing sign-in membership gate rejects
renewed company access. Proposed15s heartbeat and broader reauthorization are
CANCELLED BY OWNER for this iteration, not pending implementation.
Use the existing connected Streamlit runtime's one-shot rerun delivery, scoped
by server-side user/company identity. No timer/poll/new endpoint/role schema.
Native session adapter is pinned/tested against Streamlit1.64.0. Multi-runtime
push delivery is outside this MVP implementation; deployment topology remains
a verification limit, not a claim that local delivery spans separate replicas.
Explicit0 remains valid; inspect old invalid prices without rewriting history.
Context-safe filename serialization preserves exact text and existing preview UI.
Before/after, tests and publication: notes/LABOR_V3_12_SECURITY_2026_11_28.md.
Existing work reference3.17.4.6 retained for continuity, no new block assigned.
APPROVED recolor stays withdrawn; other accepted workflow remains protected.
Exact9919392e clean CI1258/all10 passed522.399s and clean full local636.691s.
Four frozen controls passed. SQL applied without business-row writes. Railway/
Pages and actual Core/wrapper/version/health parity verified06:55:26UTC29November.
Owner manual scenario: two idle member sessions, owner Remove Access, both to
Login and fresh sign-in cannot restore company access; owner/other user retained.
Positive/0 price and multilingual quoted filename preview remain usable.
OWNER REVIEW29November2026: sale-price behavior accepted, minus is immediately
removed, positive and explicit0 work. Owner explicitly defers the filename visual
check and employee/two-session logout check. Record them as separate manual
acceptance tasks in the current queue, not new implementation or failing checks.




DEFERRED AGENT PROPOSAL, P2, CI READY DIAGNOSTIC: one Profile ready failure
following two Core document navigations; no server exception, unchanged Profile
source, full local and unchanged-source full remote replay passed. Cause unknown;
retain failed artifact15278928669/logs. No Profile runtime fix or weakened test.
Investigate only on recurrence, not part of further navigation optimization.
IMPLEMENTATION/PUBLICATION VERIFIED, OWNER SPEED ACCEPTANCE PENDING, P1,
OWNER-APPROVED Labor V3.10 package, same continuation work:
full reload restoration, APPROVE -> Project and Object Back -> Project. Unchanged
Back preserves valid Project cache; acknowledged Save retains canonical refresh.
Reuse committed approval plan and overlap independent context/commercial reads,
retaining writes, auth, readiness, APPROVING/green APPROVED/Done/PDF semantics.
Project calculation percentages become shared-accent purple/700 weight without
changing progress timing. Existing full gates and exact Core/wrapper publication
checks remain. Scope/scenario matrix: notes/LABOR_V3_10_TRANSITIONS_2026_11_28.md.
No speculative browser-ready guard change or timeout-specific hunt.
Published runtime0a99c988: exact clean1247/all10 CI550.484s and full local623.977s
passed, four controls unchanged, actual Core/wrapper/version/health verified.
Same-read full reload exceeds15s in V3.9 and takes8.427s CI/8.973s local in V3.10;
these are synthetic, not production speed acceptance. Owner begins real cycle.
IMPLEMENTATION/DEPLOYMENT VERIFIED, PRODUCTION SPEED ACCEPTANCE PENDING,
LAST ESTIMATE ONLY, Labor V3.9 runtime a38d7278. Existing one-shot company/run
receipt opts into bounded independent publication/Project/cost-input read joins.
Ownership, canonical data, cost math/write order, readiness and 15s deadline
stay. Controlled V3.8 times out; same read work finishes in 8.481s locally and
7.617s in CI. Exact clean GitHub 1241/all10, every local contract stage and four
saved controls passed. Actual strict main rule/normal publisher/Core/wrapper
parity verified. The first local full run's unchanged version_refresh timing
assertion failure and passing isolated remainder are retained explicitly.
Baseline: four production successes 2.672-7.486s, median 2.951s; one 14.999s
failure with 14.214s server/13.176s File Review preparation. Specific query
attribution and new production speed acceptance remain unknown.
Scope/evidence: notes/LABOR_V3_9_LAST_ESTIMATE_2026_11_28.md.
FRESH OWNER-CYCLE REVIEW, 28 November 2026, checked19:16:37 Israel:
New Estimate n5 0.528-1.248s, median0.745s; Last Estimate successful n6
2.788-5.906s, median3.327s. Owner says repeated Last feels faster but does not
give full speed acceptance. Small noncontrolled samples do not prove a speedup.
DEFERRED BY OWNER, P1, timeout-specific investigation: one14.999s failure on
the first entry after browser build update, followed by six successes. Owner
prioritizes full reload instead. Trigger to reopen: failure repeats in ordinary
use independent of a deployment. Deployment-only cause remains unknown; retain
the witness and unchanged15s deadline, do not mark the defect fully resolved.
IMPLEMENTED V3.10, SPEED ACCEPTANCE PENDING, P1, FULL RELOAD TO FILE REVIEW:19:15 reload
took11.517s; server8.441s includes File Review6.491s and auth0.714s. Next bounded
scope should optimize owned canonical restore, preserving auth, current data and
readiness. First after-update Upload reload12.456s instead had server1.470s plus
8.923s browser ready-component delivery gap, exact cause unknown. Investigate
that gap separately before changing browser guards. The later owner-approved
V3.10 package implements bounded restore/return fixes. New/Last repeated paths
retain their accepted behavior.
Navigation telemetry distinguishes reload/navigate, not hard/ordinary reload.
Evidence: notes/LABOR_V3_3_PERFORMANCE_AUDIT.md, V3.9 owner-cycle subsection.
The following baseline APPROVE/Back outcomes are implemented in V3.10, new production timings pending:
- P1, implemented V3.10, acceptance pending: reduce APPROVE return preparation.7.067s(n1) includes
  accepted write1.951s and4.085s after-write preparation. Existing allocation
  receipt reuse is implemented; locate remaining Labor/canonical refresh work
  before removing duplicates. Preserve APPROVING/green APPROVED and truthful Done.
- P1, implemented V3.10, acceptance pending: fast unchanged Object Back -> Project.4.578s(n1),3.406s
  in Project preparation. Back currently marks pricing dirty even without edits.
  A safe correction depends on reliable browser-write acknowledgement, retaining
  canonical refresh after real Save/qty/price changes. No blind dirty-flag removal.
Recommended no-current-work: Project/Object1.047-1.329s(n2), File Review/Project
0.866-1.485s(n4), New Estimate0.531-0.966s(n3). Owner explicitly accepts the
approximately5-6s restored Estimating -> Review delay, not separately instrumented.
Startup diagnostic only: one156.954s wrapper->reveal interval despite server
ready in1.193s, followed by3.427s normal startup. Foreground visibility unknown;
do not call it157s of active waiting or repair startup speculatively. Other paths
have no fresh sample here; prior dated results stay historical, Admin lowest.
Evidence/current analysis: notes/LABOR_V3_3_PERFORMANCE_AUDIT.md, V3.9/V3.8 sections.
DEFERRED AGENT PROPOSAL, P2, UI VALIDATION ONLY: investigate the fixed8150ms
observation versus synthetic9000ms ready in version_refresh. One local V3.9 run
saw the mask already hidden; the unchanged isolated retry and complete CI passed.
Browser timestamps for the first failure are unavailable. Preserve the original
startup-ready contract/assertions; no test/runtime change is approved here.
HISTORICAL V3.6 REAL-CYCLE FEEDBACK28November2026, PARTIAL ACCEPTANCE, P1:
Accepted fast paths: File Review/Project, repeat Project/Object, ordinary Back,
Profile/tabs and New Estimate. APPROVE and Last Estimate remain unaccepted.
Read-only matching-build logs: APPROVE2.062/4.965/6.848s; Upload Last Estimate
4.973/6.137s; Project/Object median1.381s(n7), not the synthetic0.2s result.
COMPLETED REPAIR, OWNER-ACCEPTED V3.8 CHECKPOINT, work3.17.4.6:
After editing, New Estimate -> Last Estimate -> File Review -> Project had remained
blank except navigation/actions (owner screenshot14:01:59 Israel). Owner confirms
it persists and cannot scroll in either direction, not an off-screen table.
Matching V3.7
telemetry marked that last transition ready at14:01:53 in930.4ms; source/server
errors were not logged. Ready receipt alone does not prove retained visible UI.
Repair preserved saved calculations and the accepted UI contract. Full sequence
and native idle fragment ticks identified the clearing event. No new cache/router
architecture or additional performance claim was introduced.
Separate live-speed review: APPROVE4.68-7.00s includes3.35-3.61s return preparation;
Back4.16-5.12s, Last Estimate2.48-5.37s after more interactions. Performance remains
unaccepted. Diagnosis and sample limits: notes/LABOR_V3_7_APPROVAL_2026_11_28.md,
Owner real-cycle review. Short synthetic saved/unsaved, held/fast preparation and
deferred File Review publication replays did not reproduce the blank state.
Owner explicitly requires autonomous code/log diagnosis, no owner DOM work.
CONFIRMED REPRODUCTION AND BOUNDED REPAIR, published Labor V3.8: a late empty
File Review widget acknowledgement carried by the real Project auto-rerun runs
its old field callback. That callback sets screen=file_review; the Project-only
fragment guard returns, clearing its header/title/table while outside actions
remain. Before repair the same blank screenshot is reproduced. Field save/name
callbacks no longer navigate; accepted writes, CAS, empty/echo rejection and
button navigation remain. Focused before/after browser evidence exists. Exact
historical browser payload was not logged, so do not claim it was recovered.
Permanent two-field New/Last Estimate regression passes. Exact clean cb70b113:
1231 Python/all10 browser suites passed locally601.522s and remotely576.231s;
official artifact digest/CRC/SHA/clean tree verified. Normal publisher, actual
strict/trusted/no-bypass main rule, Railway/Pages and actual executed V3.8
Core/wrapper/version/health parity verified. Profile runtime is unchanged; only
the existing reload test now awaits its normal startup-ready prerequisites.
Owner tested the cycle, permits approximately5-6s Estimating -> Review after
New/Last Estimate and requests a checkpoint. Full source/restore/records/tags/
gate evidence is preserved in notes/LABOR_V3_8_PRODUCTION_CHECKPOINT_2026_11_28.md.
Earlier V3.5/V3.3/Objects/V1.3.3 checkpoints remain immutable. Remaining latency
work is the separate pending proposal block above, not an uncompleted blank-page fix.
Evidence/verification: notes/LABOR_V3_8_PROJECT_RENDER_2026_11_28.md.
PUBLISHED, OWNER REAL-CYCLE ACCEPTANCE PENDING, P1, LABOR V3.7, work3.17.4.6:
Runtime d9177eb2 restores APPROVING/green unchanged APPROVED/no repeat write;
acknowledged receipts, canonical prices/PDF input revision and complete current
Object/Labor/Overhead state precede Project Done. The deterministic Future/paint/
stop race is fixed by harvest-before-paint, with the existing scoped interval.
Last Estimate reuses one valid last Project read snapshot across New Estimate;
new upload/worker/access/confirmation identities and canonical Naming/qty checks
are preserved. Included P2 requirements verified: numeric0 clears visually,
untouched blur restores it without a write, explicit Delete still clears nullable
values. LDSP without coating demand hides Part Coating; eligible mixed/wood work
and cost formulas remain. No unrelated UI, model, schema or infrastructure edits.
Exact clean1224 checks/6subtests/all10 GitHub gate496.556s and full local1224/all10
495.473s passed; four frozen controls unchanged. Normal publisher, actual strict/
trusted/no-bypass main rule, Railway/Pages and served/executed Core/wrapper parity
verified. No new authenticated production speed claim; owner should repeat the
APPROVE and New Estimate -> Last Estimate cycles before full acceptance.
Last fully accepted checkpoint stays V3.5. Source/scenarios/receipts/rollback:
notes/LABOR_V3_7_APPROVAL_2026_11_28.md. V3.6 timings above are baseline only.
V3.4 PUBLISHED EVIDENCE (owner accepts improvement, long-pause refinement active):
Labor V3.4, continuation3.17.4.6. Project calculation counter replaces the old
post-Parts-Check70 with90; real geometry20/understanding45/locator60/inventory75/
block geometry80/Parts85/materials88/demand94/assumption-check96/allocations98/
final plan99 receipts. Existing interpolation stays below the next milestone,
all active objects wait for final persisted readiness. Failed stays Failed;
old/duplicate/backwards/finished-worker receipts cannot regress or revive it.
No added polling/timer/model call/durable progress write; existing proposal,
pricing, history, costing, navigation-away and saved reuse remain protected.
Exact997a4a33 published through normal publisher after clean GitHub1188checks/
6subtests/all10 gate485.604s; artifact digest/CRC/SHA and actual strict/trusted/
no-bypass main verified. Local full551.732s plus version-only60checks/22.683s
browser refresh passed. Four frozen material controls unchanged/network blocked.
Railway89aa6b9a and target Pages succeeded; served Core/executed wrapper/meta/
version.json match V3.4 at07:34:57UTC, health200/ok. No new production calculation,
paid model run, quote or schema mutation. Source backup882files/5164658bytes
validated. Owner then tested a real cycle and accepted overall improvement;
the long83 pause and jumps are the active V3.5 follow-up above.
Evidence/limits: notes/LABOR_V3_3_PERFORMANCE_AUDIT.md. Older unissued3.3 candidate
was superseded/cancelled; public increment explicitly requested by owner.
DIAGNOSED OBSERVATION, P1, OWNER OBSERVATION27November2026:
Repeat Download Proposal briefly appeared slow/strange, then fast. Distinguish
signed-link expiry/redirect/network/storage/browser opening from Generate freeze,
render/upload/signing and navigation shields. Reuse telemetry/read-only probes;
no repair until an actual cause or reproducible fault is supported. Preserve
issued bytes, immediate actionable download and no new version on repeat.
Isolated real Chrome existing-file downloads1.362/.438/.073s, identical bytes;
repeat _blank popup observed, first automatic helper has no popup. Persistent
long delay not reproduced. Proposed reuse of first-download interaction remains
unimplemented pending its bounded interaction matrix.
PENDING NEXT RELEASE, P1, OWNER REQUEST27November2026, not in V3.3:
Reduce duplicate Partner/Project creation through searchable existing-catalog
suggestions while typing, including prefix D and equivalent address/name token
orders (Prospekt Mira12 /12Prospekt Mira). Research UI best practices before
implementation. Empty catalog permits plain first creation; populated catalog
prioritizes choosing an existing entity, with explicit new creation retained.
Selection binds stable IDs rather than rewriting names. Matching may normalize
case/spacing/token order for ranking only, never auto-merge similar entities or
mutate old versions. Scope suggestions to company and selected Partner/Project;
cover keyboard/mobile, homonyms, changing parent selection and read failures.
Dependency: V3.3 stable IDs/catalog foundation. Next public/work number unassigned;
finish/verify V3.3 before starting this separate UX task. Current record:
notes/LABOR_V3_PDF_2026_11_27.md, Labor V3.3 section.
Acceptance cases: Ada, many/long rows and multiple A4 pages, absent optional data/
logo/preview, Hebrew and mixed scripts, manual prices/quantities/zero service values,
VAT and rounding, advanceNULL/0/70/100, missing production days, retry after storage
or reference-write failure, repeat click, profile edits after issuance, old PDF
repeat download and cross-company ownership. These are required scenarios;
local fixtures do not establish owner production acceptance.

COMPLETED LOCAL WHITE-BACKGROUND REVISION, P1, USER REQUEST26November2026.
Ada proposal V3 has explicit opaque white paper and white HTML/viewer underlay,
plus white350x450/1050x1350 slide PNGs. V2 text, amounts,15-working-day/70%-advance
terms, company mark and previews unchanged. New artifacts:
output/pdf/ada-commercial-proposal-v3-white. Original files preserved;
no application or deployment change. Owner review pending.

COMPLETED LOCAL ADA PDF MOCKUP V2, OWNER REVIEW PENDING, P1, USER REQUEST,
26November2026. Revise the approved temporary client-commercial-proposal-a4
layout using the owner's23.24.40 Project Adda screenshot. Same Hebrew company
mark/contacts/requisites, typography, white A4 and lowercase Costerly attribution.
Title Commercial Proposal: / ADA, two small owned technical previews, Vanity
unit10597 and Display cabinet32337 (quantity1 each), Delivery1900,
Installation4500, Project Price49334/VAT18%8880/Total58214, whole ILS and no
Self Cost. All three summary amounts28px Plex Mono; Price/VAT regular dark,
Total600 purple. Preserve15 working days and70% advance terms from approved
layout. One-page A4 PDF plus350x450 and1050x1350 presentation PNGs are in
output/pdf/ada-commercial-proposal-v2; self-contained HTML/design receipt,
render checks and reproducible helpers in tmp/pdfs/ada-proposal. Chrome,
Poppler and PyMuPDF render checked, totals/geometry/previews/fonts verified,
original PDF unchanged. No new Profile read, application edit, release,
provider call, database write or Canva edit. This is an artifact revision;
production PDF generation and deferred Profile button cosmetics are unchanged.

PUBLISHED, FRESH OWNER ADA RECOVERY VERIFIED, LABOR2.15, P1, USER REQUEST,
25 November 2026, latest Ada estimate and one-word OCR counterfactual.
Latest run c09d9a0f5b96420e8c0fca5b61249ec2, created 11:49 UTC, actual Labor2.14
build. Net 8111.53 ILS (Materials5712.60 + Labor1599.65 + Overhead799.28).
Same PDF SHA256 as the prior full V3.2 run and the owner-requested E9.6 maximum.
Confirmed cause: _stock_notes in estimation_display_parts.py rejects current
OCR label KapnycHbI at similarity0.7777778 below0.78; prior Kapnychbui scores
0.8421053. The 16mm number is still present. Missing carcass thickness prevents
dependent panel dimensions; late catalog defaults do not rebuild that geometry.
Both direct mirror labels are present, so the historical V3.2 label omission is
not the mechanism here. Offline replay freezes all10 model replies, reproduces
production Parts exactly, then changes only the role word in the two input copies.
61 Parts rows regain length/width; glass rows with geometry improve8/24 to24/24.
Owner requested full costing of this exact intervention: control reproduces both
objects' saved Materials/Labor/Overhead/net to the cent using the same frozen
current catalog/settings. Corrected net15051.32 ILS (Materials11985.76 +
Labor1825.40 + Overhead1240.16), VAT2709.24, total17760.56. No unpriced material
requirements remain; some cabinet packing dimensions still need review.
Historical maximum E9.6 is49385.07 net, 13November00:18 Israel;44000 of its
46589.69 base materials came from assumed price components, e.g.40 glass pieces
at200 ILS with missing geometry. It is not an accuracy baseline. Prior V3.2
comparison net13259.61. Evidence is in outputs/ada-latest-diagnosis-20261125,
especially diagnosis-summary.json and ocr-word-only-cost-experiment.json.
Diagnosis/counterfactual work was local and read-only:0 production writes,
0 fresh paid calls. Owner subsequently approved only lowering stock-role similarity
from0.78 to0.75, publishing it with a new Labor version, and doing his own fresh
production run. Current saved OCR, thresholds for other fields, defaults and the
rest of the costing algorithm remain outside this repair. Labor2.15 preserves
the2.14 checkpoint and existing work3.17.4.6; no new work block is assigned.
Historical follow-up:30 same-SHA Ada runs with72 saved input rows were checked.
29 earlier inputs pass this parser (28 use Kapnychbui, one Kapnychb); only the
25November input has the observed below-threshold role-label rejection.
Production introduction of0.78 is commit88f261dd7,12November12:45 Israel,
Estimation9 Parts Check from Upload. Git blame/log show the same hard-coded
threshold retained in current2.14. It is string similarity, not OCR confidence.
Initial test covers the previously accepted Kapnychbui spelling and conflicts;
no calibration or boundary test explaining exactly0.78 is present there.
Evidence:threshold-history-summary.json, ocr-history-analysis.json and
threshold-git-blame.txt in the same private diagnosis directory.
Owner-approved0.75 repair published as Labor2.15, runtimebae0e899,25November2026.
Clean exact-commit local1019/ten passed384.128s; trusted GitHub45616734770 /
139213955859 passed433.484s. Publisher separately verified active/no-bypass
main rule27499066. Fresh public browser confirmed Core/executable wrapper/meta/
version.json all matchlabor-v2.15-b20261125123857-ocr-role-075-detection-v8.4.29.
Unchanged saved OCR at0.75 reproduces the prior one-word-corrected Parts exactly;
64 historical object inputs across30 runs preserve the former stock result,
apart from today's intended16mm recovery.0 new paid calls or production data
writes. Fresh owner run a75c5dd7ff4a4b0882e785d73aaa6fbe,25November14:56 Israel,
uses the exact2.15 build and same PDF/native audit. Both Parts geometry signatures
and each object's monetary stages match the corrected forecast to the cent.
Net15051.32 (Materials11985.76 + Labor1825.40 + Overhead1240.16), VAT2709.24,
total17760.56. Cabinet Materials9101.88 match prior full V3.2 exactly; neither
object has unpriced material requirements. Differences from V3.2: vanity
Materials+283.02, Labor+443.46 (442.72 Preparation/Packing), Overhead+1065.23
(capacity1200 versus2016h, current3%/3% reserves and additional labor).
The specific OCR material-loss mechanism is recovered in this production witness.
Do not infer full OCR robustness, universal costing accuracy or a new accepted
full checkpoint. Cabinet packing remains partial for B02/B07/closure-A05, tracked
with Preparation and Packing below. Owner calls result more plausible, not full
costing acceptance. Private evidence: outputs/ada-labor-v2.15-owner-run-20261125/
comparison-summary.json.2.14 checkpoint preserved.
[Release/evidence](LABOR_V2_15_OCR_ROLE_THRESHOLD_2026_11_25.md).





COMPLETED, P0/P1, OWNER-ACCEPTED FULL CHECKPOINT Estimation9.47,23November2026, existing work3.17.4.6.
Protected baseline is the full9.46 checkpoint/runtimec731f2ac, records6606568f.
Sequence: (P0) diagnose/fix Contacts becoming permanently covered after a Profile
switch and Reload, preserve correlated ready, auth/role and all other tabs;
(P1) derive Overhead monthly allocation capacity from active Production employees'
Labor Costs hours, not the legacy workers*days*hours or a hard-coded1200;
(P1) remove the all-collapsed Object Detail Overhead-to-Self-Cost spacer while
retaining fixed Privacy and the normal expanded view; (P1) replace green bottom
Profile Save notices with acknowledged inline button Saved feedback across the
Profile Save paths, resetting to the original label and on a subsequent edit.
Preserve actual saved owner Pricing settings (markup50, buffer3, warranty3,
installation15, packaging1, delivery5), no seed/default overwrite. No Parts,
Detection, model or catalog work. Any capacity fallback must be explicit in the
cost audit; no new salary-hours policy is silently invented.
Verification matrix: all collapse combinations at desktop/narrow widths; saved
Overhead denominator equals current Production capacity and updates after worker
changes without rerunning Parts/materials; Pricing→Contacts with/without stored
logo, cold/warm/reload, success/failure and subsequent tab navigation; Save pending,
acknowledged Saved/default reset, failure/retry/new edit, same-tab/reopen and
company/user isolation in each existing Profile Save path. Cause verified: the
stored-logo guard entered a sidebar from the tab fragment, outside its layout.
Local/exact-SHA GitHub613/nine gates pass; Core/wrapper/meta/version match9.47
at14:32:26UTC. Runtime6764b9a7. Scope and retained evidence below.
The owner asks to update the GitHub UI contract after the verified changes,
retaining all earlier accepted behavior except the named spacing/save-feedback
amendments. No new notices/controls, no speculative infrastructure replacement.
Owner reports the achieved UI works and requests full preservation. Exact source,
runtime/records tags, bundle, full existing gates, portable controls and restoration
are retained with no runtime redeploy or paid call.
[Full checkpoint and restore](ESTIMATION_V9_47_PRODUCTION_CHECKPOINT_2026_11_23.md).
[Scope and evidence](ESTIMATION_V9_47_PROFILE_OVERHEAD_2026_11_23.md).

PENDING, P1, OWNER REQUEST23November2026: consolidate the complete GitHub UI
contract after the owner declares the interface phase finished. Preserve every
accepted behavior and its regression scenarios across future changes. Current
release amendments remain mandatory now; this final consolidation is separate
from the9.47 repairs and is not permission for unrelated interface changes.


COMPLETED, P1, OWNER-REQUESTED FULL CHECKPOINT9.46,23November2026, existing work3.17.4.6.
Owner returned from checking9.45 and authorised the deploy. During explicit Object
Detail Save, all footer Back/Approve links must immediately turn grey and be
inert to mouse/keyboard until the acknowledged result. Clicking Approve during
Save must not queue a later approval/navigation. Unlock on success/failure/timeout,
retain green Saved/new edit and failure draft/retry. Preserve preview→Approve
and direct Approve-with-draft behavior outside an explicit Save. Actual card has
Back to Objects and APPROVE; the footer-wide lock covers any return-link variant.
Updating app status uses the same shared typography as other loaders. One
ui/workflow_status.css source is embedded in Core and wrapper, parity required.
Every deployment/commit title must explicitly include Estimation9.46.
Owner explicitly superseded the checkpoint hold. Runtimec731f2ac is published
after clean local607/nine349.486s and exact-SHA GitHub607/nine338.972s gates
(run45176459497). Actual Core/wrapper/meta/version match9.46 at12:49:26UTC.
Save mouse/keyboard immediate-grey, success/failure/retry and shared status pass.
Full9.46 checkpoint:821 exact runtime source files, independent restore607 checks,
four network-blocked frozen purchase controls, private archive, bundle and separate
runtime/records tags. No runtime redeploy or paid call.9.45/9.44/9.41 preserved.
Fresh recognition and owner-authenticated observation are not inferred from this
preservation. See[checkpoint and restore](ESTIMATION_V9_46_PRODUCTION_CHECKPOINT_2026_11_23.md).
[Scope, mechanisms and evidence](ESTIMATION_V9_46_SAVE_LOCK_2026_11_23.md).

DIAGNOSIS COMPLETE, P2, NEW ESTIMATE LATENCY, USER QUESTION23November2026.
Latest recorded click7ec536e1 took3.7761s, old wrapper9.44/new Core9.45 reconnect,
auth restore0.687758s, platform header0.505571s. Earlier deployment transition
4.6189s includes1.001308s token refresh. No new calculation; local reset only,
then native Streamlit uploader generation and authenticated render. Warm-session
latency is not established by these cold/deploy witnesses. Eight local synthetic
New Estimate transitions in9.46 were228-350ms, not production timing. Proposed next: compare
warm/cold click→reset→auth→render→visible before changing the header/read path.
An immediate presentation shell and an immediately interactive native uploader
are different guarantees. No alternate uploader, auth bypass, extra request or
client-only accepted-state UI introduced in9.46. Existing immediate cover remains.


PUBLISHED9.45, P1, OWNER REAL-PROJECT ACCEPTANCE PENDING,23November2026, work3.17.4.6.
Owner accepts9.44 Save/card calculations. Fix configured unit SC dividing by
commercial copy quantity; preserve costed recipe and manual sale price, copies
multiply sale totals only. Actual witness routeBy-hwoNjEaG9:
run_30444c511c734fef9111e650d9b5e6a0, quantity3, oldunit5431.96,
existing card net16295.89. Guarded saved-data replay gives16295.89 for1/3/5 copies,
0 writes/models. Modern costs migrate through the existing deterministic basis.
Rename front options MDF Raw/MDF Veneered, keys unchanged. Match Objects and File
Review fixed-Privacy gap to26px, preserve remaining geometry and all prior flows.
Wide/narrow probes26.406/26.125px File Review,26.25/25.688px Objects. Full gates pass:606/nine344.036s local,349.026s GitHub45170507325. Runtime source1f872f01
published; Core/wrapper/meta/version match9.45. Full checkpoint preservation is on owner-requested hold; no full-checkpoint.json
receipt has been created. Owner next: reopen existing run,
check unit SC then change copies, confirm unchanged unit price/sale total factor,
footer and labels. No new block.
[Release and preservation plan](ESTIMATION_V9_45_UNIT_COST_2026_11_23.md).

PUBLISHED9.44, P1, OWNER AUTHENTICATED ACCEPTANCE PENDING,23November2026.
Quantity persistence is owner-confirmed. Repaired Object Detail totals mixing batch
section totals with per-item final cost, failed Save, and any Save navigation.
Save must remain on the card and turn green until another edit; Back confirms
unsaved changes, APPROVE saves/approves then returns. Keep unit prices on Objects.
Measure both Review/open and return/approval latency using actual events and
read/write/render timings. Standardise the content-to-fixed-Privacy footer gap
across screens, preserving the fixed footer. Owner explicitly requests these
repairs; no new block. Keep costing source/recognition and all prior checkpoints.
Save processes only changed inputs and their dependent material/formula/SC totals,
not a repeated Parts Check or recognition cycle. Front and numeric material edits
reuse saved Labor unless object quantity changes. Return the acknowledged worker
receipt into the existing scoped cache, avoiding a second read after persistence.
Owner confirmed the failed edit was front material. Exact historical backend
exception remains UNKNOWN; a post-write receipt-read failure is reproduced as a
supported failure mode, not asserted as the original transport error.
Runtimefa67572a, clean local605/nine278.354s and GitHub605/nine354.227s pass
(run45163779296). Core7997364902 success11:25:05UTC; actual executable Core/
wrapper/meta/version match11:26:46UTC. UI Save failure/retry/stay/green/new edit,
Back Stay/Leave and APPROVE at quantity3 pass1758/390. No paid run/project write.
Owner next: front material → Save → verify green Saved on same card, then APPROVE.
[Causes, limits and release](ESTIMATION_V9_44_DETAIL_SAVE_2026_11_23.md).
Route witness run_186f97810a4b4506a8fe356c0d5abf9b, object-001, quantity3:
4979.21 unit net/5875.47 incl VAT. Actual transitions8.382s cold Review,
3.487s warm Review,7.252s APPROVE return; stage breakdown retained privately.

PARTIAL VERIFIED READ-ONLY AUDIT, P1, OWNER REQUEST27November2026, extends23November options.
After full V3.3 checkpoint, inventory all page/stage/Profile/auth/Admin covered
transitions. Report production n/median/p95/range and explicit missing evidence,
separating event/rerun/write/read/render/ready/visible latency. Retain local
fixture timings as synthetic only. Prioritize measured bottlenecks and propose
small bounded fixes with protection/rollback, no blanket cache/overlay changes.
Current formal work number remains unassigned for implementation. November DB
read526 completed transitions;106 inventory paths/classes include56 Profile
tab pairs, with missing measurements explicit. Current V3.3 cold Project render
12.388s, Admin read-only RPC5.228s. Fresh full click matrix remains unverified:
authenticated IAB observed, but input tool cannot dispatch clicks/keys. Owner
asks agent to navigate, do not delegate manual matrix to owner. Proposal/report
notes/LABOR_V3_3_PERFORMANCE_AUDIT.md, no broad optimization patch. Historical witness:
Actual cold/warm Review8.382/3.487s has server render4.717/0.661s; APPROVE return
7.252s has render3.776s. Guarded profiling confirms detail reads attempt unchanged
pricing-policy writes. Proposed next: avoid no-op writes and parallelise independent
reads; then cache Parts/geometry/preview by immutable source revision. Assess each
with event/write/read/render/visible timing and existing tenant/auth/quantity checks.
These broader changes are not implemented by9.44. Its committed Save receipt/cache
reuse is part of the authorised repair, not an extra polling/prefetch system.

PUBLISHED9.43, P1, OWNER AUTHENTICATED ACCEPTANCE PENDING,23November2026,
runtimed41eb127. Both old quantity failures reproduced and repaired: warm card
quantity validation, and Review waiting only for its target's pending quantity
RPC. Ordered edits/HTTP503 retention/blur retry pass. Unchanged cards stay cached,
no read on editing, one scoped quantity projection on warm Review (actual guarded
0.804s/1 read/0 writes). Opaque shared-style Changing material cover passes1280/390.
Local572/nine311.441s and exact-SHA GitHub572/nine291.807s(run45143227565) pass.
Publisher verified active no-bypass27499066; Core7994630091 success09:10:31UTC,
actual executable Core/wrapper/meta/version match09:13:40UTC, HTTP200. No paid run
or production-project write. Existing work3.17.4.6 and all protected checkpoints
preserved. Owner next: quantity edit → blur → Review → card quantity → Back,
repeat with a different quantity, then inspect material-changing cover.
[Causes, retained failures and verification](ESTIMATION_V9_43_DETAIL_QUANTITY_2026_11_23.md).

PENDING AGENT PROPOSAL, P3, NARROW OBJECT HEADER,23November2026.
The390px saved-card screenshot shows Object label/native menu overlap. Shared
header source is unchanged by9.44. Compare with9.43 before classifying a regression
or implementing a separate layout fix. No owner approval to begin this work.

PRESERVED9.42, P1, PARTIAL OWNER ACCEPTANCE23November2026, release9.42,
23November2026 Israel (22NovemberUTC), runtime185e3c02. Objects Delivery/
Installation/object Sale Price/quantity persist on blur without Set Prices;
ordinary Review/Back/reopen, delayed/failed write/retry and latest-edit ordering
pass. Repaired stale snapshot and installer-iframe lifetime; narrow commercial
refresh1.201s/3 reads/0 writes, no cost/material rebuild. Object Detail explicit
Save/Leave without saving retained. Shared Changing material font/no card and
VAT18%/fractional label pass. Clean local567/nine308.639s and exact-SHA GitHub
567/nine287.013s(run45074429235) pass. Publisher verified active no-bypass27499066;
Core7985667441 success21:59:16UTC, actual Core/wrapper/meta/version match21:59:55UTC.
Owner next: edit Delivery/Installation, leave input, Review and Back without Set
Prices. No paid run or production-project write in verification; anonymous live
probe is not owner acceptance. [Release and evidence](ESTIMATION_V9_42_UI_PERSISTENCE_2026_11_22.md).

COMPLETED PRESERVATION OBJECTIVE, P1, OWNER-REQUESTED FULL CHECKPOINT, Objects
V2.6,21November2026. Freeze runtime82d55026, current records/designs and all
available release evidence, including the blocked50c850a3 CI and unknown cause.
Runtime tagobjects-v2.6-production-checkpoint-2026-11-21; records tag
objects-v2.6-records-2026-11-21. Helper-validated803-file source ZIP/4,600,280
bytes, full Git bundle, SHA256 inventory and standalone restore/check procedure.
Independent restoration and current records-gate receipts govern final completion;
no new runtime/deploy/paid run/project write. Previous V2.4 archive remains intact.
This accepts preservation of the achieved state, not a new complete manual
authenticated UI replay. [Checkpoint](OBJECTS_V2_6_PRODUCTION_CHECKPOINT_2026_11_21.md).

PUBLISHED, OWNER PRODUCTION ACCEPTANCE PENDING, P1, USER REQUEST, Objects V2.6,
21November2026. Follow-up after deployed
Object Details V2.5: technical metrics use R1/R2/... without object names, keep
the disclosure arrow fixed at the right, and prevent premature finished timing
while a row is active. Set Prices uses the existing Done green while the saved
basis is confirmed, resets after editing, and stage checkmarks must show both
strokes clearly. Latest owner addition: left-align Excel/PDF document frames;
inactive icons grey, available Excel green/PDF red. Availability remains the
existing disabled Project Summary placeholder and real Proposal URL, no exporter.

[verified] Minimal pre-change timing replay: ready at10s, active at20s, final
ready at35s incorrectly returns10s throughout. EstimationCycle.observe latches
the first terminal frame without revoking it when later data is active, and
R metrics display remembered readiness regardless of the current row status.
The specific data transition in owner run535bdac5fa14cc6bbbf7c6885c32109 has
not been independently read; do not claim its historical trigger is proven.
Repair only timing observation/rendering, not worker/costing/status publication.
Keep the dashboard one bounded line, with local horizontal overflow for large
object counts. No new timer, observer, request, rerun or persistent state write.
Preserve V2.5 Object Details and V2.4 body geometry/inputs/prices/proposal,
V2.2 protection and V3.2 costing. Verify resumed timing, large counts, arrow
collapse/refresh, confirmed/invalidated button state and document icon states,
then full exact-commit local/CI gates and actual served versions before publish.
Same interface continuation; no new hierarchical work block/number assigned.
Initial exact candidate50c850a3 passed local535/nine244.301s, but CI44924773751
failed Installation321 persistence (Delivery123 saved, Installation stayed130).
Main remained3493a84a. Input guard is unchanged; both instrumented local entry
modes passed, so the precise Linux event cause remains unknown. Retain failure
evidence. The same strict service test now starts with an actual inside-field
click/focus assertion, retains Tab commit, exact receipts and the original5s
deadline. No production input fix is included. If this recurs with explicit
pointer entry, stop publication and diagnose that interaction separately.
[verified] Final runtime82d5502689d83dfc8b75f3d41f50e350334c2815 published after
clean local535/nine242.988s and CI535/nine267.1s (301s job), run44925791103,
job136911465989/artifact14715334682. All142 transitions remain covered,48
outside-field probes and strict1440/2536 geometry pass.441 other protected
files are byte-identical,80 functions AST-identical; only UI timing observation
changed in the progress module. Active no-bypass27499066 verified by publisher.
Core7966318213 succeeded16:47:13UTC; actual Core/wrapper/meta/version match
16:48:28UTC, controller7c34ff18617435dd enabled/recovery and compatible202 storage
accepted. First failed SHA was never published. Specific owner-run and initial
Linux focus causes remain unknown; no input repair is claimed. Evidence:
.ui-artifacts/objects-v26-release/ and the V2.6 release record.


COMPLETED, P1, OWNER-ACCEPTED PRESENTATION CHECKPOINT, Objects V2.4,21November2026.
Owner requested the full checkpoint after publication and moved to the next
Object Details discussion. This closes this presentation objective, not an
assertion of a manual owner replay of every authenticated scenario. Exact code,
tags, evidence and restoration: [full checkpoint](OBJECTS_V2_4_PRODUCTION_CHECKPOINT_2026_11_21.md).
Owner approved the final desktop sketch including both spacing corrections
and explicitly requested deployment under a new version. Move the
navigation rail to the top right with its center4px below the unchanged
Objects Estimation title axis. Place the existing technical chevron/metrics
directly below the rail; collapse still leaves only the fixed arrow. Reclaim
the former toolbar row so stages, table, summary and actions move upward
together, preserving their internal geometry and input/business mechanics.
Rename only stage2 to Set Prices. Stack Project Summary and Download Proposal
under Installation, each exactly half the Back to File Review button width;
Project Summary uses an Excel icon and Download Proposal keeps PDF. Retain
three bottom actions. Owner revision21November2026: lower the entire body below
the fixed title/menu/metrics by24px from the first V2.4 sketch to relieve the
crowded header. Sketch stage top margin is42px, resulting in a26px rise versus V2.3.
Latest owner correction: lower the menu/technical-metrics pair together by4px,
retaining their8px gap and keeping the title and entire body fixed. Menu top is
15px within the header, its center now4px below the title center by design.
The final displacement is approved. Prototype: objects-estimation-v24.html in
the thread visualization directory. Retain this public release number through
unpublished candidate fixes; publish only after exact-SHA local/remote gates.
V2.3 is the protected pre-change runtime and its shield/focus checks stay required.
Sketch verification: title box unchanged, menu center4px below title, all central
blocks move up exactly26px versus V2.3 with existing x/width retained, document controls
measure154.66px versus309.33px Back, equal stage lines and stable collapsed
arrow pass. Full desktop PNG2636x1404 and geometry are saved beside the sketch.
This is mockup verification only, not a production/interaction acceptance claim.

[verified] Published runtime `a8b08ba5afea684876f14277f9e2476c42f80410`, build
`objects-v2.4-b20261121142957-layout-estimation-v3.2-detection-v8.4.29`.
Production changes are CSS plus stage copy and the Excel icon markup. Existing
render/header slots and all input/business handlers are unchanged. Seven
protected source files are byte-identical and nine functions AST-identical to
V2.3, including controller/auth persistence, pricing rows and confirmation basis.
Metrics collapse reserves its width with visibility:hidden so its arrow does
not jump under the right-aligned menu; no new callback/observer/timer/request.
Focused42 checks and full clean exact-SHA local531/nine271.398s pass. Exact-SHA
GitHub531/nine262.055s pass,288s job including setup, run44914438240,
job136876907436, artifact14711790131.142 normal transitions/zero uncovered
frames,48 outside-field probes and original saved-price/confirmation/generation
failure/retry/PDF URL scenarios pass. Geometry retains all original x/width/
height and applies only the approved26px body lift, title/menu+4px and8px rail/
metrics gap, stacked half-width documents. No paid calls or new export feature.
Protected publisher reverified active no-bypass27499066. Core7964787563
succeeded14:38:40UTC. Actual Core/wrapper/meta/version endpoint match V2.4 at
14:39:55UTC, HTTP200; unchanged protection revision7c34ff18617435dd is enabled
and compatible/protocol1 is durable under the new build. This anonymous Login
probe is not owner authenticated acceptance. Evidence .ui-artifacts/objects-v24-release/.
The subsequent owner-requested full checkpoint accepts this final presentation;
V3.2 costing and V1.3.3 behavior remain protected. Runtime/records tags and a
manifest-covered private archive retain source, evidence and restore instructions.

DEPLOYED, P1, OWNER AUTHENTICATED ACCEPTANCE PENDING, Objects V2.3,21November2026.
Owner accepted the revised mockup and authorized presentation changes only,
with the sole interaction correction of input-only Delivery/Installation hit
areas. CSS-only selection scoping proved sufficient on both desktops, keeping
the input-handler and V2.2 navigation/protection sources unchanged. Reference: owner's
13:21:44 screenshot. Preserve the title, table/rows and exact Project Price/VAT/
Project Total positions. Stage labels: Review Objects / Confirm Set Prices /
Generate Proposal; retain only the review count below stage1. Equal connector
lengths and gaps, last stage aligned to the Estimating button's right edge.
Add a local up/down chevron before the inline metrics without moving their
original position. Owner correction21November2026: technical owner-only metrics,
no visible Dashboard label, collapsed state contains only the fixed arrow.
Menu-button, arrow and metrics vertical centers share one horizontal axis.
Project Summary/Download Proposal button centers share the totals-heading axis;
show a compact outlined icon-button version, leaving totals fixed.
Show proposed narrower Delivery/Installation fields (122px versus162px)
and input-only focus area; value/persistence mechanics remain protected.
Add Project Summary and Download Proposal
with PDF icon to the left of totals under Installation, without moving totals.
Both appear unavailable in the shown Estimating state. This is a control-design
request, not implicit approval to implement deferred3.16.5 procurement/XLS export.
Prototype: thread visualization objects-estimation-refinement.html; full desktop
capture and geometry kept beside it. No new accepted checkpoint.

[verified] Runtime `3a192b2995293fceda2553b3e2659cecadf70371`, build
`objects-v2.3-b20261121132650-layout-estimation-v3.2-detection-v8.4.29`.
Full clean exact-SHA local gate531/nine261.923s and CI531/nine267.279s pass
(run44910787826/job136865954053/artifact14709851515).142 normal transitions,
zero uncovered/mixed frames. Both desktops preserve protected geometry;48
outside-field probes remain unfocused, original editing/persistence/confirmation/
generation failure/retry pass. CSS-only old-selection negative control fails on
an actual outside click. Intrinsic VAT width uses frozen V2.2 typography on each
platform, with all fixed coordinates/dimensions still strict. Mac71.984375px
and Linux74.203125px explain the prior cross-platform witness failure.
Project Summary stays its existing disabled placeholder; Download Proposal
uses the existing generated PDF URL. No new export or price/business logic.
Workflow controller, auth persistence, handlers and V3.2 costing are retained.
Three unpublished candidates were blocked: f7b5a5af stale Set prices expectation,
bbf85211 stale Back to file review selector,7b42280a Mac text width on Linux.
Only test expectations/reference measurement were corrected; contract assertions
and remote barrier were retained. Existing publisher promoted only the successful
SHA after checking active no-bypass ruleset27499066. Core7964296591 succeeded
13:56:13UTC. Real Core/wrapper/meta/version endpoint match13:57:13UTC, HTTP200;
protection revision7c34ff18617435dd is enabled and compatible/protocol1 is durable
under the new build. This anonymous Login probe does not establish owner account
visual acceptance. Evidence: .ui-artifacts/objects-v23-release/. Paid calls0.

COMPLETED RESEARCH, P1, USER REQUEST, 2026-11-20. Investigate the Objects
Estimation page layout, workflow, labels, completion feedback, proposal
downloads and project revisions, starting from the owner's screenshot.
Read current implementation and historical 3.16.2/3.16.4 decisions, checked
the current GitHub Final Approval handler, researched seven primary design
sources and prepared a proposed scenario matrix plus an interactive concept.
Research completion is not design acceptance or real-user usability proof.
Local concept checks passed for review/price gating, immediate input-confirm,
versioned example PDFs, repeat download, revision deduplication, automatic
project allocations, 320px reflow and the alternative guided action.
Report: /Users/qb/Documents/ChatGPT/Costerly/outputs/
objects-estimation-ux-20261120/REPORT_RU.md. No new work number or runtime
version assigned; no application, production or model-call changes.

COMPLETED DEPLOYMENT HISTORY, P1, USER REQUEST,21November2026,
release name Objects V2. Visual acceptance was not granted; V2.1 follows below. Final desktop drawing accepted; this explicit deploy
approval supersedes the earlier static-only/no-deploy experiment. The rejected
first concept is not an implementation checkpoint. Keep the exact existing
Objects Estimation title. Native navigation moves below it; visible Total lap /
TC / R1 / R2 follow Sign out with24CSS px gap on that same row. The numbered
Review objects / Confirm prices / Generate proposal stages form the third row.
Only header and footer may change. Preserve all object rows, headings, input
sizes/axes, Delivery/Installation original Qty-axis (grid-column2/5,162px),
suggestions, and Subtotal/VAT/Total layout and costing. The earlier drawing's
shifted project-cost inputs was rejected and corrected before publication.
Bottom row retains its existing content width, with exactly three equal-width
buttons: Back to file review / Set prices / GENERATE PROPOSAL. Only the last
label is uppercase. Remove Parts Check from this page. No Example project /
Draft, Calculation dashboard, Next, Review all objects, Project summary or
Download PDF placeholders. Preserve the existing generated-PDF download path.
All objects must be approved before Set prices; this confirms the current saved
basis without changing prices. Generate uses the existing finalization/version
operation after confirmation; edits invalidate confirmation. No new revision
storage architecture is approved. Contract and scenario matrix:
notes/OBJECTS_V2_UI_CONTRACT_2026_11_21.md. Local full UI contract, exact-SHA CI,
active remote gate and matching live Core/wrapper builds are release criteria.
DEPLOYED4825750f through exact-SHA gate and active no-bypass ruleset27499066.
Local531 checks/eight suites160.508s; CI531/eight172.31s. Railway7962256799
succeeded10:46:55UTC. Actual Core/wrapper/meta/version.json match the stamped
Objects V2 build at10:47:22UTC, both HTTP200. Original table renderer, input JS,
estimation loader and finalization use case are byte-identical; original
pricing CSS unchanged. Protected body geometry and footer y match at1440 and
2536px. All attempted central write-tracking changes were discarded before
publication. Existing PDF/version persistence is retained. Owner authenticated
production acceptance remains pending; no accepted UI checkpoint yet.
No new work number/block assigned; this is the approved interface continuation
of historical3.16.2/3.16.4, not a new costing/model release.

ACTIVE OWNER ACCEPTANCE, DEPLOYED, P1, USER REQUEST, Objects V2.1,21November2026. Owner confirms V2
arrived but reports fading metrics/stages/buttons, insufficient stage contrast,
stages too close to navigation, excess gap before bottom actions and unwanted
Subtotal copy. Implement50CSS px above and below the stages, readable future
stages, stable header/footer opacity during existing refreshes, remove the
visible Subtotal word (including allocation suggestions/tooltips), and remove
the extra72px above footer actions so totals have balanced surrounding space.
LATEST OWNER CORRECTION: no input mechanics changes. The earlier wide input
activation request is CANCELLED for this iteration, not an approved input fix.
Preserve all input markup/handlers, requests/persistence, formulas, values,
row dimensions/horizontal axes, title and existing workflow gating. Only
approved vertical spacing and display copy may affect the central render.
No new callback/timer/observer/polling or work-number block. DEPLOYED eea8a576
through the existing protected publisher, active ruleset27499066/no bypass.
Local531/eight suites165.327s, exact-SHA CI531/eight163.382s. Slow-read test
measured opacity1 in all538 frames. Geometry50/50px and balanced totals/footer
passed at1440 and2536px. Input handlers, markup functions, screen callbacks,
estimation and finalization unchanged. Railway7962557286 success11:15:29UTC;
actual Core/wrapper/meta/version.json match V2.1 at11:16:28UTC, HTTP200.
V2 is the rollback source; owner authenticated visual acceptance pending, no
new accepted checkpoint. Evidence: .ui-artifacts/objects-v21-release/. Contract amendments:
notes/OBJECTS_V2_UI_CONTRACT_2026_11_21.md.

DEFERRED, P1, USER REQUEST, same research outcome: sequential versions of the
same Project for changed revisions, retained prior PDFs and repeat download.
Current same-estimate idempotence does not implement the revision loop. The
proposed affected-review-only invalidation policy is not owner accepted.

DEFERRED IN CURRENT UI, P1, USER REQUEST,3.16.5: combined Project Summary must
include ALL project materials AND work. Earlier proposed two visible disabled
controls to the left of totals (summary and PDF download) are explicitly omitted
from this deployment, including placeholders. Preserve existing vertical gap /
column requirements when the summary is implemented. Aggregation/export rules
remain pending agreement. Research evidence is in the report above.

## Estimate recovery

IMPLEMENTED IN V1.2.25, P1. Restore the material editor on Object Detail
after New Estimate and Last Estimate. The Lev1 browser replay covers
reopening the saved estimate, accepting one local test edit and returning
to Objects. Await owner verification on the live card.
See the [release record](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#labor-v1225-material-editor-recovery).

COMPLETED, P0, owner acceptance on Lev1, 2026-11-17. Last Estimate opens
File Review and Continue restores the saved estimate. The fresh Lev1 run
`run_e24d2c62585843acbfd871554fa4b1b2` kept one estimate and one Parts
Check after Continue in a second session. Offline replay also selected
the original Adda result over its partial duplicate. Protected tag
`estimation-labor-v1.2.24-2026-11-17`.
See the [production checkpoint](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#labor-v1224-production-checkpoint).

IMPLEMENTED IN V1.2.24, P1, USER REQUEST. Revalidate the session when a disconnected
tab resumes and show Login when authentication cannot be restored.
On the Adda browser restore, production recorded `AuthApiError` at
17:16:28 UTC and then rendered Login. The journal does not establish
what initiated the first rerun or what was visible before it. Verify
with an authenticated browser offline/close/resume sequence that an
invalid session reaches Login without a Last Estimate click and a valid
session resumes. Both cases passed in the local browser with controlled
auth outcomes. Authenticated production acceptance remains open.

## Object Details interface

PUBLISHED, OWNER PRODUCTION ACCEPTANCE PENDING, P1, USER-APPROVED, Object Details V2.5,
21November2026. Owner subsequently reports the disclosures work; this is partial
production feedback, not a complete manual replay. Owner supplied comments after
the full Objects V2.4 checkpoint. Preserve the Object title and native menu
positions. Compact the name/quantity/preview area, remove AI Confidence and
redundant bottom Subtotal/based-on/partial captions. Restore Excl. VAT above
its own amount. Materials/Labor/Overhead should start fully collapsed and use
one informative visual hierarchy with deeper evidence on demand. Avoid a
large pink tile when Overhead/groups are closed; preserve the brand palette.
The16:53:16 screenshot and SHA256 remain in the full checkpoint's next-screen.

APPROVED FOR IMPLEMENTATION AND PUBLICATION: three white name+amount headers;
same chevrons/amount axis, grey column headings, pink only the selected open
nested row, white detail rows. Labor operations/Elements and Overhead groups
reveal locally. Compact name+quantity row and static preview.
Owner accepted the revised sketch and then resolved preview size,21November2026.
Retain Labor terminology. The first120x88 preview proposal is withdrawn as too
small. Previous source used260x178px; the accepted desktop preview is240x164px (about8% smaller
per dimension), with the entire image contained and no extra padding.
Chrome confirms the new240x164px frame, unchanged title/menu positions and
the previously verified sketch interactions; no browser errors.
Owner accepted240x164px and explicitly authorized deployment, preserving all
working mechanics/transition protection and requiring the full gate/new number.
Owner correction,21November2026: material rows are flat, with no arrows or
extra disclosure level. Leave the first column heading empty in both Materials
and Labor, removing redundant Material and Work labels. Keep useful operation
and Overhead nesting. Use Self Cost (SC) on the same horizontal axis as the
three final amounts, with each VAT label above its own amount. Retain Labor
as the section term in the sketch; Labor/Labour is the spelling distinction,
while Work/Works does not specifically name the cost of labor.
Latest explicit owner correction: remove ALL incomplete-calculation captions,
warnings and badges, with no replacements. The proposed replacement status
badge and preview-enlargement interaction are withdrawn. Add no unrequested
UI/notifications/controls/scenarios. Dedicated notification design is deferred
until the owner finishes the entire user cycle and explicitly specifies it.
Pre-change source confirmed visible full-width partial captions interrupted
the four-column final grid, pushing Excl. VAT into its wide first column.
Prototype: object-details-compact.html in the thread visualization directory.
Revised sketch verified in Chrome:14 flat material rows without disclosure
arrows, empty Material/Work header cells, Self Cost (SC) centered on the final
amounts axis, Labor/Overhead nesting and keyboard interaction retained.
Header/menu geometry is unchanged; no browser errors or shell overflow at
desktop and1024/736/320px widths. This is sketch validation, not production
acceptance. Collapsed, Materials-open and Overhead-open desktop PNGs refreshed.
Initial/expanded/deep/keyboard/input-click sketch states were reviewed before
implementation approval. Retain existing save failure/retry,
quantity/reopen/navigation/auth/mobile regression matrix for any future patch.
Published3493a84a through the enforced publisher after full clean local
531/nine220.047s and exact-SHA CI531/nine288.816s (325s job), run44922310431.
Both matrices report142 transitions and zero uncovered/mixed frames; original
48 service-field probes pass.443 protected files are byte-identical and54
other functions AST-identical. Core deployment7965852182 succeeded16:09:22UTC;
actual Core/wrapper/meta/version match V2.5 at16:09:57UTC. Previous controller
7c34ff18617435dd is enabled with recovery, compatible/protocol1 storage accepted
(202 after upstream save). Independent DB readback was unavailable in this
checkout; no row content or owner-project change was used. Evidence and
remaining manual production-acceptance boundary are in the V2.5 release record.
Keep V2.4, V1.3.3 behavior and V3.2 costing protected. No new work number yet.

## Company Profile: Prices responsiveness

COMPLETED, OWNER ACCEPTED 23 November 2026, P1, separate Profile/Prices
outcome. Show closed material groups promptly and load/prep selected group first;
warm other groups without blocking interaction. Before9.48 asynchronous loading
already existed, but the view awaited four projections and constructed all open
category rows. Measure read/render/visible delay before choosing changes.
Extend existing bounded, scoped/revision-aware loading; do not stack new polling.
Preserve upload/edit/save/delete/review, drafts, focus/scroll, access and other
Profile tabs. Add large/delayed-catalog priority/reuse/error/stale-result browser
coverage plus full UI gate. Agent recommends this small responsiveness change
first, then Labor structural/route work. Owner approved Prices and the structural Labor step together. New numerical
coating/special-assembly/packing norms stay deferred. All four Labor stages and
Additional Assembly are explicitly always shown, with0 for new empty work. Detailed acceptance: [four-stage plan](ESTIMATION_LABOR_FOUR_STAGE_PLAN_2026_11_23.md).

[verified] Implemented and published23November2026, runtime862e28f0. Existing
projection pool retained; ready catalog no longer waits for source/review/jobs.
Native closed groups defer row construction, keep drafts and explicit open intent,
and render the selected group first. Local964 checks/ten browser suites420.358s;
exact-SHA GitHub45220109273 passed964/ten400.189s. Prices evidence on1280/390:
selected10 rows usable before unrelated reads finish,290 closed rows unbuilt,
one catalog read reused across close/reopen. All original nine suites retained.
Actual Core/wrapper/meta/version.json match9.48 at16:55:50UTC; protected main
ruleset27499066 active with no bypass. Owner reported normal production operation
and requested the full checkpoint.
Acceptance supersedes the prior pending state. [Release evidence](ESTIMATION_V9_48_PRICES_LABOR_STRUCTURE_2026_11_23.md).

<a id="estimation-labor-v1"></a>

## Estimation Labor: four production stages

PUBLISHED BASE, OWNER VISUAL REVISION ACTIVE, P1, USER REQUEST,25-26November2026,
existing work3.17.4.6. The full Labor2.16 checkpoint is preserved. Ada front-only
material replacement/coating scope is verified correct. Changing plywood fronts to MDF must retain
original plywood carcasses/internal parts and their lacquer, while only front
substrate and its dependent enamel/cost/hours change. Read the actual owner
Corner display cabinet and replay its saved plan, preview and committed facts;
do not change an already-correct branch merely from the small price delta.
Coating details must share the Materials table style, and Coating consumables
must have the same row height. Protect all earlier norms, overrides, geometry,
saved Save/retry/reopen and exact Labor/Overhead/SC behavior. Published
Labor2.17 contains only the owner-authorized shared Coating template,
not the withdrawn APPROVE IO/route trial. No new paid provider call is needed.
VERIFIED AND OWNER ACCEPTED25November: on the saved Corner display cabinet,
MDF replaces4.992204m² of fronts;48.868232m² of plywood body/internal parts
retain lacquer, both in preview and the approved saved result. SC19219.23
versus18739.28 before. Do not change this correct costing branch.
Coating table/row heights and min/m² copy are published in57a88923. Full local
and exact-SHA GitHub gates passed1054 checks/ten suites; remote protection and
actual Core/wrapper parity are verified. Owner visual acceptance remains pending.
Material switching latency and the APPROVE cause remain separate
diagnostics. [Scope and release](LABOR_V2_17_COATING_TABLE_2026_11_25.md).

OWNER REVISION26November: the owner ran Labor2.17 and reports Save worked.
This verifies that observed save, not acceptance of the Coating table layout.
Replace the Coating reference table with compact text detail using the already
working Trial Installation/Packing list treatment: finish, coated m², min/m²,
hourly rate. Explain that displayed Coating hours include the accepted small-
batch preparation; preserve financial formulas and all saved overrides.
At17.26m² lacquer the existing formula gives13.205333h, displayed13.2h;17.26
is area, not a conflicting hour total. An illustrative detail may read
`Wood lacquer ·17.26m² ·40min/m² ·₪100/h`, with the batch effect made clear
without another nested table or new work item. Never edit the saved audit just
to make area and hours look equal.
Shared leaf/disclosure rule: no empty disclosure, arrow or expanded gap for work
that has no actual detail, including File Preparation and Additional Assembly.
Keep terminal hours editable. Hide inapplicable Edge Banding when the project
has no edge-tape operation, as in the reported plywood item; retain applicable
edging for mixed/LDSP parts even when the user sets its hours to0, and preserve
a nonzero explicit saved override.
Keep the four top stages visible, real CNC breakdown expandable, Elements last,
and closed aggregate/open-detail rollups unchanged. Owner reconsidered the2h
CNC concern and did not request an arbitrary increase or new time norm.
These card revisions were published as Labor2.18 runtime8b1cc958. Full exact-SHA
GitHub1061/ten gate passed427.344s, all local suites passed, actual Core/wrapper
parity and strict/no-bypass main protection verified. Owner acceptance pending. [Release record](LABOR_V2_18_MANAGEMENT_PRODUCTION_TIME_2026_11_26.md).

PUBLISHED LABOR2.18, OWNER ACCEPTANCE PENDING, OWNER RESUMED26November2026, P1, USER REQUEST,25November2026. Add read-only
nonproduction staff costs from Profile Labor Cost to Profile Overhead expenses
and each object's Overhead, allocated by object labor hours / Production hours
(owner's example1200h). Management/Office staff include director, general manager,
accounting and office administration. Reuse full monthly employer cost, no
second payroll load and no editable duplicate salary value. The initial proposed
first category label Management & Administration was accepted26November.
Owner accepted the verified coating scope, reauthorized management plus visual/text
fixes and material switching measurements, then prioritized the APPROVE incident.
On26November owner explicitly resumed Management alongside the card revisions
and Project sketch. Reuse active Management/Office staff `total_monthly_cost`,
display the category first in Profile Overhead and each object's Overhead, and
allocate by the same object Labor hours / Production capacity. It must not be
an editable duplicate of payroll or receive employer load a second time.
Owner explicitly approved Management & Administration and implementation in2.18.
Published runtime8b1cc958 is read-only in Profile and uses the same exact-hour
Overhead allocator. Derived employee updates/readonly/VAT and once-only allocation
passed. No duplicate salary editor or second employer load. Actual owner company
monthly employer total46250ILS verified; owner production acceptance pending.

COMPLETED PRESERVATION, P1, OWNER REQUEST,25November2026. Exact Labor2.16 runtime
8e7a26b3 preserved with full source, separate records, immutable tags, Git bundle,
existing successful1053/ten gates, live build proof, two owner screenshots,
independent byte-identical restore and four frozen material controls. Source
847 files/4,858,173 bytes under unchanged5MiB helper limit. This preserves the
verified base and explicitly records newly reported coating scope/layout issues,
not acceptance of those unresolved scenarios. See
[Full checkpoint](LABOR_V2_16_PRODUCTION_CHECKPOINT_2026_11_25.md).

PUBLISHED LABOR2.16, OWNER PRODUCTION ACCEPTANCE PENDING,
P1, USER REQUEST, 25 November 2026. Focus only Part Coating. Owner fixed LKM
₪22/m² veneer matte and ₪16/m² MDF matte, gloss ×2, veneer patina ×2, profiled facade
+10%; coated area is both faces plus edges, consumables separate ₪10/m².
Replace the corresponding old Paint consumables percent in the future coating
branch, never charge both. Research separates handling/sanding/application,
drying, changeover and crew wages from a contractor's service price. Proposed
full-batch/residual formula preserves the owner's 45=30+15 and 70=30+30+10
examples. F=4 man-hours is an unmeasured illustration, not approved calibration;
actual batch/reset event needs confirmation. Owner subsequently requested the
next release with coating materials/consumables and Labor hours, recalculated
when effective front panels change (e.g. kitchen MDF), with a temporary fixed
₪100 per person-hour before future company-personnel integration. Prior 80/55
wage proposals are superseded. Owner confirmed 30 m² = 16 man-hours INCLUDING
preparation and every stage; do not charge preparation on top of those 16.
Latest steering expanded the research to lacquer/oil and separate surface
scenarios: veneer/plywood together, raw MDF separately, gloss as a finish variant.
International review found explicit units in CYPE (two painter/helper roles),
Spanish BPC12 oil treatment, French BTS2019 enterprise unit-time examples and a
German master's published workshop estimates. Manufacturer oil systems differ
(e.g. one-coat Rubio vs two-coat Osmo), so do not copy lacquer hours/material
rates to oil. Forums in English/German/French supplement process evidence, not
an averaged production norm. Sources and matching limits are in section7 of
the existing report. Oil material price and chosen system remain pending.
Owner then explained the30m²/16h reference was a fast crew and suggested lower
planning throughput. Proposal40 person-min/m² (24m²/16h as a proportional
comparison,30m²=20h),25% more labor, is not yet an approved numeric rule or a
new physical batch size. Keep small-batch fixed time explicit and unapproved;
the earlier F=4 question does not approve its application to a revised anchor.
Owner then approved the concrete front/coating matrix: LDSP none, veneer MDF
and plywood lacquer or oil, raw MDF enamel/lacquer only. Use ONE existing Front
panels selector, no second finish control. Current four options become six by
adding veneer-MDF oil and plywood oil, with finish labels on the existing wood
and MDF options. Preserve backward compatibility of the four stored choices,
physical geometry and board costs; only dependent coating demand/cost/hours
change. New gloss controls or extra choices beyond these six are not approved.
Use company-scoped Machinery for in-house routing, existing physical Parts and
saved material change dependencies; preserve unrelated hours/overrides, payroll
load once, Overhead/SC, explicit Save/retry/reopen and no new paid Parts calls.
Published Labor2.16 runtime8e7a26b3, same work3.17.4.6, preserving2.15bae0e899
and the full2.14 checkpoint. Owner production acceptance follows a fresh run.
All sources, cases, sensitivity and scope boundaries:
[Coating rates and batch research](LABOR_COATING_RATES_AND_BATCH_RESEARCH_2026_11_25.md).
The historical pending calibration above is superseded by the owner's explicit
25November approval: lacquer40, MDF enamel45, oil35 person-min/m². Spray batch
30m² includes4 person-hours setup inside its full norm; residual includes setup
again. Oil is strictly proportional, with no small-batch surcharge. Owner fixed
oil LKM at₪22/m², replacing the pending Osmo price decision; separate coating
consumables remain₪10/m². This is an approved estimating allowance, not a measured
market norm. Labor2.16 implementation retains the existing work number and
publication gate. Combined gloss/patina/profile effects still need a decision;
individual evidenced modifiers are supported without another selector.
[Current release and scenario evidence](LABOR_V2_16_PART_COATING_2026_11_25.md).
No average comparable B2B price established. Existing
reference 3.17.4.6 retained, no new work block. Exact runtime passed1053 Python
checks and ten browser suites locally444.928s and GitHub403.929s. Main rule
27499066 independently verified active/no bypass. Core/executable wrapper/meta/
version.json match2.16 at16:15:17UTC25November2026. No paid call or live estimate
mutation was needed for verification. Individual coating effects are supported;
combined effects and future company-personnel rate integration remain deferred.

COMPLETED SOURCE ANALYSIS, P1, USER REQUEST, 25 November 2026. Extract the owner's
and partner's discussion of solid-wood estimating and coatings from the two
provided Hanina Ben Tradyon Street M4A recordings. Preserve source timestamps,
numeric bases/units, decisions versus options and unresolved questions for the
future calculation blocks. This authorizes discussion analysis, not activation
of new calculation rules, UI changes or a runtime release. Extend this existing
Labor workstream, reference 3.17.4.6; do not invent a new release/block number.
Both recordings are fully transcribed locally, with 18 independent short
rechecks of 6 difficult groups. Decisions, units, late corrections, estimates
and unresolved bases are separated in
[Source-grounded discussion notes](LABOR_SOLID_WOOD_COATING_AUDIO_2026_11_25.md).
Future implementation remains pending an agreed calculation table; no runtime,
pricing, business-data or paid API change. Raw audio/transcripts stay local.

STEPS 1/2 COMPLETED AND OWNER ACCEPTED, P1, 23 November 2026. Preparation and
Packing was subsequently implemented in Labor 2.10; its remaining Ada envelope
gap is recorded below. Coating definition/research resumed 25 November with the
owner-approved material rules above; labor calibration/implementation remain
pending. Additional Assembly remains DEFERRED pending agreed boundaries/rates. Organize Labor into four
stages: Part Production, Part Coating, Assembly (Block Assembly + Additional
Assembly), and Preparation/Packing (trial fit/check/disassembly/packing). Reuse
existing Sheet Processing/Block Assembly and shared totals. Apply company
Machinery to production routes; the owner's CNC case excludes the competing
manual/panel-saw route for eligible production, not the physical block assembly.
Add MDF/veneer coatings first, then source-driven LED/profile/wiring/glass/mirror
assembly and packing by transport-unit S/M/L/XL norms. Agree numeric rates,
finish/sides, trial-fit boundaries, pack units/size cutoffs and legacy manual-hour
scope before activating them. Preserve9.47 UI, saved Parts/Plan/overrides,
front-material Labor preservation, quantity basis and one payroll/VAT. Source
coverage must account for required work or included supplier scope, with no new
unrequested notices. This owner request broadens the earlier coating-only next
step. Existing reference3.17.4.6 retained, new block/version numbers unassigned.
Plan and before/after/protected behavior:
[Four-stage Labor plan](ESTIMATION_LABOR_FOUR_STAGE_PLAN_2026_11_23.md).
Implementation published as Estimation9.48 runtime862e28f0, base9.47. Empty new stages show0
as explicitly approved; existing norms/hour keys/full SC are preserved. Full
UI gate passed964 checks/ten suites locally and at exact-SHA GitHub45220109273.
Actual Core/wrapper/meta/version.json match9.48. Existing in-house CNC route now
skips constructing the unused panel-saw alternative; physical assembly remains.
No Parts/material/provider/norm change or paid call. Owner accepted steps 1/2
and requested the full checkpoint. Numeric coating/additional assembly/
preparation/packing work stays
deferred until its boundaries and rates are agreed. Authoritative queue remains here.

[verified] Full accepted checkpoint: runtime 862e28f0, separate source/records tags,
829-file source ZIP, independent byte-identical restoration and four network-blocked
material controls. Exact-runtime 964/ten local and GitHub gates reused. See
[checkpoint](ESTIMATION_V9_48_PRODUCTION_CHECKPOINT_2026_11_23.md).

PENDING, P2, OWNER NAMING CORRECTION, 23 November 2026. The owner intended Labor
2.x for this work, suggested 2.8 approximately and deferred resolving the number.
Before the next authorized Labor runtime release, reconcile the minor against
GitHub/project records. Historical Labor 2.8 and 2.9 tags already exist; do not
reuse them, rename deployed 9.48 or assign a new hierarchical block by inference.
This records a future naming decision, not authorization to start numerical work.

### Preparation and Packing: checking interfaces and size-based packing

ACTIVE, PUBLISHED LABOR2.10, OWNER PRODUCTION ACCEPTANCE PENDING, P1, existing Labor work reference
3.17.4.6 retained. Owner selected this stage ahead of Coating. Outcome: calculate
trial mating, checking and subsequent separation per physical block interface,
and packing labor per S/M/L/XL block or transport unit. Establish categories from
dimensions first; owner will assign minutes afterward. No new numeric norm is
approved yet. Reuse existing Labor/payroll/Overhead and saved source ownership.

User requirements: count actual checking connections, preserve all four Labor
stages and the accepted 9.48 checkpoint, automatically apply agreed minutes to
existing physical quantities. Existing Block Assembly adjustment work and
Materials' Packaging percentage retain their meanings. Packing labor is separate
from the packaging-material allowance. No Detection or paid-call change requested.

[verified] Current Block Assembly consumes per-block Parts roles and does not
consume a physical inter-block interface list. Frozen Parts reports for Lev1,
both Lev2 controls and Ada contain 30 block records, 19 with all three positive
envelope dimensions and 11 missing at least one axis. They have no explicit
block_connections/interfaces/assembly_graph field. Upstream Inventory retains
attached_block_ids for some shared elements; those attachments alone do not
establish every direct physical block-to-block checking interface. This is a
bounded data finding, not a claim that the drawing lacks joining evidence.
Read-only audit: outputs/labor-preparation-packing-20261123/source-audit.json.

Size boundaries OWNER APPROVED, 23 November 2026: sorted dimensions (mm),
S <=600/600/400, M <=1200/800/600, L <=2000/1200/800, XL beyond L.
Smallest fitting class, all three limits inclusive; rotation does not change class.
These are the owner's accepted estimation policy, not industry standards.
OWNER APPROVED TIME NORMS, 23 November 2026: packing S=10, M=15, L=20, XL=25
planned man-minutes, and 30 planned man-minutes per complete mating/checking/
separation cycle. XL's25 is total labor effort, consistent with the question's
explicit man-minute basis (two workers take12.5 elapsed minutes). No repeated
crew, pace or working-share multiplier. Implementation is published as Labor2.10 from accepted
runtime862e28f0. Reuse existing native shared-boundary/structural attachment
evidence, keep all repeated source refs, and add the resulting audit to Parts
without changing existing recognition, Parts or Materials. Old saved reports
without interface evidence stay unknown for checking, not zero connections.
Missing axes require explicit recovery/derived assumptions, never silent zero or S.
Existing saved side dimensions may derive depth with front thickness; an already
known side beyond2000mm proves XL even if another axis is unresolved. Loose
object-level parts remain identified bundles. New calculated child rows are
read-only and feed one existing Labor/payroll/Overhead/Self Cost path. Preserve
all earlier manual hour keys and material-change preservation. Labor2.10 is
selected as the next free minor under the owner's explicit Labor2.x preference;
occupied2.8/2.9 tags remain untouched. The owner explicitly confirmed Labor2.10. No new product/work-number block is
introduced.
Detailed rules and acceptance: existing four-stage plan, latest section below.

PENDING DIAGNOSTIC FOLLOW-UP, P2,25November2026, same Preparation/Packing
objective3.17.4.6. Fresh owner Ada on Labor2.15 restores all priced Materials but
cabinet packing remains partial for B02, B07 and closure-A05 because envelopes
are unresolved. Inspect source evidence and existing envelope derivation before
proposing recovery; no new norm, fallback size or repair is approved. Evidence:
outputs/ada-labor-v2.15-owner-run-20261125/comparison-summary.json and source
Parts/full-cost rows. This gap is separate from the recovered OCR stock role.

COMPLETED, P1, USER REQUEST, Full Labor2.14 preservation checkpoint24November2026.
[verified] Full Labor2.14 preservation checkpoint requested24November2026,
existing work3.17.4.6. Runtimefc3e5827 is independent of checkpoint records.
Preserved840 exact source files, helper-validated4,802,790-byte ZIP (SHA256
29512b6a204a22013f0e6342f8dccdd2ac393ab1fefd919cf290539cd5f8669c),
self-contained Git bundle, separate source/records tags, source inventory and
full SHA256 manifest. Fresh empty-path restore matched every source byte.
Four frozen material controls passed with network blocked, including Adda24/133
parts, without OCR/model calls. Reused successful exact-runtime1018/ten full
local and GitHub evidence, preserved2.12/2.13/2.14 records/probes/screenshots,
publication and served-build receipts. Main/runtime unchanged; no redeploy,
new paid run, credentials, installed dependencies or live database snapshot.
The owner's12.02 original screenshot is unavailable at its declared path;
verified post-change UI screenshots and the approved offline sketch are retained.
Preservation is separate from a newly observed authenticated owner calculation.
Previous2.11/9.48 and all older checkpoints remain immutable.
[Checkpoint, evidence and restore](LABOR_V2_14_PRODUCTION_CHECKPOINT_2026_11_24.md).

PUBLISHED, OWNER PRODUCTION ACCEPTANCE PENDING, P1, USER APPROVED, Labor2.14,24November2026, existing work3.17.4.6.
Owner says2.13 presentation looks okay and requests the next consistent rollup
iteration. Put CNC above Elements; reference Elements stays last in Sheet
Processing on every route/pending state and below work where reference content
exists. Preserve work-first/reference-last as additional work is added later.
CNC becomes a read-only UI aggregate of its three existing operations. Closed
CNC/Sheet Processing/stages show their own sums; open aggregates hide their own
metrics and expose child sums/terminal editors. No new charge/override key.
Shared nested title/triangle/indent style comes from existing Overhead. Preserve
42px rows, numeric axes, native keyboard toggles and no double count. Owner
confirmed Trial Installation (label only, stored trial-fit key and minutes stay)
and All Projects for the list button; current summary stays Project and routes
and the list page identity stay projects. Closed Overhead groups show summed
Monthly Cost, one current Allocation and Cost. Project Reserves monthly is —,
Allocation Formula, never add reserve percentages as monthly currency. Opening
hides group metrics; leaf values stay. Live hour edits update group allocation
and Cost through the current preview/Save pipeline, without extra requests.
Preserve manual unknown/zero/quantity, legacy source math, saved overrides,
Overhead/SC, Save/error/retry/reopen, all auth/navigation and approved offline
artwork/recovery. No paid model call or Detection/Parts/Materials algorithm
change. Base runtimec5364813/records803bb662; full2.11 checkpoint immutable.
Implementation and full verification complete;2.14 published through the protected gate.

[verified] Labor2.14 published24November2026, existing work3.17.4.6,
runtime `fc3e5827`. CNC precedes reference Elements and has its own read-only
closed rollup of Operator/File Preparation/Edge Banding. All nested work sums
are shown closed and hidden when expanded; terminal editors remain. No new
charge/key/source norm. Shared Overhead triangle/mono style and explicit nested
indentation measure13 work rows at42px on1280/390. Elements remains last on all
Sheet Processing routes. Closed Overhead groups show Monthly Cost sum/current
Allocation/Cost; expanded ones hide all summary metrics. Reserves show — and
Formula, not percentages as monthly money. Live edits/save/reopen keep group
allocations and costs current, preserving original amounts and once-only hours.
Owner-confirmed Trial Installation and All Projects change labels only. Current
summary remains Project; stored trial-fit/projects identities stay. Previous
2.13 offline/auth/recovery and all persistence behavior remain protected.
Full local 1018/ten in409.363s and exact-SHA GitHub 1018/ten
in385.316s passed. Main rule27499066 active/no bypass; actual served
Core/executable wrapper/meta/version agree. Owner production acceptance pending.
Full2.11 checkpoint unchanged; rollback baseline2.13c5364813. No paid calls.
[Release/evidence](LABOR_V2_14_NESTED_ROLLUPS_2026_11_24.md).

PUBLISHED, OWNER PRODUCTION ACCEPTANCE PENDING, P1, USER APPROVED, Labor2.13,24November2026, existing work3.17.4.6.
Match CNC, Elements and block disclosures to compact Labor work rows. Keep
Part Production > Sheet Processing > CNC > separate Operator/File Preparation/
Edge Banding. Elements remains the parts/block list. Rename summary to Project,
including Continue/Back copy; keep route IDs and separate Projects navigation.
Align Project logo artwork to body axis by removing its SVG artboard whitespace.
Owner approved the offline sketch: purple mark immediately before "Something
went wrong.", second line "Are you connected to the internet?", no wordmark.
Use the existing wrapper cover and offline/online events. No polling, model call,
logout/storage clearing or new reconnect path. Native Chrome failure content
itself is not editable; this view covers the existing iframe during browser
reported offline state. Server-only disconnect while browser stays online is
outside this presentation scope and retains Streamlit's native handling.
Implementation and full verification complete; published. Labor2.13 is
next free tag after remote check, within existing Labor2.x/work3.17.4.6.
Protected: shared hours/Overhead/SC, leaf-only editors, Save/error/retry/reopen,
commercial quantity invariance, current auth/session and active-work recovery.
Rollback baseline: published2.12 runtime46e01b5d; full2.11 checkpoint immutable.

[verified] Labor2.13 published24November2026, existing work3.17.4.6,
runtime `c5364813`. CNC, Elements and block disclosures share compact42px
rows, fonts, chevrons and expanded backgrounds. Keep Operator/File Preparation/
Edge Banding separate and terminal work editable. Project replaces Objects
Estimation in the summary and Continue/Back copy; internal route identities and
separate Projects navigation remain. Project logo artwork aligns with body.
The owner-approved offline artwork shows the purple mark before Something went
wrong., with Are you connected to the internet? below, without a wordmark.
Existing wrapper cover/offline/online events provide it, with no polling,
auth mutation, iframe unload on loss or separate reconnect path. Processing
survives offline/online without reload; idle reconnect retains existing behavior.
Server-only disconnect while browser stays online retains native Streamlit UI.
Full local 1015/ten in 431.247s and exact-SHA GitHub 1015/ten
in 417.065s passed. Main rule27499066 active/no bypass, actual served
Core/executable wrapper/meta/version agree. Owner accepted sketch; production
acceptance pending. Full2.11 checkpoint remains immutable;2.12 runtime46e01b5d
is the rollback baseline. [Release/evidence](LABOR_V2_13_PROJECT_CNC_OFFLINE_2026_11_24.md).

PUBLISHED, OWNER PRODUCTION ACCEPTANCE PENDING, P1, USER REQUEST, Labor2.12,24November2026, existing work3.17.4.6.
After complete2.11 preservation: editable hours throughout Labor, including
coating/additional assembly/checking/packing and CNC operator/file preparation/
edge banding. Owner confirmed only terminal work rows are editable; parents
and department/root totals remain computed. Existing saved aggregate Sheet
Processing overrides remain the total basis for the new CNC operational split,
with explicit new leaf edits overriding their own share.
Unknown terminal hours remain unknown until explicit manual input, including0;
Save can complete their Overhead through the existing receipt. Taxes & Social
header includes +25%. Align equal row heights and remove extra
nested row gaps. For a company's explicit CNC route, retain Elements and CNC
time breakdown, remove in-house/subcontractor comparison/material duplication
and Subcontractor rates. Keep Materials in Materials, labor in Labor. Other
machinery routes retain their existing calculation and useful views. Overhead
uses one top column header with Monthly Cost/Allocation/Cost, no repeats per
group, with one aligned grid. Preserve2.11 hide/restore, saved edits, live draft,
Save/retry/reopen, Front panels preservation, Overhead/SC/Objects and all earlier
contracts. No paid calls needed. Scope/release2.12 explicitly authorized by owner.

[verified] Labor 2.12 published 24 November 2026, work 3.17.4.6,
runtime `46e01b5d`. Only terminal paid work is editable, including explicit
unknown-hour overrides; departments and root totals remain computed. CNC now
shows Elements and Operator/File Preparation/Edge Banding in its time breakdown,
without duplicate material/in-house/subcontractor/rate panels. Taxes & Social
states +25%. All 12 work summaries are 42px at desktop/mobile; nested boundaries
have no extra padding gaps. Overhead has one shared header and aligned Cost axis.
Same-source hours feed Labor/Overhead/Self Cost/Objects once; all new edits survive
Save/retry/reopen. Real partial receipts retain section columns. Unknown fields
never become zero unless explicitly entered; first Save can complete Overhead
without replacing healthy groups or any hour input. Full local 1015/ten in
405.642s and exact-SHA GitHub 1015/ten in 375.79s passed.
Main rule27499066 active/no bypass; actual Core/wrapper/meta/version match.
Owner production acceptance pending. Full2.11 checkpoint63db313d/records099f9180
remains immutable. [Release and evidence](LABOR_V2_12_WORK_EDITING_CNC_2026_11_24.md).

COMPLETED, P1, OWNER REQUEST, Full Labor2.11 preservation checkpoint24November2026.
[verified] Full Labor 2.11 preservation checkpoint requested 24 November 2026,
work 3.17.4.6. Runtime63db313d is pinned independently of records. Preserved835
exact source files (4,771,308-byte helper-validated ZIP), full999/ten local and
exact-SHA GitHub evidence, publication/served-build receipts, screenshot witness,
Git bundle, SHA256 manifest and frozen Parts/material controls. Fresh restore
matched all source bytes; four material controls passed with network blocked.
No redeploy, fresh calculation, paid call or live database snapshot. The owner
requests preservation before2.12, while reporting unequal Labor row heights;
this is a known limitation, not a claim of perfect UI acceptance. Earlier9.48
and all older immutable checkpoints remain.
[Checkpoint and restore](LABOR_V2_11_PRODUCTION_CHECKPOINT_2026_11_24.md).

PUBLISHED, OWNER PRODUCTION ACCEPTANCE PENDING, P1, USER REQUEST, Labor2.11,23November2026, existing work3.17.4.6.
Hide all four own-summary metrics of expanded aggregate Labor stages (Part
Production, Assembly, Preparation and Packing), restore them when collapsed.
Keep leaf editors and their values accessible. Show total hours beside money in
the compact Labor root, using the same exact source total as Overhead. Correct
nested horizontal axes and actual text vertical centers at desktop/narrow widths.
Owner withdrew the arithmetic mismatch report after counting Preparation twice:
6.9 +14.9 +6.5 =28.3h; children2.5 +4.0 are already in6.5. A boundary display
check found half-even Overhead vs half-up Labor at100.25h; unify only rounding
of displayed hours, retain exact allocation. Preserve allocation,
payroll, persistence, all four stages and published2.10 behavior. No paid calls.
Labor2.11 was free locally/remotely before assignment; base main20e34aa1.
Acceptance: hide/restore disclosure without rerun, root hours/current Overhead
basis stay equal during edits and after Save/reopen, real DOM axes/text centers,
complete mandatory UI gate and verified Core/wrapper publication. Owner final
production acceptance remains required. Accepted9.48 checkpoint stays immutable.

[verified] Labor2.11 published23November2026, existing work3.17.4.6,
runtime63db313d. Expanded Part Production, Assembly and Preparation and Packing
hide own hours/pay/taxes/total and restore them on native collapse. Root Labor
shows shared total hours, including collapsed. Nested numeric axes and text
centers are aligned without shrinking their grids. Exact source hours stay equal
to Overhead during edits and after Save/reopen. The screenshot28.3h is correct;
shared half-up display rounding, no allocation/payroll change, paid call or Detection/Parts/Materials algorithm change.
Full local999/ten473.687s and exact-SHA GitHub999/ten
346.847s passed. Protected main rule27499066 active/no bypass. Actual Core,
wrapper executable/meta and version.json match; receipt recorded at2026-11-23T21:50:55.013839+00:00.
Owner production acceptance pending; accepted9.48 checkpoint stays immutable.
[Release and evidence](LABOR_V2_11_DISCLOSURE_HOURS_2026_11_23.md).

[verified] Labor 2.10 published 23 November 2026, work 3.17.4.6, runtime 20e34aa1.
Preparation and Packing now includes trial mating/checking/separation at30 planned
man-minutes per sourced interface and S/M/L/XL packing at10/15/20/25. Owner approved
both sizes and rates and explicitly confirmed the Labor2.10 release name.
Known work enters Labor/payroll/Overhead/Self Cost once; old manual keys, material
replacement preservation and commercial-copy rules stay. New Parts runs retain
native/structural interface evidence without extra model requests. Legacy reports
without a graph keep checking unknown; unresolved packing units remain listed.
Offline Ada replays leave Parts and full Material Plan identical, with no network
or paid call. Full local991/ten436.242s followed by994 full-unit checks; exact-SHA
GitHub994/ten362.833s passed. Protected main rule27499066 active/no bypass.
Core/wrapper/meta/version.json all match Labor2.10 at2026-11-23T19:08:50.531617+00:00.
Owner production acceptance pending. Accepted9.48 full checkpoint is preserved;
this publication is not a new accepted checkpoint. [Release and evidence](LABOR_V2_10_PREPARATION_PACKING_2026_11_23.md).






PUBLISHED, OWNER ACCEPTANCE PENDING, P1, USER REQUEST, V2.4, 2026-11-18. Rebuild locally from V2.2.2 and reapply
V2.2.3 paid-hour editing/persistence, money formatting, column layout, warning
removal and Calculation shell-read/refresh fixes in separate bounded groups.
The owner subsequently authorized deployment. Preserve Detection/OCR/Naming/Identity/File Review from
V2.2.2, with an explicit tree comparison and the existing UI regression contract.
The Lev1 six-object result is an unresolved incident, not an accepted outcome.
Its old/new audit comparison records six discovered Views in both runs, fifteen
same-object pair decisions in both, but one versus six final Registry objects.
No Detection fix is included or claimed in this UI rebuild.
The full local gate passed: 368 Python checks and five browser suites, 147.462s.
262 protected files match V2.2.2 byte-for-byte; the nine transferred runtime
modules match V2.2.3. Branch `codex/object-card-v2.4`. Runtime `4fa14047`, exact
source tree of local `07dbdacf`, passed GitHub UI gate and the protected publisher.
Core and Pages match the V2.4 marker; runtime tag is present. Authenticated owner
acceptance remains pending, and the Lev1 Detection incident is still open.

IMPLEMENTED AND PUBLISHED, OWNER ACCEPTANCE PENDING, P1, USER REQUEST, V2.2.3, 2026-11-18. Round displayed Labor money to whole
shekels with grouped thousands; editable one-decimal Hours with immediate preview,
explicit Save and persisted reopen. Keep Hours/Total anchored to Materials and
space the intermediate columns evenly; wrap Labor pay and Taxes & social. Remove
generic incomplete-work captions. Preserve colors, physical norms and SC scope.
Also fix the new-Calculation shell-read race and verify a single pricing table
through active/full reruns and completion. Production run `run_6a79a6dc2cac4a4a9b4383435272b65b`:
ownership read at 10:51:15.854114 UTC preceded shell creation at 10:51:16.437917
by 0.583803 seconds. New browser scenario passes with one table through active and
terminal reruns; the original duplicate-screen cause remains likely, not replayed
on the old runtime. 368 full-contract checks and five browser suites passed.
Runtime `420bdf19` passed exact-SHA GitHub UI gate and the protected publisher.
Core and Pages match the V2.2.3 marker; runtime tag is present.
Authenticated fresh-cycle and manual-hour acceptance remains open.
See the existing Object Detail scenario contract for acceptance.

IMPLEMENTED AND PUBLISHED, P1, USER CORRECTION, V2.2.2, 2026-11-18. Correct Object Detail's
unaccepted V2.2.1 appearance. Preserve the original palette/header background;
render Sheet Processing and Assembly as compact ordinary rows, not grey cards.
Share Materials column geometry: Hours under Required material, Labor pay
under Purchase unit, and identical Total alignment. Keep work detail nested
and optional; remove the standalone rate/payroll sentence. Use Total as the
Labor header label without losing unresolved-work disclosure. All existing
amounts, rates, quantities, SC, persistence and navigation remain unchanged.
Runtime `4e69e5d7` passed exact-SHA CI and the protected publisher. Core and
Pages serve matching V2.2.2 markers. Verification: 44 focused checks, 365
full-contract Python checks and all browser suites; frozen Lev1 desktop/mobile
has 0px alignment error, 42px work rows and unchanged Total ILS485.60.
Owner-authenticated visual acceptance remains pending. See the amended
[UI contract](OBJECT_DETAIL_V2_2_1_UI_CONTRACT_2026_11_18.md).

IMPLEMENTED AND PUBLISHED, P1, USER REQUEST, V2.2.1, 2026-11-18. Restructure Object Detail visually
around collapsible Materials and Labor sections. Materials belongs in the
existing grey column-header band, with its subtotal visible when collapsed
and no repeated title when expanded. The owner corrected the hierarchy:
Labor contains Sheet Processing (including Elements), followed by Assembly
(including its block/operation breakdown). Collapsed bands retain name and
Total. Owner-approved test labor policy: paid hours at ILS 50/h, separate Pay,
Taxes & social at 25%, and Total, with the load applied once. Materials and
supplier bundles stay outside the Labor sum; current SC is unchanged. Coating and packing
labor are future work, not newly calculated or zero-priced rows. Preserve
physical calculation, persistence and navigation behavior. The owner approved
implementation and publication as V2.2.1, superseding the initial V2 sketch
number. Runtime `28c55883` passed exact-SHA CI and the protected publisher.
Core and Pages serve matching V2.2.1 markers; Login was observed. Local checks:
43 focused tests, 364 full-contract Python checks and all browser suites.
The owner rejected V2.2.1's appearance; its layout is superseded by V2.2.2,
with the verified calculations retained. Existing module
compatibility versions are independent. See the
[scenario contract](OBJECT_DETAIL_V2_2_1_UI_CONTRACT_2026_11_18.md).

COMPLETED, documentation handoff, 2026-11-18. The owner requested a detailed
current-point continuation record for Labor, including how the architecture
and protected UI were reached, solved incidents, actual integration boundaries,
norms, source controls, remaining work and a reusable next-chat prompt.
The authoritative [handoff](ESTIMATION_LABOR_NEXT_CHAT_HANDOFF_2026_11_14.md)
was rewritten through V1.3.4; its workspace export is identical. It supersedes
the old instruction to begin the already-built Labor blocks from scratch.
No new Labor implementation, runtime deployment or paid recognition is part
of this handoff. The next specific Labor objective still requires selection.
New deployment titles use `V<version>: description`, recorded in WORK_RULES.

COMPLETED, owner acceptance and protected checkpoint, 2026-11-17.
Labor V1.2.15 (`36b3aa7`) is pinned by `estimation-labor-v1.2.15-2026-11-17`.
Labor V1.2.16 (`6930392`) aligns the five CNC cost rows. Both routes keep
their previous totals on the four saved control cards. See the
[checkpoint and replay](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#labor-v1215-production-checkpoint) and the
[1.2.16 release record](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#labor-v1216-cnc-comparison-order).

IMPLEMENTED and checkpointed in V1.2.21, P1, USER REQUEST. Price made-to-size mirrors as
finished pieces. A matching supplier price takes priority. The owner-approved
allowance for ordinary 4 mm mirrors is ₪325/m² excluding VAT and includes
straight cutting and flat perimeter polish. Keep nonstandard parts in a
separate quote-required line. Saved Adda reproduces three pieces at ₪1,001.09
net with one charge per piece. Cloudflare Pages and Railway verified on
the tagged runtime. Fresh estimate acceptance is pending.
See the [checkpoint and replay](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#labor-v1221-production-checkpoint).

IMPLEMENTED IN V1.2.23, P1, USER REQUEST. Block Assembly reads the saved Parts
Check already loaded by Sheet Processing and preserves Block ownership.
Object Detail shows total planned hours and base labor cost. Elements shows
the minutes and costs per block and the operations behind each count. The calculator reproduced every
operation count in the accepted Lev2 and both Adda controls in the workspace
`outputs/block_assembly_lev2_adda_2026_11_17.json`. The accepted rate is
₪50/h before payroll costs. Production acceptance and final cost aggregation
remain open. [Control totals and recovery record](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#labor-v1223-block-assembly).

PENDING, P1, USER REQUEST. Make the Sheet Processing of mirror backing
panels visible by block. The saved Adda replay already allocates the
plywood and includes both panels on CNC and panel-saw routes. Display
B05 fits as one 1480 × 950 mm piece in 16 mm stock. Vanity B02 is 2850 ×
1000 mm in 18 mm stock and the current 2440 × 1220 mm sheet produces two
1425 × 1000 mm blanks. A shared layout supplies the object cost once.
Proposed rules: use confirmed holes for drilling instead of the generic
thickness allowance on these panels; show split status for both routes;
prefer a compatible full-length sheet and flag the seam for review if
none is available. Joining and mounting need separate approved scope.

PENDING, P1, FOLLOW-UP. Carry explicit mirror and glass thickness from
the drawing into the correct Parts Check rows before pricing. Verify
that a linked explicit thickness takes priority over the 4 mm default
and that ambiguity remains visible. V1.2.21 already uses a supported
mirror tariff for a valid thickness present in Parts Check.

PENDING, P2, FOLLOW-UP. Add verified glass tariffs for thicknesses beyond
the 4 mm tempered display-glass allowance. Apply only to matching
processing and dimensions. Unsupported work continues to require a quote.

HISTORICAL INITIAL RELEASE, superseded by Sheet Processing and later Assembly.
Original user request: release Labor V1 for sheet CNC in-house and
subcontracting. Fresh Parts Check publishes an immutable layout after stock
resolution. Older estimates can add the layout from their saved Parts and
matching Material Plan without a second model run. Labor V1.1 moves
the comparison to a CNC block on each Object Detail card. Read each object's
parts from the saved layout. Divide shared sheets by occupied area and
assign half of a shared cut to each part. Compare stock and CNC in that block;
existing material approvals and the sale-price calculation keep their
current inputs until the route is selected and monetary aggregation is
defined. The ILS 245 standard sheet purchase and ILS 12 allowance are the
default supplier scope. Other groups surface the need for a quote. Exclude
edge banding, solid stock, panel-saw routing, assembly, and finishing from
Labor V1. Deployed commit a342f030a66527f33180e6b6e3ee6f3c7bdb97c9
on 2026-11-16. Railway deployment 565b48ec-e71c-4ad3-8b90-c804f08bdbe2
succeeded. The live Cloudflare wrapper served
estimation-labor-v1-detection-v8.4.29. All 97 focused tests passed and the
saved Lev1, Lev2, and Adda controls ran locally. Labor V1.1 replaces the
estimate-level preview with the object-level comparison. Commit e27d09a
deployed via Railway d361ae8c-7c42-4ba0-a7dc-3ee816b9d3cf and Cloudflare
served estimation-labor-v1.1-detection-v8.4.29. All 105 focused tests passed.
The saved Adda object values reconcile to the estimate's sheets, blanks,
cut length, drilling count, and time. Owner trial and authenticated
production CNC acceptance remain pending.

Labor V1.2, USER REQUEST. Objects Estimation shows the elapsed lap from
Continue, R1…RN when each named object's Review action first renders active,
and one estimate-wide TC in US cents from the Parts Check model requests.
The timings live in the active session. Older estimates without a measured
cycle show unavailable values. Uses the current Objects refresh. CNC remains
in Object Detail below Materials and Elements, with two columns: In-house
and Subcontractor. 167 focused tests passed; the Object Detail component
also rendered and calculated for all four objects in the saved Lev1, Lev2
and Adda controls. Commit c4d5b04 deployed via Railway
bb025cbb-e059-4193-b3e6-a231a855e62c; a new Cloudflare session served
estimation-labor-v1.2-detection-v8.4.29. Authenticated live cycle and owner
acceptance are pending.

Labor V1.2.1, USER REQUEST. Use one saved CNC layout per object for both
scenarios. Include every placed CNC stock group in both columns and show
the same blanks, sheets, cut length, drilled parts and model minutes.
Keep supplier pricing as a single budget allowance across those sheets:
ILS 245 per sheet including stock and cutting, plus ILS 12 per drilled
part. Show unplaced blanks as exclusions from both subtotals. In-house
still uses saved stock prices, ILS 55/h plus 25% for the operator, and
the configured CNC machine rate when available. Never assume a machine
rate. Saved Lev2: 16 sheets, 104 placed blanks, 86 with drilling, 202.581 m,
246.689 min. ILS 4,156.60 in-house before the machine charge and ILS 4,952
subcontracted, ex VAT, for the placed scope. Two B05 blanks did not fit.
167 focused tests passed and all four saved Lev1, Lev2 and Adda objects
rendered locally. Commit a0d4a6d deployed via Railway
16b2be5c-e310-4e6c-9e55-a18ee69f72a2; a new Cloudflare session served
estimation-labor-v1.2.1-detection-v8.4.29. Authenticated production
acceptance is pending.

Labor V1.2.2, USER REQUEST. Show shared CNC quantities and machine time once.
Round operator hours up to a whole hour per object at ILS 68.75/h, keep
machine time in minutes, and flag stock prices that need a quote. The
in-house CNC subtotal uses priced stock and leaves out blanket material
allowances. On saved Lev2, 246.689 model minutes cost 5 operator hours
(ILS 343.75). In-house priced stock is ILS 3,673.94. The known subtotal is
ILS 4,017.69 before the missing sheet and machine rate. CNC scope and
subcontractor budget are unchanged. 168 focused tests passed and all four
saved Lev1, Lev2 and Adda objects rendered locally. Commit a5dea61
deployed via Railway 1a0a5053-23b8-42e2-81e4-a8ad760dc51c. A new Cloudflare
session served estimation-labor-v1.2.2-detection-v8.4.29. Authenticated
production acceptance remains pending.

Labor V1.2.3, USER REQUEST. Restore TC in US cents from numeric usage
strings and recover missing aggregates from the estimate's saved usage.
Remove both rules around the cycle metrics. Load CNC on Object Detail in
a parallel fragment. Show sheets and parts above the price table, align
labels with amounts, and show time once in the white breakdown. The
breakdown includes total time and excluded parts. Opening a card with an
outdated layout recomputes it read-only. On saved Lev2 there are 15 CNC
sheets and 104 placed blanks; two B05 sides at 2535 × 620 mm exceed the
2400 × 1220 mm stock. 189 targeted tests passed. The local Object Detail
component rendered automatically and reused its result on rerender.
Commit 66dbf6d reached production as Labor V1.2.3.

Labor V1.2.4, USER REQUEST. Plan complete visible parts on compatible
stock before allowing a joint. Keep regular stock for regular cuts and
reserve larger stock for the oversized requirements. Backs and plinths
may still use a joint on standard stock. For generic LDSP 17 mm, the
[Averbuch catalogue](https://www.averbuch.co.il/images/ul240756/16df56d7e2629f1383324bc767e57ace.pdf)
supports 2800 × 2070 mm. Use the material-only Israel Reference area rate
to estimate this format when the estimate has no compatible priced offer.
On the saved Lev2 plan this is one sheet, ILS 585.63 ex VAT at 101.04/m²,
for two whole B05 sides, 2535 × 620 mm each. The replay uses 16 sheets and
106 blanks and has no excluded parts. With the large format unavailable,
the replay uses 17 sheets, 108 blanks, and two sections per B05 side
shown in CNC time breakdown. 205 targeted tests passed. Both saved Lev2
paths also rendered in the local Object Detail component. Supplier quote,
matching decor availability and authenticated production acceptance remain
open. Commit e97ef9a deployed via Railway f89b97a6-bfd1-4756-a1cc-0013edae2c44.
A new Cloudflare session served estimation-labor-v1.2.4-detection-v8.4.29.

Labor V1.2.5, USER REQUEST. Show TC in dollars to two decimal places
and display whole shekels in CNC. Put sheet and part counts on each
material line, including the subcontractor rate per sheet. The owned
CNC comparison charges sheet stock and operator labor. Machinery's
hourly rate stays available for other calculations. The time breakdown
names the B05 back panel and plinth and shows the full size and pieces
at each planned joint. On saved Lev2, displayed in-house CNC costs
reconcile to ILS 4,260 stock + 344 operator = 4,604. Subcontractor
figures reconcile to 3,920 stock and cutting + 1,056 drilling = 4,976.
205 targeted tests passed and the saved Lev2 comparison was checked.
Commit e66309c deployed via Railway 8bad8f0f-4bcd-41b8-88d2-6e651211da0c.
A new Cloudflare session served estimation-labor-v1.2.5-detection-v8.4.29.

Labor V1.2.6, USER REQUEST. The CNC hourly field in Machinery sets the
operator's base wage, including values saved under the previous label.
The object comparison adds 25% once and rounds operator hours up. It
includes no separate machine hourly charge. Leave ordinary joints in
backs and plinths in the quantity and time calculation, but only show
joints in visible panels in the estimate. CNC Labor is a budget estimate;
shop drawings and the final cutting list are prepared after order approval.
457 focused tests passed. The saved Lev2 replay still uses 16 sheets
and 106 parts, with ILS 4,604 in-house and ILS 4,976 subcontracted.
Changing the base wage to ILS 80 in the replay changes five rounded
operator hours to ILS 500 and leaves the subcontractor estimate unchanged.
Commit 8da8422 deployed via Railway 94d5eb25-85b0-405e-af9e-bb99be5aad1a.
Cloudflare served estimation-labor-v1.2.6-detection-v8.4.29, and the
production Machinery record read ILS 55/h. The CNC block was checked
offline from saved inputs; authenticated production review is pending.

IMPLEMENTED IN V1.2.7, historical request/research retained. Estimate CNC file preparation per kitchen,
separately from machine setup and cutting. Research supports two
different scopes. [Crown Cabinets](https://hexagon.com/resources/resource-library/cabinet-vision-nesting-labelling-helps-double-crown-output-6-months)
reported 15 minutes to optimize an 8–10 cabinet kitchen with Cabinet
Vision. [Allwood](https://bynder.hexagon.com/m/46c05a50889a04e/original/Hexagon_MI_ALPHACAM_Allwood_Architectural_Joinery_Case_Study_en_A4_web_2020.pdf)
reported 30–60 minutes from approved CAD to machine-ready files with
automated nesting and drilling rules. No published Israeli time study
was found. User benchmark: 60 minutes for the full CNC file preparation
of Lev2, with approved production inputs and shop templates. Checked
nesting is included. Exclude engineering and shop drawings.
Labor V1.2.7, USER APPROVED. 60 minutes × number of distinct
source Parts Check positions in the object's sheet CNC scope ÷ 85.
Count a source position once even if it has repeated units or segments
or uses a mix of sheet formats. Do not merge positions by dimensions
alone. Saved controls give Lev2 85 positions (60 min), Lev1 27 (19 min),
Adda straight 19 (13 min), and Adda corner 72 (51 min). These are
predictions, not measured shop times. Lev1 is a provisional Materials
control. On it, sheet counts alone would predict 45 min and physical
blank counts 27 min. Keep the Lev2 denominator fixed to the saved
reference and use the driver's count from the Parts/Layout handoff.
Compute fractional minutes before costing and do not round to time
blocks. Show File preparation separately in the object's CNC comparison
and keep it out of machine time. The operator wage comes from Machinery
with the employer load applied once. The subcontractor budget uses the
same prep cost for our operator; the supplier-included configuration
omits this extra charge.
457 focused tests passed. Offline card replay: Lev1 19.06 min, Lev2
60 min, Adda straight 13.41 min and corner 50.82 min. Adda's 91 source
positions give 64.24 min when displayed; the corner's 72
source positions give 95 physical blanks.
Commit 39660b6 deployed via Railway 04602e8b-3e22-460c-83f3-0e8e08799d3e.
Cloudflare served estimation-labor-v1.2.7-detection-v8.4.29.
Measure active operator time on known jobs before treating this as a
validated norm. [Bemida](https://bemida.co.il/cnc-dxf/) can quote drawing
preparation. Count preparation once according to who does it and
whether the supplier includes it.

Labor V1.2.8, USER APPROVED. Set manual sheet handling to 7 minutes:
4 to load, 2 to unload parts and scrap, 1 to clean. Stock, cutting,
drilling, job setup, file preparation and the supplier rates are
unchanged. 457 focused tests passed. On the saved Lev2 control the
machine cycle dropped from 248.92 to 200.92 minutes. Rounded operator
hours fell from 5 to 4. Displayed CNC totals are ILS 4,604 in-house
and ILS 5,045 subcontracted, a difference of ILS 441. Saved Lev1
has an unresolved stock price and shows an in-house subtotal.
Commit b7eea7b deployed via Railway 6acfb28c-69f3-472e-b7f1-de93aed423d5.
Cloudflare served estimation-labor-v1.2.8-detection-v8.4.29.

Labor V1.2.9, USER APPROVED. Use supplier sheet rates by material,
thickness and format. The standard 17 mm melamine benchmark stays
ILS 245, with separate white and 28 mm references and published
plywood references where the stock matches. For a standard 6 mm raw
HDF back use its catalog stock price plus ILS 25.42 ex VAT for straight
cutting, derived from [Tsidky's published ILS 30 including VAT](https://etsel.tsidky.co.il/materials-and-prices/).
For other raw plywood with a known stock price use the standard straight
cut allowance of ILS 50.85 ex VAT, derived from ILS 60 including VAT.
Label both combined prices as estimates. Mark out-of-scope formats and
unsupported stock as requiring a quote and label the supplier total as
a subtotal. The 20% scenario was not used as a blanket multiplier.
Saved replays: Lev2 HDF ILS 130.33/sheet, supplier subtotal ILS 4,341
plus one wide sheet awaiting a quote; Adda ILS 1,968 and ILS 5,382
per card; Lev1 supplier subtotal ILS 1,110 with nine sheets requiring
quotes. All 458 focused tests passed.
Commit 5e7e58f deployed via Railway 13268c3e-99d8-49b6-83d8-f055ca3260c6.
Cloudflare served estimation-labor-v1.2.9-detection-v8.4.29.

IMPLEMENTED PROFILE, with scope/calibration gaps retained below. Use one virtual CNC subcontractor for Israeli
sheet work. Owner asked for the full price list and authorized choosing
estimated veneer prices. The owner clarified that the CNC Price List
is separate from the Israel Price List: share canonical material
identity and compatible stock formats, not monetary prices. Parts Check
and Material Plan own physical defaults, compatible stock and the
saved layout; Calculation applies the CNC profile with an explicit
billing unit and included services. Keep material-only pricing in the
Company Catalog or Israel Reference. The subcontractor sheet bundle
replaces material and cutting for the routed sheets in the future
combined total. Pricing changes in either catalogue should not silently
rewrite the other. Connect PVC rates to measured or explicitly assumed
edge lengths and show one CNC comparison per object.
The local Labor V1.2.10 reference profile is in
`use_cases/estimation_cnc_supplier_rates.py`. Standard 2400/2440×1220
rates cover stock and straight cuts before VAT. The generic 17 mm melamine
benchmark remains ILS 245. Nonstandard 17 mm melamine estimates are
white/other ILS 250/270 for 2750×1220 and ILS 600/640 for 2800×2070.
The latter uses the saved Lev2 large-format stock reference ILS 585.63
plus a cutting allowance, rounded, with the white discount scaled by area.
For generic 17 mm long parts with no matching priced stock, prefer
2750×1220 when it uses the same number of sheets as 2800×2070.
Keep 2800×2070 for cases like the two 2535×620 B05 sides that need two
2750×1220 sheets but fit together on one wide sheet. This preserves the
accepted Lev2 purchase and keeps the sides whole. Saved Lev2 replay
keeps one wide sheet; the same fixture with one side uses one narrow
long sheet. Both placements are whole. 110 targeted tests passed for
these format and catalogue changes.
Other special formats and unmatched material identities stay quote-based.
Supplier machining is ILS 12 per part requiring internal machining once.
The same Parts edge runs supply Materials and CNC. Use melamine tape on
LDSP and real wood veneer tape on veneered panels, by consumed metres
and width band; PVC remains available for explicitly HPL-faced stock.
Skip back panels and 5 mm drawer bottoms; omit panel ends fitted between
adjacent panels. Price tape through Company Catalog / Israel Reference;
an unpriced tape is a quote gap, not a generic ILS 200 allowance.
Installed tape reference, before VAT: ILS 7/12 per m (24/45 mm roll)
for melamine/PVC; real wood veneer ILS 9/14 per m as an estimate.
The contractor price includes tape in the virtual profile. In-house
application is labor only: 7 m/min, 12 s per side, 10 min setup at
ILS 50/h gross +25%. The Materials block retains sheet and tape stock.
Radius/bevel premium remains an estimate for a future explicit
contour input; wood lipping, finishing and delivery are separate.
For owner-supplied stock keep
the hourly or linear-metre quote as an alternative billing model and
never add it to the sheet bundle. Supplier file preparation remains separate.

Validated backing SKU, USER APPROVED: white one-faced laminate on 5 mm
plywood for unspecified cabinet backs and drawer bottoms; Algolan tariff
ILS 130 white, ILS 140 decorative, per sheet with cutting, ex VAT.
Egoz verifies the material and 2440×1220 format. Preserve any explicit
thickness and material on the drawing. Draft Labor V1.2.10 replays this
SKU on Lev2 (five sheets), Lev1 (one) and Adda (seven across both cards).
Production activation is tracked in the deployment receipt below.
Drawer box sides and internal front and rear walls use the ordinary
17 mm melamine stock by default, shared with the cabinet carcass when
finish is compatible. Algolan's 15.5 mm drawer melamine stays a market
example, not a default or a separate price-list row for our profile.
Drawer bottoms and cabinet backs use the 5 mm plywood row above, not
4 mm HPL plywood. Other plywood, solid-wood and operation rates stay.

MDF reference profile, MATERIAL PLUS STRAIGHT CUT EX VAT. Tsidky quotes
ILS 210 for raw 17 mm and ILS 60 for basic cutting, both incl VAT. Studio
Leetz publishes a raw 19 mm 2440×1220 source sheet at ILS 230 incl VAT,
with cutting separately. Normalizing with the same straight-cut charge
gives ILS 229 and ILS 246. For catalogued thicker sheets, candidate
stock slope ILS 10 incl VAT/mm with cut held at ILS 60 gives rounded
ILS 263/271/288/314/322/339/407 for 21/22/24/27/28/30/38 mm.
Use only whole-millimetre rates in the raw and veneered MDF profile.
Keep exact fractional thickness as drawn and allow an exact supplier or
Company Catalog match; do not round physical dimensions.
[Mazonit](https://www.mazonit.co.il/קטלוג-מוצרים/1082/MDF) lists 21/23.5/27/30/38 mm;
its brown MDF sheet spec also lists 22/24; WoodCut lists 28 mm raw in its
older CNC stock price table. Camisa offers 27 mm for ILS 319 + ILS 45
for up to 12 cuts, without a clear VAT statement. Model identified raw
20/25/40 mm stock at ILS 254/297/424; estimates do not create a stock SKU.
For an explicitly specified 2×25 mm assembly, allow ILS 594 for 50 mm
equivalent sheet pair plus glue/press labour; do not assume an exact
50 mm solid sheet. Use the same approach only when Parts specifies a layup.
For ready veneered MDF, Alfandari supplies bonded natural veneer and offers
CNC. Bemida offers 16.5/28 mm for straight cut to size; do not substitute
the observed ILS 575.30/m² retail for a sheet rate. The Company Catalog
keeps its own stock price: Lev1 20 mm two-sided oak is ILS 318 in-house.
For eligible standard unfinished oak default to the corresponding raw MDF bundle plus
ILS 125 per sheet for two faces; e.g. 16/20/28/30 mm cost
ILS 345/379/447/464. Do not price a 37 mm veneer SKU, a lacquered sheet
or specialty veneer by default.
Offline saved controls cover Lev2, Lev1 and both Adda cards. The draft
sets a rate on all 17 Lev2 sheets and all 24 Adda sheets, and retains
four Lev1 sheets as quote required because their stock is provisional.
In the offline edge replay, Lev2 uses 195.984 m of melamine tape and
Lev1 estimates 40.622 m of melamine plus 70.390 m of veneer tape.
Adda does not infer tape on raw plywood, mirrors or glass. The existing
final sale-price summary is unchanged; a future selected route must
replace bundled sheet and tape allocations exactly once.
181 targeted tests passed, including material and Object Detail.
The four saved cards ran through the material rows and CNC renderer:
Lev2 tape ILS 133.27, 96.798 application minutes in-house, ILS 1371.89
installed at the supplier; Lev1 tape ILS 206.42, 53.859 minutes, ILS 1261.86.
The object render matches the Material Plan metres in all four cases.
Production predecessor / rollback: `5e7e58f` (Labor V1.2.9).
Pending: exact release deployment witness and owner's live card review.

PENDING, P1, USER REQUEST. Confirm default file preparation scope for
subcontracted sheet CNC. [Algolan](https://algolan-express.co.il/)
accepts plans or dimensions and generates its own CNC programs; its
per-sheet price explicitly covers cutting and lists internal machining
separately. [Alfandari](https://alfandari.biz/מבצעים/) lists stock and cut
without a stated file preparation fee. [WoodCut](https://woodcut.co.il/contact/)
requires a vector, [Bemida](https://bemida.co.il/cnc-dxf/) can charge to
prepare a drawing, and [Carmi](https://carmi-woods.co.il/special-order/)
charges for planning complex work. Supplier nesting is distinct from
preparing input drawings, part lists and drilling specifications.
Recommendation pending approval: when the supplier nests and programs,
budget only our time to prepare and check the packet we send; add a
supplier fee only when quoted. Verify the handoff on one known order
before setting a default for our shortened scope. V1.2.7 still budgets
our full file preparation in both scenarios by default.

PENDING, P1, USER REPORT. Diagnose Lev2's observed Objects Estimation
lap increase from 97.3 s to 144 s. The two production Parts Check
records on 16 November (15:09 and 15:44 UTC) took 80.04 and 79.92 s.
Estimate record creation to persisted Material Plan took 93.51 and
90.15 s. The wall-clock increase is outside this database interval.
Correlate accepted Continue, dispatch and first ready render by estimate
ID to isolate the remainder. The latest five model requests cost USD
0.211911. Front (41.11 s, USD 0.068706), front components (15.70 s,
USD 0.034470) and island map (22.40 s, USD 0.056382) ran in parallel.
Front role review (7.02 s, USD 0.034698) and source inventory (12.24 s,
USD 0.017655) followed. Last model response at 61.48 s from Parts Check
start; the remaining 18.44 s are not timed by substage.

## Estimation Parts Check, 3.17.4.6

COMPLETED PRESERVATION CHECKPOINT, P1,22November2026. Freeze achieved9.41
runtime077264c0/release evidence/control handoff before the authorised9.42 UI
corrections above. Runtime stays published; preserve known pricing/presentation
issues and fresh-recognition verification limits. Independent source restore and
network-blocked material replay receipts pass:814 source files,563 restore checks,
four control sets,422-file manifest. Records723986b5 and both remote tags verified.
[Checkpoint](ESTIMATION_V9_41_PRODUCTION_CHECKPOINT_2026_11_22.md).

PRESERVED9.41 MATERIAL-POINT-UPDATE RELEASE, P1,22November2026. UI successor9.42
is published above; owner material-selector acceptance remains pending. Owner approved
the agreed front point-update/fallback/placement changes on the successful V3.3
base plus immediate dark Changing material feedback. Preserve source Front/
Planner/Geometry/Detection and Objects V2.7 Loading byte-for-byte. Reuse existing
preview/Save state; no timer/polling or full-cycle/Labor restart. Coating remains
pending its separate scope. Four frozen control sets, including the new110-part
Lev2, have identical original purchases/costs in isolated V3.3/candidate trees.
Real read-only four-choice previews pass without Parts/Labor/writes; unrelated
rows/source Parts are unchanged. Focused121 Python and48.783s Calculation UI
checks pass1280/390, including cover success/error/timeout/retry/queued changes.
Runtime077264c0, local563/nine319.126s and exact-SHA GitHub563/nine321.986s
passed(run45016775451). Publisher checked active no-bypass27499066. Core
deployment7978005541 succeeded11:27:15UTC; actual executable Core/wrapper/meta/
version match9.41 at11:27:53UTC, HTTP200. All606 protected source files matchV3.3.
Owner should reuse completed Lev2: select material, inspect rebuilt rows/totals,
Save/reopen and APPROVE. Fresh full9.41 recognition is not yet verified. Do not
claim fresh recognition stability or proven9.40 causality.
[Scope, evidence and verification](ESTIMATION_V9_41_FRONT_PANELS_2026_11_22.md).

HISTORICAL V3.3 DIAGNOSTIC ROLLBACK PUBLISHED, FRESH LEV2 CONTROL PASSED,22November2026.
Rollbacka6158588 matches publishedbcf9fdb4 in all622 non-Markdown files. Local548/nine
249.953s and exact-SHA GitHub548/nine277.770s passed, run45014753897. Mandatory
no-bypass ruleset27499066 verified by publisher; Core deployment7977732825
succeeded11:02:32UTC, actual Core/wrapper/meta/version match11:03:07UTC.
Retain9.40 source/history/records. Owner fresh controlrun_44832c1b2f014a07a3b17ec7bb21be99,
22November11:03UTC, completed11:05:15UTC: nine blocks,110 Parts, all part roles/
counts/material hints/numeric dimensions, block envelopes and nine purchase rows
match the last priced control exactly. No missing part dimensions, unpriced
demands or Assumption Fallback. Worktop3.019621m2; base materials10761.85ILS,
materials including policy11407.56ILS; full self cost12940.29ILS ex VAT.
This confirms one successful fresh V3.3 run, not stability or9.40 causality.
No automatic rollback to Objects V2.7 is justified by this successful control.
Last priced control21November16:49UTC,
run_e030ad3ba80a4fec9ac410b3e5bb0a83:110 Parts, nine blocks, no unpriced demands
or Assumption Fallback. New22November10:33UTC run_f4eb3f589fcb4f18a0d548e3a6a7127d:
102 Parts, no bound block depths/worktop area, two unpriced demands. Saved-response
offline replay reproduces both. Front omittedC11 in the failed run; loss of the
plan-matched column precedes the missing geometry. This is not proof that9.40
introduced it: the geometry source is identical to the last priced runtime.
Dark Changing material overlay is included in the9.41 release above.
No new model request or production-project edit was used in the rollback analysis.
Keep the9.40 requirements below preserved for a later forward correction.

HISTORICAL PUBLISHED ESTIMATION9.40, OWNER AUTHENTICATED ACCEPTANCE PENDING. Keep Front panels
above the Materials table, place its selector16px beside its label, inset the
chevron12px. Selecting a type must rebuild visible rows/prices/totals without
Save, navigation or a full-page reload. Existing Save/APPROVE remains persistence.
Use catalog fallback thickness only when the drawing did not specify thickness;
never make a prior assumption an explicit constraint on replacement stock.
An explicit dimension remains fixed. Recalculate only selected front demands and affected source/destination stock baskets; preserve saved Labor. No complete cycle or all-catalog read. Future coating is the second dependent position. Do not change unrelated body materials,
Parts source geometry/counts, pending drafts, pricing edits, Objects V2.7 Loading,
Detection or the no-bypass release gate. V3.3 remains preserved atbcf9fdb4.
Reproduce against the owner's saved Lev2 route and all three saved controls.
Verify the existing selector/failure/rapid-change/Save/Approve matrix on both
viewports, plus adjacent placement and unchanged document during preview.
Publishedf99d17b3 through the no-bypass publisher; local563/nine251.807s and
exact-SHA GitHub563/nine320.540s passed. Actual Core/wrapper build9.40 matches.
Guarded actual-estimate preview2.567s + receipt0.591s; no full cycle or Labor.
One server-side trusted draft is reused by Save; stale bases are rejected.
Owner still needs the saved-estimate selector/row edit/Save/reopen/Approve check.
No fresh model run is required. Coating stays deferred to its separate block.
[Investigation and release](ESTIMATION_V9_40_FRONT_PANELS_2026_11_22.md).

HISTORICAL PUBLISHED BASE, Estimation V3.3. Its pending acceptance is carried
forward to9.40 above. Original owner-approved scope,
22November2026: casework Front panels material class and
front-only material substitution. Owner approved the user-facing label
`Front panels` and four selector options: `LDSP`, `Veneered MDF`, `MDF`, `Plywood`.
Plywood and explicitly specified other stock remain selected as found by the
cycle. An outside type retains its actual source option plus the four replacements.
The veneer option uses an MDF substrate for MVP. Owner explicitly narrowed MVP from fronts
plus exposed panels to fronts only. Use saved explicit door_front/drawer_front/
lift_up_front roles (and existing legacy equivalents); do not infer visibility,
inspect wall adjacency or change sides/carcass. Keep a distinct Front panels purpose
through material aggregation/UI so shared LDSP is not replaced for every part.
The original goal remains a material choice for this front class and dependent
recalculation using the existing saved-Parts/Resolver/Material Engine path.
Owner approved gated implementation/deployment and automatic read-only preview
on selection, followed by the existing explicit Save/APPROVE persistence.
Retain Objects V2.7 Loading coordination and all earlier accepted behavior.
Side/exposure/floor-plan ideas are excluded from MVP and not an active task.
PUBLISHED, OWNER AUTHENTICATED ACCEPTANCE PENDING. Runtimebcf9fdb4,
22November2026, release tagestimation-v3.3-2026-11-22. Clean local548/nine337.037s
and exact-SHA GitHub548/nine288.780s passed. Main was advanced only through the
trusted publisher; actual Core/wrapper/meta/version match the V3.3 build.
Automatic preview, four material types, explicit Save/Approve, source restoration
and legacy groups are implemented. Network-blocked Lev1/Lev2/Adda purchasing
signatures match the unchanged base. All four choices are priced on accepted
Adda24/133-part evidence. Initial derived-ID collisions were repaired before
publication. A final local detached-frame failure is retained; unchanged full
repeat and CI passed. Owner still needs to check an existing saved estimate's
Front panels selection, preview, Save/reopen and APPROVE. No new paid run needed.
[Release evidence and verification limits](ESTIMATION_V3_3_FRONT_PANELS_2026_11_22.md).
Preserve shared purchase rounding, unrelated
manual edits and current UI/protection. No new work block/number assigned.
[Accepted scope, current code and proposed sequence](CASEWORK_FRONTS_MATERIAL_CLASS_PLAN_2026_11_22.md).

DEFERRED, P1, USER REQUEST. The owner provisionally accepted material costing
on Lev1, Lev2 and Adda on 2026-11-14 and moved the next workstream to shop
labor. Return to Lev1 to review visible finishes, sheet stock families and
thickness consolidation against saved Parts and the drawing. Preserve the
protected 9.38 Parts and 9.39 UI behavior in Labor work.

Estimation 9.21 is protected at `20e0288` by `estimation-v9.21-checkpoint`.
DEPLOYED, P0. Restore available-price approval, draft Save and
one-decimal area. Replan only the stock and totals affected by edits to
required material, purchase quantity and object quantity. Preserve
independent approvals. Fresh 9.21 Lev1 matched V01–V06 and the saved
Parts Check and material total. The authenticated one-line Save published
2.14 seconds after the override write and preserved all other lines.
Authenticated Approve and its latency remain to verify.
Detection's existing grouping defect stays in its own backlog item.
See the [9.21 release record](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#estimation-921-object-detail-and-scoped-material-edits).

VERIFIED IN PRODUCTION, P1, USER REQUEST. Fresh Lev2
`run_e9a4fcd6893d4908aaaa56cc7d7c55ef` on 9.37 published both Front
and Block PDFs with V03/V04. All nine blocks and five drawers appear.
Authentication, late readiness and first-click behavior remain covered
by the prior local fixture and await direct live UI confirmation.

VERIFIED IN PRODUCTION, P0, USER REQUEST. 9.37 recovered measurements
for the second Lev2 wing and its cut parts. The gross worktop measured
3.0 m² including the bevel without subtracting the opening. HDF 6 mm
and LDSP 17 mm resolved through Israel Reference, as did one cutout at
₪400 ex VAT. B07/B09 retain a depth assumption. The fixture subtype
remains a hint. See the [9.37 checkpoint](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#estimation-937-production-checkpoint).

PENDING, P1, USER REPORT. Reconcile the 15 physical doors counted by the
owner with the 17 hinged contours on the fresh 9.37 Lev2. Compare the
two PDF elevations and the original axonometry. Determine whether the
disputed contours are fixed faces or duplicate appearances before
changing Front. The owner marked V03:C13 in B05, a 560 × 599 mm
contour currently counted as a door with two hinges. Discuss treating
an aperture with corroborated exposed inner edges as an open bay.
The second disputed contour remains unidentified. The 9.37 rule
produced 50 hinges and the 9.38 replay produced 37. The two lift-up
fronts and one unresolved front add no hinges.

COMPLETED, P1, USER REQUEST. Estimation 9.38 Elements and hinge
thresholds are protected by `estimation-v9.38-checkpoint`.
The owner accepted the UI. Fresh Lev2 confirms 37 hinges and stored
ownership for nine Blocks and Common parts. Older estimates and the
flat fallback were verified in a local browser. See the
[9.38 checkpoint](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#estimation-938-accepted-production-checkpoint).

ACTIVE, P1, USER REQUEST. Review woodworking sheet prices in Company
Catalog and Israel Reference and replace generic ILS 200 allowances with
supported prices for compatible stock. Audited the saved Lev1, Lev2 and
Adda plans on 16 November: 15 CNC sheet purchase lines, five allowance
lines. The owner rejected the Lev1 stock assumptions of veneered MDF
37 mm, MDF 50 mm and both LDSP 40 mm lines. Parts derived 37 mm from
nearby projections, 50 mm from P01's scaled profile, and 40 mm from a
printed B02 dimension and a separate P01 scaled profile. Check which
physical dimensions these measure and confirm the layup before pricing.
For a specified 50 mm MDF layup the owner suggests 2 × 25 mm. Finsa
lists factory MDF up to 50 mm; local availability is unverified. EGGER
lists 38 mm Eurodekor faced chipboard and a separate 38 mm laminated
particleboard worktop. Keep those product options distinct from Lev1.

The owner confirmed that all Lev2 side panels are the same colour
and the material is unspecified. Kitchen faces use the existing LDSP
fallback for unspecified material even when the rendering suggests
grain. Explicit material notes still determine stock. Saved Parts and
catalog data reproduce 12 LDSP and 4 HDF sheets for purchasing, with
15 CNC sheets and no veneered MDF allowance. Adda had no sheet-price
allowance in the saved run. Full sheet catalog coverage remains pending.

PENDING, P2, DISCOVERED DURING VERIFICATION. Align the production
dependency contract test with the pinned deployment dependencies.
`test_production_dependencies_are_exactly_pinned` fails on both 9.26
and 9.30 because its expected list omits existing entries.

PENDING, P1, USER REQUEST. Agree on a furniture parts glossary for
Elements and parts lists. Review the existing Parts roles and choose a
clear English display name and definition for each. Start with Adda's
`closure_exterior_skin` and `closure_interior_skin`, which represent
opposite faces of the window closure. Record the mapping from internal
roles to display names after the terminology is agreed.

1. VERIFIED LOCALLY, P0, USER REQUEST. Remove the Material Plan completeness gate
   from Object Detail approval. Keep Approve available with the existing
   prices, including plans with open Parts Check findings or unpriced
   positions. Remove the Material Plan Incomplete replacement action and
   its blocking notice. Apply the same rule to the button, approval
   handler and server entry point. Parts Check findings remain in the
   saved report. Verify that an Adda object with a `needs_review` plan
   can be approved and the approval persists on return to Objects.
2. COMPLETED FOR SAVE FEEDBACK, P1, USER REQUEST. The owner accepted the
   Saved state on 9.22 at `estimation-v9.22-checkpoint`. Keep Back to Objects,
   Save changes and APPROVE in the footer. Save changes is disabled without
   a draft and shows a green Saved after confirmation until the next edit.
   Save persists the draft
   without approving or refreshing the page. APPROVE with a draft saves
   valid edits first. A failed save leaves the draft visible and actionable.
   Verify pristine, edited, saving, saved and failed states, including
   reverting the last edit and returning to Objects.
3. VERIFIED LOCALLY, P1, USER REQUEST. In Required Material, keep the unit adjacent
   to the number at rest. Hide the unit on focus and restore it on blur.
   Apply the shared numeric end-caret rule to pointer entry and keyboard
   focus, including clicks between digits. Show all prices, including
   Unit Price, as whole ILS on initial render, live preview and after
   saving. Preserve exact values for calculations and persistence. Verify
   normal and narrow layouts and the immediate local cost preview.
4. IMPLEMENTED, P1, USER REQUEST. Runtime accepted at
   `estimation-v9.33-checkpoint`. Confirm authenticated Object Detail
   review in both orders on Adda. Show only the current object's net
   demand, actual purchase units, unit price and charge. Let the
   next object use the compatible stock bought when an earlier one
   was approved. Verify scoped Save, retry, approval, and reopening
   an earlier item after both were approved. Glass and mirrors price
   at cut area. The production defect was confirmed in 9.32 on
   `run_e6977dff98d64744becf450ea35ed4d7`. 9.33 replay returned
   six HDF sheets total in either approval order and all corrected
   object quantities. Local unit and browser tests passed.
   [Release record](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#estimation-933-object-purchase-review-and-glass-area).

IMPLEMENTED, P1, USER REQUEST. Compact material labels throughout the
catalog and Object Detail. Format continuous material units to one
decimal and discrete units as integers. Keep original names, purchase
formats, exact quantities and prices. 9.34 audit, saved Adda replay and
browser checks passed. Owner review of the live output remains open.

IMPLEMENTED, P1, USER REQUEST. Owner approved family-based display
attributes for all 59 active policies. 9.35 applies the
[family matrix](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#review-matrix-for-material-labels-by-family).
Keep original offer evidence, exact quantities and prices. Price-bearing
legacy attributes may come from evidenced canonical text when no
structured field is available. Replay and browser QA passed. Live
owner review remains open.

COMPLETED, OWNER-ACCEPTED, P1, USER REPORT. Reduce Object Detail Save latency
for a one-field edit. The owner observed about 6 s on Lev1 after 9.22.
The recorded override-to-plan interval was 2.697 s. Measure from click
through request, validation, queue, calculation and publication, then
detail read and browser receipt. 9.23 parallelizes independent reads,
reuses object data and builds a smaller receipt. Preserve the in-place
Saved state and scope the edit to the affected position. The owner
confirmed correct, faster-feeling production behavior on 9.23. The
benchmark measured 3.53 s to 2.77 s. An exact authenticated production
timing was not captured. Tag `estimation-v9.23-checkpoint`.

VERIFIED on a fresh Lev2 production Upload. Parts Check completed in
57.094 seconds and the private reader returned 107/107 matching control
rows from nine Blocks. Two additional repeats with fresh model responses
on the same Detection input match all nine Block envelopes and 107/107
rows. Runtime checkpoint `estimation-v9.4-lev2-parts-check-2026-11-12`.
ACTIVE, P0. Reconcile open Inventory Check findings. Corroborate four
Lev2 lower carcass depths and the remaining Adda lower depths, mirror
thicknesses, LED route lengths and hidden joinery. Keep the plan envelope
separate from the worktop cut outline. Evidence and timings are in the
[Estimation release record](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md).

VERIFIED in a controlled Lev2 repeat. Legacy Calculation hit its 8,000
output token limit and passed incomplete JSON to the decoder. The original
three production events retain only a generic error. The trace stage in
runtime differs from the stage allowed by the checked-in SQL constraint.

VERIFIED locally, P1. Parts Check to Material Demand accounts for every
row in the Lev1, Lev2 and Adda witnesses. The Lev2 replay restores all
28 carcass rows and passes 106 rows into the demand contract. A subsequent
fresh Lev2 run verifies both worktop surface areas and one cutout service.
Owner-accepted experimental checkpoint
`estimation-v9.4-lev2-worktop-demand-2026-11-12`.

ACTIVE, P0, USER REQUEST. Complete the pricing cycle from Parts Check
through Material Demand, Material Resolver and Material Engine. Estimation
9.5 connects initial pricing and repricing to the same checked report. A
saved Lev2 replay against current Supabase catalogs retains 107 parts and
prices seven of ten purchasing requirements, including the drawer slides.
The MDF finish, contrasting worktop material and cutout quote remain open.
Use Company Catalog first and Israel Reference second. When neither has a
compatible price, complete a sourced, estimate-local Assumption Fallback
with the source and pricing unit. Automatic market research is pending.
Keep the whole worktop area and count each cutout service separately. A
complete estimate assigns each requirement a cost and counts it once.

VERIFIED, P0. The owner applied the Israel Reference `stone_cutout`
migration. The live catalog returned the active service, and Material
Engine resolved it at 400 ILS excluding VAT in the saved Lev2 replay.
Owner approved 400 ILS excluding VAT
for one flush-mount sink opening in a new quartz worktop on 2026-11-12.
The [migration](../db/sql/2026_11_12_israel_reference_operation_service_prices.sql)
contains the scoped price, source evidence and a post-insert check.
Jerusalem's July 2026 bill lists 510 ILS before a 20% project discount
(408 ILS if apportioned to this item). Beit El's April 2026 bill lists
500 ILS excluding VAT for item `07.046.0170`. ABC Israel lists 480 ILS and
Mavric lists 350–450 ILS, with VAT treatment unstated in those two lists.
The local Lev2 replay with the LDSP 17 mm defaults prices nine of ten
requirements. A replay with the approved 400 ILS rate prices all ten and
allocates one cutout. Inventory Check still reports open findings.

DEPLOYED, P0, USER REQUEST. Parts Check recovers three missing
fixed shelves in Lev2 B02. The saved run retains its original 107 rows and
nine Block envelopes; all three added rows reach Material Engine. This is
a bounded repair for distinct visible shelves with a unique native owner.
The dimensions are provisional and other Inventory Check gaps stay open.
Railway reported success for Estimation 9.5 at `820b566`. Fresh Upload
verification is pending before accepting Lev2 completeness.

ACTIVE, P0, USER REQUEST. Verify coverage from all drawing views through
Inventory Check, Blocks, standalone items, Parts Check and the priced
estimate. Reconcile drawing evidence to parts and each part to its allocated
cost. Track gaps and duplicates explicitly. Include Adda stock notes,
dimensions, tempered glass and lighting in the coverage check. Verify the
published result and its status in Objects before production acceptance.
Estimation 9.6 passes all identified rows in the saved Adda (149), Lev1
(28), and Lev2 (110) into priced requirements or Assumption Fallback.
It retains source evidence, estimates missing dimensions only from
corroborating evidence or a catalog default, and checks physical sheet
fit. Objects displays a provisional amount for an estimate with review
findings and priced requirements. Verify the saved Parts Check, allocated
costs, and provisional Objects total on the next fresh Upload before
acceptance. See the [release record](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md).
Fresh owner Adda Upload `run_abee9f6a111c486b92a3a0eeef872ba7`
verified exact V8.4.29 membership and an Estimation 9.6 price for both
objects. Parts Check returned 149 rows across nine Blocks. All 22
published requirements have an allocated cost. The Objects data loader
returns 20,788.23 ILS with VAT, delivery and installation. Both objects
remain in Review. Reconcile the 27 unassigned source findings, LED
lengths, and the 5,155 ILS fallback share before accepting price accuracy.
See the [Adda checkpoint](DETECTION_V8_4_29_ADA_HAIKU45_CHECKPOINT_2026_11_13.md).

ACTIVE, P0, USER REQUEST. Require complete Adda benchmark coverage with
Company Catalog or Israel Reference prices and zero Assumption Fallback.
On the fresh owner Upload above, Parts Check omitted eight push latches,
five 40 W power supplies and the straight object's open shelf. The lighting
lengths, three corner plinth spans and specified hardware types also need
reconciliation. Compare physical items and quantities, including paired
slides and shared stock purchases. The saved Material Plan put 5,155 ILS
into Assumption Fallback across twelve requirements: 2,200 for plywood
whose OCR note bypassed matching, 1,355 for a generic LED identity that
matched multiple catalog positions, 1,000 for HDF and 400 for LDSP rejected
by sheet fit, and 200 for drywall with no resolved Family. Recover missing
Parts first, resolve catalog identity and verify eligible stock dimensions
before accepting the price. Preserve drawing evidence and approved catalog
units, including 5 m LED coils and verified power-supply specifications.
Estimation 9.7 local replay on the saved production Parts and source-locked
Front verifies eight push latches on eight hinged leaves. Add one per leaf
when the drawing confirms handleless construction or specifies push opening.
Leave unclear leaves open and honor visible pulls. Israel Reference already
has an active Push latch at 25 ILS per piece. The replay resolved the damaged
16 mm plywood OCR through the shared `фанера` alias. Two of the four
plywood requirements priced from Israel Reference. The remaining two still
require physically compatible stock. Ten requirements and 4,555 ILS remain
in Assumption Fallback in the unmodified 9.7 replay. The window closure
callout on Adda sheet 1 explicitly specifies drywall on its room-facing
side. Keep it in the estimate for now. Its scope and catalog price remain open.
Owner decision: estimate sheet purchases from material area using catalog
stock and the existing allowance. A finished part larger than a stock sheet
must not invalidate catalog pricing. Leave fabrication decisions to production.
Use one standard catalog LED strip rate and 6 W/m for the estimate. Use color
temperature only to separate 5 m coil purchases; each temperature needs at
least one coil for any positive demand. No pricing split by strip type,
temperature or electrical specification is required for this estimate.
An isolated replay on saved Adda quantities with these purchasing rules
leaves only drywall in Assumption Fallback (200 ILS allowance). All sheet
requirements price from catalogs and each LED temperature gets one 125 ILS
coil on the current lengths. The reviewed lighting benchmark still expects
two coils per temperature and five power supplies. Reconcile missing Parts
and lengths before acceptance. Estimation 9.7 now runs the area and coil
rules in Material Engine. The gypsum board catalog entry uses the observed
52 ILS per sheet including VAT, or 44.07 ILS excluding VAT. A replay through
9.7 and the active catalog priced every emitted requirement with zero
Assumption Fallback. The first fresh control on the accepted Adda partition
produced 157 rows and one fallback for the straight mirror. The native
locator left out the lower mounting contour while the plan and section
retained the glass dimensions. The geometry repair allows uniquely bound
orthographic measurements when the axonometric mounting extent is incomplete.
The omission replay restored 2000 × 700 mm from the original printed evidence.
Fresh production verification remains open.

Fresh 9.17 Adda Upload `run_59e79abf1ba648da92382a809ec205a9` matches
the 24/133 internal Parts rows and all 11 purchase lines, totaling
9,810.51 ILS for materials excluding VAT. Zero Assumption Fallback and
zero unpriced demands are verified. Both objects remain in Review with
17 dimension gaps in Parts Check and no LED power-supply lines. The
[release record](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#fresh-917-adda-production-verification)
retains the evidence and replay comparison.

Fresh 9.25 on the accepted Adda input reconfirms all nine block
envelopes, 157 physical Parts rows and the 9,810.51 ILS purchase plan.
Keep this item active for the remaining dimension gaps and the corner
plinth spans. See the LED follow-up immediately below. Ten cuts exceed
the quoted stock format in both versions; keep the agreed area-based
pricing and distinguish it from a fabrication layout. See
[9.25 Adda verification](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#adda-fresh-925-on-the-accepted-detection-input).

PENDING, P1, USER REQUEST. Verify Estimation 9.31 LED pricing on a fresh
authenticated Adda Upload. The saved replay against live Israel Reference
matched both objects, bought nine 2 m profile kits and five 5 m reels,
and selected one 60 W and one 100 W driver. All 27 imported or refreshed
catalog prices were verified. See the
[9.31 release record](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#estimation-931-led-takeoff-and-purchasing).

DEFERRED, P1, USER REQUEST. After the full cycle is verified, measure stage
time and model calls. Remove repeated analysis, reuse verified outputs and
parallelize independent work. Recheck the same fixtures for part coverage,
dimensions, cost allocation and price sources after each optimization.

## Lev1 Detection release regression

COMPLETED BENCHMARK, REPEATABILITY PARTIAL, P1, OWNER CONFIRMED, V2.4,
2026-11-19. Exactly three fresh OCR/Detection trials each on Lev1, Lev2 and Ada
through normal Mistral/Anthropic, production runtime `e0b20646`. Lev1: 1,1,1
objects, all six Views each. Lev2: 1,1,1, all four retained Views each. Ada:
2,2,8; first two exact accepted 4+4 partition, third all eight singleton objects.
All nine preserve reference drawing bboxes (minimum IoU 1.0), source hashes
and quantity one. Lev2 trial 2's extra document_footer is correctly excluded.
Ada 3 model proposes the correct two groups, but the third evidence row in
each cites three registry_view IDs. Existing exact-two filter drops both rows;
Views 2/1 become uncovered, both hypotheses are rejected, singleton fallback
produces eight objects. Pure compiler replay of untouched saved responses
reproduces success in Ada 1/2 and identical rejection reasons in Ada 3.
No isometric_technical Views in Ada 3: technical_perspective/technical_elevation
classes bypass the attachment policy. Critical filter/compiler/compact prompt
are unchanged from V2.4 `551577c3`. Same-Sheet has four different pairs between
the two objects, no cross-page repair authority. No runtime code change, paid
calls beyond the nine trials, application writes or deployment. Runtime/main
e0b20646 preserved. Detailed per-run results and source-response evidence in
handoff workspace `outputs/detection-v2.4-isometric-repeatability-2026-11-19/REPORT_RU.md`.
This completes the requested experiment/diagnosis, not a stable Detection
checkpoint or global accuracy acceptance. Existing V2.4 task retained.

PUBLISHED, BOUNDED FORMAT VERIFIED, OWNER ACCEPTANCE PENDING, P0, V2.6,
2026-11-19. Owner explicitly approved publication and renumbered prior
attachment release `e0b20646` as V2.5 (historical marker V2.4 retained).
V2.6 runtime `fce5ffae` contains the explicit-pair fix `ef7c2b5d`; the only
runtime difference from tested ef7c2b5d is the V2.6 build marker. 100 focused
checks and five fresh controls passed: Ada 2,2,2 with exact 4+4 partitions,
Lev1 one/all six Views, Lev2 one/all four Views. Each reply used explicit pair
fields, one Membership attempt, no recovery. Controls are local-process
provider trials on identical Detection code, not Railway UI/watcher tests.
Final V2.6 local gate: 396 checks/five browser suites, 144.575s. Exact-SHA
GitHub gate 44505984042 passed; protected publisher advanced main. Railway
5da4c1f5-cbb6-4b91-82c2-2312e01f64b3 ACTIVE, Deployment successful. Actual Core
and wrapper both report `estimation-v2.6-explicit-membership-pairs-detection-v8.4.29`.
Sign in observed; authenticated production card acceptance not tested.
No extra paid runs for renumbering, no new model stage. Original scope: require
separate model evidence rows for A-B and A-C, no pooled three-View pair. Restore
only V8.4.28 explicit group_id_a/group_id_b fields from `114a7b80`, canonical
endpoint citations and the separate structural_witness role. Do not restore
old Discovery/models/view_descriptions or alter pair coverage, grouping,
Same-Sheet, isometric attachment, Labor or UI. Base runtime `e0b20646`.
History verification: V8.4.29 `420a7e4d` removed these explicit fields and reader
on 13 Nov, before Labor V2; the eight-singleton citation failure had already
been repaired by V8.4.28. Critical proof rules remain unchanged. No added model
stage or automatic conversion of ambiguous old triples into invented pairs.
Check schema/runtime 0/1/2/3/22 references, invalid endpoints, separate A-B/A-C,
third witness, attachment non-bridging, controls and the full publication gate.
Owner explicitly assigns this release V2.6; prior published attachment change
is V2.5. Historical work references/actual old build markers remain preserved.

PUBLISHED, BOUNDED POLICY VERIFIED, OWNER ACCEPTANCE PENDING, P0, OWNER APPROVED,
V2.5, 2026-11-19 (owner renumbering, originally labelled V2.4). Restored latest
Labor V2.4 (`551577c3`), published runtime `e0b20646`.
Retain `isometric_technical` as the original View class, but share render
attachment rules: it cannot establish a commercial object without a proven
non-attachment technical anchor. Existing primary Membership reply/schema only,
no extra model stages or isometric recovery calls. Discovery classes/IDs/OCR,
Same-Sheet authority, Naming/Calculation evidence and V2.4 UI/hours behavior
preserved. Attachment-only members/proofs cannot bridge technical hypotheses.
Unmatched isometrics are excluded from standalone packages, with audit retained;
an isometric-only document cannot establish an object under the approved rule.
84 focused checks pass. Local full gate: 380 checks, five browser suites.
Exact-SHA full CI 44497759509 passed; protected publisher advanced main.
Railway 8e321629-e127-4d08-ac69-6408b8f5a5f1 succeeded. Actual Core/wrapper
match `estimation-v2.4-isometric-attachment-detection-v8.4.29`, Sign in observed.
Fresh Lev1: one object/six Views/two original isometric classes attached.
Fresh Ada: exact two-object 4+4 partition. Saved Lev2 passes offline; fresh
external Lev2 transfer was rejected by automatic approval review, not executed.
Six offline controls include translated recorded attachment fixtures for Lev1
and an unchanged known Ada split (five objects), which remains outside this
exact-class policy. Fresh controls do not establish repeatability or global
split repair. Authenticated production card acceptance remains untested.
This replaces the proposed Same-Sheet rewrite; no such rewrite authorized.
Owner assigned this existing release V2.5; old V2.4 records are aliases. Evidence in the handoff
workspace: `outputs/object-card-v2.4-isometric-attachment-2026-11-19/REPORT.md`.

ACTIVE DIAGNOSIS, P0, USER REPORT, 2026-11-18. Restore Lev1's one-object result
with its six drawing Views after the owner reported a six-object outlier following
V2.2.3. The owner reports dozens of stable one-object cycles beforehand.
Persisted comparison: `run_6a79a6dc2cac4a4a9b4383435272b65b` at 10:49 UTC has
one Registry object; `run_21b848b935834be5b6ede44048564719` at 11:27 UTC has six.
Both discovered six Views and completed fifteen same-sheet pair decisions marked
same. The final partition differs. Source equality does not exclude indirect
effects of release state, dependencies or execution order; do not dismiss the
reported release regression on that basis. Raw comparison is preserved in the
handoff workspace under `outputs/object-card-v2.2.3/lev1-detection-comparison.json`.
V2.4 deployment was subsequently authorized with Detection unchanged. This does
not resolve the incident or authorize a Detection patch, paid rerun or automatic
merge of saved objects as part of that UI publication.
The owner subsequently authorized five fresh internal Detection trials on V2.4
with Lev1. COMPLETED LIVE BENCHMARK: sequential fresh OCR plus unmodified live Detection,
same original SHA-256 `56bfa63e0236c85a161a2fa95a8996b03003df8f2f01d54ac4236acb5a7287b8`.
Acceptance per trial: one quantity-one object containing all six Views. Preserve
all outcomes and Registry audits; no repair or automatic saved-object merge.
Artifacts: `outputs/detection-v2.4-lev1-five-2026-11-18/` in the handoff workspace.
Results: **1, 1, 1, 2, 6 objects**, 192.131s total pipeline time. Only 3/5 met
the one-object/six-View criterion. PDF SHA, route, actual Haiku 4.5 Discovery and
Sonnet 4.6 Membership match the failing production reference. All five discovered
six Views and returned fifteen Same-Sheet same decisions. Five distinct live
provider request IDs are preserved. Offline replay of the unchanged V6.37
coverage compiler exactly reproduces all five partitions and audits. The two
bad results reject a hypothesis for `membership_hypothesis_pair_local_coverage_incomplete`
(View 002 lacks a typed local proof pair inside that hypothesis), yielding a
five-View object plus View 003, or six singletons. This confirms the failure
mechanism on V2.4; it does not establish the release-level initiating cause.
No repair, additional paid trial, Naming/Calculation run or deployment performed.
OWNER CONSTRAINT, 2026-11-18: freeze Membership changes. Investigate what could
have exposed the old defect around Labor V2 before proposing a repair.
Release-boundary diagnosis: 30 production Lev1 audits were read; the old 13 Nov
outliers are followed by 16 consecutive one-object results before the 18 Nov
six-object result. Six complete offline provider replays preserve the recorded
partitions. Replacing only the V1.3.4 Detection preview entry with V1.3.3 changes
neither any of the three provider request bodies nor any partition, ruling out
that isolated preview-selection diff for these cases. Production declared
runtime dependencies and Dockerfile are unchanged; app-ready events report the
same Python 3.13.15, Streamlit 1.64.0 and Supabase 2.31.0 across the releases.
Reconstructed full Discovery, Membership and Same-Sheet request bodies match
for 17 Nov 21:37 Israel (one object), 18 Nov 13:27 (six), and 18 Nov 13:50 (one).
These are validated reconstructions, not historical HTTP/header captures.
Offline response swaps move the 2/6 failure with the Membership reply. Pair
verdicts are not consumed by grouping: forcing all fifteen to different leaves
the one-object result unchanged. A single added existing typed View002-View003
fact resolves both bad compiler cases; coalescing overlaps before coverage alone
resolves trial 4 but not trial 5. Diagnostic experiments only, not approved fixes.
The immediate mechanisms are confirmed. A new release-level activating change
is NOT established. Authenticated Railway inspection subsequently compared the
historical V1.3.3, V2.2.2, V2.2.3 and V2.4 deployment snapshots. Full saved config
and all 13 user-variable values match, including the Anthropic credential.
Same shell start command, SFO/one replica, builder V3/runtime V2; no configured
Anthropic endpoint/header, proxy or SSL override. Transport code and ten locked
transport/runtime versions match across five source releases. Bad Membership
accepted JSON at 754/6144 output tokens, no truncation retry, 16.647s below the
unchanged 90s guard. A scoped transport-error log query returned no matches,
but dropped logs prevent treating this as proof of error absence. Follow-up
watcher diagnosis corrected the narrow-window comparison: the same warning
already exists in V1.3.4 before Labor V2 and after successful V2.2.1/V2.2.2/V2.4
calls. Mechanism verified with pinned source: Streamlit probes alias __path__,
Transformers forwards this to lazy image-processor imports needing absent
torchvision; Streamlit catches/logs the exception. Warning alone does not rerun
the app. In the bad run, a browser reload at 11:27:17.505 UTC created a second
session, auth-wait st.stop at 11:27:18.751, warning at 11:27:19.306 while the
original RFQ still ran. This strongly supports an additional-session scan as the
early trigger; reload origin is unknown. Two successful controls had one session.
An actual SDK/synthetic SSE replay returns identical bytes/JSON with and without
the reproduced watcher warning, with sockets forbidden. No causal link from
watcher to six objects established; CPU/event-loop effects remain unmeasured.
Timing correction: combined request_finished_at is the later Same-Sheet finish,
not an independent Membership timestamp. Do not claim watcher overlapped the
Membership stream itself. A later 500 logs/s burst dropped 1577 messages.
Watcher mitigation is a separate unapproved operational proposal; Membership
remains frozen. Details: `watcher-diagnosis/REPORT.md` under the artifact folder.
Historical wire headers, image digests and provider backend state remain unknown.
Railway settings were read only; no new paid calls or deployment. Evidence:
`railway-config-audit.json`, `causal-diagnosis.json`,
`offline-request-replay.json` and `release-boundary-request-replay.json` in the
five-run artifact directory. No new paid calls, runtime patch or deployment.

### Labor V2 recurrence diagnosis, 2026-11-19

ACTIVE, P0, same incident; Detection/Membership freeze retained. Owner asks why
incomplete proof replies returned after Labor V2, without extra model passes.
New read-only evidence verifies the original PDF SHA in all 30 historical runs,
not just the six recent controls: all match the protected Lev1 source. Four saved
Nov 13 OCR/reply replays reproduce 2,1,6,1 offline with sockets blocked. One full
reconstructed Membership request body occurs on Nov 13/17/18 with outcomes
2,1,1,6,1; another occurs before Labor V2 with 6,1,1. Thus the same old split is
verified on the exact PDF and variable replies span the release boundary.
Adapter, compiler, Membership prompt and config have no source diff from
V8.4.29 (`420a7e4d`) to V2.2.3 (`420bdf19`); coverage rejection dates to Oct 27.
Likely ordinary response-content variability exposing the old proof-handling
defect, not a demonstrated new Labor activation. Specific release/backend
trigger remains UNKNOWN; reconstructed bodies are not historical wire captures.
The stable 16-run sequence is preserved as evidence, not dismissed or treated
as a proven repair. No new paid calls, runtime/config changes or deployment.
Details and exact run/hash groups: handoff workspace
`outputs/detection-v2.4-lev1-five-2026-11-18/recurrence-cause-2026-11-19/REPORT.md`.

### V1.3.4 rollback and six-run Lev1 comparison

ROLLBACK VERIFIED; BENCHMARK STOPPED BY OWNER, P0, 2026-11-19. Forward
commit `010e2658` exactly restores V1.3.4 runtime/tests. Full CI 44492235057,
358 local Python checks and four browser suites passed. Railway deployment
6a457e6b-db3b-4772-9f98-6b7db77fda54 succeeded; actual Core/wrapper markers
match V1.3.4. Owner stopped the benchmark after five completed results,
6,1,1,1,1; sixth process interrupted, no result, partial provider cost unknown.
No further paid trials authorized. Production now stays V1.3.4.
Original approval: owner asked to go back further:
publish exact V1.3.4 runtime/tests (`eb56dd4c`) in a forward rollback commit,
then run six fresh internal OCR + unchanged Detection trials of the protected
Lev1 PDF. Compare with V2.2.2 outcomes 2,2,1,1,1,1. Keep all project history,
unrelated dirty TODO text and the enforced publication gate. No separate
Detection/Membership repair or automatic reapplication. Also show the preceding
Labor release history, not only V2 labels. Artifacts in the handoff workspace:
`outputs/rollback-v1.3.4-lev1-six-2026-11-19/`.

### Labor V1.3 source/history audit and earliest split boundary

COMPLETED BOUNDED AUDIT, P0, USER REQUEST, 2026-11-19. Owner stopped live
experiments and asked where splitting started. All seven V1.3 releases plus
the preceding snapshot share exact adapter/compiler/Membership prompts,
classifier/OCR/config hashes with Detection V8.4.29. V1.3.0-.3 concern
navigation, recovery and Profile; V1.3.4 preview selection is after Registry.
Earliest retained exact-source Lev1 splits: Nov 13 21:52 Israel -> 2 objects,
22:32 -> 6 objects, before Labor V1.3 started Nov 17. The meaningful source
boundary before them is V8.4.28 -> V8.4.29 (`420a7e4d`): Haiku 5.5 -> 4.5,
Sonnet-written descriptions -> Discovery descriptions, explicit pair endpoints
-> source_fact_ids parsing, and no Ada shaded-render rule. Persisted outputs
show Views1/3 changed from presentation_render (four technical Views plus two
attachments) to isometric_technical (six Views requiring technical coverage).
The first bad six-object reply omits proof for the reclassified View003.
This is a supported candidate activation path, not proof that V8.4.29 caused
every omission or the Nov18 recurrence. Its first bad reply has exactly two
IDs per evidence row, so endpoint-field rollback alone is not a full cause.
No new model calls or runtime repair for this audit. Details and causal limits:
handoff `outputs/labor-v1.3-split-origin-2026-11-19/REPORT_RU.md`.

### V2.2.2 rollback and six-run Lev1 comparison

COMPLETED EXPERIMENT, P0, 2026-11-19. Published rollback `1c38178f` has the
exact V2.2.2 runtime/tests from `4e69e5d7`. Full CI 44490294480 passed;
365 local Python checks and all four browser suites passed. Core/wrapper build
pair confirmed; Railway deployment 8a28ef95-d63d-4228-ae51-4bab6eb90bee succeeded.
Six fresh Lev1 results: **2,2,1,1,1,1**, 4/6 meet the one-object/six-View criterion.
All six preserve the exact reference source bboxes and fifteen Same-Sheet same
decisions. In the two bad runs Membership itself excludes View3 or View2;
there is no incomplete-coverage rejection in those runs. A coverage-only
fallback would not cover these failures. No six-object result in this batch.
Detection stability remains unresolved. Detailed evidence in the handoff
workspace: `outputs/rollback-v2.2.2-lev1-six-2026-11-19/REPORT.md`.
Original approval: after checking prior experiments,
owner explicitly resumed rollback to V2.2.2 (`4e69e5d7`) and six fresh Lev1
trials. Restore the exact V2.2.2 runtime/tests in a forward commit, preserve
current records and unrelated edits, pass the required publication gate, then
compare fresh OCR/Detection outcomes on the same source PDF. No separate
Detection/Membership repair. Records distinguish the previous V2.4 rebuild
from V2.2.2 plus reapplied
V2.2.3 changes, five fresh Lev1 trials on V2.4 (1,1,1,2,6), and six offline saved
production replays. The current batch is the first recorded six-fresh-trial
comparison on exact V2.2.2.
Starting production is V2.4 `551577c3`. Acceptance: published Core/wrapper
V2.2.2 pair, six retained fresh trials with exact one-object/six-View checks.
Production at completion was V2.2.2; the later owner-directed rollback above
now places production on V1.3.4. Subsequent gradual reapplication is the
owner's intended direction; select
the first isolated change after the benchmark, do not reapply everything now.

### Fresh Lev2 and Ada stability benchmark

OWNER-ACCEPTED CHECKPOINT, FRESH ADA CONTROLS 3/3 PASS, P0, V2.10, USER REQUEST,
2026-11-19. Owner reports several production trials look reasonably good and
requests a full checkpoint, then three fresh Ada trials. Preserve this version;
do not generalize acceptance to every input. Exact owner run IDs unknown.
Checkpoint record: notes/ESTIMATION_V2_10_ADA_LF1_NORMALIZATION_CHECKPOINT_2026_11_19.md.
Post-checkpoint: exactly three fresh Ada OCR/Detection trials passed3/3,
counts2,2,2; exact 02/03/05/07 and01/04/06/08, all8 Views/source rows each,
bbox IoU1.0. No runtime changes, new deploy, Naming/Calculation or app writes.
Complete evidence: /Users/qb/Documents/ChatGPT/Costerly/outputs/detection-ada-three-v2.10-20261119T200020Z/REPORT_RU.md and checkpoint fresh-ada-controls/.
Shared Ada/LF1 membership normalization expands legacy positive
group links to root-star pairs. Preserve complete original Membership payload,
all source rows, group assertions, derived-pair provenance and unresolved refs.
Explicit pairs retain roles; physical witnesses/printed sources do not become
members. Child edges retain one source identity, not extra independent proof.
Prompts, request schemas, images and title-block context unchanged.
Release 0df74a4f based on published 88df83cd, stopped auth 201cafeb excluded.
Exact-SHA GitHub UI release gate 44597565343 passed; protected publisher verified
mandatory active enforcement and advanced main. Railway ec3ece54-c7a9-4198-bd01-
82ec535a0406 Active. Actual app.costerly.ai Core and wrapper both match
estimation-v2.10-b20261119192039-membership-normalization-detection-v8.4.29.
Release checkout: /private/tmp/costerly-v1216-reapply.SWkBsY,
branch codex/ada-lf1-normalization-v2.10. Saved replays 40/40 expected checks,
38 correct partitions, two known semantic Ada errors unchanged. Legacy Ada
5/8 become exact2; all16 production positives and six current LF1 controls
retained. Five older LF1 inputs hit the same old render-contract incompatibility
on published V2.9 and candidate; no missing evidence invented. Prior focused
checks69 passed; existing broad UI callback static assertion fails on baseline
too, unchanged. Release local gate:406 unit checks/seven browser suites passed,
135.157s. Runtime normalizer hashes match the previously verified source.
Owner accepted retaining this production version; exact owner run IDs unknown.
The authorized post-checkpoint fresh Ada batch passed3/3, OCR/Detection only.
Verified deployment does not establish general Detection stability or login
retention. Evidence: handoff workspace outputs/
detection-multiway-normalization-20261119T184011Z/release-v2.10/
release-receipt.json, REPORT.md, github-gate.json, publication.log and replays/.

STOPPED BY OWNER, P0, 2026-11-19. Owner asked to close the experiment and
identify the first six-object outlier in the Labor V2 series: V2.2.3,
18 Nov 13:27 Israel, `run_21b848b935834be5b6ede44048564719`.
Stop audit found no remaining benchmark Python process; raw evidence remains
preserved. No further trials, implementation or rollback authorized by that
question. Original requested scope: run five fresh internal OCR + unchanged
Detection trials per file on production source `551577c3`, no app persistence,
Naming, Calculation or deployment. Controls from the protected V1.3.3 archive:
Lev2 SHA b69e132814531862c1abbf2ea3910e0221ab013dd2d0fb184400149d6ec02b1d,
one kitchen/four Views; Ada SHA
09dc963c8b7c9aa341085ae4dbc1bbd31be606ad9f94c95136ecdc646183d4b3,
two objects with exact View sets 1/4/6/8 and 2/3/5/7 (four Views each).
Check drawing correspondence and exact partition, not counts alone. Retain all
responses/failures and separate Discovery, Membership proof and compiler errors.
Owner prefers the small fallback over a broad authority rewrite; no runtime
repair approved in this benchmark. Artifacts in the handoff workspace:
`outputs/detection-v2.4-lev2-adda-five-2026-11-19/`.

### Deferred proposal: reuse existing Same-Sheet for incomplete proof coverage

DEFERRED, P0, 2026-11-19. Superseded for the current iteration by the owner-approved
V2.4 isometric attachment policy above. The Same-Sheet authority rewrite remains
unapproved. Original proposal follows for history only.
Propose a bounded fallback for an existing structurally valid Membership
hypothesis rejected solely for incomplete pair-local coverage. Retain the
existing minimum independent typed-pair requirement and all other validators.
For same-page technical Views only, accept that already proposed grouping when
the complete existing Same-Sheet matrix says `same` for every pair in the final
candidate group, including the union after any existing qualified-star
coalescence. Normalize IDs with the existing registry mapping. A missing,
uncertain, different, duplicate or invalid pair cannot supply fallback coverage.
Do not use transitive positive chains to invent groups, change render attachment,
repair explicit Membership separation, or extend cross-page authority. Preserve
Same-Sheet as its own evidence source in the existing audit; do not fabricate a
typed geometry fact from its free-text observation.
Read-only inspection confirms all 15 pairs are `same` in the V2.2.3 production
failure and V2.4 internal failures 4/5, with all six Views already present in
Membership hypotheses. This establishes predicate applicability, not an
implemented/replayed repair or acceptance on genuine multi-object documents.
Expected benefit: restore these proof-coverage splits without another model call
or additional model wait (both existing calls are already awaited). Main risk:
correlated false-positive Membership/Same-Sheet decisions can still merge items.
Before implementation acceptance, use saved positive and genuine multi-object,
contradictory, missing/uncertain-pair, render and cross-page controls offline.
No runtime code, model call, deployment or new product version in this proposal.

Owner follow-up, proposal discussion only: why ask Membership to repeat pair
proofs already returned by Same-Sheet? Preferred design direction is one source
of same-page technical pair decisions: consume existing Same-Sheet results
directly and remove the duplicate same-page proof obligation from Membership.
Keep document-level grouping/cross-page work and presentation attachment scoped
separately. This supersedes the fallback as the agent's design recommendation,
not as an approved implementation. Define how conflicting/non-transitive pair
decisions affect grouping before changing the contract; a positive chain alone
cannot establish a group containing a `different` pair. No extra provider calls.
Runtime/request/schema changes remain unapproved; existing Detection freeze holds.

### Cancelled proposal: extra proof-verification stage

CANCELLED BY OWNER, 2026-11-19. Extra verification stages/model passes were
explicitly rejected because the cycle is already overloaded. Keep the current
Detection/Membership freeze. Continue diagnosis using existing outputs and code;
explain the established split mechanism separately from the unproven Labor V2
recurrence trigger. The original agent proposal below is retained as history,
not an active implementation plan.

Original diagnostic trigger proposal: a hypothesis
is rejected for incomplete pair-local coverage, its members are split by final
fallback components, and independent Same-Sheet same decisions cross those
components. Compare IDs through the existing normalization mapping. This is a
diagnostic signal, not authority to merge. An offline proposal flags all three
known failures among twelve source-SHA-verified Lev1 cases and none of the nine
successful Lev1 cases. Specificity on genuine multi-object documents is UNKNOWN.
Evidence: `outputs/provider-timings-v2.4/proposed-consistency-check.json` in the
handoff workspace. Older same-name history is exploratory, not a verified oracle.

Rejected local prototype (history): preserve current grouping/proof rules
and fixed View inventory; on this signal request one bounded image-based check
of the missing pair evidence, then rerun existing validation/compilation with
only accepted evidence. Normal complete responses incur no extra model call.
Trade-off: one additional request/latency/cost on flagged responses. Existing
offline controls show one valid added proof resolves both recent 2/6 fixtures;
merging before coverage alone resolves only the 2-object case. Never infer a
merge from positive Same-Sheet votes alone or hard-code a target object count.
Acceptance must include both saved failures and genuine multi-object controls.
Unresolved-after-recheck behavior requires an owner decision before production.
No runtime/proof rule modification, model call or deployment performed for this
proposal; current production remains the timing-only V2.4 release.

### Completed V2.4 timing audit

COMPLETED, VERIFIED 2026-11-19, USER AUTHORIZED, V2.4: retain independent
Membership and Same-Sheet request start/end, request ID and existing stream
metrics, then run Lev1 in the Railway Streamlit process and compare watcher
warning timestamps. Detection/Membership logic, requests and concurrency frozen.
Implementation adds only `request_timing` to existing Membership attempt
summaries and Same-Sheet audit. Six saved production replays retain identical
request bodies and partitions. Regression verifies the earlier Membership end
survives the later Same-Sheet aggregate finish. Full local gate passed (368
checks/five browser suites, 124.831s). CI run 44354547621 timed out on unchanged
Profile tab navigation. Same-code full retry passed on runtime `551577c3`
(CI run 44355439566); published via the protected publisher. Railway deployment
3d6a4751-5189-49ac-8f3f-ca0b82e73434 succeeded 17:16:39 UTC. New-container
authenticated Upload/App Ready observed with the V2.4 marker. Owner subsequently
uploaded Lev1. Fresh production `run_a9fdd6eb70bc49e380a0192c2d6f984d` matches the
protected PDF SHA and returns one object/six Views/fifteen pair decisions.
19 Nov Israel: Membership 00:45:22.693-00:45:39.674 (16.980s), Same-Sheet
00:45:22.688-00:45:46.588 (23.900s). Independent request IDs/timestamps are
persisted. First retained watcher warning 00:45:51.890, 12.216s/5.302s after
the respective replies. Expanded logs contain 55 warnings and no Load more;
none falls in either request window. One server session, no wrapper reload in
the inspected window. Later Railway dropped 3331 messages. This verifies
request timing and retained-warning correlation, not the full watcher scan CPU
interval or the release-level cause of the old split. That root-cause objective
remains open and Membership frozen. No runtime/config/deploy change or extra
model call during this inspection. Evidence:
`outputs/provider-timings-v2.4/live-2026-11-19/REPORT.md` in the handoff workspace.

## Ordinary Detection dimension membership, V8.4.13

ACTIVE, P0. Verify repeat Upload stability and remaining Floor 06 splits.
Both fresh V8.4.26 owner Uploads reached File Review with all sheets
covered. Floor 07 published nine objects with P11.V1/V2/V3 together.
Floor 06 published 17 objects, with four on P03 and two on P14. The
P04/P13 object splits from the V8.4.25 witness are absent in this fresh
run. On fixed V8.4.25 evidence, V8.4.26 preserves all 20 Floor 06 groups
and joins the three P11 Views on Floor 07. Preserve the fresh Floor 07
P11 membership and verify both floors over repeated Uploads. See the
[V8.4.26 checkpoint](DETECTION_V8_4_26_PRODUCTION_CHECKPOINT_2026_11_12.md).

ACTIVE, P0. Recover outer dimension labels and evidence-backed joins on the
same sheet. The final-policy replay passed P06, P10, and P13 on Floor 06
and preserved the 10-group Floor 07 control. Production Floor 06 run
`run_dce43f565ef64a47b1965bd71f97a101` published the owner-reported 13
objects. Keep the exact witness. Verify individual View coverage on
P03–P08 and retain the evidence for any incorrect merges.
V8.4.21 Floor 06 isolated role classification changes on P03/P07 and weak
cross-package links on P13. Use the split-sheet diagnosis in the Detection
benchmark to check each case against its historical witness.
Track evidence and any incorrect merges in
`notes/DETECTION_V8_4_13_DIMENSION_MEMBERSHIP_2026_11_10.md`.

VERIFIED, P0. V8.4.19 require a document-level vote
before inferring millimeters. The owner approved a strict share above 10%
for unmarked values above 600. Count at least two independent label positions
and retain explicit document units. Floor 07 production
`run_613ee950a7e84d23a02608323ed1349b` recovers from 23 to 13 groups with
the new inference and unchanged View inventory and membership evidence.
Fresh full Floor 07 Upload saved 9 names and retained complete page
coverage. The separate title-block evidence classification draft remains
pending.

VERIFIED ON FLOOR 07 PRODUCTION, P0. Remove the native PDF worker startup stall. Floor 07 production
`run_d0c489bd78ce44c18f0c79db004a0274` received all 11 Mistral pages, but the
native PDF worker did not return within 45 seconds. The compiler received
zero dimension occurrences and published 17 objects. Restoring the identical
file's native text with the same Views and membership evidence yielded 10
groups. V8.4.20 adds launch, read and transfer marks to the existing OCR
usage event. Owner run `run_9b2068aee6dc4415a00bf6c8e009f941` verified
all three marks in production. All 11 pages and 969 text spans completed
with exit code 0. V8.4.21 owner run
`run_35b253130e314e7fb9a19ace46ef8d31` timed out with only `parent_started`
and no child progress. V8.4.22 replaces fork with a fresh interpreter.
The threaded reproduction and fresh local OCR passed, including all 969
Floor 07 spans and the N76B P11 attachment. Owner production run
`run_9c7cecadb23648eaa5505209540e8819` returned all 969 spans from 11 pages
and exited with code 0 after 6.718 seconds.
Passing coordinate OCR into the compiler when native data is unavailable
and retaining native text after a later graphics failure remain separate
follow-ups.

PENDING, P1. Preserve complete dimension chains in the evidence envelope
when the chain has a unique View owner. In the Floor 07 production
witness, N60's 248 is already owned by V1 and V3, and N76B's 345 is
owned by V2 and V3. N76B V3 loses eight native 3 labels from its outer
chain under the halo's minimum value of 20. Verify full chain ownership
without admitting neighboring View or title-block dimensions. Do not
change the physical core bounds.

CHECKPOINT, P1. V8.4.17 native dimension chains.
N57 P04.V5 and V6 score 49 instead of 14 because the tick-bounded 22 and
88 spans match the printed 110 along the same axis. The frozen N57 compiler
replay changes two groups to one without changing the dominant-page rule.
The exact V8.4.16 Registry replays preserve the Floor 06 and Floor 07
partitions. Negative tests cover missing ticks, separate lines, different
axes, competing Views, and double counting. Production run
`run_52135628283f4164882efb9c3be04158` confirmed the N57 join. The accepted
checkpoint tag points to `b159eca`, with the touching-label false bonus
tracked separately below.

PENDING, P1. Reject a chain total when its label crosses a dimension tick.
V8.4.17 Floor 07 production N57 P04.V4's native text joined 10 and 2 into
102. The label centre was inside the 10 span, while the label crossed its
upper tick. The short adjacent 2 span was filtered before isolation was
checked. The false P04.V1/V4 witness raised 65 to 90 and did not change
membership. Preserve native tick boundaries for short adjacent spans and
verify complete label placement. Use the real 102 false positive and the
valid 22 + 88 = 110 witness as separate controls.

ACTIVE, P1. Make ordinary Detection repeatable across independent runs.
The baseline is `detection-v8.4.22-before-supporting-views-checkpoint-2026-11-11`.
The owner requested a general solution across documents. Measure stability
at the View boundaries, role classifications, accepted links, and final
membership. A repeated object count alone is insufficient. Start with
controlled replays that fix OCR and Views to isolate Membership, then
repeat Discovery on the same OCR to measure upstream variation. Use mixed
documents with both valid joins and distinct objects that share dimensions.

Owner direction. Evaluate whether each technical View is primary or
supporting before Membership. Consider the occupied pixels within the
View, its extent relative to the sheet, linework, and the amount of local
dimension and text evidence. Evaluate a lower attachment requirement for
supporting Views with a plausible destination. Preserve same-sheet
all-pairs comparison and test standalone items that happen to be simple,
as well as true supporting Views. The earlier proposal based on one exact
overall match and an 85-point cutoff was rejected as too case-specific.

Read-only audit. Detection computes core area relative to the sheet for
floor-plan classification. Pixel occupancy is measured on the whole sheet.
View packages provide owned facts and Fingerprint counts distinct dimension
positions. Ordinary Membership has no View-level information measure.
An offline sample of 22 saved core rectangles from Adda, Lev 1, Lev 2 and
Page 23 at 144 and 200 DPI showed that small area and low pixel occupancy
describe different properties. The reference labels cover technical and
render roles and object membership. Primary versus supporting labels remain
to be reviewed.

REJECTED. V8.4.23 registered full extents for the first supporting
View link. The ordinary route compares foreground occupancy, core depth
across the dimension axis, and owned dimension positions. A native
tick-bounded extent or measured chain must match a single primary View
on the same sheet without a competing or contradictory measurement.
Saved V8.4.22 Floor 07 evidence restores the three-View P11 package at
the original 87.5-point first link. Both Floor 06 replay partitions are
identical to their original results. Fresh local Uploads completed with
13 named objects on Floor 06 and 9 on Floor 07. Both exact partitions
replay with the rule enabled and disabled. The first production Upload,
`run_dec2d75b92b845bc873b65f969664514`, published nine objects after
Discovery emitted one broad View per working sheet. The compiler had
zero same-page pairs, so the first-link check is inconclusive. The owner
closed the experiment and requested the V8.4.22 production rollback.
The Discovery failure and per-sheet evidence are recorded in the
Detection benchmark.

Make strong same-sheet dimension links less dependent on variable model
evidence. N60 V1/V3 scored 100 with identical features in
the V8.4.13 nine-object witness and V8.4.14 production. The former joined
through V2/V3 topology and geometry evidence; the latter had no accepted
initial link. The V8.4.17 production replay found a late V1/V2 proof
added after batch expansion. Passing the same proof to the primary
compiler joins V3 through the existing 79.075-point V2/V3 edge.
V8.4.20 had topology evidence in the primary review and joined all three.
In the V8.4.22 local Floor 07 run, N60 had four Views and no accepted
semantic links. V1/V4 reached 100, but all four Views stayed separate.
Evaluate reusing bounded same-page expansion after late proof. P06's 375
plus the ordered 64/61 spans is a positive control. An independent pair
sharing one major dimension is a negative control.

VERIFIED ON SAVED EVIDENCE, P1. V8.4.21 one-position short Fingerprint.
The existing 2% tolerance covers N76B's 349-to-345 match at 1.15% error.
The large one-position match receives a contextual bonus only when two
independent source measurements support one previously confirmed same-sheet
package. The production evidence replay attaches the plan at 40, keeps
nine objects, and preserves other sheet partitions. The fresh Floor 06
run published 17 objects with identical V8.4.20 and V8.4.21 compiler
partitions on its saved evidence. A fresh Floor 07 upload met the object
count range, but P11 had no compiler dimensions after the native PDF
worker launch timeout. V8.4.22 local run `run_d250b8fb7f0d4304aa624c608b6bc63e`
attached V1 at 40 and published all three P11 Views together. Production
run `run_9c7cecadb23648eaa5505209540e8819` had the dimensions but split
V2/V3 at 87.5 after invalid compound citations removed its semantic proof.
Use this as a regression example for the general repeatability work.
The fixed-input counterfactual restores the prior pair proof and attaches
V1 at 40.

VERIFIED ON SAVED EVIDENCE, P1. V8.4.18 supporting singleton publication.
An unattached supporting plan or technical detail remains in Membership and
its audit, but does not create a product. Attached Views and independent
fabrication drawings stay publishable. The N76B production replay excludes
only P11.V1, retains V2/V3, and preserves 35 points for the unaccepted link.
Fresh verification is recorded in the Detection benchmark.

VERIFIED IN ISOLATION, P0. V8.4.16 ordinary Discovery and File Review publication.
The V8.4.13 Floor 07 trace `bfdcfcb6-c2e4-4be0-ad1b-fa0865a84b83` omitted a
coverage row. The V8.4.14 Floor 06 trace `41e7a588-4154-41c1-8efc-9994bf0c3716`
yielded no text in the first of three batches. The original replies were
unavailable. Both failure shapes reproduce at the application boundary.
Live controlled checks confirm adaptive thinking can exhaust the output
budget of the first batch, and a required per-page list of Island IDs
improves recall over boolean acknowledgments. The candidate uses both
findings at unchanged limits and logs provider stop reasons and block types.

The candidate checks completeness before Membership and File Review.
Existing bounded recovery distinguishes inspected empty pages from
unverified pages. Failed recovery cannot publish a partial result. The 415
selected tests passed, including unavailable text, omitted coverage, timeout,
source contradictions, and historical partial review. Final fresh Upload
confirmed 15/15 pages on Floor 06 and 11/11 on Floor 07 without recovery.

PENDING, P0. Verify Floor 06 at normal OCR concurrency on production.
V8.4.17 shipped the V8.4.16 Discovery checkpoint plus native dimension chains.
Three standard attempts hit Mistral write timeouts. With one worker in the
harness, all 15 pages completed fresh OCR and Detection published 26 objects
with 26 names. The earlier 13-object production witness remains the grouping
comparison. Keep grouping work in its existing workstream. See the benchmark
for final runs, timing, and comparison artifacts.

## Production Detection V8.4.11 recovery

ACTIVE, P0, verify the owner's Upload and Processing experience on HSL 06/07.
Production HSL 06 sent eleven known-render `no_match` rows with blank witnesses.
They are now audited abstentions. Positive attachment still requires evidence.
The owner confirmed a completed production Floor 06 run with 52 objects.
The incident trace shows browser timeout at about 18 seconds and Processing
worker start 36 seconds after selection. The Upload hotfix keeps the pending
shell through the observed delay and resumes the same timer on late
confirmation. The owner's live timer and Floor 07 checks remain open.

A presentation render is supporting evidence for a technical object. The
owner confirmed that a render with no proven technical owner must remain
outside File Review object counts. Keep render role classification and
render attachment accuracy distinct from that publication rule.
ACTIVE, P0. Recover evidence-backed ordinary render attachment. In
V8.4.26 Floor 06 P03, V11/V12 had no dedicated attachment to the V9
elevation and V1 was incorrectly retained as a technical section.
Preserve the archived same-sheet review that attached the matching
crops using triangular shelf supports as evidence. Use the
[V8.4.26 checkpoint](DETECTION_V8_4_26_PRODUCTION_CHECKPOINT_2026_11_12.md)
to compare candidates on fixed Views. The first candidate reviewed unresolved
renders against same-sheet technical crops after ordinary Haiku
technical recovery. An invalid primary attachment for a known render
remains unresolved and is eligible for focused review. Verify actual
crop matches, exclusion of unresolved renders and preservation of the
technical partition. The first candidate recovered zero links.
The current experiment corrects witnessed drawing/render role errors before
Membership and compares renders against technical crops on the same
sheet on the first attachment attempt. A second request requires a
tighter technical crop or a smaller set of renders whose first reply
supplied no decision or visual witness. The fixed Floor 06 input
produced four initial links and one link from a tighter crop. The
focused check left P03.V10/V11 unresolved with a visual witness.
Verify repeatability on fresh Discovery.
A fresh Floor 07 run requires explicit permission for its private PDF
and derived crops to reach the OCR and vision providers. The archived
Floor 07 Detection replay preserves the V8.4.26 partition with a
simulated role-review abstention.

V8.4.10 audits omitted ordinary-route render decisions as unresolved
without aborting technical grouping. An omitted row supplies no
attachment evidence. Floor 06 P04 in
`run_6bf38c6017d046ffa0c2906bbe1ddf97` mislabeled the render as technical
and the plan as a render. Verify role correction with the actual image
and plan and protect the verified P04 elevation link.
The Floor 07 V8.4.19 fresh witness
`run_b1e959a508c243e6bf935a1125c0e674` classified dimensioned elevation P11.V2
as a render and omitted it as unattached. Visual inspection of the source
crop confirms an orthographic drawing. The exact V8.4.18 unit-rule replay
preserves the omission, so this is a role-classification witness independent
of the threshold change. Verify the elevation remains object evidence and
the neighboring unattached technical detail still follows its own policy.

ACTIVE, P0, recover evidence-backed ordinary Membership on HSL Floor 06.
Production run `run_24f9ed47537c41758129081ddda9e60a` had 62 Views,
155 required same-sheet comparisons, two supplied and accepted hypotheses,
and 50 singleton groups. A fixed-input replay reproduced all 52 groups.
Changing only the unit to centimeters raised strong technical comparisons
from 3 to 49 and preserved the partition. Treat unit inference as a separate
evidence defect. Test pair-local review of omitted same-page links with the
fixed Views and Q, checking both correct joins and independent objects.

Fresh production Floor 06 run `run_6f5b804b71a945b0936ef731a11bb959` retained
62 Views in 32 groups, including 19 singletons. There were no accepted
render attachments. The unit heuristic inferred millimeters from an invalid
13-digit reading and a numeric label assigned to a render. The fixed-input
compiler replay reproduced the exact production partition. Varying only
millimeters to centimeters changed the number of strong technical pairs
from 3 to 45 and the partition from 32 to 22 groups. The new unit policy
inferred centimeters from the fixed production Views and reproduced the
22-group result, including all seven Views of the P07 assembly. The
accepted 10-group Floor 07 replay remained exact. With the saved production
OCR and fresh model calls, Floor 06 run `run_7e10798785754017bc8e00e829ddd554`
retained 58 Views across all 13 technical sheets in 22 groups and kept all
seven P07 Views together. A preceding attempt with the same OCR lost P05
and P06 in Discovery and reported a replay error. Verify fresh Upload and
review the remaining Floor 06 partitions against the source drawings.
Production run `run_b00f70fe709d4ed884bf5a15ff3abbbc` retained 62 Views
on all 13 technical sheets, with 23 groups and 11 singletons. The effective
unit was centimeters. P04.V3/P04.V4 and P06.V1/P06.V2 still split at a
Fingerprint score of 100. V8.4.10 preserves directly cited same-sheet
pair evidence from an accepted hypothesis, including pairs that omit the
hypothesis root. It also accepts an exact rare total corroborated by an
independently sourced, aligned repeated dimension chain in both Views.
The exact saved split pairs now pass the compiler. Two fresh cycles
joined both target pairs. One exposed a sheet identifier admitted by a
dimension halo, which flipped bare-unit inference back to millimeters.
V8.4.10 retains halo readings in Fingerprint but excludes them from
document unit inference. Continue checking remaining group boundaries.

The accepted Floor 07 recovery is wired into regular Upload. The frozen
inputs reproduce 10 groups and all 33 Views. Fresh pre-release runs
returned 11 groups on Floor 07 and 39 on Floor 06. Track the additional
P04 singleton and owner verification after deployment.

Production Floor 07 run `run_2964d6fe13874ede95d64d1c809a9726` retained
33 Views in 12 groups. P04 grouped correctly. The three P05 Views
remained separate and P11 retained the two-group split. V8.4.10 retained
the accepted 10-group fixed-input partition. Fresh full cycles returned
11, 13, and 11 groups. In the final run, P05 grouped correctly and
Conflict Resolver admitted a fragment of the P07 title block as a
standalone technical View. This is a role admission witness, separate
from dimension-based Membership. V8.4.11 completed a fresh upload with
34 Views and 13 objects. Recheck the P05 and P11 split and the independent
P07 title-block admission against the accepted 10-object partition.
Keep these separate from the now-verified Discovery JSON repair.

VERIFIED, P0, restore Discovery coverage on Floor 06 Upload.
Fresh production run `run_6f5b804b71a945b0936ef731a11bb959` completed
Discovery in two batches and retained 62 Views across all 13 technical
sheets. Keep grouping under the separate Membership item above.

ACTIVE, P0, investigate intermittent HSL source coverage.
A V8.4.10 verification run kept only a presentation render from Floor 06
P03 despite receiving 11 Candidate Regions on that sheet. A separate
full run recovered technical views on every sheet. On a later verification
attempt, Mistral timed out on both HSL files and the source-degraded
inventory returned incomplete JSON. Preserve the normal OCR route and
diagnose fallback output budgets separately. V8.4.11 adds a bounded
review of ordinary Discovery pages with missing technical coverage. It
selects the saved P05–P07 incident before Membership and preserves the
original output limits. Track any remaining fresh-run page omissions
separately from provider OCR timeouts. Fresh V8.4.11 verification kept
6, 3, and 7 Views on Floor 06 P05–P07. Membership split P07 into seven
objects in that run; a separate run with saved OCR kept P07 together.
Keep the remaining grouping work under the ordinary Membership item.

VERIFIED IN LIVE DISCOVERY, P0, remove the Haiku 5.5 adaptive-thinking
budget regression from ordinary Discovery. At an unchanged 12,288-token
ceiling, a controlled Floor 07 request reproduced the invalid JSON with
thinking and produced complete JSON at 8,304 output tokens without it.
The first pass of multi-batch Discovery and other stages retain their
prior settings. See the V8.4.11
entry in `notes/DETECTION_BENCHMARK.md`.

PENDING LIVE VERIFY, P1, make deferred Naming robust to truncated model JSON.
The model output budget now scales with the locked object count. Only
a provider-confirmed output limit on an incomplete response allows one
retry. The provider stop reason and per-attempt usage are recorded.
Read-only verification rebuilt both prior HSL Naming inputs. Floor 06
returned 32 of 32 names at its initial budget. Floor 07 returned 12 of 12
names after one bounded retry. The subsequent production Floor 06 run
validated and wrote all 23 names on its first call. Fresh production
Floor 07 Naming remains to be verified.

PENDING, P1, isolate cold-start screen latency with a matched browser build.
The incident used an older wrapper and showed fallback reveal before initial
Core login readiness. Compare fresh traces with the verified release before
changing cross-screen timing or recovery.
Additional V1.3.3 witness, 2026-11-17: accepted Profile trace
`03488eac-540f-4531-9988-e56143bca865` starts at 21:11:58 UTC. The wrapper
records `browser.app_ready_timeout` and fallback `browser.app_reveal` at
21:12:06.507 UTC, then completes 12 transitions with no transition failure.
Preserve the initial fallback separately from the accepted Profile tab flow.
Its cause remains unknown; no startup fix was attempted in the checkpoint.

PENDING LIVE VERIFY, V6.57, P0, ordinary Discovery output envelope:

The 2026-10-27 HSL failure reached the existing 8,192-token Discovery ceiling
while emitting valid JSON fields, then stopped inside `page_coverage`. The
nearest successful HSL Discovery had the same route, 1,073 source facts,
37 Candidate Regions, 11 page images, 86,995 input tokens and 123,572
context characters, but returned 7,451 output tokens. This is an intermittent
response-expansion boundary, not evidence that Fusion, routing or page recall
changed. Owner approved a minimal repair: keep the same ordinary Discovery
contract, make its output ceiling deterministic from Candidate Region count,
and make its existing reasons/descriptions explicitly compact. Do not add a
general JSON retry, change models, routing, Fusion, Membership Review,
Evidence ownership or accepted object boundaries. Verify focused Discovery
schema, prompt and call-budget tests before deployment, then run the protected
HSL benchmark.

HSL budget witness passed on `run_99b433940dcc4fd9abbe0587dc56fb12`: one
ordinary Discovery call selected 12,288 tokens for 37 Candidate Regions and
used 7,464 without a retry or JSON failure. This confirms the capacity repair,
not lower cost, lower output volume or object-boundary quality. Preserve its
ledger in the V6.58 checkpoint and audit its nine-object evidence separately
before accepting any Detection-quality conclusion.

Do not infer that a Detection response failure is a progress-bar fault. Add a
safe request-content digest to future Discovery diagnostics before attributing
any remaining output variation to provider behaviour; never store raw document
content in the ledger.

CHECKPOINT, V6.58, P0, Processing progress root-cause:
The progress bar must have one visible bar, begin at zero, never reset or move
backward, advance continuously before Fusion, recalibrate only forward from
real stage signals, and reach File Review without a completed-bar grey delay.

V6.58 investigation: the server replaces the Processing stage subtree on each
stage signal. Its newly-created fill starts at the server floor, while the
browser controller restores its higher in-memory value on the following tick.
That produces a visible backward flash. A legacy upload-shell controller can
also survive a Streamlit deployment in the parent browser document and remove
the persistent shell when the server marker appears. The approved repair is a
one-time V6.58 browser-runtime reset, one persistent client-visible shell for
the whole lap, and server markup used only as stage and forecast data. The
server may move the floor forward, never backward. Before Fusion, movement is
zero-origin and page-shaped without a hard cap. Keep Detection, provider calls,
router, Fusion, Evidence and File Review data unchanged. Verify focused tests,
then require a live HSL interaction check before accepting the UI result.

ACTIVE, V6.59, P0, File Review handoff visual isolation:
The V6.58 owner-run HSL interaction accepted Processing pacing but showed one
brief frame where the outgoing upload shell and incoming File Review screen
were composited together. Trace the transition shell's removal and the File
Review styled-ready signal. Repair only that handoff, without changing the
accepted V6.58 progress controller, forecast, Detection cycle, File Review
data readiness, routes or provider calls. Acceptance: no overlap and no blank
or grey delay between a completed bar and the fully rendered File Review.

Diagnosis update, 2026-10-27: the persistent Processing runtime already has
`reportFileReviewStyled()`, but nothing calls it when the terminal Processing
stage is rendered. The mutation observer therefore removes the shell as soon
as it sees the raw File Review marker, before the card and navigation controls
have painted. V6.59 must arm `processing_to_file_review` from the explicit
`data-processing-complete` stage and release only after the existing styled
predicate, with two animation frames. It also starts the existing process-wide
Mistral HTTP warm-up while an authenticated user is still on File Review,
Objects, Account, Projects, or Admin. This warm-up is non-blocking and does
not change Detection or Upload rendering correctness.

Regression found immediately after deployment: the temporary V6.58 browser
runtime migration forced `parentWindow.location.reload()` on first Upload.
Its production timeline produced an 8-second grey fallback and duplicate auth
reruns before Upload became usable. This is a client-shell failure, not a
Detection delay. Remove the forced reload entirely. Existing runtimes may
upgrade only on an ordinary browser refresh or a new tab, never as a result of
New Estimate or file selection.

Diagnosis update, 2026-10-28: the one-page `Стеишен и поддон.pdf` run reached
Detection completion in 21.514 s, but the client kept a hard `1.15%/s` cap
after Fusion. The bar could therefore show only about 25-30% when the real
result was ready. The terminal transition then released after a stale generic
File Review DOM predicate, leaving a measured 3.434 s handoff. V6.60 must
retain forecast pacing plus real stage floors, remove the false cap, use a
bounded finishing segment under the shell, and release only after the target
File Review marker carries the exact completed `run_id`. The header's `Last
Estimate` route must use the latest succeeded `rfq_processing_cycle`, not
`rfq_estimates`, because a File Review exists before Continue creates an
estimate shell. Preserve Detection, OCR, route selection, Fusion, objects and
Evidence unchanged. Live acceptance: a short one-page run reaches 100% before
the matching File Review appears, with no blank frame or backward movement;
`New Estimate → Last Estimate` reopens that most recently completed Detection
run.

ACTIVE, V6.61, P0, short-file pacing and immediate Last Estimate:
The V6.60 cap removal was necessary but insufficient. Its cold stage model
still budgeted a one-page file as roughly 40 seconds, and forecast pace could
cross unfinished stage ranges. The result was an initially slow bar followed
by a large final catch-up. V6.61 keeps all Detection work unchanged, lowers
only transparent cold-start work-unit timings, and combines continuous forecast
pace with exact stage floors and per-stage ceilings. Before Fusion, page count
sets a faster zero-origin preparation curve for a one-page file. Each actual
stage signal may move progress forward, never backward; its unfinished range
limits the forecast so later work cannot be displayed early. Preserve the
latest completed File Review payload in the browser-session cache across
`New Estimate`, and update the header route immediately when that run completes.
Acceptance: a short ordinary file makes steady progress into the 85-90% range
before its terminal handoff, does not jump from a low percentage to completion,
and `Last Estimate` returns the same completed review from cache without a
multi-second grey load. Detection, OCR, Fusion, router, objects, Evidence,
Naming, Preview and provider calls are protected.

CHECKPOINT, V6.67, P0, mandatory post-Discovery same-page full-criteria comparison:
Base: owner-accepted V6.63, with all subsequent V6.64-V6.66 Fusion, bbox,
halo, scoring, routing and classification experiments excluded. After Discovery
has fixed retained `object_evidence` Islands, build the exact unordered pair
set independently for each page and require Membership Review to inspect every
pair against identifier, topology, geometry, dimensions and construction. The
new queue is comparison-only, not merge evidence, and never creates cross-page
all-to-all work. Preserve V6.63's Dimension scoring, Candidate Q cross-page
behaviour, Mistral anchors, routers, File Review, Naming and quantity policy.
Acceptance met for the pairing mechanism: the review handoff and audit prove
an exhaustive pair set for each page's retained Object Evidence inventory; every
queue pair is subject to the five-criterion review contract; no document-context
or discarded floor-plan group enters the queue. Floor 06 live verification
returned 15 packages from 49 retained final Views and 125 required same-page
pairs. This checkpoint protects the queue only. It is not final Floor 06
quality acceptance because P09/P10/P11/P14 exposed the separate false
`floor_plan` exclusion defect, recorded as V6.68 below.

INVALID EXPERIMENT, V6.68, P0, floor-plan classification gate:
The downstream soft gate was coupled with a Discovery prompt rewrite. On the
Floor 06 live run, the model returned a materially weaker semantic evidence
set and the deterministic merge gate produced 39 packages instead of the V6.67
run's 15. Do not use V6.68 as a checkpoint or as the base for further work.

ACTIVE, V6.69, P0, isolated floor-plan soft gate:
Base: exact V6.67 Discovery prompt and same-page Review checkpoint. Apply only
the deterministic downstream soft gate: retain a technical Island classified
as `object_evidence` even when its neutral `representation_kind` is
`floor_plan`; discard only confirmed `document_context`. Keep V6.67's prompt,
same-page queue, Candidate Q cross-page selection, Dimension scoring, router,
Naming, quantity and preview policy byte-for-byte unchanged. Acceptance: a
genuine whole-level plan remains `document_context`, technical object views
mislabelled `floor_plan` survive, and Floor 06 retains V6.67-grade merge
behaviour rather than reproducing V6.68's split into 39 packages.

ACTIVE EXPERIMENT, V6.73, P0, page-scale guard for forced floor-plan demotion:
Base: V6.72 rollback, which restores the V6.69 code path. No Discovery prompt,
Fusion recall, BBox, Halo, candidate queue, Dimension score, router, Naming or
merge-contract change. Keep the existing plan-like semantic cue, but force an
`object_evidence` Island to `document_context` only when it is the sole raw
Island on that page or its physical `core_bbox` covers at least 75 percent of
the measured Fusion page frame. The wider evidence envelope is explicitly not
used for this test. Acceptance: a whole-page architectural layout is still
discarded; a bounded object plan on a multi-Island page remains Object Evidence;
Floor 06 live run changes only this classification outcome, not recall or Q.

ACTIVE BASELINE, V8.4, P0, exact protected V7.14 runtime:
Base: protected `detection-v7.14-conflict-membership-2026-10-30` (`39eb723`).
No functional Detection change: Discovery, Candidate Regions, Conflict Resolver,
Membership, render handling, dimension ownership, router, Naming and UI remain
byte-for-byte V7.14. Only the persisted telemetry label is
`detection_v8_4_exact_v7_14_baseline`, so the next run is auditable as V8.4.
Acceptance: same V7.14 behavior, including its known one extra floor-plan
package if it occurs; no V8.x floor-plan exclusion experiment is active.

COMPLETED, V8.4.1, P0, Page 23 presentation and terminal Processing error:
Base: V8.4 exact V7.14 Detection runtime. Scope is deliberately outside
Discovery, Candidate Regions, Conflict Resolver, Membership, router and object
assembly. First, source-degraded native-graphic Registry output receives a
one-use, post-Registry bbox transport only while materializing File Review
previews, so Page 23's locked three objects can produce them. The original
route payload remains unchanged for Naming.
Second, a failed processing worker marks the current stage as terminal, stops
the client timer and reveals the recoverable File Review error instead of
leaving a stale progress shell. Acceptance: Page 23 retains exactly three
objects and exposes presentation bboxes, while a forced Detection validation
failure visibly stops Processing and presents its actual error.

ACTIVE, V8.4.2, P0, bounded Cabinet render-decision normalization:
Base: V8.4.1 (`59177dc`). The V7.11 adapter remains strict for actual
`presentation_render` Views: every actual render still requires exactly one
valid decision, and unknown IDs, duplicate rows, attachments from a non-render,
unresolved non-render rows, malformed rows, and incomplete render coverage still
fail. Only a known Object Evidence View that is not a `presentation_render` may
be ignored when the model emits a semantically inert `no_match` row with no
technical target and evidence type `none`; that ignored row stays in the audit.
No prompt, Discovery, Candidate Region, Conflict Resolver, router, Membership,
object assembly, Naming, UI or Page 23 logic changes. Acceptance: the Cabinet
run reaches Registry and preserves its historical one-object P1-P6 package,
while the audit records the ignored material-sample row.

COMPLETED AND OWNER-VERIFIED, V8.4.5, P0, global batched assembly scope:
`4c9ff38` restores the pre-existing V6.11 document-scope observation only
after V6.41 has merged every Discovery batch into one fixed Object Evidence
inventory. It runs only for a non-anchor `assembly_set` with active V6.41
batching, sends only fixed Object Evidence crops and bounded local facts, and
returns only the established scope schema. Existing V6.11 validation and the
existing V6.26 compiler remain the sole authority for document-wide
compilation. Candidate Regions, Discovery Islands, classifications, Conflict
Resolver, Membership, render decisions, dimensions, router, Naming, previews
and UI are unchanged. Missing crops, provider failure, invalid JSON or an
unknown Island fail closed to the prior ordinary scope without stopping the
cycle. Targeted Detection suite: 153 passed. The owner reran
`24-215. Кухня. СБ.pdf` and confirmed one final commercial object. Protected
tag: `detection-v8.4.5-global-batched-assembly-scope-production-2026-11-01`.
Before widening Estimation behaviour, audit that successful run's persisted
single object, `estimation_input_v4`, OCR event and private source-page
artifacts read-only. Full record:
`notes/DETECTION_V8_4_5_GLOBAL_BATCHED_ASSEMBLY_SCOPE_CHECKPOINT_2026_11_01.md`.

COMPLETED AND DEPLOYED, V8.4.6, P0, Candidate Region exception type contract:
Base: owner-verified V8.4.5 (`4c9ff38`). Lev 2 exposed a Discovery response
that put OCR Source Fact `SF00001` in `candidate_region_exceptions`, which
accepts only Candidate Region `CR-...` IDs. V8.4.6 binds each Discovery
Structured Output schema to the actual Candidate Region inventory, repeats
that binding per V6.41 batch, explicitly disambiguates `CR` from `SF` in the
prompt, and validates the response before Conflict Resolver or Membership.
It does not alter Fusion candidate generation, Island boundaries,
classifications, conflict decisions, Membership, object assembly, Naming,
Estimation, material selection or UI behavior. Acceptance: a fresh production
Lev 2 run completes past Discovery without the exception validation error, and
the protected V8.4.5 assembly-scope route remains intact. Record:
`notes/DETECTION_V8_4_6_CANDIDATE_EXCEPTION_CONTRACT_2026_11_05.md`.

DEPLOYED, P0, V8.4.7, Ada star-hypothesis Membership repair, pending fresh Lev 2 product acceptance:
Base: deployed V8.4.6 (`cc96bc0`). The fresh Lev 2 run correctly identified
two independently proved relationships from one plan View, but V5.6's
exclusive `object_hypotheses` rule accepted the first pair and rejected the
second as `object_hypothesis_overlaps`. The result was one Kitchen plus a
spurious separate Wall cabinet. For the existing V6.37 Ada route only, retain
an overlapping Membership proposal only when its whole overlap component has
at least one common anchor View. After every member hypothesis has accepted
pair-local typed evidence, compile the complete star as one proof component.
A shared View is never merge evidence by itself. A chain with no common anchor
retains the historical first non-overlapping components. Preserve Discovery,
Candidate Regions, Fusion, classifications, dimensions, Conflict Resolver,
presentation-render policy, Naming, Estimation and UI. Acceptance: the
Lev-2-shaped plan plus two separately proved elevations becomes one component;
a non-star chain cannot become one object; the protected V8.4.5 batched
assembly scope route and V8.4.6 candidate exception contract remain intact.

OWNER-ACCEPTED LOCAL CHECKPOINT, P0, V8.4.8, Ada Membership only:
Base is GitHub main `8eb87f1`. Send one exhaustive same-sheet pair audit
and one independent document Membership request in parallel on the
existing Ada Sonnet path. Retain Haiku Discovery, the shared-plan star
compiler and render attachment. Ordinary and Page 23 stay on Haiku.
Adda passed twice with the exact two groups, Lev 2 passed twice with
one kitchen and all four Views including its render, and Lev 1 passed
with all six Views in one object. Page 23 matched the latest base;
HSL's saved Discovery response failed the same validation on both
versions before Membership. Owner accepted the Ada result and asked to retain a
local-only checkpoint. Annotated tag
`detection-v8.4.8-ada-parallel-membership-checkpoint-2026-11-10` resolves to
`6c552b35dd8c58b15307635f7efbf2dd7c9f29a9`. Record:
`notes/DETECTION_V8_4_8_PARALLEL_MEMBERSHIP_CHECKPOINT_2026_11_10.md`.

ACTIVE, P0, stabilize Ada cross-sheet Membership in production.
The accepted two Adda groups are `01/04/06/08` and `02/03/05/07`.
Three V8.4.8 Membership production runs on 2026-11-12 used the same PDF,
eight Bboxes, all four same-sheet pair comparisons, and no Dimension
Fingerprint edges. The published partitions were:

- `run_c226c39adb364b30a5c3d8d26c91dd2b`: `01/04/06/08`, `02/05`, `03/07`.
- `run_60b71cf1428b4f8cb93ecc51098a186b`: the accepted two groups.
- `run_b6da521544bb40fba48fb40c73cd0d54`: `01/04/06/08`, `02/03/07`, `05`.

Reconstructed all three production requests and reproduced their
partitions with saved replies. Swapping only Sonnet grouping replies
swapped the correct and split partitions. The same-sheet reply is an
audit and cannot repair a cross-sheet split. In the last run, Sonnet
described supporting links from View 05 to the counter, but put them in
an invalid singleton hypothesis. In the first run, Sonnet supplied
support inside each two-View fragment without a bridge between them.
Coordinate OCR captured 33 readings for audit, and none entered the
active dimension inventory. The earlier V8.4.2 run
`run_db521bd861aa4a259840ead0388fded4` also published three objects,
with a different failure: the two first-sheet Views were merged.

On frozen images, schema, Sonnet prompt, and temperature zero, replaying
the successful Haiku handoff twice produced the exact two groups.
Replaying the split handoff twice produced incorrect membership both
times, including one output with two objects and incorrect membership.
Changing only the View categories recovered the accepted groups once.
Changing only prose or document notes did not recover them in one trial
each. This establishes sensitivity to the handoff; it does not isolate
the Haiku 5.5 migration as the sole historical cause. A separate probe
removed only the free-form View descriptions from the global Sonnet
request. All three saved inputs, including both splits and the correct
control, returned the exact two groups in live Sonnet calls and passed
the current compiler. Provider IDs: `msg_011Cgy3fRtJocnAvjYHeFLoi`,
`msg_011Cgy3ffQQxmm1EyRyS9RdS`, and `msg_011Cgy3fav3SM11Em2aoR83b`.
A fresh test of the same change produced one Lev 2 kitchen with all four
Views and its render attached (`run_086987b4bd6f4f048503b29d9bfe7308`).
Fresh Adda `run_1449d7480ab34878b7a62d7b02877939` proposed both correct
groups but published eight singletons. In each group Sonnet cited three
Views in one evidence row. The runtime requires two endpoints, discarded
both rows, and left each P01 View without accepted pair coverage. Two
other Adda attempts stopped before grouping could be assessed: invalid
proposed anchor geometry (`msg_011Cgy3rYTWE7doP3wdn7AbT`) and a timeout
after both Sonnet requests were sent (Discovery message
`msg_011Cgy3ug3W2sDyYPsS8c93q`). No production change. Detection code is
identical between V8.4.27 `379f91f` and the Estimation 9.2 release
`f09b9f6`.

V8.4.28 release candidate. Ada Discovery returns Island geometry, type,
classification, and Mistral anchor decisions. Sonnet describes every
retained View and submits each positive membership fact with two explicit
View IDs. The independent same-sheet audit retains its existing queue.
Two fresh Adda runs, `run_e711c352e6f04e03be88060172782b7c` and
`run_3be2ece8654f44d39631eeafaec2a788`, each preserved eight Views
and returned both exact groups. Fresh Lev 2
`run_b94f440bdba444deba25b92e47c20750` kept one four-View kitchen with
its render attached. Owner Upload verification is the next gate before
resuming Parts list and dimension experiments.

Acceptance: verify exact Adda View membership on fresh repeats, preserve
Lev 1 and Lev 2 membership and render attachment, and keep every
same-sheet pair in scope. Test a smaller stable handoff and a bounded
check of competing cross-sheet memberships before changing release
behavior. Keep the earlier missing-Bbox-decision failure separate.

ACTIVE, P0, USER REQUEST. Diagnose and repair contradictory Ada Membership.
Three production Adda uploads used the same PDF, V8.4.28, eight identical
View boxes and 33 identical coordinate OCR labels. Control
`run_d5519c70ba9342f1873b0719749c6ed3` published 01/04/06/08 and 02/03/05/07.
`run_eec21ee34689424c96fa1b9ebd077452` published one eight-View component
with a false V01–V05 bridge. `run_3aa7bc04987e442fb8c2fdf691e22fee`
published 5+3 after proposing V01–V07 instead of supporting V01 with the
corner unit. The two Sonnet calls ran in parallel. All four same-sheet
decisions were `different` each time, but the compiler checks positive
local evidence coverage and uses the pair review only for completeness.
Historical comparison, 2026-11-13. The two accepted V8.4.8 local runs used
Haiku 4.5 and byte-identical saved Discovery replies, including View types
and descriptions. In both, Sonnet tied straight-counter V05 to plan V07
using the stepped profile and 700/1000 mm depths, while corner V01 was
tied to its own vitrine and return. V8.4.9 also passed two recorded Adda
controls with Haiku 5.5 and the same saved OCR package, so the migration
alone does not explain the later splits. Before V8.4.28 the three
production V8.4.8 Membership runs above still carried Haiku descriptions
and two split the straight counter. The current V8.4.28 failure can
instead attach V05 to the opposite plan V08 or attach V02 to V01.
The stable result to preserve is exact View membership, not object
count. See the V8.4.8 parallel Membership and V8.4.9 coordinate OCR
checkpoint records for the successful historical runs.

Offline reconstruction on V8.4.9 and pre-V8.4.28 V8.4.27 ran five
identical fixture sets through both code versions. Each rebuilt the
same Sonnet request and compiled the same partition from the saved
response. The three November 12 production fixtures rebuilt an
identical Haiku 5.5 Discovery request, including transport options.
The November 10 good V8.4.9 control differed only in the bbox of
one OCR title-block table. All three production Discovery replies
varied in View types, descriptions, and context rows. Only the text
changed in the downstream Sonnet request. Twelve OCR cross-swaps
left that request and its compiled result unchanged when holding the
saved provider replies fixed. This rules out the intervening code
changes for these Adda fixtures. The archive cannot identify a
provider-side change or prove the 4.5-to-5.5 migration alone caused
the instability. No provider calls were made for this reconstruction.
Artifacts: `/private/tmp/costerly-adda-before-v8428/`.

The ordinary Membership fingerprints contain zero occurrences. An offline
replay of the existing scoring on the saved coordinate fingerprints
consistently supported V03–V07, V04–V06 and V06–V08.

V8.4.28 removes free-form Haiku View descriptions from both the Discovery
schema and the Sonnet handoff. The earlier controlled probe recovered the
correct partition on all three saved inputs after removing that field.
The recent three production replies contain zero Haiku descriptions and
eight Sonnet descriptions each. Offline replay reproduced all three
partitions. Swapping only the Sonnet descriptions between the correct and
eight-View grouping replies preserved each original partition.

Completed diagnostic, 2026-11-13. Rebuilding the three production Membership
requests from saved Discovery replies produced identical image hashes for
all 12 images, system prompt, schema and settings. The text handoff varied
in raw View type labels (e.g. `elevation_line_drawing` vs `elevation`) and
one run included an extra `text_notes` row. On the frozen eight-View merge
input, Sonnet 4.6 at temperature 0 returned 8, 5+3, 8 with the production
prompt and 8, 8, 8 with only the requirement and schema field for
`view_descriptions` removed. All six missed the exact partition. Same-sheet
responses and the compiler were held fixed; the wrong membership was
already in the raw model hypotheses. The test demonstrates variation even
with identical request payloads and rules out description removal alone
as a fix for this input. It does not isolate the effect of each handoff
label on fresh production outcomes. Keep the accepted Haiku/Sonnet split.
Raw responses, request hashes, and offline compilation evidence are in
`/private/tmp/costerly-adda-sonnet-description-ab/`.

Reject two standalone fixes. A hard veto on every `different` label would
contradict a valid Lev2 witness whose observation describes two elevations
of the same kitchen. The minimum-cut replay on Adda's existing positive
edges and four negative constraints yielded 4+3+1 for the eight-View
merge and three equally minimal alternatives for the 5+3 run. Test a
bounded reconciliation of competing cross-sheet assignments using exact
View witnesses, coordinate dimensions for support, and actual physical
scope conflicts. Accept both saved bad inputs only when the exact Adda
partition is restored without changing the successful Adda and Lev
controls. Fresh repeats and production acceptance remain pending.

Proposed, P0, Ada Membership stability. Keep the V8.4.28 model roles and
the existing calls. First compare the unchanged Membership request with
a variant that adds the existing Dimension Fingerprint before grouping.
Build it from coordinate OCR attributed to locked technical Views. Pass
a compact per-View fingerprint and positive Dimension Similarity matches,
with their source references and units. Matching measurements support a
pair when the Views show corresponding physical geometry. Missing readings
or no shared measurements leave the relationship open.
Offline, the existing scorer on Adda's saved cross-sheet fingerprints
supported V03–V07, V04–V06 and V06–V08. V05 scores zero against both plans
V07 and V08, and V01/V02 have no coordinate readings. Membership still
needs geometric evidence for those Views.

Completed A/B, 2026-11-13. Two Sonnet repeats on each of three frozen Adda
inputs, unchanged V8.4.28 versus the same request with a per-View
Dimension Fingerprint and the three positive similarity matches. The
handoff was present before Sonnet returned descriptions or Membership.
Exact membership was 0/6 in both arms. The baseline returned one object
five times and a wrong 5+3 once. The fingerprint arm proposed the
dimension-supported pairs and left or misassigned other Views. The
unchanged compiler rejected 23 semantic evidence rows citing new COCR IDs
that were not registered as Membership source facts. Removing only those
citations in a local diagnostic changed four compiled partitions but
recovered no exact result. A production integration must register the
same source facts in the validator if exposing their IDs. Handoff alone
did not meet acceptance and remains experimental. Raw results and the
citation check are in `/private/tmp/costerly-adda-fingerprint-ab/`.

ACCEPTED CHECKPOINT on saved OCR, V8.4.29, 2026-11-13. The owner asked to restore the Ada
Discovery and Membership behavior from before the Haiku 5.5 migration.
On saved Adda OCR with fresh provider responses, swapping only the
Discovery model in V8.4.28 gave 0/2 exact partitions with Haiku 4.5
and 1/2 with Haiku 5.5. The original V8.4.8 checkpoint `6c552b3` with
Haiku 4.5 passed 2/2. Restored its Haiku Discovery descriptions and
Sonnet Membership request and evidence schema on Estimation 9.6 base
`a420198`. Bypass legacy model remapping only for Ada Discovery.
Restore its 4.5 temperature-zero request settings. Retain current OCR,
render attachment, post-membership Naming, and Estimation 9.6.
On current code with the restored contract, Adda returned both exact
groups twice (39.27 s and 40.17 s,
`run_943e832d05074310baccbcc16745aa70`,
`run_6fb60a33b6f34d84b04bb0438a7a26e2`). Lev1 returned one six-View
object (`run_1205c1e09d4e43e398a600b263a76c87`). Lev2 returned one
four-View kitchen and attached the render
(`run_3013e57350b449d7b47cd368fc5acd7d`). 193 focused tests passed, including the runtime build marker check.
Saved-input provider results are in
`/private/tmp/costerly-ada-haiku45/comparison.json`. Railway deployed
`534abf4` on 2026-11-13. The public wrapper and Core report V8.4.29.
The fresh owner Adda Upload verified exact membership. Runtime rollback
is `a420198`.

Two additional Adda repeats on commit `420a7e4` used the same saved
PDF and OCR with fresh Haiku 4.5 and Sonnet 4.6 responses. Both matched
the exact View groups 01/04/06/08 and 02/03/05/07, with all eight View
boxes identical across the four candidate runs. New runs took 47.82 s
(`run_be30ba54f20645739f91e30eecfe5837`) and 42.12 s
(`run_bd3cadaad25840829fd0b92ea3e752d0`). The saved-input result is 4/4.
All six benchmark runs replayed offline with exact requests and evidence
regions. See the [V8.4.29 checkpoint](DETECTION_V8_4_29_ADA_HAIKU45_CHECKPOINT_2026_11_13.md)
for the tag, private archive and rollback reference.

Deferred unless the restored contract fails fresh verification. Test
bounded reconciliation of contested View assignments before compiling final groups. Compare the
competing physical witnesses, keep verified membership, and retain unresolved
assignments explicitly where the source cannot distinguish them. A same-sheet
`different` decision can flag a conflict for comparison. It does not prove
two objects. Preserve the shared-plan star and independent render rules.
Test against frozen Adda split and merge failures and their successful
control, then exact membership on fresh Adda and the Lev controls.
No runtime change or release is approved by this proposal.

ACTIVE, P0, Haiku 5.5 migration on top of V8.4.8:
The shared Anthropic adapter migrates existing Haiku calls to
`claude-haiku-5-5`, including legacy configured Haiku IDs. Use low effort and
preserve JSON schemas, Sonnet model routing and split Ada Membership. On frozen
OCR, live Haiku gave the exact two Adda groups (`run_4799caa13b164a1fbd372867f4481484`),
one Lev 1 object with six Views (`run_6926ce99b59040c7b8adc97a4f18fd93`), and
one Lev 2 kitchen with all four Views and a positive render attachment
(`run_71a5e6e5ce8f42e6b5c7ada7ea0e38d3`). The original Haiku 5.5 render
label was too narrow. The revised discovery instructions name solid shaded
CAD render explicitly. An accepted Mistral anchor retains its provider bbox
when the model emits contradictory proposed geometry it would discard anyway.
Page 23 returned three objects on Haiku 5.5 (`run_4c76765cdf3848adad1219c522be661c`).
HSL 07 reached completion with 34 objects (`run_e508dea053ae472d9038a0b8047c8ed9`);
object boundaries still require validation. Both latter runs predate the
render wording clarification. No deployment.

ACTIVE, P0, V8.4.9 candidate, tight numeric OCR across Detection routes:
Run the numeric reader alongside standard OCR, retain one page-pixel bbox per
recognized standalone label, and bind the readings to locked Views for a
separate Dimensional Fingerprint audit. The upstream Estimation dependency is
work 3.17.4.6. Accept the reader only with bounded waiting and protected
Adda/Lev/Page 23 routes and View ownership. The local Adda run recovered
25/27 control values with boxes and retained the exact two groups. Lev 1,
Lev 2 and Page 23 kept their scenarios. HSL 07 returned partial coordinate
coverage within the original three-second wait. The owner approved a longer
wait, now capped at 12 seconds. A fresh HSL run and a replay of the fast
provider deadline both completed 11/11 pages including P08. The fast replay
finished in 6.240 seconds of local collection, versus 8/11 pages after
three seconds in the same run. Live production timing and broader coverage
remain open. The isolated Fingerprint replay found three Adda cross-sheet
support pairs, with two physically comparable dimension witnesses. Lev 1
and Lev 2 received redundant source confirmation. The unguarded HSL
replay changed the inferred unit and expanded Q. On 2026-11-10 the owner
deferred further coordinate-Fingerprint work. Keep the current local
numeric OCR and post-Membership audit as the checkpoint. Resume any
cross-sheet experiment only when prioritized, with a frozen unit and
a validated dimension-role contract on labelled pairs.
Records: `notes/DETECTION_V8_4_9_HAIKU_COORDINATE_OCR_2026_11_10.md` and
`notes/DETECTION_V8_4_9_FINGERPRINT_BENCHMARK_2026_11_10.md`.

PENDING PROPOSAL, P0, Detection dominant-page attachment safety:
Review the existing automatic same-sheet orphan attachment. In a local
counterexample, a View already linked to a second sheet counted as a
same-sheet singleton and joined the dominant group, merging two packages.
No such attachment fired in the saved V8.4.9 control runs inspected.
Find real positive witnesses before changing the fallback. Add negative
controls for an already-owned View and an independent small View on a
dense sheet. Keep a genuinely unassigned, sparse View eligible when
there is supporting context and no conflicting evidence. Owner witness:
HSL Floor 07 P03 lower-left detail has little standalone context. Review
its whole-sheet context and the existing full-document proof components
before deciding how the fallback applies. The source checkpoint is
`detection-v8.4.9-post-cleanup-checkpoint-2026-11-10`.

PENDING PROPOSAL, P1, Detection Q prompt versus pair audit:
Ada V8.4.8 already separates its exhaustive Sonnet same-sheet audit from
Sonnet grouping. Haiku Discovery still sees Q including zero-score
cross-sheet candidates. Keep the full audit and exhaustive same-sheet
comparisons. In an isolated experiment, withhold unsupported cross-sheet
rows from the model input and retain cross-sheet visual or documentary
signals even when the dimension score is zero. Adda's dry formatting
check reduced 28 rows to 4 and 2,095 characters to 535 in the Q block.
Check tokens, wall time and exact View membership before promotion.

COMPLETED LOCALLY, P1, Detection historical adapter cleanup:
Baseline `5b1954f`. Commit `f875111` removed five uncalled historical
entry points and their unused helpers, schemas and prompts. The second
commit retired the old test-only Visual Map and Registry entry points
and four tests of their former transport and prompt contracts. Current
Registry retry tests remain. The two steps removed 2,811 lines net.
The live V5.37 Page 23 branch, V5.32.1 visual fallback, Ada and ordinary
Registry remain reachable through the same entry points.

Five fixed-input Detection replays ran before cleanup and after each step.
Adda, Lev 1, Lev 2, Page 23 and HSL 07 produced identical request digests,
View geometry, membership, quantities and output digests. The separate
synthetic fallback without native graphic anchors matched before and after,
with two Haiku calls and two objects. These replays used saved or fixture
model replies. Local verification artifacts are in
`/private/tmp/detection-cleanup-check.VdZr26`. The five-file comparison
summary SHA-256 is
`7d7b6ac5e89c4dd00819c80c8d2deb05a03505df0250b7c51c536177aa830e7d`.

Stage 1 passed all 223 focused tests. The final wider suite passed 406
tests, versus 410 before removing the four obsolete tests. Both suites
reproduced the same pre-existing Processing completion-marker failure.
The cleanup is protected locally by `detection-v8.4.9-post-cleanup-checkpoint-2026-11-10`. The private archive was
restored and both replay digests matched. Manifest:
`notes/evidence/detection-v8.4.9-post-cleanup-checkpoint.json`. Dominant-page attachment remains a separate backlog
item.

BENCHMARK, P0, Hasolelim Floor 06 manual Object Evidence island inventory:

This is the owner-provided visual inventory, separate from final package count
and Naming. P01 title block and P02 whole-level floor plan are document context,
not benchmark Object Evidence islands. P13's additional photograph is reference
context, not a seventh Object Evidence island.

| Page | Expected Object Evidence islands |
| --- | ---: |
| P03 | 11 |
| P04 | 4 |
| P05 | 6 |
| P06 | 3 |
| P07 | 8 |
| P08 | 3 |
| P09 | 6 |
| P10 | 3 |
| P11 | 4 |
| P12 | 3 |
| P13 | 6 |
| P14 | 3 |
| P15 | 3 |

V6.73 live audit (`run_ffe9eae79b15430698d9bae23dad76da`): P03=11,
P04=4, P05=6, P06=3, P07=6, P08=3, P09=3, P10=1, P11=2, P12=3,
P13=6, P14=3, P15=3. Mismatches are P03, P07, P09, P10 and P11.
Do not treat matching 15-package output as evidence that this island benchmark
has passed.

ACTIVE, P0, Floor 06 Candidate Region source-union repair:

The V6.73 Floor 06 audit proves a source-recall defect before Discovery, not a
floor-plan classification or Membership error. On P10, MyPDF extracted 99 text
spans and 14,252 vector primitives, but `vector_cluster_recall` was skipped at
the 9,284-path limit. Mistral emitted only two near-identical graphic blocks,
which Candidate Regions treated as one covered region. Discovery consequently
received one Candidate Region (`CR-P010-001`) and emitted one Object Evidence
Island, `v641-b02-004`. It did not discard two Islands as `object_plan` or
`document_context`: the sole Island remained `object_evidence` despite its
`floor_plan` representation label.

The root contract gap is that Candidate Regions currently creates MyPDF
text/dimension clusters only when Mistral has no graphic region anywhere on the
page. A Mistral graphic block therefore suppresses distinct MyPDF evidence on
the same page even when it leaves that evidence uncovered. The next experiment
must preserve the V6.73 checkpoint and change only recall: form bounded MyPDF
candidates from native-PDF source facts whose centres lie outside every Mistral
graphic candidate. V7 implementation `d1f0b60` initially admitted four P10
MyPDF clusters, including the revision table and title block. The correction
`67624fc` requires two substantial native dimension literals, so its P10 local
audit yields exactly one Mistral region plus the two lower object-view clusters.
V7.1 is rejected despite that local count: it promoted every supplemental
MyPDF region into a pre-Discovery `object_evidence` proxy, Dimension Fingerprint
and Candidate Q, and caused an observed 50-60 object explosion. V7.2 `4050111`
retains the same three P10 Discovery candidates but assigns the two MyPDF
regions `coverage_only`: Discovery must inspect/account for them, while only
ordinary candidates seed pre-Discovery dimensions, Q, Membership and packages.
V7.3 `20c1e31` is rejected and reverted by `b2bce47`: it added a required
`coverage_region_decisions` schema field to the first Discovery request. Live
Floor 06 trace reached `Discovery batch 1 of 2` in 16.5 seconds and emitted no
later stage, whereas the V7.2 control reached batch 2 in about 45 seconds. The
only changed request surface was the V7.3 structured coverage contract. Do not
repeat that schema or force a second required response array into Discovery.
Any next Coverage Acceptance experiment must retain the ordinary Discovery
schema and measure a conditional post-Discovery correction separately.
V7.3's later `21d8d8a` retry of the complete batch for an unresolved
`coverage_only` candidate is superseded: it repeats the same Discovery
structure, adds a second full-page request, and still skips any target that
has a first-pass exception. Do not restore it.

ACTIVE EXPERIMENT, V7.5, P0, independent visual conflict resolver:

Base: `21d8d8a` with the ineffective V7.3 full-batch coverage retry removed.
After ordinary Discovery has completed, build a bounded target only for a
Candidate Region with no overlapping retained `object_evidence` Island: either
a `coverage_only` MyPDF region or an original Mistral graphic region. This is
source-conflict routing, not a second page inventory. The resolver receives
only a neutral raster crop, a small page-orientation image and a local crop
pixel coordinate frame. It receives no Candidate Region role, source facts,
OCR text, prior Discovery classification, exception or object hypothesis.
The runtime alone translates its local geometry into Fusion coordinates.

The resolver may emit exactly one of `admit_object_evidence`,
`document_context`, or `unresolved` for each target. Only a visually observed,
non-proxy bbox overlapping the target is added to the ordinary Discovery
ledger. It cannot create graph seeds, Candidate Q, Membership decisions,
packages, quantities or source facts. It runs only when targets exist, has a
12-target maximum per request, and fails open to the ordinary Discovery result
with an audit if its request, JSON or geometry is unavailable. The ordinary
Discovery schema and normal no-conflict path remain unchanged.

Acceptance: Floor 06 P10 starts from its existing three candidates and one
graph seed, then admits only independently visible lower Islands. The same
trace must show resolver targets and decisions for every covered source
conflict, no V7.3 full-batch retry, no candidate-box geometry, and no
50-60-object explosion. This experiment is designed to address observable
source conflicts on P07/P09/P10/P11. It does not claim to discover P03's
fully silent omission; that remains a separate recall problem. Compare the
full 64-island page inventory, final packages, provider tokens, cost and stage
durations with V7.2 before accepting it.

The local P10 contract is 3 Discovery candidates and 1 graph seed; the V7.5
source-conflict and Candidate Region suite passes 22 focused tests. It remains
active until the complete Floor 06 benchmark establishes that the bounded candidates improve recall
without duplicate regions or object explosion. Do not
reintroduce V6.70's unbounded source union, broad Halo, candidate-box authority,
or any changes to Discovery, floor-plan classification, Q, dimensions, merge,
router, Naming, UI, or model choice. Acceptance starts with P10 producing
three candidate regions before Discovery, while the Floor 06 benchmark pages
with already-correct counts do not gain duplicate candidates.

ACTIVE EXPERIMENT, V7.10, P0, isolated Conflict Resolver results:

Base: published V7.8 rollback `c771806`. V7.9 `37d6642` is rejected: its
direct presentation-render instruction changed the entire ordinary Discovery
response and produced 23 packages in Floor 06. V7.10 leaves the Discovery
prompt, Candidate Regions, geometry, Q, dimensions, technical merge rules,
router, Naming and UI unchanged.

Repair only the bounded V7.5 fallback. Validate each returned target decision
independently, preserve valid decisions when a neighbouring row is malformed,
and retry only invalid targets once. A fallback render/photo is explicitly
labelled `presentation_render`; it remains subject to V7.8's no-render-only
object partition. An admitted `floor_plan` or `location_plan` becomes
`generic_plan` document context only when its supplied region or independently
observed core covers at least 75 percent of the Fusion page, so a bounded
object plan stays admissible.

Acceptance: no invalid V7.5 row erases another valid verdict. Floor 06 keeps
P02 as document context, restores only independently admitted source-conflict
islands, has P03=11, and creates no render-only or broad package increase.
Compare page inventory, package composition, provider tokens, cost and duration
against V7.8 before accepting.

ACTIVE EXPERIMENT, V7.8, P0, presentation render/photo membership:

Base: published V7.7 rollback `76e96fb`, with protected V7.6 dimension-bbox
checkpoint `5c01195`. Define the existing Object Evidence
`representation_kind` `presentation_render` for a photographic render or
photo, never a technical perspective. It may join a technical View only on one
concrete, pair-local `matching_topology` or `unique_geometry` fact that cites
both fixed Views. Colour, finish, material, room context, proximity and pixel
proportions are not identity evidence. A component made only of presentation
renders/photos is retained in audit but excluded from the final object registry;
it cannot create a standalone commercial object. No Candidate Regions, Conflict
Resolver, Discovery geometry, Q, dimensions, ordinary technical merge rules,
router, Naming or UI behaviour may change.

Acceptance: a focused P03 audit labels the presentation images with the exact
kind, connects their demonstrated triangular-shelving topology to the relevant
technical component when the visible evidence supports it, and creates no
render-only object. First pass: focused code tests covering single-fact visual
admission and orphan-render exclusion. Then run Floor 06 and compare island
inventory, page-by-page package composition, total packages, provider tokens,
cost and duration against V7.6. Reject the experiment on any broad package
increase or a missed technical component caused by the new rule.

COMPLETED EXPERIMENT, V7.13, bounded existing Membership Review:

Commit `cb84daa` restored V7.11's membership contract after the rejected V7.12
full-Q response and limited the existing initial and retry Review streams to 90
seconds. Floor 06 run `run_34f77878a83d475f85abdc4ff9ec9818` completed in 84.4
seconds with a 35.4-second Review. It reproduced V7.11's 16 objects, including
the unresolved three P10 packages. It is a stability guard, not an accepted
Detection-quality checkpoint.

ACTIVE EXPERIMENT, V7.14, P0, targeted conflict-admission membership:

Base: V7.13 commit `cb84daa`, with protected V7.11 checkpoint `0f4ecb6`
(`detection-v7.11-render-membership-2026-10-30`). The P10 failure is now
located: V7.5 independently admits its two missed technical regions as Object
Evidence and they enter the existing 157-pair same-page Q, but the ordinary
Review omits their positive membership evidence. Do not restore V7.12's full
Q disposition string, add another provider call, change Conflict Resolver,
Candidate Regions, Discovery, dimensions, general technical merge criteria,
floor-plan policy, router, Naming or UI. In the same existing Membership Review,
require one V6.8-style, evidence-backed decision only for every pair of
same-page technical V7.5 admissions. Presentation renders retain V7.11's
dedicated path and floor plans remain outside this matrix. Positive decisions
need two independent existing evidence types; negative decisions carry none.

Acceptance: Floor 06's P10 V2-to-V3 pair receives exactly one audited decision.
If its visual proof is positive and validates through the existing semantic
ledger, the two admitted technical views merge into one package without merging
the floor plan. The complete Review must return or fail visibly within 90
seconds. Compare island inventory, P03/P04 render attachment, other page
packages, tokens, cost and duration with V7.13. Reject on a broad package
increase, a non-P10 technical regression, or a Review response that omits the
targeted row.

DEFERRED, P2, Anthropic prompt-cache experiment after Detection contract stabilizes:
Do not enable cache_control while Discovery, Review prompts, models, or Evidence
contracts are still changing. The current V5 Registry route records zero cache
creation and cache-read tokens. When Detection has a stable accepted checkpoint,
run one isolated experiment that preserves model behaviour: create an explicit
5-minute cache breakpoint after an identical immutable source-page prefix shared
by Discovery and Membership Review, then keep stage-specific instructions,
Fusion handoff and crops after that prefix. Measure cache_creation_input_tokens,
cache_read_input_tokens, provider latency, output quality and actual TCC on HSL
and Morbergs. Update the cost ledger before enabling it, because current TCC
calculation does not price cache writes and reads separately. Do not treat the
Anthropic email's 48% account-level estimate as a product forecast. The first
write costs more, and cache is useful only for an identical prefix reused within
its TTL, especially Discovery to Review and a same-context retry.

CHECKPOINT, V6.63, P0, retained File Review integrity and explicit caption quantity:
The accepted V6.62 Progress controller and File Review handoff remain protected.
The `New Estimate -> Last Estimate` cache preserved an early review payload but
discarded its deferred Naming state while leaving Streamlit's old empty input
values alive. A return could therefore submit a stale blank value against the
durably saved name, show a name-conflict error, and later present blank cards.
Restore the retained cache by clearing only its object-name widget state and
hydrating the one durable Naming publication before constructing object edits.
The `Стейшен и поддон.pdf` run also proved that `04 / ПОДДОН 5 ШТ` sits just
above the mesh View, outside its normal envelope. Preserve the existing
caption-bound quantity policy, but admit an explicit quantity only from a
unique bounded top caption halo. Acceptance: restored names remain canonical
through repeated New Estimate and Last Estimate navigation, and the printed
PODDON quantity publishes as five without assigning nearby dimensions or
another object's caption.

Owner acceptance, 2026-10-28: deployed from `main` at `e97933f`. A live rerun
returned the printed PODDON quantity as five. Repeated `New Estimate -> Last
Estimate` navigation retained names and did not recreate the name-conflict
banner. Focused verification remains `78 passed, 1 deselected` (the deselected
case is the pre-existing static source-order test). Protected checkpoint:
`notes/DETECTION_V6_63_FILE_REVIEW_RESTORE_QUANTITY_CHECKPOINT_2026_10_28.md`.

ACTIVE, V6.62, P0, versioned browser progress controller:
Live V6.61 evidence invalidates further coefficient-only tuning. The deployed
page retained V6.59's closure, including its 1.15%-per-second limiter: a
26-second one-page cycle therefore displayed about 30% progress despite newer
server code. The same trace shows `Last Estimate` can reach a generic client
transition timeout with `python_runs=0`, so a server-session cache cannot be
the first fix. Replace the progress runtime with a versioned controller that
can dispose its observers and timers. Migrate the one non-disposable V6.59
runtime through exactly one idle Upload/File Review reload, never during an
upload or Processing. The controller owns one monotonic bar, recalibrates its
remaining forecast only forward from observed completed-stage duration, and
keeps explicit File Review handoff time in the plan. Remove `Last Estimate`
from the generic outer transition overlay so its native Streamlit callback and
the retained File Review cache can operate directly. Require production
evidence of the controller version, stage-plan receipt, stage transitions,
cache hit and exactly one Python callback before accepting.

IMPLEMENTED locally, pending production upload witness, V6.62 upload callback
ordering repair, 2026-11-03:
[verified] The production trace `1acb8b63-3c60-4c7b-91d0-ebd6e498a770`
recorded `browser.rfq_upload_selected` from `drop`, followed by
`browser.transition_click` for `upload_to_processing` and a 15.3-second
timeout with `python_runs=0`. There was no `server.rfq_upload_accepted`, no
`server.rfq_processing_queued`, and no Detection usage event, so the document
never entered Detection. The repair keeps the first file-selection visual
acknowledgement local and non-intercepting. It starts the outer
`upload_to_processing` transition only when the real server Processing marker
appears. If that marker never arrives, the local shell is removed after 18
seconds, the native uploader remains available for retry, and
`browser.upload_callback_timeout` is persisted. Local verification: five
targeted controller, upload-boundary, and runtime-event tests passed, plus
`py_compile` and `git diff --check`. Pending acceptance: one authenticated
drag-and-drop upload must emit exactly one server upload acceptance and one
real Processing transition, with no callback-timeout event.

IMPLEMENTED locally, pending production witness, Estimation V5.3 2VN geometry
and front topology, 2026-11-03:
[verified] Lev 1 V5.1 run `run_b1752d1c73cc4f64be117984d98eb74e` classified
the tall fixed screen as six `hinged_facade` fronts, which produced 12 hinges,
and missed the lower three-drawer bank. V5.3 requires 2VN geometry resolution:
a visual view interpretation is verified against immutable Dimension Graph
number/view/vector candidates before an axis becomes direct source geometry.
The visual Cabinet Block then establishes operability before hardware: lower shallow drawer rows are
separate `drawer_bank` assemblies, upper/middle landscape flaps are lift-up
facades, and repeated slats, dividers and fixed panels are structural rather
than operating fronts. The deterministic Lev 1 fixture expects three 600-mm
drawer-slide sets, zero hinges and zero gas lifts. Pending acceptance: a fresh
Lev 1 and Lev 2 production runs with persisted V5.3 facts, 2VN witness audit,
material plan and Object Detail inspection. Contract:
`notes/ESTIMATION_V5_3_2VN_GEOMETRY_CONTRACT_2026_11_03.md`.

IMPLEMENTED locally, pending production witness, Estimation V5.6 Analyze to
Calculation composition contract, 2026-11-03:
[verified] V5.3 left visual semantics and construction decomposition in one
model request. The fresh Lev 1 witness could therefore use a rejected 20-cm
depth and reclassify a fixed screen as hinged facades despite a front-topology
prompt. V5.6 adds one whole-file Estimation Analyze pass that creates an
immutable `estimation_composition_scope_v1` for each object, then passes that
scope to the per-object Calculation call. A deterministic gate permits the
second call to fill only geometry and material roles of locked zones. It also
removes an invalid 2VN-bound dimension before conventional fallback, rather
than retaining the invalid raw value. Pending acceptance: deploy `Estimation
V5.6`, run fresh Lev 1 and Lev 2 witnesses, inspect the persisted
`calculation_handoff`, and verify Lev 1 has three 600-mm drawer-slide sets,
zero hinges and zero gas lifts. Contract:
`notes/ESTIMATION_V5_6_ANALYZE_CALCULATION_CONTRACT_2026_11_03.md`.

IMPLEMENTED locally, pending production witness, Estimation V5.6.1 Scope
persistence repair, 2026-11-03:
[verified] The first V5.6 live witness reached the new Analyze response but
the facts table only allows established BOM contract versions. V5.6.1 keeps
Analyze usage as its own immutable usage event and stores the normalized Scope
and exact Calculation handoff in the final existing assembly-BOM fact it
constrained. This preserves the inspectable contract without weakening the
database contract allowlist or adding a partially persisted intermediate row.
Pending acceptance: repeat Lev 1 from its immutable input, inspect its
Calculation handoff and resulting hardware facts.

IMPLEMENTED locally, pending production witness, Estimation V5.6.2 2VN Scope
binding repair, 2026-11-03:
[verified] The first successful V5.6.1 Lev 1 witness locked the correct three
drawers and zero doors, but Calculation returned generic assembly ids. Scope
renamed them after 2VN, so the accepted 720-mm depth witness was detached and
the 600-mm fallback selected 500-mm slides. V5.6.2 remaps compatible
Calculation assembly ids and their dimension bindings to Scope ids before 2VN
resolution. Pending acceptance: fresh immutable Lev 1 witness must retain the
720-mm drawer depth and return three 600-mm drawer-slide sets with zero hinge
or gas-lift demand.

IMPLEMENTED locally, pending production witness, Estimation V5.6.3 Calculation
fact-version transition, 2026-11-03:
[verified] V5.6.2 corrected Scope-to-2VN remapping but retained the V5.6
Calculation fact version. Existing V5.6.1 facts would therefore be reused for
the same immutable input and conceal the repaired code. V5.6.3 advances the
Calculation fact version, so a controlled replay writes a separate immutable
fact and the active material/object-detail readers select it. Pending
acceptance: the fresh Lev 1 V5.6.3 witness must expose the corrected 600-mm
slide-set result.

CHECKPOINT, deployed, pending authenticated interaction witness, 3.17.4.4
Estimation V5.8.2 handoff recovery, 2026-11-04: [verified] V5.8
(`512bf6e`) prepared navigation targets and V5.8.1 (`7405e67`) preserved an
active or pending estimate during File Review and Objects navigation. The
owner's V5.8.1 live test confirmed that Back and Continue no longer reset the
calculation, but surfaced a distinct terminal failure:
`Expecting value: line 1 column 1 (char 0)` left an object visually at 45%.
V5.8.2 (`710165d`) retries only the safe content-addressed immutable Storage
upload when its response body is blank, then ends a final handoff failure as
`Failed / 100%` rather than a live `Estimating` row. Production marker:
`estimation-v5.8.2-handoff-recovery`. Local verification: 403 focused tests;
full suite `1639 passed, 10 failed` with the established unrelated baseline.
Pending acceptance: a fresh authenticated LF1 run must retain its estimate
through Back/Continue, complete after one transient Storage response, or show
terminal `Failed` after three failures. This does not accept Cabinet Block,
2VN, Analyze/Calculation, materials, pricing or visual transition quality.
Record: `notes/ESTIMATION_V5_8_2_PRODUCTION_CHECKPOINT_2026_11_04.md`.

ACTIVE, V6.59, P0, New Estimate to Upload client-transition observability:
The evidence rejects server-side auth, Supabase, and Upload rendering as the
source of the reported 3-4 second warm navigation: prior successful
`New Estimate → Upload` runs reached Python app-ready in 8-18 ms and browser
styled in 0.5-2.0 seconds. The latest affected transition produced a browser
timeout after 15 seconds with `python_runs=0`, so its callback never reached
the app. Preserve the existing native callback and diagnose the client
transition path, rather than adding a cache around unrelated server work.
Acceptance: a live authenticated File Review → New Estimate transition records
one `browser.transition_ready` or `browser.transition_styled`, one Python run,
and no client timeout.

IMPLEMENTED locally, not deployed, V6.59 New Estimate warm-transition repair,
2026-11-03:
[verified] The V4.29 recovery treated a missing Upload app-ready after 900 ms
as a dead callback. That threshold overlaps the already measured 0.5-2.0
second normal styled-transition range, so it could destroy a live warm
Streamlit session and force a fresh iframe load. The repair waits 2.5 seconds
only for an explicit callback acknowledgement written by `_open_new_estimate`
and consumed by the next app run. A real callback cancels recovery even while
Upload is still rendering; a truly absent callback alone receives the existing
clean-iframe fallback. Runtime events now separate callback reset time,
callback-to-run time, browser acknowledgement, and fallback activation.
Pending acceptance: an authenticated File Review → New Estimate click must
reach Upload without `browser.new_estimate_iframe_recovery`; the trace must
contain `server.new_estimate_callback_consumed` and
`browser.new_estimate_callback_received`. No deployment was made.

IMPLEMENTED, pending production interaction witness, Estimation V4.28, Object Detail screen-read repair, 2026-11-03:
[verified] A completed Object Review had no detail cache and loaded object,
lines, material plan, facts, and company settings in a serial request chain.
The bounded repair clears the stale outer Object route as soon as New Estimate
is clicked, preserves the native server callback, reads the independent first
Review projections concurrently, and prefetches ready Object Details through a
two-worker read-only queue after Objects is already visible. Snapshots are
discarded after any detail edit, approval, estimation completion, recalculation,
or New Estimate. The prefetch result is advisory: a failed or missing snapshot
falls back to the normal authorized read. Local targeted checks: 20 passed;
the wider route and detail group: 71 passed, with two pre-existing unrelated
static-observability failures. Pending acceptance: live authenticated timing for
both New Estimate → Upload and Objects → Review, with no stale route, no empty
File Review terminal state, and no stale detail after an edit.

IMPLEMENTED, pending production interaction witness, Estimation V4.29, New Estimate dead-callback recovery, 2026-11-03:
[verified] The V4.28 production trace `f232f994-ca20-4283-87f0-8c5aac30b892`
recorded a New Estimate click with `python_runs=0`; two later clicks emitted a
visual `transition_styled` event but no server rerun. A visible Upload marker
therefore cannot be accepted as a state reset. V4.29 replaces the outer URL
with `/` at click time and keeps the transition pending until a real Upload
app-ready. If no matching server run arrives within 900 ms, the wrapper reloads
only its iframe after removing all workflow parameters and setting
`screen=upload`, which creates a clean Streamlit session. Acceptance: the next
production New Estimate both shows `/` immediately and reaches Upload without a
timeout, then Last Estimate restores the latest completed File Review.
Full implementation checkpoint and cross-chat handoff:
`notes/ESTIMATION_V4_29_NAVIGATION_AND_OBJECT_DETAIL_IMPLEMENTATION_CHECKPOINT_2026_11_03.md`
and `notes/ESTIMATION_V4_29_FULL_CHAT_HANDOFF_2026_11_03.md`. They do not
close this active item: the next required evidence remains one authenticated
V4.29 interaction witness with runtime trace readback.

CHECKPOINT, owner-accepted, V6.38-V6.40 quantity and Document Identity:
`notes/DETECTION_V6_40_DOCUMENT_IDENTITY_QUANTITY_CHECKPOINT_2026_10_27.md`.
The ordinary `300119_f2.pdf` witness published `ПОДДОН=5` and `СТЕЙШН=1` from
bounded native caption facts, and semantic title-block fallback published its
Project, Client, and Partner without a new model call. Red `QTY` now means only
conflicting explicit quantities for one locked Object. Default one for a unique
built-in kitchen, cabinet system, counter, or other integral object is not a
warning. V6.37 Ada, Page23, Assembly Set, router, object boundaries, Evidence,
Naming, Preview, and Estimation are protected and unchanged. Commits `06e54ee`,
`9686459`, and `f4312d9` are pushed to `main`; Railway health remains pending
independent observation.

ACTIVE EXPERIMENT, V6.41, P0, large-document token preflight and full-page
Discovery batches:
`Morbergs.pdf` failed before any Claude response because its ordinary Discovery
payload was 271,060 input tokens, above the active 200,000-token maximum. The
document is only 22 pages, but every 200-DPI rendered page and its Fusion
context are currently sent in one request. Owner approved an isolated V6.41
experiment: ordinary non-anchor files whose conservative local estimate exceeds
150k tokens retain their complete pages, but Discovery runs in measured batches
targeted to 105k estimated / 160k exact input tokens. Each batch preserves
absolute page numbers and page coverage, and Membership Review still receives
the complete global post-Discovery set. V6.41 must not change Ada, Page23,
Assembly Set, quantity, or Evidence ownership. Pending: deploy and Morbergs
acceptance test, including the recorded batch token audit and final Review size.

ACTIVE EXPERIMENT, V6.42, P0, bounded multilingual Fusion fallback:
Use a content-only gate, not `unknown` metadata, when Fusion contains a material
amount of text outside the primary English/Hebrew/Russian workflows. The gate
may schedule one bounded, text-only Haiku read of facts already owned by locked
Objects and the existing title-block crops for Document Identity. It may fill
an absent Project, Partner, Client, source code or explicit quantity only with
a cited local literal. It cannot change router choice, Island geometry, Object
membership, Naming, or Evidence ownership. No static Latvian aliases are being
added. Protected: V6.41 batching and all accepted routes. Pending: deploy and
Morbergs validation of identity, CF codes, explicit quantities, timing and cost.

ACTIVE, V6.43, P0, Processing forecast to first File Review:
Replace the decorative OCR/Detection/Saving easing curve with one elapsed-time
forecast to File Review. The bar uses the median of at least three successful
same-company cycles in the matching page-count bucket, otherwise a conservative
cold-start estimate. It must update without new model-provider calls, route changes,
or blocking Naming, Preview and Document Identity. Persist a compact stage
ledger inside the existing orchestration event so later forecasts can separate
page preparation, OCR, Fusion/route, Discovery batches, Review, Registry and
publication. Protected: Detection behaviour and the accepted Processing to File
Review handoff. Pending: deploy and a live ordinary-file interaction check.

ACTIVE, V6.44, P0, retry isolated invalid Discovery-batch core geometry:
For V6.41 budgeted ordinary Discovery only, validate each batch's semantic
`core_bbox` containment before it joins the global Registry. If one batch has
an invalid physical core, repeat only that batch once with explicit geometric
correction feedback and preserve every accepted batch unchanged. Record the
failing Island and rule, retry input size, provider attempt and final outcome in
the existing batch audit. Never clamp the core to its envelope or weaken the
fail-closed final validator: core geometry controls deterministic evidence
ownership. Protected: valid ordinary, Assembly Set, Ada and Page 23 detection;
no new provider call or altered output on valid runs. Pending: deploy and
Morbergs retry validation.

CHECKPOINT, V6.23 bounded Naming and Quantity review presentation:
`c990495`, deployed and audited as
`notes/DETECTION_V6_23_NAMING_AUDIT_CHECKPOINT_2026_10_26.md`. HSL returns to
11 OCR pages, $0.044 OCR cost and a 72.243-second initial cycle. V6.23 retains
the V6.22 Kitchen-oriented Naming pass, but its final names are not accepted:
the model correctly proposes `Kitchen` from sink/cooktop evidence, then the
contradictory `category_evidence.cue` validator rejects those rows and leaves
source codes in the UI. Do not change Naming, routing, identity, quantity,
order, bbox, evidence-page membership or View ownership at this checkpoint.

SUPERSEDED, V6.24 compact Kitchen Naming repair: the model complied with its
compact Kitchen cue tokens, but the runtime then rejected visual evidence whose
`visual_group_id` was blank. The object crop had a valid locked group id, but
the model never received it. Preserve the compact cue and 12-word basis rules.

CHECKPOINT, V6.25 bound visual Naming evidence: `a34497b`, deployed and
accepted at `notes/DETECTION_V6_25_HSL_CHECKPOINT_2026_10_26.md`. HSL run
`run_2dceafe62d3440668ca56b6b74101cc8` produced 9 objects, 11 OCR pages at
$0.044, a 69.777-second initial cycle, accepted Naming validation and 9/9
created previews. P11's three evidence regions are one locked object, with
`view-033` selected as its presentation source. The names are operationally
accepted but not a semantic-quality benchmark. Do not reopen Naming, router,
object identity, quantity, order, bbox, evidence-page membership or View
ownership without separate explicit approval.

CHECKPOINT, preliminary, V6.26 assembly-set compiler: retain the V6.12
pre-Sonnet category and V6.11 validated scope observation, but make a
confirmed `assembly_set_candidate` publish one locked commercial Object only
after Registry validation. The compiled Object has quantity one, uses cited
root pages as identity anchors, retains every Registry-owned Island, and
includes every uploaded physical page in its Estimation evidence so authored
notes, material schedules and detail sheets remain available. Shared order,
title-block, date, material, page count or numbering alone still cannot
trigger this compiler. If scope is ordinary, missing, or its roots are not
Registry-owned, preserve the original Registry packages unchanged.
The first V_Cabineter production run correctly selected `assembly_set` and
confirmed scope, but safely retained 14 Registry packages because Discovery's
provider Island IDs had not yet been normalized to Registry `view-NNN` IDs.
V6.26.1 maps those cited scope references before compilation. The same patch
also promotes a repeated explicit `Order`/`Заказ` code to a project identifier
only when no explicit Project field exists and it occurs on a strict document
majority. It must not infer client or partner facts.
V6.26.2 treats a rejected one-object Naming project fallback as a successful
Naming completion when Document Identity has concurrently published a stronger
project value. The fallback remains non-authoritative and its refusal is kept
in the Naming audit rather than surfaced as a false failure.
Owner accepted the preliminary checkpoint at
`notes/DETECTION_V6_26_ASSEMBLY_SET_CHECKPOINT_2026_10_26.md`: production run
`run_41fdb9846abb4c2b9e5cfc0d194b6fe6` on `V_Cabineter.pdf` selected
`assembly_set`, compiled one quantity-one Object, retained all six pages and
17 Views, and persisted `Order 1208`. V6.26.2 `c9cb521` is deployed to remove
the false red Naming failure caused by the concurrent Identity update, but
that narrow presentation repair has not yet had a production re-run. The
separate `V_Stair.pdf` run is a negative guard only, not a second assembly-set
benchmark: it correctly retained the ordinary route and one independent stair
railing Object.

DEFERRED, P1, assembly-set breadth validation: test a second genuinely
multi-sheet built-in/cabinet dossier after the V6.26.2 deploy, plus protected
Adda, HSL, and Page23 regressions. Do not expand the compiler rule from one
accepted V_Cabineter dossier or use object count alone as quality evidence.
`V_Stair.pdf` cost is not comparable to Cabineter: the former selected
`ada_sparse_multi_object` and Sonnet Detection, while Cabineter selected
`assembly_set` and Haiku. The latter's pre-V6.26.2 failed Naming event did not
record model tokens/cost, so `TC1 $0.105` is incomplete rather than a final
ten-cent total. ACTIVE, P0, V6.27 scope-scout experiment: retain the Ada guard
until a separate short Haiku observation classifies only its current candidates
as `single_assembly_candidate`, `multi_object_risk`, or `uncertain`. Only the
first result may use the existing Haiku Assembly Set Registry and compiler;
the other two retain Sonnet Ada. The scope scout cannot create Islands, merge
objects, or use shared title/order metadata as sufficient proof. Its cost must
be stored as a separate Detection usage event. V_Stair passed the local shadow
gate as `single_assembly_candidate` ($0.013431, 28.873 s). Adda's local scout
result was unavailable after two environment-level attempts, so production
Adda is the unresolved gate. The experiment's production acceptance requires
Stair to compile one all-page Assembly Set and Adda to stay on Sonnet with its
accepted two-object boundary.

CHECKPOINT, V6.27 optional-scope validation: a live RFQ failed with
`V6.11 document scope witness references an unknown group`. The V6.11 scope
sidecar may authorize assembly compilation, but it does not own Discovery
Islands or ordinary Registry packages. Reject an invalid scope sidecar,
record the exact validation error, and continue with the unchanged Registry
result. Do not delete the unknown reference, rewrite its evidence, or compile
an assembly without a fully valid scope. Local regression must prove the
unknown-group case returns no validated scope and retains an auditable error;
production run `run_62392d84938242cfa7d83b6060e7ce0e` proved that the invalid
sidecar is rejected while the ordinary Registry retains one quantity-one Object
with all five pages and seven Views. Protected at `e9e8548` and tag
`detection-v6.27-invalid-scope-recovery-production-2026-10-26`.

ACTIVE CANDIDATE, P0, V6.28 bounded witness and Identity ownership: retain up
to eight existing group IDs in one scope witness rather than randomly dropping
valid evidence. Keep four roots, four witnesses, and the 180-character bound.
Split group-limit diagnostics from unknown IDs. Promote an explicit identical
`Title` to Project only when it repeats on a strict majority of OCR pages, with
explicit `Project` still taking precedence. Naming publishes Object names only
and must never write Project, Partner, Client, Author, or Date. Protect V6.27
failure recovery, Registry boundaries, quantity, View ownership, Evidence, and
all accepted Naming behavior.
Local verification: 129 relevant Detection, Identity, Naming, and evidence tests
pass. A read-only replay of production run
`run_62392d84938242cfa7d83b6060e7ce0e` returns grounded Project `Офис` from
page 1 and validates the original witness counts `4, 3, 5, 3` with no scope
error. Fresh production acceptance remains pending.
The full repository suite reports 1445 passed and 20 unrelated existing
Estimation, material-policy, and UI-contract failures; none touches the V6.28
files or protected Detection/Identity/Naming paths. Those failures are not part
of this candidate and were not modified.

CHECKPOINT, V6.29 Ada sparse-native-graphics route guard: the V6.27
scope-scout production gate accepted Stair correctly but falsely classified
Adda as one Assembly Set, collapsing its accepted two-object boundary. Preserve
the existing Ada Sonnet route before the scout when a document has at least 24
native graphic anchors and more than four times as many anchors as recoverable
source facts. This is a boundary-protective source-capability condition, not an
object-count claim or a filename rule. It skips the $0.010497 scout call on the
observed Adda signature, retains Sonnet, and leaves Stair and direct V6.26
Cabinet Assembly Set selection unchanged. Production acceptance: Adda must
remain on Sonnet and retain its two-object boundary; Stair must still compile
one all-page Assembly Set. The threshold is an experiment, not calibrated
universal policy.

REJECTED EXPERIMENT, P0, V6.31 ordinary Sonnet Membership Review: Lev_1
proved that Sonnet can semantically join its six Views into one correct Object,
but ordinary must remain the inexpensive, stable Haiku scenario. V6.31 is
reverted before the next test. Its result is evidence about the required
reasoning capability, not approval to make ordinary a mixed-model contract.

CHECKPOINT, V6.32 direct Ada classification from Mistral graphic
regions: retain exactly three scenarios, Page 23, ordinary, and Ada. Before
Claude, route an unlabelled one-page mixed/vector technical sheet to existing
Ada only when Mistral already exposes four through ten bounded graphic regions
on that page. This repairs the Lev_1 blind spot where the legacy image
inventory says one drawing but Fusion has six graphic candidates. Preserve Ada
directly and skip the scope scout for this evidenced boundary risk. The rule
does not identify commercial Objects, create a scenario, or alter Ada's
existing Sonnet/Mistral-anchor/V6.10 contract. Gates: Lev_1 must route directly
to Ada and assemble correctly; HSL stays ordinary; Adda stays direct Ada; Page
23 keeps its source-degraded route.

CHECKPOINT, V6.34 Ada V6.31 model split: retain the three
established routes and V6.32 router unchanged. Within the already selected Ada
contract only, execute the exact V6.31 two-call pattern: Haiku Discovery, then
one Sonnet Membership Review. Mistral graphic anchors remain the bbox boundary
authority, but V6.10 pairwise Review and Reconciliation are explicitly off for
this experiment. Persist the actual model and stage cost for each provider call,
then sum the mixed-model costs rather than billing all calls at Sonnet rates.
Gates: canonical Adda retains the accepted two-object membership, anchors,
bboxes, and Evidence package; Lev_1 retains its one-object result; ordinary HSL
and Page 23 are unchanged; measured cost and elapsed time are compared with the
V6.31 benchmark before any broader decision.

CHECKPOINT, V6.37 Ada covered-membership: the protected Ada route now retains
the V6.34 Haiku Discovery plus one Sonnet Membership Review shape, but treats a
multi-View hypothesis as a semantic group only after accepted pair-local facts
cover every declared View. It does not fabricate root-to-member edges or demand
a connected pair tree from complementary projections. `Adda.pdf` passed twice
with the benchmark Counter `{V2,V3,V5,V7}` and L-shaped `{V1,V4,V6,V8}`
groups. `Lev_1.pdf` passed twice with all six Views in one object. Four runs,
109 focused tests, exact run IDs, costs, limits, and protected behavior are in
`notes/DETECTION_V6_37_ADA_COVERED_MEMBERSHIP_CHECKPOINT_2026_10_27.md`.
Do not modify the Ada route, its model split, grouping rule, candidate queue,
object quantity, Evidence ownership, Naming, Preview, Document Identity, or
Estimation handoff without a separately approved benchmark.

RESOLVED, V6.22 grounded title facts and Kitchen Naming: retain the V6.21
deferred Naming lifecycle and locked Detection object contract. Build optional
`page_title_fields` during OCR/Fusion from explicit title-field label-to-value
evidence, including full-page Mistral Markdown only as explicitly marked
single-source fallback. Preserve `representation_kind` in the private
Registry-owned sidecar so deterministic preview and Naming crop selection can
prefer elevation over section. Extend the Naming response with object-local
`category_evidence`; Kitchen can cite a sink, faucet/mixer/tap, or kitchen
appliance, while strong categories such as Kitchen and Stair railing must not
publish without an object-local literal or visual cue. Do not change router,
object identity, quantity, order, bbox, evidence-page membership or View
ownership. First gate: HSL audit of title facts, selected source crops and
grounded category evidence. Then run Page23 and Ada regressions.

RESOLVED, V6.21 object-bound Naming evidence and presentation preview: retain
the V6.20 deferred Naming lifecycle and neutral File Review publication, but
make one deterministic Registry-owned front/elevation View available in two
strictly separate roles. It becomes `presentation_preview_bbox` for File
Review only, and its source crop becomes bounded visual context for Naming.
Full annotated pages and local OCR snippets remain in Naming. Do not pass the
UI preview field to Naming or Estimation, and do not change object identity,
quantity, order, evidence-page membership, or View ownership. When a repeated
title-block identifier family is a strict document majority, omit isolated
minority-family codes from the private Naming transport, so a project/file
code cannot be published as an object index. Acceptance: HSL produces stored
front/elevation previews, no `FTC201.06` prefix, and a terminal Naming audit
whose category decisions can cite object-bound visual/OCR evidence. Reassess
the P11 object split separately from Naming: it is a locked Detection-boundary
question, not a name rewrite.

RESOLVED, V6.20 Naming publication and cost lifecycle: preserve the V6.14
Detection checkpoint while repairing the V6.19 deferred Naming worker call,
show `TC1` for completed OCR plus Detection and `TC2` only after terminal
Naming, and keep File Review labels as neutral `Object NN` until one Naming
publication atomically applies the source index with the category name.
Acceptance: HSL performs one terminal Naming call, Naming cost/time appear in
the ledger and File Review, and the locked Detection object identity, count,
order, and evidence remain unchanged. File Review polling must not remount
visible metadata or object cards while no deferred work changes state.

CHECKPOINT, experimental, Detection V5.7.1 is recorded in
`notes/DETECTION_V5_7_1_EXPERIMENTAL_CHECKPOINT_2026_10_23.md`. It is not
accepted or deployed. The measured membership-edge path passes Page23 and
Adda in one run, but HSL regresses to 29 Object Islands and 10 packages.

SUPERSEDED EXPERIMENT, V5.7.1 MVP boundary experiment: start from protected
V5.6.1 checkpoint `5de4cf4`. Registry owns one full-page, non-overlapping
membership proposal for multi-View physical items. Runtime validates typed
facts, exclusive ownership and exact proof trees, but Dimension Similarity and
OCR-locality cannot overturn a valid visual membership proposal. First gate is
Page23 membership, then Adda, HSL and Metal. No extra model call, router,
Sonnet path or file-specific rule.

SUPERSEDED EXPERIMENT, V5.7.1 preserved both Registry evidence paths: direct
`semantic_facts` and membership-edge facts. V5.6 silently ignored direct
facts, so a valid typed criterion could not reach the supporting graph. Keep
the same validators and audit both paths separately.

RESOLVED, V5.7.1 local benchmark invocation: long runner commands return a
PTY session after 30 seconds and must be drained until completion. The prior
missing HSL/Metal reports were orchestration timeouts, not Detection failures.

SUPERSEDED EXPERIMENT, HSL V5.7.1 regression: a full run now completes, but produces 29
object-evidence Islands and 10 packages versus the protected 32/9 benchmark.
The visible losses are page 3 (2 rather than 3 raw Islands) and page 11 (four
raw Islands but only one object-evidence Island). Keep the V5.6.1 Island and
classification contract while isolating the membership-output change. Diagnose
Island recall and classification before considering V5.7.1 for acceptance.

SUPERSEDED EXPERIMENT, V5.7.2 isolates the V5.6.1 Registry prompt and JSON contract,
then deterministically adapts each accepted `object_hypothesis` into N-1
membership edges. HSL `v572-hsl-03` restored 32 Object Islands, but returned
10 packages. P04 was split into two complete hypotheses, while V5.6 merged
their components later through the same-page, 100-score Dimension
batch-confirmation edge `view-004` to `view-005`. The owner later clarified
that P04 may legitimately contain one to three products, so this historical
count is not evidence for either joining or splitting it. Do not use P04's
package count to justify a deterministic bridge or any other membership rule.

SUPERSEDED EXPERIMENT, V5.7.2 three-file regression evidence: Adda `v572-adda-01` passes
at 9 Object Islands and 2 packages. Page23 `v572-page23-01` returns 4/4: the
Registry emitted four forbidden singleton hypotheses, all correctly rejected,
so it created no membership edges. Metal `v572-metal-01` returns 51/11, not a
quality pass: it combines distinct marks OM-2 and OM-3 on P03, OM-1 and MP-1
on P06, and OG-1, OG-2 and OG-3 on P11 into individual hypotheses. Do not run
more regression documents or promote V5.7.2. Decide a membership contract that
can retain complete grouping without admitting singletons or merging explicitly
distinct author marks.

SUPERSEDED EXPERIMENT, V5.7.3 one-call visual-inventory and typed-pair experiment:
preserve V5.6.1 Island/classification rules, eliminate Registry package and
membership-tree output, and compile packages only from validated positive
pair facts plus Dimension Fingerprint/Weighted Similarity. Q is bounded by
concentric proximity: scored same-page pairs, one same-page fallback for an
unanchored proto-region, and only >=85 cross-page anchors. Registry output
must record full-page/crop image counts and bytes, every Registry text block's
character count, Q before/after counts, input/output tokens and their separate
costs. Do not change crop selection in this experiment, so a quality change
has one attributable cause. First benchmark Page23, then HSL, Adda, and a
membership-level Metal review. Target is a quality gate before a separate
crop/input-context cost experiment.

BLOCKED EXPERIMENT, V5.7.3 Page23 quality gate failed twice. `v573-page23-01`
returned 4 Object Islands but 2 packages because a single false
`direct_shared_structure` joined the independent shelving and door systems.
After a narrowly worded shared-member guard, `v573-page23-02` regressed to 5
Object Islands and 2 packages, with three unsupported single semantic merges.
The prompt-only route is rejected after two attempts. Do not benchmark HSL,
Adda or Metal on this state. Next diagnostic is deterministic semantic-proof
strictness: distinguish a real structural/topological identity proof from a
shared material, frame type, hardware or page-wide dimension before allowing
one typed fact to create a merge.

SUPERSEDED EXPERIMENT, V5.7.4 MVP recovery restored the exact V5.6.1 membership-first
Registry output contract, complete non-overlapping `object_hypotheses`, and
V5.6 deterministic package assembly. Retain Dimension Fingerprint and
Weighted Similarity as supporting/bridging evidence, not a replacement for
the Registry's full-page visual grouping. Retain V5.7.3 diagnostic telemetry
only: full-page and crop counts/bytes, each prompt-context character count,
Q counts, Anthropic input/output tokens, separate calculated costs and
duration. Do not add another model call, a router, Sonnet, crop changes, or
unproven semantic wording. First run Page23, then HSL, Adda and membership
review of Metal. Do not accept a single successful Page23 run as stability.

BLOCKED QUALITY GATE, V5.7.4 Page23 `v574-page23-02` and `-03` produced the
same invalid raw Registry response: five Object Islands and five forbidden
singleton hypotheses, all correctly rejected by runtime into five standalone
packages. Claude cost was `$0.018720` per completed run: 8,925 input and
1,959 output tokens; one full page plus three static crops carried 402,136
JPEG bytes, and text context was 10,821 characters. Historical successful
V5.6 traces returned hypothesis sizes `[1, 1, 2]`; current runs return
`[1, 1, 1, 1, 1]`. Do not spend on the remaining pack until the Registry
prompt explicitly reconciles a physically continuous drawing and alternate
projections of one fixture before outputting its Island inventory.

BLOCKED EXPERIMENT, V5.7.5 one-call visual-reconciliation experiment preserved the
V5.6.1 membership-first contract and V5.7.4 telemetry exactly. Before JSON,
Registry must reconcile a physically continuous depiction as one Island,
compare alternate projections, and remove singleton `object_hypotheses`.
No schema, Dimension, crop, package-runtime, router, Sonnet, or extra-call
change. Page23 `v575-page23-01` passes the narrow gate at four Object Islands
and three packages. The pack rejects it: HSL `v575-hsl-01` retains only 30
Object Islands and 10 packages, with P11 classified down to one Object Island;
Adda `v575-adda-01` retains nine Islands but merges all four sheets into one
package instead of the protected two; Metal `v575-metal-01` returns 48 Object
Islands and 10 packages, which is observational only because aggregate Metal
package count is not an acceptance signal. Do not promote or extend this
prompt direction. The reconciliation wording is too broad across sheets and
must not be tuned again without a new causal diagnostic.

BLOCKED EXPERIMENT, P0, V5.8.0 two-pass Registry: retain Fusion, candidate
Regions, View Evidence Packages, Dimension Fingerprints, Weighted Similarity,
the V5.6 deterministic graph and standalone fallback. Haiku call one is
Discovery only: full pages plus fixed enlarged regions, Islands, bboxes,
classification and Candidate Region recall, with no OCR inventory, Q,
object hypotheses or semantic facts. Call two is Membership only: fixed
Object View crops, concise View-local facts and document-context descriptions;
it cannot create, remove or classify Islands and returns only multi-View
hypotheses. Page-wide OCR spans are excluded from a View-local membership
handoff. Persist each call's token, cost, duration, prompt/context characters,
image count and image bytes, as well as aggregate cost. `v580-page23-03` is
the first valid end-to-end trace after the Registry crop sources were wired
through final validation: `$0.016990`, Registry `21.768s`, total `28.719s`.
It rejects the quality gate despite returning three packages. Discovery emitted
five Object Islands. Membership incorrectly merged the door elevations with an
unrelated angled panel, while leaving the physically continuous shelf-and-panel
depiction separate. Do not spend on Adda or HSL, tune generic semantic wording,
or promote V5.8 from this trace. The next decision is whether Membership gets
a bounded full-page visual context in addition to crops, or whether Discovery
must return explicit continuous-drawing component ownership. No Router or
Sonnet.

BLOCKED EXPERIMENT, P0, V5.8.1 Membership page-context experiment: retain the V5.8
two-call responsibilities and every fixed Island/classification boundary. Add
one JPEG page context, longest side `1024`, only for pages containing fixed
Object Views, before the existing View crops in the Membership call. It may
identify continuity and alternate View arrangement, but cannot create, remove,
merge or reclassify Islands. First gate is Page23 exact grouping: shelf with
its continuous panel, doors alone, console projections together. Record the
incremental Membership image bytes, tokens, time and cost before any wider
benchmark. `v581-page23-01` rejects the exact grouping gate: it repeated the
false doors-plus-angled-panel merge and split the two console projections after
the generic direct-shared-structure guard rejected one of their two facts.
Compared with `v580-page23-03`, page context added 81,365 image bytes, 1,047
Membership input tokens and `$0.001082`, but did not correct the false link.
The crop-only-context hypothesis is rejected. Do not run Adda or HSL, tune
semantic wording, or promote this direction. No Router, Sonnet or extra call.

CHECKPOINT, experimental, V5.10.3 two-call Registry: retain Fusion and the
deterministic graph, but separate visual discovery from commercial membership.
Haiku call one receives the rendered pages, Fusion and Candidate Regions, and
returns only immutable Islands, classifications and candidate exceptions.
Haiku call two receives the fixed inventory, page overlays, View crops and
local evidence, then returns only non-singleton multi-View hypotheses. Runtime
alone validates citation IDs and typed positive facts, computes Dimension
Similarity, compiles the graph and creates packages. Both calls use Haiku at
temperature zero. Exact display wrappers such as `[SF00123]` are canonicalised
only when `SF00123` is a known source ID, with an audit row. This checkpoint is
not accepted or deployed. Protected evidence and limits are recorded in
`notes/DETECTION_V5_10_3_TWO_CALL_EXPERIMENTAL_CHECKPOINT_2026_10_23.md`.

VERIFIED LOCALLY, pending checkpoint, P1, V5.10.6 P02 generic floor-plan classification.
The V5.10.3 HSL run retained all protected P03-P11 Island inventory but emitted
P02 as `object_evidence` because it mislabeled `representation_kind` as
`object_evidence`, bypassing the generic-plan safeguard. Repair this upstream
classification-contract breach without changing Island membership, graph,
dimension scoring or P04 package policy. Re-run HSL first, then Page23 before
any broader regression pack.

CHECKPOINT, experimental, V5.10.12 evidence, context and same-page Dimension
repair. This is a protected local evaluation baseline, not accepted or deployed.
V5.10.5 preserved P09.V3 outer dimensions but the final Dimension Graph passed
`allowed_pairs=Q`, which disabled same-page all-to-all after Registry.
Candidate Regions omitted the lower P03 and P09 sections, so their final
Islands received no Dimension pair, semantic fact or graph edge. V5.10.6
scores every final same-page object-Island pair and uses Candidate Q only for
bounded cross-page revalidation. Keep the 25 threshold and cross-page >=85
early stop unchanged. It also demotes a whole architectural floor plan to
`document_context` from its concrete description when Registry incorrectly
emits `representation_kind=object_evidence`. V5.10.7 required verbose per-page
reasoning, which pushed one HSL proposal to its 8,192-token cap. V5.10.8 keeps
the same validated all-pages/all-Islands invariant in a compact page-to-Island
ID map. It fixes the silent P09 omission without raising a token budget or
adding a call. V5.10.8 then restored all P09 Islands, but P09.V3 had no
Dimension edge because its Registry envelope ended 66 pixels above the printed
total `407`; the matching `406` was retained by P09.V2. V5.10.9 tried a Review
completeness instruction and explicitly still classified P09.V3 standalone, so
that prompt-only change was discarded. V5.10.10 attaches an otherwise-unowned
numeric fact of at least 20 in a bounded 80-180 px evidence halo only when
exactly one final Island contains it. This excludes title-block revision rows
such as 1..10 and cannot duplicate or steal a fact across overlapping halos.
V5.10.12 fixes the remaining earlier recall failure: where Mistral exposes no
graphic region on a page, Fusion derives broad, disconnected text/dimension
clusters as Candidate Regions. They only require Registry to inspect those
areas, retain the full-page rule, and never decide Islands or object identity.
Graphic-region pages retain their existing Candidate Region behavior. The
candidate log records the recall basis, including `fusion_text_cluster`.
Local HSL `v51012-hsl-01` passed the primary gate: P02 is Document Context,
P03.V1-V3 are one package, P09.V1-V3 are one package, and P09 has five
accounted recall regions, including a non-Island revision table. It produced
32 Islands and 10 packages in 124.481 seconds at $0.208045. This is an
uncheckpointed local result. Page 23 `v51012-page23-01` confirms this fallback
did not run on ordinary Mistral graphic-region pages, but exposed an independent
semantic-validation defect: generic material/frame language incorrectly merged
door and console Views. It produced five object Islands but the false packages
`P01.V1+V2` and `P01.V3+V4+V5`. Do not checkpoint or deploy. Next isolated
audit corrected the causal label for the zero Dimension pairs. This is not a
Fusion-to-final-Island ownership loss. `page-23.pdf` has only nine native text
spans, all headers, footer, page number, or two notes, and no authored drawing
dimensions. The current one-page Mistral response returns one `image` block
covering the drawing, no interior text blocks, no image annotation, and only
image Markdown. Fusion therefore never receives dimension literals such as
4130, 2345, 2695, 1760 or 3610 with usable coordinates. Treat OCR recall and
locality as a separate early evidence repair. Independently, Registry sees the
full page in both calls but split the physically continuous left shelving and
its diagonal extension into P01.V1 and P01.V2. Repair that Island-segmentation
breach before using semantic facts to mask it. Only then tighten
`matching_topology` and `direct_shared_structure` around pair-specific topology
or an actual shared physical structure. Rerun Page 23 before the remaining
benchmark pack.
Mistral native coordinate blocks remain the confirmed stable OCR path; do not
restore the rejected per-item bbox response schema.

REJECTED LOCAL EXPERIMENT, V5.10.13 Page23 OCR crop and Island-water prompt:
the isolated 200-dpi crop of the complete left shelving unit, including visible
dimensions 2695, 1760, 1660, 630 and 510, still returned one Mistral image
block, image Markdown and zero text or dimension facts. Enlarging the image is
therefore not an OCR recovery path for this provider response. The Proposal
prompt then required a 10-Fusion-pixel water gap and a continuity recheck before
creating Islands. Page23 `v51013-water-01` still returned five Object Islands:
it called the shelf `VG-P1-001` and its visibly attached diagonal extension
`VG-P1-002` independent components, then Review re-merged them into one object.
It retained the correct three final packages but did not repair the Island
boundary. Revert this prompt-only variation. Do not try another wording-only
variant. Any next repair must give an existing stage an explicit, bounded
authority to invalidate a false split, or add a deterministic image-continuity
signal that distinguishes physical body strokes from annotations.

REJECTED LOCAL EXPERIMENT, V5.11 visual-only alternatives: direct Haiku
object discovery, high-resolution retry, isolated visual membership review and
bounded nearest-neighbour visual pairs all failed the Page23 exact grouping
gate. The pair route was invalidated earlier by incorrect View envelopes, which
omitted the required console pair and introduced false neighbours. V5.11 was
never wired into the active Detection path. Do not create a page router, use
Sonnet, or tune this prompt family further.

RESEARCH RESULT, legacy V3/V4 Page23: the historical stable 3-object outcome
does not prove a universal mechanism. Both active legacy prompts contain a
literal example of the Page23 composition, demanding three objects and the
two-view console merge. The reusable observation is narrower: temperature-zero
Haiku made one full-page visual inventory before any bbox candidate constrained
it. It correctly represented the shelf as one complete assembly view, doors as
one track system and the console as two views. It then applied exclusive
ownership. Do not restore the old direct Registry, its Page23-shaped example,
or unvalidated free-text boundary reasoning. Any successor needs a separately
approved full-page-first Island authority while keeping Fusion, Dimensions and
runtime validation.

PENDING, P0, USER DIRECTION, degraded-source visual route: build a separate
Haiku-only Detection path for drawing packages whose Fusion contains no usable
spatial source evidence on every substantive page. This is an input-capability
decision, never a filename, object-count, Page23, document-type or Sonnet
route. The deterministic gate must distinguish authored, page-local MyPDF or
OCR text/dimension/graphic facts from page headers, footers and a provider's
whole-page image placeholder. On a routed file, bypass Candidate Q but retain
visual-source Dimension Fingerprints, typed semantic facts, full rendered
pages, source-quality audit, role classification, exclusive ownership,
Detection Validation, File Review and later Naming. The alternative Haiku
route first builds a full-page visual inventory before any rectangular candidate
boundary, then resolves commercial membership from that inventory. Mixed-evidence
files remain on the ordinary V5 route until a separate mixed-page contract is
approved. Acceptance must cover varied zero-source files, not a Page23 rule.

PENDING, P1, USER DIRECTION, mixed-evidence documents: define a separate
per-page capability and cross-page ownership contract. A single source-degraded
page must not discard good Fusion facts from other pages, and a visual-only
page must still be eligible to join an object evidenced on a structured page.
Do not begin this work during the V5.12 document-level visual-only experiment.

FAILED QUALITY GATE, V5.12 source-degraded visual route, Page23
`v512-page23-02`: the document-level capability gate correctly excluded a
footer address (`100`, `472`) and two adjacent OCR rows of one cable-hole note;
the document has zero usable coordinate evidence and entered the visual-only
route. Two Haiku calls returned five Object Islands and five singleton packages
instead of the required four Islands and three objects. Discovery split the
physically continuous shelving assembly from its diagonal extension, then
Membership did not create any false merge. This isolates the current failure to
full-page visual continuity in Discovery, not Fusion, Dimension Fingerprint,
or Membership validation. The experiment cost `$0.019223` and took 36.470s
wall time, including 7.035s Mistral OCR. Do not wire or deploy V5.12 from this
run. The separate mixed-evidence P1 contract remains deferred.

PENDING EXPERIMENT, P1, USER DIRECTION, ordinary V5 static-crop ablation:
Proposal currently receives every full page plus three fixed static crops
(`upper_left`, `upper_right`, `lower`). The static three-zone topology has no
established advantage and can present one continuous physical depiction as
separate partial images. Remove only these pre-Discovery crops. Retain Review
View crops, because they are produced only after the Island inventory is fixed
and therefore cannot create an Island split. Keep full pages, Fusion, Candidate
Regions, Dimensions, semantic facts and deterministic graph policy. Compare
HSL Island inventory and Page23 commercial boundaries, as well as input bytes,
tokens, cost and duration, before changing the ordinary default.

PENDING DIAGNOSTIC, P0, V5.12.1 source-degraded semantic proof: Page23
`v5121-page23-02` recovered the required four Islands without any crop, but
incorrectly merged the shelving assembly with the TV console. The only causal
semantic fact was `direct_shared_structure` based on a generic claim of the
same metal-frame "principle" or "construction methodology". Define and test a
physical-continuity witness for this fact before widening any validator: either
one View visibly contains both otherwise separate parts as one attached
assembly, or a partial View is visibly continuous with a complete View of that
same assembly. Shared material, profile, frame type, construction method or
similar dimensions are never a witness. Page23 is the first discriminator.

FAILED QUALITY GATE, V5.12.2 source-degraded semantic proof, Page23
`v5122-page23-01`: the new `direct_shared_structure` witness correctly
rejected the original generic metal-frame claim, but Review re-labelled the
same generic resemblance as `matching_topology` and `unique_geometry`. Runtime
therefore accepted six non-specific facts and merged all four Views into one
object, rather than the required three. This rules out a type-specific wording
or blacklist repair. The next approved repair must require a criterion-specific
structured witness for every semantic fact: literal author relation, paired
axis/value transform, recurring ordered topology, named distinctive geometry,
or a physical-structure witness. It must reject generic rectangles, frames,
materials, construction principles and broad visual resemblance regardless of
which evidence type the provider selects. Do not repeat Page23 until that
contract is implemented and unit-tested.

ACTIVE EXPERIMENT, P0, V5.12.5 source-degraded nested-Island resolution:
the visual-only route no longer fabricates a deterministic Dimension Fingerprint
from incomplete model transcription. Discovery locks Islands only. Membership
gets full-page overlays plus post-Island View crops and returns the sixth typed
criterion `visual_dimension_similarity`, citing both Views and concrete visible
readings. It also emits only explicit, grounded dimension conflicts, never an
absent or unknown state. V5.12.4 requires numeric readings separately from both
endpoints of a conflict and directs Membership to inspect every allowed pair for
positive proof before returning any conflicts. V5.12.5 additionally permits a
grounded `nested_duplicate_island` decision: a visually contained fragment with
no independent drawing boundary is removed before graph construction, while
ordinary overlapping boxes remain distinct. A conflict blocks that pair; a
similarity alone remains supporting and must combine with another concrete
criterion. The special route does not use batch confirmation. First gate is
Page23: four Islands and exactly three objects, with the two console projections
merged and no shelf/console merge. This is uncheckpointed and must not affect
ordinary V5.

RESULT, V5.12.4 Page23 `v5124-page23-04`: the conflict repair worked narrowly.
Five conflicts with concrete numeric readings from both endpoint Views were
accepted; two legacy-like conflicts whose second View had only material labels
were rejected. Discovery still returned five rather than four Islands, and
Membership returned no positive fact or merge edge, so all five Views remained
singletons. It also omitted the three potentially relevant console pairs from
the returned facts and conflicts. The next isolated diagnostic is an exhaustive
pair-review receipt, separate from the graph, to prove that every allowed pair
was inspected before changing any merge threshold or Island rule. The run cost
`$0.022056` and took `41.454s` wall time (`15.213s` Mistral, `25.768s` model).

REJECTED, V5.12.5 nested-Island rule, Page23 `v5125-page23-01`: Discovery
still returned five groups and Membership returned neither a nested-duplicate
decision nor semantic facts. The apparent duplicate was not actually contained
by the immutable core boxes in this run: its overlap with the larger candidate
was about `68%`, and it extended materially above it. Do not lower the `85%`
containment guard. The supported diagnosis is a fragmented continuous drawing,
not a nested duplicate. The next distinct proposal, if approved, is an Island
reconciliation relation for same-page fragments whose visual contours visibly
continue into one another. It is a segmentation repair before the object graph,
not a semantic object merge. V5.12.5 cost `$0.016119` and took `29.157s` wall
time (`3.867s` Mistral, `24.728s` model).

REJECTED EXPERIMENT, P0, V5.13.2 source-degraded representation-map roles:
Discovery emitted six representations on Page23 and Review assigned every one
an explicit role, but still created a false shelving-to-door relation and split
the two console projections. The isolated route preserved full pages and
disabled Discovery-coordinate crops because its rendered-frame boxes are not
authoritative. The failure proves that a role taxonomy followed by pairwise
semantic facts cannot replace global object partitioning. Do not tune its pair
prompt further.

REJECTED EXPERIMENT, P0, V5.14 source-degraded full-page Registry partition:
Discovery remained advisory and a second full-page Haiku call owned all roles
and one exclusive partition. Its first response correctly labelled a component
but illegally included it in a partition, which runtime rejected. Its second
response technically passed but falsely merged shelving with doors and left the
two console projections separate. The V4-style partition validator, role
coverage, exclusive ownership and graph materialization worked as intended;
the visual conclusion did not. Cost was `$0.015468`, total wall time `24.807s`.
Do not promote or continue prompt-wording variants of this two-call route.

REJECTED EXPERIMENT, P0, V5.15 source-degraded one-shot full-page Registry:
To remove the two-call map handoff, one Haiku full-page decision produced the
representation map, roles and exclusive partition together. Page23
`v515-page23-01` correctly made the continuous shelf-and-panel one assembly,
kept doors separate, and classified a detail and footer out of ownership, but
still separated the two alternate console projections. It returned four
objects, not the required three, at `$0.013936` and `32.676s` wall time. This
rules out the intermediate map handoff as the sole cause. The historical V4
Page23 result is not an acceptance target because its prompt contained a
literal Page23-shaped example. Do not copy that example or promote V5.15.
Any next source-degraded mechanism needs a document-independent way to ground
alternate-projection identity beyond free visual prose.

REJECTED EXPERIMENT, P0, V5.16 source-degraded V5.6.1 proposal consensus:
two independent 200-dpi full-page Haiku calls, with no pre-Discovery crops,
each returned the same six Object Islands and only forbidden singleton
hypotheses on Page23. The deterministic consensus correctly retained no merge
edge, leaving six standalone packages rather than four Islands and three
objects. Both calls had equal 4,678 input and 2,045 output tokens, and their
normalized maps and decisions were identical, so an identical second proposal
does not create independent evidence. The route gate, no-crop input, Island
matching and consensus materialization behaved as specified, but the quality
gate failed. The retained report cost was `$0.029806`, with latest recorded
wall time `50.068s`. An earlier command reused the same label and may have
overwritten its report, so session-level spend must not be inferred from that
single artifact. Do not tune this prompt or repeat the same consensus mechanism. The remaining diagnostic is to
compare the exact historical V5.6 rendered image transport and present visual
input with no model-contract changes, since V5.6 results cannot be replayed by
its text contract alone.

ACTIVE EXPERIMENT, P0, V5.17 source-degraded post-Discovery view crops:
retain V5.14's two distinct roles and its global exclusive partition contract.
The only changed provider input is that the second call receives the same
authoritative full rendered pages plus one padded crop for every first-call
candidate view. No static grid crop, prompt criterion, role rule, graph rule,
ordinary V5 path, or source-degraded router gate changes. Crops are created
only after Discovery and are supplemental detail, never a boundary authority.
Local structural verification created five valid crops from the historical
Page23 Discovery map, alongside the original 200-dpi full page; 45 focused
tests and `git diff --check` pass. The live provider gate was not executed:
this execution environment exposes project keys without DNS and exposes DNS
without local secrets, so neither Mistral nor Haiku was called. V5.18
supersedes this experiment's crop input.

ACTIVE EXPERIMENT, P0, V5.18 source-degraded full-page partition repair:
remove V5.17's post-Discovery crops entirely. In the final full-page Registry
response, discard only a partition whose members are all known Views already
classified as `component_detail`; persist that deterministic repair in the
decision audit. Unknown IDs, mixed detail and assembly partitions, duplicate
or missing assembly ownership, and invalid visual bases remain hard validation
errors. Ordinary V5 is unchanged. Local structural verification: 57 focused
tests and `git diff --check` pass. Provider-quality outcome remains pending,
and this repair must not be represented as a Page23 object-boundary fix.

ACTIVE RELEASE, P0, V5.19 Detection decision ledger: V5.18's source-degraded
route returned an internal usage dictionary rather than a database event. Its
missing required ledger fields caused the asynchronous batch write to lose
route choice, Islands, roles, partitions and Registry reasoning, while File
Review still showed final objects. Build a DB-ready, timestamped Detection
event for both success and validation failure. Persist it synchronously before
File Review, one event at a time; abort rather than expose an unauditable
Detection decision if that write fails. Continue storing OCR and timing
diagnostics asynchronously. Ordinary V5 decision logic is unchanged.

REJECTED EXPERIMENT, P0, V5.20 source-degraded continuity consolidation:
retain V5.19's two full-page Haiku calls and add an explicit same-page
`continuity_groups` response before roles. A deterministic core-bbox overlap
cue correctly surfaced the Page23 shelving and angled-panel pair as the only
candidate. The full-page Registry nevertheless returned an empty continuity
list, retained the panel as `component_detail`, falsely merged shelving with
doors, and left the console projections separate. The runtime consolidation
and audit behaved as specified, but the provider did not supply the required
physical-contour observation. Live visual-only Registry cost `$0.015511` for
6,881 input and 1,726 output tokens in 21.694 seconds. Reverted to V5.19.
Do not retry this prompt/schema mechanism. The next diagnostic must change the
visual evidence presented for connected-contour recognition, without restoring
static crops or treating bbox overlap as a merge decision.

PROTECTED EXPERIMENTAL CHECKPOINT, P0, V5.21 source-degraded mandatory
boundary ledger: user explicitly approved a narrower replacement after V5.20's
audit showed that the model could leave a continuity candidate unanswered. The
route keeps two full-page Haiku calls and no crops. For every same-page
core-bbox-overlap pair, Registry must return one physical-boundary decision:
`physically_continuous` plus concrete joined geometry, or
`physically_separate` plus `visible_background_gap`,
`separate_closed_contour`, or `independent_projection`. The code accepts no
silent split, unions only attested continuous pairs before roles, and writes
both the full boundary ledger and resulting consolidation audit. This does not
make bbox overlap a merge decision and does not alter ordinary V5.

Production Page23 run `run_caed454c5f6b49479d300f0b532c85c4` executed the
V5.21 prompt and supplied the required V1/V3 answer. It incorrectly asserted
`physically_separate / independent_projection` from different dimensions and
an alleged lack of common geometry, without identifying a visible separator.
The run nevertheless produced packages V1, V2 and V4+V5. This is an accepted
continuation checkpoint, not segmentation-quality acceptance. Preserve the
boundary ledger and do not add more prompt/schema variations automatically;
the next approved diagnostic requires independent visual evidence of physical
continuity. Details: `notes/DETECTION_V5_21_SOURCE_DEGRADED_BOUNDARY_LEDGER_CHECKPOINT_2026_10_24.md`.

SUPERSEDED EXPERIMENT, P0, V5.22 source-degraded local contour witness: retain
V5.21's two full-page Haiku calls and no pre-Discovery crop. Replace its
overlap-only boundary queue with a bounded local same-page core-neighbour
queue. For every selected pair, Registry must supply a coordinate-bearing
physical witness inside a deterministic local inspection corridor. A continuous
claim names and locates the visible construction joint. A separate claim names
and locates a visible background gap or separate closed contour.
`independent_projection`, dimensions, material, annotations and differing
perspective are prohibited as local-boundary evidence. Deterministic code
records whether the witness agrees with the rendered pixels and unions only
pixel-consistent continuous claims before roles. This is a source-degraded
segmentation experiment only, not an ordinary V5/Fusion/Dimension change.
First gate: Page23 must account for every local contour pair and either join
the shelving frame to its attached angled panel with a witness or expose a
failed witness in the audit. Record candidate count, witness coordinates,
pixel audit, roles, partitions, time and cost before broader testing.

SUPERSEDED EXPERIMENT, P0, V5.23 source-degraded role evidence: retain V5.22's
two full-page calls, no pre-Discovery crop and local contour audit. Change
only the final role contract. Every `assembly_view` must assert a complete
fabricated system, which can be a complete 2D elevation rather than a 3D
carcass. Every `component_detail` must either cite a same-page assembly parent
or state an explicit isolated-fragment basis. A full track/frame plus its
complete leaf, panel, bay or door sequence and system dimensions cannot be
discarded as a detail solely because it is technical or 2D. First gate:
Page23 must preserve a single shelving island, retain the door elevation as
an assembly, retain panel-only detail as supporting evidence, and merge the
two console projections only through a valid object basis. This is not a
Dimension Engine, ordinary V5, segmentation, crop or naming change.

SUPERSEDED EXPERIMENT, P0, V5.24 source-degraded overlap guard: retain V5.23's
role-evidence contract and V5.22's local contour witness. Make every
same-page overlapping core pair mandatory for contour review before applying
the bounded nearest-neighbour queue. This records the proven Page23 shelf
failure where an attached angled panel overlapped the shelving core and V5.21
accepted `independent_projection` without a physical separator. The overlap
guard never merges views itself. Registry must still return a local physical
witness and deterministic code must still accept only pixel-consistent
continuity. Regression fixture: the historical V5.21 Page23 V1/V3 boxes must
always enter the contour queue. This changes neither role semantics, object
merge, crops, Dimension Engine nor ordinary V5.

SUPERSEDED EXPERIMENT, P0, V5.25 V5.21 plus physical overlap witness: revert the
source-degraded route's role contract and non-overlap neighbour queue to the
V5.21 baseline. Retain only the mechanism that addresses the historical
Page23 shelf split: every overlapping same-page core pair must provide a
coordinate-bearing physical witness; `independent_projection` cannot explain
separation; deterministic code accepts continuity only after its local pixel
check. V5.21 already queued the historical V1/V3 overlap, so this experiment
tests the witness contract, not the V5.24 queue extension. First gate: Page23
must not silently preserve an overlapping shelf/panel split. All role,
partition, Dimension Engine, crop and ordinary V5 behaviour is V5.21.

SUPERSEDED EXPERIMENT, P0, V5.26 local-overlap witness projection: preserve V5.25's
V5.21 roles, partition and overlap-only queue. A model witness may be broader
than the compact corridor, but must overlap it by at least 4x4 px. Deterministic
code clips it to that local intersection before pixel audit and records both
raw and effective bboxes. This fixes the proven V5.25 false terminal failure
without accepting a remote witness or changing roles, partitions, crops,
Dimension Engine or ordinary V5. First gate: the V5.25 Page23 `view-003` /
`view-005` witness (850,380)-(920,450) against corridor (897,407)-(913,423)
must validate using effective witness (897,407)-(913,423).

REJECTED EXPERIMENT, P0, V5.27 source-degraded post-Discovery visual context:
the second call received padded candidate and nearby-pair crops beside the
complete 200 dpi page. Five Page23 runs produced the exact required grouping
only once. The crop queue used model-produced transport bboxes, so its claimed
adjacencies were false, including shelf plus lower console at zero pixels.
Review then used that context to falsely merge independent systems. Reject
static, candidate or pair crops before final inventory. Do not reuse V5.27's
crop-selection logic, but retain its telemetry as historical evidence.

FAILED QUALITY GATE, P0, V5.28 source-degraded direct inventory and
independent audit: four audited Page23 runs completed without crops or
validation errors, but all returned four final packages instead of shelf,
doors and the two console views as exactly three. Three runs were effectively
identical, with four assembly views and no positive relation edge at all. The
fourth made the angled shelving panel a same-page component of the shelf, but
still left both console views as separate objects. In every run the second
full-page call copied the first call's groups, roles and singleton partitions
rather than independently rebuilding the map. Its claimed console distinction
was vague "different component configuration and detailed labeling", not
concrete separation evidence. The owner constraint prevented an unowned
detail but did not establish physical continuity. Reject V5.28 as a quality
route. Do not tune its wording or re-run it. Its measured average is $0.02341
and 28.34 provider seconds per Page23 call pair. Ordinary V5, Fusion,
deterministic Dimensions and the source-degraded gate remain unchanged.

FAILED QUALITY GATE, P0, V5.29 source-degraded fixed-Island pairwise audit:
four Page23 runs were fully stable at five Islands, four technical plus title
context. The map correctly kept the continuous shelf intact and correctly
joined the two console projections through a concrete `alternate_projection`
edge. However, second-pass role assignment called the doors a
`component_detail` owned by the console without a `same_object` edge, direct
continuity, author label, matching dimensions or other owner proof. Because
the ledger compared only `assembly_view` pairs, the role removed doors before
the graph. All runs therefore returned two packages, shelf and console,
instead of three. The failure is a structural role-to-ledger bypass, not an
Island-map failure. Measured average: `$0.014472`, `19.25s`. Do not tune the
V5.29 wording or rerun it as an acceptance candidate.

FAILED VALIDATION, P0, V5.30 source-degraded pairwise preservation audit:
the first production run reached the second Haiku response, but a provider
returned a non-empty `owner_group_id` for an `assembly_view`. The schema
requires that field for every role, while the former direct-role validator
treated the irrelevant value as terminal. No Island, graph or package result
was produced. This is a role-field normalisation defect, not evidence against
the preservation contract.

FAILED QUALITY GATE, P0, V5.30.1 source-degraded pairwise preservation audit:
five Page23 production runs were stable at five Islands, four technical plus a
title context. The normalisation repair succeeded, but each graph linked shelf
to doors from a false `same_object` relation and left the two alternate console
views separate. The second call called the consoles merely similar and did not
record the full-object structural correspondence that V4.2 had used. The
route is not accepted. Preserve its neutral full-page map, no-loss role repair,
two Haiku calls and audit shape as V5.31's base.

FAILED QUALITY GATE, P0, V5.31 source-degraded pairwise structural audit:
four Page23 runs were identical at five Islands and exactly three published
objects, but the count concealed a wrong partition: shelf, console view one
and console view two. The model called doors a `component_detail` owned by one
console through a false `direct_continuity` claim, then called the two console
views distinct. The structural edge validator correctly rejected the
detail-console relation for graph insertion, but the older role resolver did
not consume that rejection and still removed the door Island before the graph.
The run therefore proves an ordering defect between role resolution and edge
admission, not a volatile visual-model result. V5.31 is not accepted.

ACTIVE EXPERIMENT, P0, V5.32 source-degraded structural admission for roles:
retain V5.31's fixed five-Island map, two complete-page Haiku calls, typed
structural witnesses and graph admission unchanged. A `component_detail` may
now suppress a technical Island only if its exact owner relation has passed the
same deterministic structural admission used for a graph edge. A rejected or
unadmitted direct-continuity claim promotes the Island to `assembly_view` and
records a role repair. No crops, Sonnet, ordinary V5, Fusion,
source-capability routing or deterministic Dimensions change. First gate:
Page23 retains doors as an independent technical object rather than silently
removing them. This is intentionally a one-factor recall repair; it does not
claim to solve the still-separate console views. Record role repairs, witness
ledger, rejected and admitted graph edges, Islands, packages, tokens, cost and
time before any next boundary experiment.

COMPLETE EXPERIMENT, NOT A RELEASE CHECKPOINT, P0, V5.32.1 source-degraded role wording and ledger completion:
preserve V5.32's Island map, two complete-page Haiku calls and structural graph
admission. Clarify that a finished separable fabrication, including a door or
door system, cannot become `component_detail` from plausible proximity,
material or installation alone. If the provider omits a required technical-pair
row, runtime appends only an audited `inconclusive` row with no visual evidence
and no graph edge. This prevents a formatting omission from failing a run, but
does not claim a missing relationship was resolved. First gate: Page23
completes with a visible runtime completion audit and preserves every technical
Island for review. Record original provider rows separately from runtime rows.

[verified, 2026-10-24] Five Page23 production runs were identical: five
Islands, four technical packages and one title context. Every provider response
contained all six technical-pair rows, so runtime completion was unused. The
model still called the door elevation a detail of one console; V5.32.1 promoted
it to an independent assembly because its claimed relation failed structural
admission. The two complete console projections remained `inconclusive`, so
the graph had no positive edge and published four objects instead of the
expected three. V5.32.1 fixes terminal pair-row loss and silent detail loss;
it does not solve complete-assembly pair interpretation and is not accepted as
a source-degraded Detection checkpoint.

REJECTED PRE-DEPLOY EXPERIMENT, P0, V5.33 visual embedding candidate prior:
before changing Detection or Railway, frozen `facebook/dinov2-small` was run
against the actual V5.32.1 Page23 Island bboxes at 96 dpi. Its intended
positive pair, the two alternate TV-console projections V3/V4, scored `0.4642`
and ranked last for both Views. False pairs V1/V4 and V2/V3 scored `0.8180`
and `0.8296` respectively and were mutual nearest neighbours. The model was
therefore trained and executable but unsuitable as an attention prior for this
technical-drawing identity problem. No V5.33 code, dependency, lockfile or
Railway deployment was retained. Do not retry DINOv2 embedding, tune a score,
or add it to ordinary V5. Any future visual encoder must first pass this exact
V3/V4 ranking gate without elevating a false pair. A core-bbox-only rerun
excluded annotation field and transport padding as the cause: V3/V4 fell to
`0.2987`, while false V1/V4 remained `0.8196`.

ACTIVE EXPERIMENT, P0, V5.34 unified rendered-page frame and bbox audit:
the ordinary V5 renderer now requests 200 DPI, matching the existing
source-degraded request. Rendering remains capped at 2,000 px on the longest
side. Diagnostics record requested DPI and each actual rendered page frame;
route labels no longer claim 96 DPI. No Island, crop, Fusion, semantic,
Dimension or graph rule changes. First evidence gate is a fresh Page23
source-degraded raw Island map overlaid on the exact 200-DPI JPEG frame. Then
audit the ordinary V5 proposal, static pre-Discovery regions, Fusion-to-JPEG
coordinate conversion and Review crops separately. Do not infer an Island
repair merely from the resolution change.

[verified, 2026-10-24] Fresh production Page23 run
`run_583c26209c264ac08040afad3b5dd66f` confirms the source-degraded page frame
is `1985x1404` at requested 200 DPI. Its five raw boxes still split the one
continuous shelf between `VG_P1_001` and `VG_P1_004`, and misplace
`VG_P1_003` over the lower left door rather than a TV-console projection. The
renderer is therefore now auditable but does not repair the primary map.

SUPERSEDED EXPERIMENT, P0, V5.35 native graphic-anchor Registry: retain the
source-degraded route only for a PDF where every rendered page contains 2-12
independent native image XObject placements, each covering 5-70% of the page.
Extract each source-authored placement into OCR/Fusion evidence with its PDF
point rectangle and map it deterministically into the actual capped rendered
frame. These are immutable candidate envelopes, not object claims: Registry
may assign their role and pairwise identity only, never draw, move, split or
replace their boundaries. The free Haiku Island-discovery call is skipped for
this source class. The remaining Haiku audit receives the whole page plus an
immutable labelled overlay, then returns the existing roles and same-page pair
ledger. Other PDFs, scans and ordinary V5 remain on their current routes.
First gate: Page23 must expose exactly the four authored drawing envelopes,
then yield shelf plus continuous panel, door system and two console views as
three object packages. Do not treat a correct envelope map alone as a package
quality pass. Record the route, source-anchor count, rejected placements,
overlay audit, cost and timing. If it passes, verify that a non-eligible
source-degraded file still takes V5.32.1 before considering a broader pack.

[verified, 2026-10-24] V5.35 re-ran the previously rejected frozen
`facebook/dinov2-small` diagnostic against the four source-authored Page23
XObject envelopes, not the former V5.32.1 model-produced boxes. The intended
two TV-console projections V3/V4 were mutual top-1 at cosine `0.8278` from
the native XObjects and `0.8316` from their rendered 200-DPI envelopes.
The false shelf-to-door pair V1/V2 was `0.4189` and `0.4440` respectively,
the weakest non-self pair. This reverses the V5.33 ranking failure because
the earlier input boxes were wrong, not because a score was tuned. The test is
diagnostic only: no production merge rule, threshold, dependency or deployment
was added. Before any integration, repeat its exact rank gate on a second
eligible native-XObject drawing and define an explicit negative rule so an
embedding can prioritize a pair for review but cannot independently merge it.

SUPERSEDED EXPERIMENT, P0, V5.36 native-XObject embedding pair priority: retain
V5.35's immutable source-authored XObject boundaries and all existing role,
ledger, witness and graph validators. For the narrow native-XObject route only,
extract the original embedded image bytes, run pinned offline
`facebook/dinov2-small@ed25f3a31f01632728cabb09d1542f84ab7b0056`, and append
only the same-page top-two cosine ranking to the existing Haiku pairwise audit.
The score cannot create a positive or negative relation, enter a witness, or
merge a package. It is recorded with all pair scores, rankings, model revision,
load status and elapsed time. Railway fetches its 88 MB DINOv2 assets at build
time and runtime loads local assets only. Warm model loading starts in the
native-graphic OCR worker, in parallel with Mistral, so an RFQ does not wait
for the first CPU initialization after OCR. Local build, offline load and 144
targeted tests pass. First production gate: Page23 must record an available
prior with V3/V4 mutual top-1, retain four immutable XObject Islands and never
publish an embedding-only merge. Do not extend this model to ordinary V5 or use
it as a numeric threshold until a second eligible native-XObject document
passes the same rank test.

CHECKPOINT, protected production, P0, V5.37 native-XObject embedding witness:
full record is `notes/DETECTION_V5_37_NATIVE_XOBJECT_EMBEDDING_WITNESS_CHECKPOINT_2026_10_24.md`.
V5.37 retains V5.36
native-XObject extraction, immutable Island map, role ledger and graph
validators. A conservative same-page mutual-top-1 pair with cosine at least
`0.80` and margin at least `0.10` over each member's next candidate becomes
typed evidence. The Registry must return its exact `embedding_reference` and
an assessment for every ledger row. For a strong pair, `different_object`
requires an explicit author distinction, incompatible visible dimensions or
physical separation of completed products. `same_object` may count the
embedding as one evidence item, but still needs a concrete independent visual
witness and two original assembly views. Embedding never creates a graph edge
alone. First gate: Page23 V3/V4 must cite `native_mutual_top1:0.8278`, produce
an admitted alternate-projection edge with a visible witness, retain four
immutable XObject Islands, and avoid a false V1/V2 or V1/V3 edge. This is
native-XObject-route-only, not an ordinary V5 rule.

[verified, 2026-10-24] Six independent production Page23 V5.37 runs were
identical: four native-XObject Islands, one admitted V3/V4
`alternate_projection` edge with exact `native_mutual_top1:0.8278`, and three
packages. V2's claimed V2/V4 ownership was rejected and V2 safely promoted to
standalone in every run. The package boundaries are accepted for Page23;
provider reasoning and naming for V2 are not. This checkpoint does not extend
the rule beyond the native-XObject route or establish cross-document validity.

ACTIVE IMPLEMENTATION, P0, V5.38 Railway DINO artifact caching: retain the
exact V5.37 Detection contract and model revision. Build the pinned DINO
artifact after the locked runtime layer and before application-source copy. A
normal code commit must not redownload the approximately 84 MB DINO weights
when Railway's standard layer cache is available. Verify the build image
contains the three required files, local-only runtime loading still works, the
V5.37 test suite passes, and a source-only deployment reuses the model layer.
Railway can evict build caches, so only a separately published image could
guarantee zero refetches after cache loss. This is a deployment-efficiency
change, not a Detection-rule change.

RESOLVED, USER-REPORTED 2026-10-25, V5.38 Railway Docker start-command override:
the Docker build, model-prefetch layer and Deploy stage succeeded, but Network
Healthcheck failed after 60 seconds. Railway Diagnosis attributes this to a
service-level Start Command overriding the Dockerfile `CMD` and passing the
literal `$PORT` to Streamlit without a shell. The owner then corrected the
Railway command configuration and confirmed the V5.38 deployment succeeded.
Do not alter the Dockerfile or Detection contract for this configuration-only
issue. The next deployment must still verify its own healthcheck and DINO
availability during a Detection run.

CHECKPOINT, V6.1, Detection document pre-analysis: the passive, page-level
technical profile is implemented and deployed. It records what each rendered
PDF page can provide deterministically, but does not change active Detection.
The profile is persisted in OCR evidence and Fusion diagnostics only. Page23
retained the protected three objects; HSL retained 10 final objects.

SUPERSEDED EXPERIMENT, P1, V6.2, expanded Fusion handoff: every bounded
page capability profile was sent to the ordinary Fusion Proposal and fixed-
Island Membership Review. The experiment did not demonstrate a quality gain
and added prompt volume. The active contract returns to V6.1: profiles remain
in the immutable OCR evidence and returned Fusion audit, but are not supplied
to either model call. The source-degraded route, router, models, candidate
regions, Candidate Q, embedding rules, deterministic graph and packages stay
unchanged.

REJECTED EXPERIMENT, P0, V6.3, no fixed pre-discovery page crops: ordinary
Registry Discovery briefly received only complete 200-DPI pages plus existing
Fusion text. The change removed the fixed `upper_left`, `upper_right`, and
`lower` crop set. It was not sourced from an Island, View or author-issued PDF
boundary, could show a physically continuous depiction in fragments, and
duplicated one full page-equivalent of pixels per page. The protected crop
contract is restored after the Adda regression below. Preserve 200-DPI
rendering, Mistral, Fusion, router choice, Candidate Regions, Candidate Q, the
source-degraded Page23 route and post-discovery View crops. A post-discovery
crop may remain a second-pass magnifier only, never create, split or move an
Island boundary.

Current 200-DPI local input measurement: HSL has 11 full pages and
added 33 fixed crops, 29,680,851 duplicated pixels and 2,854,649 JPEG bytes;
Adda has four pages and formerly added 12 crops, 11,312,000 duplicated pixels
and 830,268 JPEG bytes. These byte and pixel figures are not provider-token
estimates. Fresh production V6.3 runs confirmed `pre_discovery_region_count=0`.
HSL retained its active Island inventory, 10 packages and the same ten
review-required File Review rows. Versus the directly comparable fixed-crop
run, it saved 34,526 input tokens (142,539 to 108,013) and $0.036291
($0.187694 to $0.151403). Adda saved 12,120 input tokens (33,865 to 21,745)
and $0.041010 ($0.160950 to $0.119940), but regressed from two cross-page
commercial objects to eight page-local, review-required objects. Do not accept
token savings alone if the protected page-local inventory or commercial
boundaries regress. This experiment is rejected and the fixed Discovery crops
are restored. A later replacement must prove that post-discovery object/View
crops preserve Adda's cross-page grouping before it can eliminate them.

SUPERSEDED EXPERIMENT, P0, V6.4, route-scoped fixed pre-discovery crops: preserve
the V6.3 baseline for the deterministic `sonnet_boundary_risk` route only,
which is the unlabelled repeated-multiple-drawing-region condition that Adda
meets. Ordinary `haiku_default` Registry runs must pass `regions=[]` and no
longer construct JPEG crops. The router itself, model choice, Fusion, Page23
source-degraded route, 200-DPI rendered page input, Candidate Q, graph and
post-discovery Review crops are out of scope. Acceptance requires Adda retain
its protected two cross-page commercial objects, HSL retain the active Island
inventory, Page23 retain its protected source-degraded three-object result,
and usage confirm zero `pre_discovery_region_count` for HSL but retained
regions for Adda. Railway deployment titles for this and every later Detection
version must include the version identifier, using the versioned commit
subject as the deployment title.

REJECTED EXPERIMENT, P0, V6.6, single canonical View bbox on the Sonnet
boundary-risk route: retain V6.5 complete-page Discovery and post-Discovery
Review crops, but ask Discovery for only one `bbox` per Island. It is the
smallest View boundary containing the continuous drawing and directly attached
dimensions, labels and leader lines. The runtime mirrors it to the legacy
`core_bbox` only at the compatibility boundary, so Review crops and evidence
ownership use the same canonical geometry. Candidate Regions remain recall
aids, never bbox authority. This is router-scoped, not a filename rule: first
gate is Adda's exact two-object View membership, geometry and non-overlap.
The code is reverted to V6.5 after its first Adda gate. Do not extend this
contract to Haiku.

V6.6 Adda `run_e00376bd61e14f07a5e76d21a7d1bc49` fails that first gate: it
retains eight Object-Evidence Islands but produces four components, not the
protected two. Review correctly joins P2.V1/P4.V1 and P2.V2/P3.V2/P4.V2, but
leaves P1.V1 standalone and falsely joins P1.V2/P3.V1. Discovery also emits
overlapping canonical bboxes for the two P1 Islands and for the two P4 Islands,
despite the single-boundary contract. This rejects the one-bbox contract as
currently specified. Next diagnostic is a deterministic non-overlap/foreign-
Island admission audit before another prompt or routing change.

ACTIVE EXPERIMENT, P0, V6.7, Mistral graphic-anchor admission on the existing
`sonnet_boundary_risk` route: preserve the complete-page 200-DPI input, Mistral
OCR, Fusion, router, Candidate Q and Review, but elevate only Mistral `image`
blocks to initial page-local boundary anchors. Proposal returns one explicit
decision per anchor: `accept`, `tighten`, `expand`, or `reject`. `accept`
forces both effective Core and Envelope to the immutable Mistral bbox. A
`tighten` or `expand` needs cited page-local source facts and is rejected back
to the Mistral bbox if it captures another anchor centre or lacks the required
local evidence. `reject` requires the existing Candidate Region exception.
The raw Sonnet proposal and the deterministic admission audit are both retained.
This is a boundary contract only, not an object-identity, split or merge rule.
It must not activate for text-cluster candidates, ordinary Haiku or the
source-degraded/Page23 route. First live gate: repeat Adda and inspect all eight
anchor decisions, Island geometry, exact Counter/L-shaped View membership, and
two non-overlapping components before testing HSL or V-cabinet.

ACTIVE DIAGNOSIS, V6.7 first Adda gate: the successful live run
`run_632a5422f8264797901a286953aceb85` accepts all eight Mistral graphic
anchors and restores the intended applied P1/P4 boundaries. It still returns
three components: P2.V1/P3.V1/P4.V1 and P2.V2/P3.V2/P4.V2 are each correct,
while Review falsely merges P1.V1 and P1.V2 as one general-view installation.
This is not a V6.7 regression: pre-V6.7 run
`run_a51ffdbabcc64e79851ea8890e3a7bf5` made the same merge, while the earlier
correct run `run_d76e1c6d03374581aa84936676a5d8ad` produced the intended two
four-View components. Candidate Q contains all 28 final pairs, including every
P1-to-P2/P3/P4 pairing, but is supplied only to Discovery. Membership Review
receives no pair queue or draft hypotheses and records no negative decision for
the omitted P1 cross-page links. It instead gives the local P1 relationship a
direct, 100-point merge through an invalid "General View" explicit-document
relation. The review prompt is also internally contradictory: it asks to merge
continuous drawing extensions, then says continuity within one depiction is an
Island-boundary defect rather than pair evidence. Do not add an Adda-specific
ban. Before any identity repair, choose and test a general commercial-object
membership contract that reconciles P1-like perspective Views against existing
cross-page components, and rejects shared-sheet/composition continuity as an
author relation.

SUPERSEDED EXPERIMENT, P0, V6.8, bounded complete pair membership for the V6.7
Mistral-anchor route only: if the admitted object-evidence inventory has 2-10
Views, Membership Review receives the complete unordered matrix and must return
exactly one disposition for every pair: `same_object`, `different_objects`, or
`insufficient_evidence`. Only `same_object` may carry evidence. It needs a
direct cited document relationship or at least two independent typed facts, and
the existing deterministic semantic-ledger and merge policy validate those
facts before package membership changes. Dimensions may reinforce only a pair
that Review marked `same_object`; Candidate Q remains collected and audited but
is no longer the membership authority for this bounded gate. The pair matrix,
all dispositions, evidence counts, and timing remain in the run audit. This is
not a filename rule and does not activate for ordinary Haiku, Page23 or other
non-V6.7 routes. First and only live gate: run Adda, compare the two expected
four-View components with V6.7, then measure additional Review duration,
tokens, and cost before considering any broader route.

SUPERSEDED EXPERIMENT, P0, V6.9, criteria-then-reconciliation for the V6.7
Mistral-anchor route only: preserve Discovery and page-local Mistral boundary
authority. Membership now has three bounded stages. First, Review emits sparse
`preliminary_links`, each naming the exact pair and the first criterion that
made the pair worth testing. Second, Review must audit every preliminary pair
against all five criteria: identifier, topology, geometry, dimensions and
construction. Each criterion is explicitly `supports_same_object`,
`contradicts_same_object` or `not_visible`. Runtime, not model confidence,
computes a strong link: no contradiction plus either a direct supported author
relation or two supported discriminative criteria with two independent typed
evidence facts. Only strong links form transient reference components. Third,
every Island outside those components is compared to every reference component;
Review chooses a concrete member View for each candidate/component comparison
and again audits all five criteria. A final merge remains valid only through
accepted, cited pair evidence. General View titles, shared page, adjacency,
composition continuity, shared material, lighting and strokes cannot support a
criterion. This is not all-to-all and not a page-number rule. First gate is
Adda: retain all eight Mistral boxes, record the sparse preliminary links and
their five-criterion cards, create exactly four P1-to-component reconciliation
rows for a 3+3+2 preliminary result, and return the exact Counter and L-shaped
four-View memberships. Compare Review duration, tokens and cost with V6.7 and
V6.8 before extending any route.

PROTECTED EXPERIMENTAL CHECKPOINT, P0, V6.10, combined evidence review for the
V6.7 Mistral-anchor route only. Implementation is `1bd3c6e`, `c447b5c`,
`27e7e22`; full record is
`notes/DETECTION_V6_10_COMBINED_EVIDENCE_REVIEW_EXPERIMENTAL_CHECKPOINT_2026_10_25.md`.
Adda `run_c2ddd6be0c5b4add910d317382691d54` retained all eight Mistral boxes
and the exact two four-View memberships. It used two provider calls, 98.857
Detection seconds, 23,557 input tokens, 6,436 output tokens and `$0.167211`.
This is 31.1 percent faster and 29.5 percent cheaper than V6.9's true
three-call sum, while retaining the correct result. The aggregate event now
includes Proposal plus Combined Evidence Review. Conditional reconciliation did
not execute because every selected link was already strong. Do not generalize
this result, prune candidates, tune the prompt, or alter boundaries from this
one successful Adda run.

PENDING LIVE GATE, P0, V6.10 conditional reconciliation: before changing the
combined Evidence Review contract or expanding its route, run a document whose
sparse strong graph leaves an Island or component for reconciliation. Verify
the chosen reference member, all five criterion cards, exact final membership,
provider-call count, latency, tokens and cost. This is the first safe next
experiment after the protected Adda checkpoint.

OPEN DIAGNOSTIC, P1, V6.10 Adda local View-label ordering: page 1 assigns
`P01.V1` to the right/upper L-shaped view and `P01.V2` to the left/lower
counter, while pages 2 through 4 use the opposite positional order. Current
object membership is correct. Diagnose the source of local display ordering
without changing Mistral boxes, pair evidence, graph membership or package
boundaries merely to make labels look uniform.

PENDING DESIGN GATE, P1, document-scoped assembly classification: establish a
generic pre-membership category for drawings that describe one commissioned
assembly through an overview plus sections, component details, installation
context and hardware rather than multiple independently quotable products. The
first witness is `V_Cabiner.pdf`, a six-page vector-rich Order 1208 drawing
set. Do not route from filename, project/order number, repeated material or
page count. Existing `component_detail` is deliberately same-page-only and
must not be widened. Introduce a separate cross-page `part_of` relation within
an `assembly_set` scope, whose root may be one overview or a connected root
set. Dimension mismatch between an overall envelope and a carcass, module or
hardware detail is `non_comparable`, never negative evidence. A dimension may
contradict `part_of` only when both cited views explicitly claim incompatible
finished overall envelopes. Require a cited relationship graph from each
proposed member to the scope, using authored cross-references, visual
structural correspondence, component role, or other pair-specific evidence.
A page or Island without such a relationship remains a separate candidate,
never forcibly merged into the document scope. Detection must
preserve the component graph, source facts, quantities and confidence for
Estimation, while publishing one commercial assembly only when all included
members are evidenced. Decide the contract and benchmark before assigning an
implementation version or changing any current HSL, Page23 or Adda route.

ACTIVE EXPERIMENT, P0, V6.11 document-scope observation before Membership
Review: extend the existing full-page Discovery response with one validated,
compact `document_scope` decision. It is a semantic scope observation between
Discovery and Membership Review, not a pre-OCR router and not a fourth final route.
Allowed decisions are `assembly_set_candidate` and `ordinary_object_set`; an
assembly candidate needs a root/root-set and a cited hierarchy,
cross-reference or visual-component witness. Shared client/order metadata,
date, material, title block, page numbering and page count remain insufficient.
The decision is audit-only in V6.11: it must not affect Island boundaries,
Candidate Q, Dimensions, merge graph, commercial Objects or Estimation output.
Dimension mismatch is `non_comparable` unless two cited views explicitly claim
incompatible finished outer envelopes. First live gate: V_Cabiner returns an
auditable `assembly_set_candidate` with valid root and View witnesses;
inspect the resulting Island inventory and Objects explicitly, while no runtime
downstream decision may consume this field. Only after this shadow gate and
negative controls may a specialised `part_of` Membership Review be proposed.

ACTIVE EXPERIMENT, P0, V6.12 pre-Sonnet document categorization: replace the
former V4.2 binary model router with a deterministic scenario classifier that
consumes completed MyPDF/Mistral/Fusion evidence before any Detection-model
call. Categories are `source_degraded_visual`, `page23_native_graphic_pack`,
`assembly_set`, `ada_sparse_multi_object`, and `ordinary_object_set`; there is
no unresolved route, so all non-evidenced special cases default to ordinary.
`source_degraded_visual` remains a capability override for pages with no usable
coordinate evidence, while a source-degraded PDF with multiple native graphic
anchors retains the Page23 category. `assembly_set` is a routing class, not
proof of one final commercial object: its V1 gate is a continuous document
identifier across a majority of three or more structured technical pages, and
it must use Haiku. Only the remaining Ada-shaped boundary-risk category may
select Sonnet. V6.12 must not change Island boundaries, Candidate Q, graph
membership, scope observation, quantities or Estimation output. First live
route gates are V_Cabiner -> assembly_set/Haiku, Page23 -> native graphic pack,
Adda -> Ada/Sonnet, and HSL -> ordinary/Haiku. Audit each gate for category,
model, timing, cost, Island inventory and final Objects before considering any
membership work.

IMPLEMENTED, pending live HSL confirmation, V6.13 ordinary-proposal truncation
recovery: preserve the V6.12 category and model route. Retry Discovery exactly
once only when the initial proposal both consumes its 8,192-token budget and
ends inside a JSON string. The retry reuses the identical prompt, evidence and
images with a 12,288-token ceiling. All other invalid JSON fails immediately.
Persist both provider attempts and aggregate their measured time, tokens and
cost, so a recovered run cannot conceal the retry. First live gate: ordinary
Hasolelim HSL completes with the usual Haiku route, 35 Candidate Regions and a
valid proposal JSON. Do not treat this transport recovery as a change to
Fusion, Candidate Q, Island boundaries, routing, or membership.

VERIFIED, protected ordinary HSL checkpoint, V6.14 route-scoped scope
observation: V6.12 categorization has already selected the document scenario
before any Detection-model request, so ordinary, Page23, Ada and degraded
routes must not ask Discovery to re-classify document scope. Remove
`document_scope` from their prompt, strict output schema, audit payload and
provider response. Preserve it only for `assembly_set`, where V6.11 continues
as an audit-only observation and runtime now enforces its four roots, four
witnesses, four IDs per witness and 180-character observation bounds. Keep
V6.13's one-time truncation recovery as a rare transport safeguard, not a
normal ordinary-path cost. HSL `run_e8006a40e1fe4c68846b59b44dacaf4c` stayed
`ordinary_object_set`/Haiku, completed without retry at `$0.151403` Detection
cost, and retained 32 object-evidence Islands in ten components. Its page-2
floor plan was discarded document context. This protects the ordinary route
only. Deferred Naming and Preview defects remain separate, and future HSL
audits must preserve the full inventory, membership and cost evidence.

FAILED LIVE REGRESSION, V6.15 document metadata and
object-bound Naming evidence: retain the existing Naming prompt, locked object
identity, quantities, route selection, Discovery/Review sequence and
Estimation package. The existing Discovery response now carries one compact,
source-fact-cited sidecar for `project_name`, `design_partner`, `client`,
`author` and `document_date`; unknown is valid only without a citation. The
run record materializes those values while the citation audit stays in the
Detection usage event. After Registry locks its Islands, each object's final
Island bbox is added to its evidence refs and produces ephemeral Naming crops
in the same coordinate frame. Deferred Naming receives those object-bound
crops and only spatial OCR whose centre falls inside a locked Island. It no
longer receives full document pages on the V6.15 path. Explicit administrative
labels such as `Revision log` and `Surface schedule` are rejected as object
names. This must not change Island boundaries, object membership, quantities,
the Naming prompt, or the ordinary HSL route. Live gates: HSL must retain
ordinary/Haiku, 32 object-evidence Islands and ten components while filling
source-supported document fields and avoiding sheet-administration names;
then Page23 and Adda must retain their protected object boundaries. The first
ordinary HSL live gate failed: `run_07934b6dcbbc48bda1da8ea96e4d7d93` remained
on the ordinary Haiku route but produced 33 object-evidence Islands and 14
components, versus V6.14's 32 Islands and ten components in
`run_e8006a40e1fe4c68846b59b44dacaf4c`. The added metadata was requested from
the same mandatory Discovery response that owns Island discovery, so it is not
operationally isolated despite being described as audit-only. Its observed
values also did not meet semantic-role acceptance. Separately, the intended
object-bound Naming path did not run: the audit recorded `crop_count: 0` and
`objects_with_crop_count: 0`, so Naming fell back to whole pages. The cause is
that final normalized visual groups do not retain `evidence_class`, while the
crop helper filters strictly for `object_evidence`. Do not promote or extend
V6.15. Return to the V6.14 protected contract before a replacement experiment;
the replacement must obtain metadata outside the Discovery response, use real
Registry-owned crops, and pass HSL's 32-Island/ten-component gate before
Page23 or Adda regression.

FAILED RUNTIME OBSERVATION, V6.16 isolated document identity and locked Naming
evidence: the code passed focused local tests and preserved the V6.14 Detection
path by construction, but the first production attempt appeared to stall before
it produced a run ledger entry. It was reverted immediately to keep the V6.14
checkpoint live. A subsequent browser attempt reportedly completed, but no
corresponding run appeared in the queried production ledger, so the alleged
stall is inconclusive and must not be attributed to the document-identity code
without a correlated run ID.

ACTIVE, approved V6.17 isolated document identity, source-index Naming and
File Review metadata: preserve V6.14 Discovery, Review, routing, Islands,
proof graph, package membership and Evidence boundaries byte-for-byte. After
Registry has locked objects and File Review has been saved, derive a private
sidecar containing only each Registry-owned View ID, page and existing bbox.
Use that sidecar to make Naming-only crops and local OCR retrieval. Assign
only empty, `Unknown`, `Unlabelled`, `Untitled`, or generic `Object N` labels a
visible deterministic provisional name `Object 01`, `Object 02`, and so on.
Keep every recognized source code, including letter-suffixed `N76B` and
numeric-leading `7-6B`, as the final-name prefix followed by the semantic
description. Move File quality into Technical metadata only. The title-block
result must update the editable Project, Partner and Client fields in the
existing File Review without a full app rerun. The following V6.16 scope is
retained as V6.17 implementation detail:
preserve V6.14 Discovery, Review, routing, Islands, proof graph, package
membership and Evidence boundaries byte-for-byte. After Registry has locked
objects and File Review has been saved, derive a private sidecar containing
only each Registry-owned View ID, page and existing bbox. Use that sidecar to
make Naming-only crops and local OCR retrieval. Do not use full-page Naming
input when every locked object has a crop; retain the existing full-page path
only when a complete crop set is unavailable. In a separate deferred call,
read bounded title-block corner crops and update only still-`unknown` run
fields. `Project` maps only to project_name; `FILE NAME`, drawing identifiers,
logos and addresses cannot establish project, client or partner. Client and
Partner remain `unknown` unless their roles are explicitly visible. Neither
branch can add, remove, merge, split, reorder or rename Detection packages.
Gates: ordinary HSL remains 32 object-evidence Islands and ten components;
Naming receives nonzero Registry-owned crop evidence and returns category plus
source index where supported; HSL title block yields Project `ROOMS`, author
`Ayelet Levit`, document date `09.09.2025`, and no false Partner from
`Hasolelim_Carpentry`; Page23 and Adda then retain protected boundaries.

ACTIVE, approved V6.18 OCR-grounded document metadata and drawing indexes:
replace the unbounded deferred image-model identity call, which scheduled but
never emitted a terminal event in HSL `run_ff729e5345604d70a9f757fc4695bb76`,
with deterministic extraction from the already persisted Mistral OCR evidence.
The OCR fact `PROJECT -> ROOMS` is sufficient only for `project_name`; it does
not establish Client or Partner. Before locked Naming input is made, use only a
literal `DRAWING NAME -> code` title-block fact on an object's already locked
evidence page to replace an `Object NN` placeholder. Thus `N57`, `N60`, `N68`,
`N70`, `N76`, `N76B`, or other literal author codes can prefix the subsequent
semantic name, while an absent or conflicting code remains `Object NN`. Remove
Project name, Partner and Client from Technical metadata because they already
have editable fields above it. This must not change Detection's object count,
package membership, quantities, Island inventory, route, or Estimation package.

ACTIVE, approved V6.19 annotated source-page Naming experiment: supersede only
the V6.17 object-crop input contract. Preserve V6.14 Detection, Registry
membership, OCR, router, object order, quantities, source codes and Estimation
evidence. After Registry locks its View ownership, render each physical source
page containing at least one Registry-owned View once at the existing rendered
page resolution. Overlay every locked View bbox without fill. Each overlay must show
the immutable `object_id`, and every View belonging to one object must use the
same label and colour across pages. Naming receives those annotated full pages,
the existing locked object mapping and bounded OCR facts. It may return only a
semantic name suffix. It cannot alter object count, ownership, source index,
quantity, bbox or package membership. Record page count, source page numbers,
encoded image bytes, overlay View count and overlay-render audit in the
Detection usage event. First live gate is HSL: ordinary Haiku Detection remains
32 Islands and ten objects, Naming emits a terminal event, and the request
contains one annotated page per Registry-Island page rather than one crop per
View. Compare Naming duration, tokens and cost with V6.14 before extending the
experiment to Page23 or Adda.

LIVE AUDIT, V6.19 HSL `run_a209ce477a914e63a277ade7a6577e2e`: Detection
preserved the protected ordinary Haiku result, 32 Registry-owned Views and ten
objects. The overlay contract also materialized correctly: nine annotated
source pages (P3-P11), 32 overlays, ten object labels and 2,139,216 encoded
image bytes. However, no `locked_object_naming_deferred` terminal event exists,
neither success nor failure. The current File Review therefore shows only
deterministic source indices, not a semantic Naming result. Do not evaluate
V6.19 naming quality or cost from this run. The immediate diagnostic must add
nonblocking durable lifecycle evidence that distinguishes submitted, worker
started, provider returned and terminally persisted Naming. Separately, File
Review has two unconditional `run_every=2.0` fragments. The dynamic fragment
refreshes even without deferred work, and the metadata branch never marks its
document-identity flag complete. This is the supported cause of its perpetual
two-second refresh cycle; repair that UI lifecycle independently from Naming.

SUPERSEDED INPUT CONTRACT, V6.5, no static pre-Discovery crops: remove the three
fixed `upper_left`, `upper_right`, and `lower` images from the Adda
`sonnet_boundary_risk` route as well as the ordinary Haiku route. Retain the
same 200-DPI complete rendered pages, Fusion, Candidate Regions, router,
model route, Candidate Q, Review page contexts and post-Discovery View crops.
This isolates whether a page grid which cuts an authored drawing before its
Island is known causes the unstable Adda proposal/review result. First gate is
Adda: exactly two non-overlapping commercial components with counter Views
`P1.V2,P2.V1,P3.V1,P4.V1` and L-shaped cabinet Views
`P1.V1,P2.V2,P3.V2,P4.V2`. The next gates are unchanged Page23 and HSL
protected inventories. A no-crop result with two objects alone is insufficient:
the exact View membership and per-page Island geometry must also pass.

OPEN DIAGNOSTIC, P0, V6.4 Adda Registry instability: compare completed Adda
runs `run_d76e1c6d03374581aa84936676a5d8ad`,
`run_6776dd3ea03040c9b38f8d060863001a`, and
`run_f35b802961ce49d094759890fd42e7cc` before changing the active contract.
Mistral Candidate Regions are byte-for-byte stable at the correct page-local
boxes for pages 2 and 3, but Discovery redraws its own `visual_groups` boxes
from the full page plus static crops. The second proposal's page-2 L-shaped
envelope begins at x=490 instead of the candidate x=913, while the latest
proposal returns a corrected core. Review receives only those model-drawn
groups and their derived crops, so it cannot recover a discarded candidate
boundary. The latest Review also emits an overlapping counter hypothesis;
runtime rejects that duplicate, retains its earlier incomplete three-view
hypothesis, and consequently packages the missing page-1 counter view as a
third standalone object. Establish, by a narrow A/B, whether the fixed
upper-left/upper-right crop boundary, which cuts the page-2 L-shaped drawing,
is causal, and then propose a candidate-region-to-Island admission contract.
Do not treat image XObjects as object boxes: Adda has zero Form XObjects and
only small raster placements; its object-level candidate boxes come from
Mistral graphic regions.

DEFERRED, P2, USER DIRECTION, Detection input and cost optimisation: begin
only after the owner concludes the current correctness experiment. Assess the
full-page Evidence Inventory, Candidate Pair Q prompt rendering, static crops,
review images, output budgets and any other input/output reduction by isolated
benchmark, while retaining the underlying evidence, Q calculation and
deterministic graph unless separately approved. Do not treat HSL's currently
unreferenced facts as globally removable.

DEFERRED WORKING BLOCK, P1, USER DIRECTION, visual matching, geometry evidence
and Estimation preparation: begin only after the owner accepts the current
Detection correctness experiment. This is research and a benchmark plan, not an
approved replacement of Detection, Fusion, routing, DINO, Candidate Q or the
Estimation contract.

Current verified system map:
- Candidate Regions are recall bounding boxes, not a similarity engine. They
  originate from Mistral `image` blocks, or broad spatial clusters of evidence
  facts if no graphic block exists. They never identify objects or compare
  views.
- Candidate Pair Q / Dimension Fingerprint / Weighted Similarity is the
  deterministic mathematical comparison channel. It evaluates normalized
  dimension-chain values, occurrence, page context and normalized Island
  placement. It supplies supporting evidence only and cannot merge a commercial
  object by itself.
- The current DINO channel is `facebook/dinov2-small`, 384-dimensional global
  CLS embeddings of source-authored PDF image XObjects. It is limited to the
  narrow source-degraded native-anchor route, compares same-page placements,
  and requires mutual top-1, cosine >= 0.80 and margin >= 0.10. It remains
  visual supporting evidence and never creates an edge alone.
- Current Mistral is `mistral-ocr-4-1`, with `include_blocks=true` and block
  confidence requested. Its raw blocks, page confidence and provider response
  are retained. Normalized Fusion text facts currently retain block type, text
  and bbox, but do not copy each block's confidence values into the derived
  facts. This is a possible later quality signal only, never geometry proof.
- V6.1 PyMuPDF inspection already inventories text, image XObjects, Form
  XObjects and bounded vector summaries. `get_cdrawings()` / `cluster_drawings()`
  are not semantic dimension-line extraction and must not be sent as raw vector
  dumps to a model.

Research evaluated:
- DINOv2 can also yield patch features. Test only as a bounded local-
  correspondence supplement for already eligible, visually similar 2D views;
  it must not become an embedding-only merge rule.
- DINOv3 may be benchmarked against DINOv2 only after a license/product review
  and a measured CPU/Railway artifact experiment. It is not a current upgrade.
- LightGlue is a local-feature matcher, not a semantic or 3D-view matcher. It
  may help only with near-duplicate, scaled or rotated 2D depictions after a
  licensed detector and geometric inlier validation are chosen. It is not a
  general solution for front/side/top orthographic views.
- SigLIP 2 is potentially useful later for broad semantic retrieval or
  classification, not commercial-object identity, dimensions, materials or
  quantity.
- SAM 3 could create optional candidate masks in raster-heavy pages, but there
  is no evidence it is a strong vector technical-drawing solution. Its model
  license and resource requirements require separate review.
- MASt3R is excluded from product implementation: its published license is
  CC BY-NC-SA 4.0 and its evidence concerns photographic multi-view matching,
  not engineering projections.

Highest-value proposed research direction: an object-bound, line-aware
geometry-evidence extractor inspired by Martin Riegelnegg's 2024 TU Wien
diploma thesis, "Automated extraction of complexity measures from engineering
drawings." The thesis uses entity segmentation, arrowhead / dimension-line
processing, object-view segmentation, orthographic view-grid reconstruction,
axis assignment and OCR-to-pixel consistency. Its reported 0.731% mean
absolute external-dimension percentage error applies to 81 of 84 selected
detail drawings after excluding three OCR-failed cases. It is not evidence of
accuracy for Costerly's multi-object carpentry sheets, plans, schedules,
perspectives or incomplete drawings.

Target boundary, not current behavior:
Detection locks commercial-object identity, quantity and cited evidence pages;
then an eligible object-specific geometry stage emits auditable candidates;
then Estimation interprets construction / Material Demand; Resolver, Material
Engine and Labor Engine remain deterministic. Geometry output must preserve
page reference, object/view bbox, dimension-line bbox, linked OCR literal,
arrow/line orientation, scale-ratio consistency, axis hypothesis and conflicts.
It returns `not_applicable` or `review_required` rather than invented W/H/D,
materials, BOM or labor facts. Presentation Preview remains UI-only.

Eligibility and verification before any integration:
- operate only on object-bound technical detail/elevation/section evidence with
  readable dimensions and adequate raster or vector geometry; exclude schedules,
  title blocks, whole floor plans and unsupported perspectives by default;
- create a manually labelled geometry benchmark of object-bound furniture
  detail views, not Page23 alone; record source line to dimension literal,
  external axis/value, unavailable cases and false associations;
- compare current literal-only evidence against the line-aware candidate output;
  define precision, recall, conflict and `not_applicable` acceptance criteria
  before coding; do not promote a value to Estimation merely because it is
  numerically plausible;
- independently measure CPU, memory, latency, model artifact size, provider
  tokens/cost, license fit, HSL / Adda / Page23 regressions, and evidence-package
  compatibility before any product decision.

SUPERSEDED IMPLEMENTATION, P1, V6.1, USER DIRECTION, Detection document pre-analysis:
define a non-decisive,
page-level technical profile that records what each rendered PDF page can
provide deterministically. It must report native text availability and quality,
image XObject/Form XObject/vector-drawing inventory, rendered-page properties,
visual density and structural complexity, coordinate-bearing evidence
capability, and the cost/timing of every local inspection. The document result
is a list of immutable page profiles plus a derived summary, never one global
document type. Run it asynchronously or in parallel with the existing
PyMuPDF/Mistral work, persist an audit even if it finishes after Registry, and
do not let failure, output, model choice, Island
inventory, Dimensions, graph, packages, or File Review change during this
observation phase. V6.1 explicitly passes the compact profile audit through
Fusion diagnostics but does not add it to the Registry prompt. Acceptance
requires no-behavior-change evidence plus measured incremental critical-path
latency for Page23, HSL and Adda.

Native PDF image XObject placements are already extracted for every PDF in the
OCR worker and retained as `evidence.graphic_regions`; however, the ordinary
Fusion candidate builder currently consumes Mistral graphic regions or text
clusters, not those native placements. Treat every XObject bbox as a
source-authored graphic envelope and recall/diagnostic input only, never as an
object boundary or merge proof. The existing V5.37 immutable-anchor gate stays
separate and narrow: all rendered pages must have 2-12 independent eligible
image placements, each covering 5-70% of its page. Do not broaden that gate or
add embedding to ordinary PDFs without a separate approved experiment.

Later decision: replace layered router mutation with one auditable
`DetectionExecutionPlan` composed from independent axes, including evidence
path, boundary-risk model, Island-anchor authority and optional embedding
availability. Do not merge their criteria into one "complex document" score.
First verification artifact: profiles and no-behavior-change traces for HSL,
Page23, Adda, and a mixed-evidence PDF, including identical current routing and
Detection outputs plus measured incremental CPU, memory and critical-path
latency. Only then decide the mixed-evidence contract and whether native
XObject recall is admissible in ordinary Fusion.

ACTIVE DIAGNOSIS, P0, Processing to File Review client transition defect:
the same run completed Registry in 23.28 seconds and server-side File Review
in 26.67 seconds, while the browser recorded a 15.001-second
`processing_to_file_review` timeout. The current browser readiness predicate
requires `.file-review-card`, but the renderer produces
`.file-review-summary-card-marker` instead. This prevents the browser from
acknowledging the already-rendered File Review and leaves the Processing shell
visible. Do not alter Detection, OCR, or provider timeouts. The repair must
align the browser predicate with the actual File Review marker, retain the
existing 120 ms handoff, and be verified in an authenticated production cycle
by a terminal `browser.transition_ready` rather than only a server render.
The marker-contract repair and regression test are implemented locally. Production
verification remains required before this item can be closed.

DEFERRED, P1, USER REQUEST, Detection Processing provider-outage handling:
when Mistral OCR is unavailable, exhausted, rate-limited, or times out, the
Processing screen must never remain at its initial elapsed value. Persist a
safe early lifecycle marker before OCR, record a terminal OCR failure/timeout
with its stage and duration, and show truthful pending/fallback state while
the bounded no-OCR route runs. If the run cannot continue, expose a retryable
terminal state rather than an infinite Processing screen. Preserve the normal
parallel OCR path and do not add a second Detection call. Acceptance requires
a forced Mistral 402 and a forced timeout to reach an observable terminal or
explicit fallback state without leaking credentials or file content.

BLOCKED QUALITY GATE, V5.9 HSL `v590-hsl-04`: the cross-document run rejects
the experiment in its current form. It returned 31 raw Visual Groups, 28
Object-Evidence Islands and 12 packages, rather than the protected HSL 32/9
orientation. P03 has two rather than three Object Islands; P07 remains four
single packages; P09 splits into two; P11 has three groups but classifies every
one as Document Context, leaving no package. The Proposal cost `$0.158686`
and took `61.559s`; Review cost `$0.027967` and took `22.358s`; combined
provider time was `84.788s` (`110.223s` end-to-end). Do not tune package merge
or Semantic facts from this result. The next causal repair, if approved, is
Island segmentation: one physically continuous visual depiction is exactly one
Island even if its silhouette bends, branches or is highly non-rectangular.
Its bbox is only a padded rectangular transport envelope around that complete
connected depiction. A split continuous shelf and panel is an Island defect,
not two Views to repair downstream.

CONFIRMED ROOT CAUSE, before any later Island-reconciliation experiment: V5.9
has no explicit coordinate-frame transform between Fusion and Review. Native
MyPDF spans and Mistral OCR/graphic Regions are produced at 200 dpi; Registry
Proposal/Review pages are rendered at 96 dpi. Page23 measures 3308x2339 in
the Fusion frame and 1588x1123 in the Review frame. Proposal emitted a
Fusion-frame bbox through x=3265, but Review cropped and overlaid it directly
on the 1588-pixel image. The second call therefore receives displaced or
clipped View crops and misplaced Island labels. This invalidates V5.9 Review
quality conclusions, including its HSL segmentation result. The isolated
Page23 geometry gate now passes locally: all 200-dpi Fusion bboxes transform
to their 96-dpi Review locations, including VG-005 x=1600..3265 becoming
x=768..1567. External run `v590-coordinate-page23-02` independently confirms
the recorded Mistral 3308x2339 to Review 1588x1123 frame, 4 object Islands and
3 packages: shelf, doors, and the linked two-view TV console. It costs
`$0.022186` and takes 32.375 seconds wall time. Coordinate correctness is now
verified for Page23, but this does not validate HSL segmentation or justify
continuity unions or semantic tuning.

V5.10 benchmark state, 2026-10-23: Page23 `v590-coordinate-page23-02`
passes its discriminating boundary at 4 Object Islands and 3 packages. Adda
`v510-adda-01` produces 8 Object Islands and 2 packages, so its package count
is compatible with the known two-object case but Island membership still needs
inspection. Metal `v510-metal-01` fails the universal merge gate: 30 Object
Islands become 28 packages, including five separate packages each on P04 and
P05, versus the roughly 13-15 expected commercial objects. HSL `v510-hsl-01`
did not produce a result, because Proposal JSON truncated in an unterminated
string after 25,358 characters. This is an output-contract failure, not an
Island-quality result. V5.10 is not a checkpoint. First recover a complete HSL
Proposal response without weakening Island or membership evidence, then inspect
Adda membership and Metal page-level boundaries.

P1, pending, V5.10 benchmark failure-cost observability: the local runner
currently records only `repr(exc)` after a failed provider call and drops the
exception's available usage event, so the HSL failed-call cost is unknown in
its local report. Persist safe usage totals and diagnostics on failure, without
logging secrets or retrying automatically.

V5.10.1 HSL `v5101-hsl-01` proves that Proposal output compression is safe for
Island recall: it completes JSON and returns the required page-level Island
inventory, but all Review facts were rejected because the handoff represented
an ID and its text as `SF00123:text`. V5.10.2 `v5102-hsl-01` uses bracketed
source IDs and returns 33 Object Islands, 12 packages, 27 accepted semantic
facts and 21 merge edges. Page-level HSL Island counts meet the active
benchmark: P03=3, P04=6, P05=3, P06=3, P07=4, P08=4, P09=3, P10=3, P11=3.

V5.10.3, verified locally without a provider call: canonicalise only a source
ID in the exact display form `[SF00123]` when the interior `SF00123` is already
known in that run's evidence. Keep the raw Review response unchanged and write
every conversion to `source_id_normalizations`; unknown wrappers remain
rejected. Reprocessing saved HSL Review `v5102-hsl-01` accepts all 65 of its
semantic rows, records 65 such canonicalisations and leaves zero unknown-source
rejections. This validates citation transport only, not the commercial merge
outcome. In particular, P04 may legitimately contain one to three products, so
its package count is not a quality gate. The next provider run must compare the
same page-level Island inventory and View membership, not force P04 into one
package or toward a global count of nine.

V5.10.3 HSL provider run `v5103-hsl-01`, 2026-10-23: the source-ID repair
holds in the complete cycle. It returns 63 accepted semantic facts, no accepted
bracketed source IDs and no `unknown_source_fact` rejection. HSL keeps the
required Object-Island counts on P03-P10, P04=6 and P11=2 Object plus 2 Context
Islands, which are both within the permitted inventory range. P04 produces one
package, an allowed outcome. The run is not a checkpoint because P02's generic
floor plan is again classified as `object_evidence` and published as a singleton
package. The existing generic-plan safeguard did not apply because Registry
mislabelled its `representation_kind` as `object_evidence` instead of
`floor_plan`. Diagnose and repair that classification-contract breach in
isolation before any package or graph tuning. Timing: 165.346 seconds total,
Registry cost $0.206013.

P1, pending, V5.6.10 semantic criteria: stricter `matching_topology` and
`direct_shared_structure` wording was not regression-proven. Re-evaluate it
only after the V5.7.1 boundary strategy is measured across the MVP pack.

Historical V4 notes follow. They are retained for rationale, not the active
implementation plan.

HISTORICAL, Detection V4 commercial-boundary stability: protected checkpoint
`52c314d` retains accepted Naming, File Review, temperature-zero, complete
Evidence, and Page 23/Adda boundary behavior. Hassola LIM is the active
boundary benchmark. The MVP floor is now 9 commercial packages: N56, N57,
N60, N62, N68, N70, N74, N76, and N76B. N57 may remain one review-required
source-root package with all its Evidence, while Estimation later decides
whether to split kitchen, island and tall cabinet. The active V4 candidate
requires every retained object-evidence island to have exactly one package.
Shared physical-page Evidence remains freely reusable.
This adds no model call, router, Sonnet route, or file-specific override.
Preserve object-ID locking, full object evidence, UI-only previews, deferred
Naming, File Review timing, and TC. Next gate: fresh HSL run must produce the
9 packages with complete page-4 Evidence, then regress Page 23 and Adda.
Current model build: `Detection V4.43`, experimental, built on the protected
V4.23 passive OCR cross-check and checkpoint `52c314d`. Comment: V4.12 still
treated every N76B page-11
depiction as a partial component, then attempted to attach all three to N76B.
The failure proved that assembly/component was an invalid eligibility gate, not
that their source Evidence was wrong. V4.13 allowed any full view or detail to
support an object, but still let the model declare membership twice: a group
could be object evidence yet be omitted from the object's group list. V4.14
removes that duplicate ownership declaration. Every visual group is
object-specific Estimation Evidence and names one or more owners locally; code
derives each object's group package from that ledger. Cover/title pages,
generic floor plans, room layouts, electrical, plumbing, lighting, legends and
other non-object-specific pages make no visual group and have empty Evidence
coverage. Detection may still use them for metadata, sheet codes or navigation.
V4.15 preserves that ledger and replaces loose merge-proof type labels with
typed, page-attributed visual facts. The evidence order is explicit document
relation, dimension transform, matching topology, unique geometry, then direct
shared structure. At that stage, a non-explicit merge needed two independent
facts and at least one identity-level fact; direct shared structure alone
cannot merge.
V4.16 discards generic floor plans, title pages and title blocks from the
effective visual-group payload before ownership, proof construction, identity
pages and Estimation Evidence. An object-specific plan remains eligible only
as `object_plan`. This adds no model call, router, Sonnet path, Naming or UI
timing. V4.17 replaces the V4.14 owner ledger as the source of object
membership. The model now returns only object-specific visual groups, typed
pairwise merge facts, one component descriptor per proof-graph component, and
page coverage keyed by that component descriptor. Runtime derives every
commercial object and its `visual_group_ids` solely from the connected proof
forest, assigns ordered runtime object IDs, then resolves Evidence coverage.
An unlinked group is a singleton object, a multi-group object cannot exist
without its minimal proof tree. A physical page remains reusable Evidence for
several components, but one visual group cannot be an owner declaration for
several objects. No model call, router, Sonnet path, Naming or UI timing is
added. The HSL V4.17 failure showed that an optional top-level proof array can
still be omitted while the model returns a smaller set of object descriptors.
V4.18 replaces that optional array in the model contract with one required
`proof_parent` decision on every visual group: either `new_object_root` with a
factual reason, or `attach_to_group` pointing only to an earlier group with
typed evidence facts and a factual reason. Runtime derives the same proof
forest and object packages exclusively from these group-level decisions, and
persists every decision and its answer to "why" in the Registry audit. This
adds no model call, router, Sonnet path, Naming or UI timing. It is not a
checkpoint until HSL produces the canonical 11 packages with complete
object-specific evidence, followed by Page 23 and Adda regression gates.
V4.19 permits one exact `dimension_transform` as a sufficient attachment fact:
it must name measurements on both views and their axis or unit transformation.
"Compatible" dimensions, similar scale or one repeated number are not enough.
All other non-explicit attachments still require two independent typed facts.
V4.20 requires a persisted `dimension_assessment` for every root-or-parent
decision. Before an attachment, Detection compares readable dimensions after
document-wide unit normalization and projection/axis transformation. A
confirmed match can support the existing `dimension_transform` fact. A
confirmed conflict in the same physical axis and scope is a structural no-merge
condition, including when a shared code or sheet might otherwise suggest a
relation. It must become a root with the rejected group's ID and conflicting
measurements in the persisted factual reasoning. Different axes, whole-object
versus local-detail measurements, quantities, scale or missing readable values
are explicitly recorded as not comparable or insufficient, never treated as a
conflict. No model call, router, Sonnet path, Naming or UI timing is added.
V4.21 retains the same dimension-conflict guard but replaces the verbose nested
assessment with a compact required `dimension_status`; the existing mandatory
`decision_reason` remains the factual explanation, including rejected group and
measurements for a conflict root. This avoids exhausting the Registry output
budget on repeated explanation. JSON parse failures now persist a failed
Registry usage event with response length, SHA-256, provider stop reason and
token budget, so truncation versus malformed provider JSON is observable.
V4.22 makes the compact `dimension_status` bidirectional with typed evidence:
`confirmed_match` is valid only with an exact `dimension_transform` fact naming
measurements on both groups and their transformation, and that fact requires
`confirmed_match`. A bare status is never merge evidence. This prevents a
model's generic claim that dimensions agree from bypassing the independent-fact
threshold for a section or alternate view.
V4.23 removes that duplicated positive representation: an exact
`dimension_transform` is now the sole source of a positive dimension match.
When a same-scope dimension conflict rejects one plausible earlier group,
Detection must search every other earlier object-specific group before it
creates a root. It may attach only to an evidence-backed non-conflicting group;
otherwise the root persists a typed `blocked_merge` naming the rejected group
and both incompatible measurements. This preserves the critical no-merge rule
without forcing the model to serialize the same conclusion twice. It adds no
model call, router, Sonnet path, Naming or UI timing.
V4.24 and V4.25 were rejected experiments: making OCR `image` regions a
Registry coverage contract, then requiring a new all-island output, caused
Haiku to classify the entire HSL package as administrative. The active V4.23
cross-check instead appends the same OCR graphic-region coordinates as a
passive visual re-inspection aid. The model first identifies Visual Groups from
rendered pages using the protected V4.23 contract, then may revisit an OCR
coordinate. OCR can neither create, split, merge nor invalidate an object, and
no response field or validation requires equal counts. Runtime persists raw
OCR-region and Visual-Group counts by page on successful and failed Registry
events. No model call, router, Sonnet path, Naming or UI timing is added.
Visual Group discovery gate is provisionally met: the HSL audit found all
three N56 depictions despite only two OCR regions, and four different
subsequent files preserved or exceeded their OCR depiction count. Checkpoint:
`notes/DETECTION_V4_23_PASSIVE_OCR_VISUAL_DISCOVERY_CHECKPOINT_2026_10_19.md`.
Next gate: diagnose and repair HSL pairwise merge proof failures without
changing this protected visual-discovery contract.
V4.26 is the approved one-call structural experiment. It preserves the complete
visual-island search, passive OCR audit and temperature 0, but replaces the
incremental `proof_parent` decision with explicit staged output: complete island
inventory, mandatory `object_evidence` or `document_context` classification
with a factual reason, full typed proof graph between any object-evidence
groups, and finally packages derived by code from graph components. A document
context may not enter the proof graph. The audit persists classification reasons,
every graph observation and each package's boundary/Evidence reasons on success
and validation failure. Acceptance requires successful V4.26 runs with this
audit, then Page 23 and Adda regressions before HSL package quality is judged.
V4.27 keeps the one Haiku call, temperature 0, passive OCR recall aid and the
same proof/package rules, but serializes the response into five non-overlapping
phases: visual-island inventory, exact-once classification, global proof graph,
component packages, then page coverage. Inventory cannot carry a class; each
group receives exactly one later factual classification without changing the
inventory. The prompt also prohibits coalescing separate side-by-side views,
facades or dimension depictions into one island. Classification, graph and
package reasoning remain persisted on both success and validation failure.
Acceptance: recover V4.23-level island recall on HSL, then evaluate HSL
packages, Page 23 and Adda against the protected checkpoint.
V4.28 is approved after intermediate checkpoint `99a9fa1`. It adds the sixth
typed graph relation, `context_reference_link`: a composite view may reference
multiple independently quoted products, but this relation is excluded from
proof components and can never merge them. For an authored sheet-level root
code such as N57, Detection may split products only with separate product
evidence; Naming retains N57 and adds deterministic A/B/C suffixes in product
order. The target is N57A kitchen, N57B island and N57C cabinet, not one
commercial N57 package.
V4.29 is the approved follow-up experiment. It preserves V4.28's proof rules,
context links, one Haiku call, temperature 0 and passive OCR recall aid, but
adds an exact-once package-decision ledger after the graph. Every commercial
visual group must resolve explicitly as `part_of_proven_component` or
`standalone_package`; a context-link source is shared Evidence rather than a
commercial group. A claimed but insufficient relation cannot silently suppress
a package. Runtime verifies every decision against the accepted proof
components and persists it with the Registry audit. Acceptance: HSL succeeds
without an unproved merge, every eligible group is accounted for, and the
result is then regressed against Page 23 and Adda before any checkpoint.
V4.29 is rejected by its first HSL run, not for an inference defect: the
full 31-row ledger exhausted Anthropic's 8,192 output-token limit and truncated
JSON (`stop_reason=max_tokens`). V4.30 retains the binary outcome but transmits
only the sorted `standalone_package_group_ids`; graph connectivity deterministically
establishes the complementary proven-component outcome and runtime persists the
complete per-group ledger. This removes duplicate output without raising the
model budget, adding a call, or relaxing proof validation. The same HSL, Page
23 and Adda acceptance gates apply.
V4.31 object-plan/context-link expansion is rejected as inconclusive. Its first
HSL run reached the Registry provider but exhausted the fixed 8,192 output-token
budget and returned truncated JSON before any semantic Registry validation. The
active behaviour is restored exactly to V4.30. A privacy-safe failed-JSON
observer now persists no raw response, only the reached top-level section,
terminal property key and depth, per-section observed character counts, JSON
error position, open-string state and output-budget utilisation. Its next run
must identify which contract section exhausted the budget before a new boundary
or output change is considered.
V4.32 is the approved one-call repair for the observed HSL self-edge failure,
where the model attempted `G4 -> G4` instead of relating the N56 plan to a
different N56 view or declaring it standalone. A proof edge now explicitly
requires two different group IDs. Before the existing compact singleton-ID
declaration, the same Registry response performs one final audit of every
unconnected object-evidence group against all other object-evidence groups:
add an accepted edge to a different group, otherwise declare the group
standalone. It adds no provider call, response field, token budget, router,
Sonnet path, or validation relaxation. The self-edge remains a hard runtime
rejection. Acceptance: valid HSL graph without a self-edge, then Page 23 and
Adda regressions before any checkpoint.
V4.33 adds the sixth typed graph fact, `dimension_equality`. It is distinct
from `dimension_transform`: it records the same readable physical dimension,
unit and scope on both groups without conversion or axis remapping. One equality
is strong support but cannot merge alone; two independent equalities are
sufficient dimension proof and further equalities reinforce that proof. Before
deciding every candidate relationship, the single Registry call now assesses all
six typed facts. It serializes every positive fact on accepted merge edges but
not a quadratic ledger of negative comparisons. This adds no provider call,
router, Sonnet path, output field, token budget or validation relaxation.
Acceptance: HSL must retain its visual-group inventory, emit the common N56
dimensions as typed facts, form only valid proof edges, then regress Page 23
and Adda before any checkpoint.
V4.34 replaces directional `context_reference_link` with an undirected
`reference_link` using lexically ordered `group_id_a` and `group_id_b`.
`shared_reference_group_ids` records a general view that relates two or more
independently quoted packages. It is shared Estimation Evidence, not a package
or a commercial owner. Reference links never merge components, and every other
object-evidence group remains either a proven merge component or an explicit
standalone package. This removes the artificial context-chain rejection without
relaxing merge proof or ownership validation. It adds no provider call, router
or Sonnet path. Acceptance: valid HSL graph with N76B, then regress Page 23
and Adda.
V4.35 keeps that undirected graph but validates `shared_reference_group_ids`
only after merge components and declared standalone packages are proven. A
shared composite view must directly reference at least two distinct commercial
package anchors, not merely two visual groups or two views of one package. A
generic floor plan or room layout remains `document_context`, even if it shows
placements, and can never become shared Evidence. This adds no model call,
router or Sonnet path. Acceptance: HSL must not classify G002 as commercial or
use G031-G033 as shared Evidence; N76B must instead be proven as its own
package, followed by Page 23 and Adda regression.
V4.37 removes the final duplicate package declaration from the one-call
Registry contract. Runtime derives singleton packages from the accepted proof
graph, so a model cannot fail the RFQ merely by omitting or miscopying the
same result into `standalone_package_group_ids`. Model `objects` rows become
optional descriptive metadata only. A graph component that lacks one valid row
is preserved as a deterministic quantity-one package, receives every physical
page containing its proven visual group as Estimation Evidence, and is marked
`review_required` in File Review. The Registry audit records accepted metadata,
discarded metadata rows, fallback object IDs and deterministic page supplements.
This adds no model call, router, Sonnet path or relaxation of proof, ownership,
classification or page-coverage validation. Acceptance: HSL must complete
without a descriptor/standalone-list validation failure, then regress Page 23
and Adda before checkpointing.
V4.38 replaces the sparse provider proof-edge response with a compact,
exact-once relation ledger. Every `object_evidence` pair has six persisted
criterion states: positive, checked-negative, conflict or unreadable. Every
visual group also returns its readable dimensions once. Positive graph facts
remain concrete and page-cited; two independently recorded dimension equalities
are sufficient merge evidence and three or more are very strong. Runtime builds
provisional components and packages only after the complete ledger, then applies
the semantic proof threshold. This keeps one Haiku call and temperature zero,
but raises the Registry output ceiling from 8,192 to 12,288 tokens to preserve
the complete compact ledger. Acceptance: HSL must return a complete pair ledger
without truncation, preserve every positive dimension fact in its merge graph,
and then pass Page 23 and Adda regressions. V4.39 retains every six-criterion
pair state and positive, page-cited dimension fact, but removes the duplicated
per-group `dimension_inventory` transcript from the model response. Full OCR
and rendered pages remain the literal source record for Estimation and graph
inspection. This corrects the contradictory instruction to both return and not
extract dimensions, while preserving the rule that Detection never infers or
publishes final external object dimensions. It keeps the 12,288-token ceiling
and one Haiku call. Acceptance: HSL returns valid JSON and its full graph,
then Page 23 and Adda retain their protected outcomes.
V4.40 is approved after the V4.38-V4.39 dense pair-ledger experiments proved
that a complete negative matrix cannot fit HSL within the established response
ceiling. It restores a sparse positive graph while retaining V4.33's six typed
facts, especially `dimension_equality`, and requires the model to inspect every
pair but serialize every positive equality, transform and other typed fact only.
`dimension_equality` records direct same-axis literal matches;
`dimension_transform` records a separately named unit or axis remapping. Both
may be present on one pair. Runtime derives components from accepted merge edges
only. A weak, cyclic, duplicate or otherwise unusable individual relation is
persisted as a rejected candidate and cannot fail the RFQ or erase unrelated
packages. Every unmerged object-evidence group becomes a quantity-one,
review-required standalone with its physical page Evidence. `reference_link`
is undirected, non-merging Evidence annotation: it adds linked pages to each
related package but cannot hide a standalone or block validation. Generic floor
plans remain `document_context`. This keeps one Haiku call, temperature zero,
full OCR and page Evidence, without Sonnet or retry calls. Acceptance: HSL
completes with every retained group assigned exactly once to a package, accepted
and rejected relations visible in the audit, and all positive equality and
transform facts persisted; then regress Page 23 and Adda before checkpointing.
V4.42 replaces the invalid V4.41 full pair ledger with the accepted V4.40
positive-fact graph. It keeps one Haiku call, temperature zero, full island
discovery, graph-derived packages, page Evidence and quantity-one standalone
fallbacks. Before the graph, the model records each retained group's literal
dimensions once in a linear source index. It then emits only positive typed
edges: `same_object_view`, `object_detail`, `reference_link`, or
`supporting_relation`. A supporting relation preserves one positive fact without
silently merging or sharing Evidence. Packages derive only from accepted merge
edges; every unmerged object-evidence group becomes review-required standalone.
An invalid dimension index is observable but cannot abort otherwise proven
packages. The HSL acceptance target is a completed File Review, every retained
group assigned once, N57 permitted as one source-root package for MVP, N76B
retained as its own dimensioned standalone when unconnected, and no quadratic
negative-pair output. Then regress Page 23 and Adda before checkpointing.
V4.43 retains one temperature-zero Haiku call and the V4.42 island and
classification stages, but removes model-owned graph, package, coverage and
metadata declarations. The model returns only complete visual islands,
per-island classification, and literal typed source dimensions without unit
conversion. Runtime checks every retained pair, records one exact equality as
support, accepts two independent matching overall dimensions or an independently
proven two-reading axis transform as a merge, and persists all resulting facts,
conflicts and graph audit. A single literal
`DRAWING NAME` code in an OCR title-block table may build a review-required
source-root tree for its sheet. It cannot override a direct same-kind overall
dimension conflict. Invalid model dimension inventory yields auditable,
quantity-one standalone packages rather than an RFQ failure. Generic plans,
title pages and title blocks remain out of Estimation Evidence. Acceptance:
HSL completes with N57 as an allowed whole source-root package and N76B
separate, then Page 23 and Adda retain their protected outcomes.

V4.44 is an approved isolated dimensions-only graph experiment. It preserves
the V4.43 visual-island and classification stages, one temperature-zero Haiku
call and full OCR Evidence, but replaces the provider's unbounded local-
dimension transcript with at most one maximal outer-envelope chain on each
readable horizontal and vertical axis. A direct outer total wins unless a
continuous outer segment chain sums to a greater span. Runtime alone sums
literal segments, compares all retained pairs, and writes only
`dimension_equality` facts. Equality permits up to one-percent drawing drift,
including 406 versus 407. The global document unit is read deterministically
from explicit OCR markers before Registry; bare values inherit it only when all
visible unit markers agree. No author-code root, transform, topology, conflict
or other relation type participates in this graph experiment. Acceptance:
inspect the HSL graph for maximal chains, computed sums and equality edges
before evaluating object packages, then decide whether this becomes the new
graph foundation or is reverted to V4.43.

V4.45 follows the failed HSL V4.44 run. It keeps the same one-call,
dimensions-only graph scope but makes the island to chain binding explicit:
one separately framed, dimensioned or positioned drawing is one immutable
visual group, even when it depicts the same product as its neighbour. The
model may return no chain for an unreadable axis. Runtime canonicalizes only a
completely empty synthetic chain to that existing no-chain state, preserving
all literal measurements. The graph remains only deterministic
`dimension_equality`; no packages, ownership, codes, transforms, topology or
other proof types are part of this experiment. HSL acceptance: the graph must
retain valid chains when another group has no readable outer size, and expose
the obvious external-width comparisons before any later object-assembly work.

V4.46 keeps V4.45's one OCR pass, one temperature-zero Registry call and
dimensions-only graph scope, but replaces each OCR image annotation's flat text
with structured literal geometry. Every image bbox now returns: the complete
verbatim text, `declared_dimensions` such as `H=60`, and one
`page_horizontal` plus one `page_vertical` outer-dimension observation. Each
axis explicitly states `readable` or `not_shown_or_unreadable`; no synthetic
blank chain is used. `H`, `W`, `D`, `L`, `Ø`, `R`, `T` and `THK` are literal
source symbols, not inferred object boundaries or chain segments. Detection
receives those facts separately, so `H=60` cannot be substituted for a nearby
literal chain segment. Acceptance: on HSL, page 4's `H=60` remains a declared
height fact while its horizontal `331 = 64 + 203 + 64` chain is independently
reported; measure the unchanged one-pass OCR timing before any Vision Object
Detection experiment.

V4.47 rejects V4.46's request that OCR infer horizontal or vertical geometry.
It restores the prior text-only bbox annotation and deterministically extracts
only exact symbolic literals from that transcription: `H=`, `W=`, `D=`, `L=`,
`T=`, `THK=`, `Ø` and `R`. The parser preserves page and source bbox, but does
not derive a chain, sum values, select an axis or attach a commercial object.
The Registry still owns all envelope-chain interpretation. Its diagnostics now
store a page-and-island comparison: model-attributed OCR literal IDs, literal
candidates on that page not attributed to the island, and the model's own
horizontal/vertical chains. Acceptance: HSL returns to the V4.45 OCR timing
range and island recall, while the audit exposes OCR and Registry dimensions
side by side before any graph or package change.

V4.48 is the approved native-PDF-text evidence experiment. It preserves the
single Mistral OCR pass, the V4.47 text-only annotation, temperature-zero
Registry, Visual Group discovery and dimensions-only graph scope. While Mistral
OCR reads rendered pages, runtime extracts authored PDF text spans with their
rendered-page coordinates. Deterministic code merges both literal sources into
one ordered OCR evidence package without resolving conflicts, inferring
geometry, creating object boundaries or changing the graph. Every text span
retains `native_pdf_text` or `mistral_ocr` provenance. Detection receives both
conflicting values and must visually resolve them. Scanned or raster-only PDFs
remain supported because an absent native layer is non-fatal. Acceptance: HSL
page 3 exposes the second elevation's `63, 61, 46, 47, 77, 64, 358` native
spans with page-pixel coordinates alongside the existing Mistral output, then
run the existing HSL Detection benchmark before changing any graph rule.

PENDING, P1, USER REQUEST, Detection island-view typology: after the current
outer-dimension extraction experiment is verified, add a separate, evidence-only
classification for common fabrication depictions. An elevation, front, end or
section view should expose width plus height; a plan/top view should expose
width plus depth. This is not permission to infer a missing measurement or a
commercial-object boundary. Define the types and their observable criteria,
then validate them independently against HSL, Page 23 and Adda before allowing
them to affect equality or later object assembly.

PENDING, P1, USER REQUEST, Detection Registry output and latency optimisation:
after the commercial-boundary experiment reaches a valid HSL graph, remove only
proven duplicated model output while preserving all inspectable typed facts and
the complete Estimation Evidence handoff. Prioritise code-derived explanations
from proof facts, deterministic page coverage from accepted groups and context
links, and compact typed classification bases. Do not shorten visual-island
descriptions or proof observations merely to reduce tokens. Measure input and
output tokens, first-token and total generation time, price and HSL/Page 23/Adda
regression behaviour before accepting it. Output reduction is a latency goal as
well as a cost goal; it must not add a model call or weaken validation.


PENDING, P1, USER OBSERVATION, stale Processing cycle after New Estimate:
investigate the authenticated-browser sequence in which a prior saved estimate
is still visible, the user starts New Estimate, and Processing remains on an
old cycle until refresh. Do not attribute this to OCR or Detection without
evidence. Reproduce against the deployed version and distinguish a stale
browser/session or route state from a genuinely active processing run. The
acceptance condition is that an old estimate cannot be presented as the active
new cycle, and a failed or abandoned cycle gives an explicit recoverable state.

DEFERRED, P1, USER DECISION, Detection external envelope dimensions: do not
make W/D/H extraction a Detection critical-path objective or an Estimation
precondition. Show only directly evidenced values as optional File Review
context and preserve unknown values otherwise. Trigger: a future dedicated
object-view and dimension-chain evidence architecture, approved separately.
The 04.10 original-OCR projection experiment is not a candidate implementation:
the current direct-PDF OCR result has no object-local drawing text to project,
the private evidence bucket accepts images rather than JSON, and the worker was
reverted. Before reopening, approve the object-local OCR evidence contract,
storage format and single-pass OCR profile, then test it without altering
Detection, quantity, deferred Naming or Preview publication.

DEFERRED, P2, USER REQUEST, Legal template research: review
https://github.com/General-Legal/legal-templates/ and identify reusable clauses,
document structures, drafting patterns, or process safeguards for Costerly's
future legal work. Recommend only evidence-backed adaptations that fit the
existing Terms, Privacy, Customer Content, and consent-release model. Do not
copy or implement templates automatically, and do not reopen the closed 3.11.1
legal release. Trigger: owner explicitly starts a new legal work block.

COMPLETED AND OWNER-ACCEPTED, 3.16.1 Partners workspace foundation: Partner is the required top-level entity.
Organizations use one company-scoped identity with Partner and Client roles;
one organization may hold both roles. A Project belongs to one Partner and may
reference one Client. Finalized estimates become immutable Project Versions.
The production interface is one Partners page with shared header navigation,
native expandable Partner rows, and nested Project rows showing Project,
Client, calculation date/time, total, and PDF. The current-page Projects action
is omitted. No Partner, Project, or Version detail routes belong in this stage.
Permanent records are not created before Final Approval.

COMPLETED AND OWNER-ACCEPTED, 3.16.2 Final Approval: replace Generate Proposal with one Final
Approval action available only after every object is priced and approved. The
action atomically matches or creates Partner and optional Client roles, matches
or creates the Project, assigns the next version number, and stores an immutable
JSON snapshot of Objects, project costs, and totals. Repeated approval of the
same estimate is idempotent. Final Approval remains on Objects and changes to a
pale green Approved state.

PENDING, 3.16.3 Processing handoff polish: after the current File Review
transition regression is removed, evaluate holding the completed Processing
screen slightly longer so the next fully styled File Review replaces it in one
perceived frame. Measure the existing Detection completion, server render,
target visible, and target styled boundaries first. Do not add a fixed delay
unless it improves the real production transition without increasing total
time unnecessarily.

COMPLETED AND OWNER-ACCEPTED, 3.16.4 Client Proposal PDF: Final Approval generates a private PDF from
the immutable approved snapshot. The header uses only populated Company
Contacts and the company logo. The commercial body contains Project, Partner,
optional Client, Objects with quantity and sale prices, Delivery, Installation,
VAT, and totals, with no self cost. Partners exposes the latest proposal through
a short-lived signed PDF link. The private production bucket was provisioned
and its upload, signed URL, and cleanup cycle verified. Remaining: authenticated
production acceptance of Final Approval and PDF download.
The owner refined the completion flow: Final Approval remains on Objects,
changes to an Approved state, and reveals a download row below Installation.
That row contains Client Proposal / Download PDF and Project Summary / Download
XLS. XLS remains disabled until the later consolidated project materials export
is implemented. The Partners header keeps shared navigation but omits the
current-page Projects action.
The approved Objects layout stacks each download action below its title. Client
Proposal stays in the first Objects column; Project Summary starts exactly at
the Installation input axis. The duplicate Project Summary label in the totals
footer is removed, and the Approved action uses a pale green completed state.
Project Price shares the exact Project Summary axis, Project Total retains the
rightmost axis, and VAT occupies the column between them.
VAT is centered between the unchanged Project Price and Project Total grid
lines. Proposal downloads use Project_Partner_YYYY-MM-DD.pdf as the external
filename while private storage paths remain immutable internal identifiers.

PENDING, 3.16.5 Project Summary XLS: generate a project-wide purchasing list
containing ALL materials AND work across approved Objects, per21November owner
clarification. Aggregation/export rules still need agreement. Its controls are
explicitly omitted from the current Objects V2 interface. The disabled
Project Summary / Download XLS control is the reserved UI entry point. Define
aggregation, duplicate-material merging, units, quantities, source prices, and
supplier fields before implementation.

PARTLY SUPERSEDED, DEFERRED REMAINDER, P1, USER REQUEST,
3.16.6 Unknown Partner completion path. Owner27November2026 explicitly replaced
the reserved Unknown Partner group with optional Project/Partner/Client metadata:
missing fields are omitted, no fictional names or organization rows. The old
group requirement is cancelled, reference3.16.6 retained. Required Generate
Proposal completion is being repaired under the active Labor V3 continuation,
reference3.17.4.6, without starting a new Projects UI block. Assignment of a real
Partner later, preserving immutable versions/PDF/totals/history, remains deferred
until owner resumes Projects work. No new group/assignment UI is authorized here.

COMPLETED, OWNER-ACCEPTED, P0, USER REQUEST, 3.16.7 Price Lists rebuild:
replace the legacy
material-only Price Source flow with a source-first tool that keeps materials,
Material Jobs, excluded consumables, supplier identity, VAT,
review, and durable extraction state distinct. Stage 1 is the additive data
contract: retain source supplier spelling and aliases, link an operation-service
row to the existing global `reference_operations` catalog, and persist private
supplier operation offers separately from material offers. No existing source
or material offer is reclassified automatically. Detailed contract:
`notes/PRICE_LISTS_REBUILD_3_16_7.md`. The 2026-10-07 closure contract makes
supplier resolution, material and offer merging, VAT evidence, source lifecycle,
final-cycle UI, permanent deletion, and minimal Needs Review the P0 completion
scope. Owner accepted the ordinary-source extraction path on 2026-10-09.
Supported JPEG, PNG, PDF and mixed batches retain independent source handling
and merge only on the canonical supplier plus invoice identity. Price and Unit
are the only Review reasons. The scanned multi-invoice-PDF router remains
explicitly deferred in `notes/PRICE_LISTS_CHECKPOINT_3_16_7_2026_10_08.md`.
A later Estimation resolver consumes accepted offers only and is not a reason
to reopen frozen supplier ingestion behavior.

ACTIVE, P0, USER REQUEST, 3.17.1 Unified material taxonomy, identity, brands,
and Supplier Operations: establish one bilingual, structured normalisation contract
for Price Source, company catalog, Israel Price List, Detection and Supplier
Operations. Canonical display order is entity, primary attribute, brand, then ordered
secondary attributes. Supplier SKU remains supplier-scoped evidence only. The
work includes Hebrew/English aliases, OCR-tolerant variants, department-scoped
brand aliases and a Supplier Operation route to reference operation plus supplier
operation offer, never a material offer. It must preserve the frozen 3.16.7
supplier, VAT, source lifecycle and UI paths. Contract:
`notes/MATERIAL_TAXONOMY_3_17_1.md`.
Owner accepted the five production departments (Wood, Metal, Glass & Plastics,
Stone, Coating), distinct entity roles, and multi-department affinity for
Hardware and Consumables. 3.17.1.3 is active: complete the Material Family
Matrix, including primary and secondary attributes, family-scoped brands, and
eligible operations. Thickness and other identity attributes do not alter
operation eligibility; no operation is mandatory. Contract:
`notes/MATERIAL_FAMILY_MATRIX_3_17_1.md`.
Owner accepted the Company Price Catalog structure on 2026-10-11: its six
top-level sections are Wood, Metal, Glass & Plastics, Stone, Coating and
Hardware. Hardware is a catalog section, not a production department, and no
longer maps to Wood. Keep Consumables excluded from company-catalog persistence
and preliminary-estimate selection. Rename the existing Material Jobs UI to
Supplier Operations.
Material Family Matrix and staged Operation Dictionary accepted by owner on
2026-10-10. The next gate is source-backed time priors and formula parameters
by recipe, beginning with panel-saw and CNC-router sessions. Shared setup and
cleanup apply only within one compatible route and machine session, never
across different machines. Contract:
`notes/OPERATION_DICTIONARY_3_17_1.md`.
Existing Labor evidence has been recovered for this gate: source audit,
baseline, Furniture Core recipes/formulas and route catalog. It must be
reclassified before use because the current engine has 53 flat v0 baselines,
while the broader library mixes source-backed, equipment-bound and derived
priors.
Owner accepted the deliberately incomplete Operation Dictionary v1 on
2026-10-10. Missing operations remain a controlled gap list for a later
versioned expansion. They must not be folded into a similar operation or given
an invented time value.
Owner confirmed the approved new semantics for Hardware, Consumables and
Packaging on 2026-10-10. They will be rebuilt as entity roles in the new
canonical catalog model: Hardware and Consumables have one or more
production-department affinities for retrieval/context only; Packaging has no
production department. The owner also authorised a direct rebuild rather than
legacy product compatibility because the current catalog is transitional and
unused. Internal readers still require complete replacement and verification.
Architecture checkpoint:
`notes/CATALOG_ARCHITECTURE_MIGRATION_3_17_1.md`.
Terminology accepted on 2026-10-10: `Material Resolver` resolves canonical
material identity, `Material Engine` calculates purchasable quantities, `Labor
Resolver` resolves selected operations to route/recipe/machinery session, and
`Labor Engine` calculates staged labor. Sheet-material quantity is nesting and
whole-purchase-unit rounding at project scope, not a generic waste percentage;
V1 does not credit offcuts across projects. Material identity, material supply,
Price Source and labor review states remain separate.
P0, USER REQUEST, 3.17.1 catalog-gap provisional estimate and Staff review
inbox: every review state must still produce an explicitly provisional estimate
rather than block calculation. A bounded research pass may propose a material,
source price, operation or route with provenance, confidence and assumptions.
It is stored only inside that estimate, never as a candidate or provisional
catalog row. Each gap creates a deduplicated internal review job carrying the
source evidence, case-local assumption, calculation trace, gap type and
reoccurrence count. A staff reviewer later creates the authoritative catalog
record separately, if justified. Build the data contract, job lifecycle and
Staff Admin review interface after owner approval of the fallback policy.
Implementation started on 2026-10-11 from checkpoint
`notes/CATALOG_REBUILD_CHECKPOINT_3_17_1_2026_10_11.md`. Increment 1 adds
only the catalog-V2, case-local-assumption and Catalog-Gap-Job contracts in
`db/sql/2026_10_11_catalog_v2_contract_foundation.sql`; it does not apply the
migration, switch readers, write research into canonical catalog rows or expose
the Staff Admin Inbox. Contract: `notes/PROVISIONAL_ESTIMATE_CONTRACT_3_17_1.md`.

Decision correction, 2026-10-13, Material defaults versus assumptions: a
Family Default is not an assumption and never alters OCR evidence. It may fill
only a missing Pricing Key fact after the material family itself is proven,
then continues through the normal Company-first, Israel-second Resolver path.
Its trace records each policy-applied value. A missing family is not eligible
for a Family Default. A deterministic construction rule may make a
case-local `material_family_assumption` from object type and part role, for
example a kitchen-cabinet carcass to melamine-faced particleboard; it remains
review-visible because the input did not prove that family, but it is not a
Catalog Gap. A complete uncommon specification with no Company or Israel
candidate is the separate `catalog_gap_assumption` path and creates the
deduplicated Catalog Gap Ticket. Initial Family Default values require an
owner-approved, versioned baseline matrix rather than implicit selection from
whatever prices happen to exist.

Implementation increment, 2026-10-13, 3.17.4.1: `reference_material_family_default_variants`
stores ordered default variants anchored to an active Israel pricing identity.
The V3 Material Engine applies a variant only to a proven family with missing
facts, verifies that anchor still has an active material-only Israel price,
and persists the applied values in the Material Plan trace. The initial matrix
contains raw MDF 17 mm and raw plywood 17 mm because each has a live Israel
candidate. LDSP 15/17 cannot be activated yet: the active Israel Reference has
no corresponding price identity, which is a catalog-enrichment task rather
than a reason to invent an anchor. Missing-family construction assumptions are
not part of this increment.

Reader/UI scope is mandatory, not a later cosmetic pass: migrate Price Source
ingestion and review/list behaviour, Company Catalog, Estimation/Object Detail
and Staff Admin to the same V2 taxonomy contract. Preserve the accepted Price
Source rule that departments/families without an eligible material row are not
rendered. A Stone row appears after it is standardised into an active Company
Price Catalog offer; a future Israel Catalog link or curation signal never
blocks that publication.
The approved Price Source migration sequence and protected behaviour are in
`notes/PRICE_SOURCE_V2_UPDATE_PLAN_3_17_1.md`.
P0, COMPLETED, 3.17.2.1 Global-Market catalog contract and deterministic
migration plan: owner approved the full
international architecture on 2026-10-11. The canonical chain is Global
Catalog -> Market Catalog (Israel first) -> Company Price Catalog. Checkpoint,
production evidence inventory, mapping rules and cutover gates are in
`notes/GLOBAL_MARKET_CATALOG_CHECKPOINT_3_17_2_2026_10_11.md`. This task
reconciled the unapplied V2 contract with that chain and created an executable
deterministic migration plan before any production SQL application, reader
cutover or legacy-data deletion.
P0, COMPLETED, 3.17.2.2 Global family registry seed: created the approved Global
family vocabulary, primary and secondary attribute contracts and possible
operation eligibility only. The seed must not import legacy rows, construct an
Israel listing, write a Company offer or change a reader. `stone_edge_profiling`
remains excluded until its separate operation and Labor baseline are approved.
P0, COMPLETED, 3.17.2.3 Israel-market projection and strict backfill:
only a row with a proven approved family and that family's required primary
attribute may create a Global model and Israel variant. The 2026-10-11
production dry-run permitted and production backfill created 3,793 active
Global-model and Israel-listing records, excluded 247 consumables by policy,
and retained 408 review rows. No missing thickness, diameter or other primary
attribute was invented to improve this coverage.
P0, COMPLETED, 3.17.2.4 Material Resolver V2 identity bridge: the Estimation
publisher now reads active V2 Global models, Israel market listings and their
approved legacy mappings. It enriches only the 3,793 mapped legacy rows with
their V2 identity, while retaining all 4,448 legacy rows in the resolver
index. The 247 policy-excluded and 408 review-required rows therefore remain
available as fallback evidence and cannot make an estimate disappear. Legacy
material IDs remain the temporary price-identity bridge until the pricing
catalog and Company Price Catalog are migrated to V2 links.
P0, COMPLETED, 3.17.2.5 Company Price Catalog V2 forward bridge: a
Price Source row that has already proved its legacy reference-material identity
now projects deterministically to its Israel Market Listing. The projection
preserves staff-reviewed mappings, records bridge evidence, and cannot fail or
invalidate the frozen Price Source identity flow. The current catalog has 29
items but no proven reference-material links, so no historical item was
guessed or backfilled from its name, price or supplier SKU.
P0, COMPLETED, 3.17.2.6 Source Agent taxonomy adapter and Price Source sections:
Source intake now recognises Stone families and emits V2 family/role/production
department evidence for every deterministic taxonomy match. Hardware is a
standalone Company Price Catalog section, never a Wood row. Price Source now
renders the approved six sections, Wood, Metal, Glass & Plastics, Stone,
Coating and Hardware, and Material Jobs is named Supplier Operations. The
adapter is evidence-only: it must not auto-create a Global model, Israel
listing or Company offer when no proven catalog link exists.
Stone design coverage is complete for current kitchen and furniture scope:
natural, engineered, sintered, porcelain/ceramic, solid-surface and terrazzo
families, countertop-like uses, brands, attributes and possible operations are
defined. The subsequent implementation must create the approved
`stone_edge_profiling` operation only together with its route, driver schema
and Labor baseline. It must not be added as an unpriced catalog label.

ACTIVE, P0, USER REQUEST, 3.17.2.7 Hardware brand and Product System registry:
move the 15 curated Hardware manufacturers from the Source Agent-only vocabulary
into the V2 Global registry, with family-scoped brand aliases and a catalogued
Product System layer. Source evidence may recognise an exact system such as
Blum MOVENTO only after the Hardware family is independently established. A
recognised system may supply the known manufacturer; neither it nor any raw
supplier SKU may invent a nominal length, load class or Global model variant.
Seed only manufacturer-published systems, not every SKU or price offer. The
first scope covers drawer slides and systems, lift/flap mechanisms, door
systems, storage systems, connector systems and hinge systems where the brand
publishes a distinct named line. Product variants and supplier-SKU-to-variant
crosswalks remain staff-authoritative later work. In the same pass, audit
Source Agent static registries against V2 and record unmigrated vocabulary;
do not silently treat it as V2 data.

ACTIVE, P0, USER REQUEST, 3.17.2.10 Estimate Ready Material Resolver:
the Material Pricing Key registry is applied for all 54 active Material Family.
Blue and Green are Estimate Ready: both have a complete Pricing Key, required
purchase format, valid active price and estimation unit; Green also has an
Israel canonical link. Yellow lacks a Pricing Key or required purchase format,
and Red lacks family identity. Complete offer-level purchase format, Source
normalisation and Price Source display, then make Blue and Green eligible for
deterministic selection. The future Material Engine selects minimum total
purchasable cost at document scope, not merely the cheapest unit price.
Contract: `notes/MATERIAL_RESOLVER_SELECTION_POLICY_3_17_2_9.md`.
Current stage: broaden the Global family supply-format registry from verified
Israeli and manufacturer catalogues, normalise ft/cm/mm source notation, and
complete a one-sided format only where exactly one active candidate matches.
The owner must apply `2026_10_12_correct_company_offer_formats.sql` before
this stage can be deployed or tested in Price Source.
Implementation state, 2026-10-12: Resolver and the Price Source indicator
now derive Estimate Ready from the active Global Pricing Key policy and the
specific supplier offer's purchase format. Blue and Green are eligible;
Yellow and Red remain excluded. Pending production verification with a fresh
source cycle. Multi-candidate total-purchasable-cost selection remains the
subsequent Material Engine scope.

Implementation update, 2026-10-13: every source route now converges through
the same Family-first deterministic normalization contract after extraction.
Structured XLS/XLSX columns enrich literal source evidence without replacing
the raw supplier description. The contract extracts only the proven Pricing
Key facts for its Family, including profile section/wall, stone type,
coating system and sheet dimensions. The Global pricing-identity generator
now projects only policy-complete existing materials into V2 classes and does
not invent a missing key or price. Its read-only production dry-run found 364
policy-complete classes from 4,515 Global materials, with active source model
prices for 300. The next fresh-source verification intentionally ignores
legacy Company Catalog rows that the owner will delete before re-import.

Production benchmark, 2026-10-13: a clean import of the controlled legacy XLS
now has 37 active material offers: 18 Green, 19 Blue, 0 Yellow and 0 Red.
The immutable input hash, import result, scope boundary and comparison rule
are recorded in
`notes/PRICE_SOURCE_RESOLVER_BENCHMARK_3_17_2_10_2026_10_13.md`. Do not
compare it to the older 43-offer snapshot, which included six pre-existing
catalog offers.

ACTIVE, P0, USER REQUEST, 3.17.3.1 Material Engine deterministic core:
introduce the calculation-local Material Demand and Material Supply Candidate
contracts, then build and test estimate-wide purchase planning. The Engine must
consolidate only Resolver-compatible demands and select the least-cost complete
basket, not a per-unit-price winner. Scope covers rectangular sheet nesting
with explicit kerf, linear-stock packing, piece-package rounding, direct-unit
purchase and demand-to-purchase traceability. It must not alter the Estimation
Agent, live Estimate publisher, Labor Resolver or catalog data in this task.
The subsequent integration task must extend the agent contract with
calculation-local part geometry and connect Engine candidates directly to the
project-level material-plan path.

ACTIVE, P0, USER-APPROVED, 3.17.3.6 Drawer-slide 400 mm last-resort default:
the prior derived-length rule is cancelled. Estimation V3 retains only
evidenced facts. When an otherwise unresolved `hardware_drawer_slide` lacks
an explicit depth, Material Engine deterministically supplies `400 mm`, then
uses the ordinary Company-first, Israel-Reference-second resolver path. The
400-mm value is a runtime last-resort policy, not a source fact or catalog
default variant, and must be persisted in the plan trace. Explicit source
depth always wins.

ACTIVE, P0, USER-APPROVED, 3.17.3.7 Catalog-driven Material pipeline audit:
verify the one shared Family, Pricing Key, alias and purchase-format contract
for every active Family, rather than a hand-picked material fixture. The
read-only audit must expose unsupported V3 Pricing-Key fields, Price Source or
Estimation alias gaps, and Israel Reference positions that cannot become
Resolver candidates. It must not create a new material model, write Catalog
data, select a price, or treat catalog gaps as assumptions.

ACTIVE, P0, USER-APPROVED, 3.17.3.8 Resolver eligibility closure: close the
catalog-driven audit gaps Family by Family. Owner-approved first rule: every
active `acrylic_pmma` Israel listing receives the `2400 x 1220 mm` catalog
default purchase format. `packaging_material`, `paint_lacquer_stain`,
`powder_coating`, `primer`, and `filler_hardener_thinner` are deterministic
formula-overhead scope, not Resolver Material Demands. Do not silently remove
their cost from runtime before formula rows are connected.

ACTIVE, P0, USER REQUEST, 3.17.3.2 Calculation-local part geometry and
shadow planning: extend the compact Estimation facts transport with rectangular
parts linked to material requirements, full geometry, quantity and rotation
permission. These parts remain inside one estimate and never become Global
catalog entities. Version the page Facts Agent to invalidate its own stale
cache. Feed the new Material Engine as a document-wide read-only plan until
project-level material-plan persistence and rendering are connected.

Implementation stage, 2026-10-13, 3.17.3.3: Resolver-cleared Company offers
now bridge to physical Material Engine candidates in a non-blocking
document-wide shadow plan. The bridge preserves offer-level purchase format,
converts source prices to ex-VAT physical purchase-unit price, and groups only
the active family Pricing Key. The runtime returns only shadow diagnostics;
the live publisher still owns displayed per-object material lines. Israel
Reference candidate conversion remains before direct project-level material
plan output. Accepted fallback chain: complete Company
basket, otherwise complete Israel Reference basket, otherwise an
estimate-local, review-required assumption. The assumption records why it was
needed and never writes back to either catalog. Catalog V2 already has the
target persistence contract: case-local assumption, deduplicated staff-only
Catalog Gap Ticket and occurrence. Runtime creation, Staff Admin review UI and
authoritative catalog-resolution workflow remain unimplemented follow-up work.
Name accepted: `Assumption Fallback`. It is a separate Estimate-orchestration
service after Material Engine, not an Estimation Agent or Engine subsystem.
Build it after Company and Israel candidate planning is accepted and the
Material Engine produces the project-level material plan; it must consume an
Engine-produced `assumption_required` outcome rather than re-run material
selection itself.

Implementation stage, 2026-10-13, 3.17.3.4: Israel Reference is now in the
same Material Engine candidate bridge. An active IL pricing identity must match
the exact completed Family Pricing Key, have an active material-only ILS price,
and have a compatible physical supply format. Square-metre prices become real
sheet candidates through documented family formats, linear prices become stock
candidates, and discrete prices become package candidates. A price per sheet
is intentionally not copied onto every generic family format. The Engine uses
a complete Company basket first, then a complete Israel basket, otherwise
returns `assumption_required`. This stage does not compare against, or depend
on, any former estimator. Project-level plan persistence, rendering and the
separate Assumption Fallback service remain the next work.

Implementation stage, 2026-10-13, 3.17.3.5: an estimate now persists one
derived, estimate-wide Material Plan and a user may override only the net
material norm for one finished item. The Engine recomputes Company-first and
then Israel-Reference purchase candidates after every norm or object-quantity
change. It performs sheet nesting, stock and package rounding at estimate
scope, persists the complete purchase trace, and allocates the resulting
purchase cost back to Object Detail material rows by physical demand. The
allocated Object Detail material costs sum exactly to the rounded plan cost.
Manual area norms never claim fragmented offcuts as usable geometry. Any
material-input change marks the plan stale, clears all object approvals and
coalesces a full recalculation, including a guaranteed follow-up run when an
edit lands during an active rebuild. Final Approval remains blocked until the
plan is `planned`. Schema was applied through
`2026_10_13_estimate_material_plan_v1.sql`; automated verification covers
sheet, stock, package, manual-norm, allocation and approval-gate paths.
Production acceptance still requires a multi-object estimate to verify that
the visible object costs sum to the read-only estimate-wide purchase plan.
The next Material Engine task is read-only Purchase Plan presentation,
including stock format, purchased quantity, remaining material and allocation
trace. Assumption Fallback remains a separate orchestration task.

ACTIVE, P0, USER REQUEST, 3.17.4.1 Estimation Agent V4.1 material-only cutover:
replace the active Estimation path with bounded, page-accountable V4.1 material
facts over the immutable `estimation_input_v4` dossier,
Material Resolver and estimate-wide Material Engine integration. V3 must not
import, invoke or publish V2. Labor, manufacturing and overhead remain
disabled until their own engines are accepted. Company-first and Israel
Reference candidate selection remain deterministic. When neither supplies a
complete candidate set, V3 records `assumption_required` without inventing a
price. V2 is retained only as isolated legacy history pending an explicit
destructive removal task. Acceptance: active runtime and UI read V3 facts,
publish only material norms, persist the project-level Material Plan, and do
not contain an active V2 dependency.

Checkpoint, 2026-10-15: the active end-to-end path now persists and renders a
partial V3 Material Plan. Resolved allocations publish the exact selected
canonical Company Catalog or Israel Reference name and allocated cost while
the overall plan remains `needs_review`; unresolved lines remain unpriced.
The first live run is not accepted as a correct estimate. It exposed
unsupported inferred MDF parts, a 14.25 m envelope proxy in place of the
explicit 4.130 m track, unsupported Oak/30-mm timber selection, and a
sliding-door requirement incorrectly selecting `Folding door system`.
Continue this same task with evidence-bound facts: prohibit invented part
rectangles, prefer exact measurements, make any proxy explicit and
review-visible, and guard physical subtype compatibility before selection.
The complete evidence and commit checkpoint is
`notes/ESTIMATION_V3_MATERIAL_PIPELINE_CHECKPOINT_2026_10_15.md`.

V4.1 experiment, 2026-11-01: the active runtime now uses the new
`estimation_material_facts_v4_1` extractor. It indexes the persisted V4
evidence locally and forms disjoint Cloud batches of at most six page images;
every page must be declared by its batch response and every claim must cite a
local page or OCR block. Unsupported cut rectangles, envelope proxies and
construction-inferred quantities are removed. Ambiguous repeated material
scope becomes blocking review, not a summed quantity. Focused checks passed
70 pre-replay checks and 18 replay-repair checks passed. The saved 39-page
kitchen input was approved for a controlled Cloud replay but did not persist
facts: a 4,000-token response cap truncated dense specification JSON, and
telemetry initially lost received-response usage on parse failure. V4.1 now
records received usage before parsing, permits a complete fenced JSON object,
uses 8,000 output tokens and separates dense pages at 240 OCR blocks. The
safe replay plan is now 20 calls, with every page still covered once. This is
not live-material acceptance: the owner must choose whether to spend the
20-call budget before another replay. The replay tool reads the immutable
package without OCR or re-upload; its paid persistent mode is explicit. Record:
`notes/ESTIMATION_V4_1_BATCHED_EVIDENCE_EXPERIMENT_2026_11_01.md`.

PENDING OWNER REVIEW, P0, 3.17.4.2 Estimation Agent V4.2 persistence repair:
the first small-file V4.1 live witness reached the provider in one bounded
batch and produced a valid material-facts response, but its immutable result
could not be inserted because the production fact-results constraint still
allowed only V1, V2 and V3 contracts. V4.2 retains V4.1's page-accountable
extractor and Material Engine boundary, uses its own immutable result version,
and extends that constraint additively without modifying prior rows. Acceptance:
deploy V4.2, apply and inspect the production constraint, then replay the
already saved small immutable input and confirm one persisted V4.2 result with
the original one-batch coverage and no labor, manufacturing, overhead or price
fields. Commit `497bcbc` was published to `origin/main` and the production
constraint was applied and read back on 2026-11-01. A renewed owner approval is
required before the separate paid replay. That approval was given and the
small immutable input `ec399eb5-9bc7-4960-b7ec-c2ba72d41c2c` persisted result
`bce97bf4-aa95-431f-b3f2-70758b33889f`: three pages were covered exactly once
in two bounded batches, with three material demands, zero parts and no
pricing, labor, manufacturing or overhead fields. The result remains
`review_required` because two sheet/surface demands have no explicit net
consumption. Await owner quality review of the cited material identities
before marking this release accepted.

HISTORICAL, USER REQUEST, proposed Estimation task after 3.17.4.2. The
active continuation is tracked under Estimation Parts Check, 3.17.4.6:
complete every material demand to a material cost rather than leaving an
unpriced `needs_review` line. Keep evidence extraction separate from this
deterministic downstream step. The requested authority order is Company Catalog,
then Israel Reference, then a visible Assumption Fallback that also creates a
team review job to add or correct the material source. The design must separately
preserve catalog/price authority from consumption basis, so an Israel-selected
material with an assumed net norm is not falsely shown as fully sourced.
The V4.2 small-file witness establishes the immediate prerequisite: its page 2
contains visual geometry, but the V4.2 facts contract persists no structured
dimensions and deliberately emits zero parts. The next task must therefore add
bounded BOM geometry extraction or deterministic construction recipes before
attempting any material-quantity or cost completion.

ACTIVE, P0, USER APPROVED, 3.17.4.3 Object-to-Estimate and approximate BOM
foundation: build the material-only Estimation cycle for sketches, architect
drawings and production documents without restoring external dimensions to the
Detection public contract. Object-to-Estimate reads immutable evidence and may
produce cited geometry or explicitly declared construction assumptions. A
deterministic BOM Composer converts that brief into visible facade, internal
carcass, backing, finish and hardware demands for the whole project; the
existing estimate-wide Material Engine then nests and rounds common materials
across all objects. It must estimate rather than fabricate a precision shop
cut-list: standard thicknesses and construction recipes are permitted, hidden
micron-level gaps are not required. Automatic QA precedes the result; manual
edits are a feedback loop that invalidates only the dependent BOM, purchasing
and QA stages. C/I/A is the sole material price authority. Every demand must
carry a cost: `A` is an immediate estimate-local Assumption Price, not an
unpriced error, and may range from cited Israel price through Global projection
to a documented estimator allowance. It must persist amount, currency, unit,
confidence and reasoning, and keep low-confidence results visible as
assumptions, never review-required.
The future Price Research tool improves an A record and captures sources,
units, purchase formats and a versioned Israel projection. Confidence and
assumption rationale are explanatory only, never a result gate, user approval
request or correction requirement. Every A also silently opens or updates the
existing deduplicated Catalog Gap Job. Acceptance for this increment: no
Detection regression, cited versus assumed geometry is explicit, no model
price/catalog choice, no invented precision parts, every material demand has
C, I or priced A, and a real wardrobe/cabinet package reaches an automatic
approximate BOM and material-cost result.

Implementation update, 2026-11-02: local code now writes separate immutable
`estimation_object_to_estimate_v1` and `estimation_approximate_bom_v1`
results, then uses the existing project-wide Material Engine. The initial
wardrobe/cabinet recipe covers visible facade, internal carcass, backing and
shelves, preserves named finish/hardware demands, and carries shown hardware
piece counts into the estimate-wide plan. The new runtime is not accepted yet:
deploy the additive fact-result constraint, read it back with the pre-existing
Catalog-Gap tables, then run one controlled saved wardrobe/cabinet witness and
inspect all three immutable results, final C/I/A lines, price totals and any
created assumption/job records.

Release numbering correction, 2026-11-02: the published Estimation runtime
increments are retrospectively numbered V4.1 through V4.7 in
`notes/ESTIMATION_V4_RELEASE_SEQUENCE_2026_11_02.md`. The next correction is
V4.8 and every following Estimation deployment must use the next sequential
V4 number in its commit, release note and checkpoint.

V4.8 production repair, 2026-11-02: commit `b9e35c9` makes the completed
Material Engine purchase plan advance the object from 70% to terminal
`materials_costed`, and requirement-scopes every A fallback so incompatible
sheet and direct demands cannot share one candidate. Focused regression checks
passed. The saved wardrobe plan was recalculated without a Cloud call and SQL
readback confirmed a planned five-line C/I/A plan, empty unresolved list,
terminal 100% object state and two synced assumption records. This verifies
completion mechanics, not material-quality acceptance.

ACTIVE, P0, USER APPROVED, 3.17.4.3 V4.9 simplified material recipe: Formica
is ordinary LDSP, paint is only a finish with one standard paint set per
finished object when its consumption is unstated, and every separately shown
handle, hinge, drawer slide or leg remains an independent purchase demand.
Do not create individual rails, connectors, hangers or generic fastening
demands. Acceptance: a new run records these named assumptions, price plan
contains no paint-as-board or compact-laminate Formica line, each shown fitting
is separately costed, and the final project material result is C/I/A priced.

V4.10 production repair, 2026-11-02: commit `d0f1ac2` separates actual
geometry, project-material-plan and terminal states. A technical plan failure
now ends the object with `material_plan_technical_failure` rather than
publishing a permanently running intermediate BOM state. The UI can no longer
animate an initial geometry checkpoint to 70% as if BOM were confirmed.
This does not alter C/I/A: absent catalog coverage remains an immediate priced
Assumption Fallback, while a database or storage outage remains visible as a
technical failure. Focused runtime, Material Engine and progress tests passed.

V4.11 production repair, 2026-11-02: `Lev_1.pdf` exposed a geometry-agent
unit error, `160/72/265` was emitted as `160000/72000/265000 mm`, which made
the sheet splitter enumerate a building-sized panel. Commit `5874031` records
an explicit `unitless_technical_drawing_centimetre_interpretation` assumption
when two or more cited cabinet axes are implausibly 50,000-500,000 mm, then
normalises those values by 100. Separately, Material Engine bounds one finished
panel to 256 split pieces and returns a diagnosable unresolved plan instead of
unbounded nesting. This is not a general unit detector. It is a bounded guard
for unitless cabinet/wardrobe drawings, pending scenario-resolver work.

Next approved analysis within 3.17.4.3: define the bounded BOM scenario
resolver from immutable evidence. It must select a simple construction recipe
only when its defining source facts are present, otherwise emit cited geometry
plus explicit assumptions. Do not introduce a generic shop-drawing engine or
change Detection object identity/boundaries.

V4.12 implementation, 2026-11-02: the owner approved replacement
of the V4.11 `object_kind -> wardrobe/cabinet recipe` path. The new active
pipeline is fixed Detection object identity -> immutable source pages/OCR ->
TU Wien-inspired Geometry and Dimension Graph -> assembly-first construction
interpretation -> structural BOM -> project-wide Material Engine -> C/I/A
material cost. The graph stores source numeric OCR nodes, bounded native PDF
straight-line candidates, Detection-owned view regions and only candidate
relations. It does not infer an axis, a completed drawing or construction.
Large inputs use bounded visual page batches followed by a text-only cited
reconciliation pass, so all pages are observed without one giant vision call.
The assembly contract prohibits object renaming, product-type classification,
generic wardrobe defaults, price/labor/manufacturing/overhead output and fake
cut-parts. Material Engine now rejects an oversized finished panel instead of
splitting it; where no C/I sheet is physically compatible it creates a
dimension-compatible, immediately priced A fallback with an explicit reason.
This is an approximate universal construction interpreter, not a precision
shop-drawing engine. Pending acceptance: apply the additive V4.12 fact-result
constraint, deploy, inspect SQL, then run an owner-approved controlled object
and audit graph, assembly BOM, C/I/A plan and terminal progress. No paid cloud
replay is authorised by this implementation approval alone.

V4.13 pending deployment, 2026-11-02: the first controlled assembly response
preserved source values such as `160`, `265` and `115` but did not name their
unit, and omitted board thicknesses. The V4.13 contract now requires each
part's cited `length_value`/`width_value`, `dimension_unit` and basis; it
deterministically converts explicit `mm`/`cm`/`m` to internal millimetres and
records a named document-convention assumption when a drawing is unitless.
Board parts also require an explicit or construction-assumed `thickness_mm`.
This is a contract correction, not a product classifier or a new fact-result
version. Pending acceptance remains the V4.12 additive SQL constraint, V4.13
deploy, SQL readback, and an owner-approved controlled run that reaches a
terminal C/I/A-priced material result.

V4.14 implementation, 2026-11-02, commit `b5bdf53`: the previous visual
stage was responsible for every finished panel, dimension axis, material
thickness and fitting geometry. A single omitted thickness rejected the whole
BOM. The new active structural contract keeps fixed Detection identity and
immutable evidence, but asks the visual stage only for a document-unit context,
large physical assembly topology, source dimensions, shown counts and material
roles. The deterministic Structural BOM Composer then creates conventional
carcass panels, backs, shelves, drawer faces and boxes, table/countertop layers
and separately counted slides or legs. It carries source dimensions into mm,
records defaults such as board thickness as construction assumptions, never
splits a finished part to fit a purchasable sheet, and leaves whole-project
nesting to Material Engine. A failed structural result now terminates at 100%
without persisting an empty `needs_review` material plan. Assumption text was
removed from the material row: allocation stores `C`, `I` or `A` provenance and
Object Detail renders only that compact marker beside unit price. Focused
structural, Material Engine, runtime and Object Detail tests: 75 passed.
The broader Estimation test selection had 68 passed and three pre-existing
Evidence Handoff failures about preview/OCR fixture expectations, outside this
runtime path. Pending: deploy V4.14, perform SQL read-only audit after a real
LF1 run, and inspect source dimensions, derived part list, sheet allocations,
C/I/A markers and terminal estimate state. No paid replay has been authorised
by this implementation step.

V4.14 live witness rejected, 2026-11-02: run
`run_02f896ef8e8c4c03bfc6b52bba7b09e7`, input
`a8c957e2-d3d8-40c6-b777-749f3dcabd3d`, reached terminal `materials_costed`
but is not an acceptable BOM result. Its immutable OCR contains only unitless
dimensions `20, 43, 75, 72, 19, 90, 145, 4, 158, 160, 265, 187, 160, 115`.
The V4.14 visual response assumed millimetres solely from a `SOLIDWORKS`
watermark, producing a `160 x 265 x 158 mm` box, `115 x 160 mm` facade,
`20 x 72 mm` table and `19 x 90 x 145 mm` shelf stack. This is false for the
known centimetre drawing and proves that a watermark is not a unit authority.
The resulting `0.0198 m²` visible MDF allocation converts the one-sheet
`₪200` A fallback into a misleading `₪10,080.65/m²` Object Detail unit cost.
Separately, the `fibreboard_hardboard|thickness=3` resolver selection rendered
as `Hardboard, 3 mm, Softboard insulation fibreboard`, a physically
incompatible backing choice. Do not accept V4.14 or reuse this result.
Within approved task 3.17.4.3, the next repair must add a bounded unit-scenario
resolver and reject an unsupported global unit before composition; it must
also make Object Detail distinguish purchase price from allocated effective
area price, and disallow insulation-board candidates for structural hardboard
backing. Re-run only after those three failures have focused tests and owner
approval for the next V4 release.

V4.15 document-unit interpretation, 2026-11-02, commits `3e5eb94` and
`cb81dfa`: repair in progress from the rejected V4.14 witness. Unit inference
belongs to the visual stage, which can read the actual dimension lines and the
physical scale of the object as a whole. It declares exactly one document unit:
a cited source unit when printed, otherwise a named convention assumption. The
deterministic composer then only applies that one conversion consistently. It
does not derive units from OCR token frequency, titles, labels or other
non-dimensional document metadata. This fixes scale only, not V4.14's false
assignment of `20 x 72` as a table. Keep the live witness rejected until the
assembly-semantic and material-compatibility repairs are implemented and
verified.

V4.15 live witness rejected, 2026-11-02: `Lev_1.pdf` run
`run_8b0edca5395747cabcd469a06b1eee88`, input
`ed468ad2-28ea-4b81-b640-9f07979b0a43`, completed terminally but remains
unacceptable. The V4.15 Haiku response again selected `mm`, with the recorded
assumption that the drawing's scale indicated millimetres. It then reduced the
shown 158 cm width, 265 cm height and 160 cm depth to a `158 x 265 x 160 mm`
box. The deterministic composer produced only two 18 mm LDSP sides, two top/
bottom panels and one 3 mm backing; it explicitly omitted the seat/bench,
legs, dividers, drawer fronts and drawer components. Material Engine correctly
priced that false demand as one Israel-reference LDSP sheet (₪211.99) and one
Israel-reference softboard insulation fibreboard sheet (₪50.90), total
₪262.89 ex VAT. No raw visual-model response or chain-of-thought is persisted,
only its typed BOM, assumptions, usage and the immutable evidence input. Do
not treat terminal state, price or C/I marker as Estimation acceptance.

V4.16 Objects terminal-navigation repair, 2026-11-02, commit `1cee460`:
when the background Estimation future becomes terminal, the timed Objects
fragment now clears its poll marker and renders the persisted terminal rows in
place. It does not call app-wide `st.rerun()`, which could re-enter the durable
File Review route while the browser reconciles the Objects screen. Focused
Objects navigation checks passed. The File Review deferred-work route retains
its separate timed fragment and its test now checks that actual route rather
than an obsolete source ordering. Pending production verification: a terminal
estimation must remain on Objects and expose its terminal rows without a File
Review return.

V4.17 implementation, 2026-11-02, commit `72c946f`, within approved task
`3.17.4.3`: (1) `Dimension Scale Gate` reads only immutable OCR dimension
literals in the existing Dimension Graph. An explicit source unit always wins.
For a unitless furniture object with at least three 40-400 readings, it records
an auditable centimetre safety constraint and overrides only a model convention
that would reduce the object to a sub-400 mm micro-object. It uses no embedding
and no additional cloud call. (2) The assembly response now carries a compact
coverage ledger. Every Detection-provided visual region maps to an assembly,
countable secondary item or one bounded non-material exclusion; the structural
composer rejects an unassigned material region rather than silently dropping
it. (3) Material Engine purchase rounding stays estimate-wide, but Object
Detail now displays the actual Project Material Plan in purchasable units and
an object's allocated cost separately. It no longer writes or renders an
effective m²/length unit price derived from a whole-sheet or stock purchase.
`C/I/A` remains the compact source marker. Focused dimension, structural BOM,
Material Engine, runtime, Object Detail and Objects navigation checks passed:
`104 passed`; UI/navigation subset `53 passed`. This code is not production
accepted yet. Required witness: a fresh owner-authorized unitless furniture
run must retain cm scale, cover the visible large assemblies, purchase integer
sheet units and remain on Objects at terminal completion. Do not replay LF1
without explicit owner authorization.

V4.18 implementation, 2026-11-02, commit `eba4fae`, within approved task `3.17.4.3`: coverage
is optional audit metadata, never an eligibility gate for geometry, BOM,
material demand, price or terminal status. The visual request may omit region,
page or batch acknowledgements. The deterministic composer preserves valid
coverage rows and records `coverage_audit` as `complete`, `partial`,
`not_provided` or `not_applicable`; it still composes supported assemblies and
Material Engine prices their demand. A new additive
`rfq_estimation_failure_traces` table records a bounded stage, exception type
and safe message for actual technical failures: dimension graph, evidence
artifact, assembly provider, structural composition, persistence, project
material plan, publisher or allocation. It never stores raw provider response
or chain-of-thought. `failed` therefore means a hard technical failure, not a
missing coverage declaration. Pending: apply the additive SQL migration,
deploy, then obtain one owner-run production witness with a terminal priced
result and query its fact/trace rows. Focused tests pass 12/12. The broader
Estimation selection currently has 123 passes and three pre-existing failing
handoff expectations about evidence artifact/OCR retention, outside V4.18.

V4.19 implementation, 2026-11-02, commit `7bfe531`, within approved task `3.17.4.3`: the new
V4.18 trace from `run_9d213e4cb78c4f2d9d7a9bb9e8aa6954`, input
`e2fc6d97-ebf8-43a1-874b-a363ca598644`, isolated a false hard failure in
structural composition: `document_convention_assumption` redundantly carried
source refs. A source claim and assumption cannot coexist, but refs do not
make a unitless-document assumption unusable. V4.19 discards them only for
that assumption basis, records
`document_unit_assumption_refs_discarded` in immutable BOM `normalizations`,
and continues the calculation. Explicit-source units still require valid
immutable refs. The same input's deterministic Scale Gate requires `cm` from
the unitless furniture readings 265, 187, 160, 158, 145, 115 and 90, so this
normalization cannot reintroduce the rejected mm micro-object path. Focused
structural, trace, runtime, Scale Gate, Material Engine and Object Detail
tests pass 68/68. Pending: deploy and obtain one owner-run V4.19 witness.

V4.20 implementation, 2026-11-02, commit `156f9a1`, within approved task `3.17.4.3`: the
accepted V4.19 witness `run_af762e31361047e4a151415c3e2b7285` exposed a
product-layer regression, not a Material Engine purchase error. Object Detail
rendered its internal allocation representation twice, as `Project Material
Plan` and `Material Cost`, and leaked assembly labels such as `Cabinet
Carcass` and `Cabinet Facade` as material names. V4.20 renders one Materials
table only: material name with leading C/I/A marker, strict net required
material volume, purchasable unit/format, whole project purchase quantity and
total. Whole-stock nesting remains estimate-wide internally. Per-object
structural panels become a closed Elements list rather than a second cost
table. Snapshot data now persists supplier/assumption purchase dimensions for
the displayed format. Assumption names suppress assembly-role words, while the
visual prompt directs the model to select a material description from surface
appearance, including Veneered MDF, Painted MDF, LDSP, solid wood or furniture
legs. Current immutable V4.19 output is not rewritten; its UI becomes
non-generic where the stored family permits. Focused structural, runtime,
Material Engine, Object Detail and Objects checks pass 65/65. Pending: deploy
and obtain a fresh V4.20 witness for the visual material-selection change.

V4.21 implementation, 2026-11-02, commit `0b030ea`, within approved task `3.17.4.3`: an
incomplete or malformed secondary assembly no longer discards usable BOM
demand from other assemblies. The structural composer records a compact
`structural_omissions` item with an identifier and reason code, then proceeds
with valid assemblies and valid discrete fittings. It still fails if no
material demand can be assembled at all. Failure traces preserve a bounded
structural validation code such as `assembly_missing_required_dimensions`,
not a raw model response or exception fragment. Pending: focused tests,
deployment, and one fresh production witness that reaches priced terminal
completion.

V4.22 implementation, 2026-11-02, commit `88cacbe`, within approved task `3.17.4.3`: optional
model count fields no longer reject an otherwise usable assembly merely because
they contain zero. `facades` and `shelves` retain zero as an intentional
absence; `drawers`, `top_layers`, and `legs` revert to their conventional
structural defaults when zero or malformed. Structural traces classify
remaining local dimension, count, unit, material-role and evidence validators
with bounded codes. Pending: focused tests, deployment, and one fresh witness.

V4.23 implementation, 2026-11-02, within approved task `3.17.4.3`: a model
reference outside the immutable evidence package no longer fails the complete
BOM. Invalid source or derived dimension refs downgrade the value to a named
construction assumption; invalid source-material refs downgrade the material
to `construction_assumption`; missing assembly refs use the supplied full-page
artifact. Each transformation is retained in BOM `normalizations`. No invalid
ref is ever persisted as source evidence. Every completed or failed cycle
stage now writes a bounded `agent_usage_events` marker: Dimension Graph,
evidence-artifact load, Assembly Agent, structural composition, BOM
persistence, Material Plan, publisher and allocation. A marker contains only
stage, immutable input ID, outcome, safe reason code and aggregate counts; it
never retains the prompt, raw provider output, chain-of-thought or credentials.
Pending: focused tests, deployment, and one fresh production witness.

V4.24 implementation, 2026-11-02, commit `797dc33`, within approved task `3.17.4.3`: Material
Plan reached persisted V4.23 BOM facts, then failed while serializing a catalog
format because the data correctly carried both physical dimensions and
`format_source` metadata. The purchase-format snapshot now exports only known
numeric physical dimensions (`length_mm`, `width_mm`, `height_mm`,
`thickness_mm`, `diameter_mm`) and retains metadata outside the UI-format
contract. A Material Plan `ValueError` is now recorded as the bounded
`material_plan_validation_failed` code, never its raw exception content.
The fresh production witness is now `run_d82f58af38f84a4eb6fc3a2dbb8faeab`:
`Cabinet` reached `completed / materials_costed / 100%` and persisted the
Material Plan, publisher and allocation stages. It is a technical terminal
cycle checkpoint, not quote acceptance. All three displayed material lines
are `A`, including Veneered MDF 18 mm, LDSP 18 mm and Hardboard 3 mm. The
persisted reasons are `material_pricing_key_incomplete` for Veneered MDF and
`no_physically_compatible_company_or_israel_candidate` for the other two.
Next active repair within `3.17.4.3`: a read-only company-610 Resolver audit,
then an approved correction to the earliest missing Family/Pricing-Key/
physical-compatibility constraint. Full evidence:
`notes/ESTIMATION_V4_24_TERMINAL_CYCLE_CHECKPOINT_2026_11_02.md`.

ACTIVE, P0, USER APPROVED, 3.17.4.4 Estimation V5.1 Cabinet Block and
Hardware Composer, 2026-11-03: move the active approximate-construction
contract from V4.24's incomplete-assembly omission rule to non-blocking Cabinet
Blocks. The immutable Estimation input remains the start of the cycle and
Detection/V4.29 navigation remain protected. A missing envelope axis must
resolve as explicit source, auditable peer-derived value, or named construction
default, never silently disappear or stop cost composition. Default hidden and
visible board thickness is 18 mm where source does not state it. One block has
front topology, exposure and nested hardware: every drawer front creates one
drawer-slide purchase set with `floor((depth_mm - 100) / 100) * 100`; each
hinged facade creates individual hinges using the 9.38 threshold
(`<=800:2, >800:3, >2000:4`, superseding V5.1's 600 mm threshold); each
lift-up facade creates one gas-lift purchase set. Visible fronts/exposed ends,
hidden carcass, backing, finish and worktop remain distinct material demands.
The model recognises topology only. Composer derives conventional parts and
hardware. Resolver/Engine alone choose catalog and price. Acceptance: Lev_1
and Lev_2 rule tests pass, a fresh V5.1 BOM is persisted with explicit units
and assumptions, and a controlled cabinet/kitchen witness reaches terminal
C/I/A cost without a Detection or V4.29 navigation regression. Contract:
`notes/ESTIMATION_V5_1_CABINET_BLOCK_CONTRACT_2026_11_03.md`.

IMPLEMENTED, pending fresh production witness, V4.27, P0, Profile material allowances: restore three locked formula rows after
the Material Plan allocation. Consumables and Packaging must use the saved Pricing Cost
percentages against primary material cost. Paint consumables must use the saved percentage
against coating material cost only. They are formula allowances, not catalog products, so
they must not be editable, resolved through C/I/A, or become purchase units. Acceptance:
a new production Estimation run persists all three rows, updates the object self cost, and
shows the exact saved Profile percentages. The separate assembly-loss instability remains
the next task after this witness.

Detection readiness update, 2026-11-01: V8.4.5 has an owner-verified positive
large multi-page assembly witness, `24-215. Кухня. СБ.pdf`, now compiled to one
commercial object. The existing immutable `estimation_input_v4` carries its
locked identity and quantity, physical evidence-page references and regions,
cited OCR, private full-page artifacts, original-file reference and OCR-event
identity. This is sufficient to begin the next Estimation-agent contract, not
to declare a correct full estimate. First inspect the successful kitchen
handoff read-only, then keep evidence-bound extraction, deterministic Material
Engine selection, labor routes and pricing as separate authorities.

Israel Reference rebuild, points 1-2, 2026-10-14: the earlier Coverage Audit
incorrectly treated the legacy `reference_material_pricing_identities` bridge
as the Israel catalog. It is superseded. `tools/audit_israel_reference_catalog.py`
now reads the actual canonical chain: Family -> Global Model -> Israel Listing
-> Israel Price and Purchase Format. A Company row maps many-to-one to an
Israel Listing by Family and Pricing Key. Secondary fields never create a new
price class. The corrected snapshot has 54 active families: 18 lack a
canonical model, 19 have a canonical priced position but no purchase format,
six hardware families have no active package price, and five contain models
without their required Pricing Key. It also exposed incorrect backfill data,
including Plywood-named rows assigned to the MDF family. Do not seed further
defaults or prices until the owner and team have reviewed the catalog-layer
contract and the bad family assignments. Hardware package selection remains a
separate deterministic Company-first, Israel-second branch.

ACTIVE, owner-approved, 2026-10-14, Israel Reference normalization: convert
the actual Israel catalog chain into usable resolver data. Every active
listing must have one Family, a complete Pricing Key, an active Israel price
row and, where its Family requires it, an approved purchase format. Every
Family must have one active default listing only when that listing already
has an active Israel price. Do not fabricate a source price. The first
migration is `db/sql/2026_10_14_normalize_israel_reference_foundation.sql`:
it removes wall thickness from furniture-profile Pricing Keys, corrects the
three Plywood rows wrongly placed in MDF, and separates explicit hardware
names from the generic furniture-system Family while preserving their legacy
source and price anchors. The next migration must cover remaining broad
Family splits, default listings and supply formats, followed by the existing
read-only catalog audit.

Material-fact boundary correction, 2026-10-13: V3 must establish only
material family, proven Pricing Key facts and evidenced part geometry. It must
not guess a unit or a purchasable format. A directly evidenced discrete count
may remain in facts, but is not a purchase quantity. The Resolver
selects a compatible Company or Israel candidate first. The Material Engine
then derives the Object Detail net norm from candidate form plus allocations:
sheet allocations render as square metres, linear stock as metres and discrete
stock as pieces. A material with no evidenced usable geometry may remain
identified, but remains review-required and unpriced instead of receiving a
fictional `1 piece` demand. The V3 facts-agent cache version is bumped so the
old guessed-unit facts cannot enter a new plan. Pending production acceptance:
rerun the same three-object document and verify that a resolved part-backed
material receives a deterministic unit and norm, while an unresolved profile
does not receive a cost or unlock approval.

Pricing Key extraction correction, 2026-10-13: V3 now receives the required
evidence-field names from the active Pricing Key registry for every allowed
Resolver family. It searches source evidence for those facts, but Resolver
remains the only authority that decides whether they form a completed key.
This allows the prompt to actively seek, for example, MDF thickness and tube
metal, section and wall thickness without turning absent evidence into a
model-generated specification. Cache version `estimation_material_facts_v3_2`
separates these facts from prior runs.

Multilingual intake grammar correction, 2026-10-14: each active Global
Catalog family has an explicit English, Russian and Hebrew alias set, and each
Pricing Key fact has the corresponding field labels. V3 receives only the
aliases and fact labels relevant to its currently allowed Resolver families.
They guide family and attribute recognition, but cannot prove a missing number,
select a purchasable offer or create a catalog link. Exact aliases are unique
across families. The standalone source-taxonomy product-system lookup is also
kept on the same canonical Global-family projection, so Hardware rows cannot
fail before taxonomy is established.

COMPLETED, P0, USER ACCEPTED, 3.17.1.4 Shared aliases for incoming material text:
move every Family alias, Pricing Key label/value alias, brand alias and unit
alias out of runtime dictionaries into the catalog. Both Estimation and Price
Source must read the same active rows. An alias may establish only a Family,
Pricing Key fact, brand or unit. It never selects a price, purchase format,
Company Catalog offer or Israel Reference Position. Exact aliases for a known
Israel Reference Position remain a separate later mapping, after Family and
Pricing Key are proven. Initial implementation adds the protected tables and
the seed from the former Estimation registry in
`db/sql/2026_10_14_shared_material_aliases.sql` and
`db/sql/2026_10_14_shared_material_aliases_seed.sql`, plus the existing
non-Hardware Price Source brand inventory in
`db/sql/2026_10_14_shared_brand_aliases_seed.sql`. Estimation V3 now reads
only the new persistent rows. Price Source reads the same persistent rows for
Family, Pricing Key, brand and unit interpretation. No local synonym fallback
is permitted after cutover.

Accepted 2026-10-14: live catalog audit confirms 54 multilingual Families,
845 Family aliases, 411 Pricing Key labels, 268 Pricing Key value aliases,
162 unit aliases, 264 brand aliases and 379 product-system aliases. Every
live Family has EN/HE/RU coverage; every multi-Family spelling is explicitly
ambiguous, with no unapproved collision. Estimation V3 and Price Source both
read this shared catalog. Deployment and a production end-to-end check remain
a separate release checkpoint, not unfinished alias-catalog work.

Furniture metal-profile policy correction, 2026-10-13: wall thickness is not
a Pricing Key fact for `metal_tube` or `metal_profile_angle_channel`. An
unstated furniture-profile wall uses the manufacturing default of 1.5 mm;
an explicit wall remains secondary source provenance. `metal_flat_bar` is
deliberately excluded because its thickness is a physical cross-section fact
and can affect price. The corrective SQL is
`2026_10_13_furniture_profile_wall_thickness_default.sql`. MDF 20 mm and
perforated steel sheet 5 mm are confirmed catalog gaps, not extraction gaps:
each still needs an authoritative active price and supply format before the
Resolver can yield a candidate.

Resolver correction, 2026-10-13: the first live multi-object Material Plan
proved that Object Facts had been given legacy Israel price classes rather
than the Resolver's purchasable-family vocabulary. That allowed an unsupported
fact such as `stainless_steel` to replace the proven form `metal tube`, so no
Pricing Key was built and neither Company nor Israel candidates were queried.
Facts now receive only active Family Pricing Policy vocabulary, accept
`metal_type` only as an explicit specification, and forbid invented alloy,
wall or grade facts. Global family codes without a source alias are valid
Resolver families. A 20 mm MDF requirement correctly remains a Catalog Gap
until an authoritative Company or Israel offer is added: current Company data
contains 18/19 mm only and current Israel Reference has no 20 mm MDF price.

V2 Family bridge removal, 2026-10-14: active taxonomy, Resolver, Material
Engine, V3 facts and Israel identity seeding use only current `family_code`
values. The former source-label projection, including mappings such as
`drawer slide` to `hardware_drawer_slide`, is removed rather than renamed.
The remaining test migration must replace old source-label expectations with
current Family codes; no product fallback may be restored to satisfy them.
Historical records with an old stored Family spelling require a one-time data
audit before their next Resolver run. Faced MDF 20 mm remains an explicit Catalog Gap and

Release audit update, 2026-10-14: the live catalog has 54 active Families,
845 Family aliases, 411 Pricing Key labels, 268 Pricing Key value aliases,
162 unit aliases, 264 brand aliases and 379 product-system aliases. Every
active Family has English, Hebrew and Russian coverage. The audit found 16
additional multi-Family spellings; the follow-up seed records each as
ambiguous with explicit candidate Families, so none is resolved by ordering.
incomplete facts remain review-required. A plan with any earlier Resolver gap
is always `needs_review`, even when other requirements already have concrete
purchase lines. Those partial lines remain traceable diagnostics but can never
unlock Final Approval.

DEFERRED, P2, USER REQUEST. Extend the catalog lighting estimate with
connector and cable quantities, and retain explicit electrical specs for
a future installation calculation. Current strip, profile kit and supply
scope is tracked in the Estimation 9.31 item above.

DEFERRED, P1, USER REQUEST, Aluminium/PVC glazing and enclosure pilot:
prepare a separate catalog and Resolver program for the prospective aluminium
and glazing company pilot. Scope: aluminium square, rectangular and glazing
system profiles; thermal-break variants; glazing beads and gaskets; glass-unit
types; aluminium/PVC hybrid profiles; fasteners and accessories; supplier
lengths and compatible cut/waste rules. These are not generic furniture-metal
families. Their family taxonomy, Pricing Keys, aliases, default variants and
Material Engine purchase rules must be designed from the pilot supplier
catalogue and real glazing estimates. Do not make square or rectangular
aluminium glazing profiles a substitute for the existing carbon-steel square
and rectangular furniture profiles.

ACTIVE, P0, USER REQUEST, 3.17.2.11 Universal canonical material-name
contract: at source-row processing time, build every company-catalog display
name solely as `Entity -> one or two proven key attributes -> confirmed brand
when present -> ordered secondary attributes`. Raw supplier prose, SKU,
quantity, packaging wording and a candidate or uncertain brand must never
enter the canonical name. A physical offer format is a key attribute when
proven, rendered as a full `length x width mm` format or as its one proven
side only when completion is ambiguous. The same renderer must project
existing catalog offers without mutating immutable source evidence. Every
processed-material projection, including Catalog, Needs Review, Source Detail,
and later Object Detail material lines, must call this same renderer. The
second display line is literal `raw_description` evidence in the source script,
never a translation or model-normalized phrase. Acceptance:
the two latest plywood sources display their `3100 mm` distinction at once,
the fallback sheet format is visible where resolved, and unconfirmed brands do
not appear in any new canonical name. Add a deterministic multilingual
measurement-alias grammar before name rendering: thickness, length, width,
depth and diameter labels; metric, imperial and Hebrew units; sheet-format
labels; and source-safe separators. A bare number is accepted only in a
proven entity-adjacent or explicitly labelled measurement position, never as
SKU, quantity or packaging notation.

PENDING, P1, USER REQUEST, 3.17.2.12 Price Source upload resilience:
accept legacy XLS through a production-supported parser, while preserving XLSX,
CSV, PDF and image handling. Before that format support is released, an invalid
extension must be rejected at selection time and must keep Extract disabled;
server validation remains the backstop. Add a genuine Cancel extraction action:
it must signal the active worker, close the live provider stream, prevent any
post-cancel persistence and show a terminal Cancelled state. Do not implement a
cosmetic button that merely detaches the browser while work continues. Large
structured spreadsheets must be partitioned into bounded deterministic row
groups or otherwise avoid a single unbounded Claude response, rather than
raising the 60-second stream cap and making the owner wait longer. Acceptance:
the supplied legacy XLS and its XLSX equivalent both parse, a 44-row workbook
is split before model extraction, invalid files cannot start a cycle, and
Cancel reaches a terminal state without catalog/source persistence. Automated
verification passed in commit 40f4739; the 44-row XLSX production import and
resolver-status checkpoint are recorded in
`notes/PRICE_SOURCE_XLS_RESILIENCE_CHECKPOINT_3_17_2_12_2026_10_12.md`.
Production acceptance still requires one XLS import and one Cancel during
extraction.

Production correction, 2026-10-13: the XLS parser and uploader were already
released, but the existing private `company-price-sources` Storage bucket
still allowed XLSX only. Apply
`db/sql/2026_10_13_company_price_sources_legacy_xls.sql` before the legacy
XLS acceptance run. It preserves every enabled MIME type and adds only
`application/vnd.ms-excel`.

DEFERRED, P1, USER REQUEST, 3.17.2.8 Construction Scenario Library and Staff
Admin: define a controlled, versioned library of full estimating archetypes,
starting with kitchen modules and furniture. A scenario describes the complete
base composition, evidence-triggered branches such as doors, drawers, shelves,
lighting and significant hardware, material and labor requirements, plus a
low-impact allowance for cheap construction sundries. It is not a universal
furniture ontology and must never silently invent a supplier SKU, a price, a
labor route or a catalog record. The earlier narrow draft focused on legs and
wall suspension, and is explicitly superseded, see
`notes/CONSTRUCTION_PATTERN_LIBRARY_3_17_2_8.md`.

Create a staff-only Admin interface to list active and inactive patterns, read
their human-readable contract and machine rules, edit a draft, activate a
version, deactivate a version, and view where a version was used in estimates.
Every edit and activation requires an immutable version and audit history. The
interface must not expose source evidence to non-staff users and must not allow
an edited rule to rewrite a completed estimate. Dependency: approve the V2
data contract and deterministic Estimation use path before UI implementation.

ACTIVE, IMPLEMENTATION CHECKPOINT `5f6360f`, P0, 3.15.24 canonical object quantity and durable Object Detail route:
make item quantity editable on File Review, Objects, and Object Detail. All
three screens share `rfq_detected_objects.quantity` as the canonical record;
the estimate row is its synchronously updated workflow read model, avoiding an
extra detected-objects query on every screen render. A change must preserve unit
self cost, recalculate commercial line and project totals, clear that object's
approval, and become visible on every screen without rerunning Estimation.
Objects Review keeps the fast live-session bridge, but its normal link must use
the durable company-scoped object route token so an expired Streamlit session
restores Object Detail instead of falling through to Upload. Acceptance covers
edits from both new inputs, cross-screen persistence, reapproval behavior, and
the expired-session Review scenario in authenticated production.
Object Detail follows its existing approval boundary: table edits and item
quantity remain a page-local draft until Approve Estimate persists one snapshot.
Back to Objects must ask before discarding a changed draft. Objects quantity is
an independent immediate-save field. Both quantity controls clear their current
value on focus so the first typed digit replaces, rather than appends to, the
displayed value. The Objects quantity input shares the Sale price input axis.
The native browser confirmation is not accepted UI. Use the Costerly-styled
discard modal. Changed-draft approval must submit through the live Streamlit
session, not the cold query-string snapshot reload. The component-rerun draft
bridge was rejected after two production failures because it exposed an
intermediate Object Detail render. The replacement stores the draft through the
authenticated `save_rfq_object_detail_draft` RPC and then triggers exactly one
native Approve callback; Objects quantity uses the authenticated
`save_rfq_object_quantity` RPC and updates the current DOM without a Streamlit
rerun. The additive migration was applied on 03.10.2026. Production acceptance
must compare both changed and unchanged Approve timing, confirm that quantity
save dims immediately, and confirm grouped money formatting and Materials totals
after editing any material row. The zeroed-Materials regression was traced to
ordinary rows rendering `data-policy-percent="—"`; the client calculator treated
every row as a pricing-policy row. Ordinary rows now render an empty attribute,
with a deterministic regression test. Changed-draft approval also writes the
recalculated totals and approved state together, removing the redundant second
authorization/read/write approval pass.

COMPLETED AND OWNER-ACCEPTED, P0, 3.15.25 Processing to File Review handoff
latency: the first File
Review render must reuse the exact validated Detection payload already persisted
by Processing instead of repeating ownership, run, detected-object, and usage
reads. Refresh and restored sessions continue loading Supabase. The complete
marker must not begin a deliberately extended gray interval. The zero-delay
candidate was rejected because the browser observer missed the marker and
exposed intermediate Streamlit DOM. Use only the bounded 120 ms handshake needed
by the existing 80 ms watcher, while preserving Cloudflare target readiness.
Production acceptance completed: the transition is fast, intermediate fragments
are no longer exposed, and the owner accepted the remaining gray interval of
approximately 1-2 seconds. Checkpoint: `5c322bf`.

HISTORICAL, SUPERSEDED FOR NEW PERFORMANCE WORK, 3.15.23 P0 authenticated full-reload optimization: production telemetry
shows that a hard reload frequently takes 6-8 seconds and can reach the
wrapper's 8-second fallback. Preserve the accepted Fast Resume and `app-ready`
readiness contract. The first candidate removes the legal release lookup from
authenticated Fast Resume and repeated session reruns, records product activity
off the render path, and performs the first Platform Admin and Last Estimate
lookups concurrently. Sign In still performs the required Terms gate. Do not
add a polling fragment or a second full-page rerun merely to activate header
controls. Treat the separate server-ready to browser-received delay as a
distinct Streamlit transport/render investigation, not as proof of slow Python.
The active transition pass also covers Upload, Profile, Admin, Partners, File
Review, Objects, and Object Detail navigation. Acceptance requires every normal
transition to complete within 3-4 seconds, no intermediate broken DOM, and the
destination opening at the top. Current production evidence isolates three
defects: Last Estimate repeats an already completed latest-estimate lookup,
Object Detail transitions lack target-ready closure and masking, and first-load
Partners/workflow routes retain transport or data-load outliers above 4 seconds.
The approved repair sequence is: close masked internal transitions from the
destination `app-ready` event, then keep ordinary Objects to Object Detail and
Back navigation inside the live Streamlit session. Object Detail approval keeps
its snapshot-bearing reload until editable-line persistence is redesigned, but
must preserve the wrapper trace so the destination can close the transition.
Production acceptance must also verify the authenticated navigation controls on
File Review. Server telemetry confirms that `account_controls_render` ran, but
the owner observed the control rail missing visually, so DOM visibility remains
unknown and is not closed by server-side render evidence.
Production checkpoint `7c81a5a` is owner-accepted for the current transition
speed, scroll-to-top behavior, and authenticated workflow navigation rail. The
owner confirmed that the rail now survives File Review, Objects, and Object
Detail navigation. This remains an intermediate performance checkpoint because
post-fix p50/p95 and remaining initial-load outliers are not yet closed.
The first native Object Detail bridge candidate did not intercept production
links reliably: Object Detail still opened under a new trace and caused three
15-second wrapper timeouts. The second and final bridge attempt must resolve
the hidden button by both key and label. Target-side scroll reset must run after
the destination DOM is ready because the earlier pre-render reset was later
overridden by Streamlit scroll restoration.
Source inspection identifies the workflow header alignment guard as the narrow
leading cause of the missing File Review rail: it selected the first workflow
title in the document and could align the fixed controls to stale Streamlit DOM
from the departing screen. The repair must select only a connected, visible,
non-stale title and clear the previous inline transform before aligning the
current screen.
Production acceptance confirmed that selecting a visible non-stale title and
scoping each workflow guard to its screen-specific title repaired File Review,
Objects, and Object Detail return navigation while preserving fast transitions
and scroll-to-top.
The 2026-10-03 Profile to Last Estimate outlier began a File Review server run
within about 0.50 seconds and completed auth plus membership in 237 ms, but the
run never completed `server.screen_render` or emitted `app-ready`. Earlier Last
Estimate evidence completed in 864 ms with a 22 ms screen render. Treat this as
a likely File Review/Supabase I/O outlier, not a transition-wrapper diagnosis.
If it repeats, add scoped timing around File Review data loading and then a
bounded timeout/recovery based on that evidence.
The later File Review regression is now isolated more narrowly: initial render
keeps the navigation rail, but the deferred Naming or Preview publisher issued
`st.rerun(scope="app")` when an artifact became terminal. That full rerun
unmounted the shared rail during Streamlit reconciliation. The active repair
keeps the rail and summary outside the two-second File Review fragment; only
object cards refresh from the persisted deferred artifacts. The earlier
File-Review-only stale-Upload CSS override is removed because it addressed the
wrong phase. Pending owner production acceptance: one run must retain the rail
while both a preview and an object name replace their placeholders.

COMPLETED, P0, 3.19.1 Contacts validation and normalization, owner accepted
10.10, commits `221d448`, `4709579`:
keep Street, House Number and City unchanged. Empty Contact fields remain
permitted. A non-empty Official email must match the existing shared email
syntax rule. Phone accepts an Israeli local number beginning with `0`, or an
international `+972` form, stores canonical E.164, and displays conventional
Israeli spacing. Website, Facebook, LinkedIn and Instagram silently remove an
entered `http://` or `https://`; Website must be a syntactically valid hostname,
while each social field must use its matching service hostname and a non-empty
profile path. A pasted `www.` is removed too, while placeholders retain their
example URLs. Postal code accepts exactly seven digits and strips non-digits at
input time. Email and every URL field strip non-ASCII characters at input time;
the server rejects any bypassed non-Latin value. There are no external network
lookups. Invalid fields receive only the existing Auth-red border and
the save is blocked, with no validation-copy block or extra Streamlit rerun per
edit. The implementation must retain values, clear a red state immediately
after correction, validate all submitted fields together, and reject a bypassed
client request on the server. Acceptance requires the authenticated production
matrix for empty fields, malformed and corrected values, pasted protocol URLs,
local and `+972` phone input, successful persistence/reload, and no regression
to Contacts Logo Save, the Profile rail, protected Price Lists or cold-load
behavior.

COMPLETED, P0, 3.20.1 Bank Details validation and normalization, owner accepted
10.10, commit `fcf0c78`:
Company registration number is exactly nine digits, retaining leading zeros.
Bank, branch and account numbers accept digits only, retaining leading zeros
without invented length limits. Bank and legal names remain free text. BIC is
uppercase Latin letters/digits in its standard eight- or eleven-character
format. IBAN removes spaces, converts letters to uppercase during typing and
paste, and must pass the international IBAN structure and MOD-97 checksum.
Invalid values use the existing Auth-red field border only and block Save,
without validation copy, external bank requests or per-edit Streamlit reruns.
Owner verified authenticated production coverage of paste, correction,
normalization, blocked invalid Save, saved reload and retained Profile behavior.

COMPLETED, P0, 3.18.1 authenticated Upload first paint, owner accepted 10.10:
instrumented the complete cold path and moved non-critical Platform Admin and
Last Estimate reads behind the first authenticated Upload reveal. The resulting
three owner production hard reloads were 3.05 s, 3.06 s and 3.23 s, median
3.06 s versus the immediately preceding comparable median 3.36 s. The server
critical-path median fell from 1.03 s to 0.28 s. Fast Resume remains one Python
run; RLS remains mandatory before authenticated content; no polling, second full
rerun, synthetic loading screen, or Price Lists behavior change was introduced.

COMPLETED, P0, 3.18.2 Profile first-paint and tab-latency measurement checkpoint,
owner accepted 10.10, depends on 3.18.1: live authenticated cold evidence records
the complete Upload-to-Profile and first-open tab path without changing the
owner-accepted Price Lists interaction contract. The production cold run measured
2.30 s Upload-to-Profile visible completion, with 2.27 s server work: 1.87 s
eager Profile import plus 0.37 s Overhead Expenses. First tab renders measured
Price Lists 0.49 s, Labor Costs 0.19 s, Company Details 0.19 s, Machinery 0.57 s,
and Users 0.64 s. The safe Price Lists projection-start hook did not produce a
confirmed pre-warmed Price Lists result in this owner trace, so this checkpoint
does not claim successful tab preloading. It preserves the 3.16.7 Price Lists
screen exactly: no callback, fragment polling, upload, Source, Review, DOM, toast,
or catalog-loading-contract change. Any renewed Profile performance work must use
this cold baseline and separately validate eager-import removal and tab warming.

COMPLETED, P0, 3.18.3 cold Sign in and authenticated bootstrap architecture,
depends on 3.18.1 measurements: optimise the worst customer path from Sign in
click through the first authenticated Upload reveal, and establish one measured
bootstrap architecture shared by cold Upload, Profile and Sign in. Record the
correlated browser, iframe, Streamlit-bootstrap, sign-in action, browser-session,
RLS, header-read, first-run and reveal timings. Do not count warm navigation as
acceptance. Prefer one coherent architecture over isolated wrapper micro-tweaks;
preserve Fast Resume, native authentication controls, one Python run where
possible, the accepted transition mask, and all protected 3.16.7 Price Lists
behavior. Owner acceptance on 10.10: Terms and membership gates now overlap only
after Supabase accepts the password, both remain mandatory before Upload, and
fresh Sign in to Upload traces reached 1.98 s, 2.46 s, 2.58 s and 2.98 s without
adding polling or a second Python run. Further wrapper/iframe bootstrap work is
deferred until a separately measured performance task.

PARTIALLY ACCEPTED, P0, 3.18.4 Profile Overhead and Pricing Cost editable-policy inputs:
make Monthly Cost and Total reciprocal whole-shekel inputs, with Arnona VAT exempt,
and add a visible Total monthly overhead expenses sum. The owner rejected the
last compact-Pricing spacing revision, but selected the preceding compact Pricing
surface: grouped Delivery / Installation, Consumables / Paint consumables,
Packaging, then policy fields with explanatory `?`. Numeric and percentage
inputs now follow the product-wide end-caret design-system contract. Preserve
canonical net-overhead persistence, owner-only
authorization, a single save boundary, and the accepted Price Lists, its fragments,
polling, upload, Source, Review and catalog loading behavior. Acceptance requires
authenticated production edits in both directions, Arnona invariance, correct total
sum, Pricing zero-clear/percent format behavior, aligned compact input columns,
hard-reload restoration of the selected Profile tab, save/reload persistence, and
no Price Lists regression. A cold restored session must render its complete
authorized header controls, including Admin when platform access exists. Owner
accepted the cold-reload speed checkpoint on 10.10: post-candidate visible
completion median was approximately 0.86 s versus approximately 1.08 s in the
preceding comparable sample. The Profile-tab durable-route defect is explicitly
deferred: Pricing Cost can still reload as Overhead Expenses. Do not add another
route experiment without a fresh authenticated reproduction and DOM/message-path
evidence.

ACTIVE, P0, 3.18.5 authenticated-session legal gate boundary, owner approved
10.10: Terms, Privacy, releases, documents and acceptance history are checked
only by the fresh successful password Sign in flow. Any already-authenticated
session resume, hard refresh, Fast Resume, browser-storage restoration, tab
selection, tool action or internal rerun must not read any legal source. A
failed fresh Sign in legal read remains a visible fail-safe error, never a
resume bypass. Membership and authentication checks remain mandatory. Verify in
authenticated production trace that resume contains `server.legal_terms_gate_resume_skip`
and no `server.legal_terms_gate_lookup`, then compare the cold timing with the
11:51 UTC baseline that spent 1.88 s in the legal lookup.

COMPLETED AND OWNER-ACCEPTED, P0, 3.18.6 shared authenticated header controls
in document flow, 10.10: Profile, File Review, Objects and Object Detail now
render the one existing authenticated action component beside their own title,
not as a root-level fixed rail. The controls leave the viewport together with
the screen title during document scrolling. Production implementation:
`b5bce72`; checkpoint: `notes/SHARED_HEADER_CONTROLS_CHECKPOINT_3_18_6_2026_10_10.md`.
The owner confirmed the previously persistent scrolling defect is resolved.
Preserved: action callbacks, authorized visibility, Upload placement,
transition readiness, scroll-to-top behavior, and the Price Lists contract.
No DOM mutation, client polling, uploader, callback or Price Lists behavior was
added. The rejected fixed, top-offset and absolute experiments remain reverted.
Visual refinement is not included in this accepted functional checkpoint and
requires a separately approved UI task.

COMPLETED AND OWNER-ACCEPTED, P0, 3.18.7 unified authenticated header geometry,
10.10: production implementation `b8bd3b0`, Object Detail completion
`9bd7339`; checkpoint:
`notes/UNIFIED_HEADER_GEOMETRY_CHECKPOINT_3_18_7_2026_10_10.md`. One shared
document-flow header component anchors the action rail to the title's local
header container rather than Streamlit-generated grid columns. The owner
accepted the resulting geometry across Company Profile, File Review, Objects,
Partners, Admin and Object Detail. Document-flow scrolling, callbacks, Upload
placement, transition readiness and the accepted Price Lists contract remain
protected.

COMPLETED AND OWNER-ACCEPTED, P0, 3.18.8 Object Detail hero-card vertical
spacing, 10.10: production implementation `8c0eb53`; checkpoint:
`notes/OBJECT_DETAIL_HERO_LAYOUT_CHECKPOINT_3_18_8_2026_10_10.md`. The Object
Detail second row now consumes the one native 16px Streamlit gap beneath the
accepted `Object:` header, without adding a duplicate top margin. Preview keeps
a matching 16px bottom clearance before the Cost/VAT/Total row. The owner
accepted the live authenticated result. Preserved: the accepted `Object:` /
navigation-controls axis, shared header component, callbacks, preview source,
totals, table calculations and responsive behavior.

MERGED SCOPE, historical reference3.15.26, USER REQUEST sleeping-session recovery
feedback. Owner28November2026 now requires visible feedback on every startup,
not only detected recovery. Active pending outcome is recorded with the current
transition triage above; this is not a second implementation task. Original scope:
when a
user refreshes Costerly after a long idle period and the application or session
must wake and restore authenticated state, replace the unexplained prolonged
gray screen with an explicit recovery state such as `Restoring your session`.
Show it only when wake or recovery is actually detected, not during ordinary
navigation or fast refresh. Preserve the accepted Fast Resume, authentication,
membership validation, transition masking, and no-intermediate-DOM contracts.
Acceptance requires a real long-idle production refresh, a truthful recovery
message while waiting, no broken screen fragments, and normal navigation once
restoration completes. Trigger: resume cold-start and session-recovery work.

COMPLETED AND OWNER-ACCEPTED, 3.15.23 Object Detail edit recovery: the
navigation rail remains protected by the accepted stale-state observer, and
material edits no longer collapse the full Materials section to zero. Browser
feedback is intentionally limited to the active row Cost. Enter or blur saves
the edit, and the server remains authoritative for policy rows, section totals,
VAT, and final self cost.
The first DOM-isolation candidate did not repair material recalculation: any
material edit still collapsed the whole Materials section to zero. The next
candidate removes formatted row-cost text as a calculation input and rebuilds
every material line deterministically from `unit_cost * quantity`, followed by
the locked policy percentages and section totals.
REJECTED: rebuilding client-side material totals from editable fields produced
the same zero-collapse. Stop the duplicate browser calculator. The accepted
recovery path saves the edited field on blur and lets the existing server
transaction recalculate lines, policy percentages, section totals, VAT, and
self cost before the refreshed Object Detail is shown.
RESOLVED: production evidence showed no line `updated_at` after an edit that had
not left the contenteditable field. Restore only current-row live Cost feedback
(`unit_cost * quantity`, or the equivalent Labor row formula), while blur or
Enter remains the single persistence and authoritative server-recalculation
boundary. Do not restore browser-wide section or final-total calculation.
DEFERRED, P0, OWNER DEFERRED26November2026, 3.15.23 Approve transition optimization.
Owner prioritized this25November, then explicitly deferred it during2.19 on
26November. Resume only on owner instruction after the current release.
DIAGNOSTIC ONLY after owner correction: compare the prior mechanism and deployed
versions before repairing. Proposed asynchronous approval route is withdrawn.
The IO/diagnostic trial is preserved locally as2f24c839 and reverted by678eb4e5;
it remains unaccepted and unpublished. The owner subsequently authorized only
Coating's shared-template UI, tracked above. No new APPROVE route is approved.
candidate gate stopped by scope change at372.593s, not a successful full gate.
Incident source remains8e7a26b3/Labor2.16; subsequent Labor2.17 only changes the
authorized Coating template, not this mechanism. [Investigation](APPROVE_LATENCY_2026_11_25.md).
Current Labor2.16 owner trace05be75de-70dc-4df2-b0c0-daff0b0bcf55: click21:08:14.805UTC,
approval persisted21:08:21.838, Project server-ready21:08:26.465, browser timeout
15.812s with no correlated ready. Separate callback/purchase allocation, Project
reads/render and browser admission. Preserve atomic draft approval, purchase
review ordering, acknowledged writes, authentication and continuous correlated
shielding. Do not increase timeout or reveal stale/unapproved results to mask it.
Acceptance: clean/saved/unsaved approvals and write failures at desktop/mobile,
one acknowledged approval and current Project totals, no document replacement,
no timeout or mixed DOM, measured stage and click-to-visible evidence.
Earlier production trace
`28dac1ea-5c35-40aa-9109-8246a22c2078` showed direct-link Approve creating a
new iframe/server session while the original transition reached its 15-second
timeout with zero Python runs. Reuse the accepted Streamlit bridge when the
Object Detail snapshot is clean. Retain the direct snapshot route only when
unsaved edits must be persisted atomically with approval. Code `89dda51` is
deployed and fully tested. Two clean production bridge cycles reached visible
Objects in 2.38 and 2.42 seconds and styled readiness in 3.41 and 3.44 seconds,
instead of the previous 15-second timeout. About 1.85 seconds consistently
passes before the destination Python run begins. When resumed, instrument
`_approve_current_object_and_return`, `approve_object_estimate`, deterministic
recalculation, and the approved-state write separately. If evidence confirms a
redundant full recalculation for a clean persisted snapshot, skip only that
duplicate work while retaining the atomic snapshot fallback. Trigger: owner
resumes transition-performance work.

PROPOSED, P1 background Terms reacceptance: authenticated Fast Resume does not
block initial rendering on the legal release lookup. Add a later background
version check and a blocking in-product modal that requires the current Terms
checkbox before the user continues. Preserve immutable acceptance evidence and
document that enforcement of a newly published version is delayed until that
background check runs.

COMPLETED AND OWNER-ACCEPTED, 3.15.22 Objects Estimation live result refresh:
replace the removed
React-DOM progress writer with a server-side Streamlit fragment that polls the
persisted per-object rows while the Estimation future is active. Preserve the
fast seeded first render, stop polling on terminal completion, and do not change
Cloudflare, authentication, workflow routing, or transition readiness. Local
candidate now also clears stale process-local progress, suppresses Streamlit's
stale-fragment dimming, and keeps Delivery, Installation, and Project Summary
visible with blank values until every object has a terminal priced result.
Production acceptance and the 861-test suite passed at `8b18fc3`. Full record:
`notes/OBJECTS_LIVE_ESTIMATION_CHECKPOINT_3_15_22_2026_10_03.md`.

Current owner-approved execution order:

ACTIVE, P0, 3.15.27 Anthropic token-cost accounting: record the cost of every
successful Anthropic model request from the usage fields returned by the model,
using the configured per-token pricing and preserving the existing request,
run, company, agent and model identity. The Platform Admin Detection,
Estimation and Price Source totals must include every such recorded request,
regardless of agent version or company. This is an application-calculated
usage cost, not a claim of an invoice-level provider debit. Mistral OCR is
explicitly excluded from this task and must remain unpriced rather than being
estimated from a public list price. Acceptance: nonzero Anthropic calls in all
three categories appear in the matching company row and in its total, while
zero, failed or unavailable events are visibly distinguished from a known zero.

DEFERRED, P1, USER REQUEST, 3.15.28 full provider billing reconciliation:
create a billing system that reconciles Costerly's request ledger with official
provider billing data, records reconciliation status and time window, and
never represents a local token calculation as an exact account debit. Design
the provider credentials, access controls, retention, aggregation boundary,
credit/adjustment treatment, and Mistral ingestion before implementation.
Trigger: after 3.15.27 is accepted and provider billing-data access is
available.

ACTIVE, 3.15.19 File Review editable project metadata: render Project name,
Partner, and Client as compact inputs using the accepted 52 px Overhead input
geometry. Persist edits only to the current RFQ run, keep drafts scoped by
run, and save the final visible values before Continue to Objects. Do not
create permanent Partner, Client, or Project catalog entities before Final
Approval. Local implementation and the 868-test suite pass. Remaining
acceptance: production deployment and owner verification of editing,
persistence, and unchanged File Review to Objects transitions.

COMPLETED AND OWNER-ACCEPTED, 3.15.18 Machinery session draft restoration:
restore the previously
accepted `722b6c6` interaction contract on the current performance baseline.
Machinery changes remain in the Streamlit session across Profile tabs and write
to Supabase only through one bottom Save action. Preserve the approved machinery
capability subset and existing domain model. Production acceptance must confirm
draft retention, one-save persistence, failure retention, member read-only
behavior, and the softer selected Yes/No colors. Production acceptance passed
at `1e1edaa`; full record:
`notes/MACHINERY_SAVE_AND_INITIAL_LOAD_CHECKPOINT_2026_10_03.md`.
The owner rejected the additional checkbox for changing a persisted in-house
capability to No: the explicit bottom Save action is the confirmation. Save must
not partially persist earlier rows and then stop on that removed UI barrier.

PROPOSED, P1 Machinery atomic batch persistence and Save visual polish: replace
the sequential multi-row persistence loop with one transactional RPC so a
transport or database error cannot leave a partial Save. Remove the single
fragment flash observed after an otherwise successful Save while preserving the
accepted session draft, success notice, and one-action contract.

ACTIVE, 3.15.17 Pricing Cost restoration on the accepted `d3e83bd`
performance baseline. The Pricing persistence and deterministic calculation
contract are restored without the later transition experiments. The Profile tab
is named Pricing Cost, follows Labor Costs, uses the Bank Details white
two-column form and one Save action, and keeps the compact eight-tab rail.
Local implementation verification passes. Remaining acceptance: deploy, verify
owner save and member read-only behavior, then repeat the protected production
transition timings before restoring Machinery or File Review metadata.

PARTIALLY IMPLEMENTED, historical design entry, current scope in the Labor
section and [current handoff](ESTIMATION_LABOR_NEXT_CHAT_HANDOFF_2026_11_14.md).
Sheet Processing and Block Assembly are already implemented. Extra assembly,
finishing and full labor-operation coverage remain open. Final Materials + Labor
+ Overhead aggregation is already implemented in the accepted9.47 runtime;
its earlier open status was historical. Owner confirmed22November2026 that Front
panels MDF/veneer coating is the next block after material switching. Reuse the
chosen effective front material and its physical parts for coating quantities,
retaining cutting and edge work separately. Agree the coating rules and rates
at that stage. CONTINUATION VERIFIED23November2026: owner returned to Labor with
the21-23November handoff. Current source is the clean objects-v2 checkout,
accepted9.47 runtime6764b9a7/records90478cee; remote main still6764b9a7. Preserve
front switching's saved Labor, physical priced-configuration quantity basis,
manual edits and Production monthly-hours Overhead. No coating implementation,
new release number, provider call or runtime change is part of this review. Original request:
design and agree Estimation Calculation from
the same published Parts Check used for materials. Cover part fabrication,
Block and Common assembly, finishing at the appropriate step, and readiness
for dispatch. Resolve in-house and supplier scope against Company Machinery
and purchasing evidence. Build a new calculation path. Compare the two Lev1
CNC routes offline, then verify Lev2 B09 through physical drivers, routes,
shared setup, machine time and role hours. Extend to full Lev2 and both Adda
objects. Preserve the accepted
Material Plan. Link the single priced Lev2 cutout to its physical ID
`view-002:worktop-cutout-01`; Parts marks it `cooktop` as a hint and the
handoff calls it a sink. Carry the Adda glass supply form, finish technology,
and packaging labor policy as open decisions. Final monetary aggregation is
the next Estimation stage. Do not treat this historical entry as permission to
restart the completed blocks. A new block's scope and numbering require the
owner's decision. Starting evidence:
[November Labor handoff](ESTIMATION_LABOR_NEXT_CHAT_HANDOFF_2026_11_14.md).

The initial Lev1 comparison used company-supplied stock in both scenarios.
That subcontractor pricing scope is superseded. The offline replay links 29
Parts rows from `run_8394e4fdaec540e2b5c26e3bae5f29fd` to the saved purchase
plan. It finds 47 panel parts and 61 cutting blanks under the existing
14 layup assumptions. One B02 backing panel (2180 × 1530 mm) does not fit
the allocated 2440 × 1220 mm stock. Reconcile this with the deferred Lev1
material review. Confirm CNC capability, machining features and time norms
for the in-house case, and quote scope for the subcontractor case. B09 and
the broader controls remain pending.

The owner specified a two-piece B02 backing from pre-veneered stock with
veneered edges, and agreed to assume drilling for the comparison. A trial
layout with two 2180 × 765 mm pieces, 6 mm spacing and 5 mm perimeter trim
uses six veneered MDF sheets at the saved price and 11.78 m of backing edge.
Confirm the seam position, actual CNC spacing and final edge schedule before
changing the published Material Plan. The price comparison is provisional
until company time and rates, finisher scope, and contractor quote are confirmed.

For the Lev1 subcontractor scenario the owner specified one bundled offer
covering stock, CNC cutting and drilling. Suppress the company sheet demands
covered by that offer and the corresponding internal machining costs. Keep
unbundled hardware, edging and assembly. In-house CNC retains the sheet
demands in Materials and charges machining and operator labor separately.
Obtain a bundled quote and verify its scope before final pricing. A
machining-only tariff cannot price this scenario. Check how the new bundle
classification affects the existing Materials percentage base before runtime
integration.

IMPLEMENTED and restored in Labor V1.2.19; live acceptance of all routes
remains open. Sheet Processing compares CNC or a format panel saw with
manual drilling, machine or iron-on edging, and the supplier option. The
restored code reproduced the saved Lev1, Lev2 and both Adda controls.
See the [release record](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#labor-v1219-restore-from-the-v1215-checkpoint).
A fourth fully manual cutting route is DEFERRED; prefer subcontracting
for shops without a suitable panel saw or CNC.

Proposed for Calculation after the 16 November routing discussion. Allow
mixed routes within one estimate when the workshop lacks CNC. Compare a
supplier stock-plus-CNC package for cabinet groups with in-house panel-saw
cutting for suitable rectangular groups, including veneered MDF fronts.
Use the existing Company Machinery panel-saw capability. The saw route
requires a feasible straight-cut sequence and any specified grain matching.
Keep routine drilling in-house where supported. External machining after
cutting requires a supplier who accepts customer blanks and prices the
remaining operations. Compare complete costs for the same finished parts,
including sheet yield, usable remnants, machine and operator time, and
supplier minimums or delivery charges where applicable. Bill each operation
and each sheet once. The existing resolver selects one route per homogeneous
group and uses provisional volume limits for the manual fallback. Validate
the mixed estimate and calibrate the panel-saw workload before integration.

ACTIVE, P1, USER REQUEST. Estimate CNC workload from the same Parts Check:
record blanks, one-pass geometric contour length and rough sheet count by
material, thickness and stock format. Use a bounded rectangular layout with
coordinates to derive eligible common lines by sheet, cutter and pass. Deduct
each eligible shared interval once; keep the no-share reference and separate
drilling, trim and repeat passes. Calibrate batch setup, sheet load, table
unload/cleanup, operator off-table work and machine motion with shop/CAM evidence.
On the revised
Lev1 case, 62 blanks total 211.798 m of rectangular perimeters. Current
area-based planning returned 11 sheets. The archived rectangular heuristic
from `c6b5b47` returned 12 including six veneered MDF 20 mm sheets, with
6 mm spacing, 5 mm trim and grain-constrained veneer. It measured 0.717 ms
p50 and 0.745 ms p95 over 301 local repetitions on preloaded data. Validate
across Lev2 and Adda and obtain measured time before adopting coefficients
or touching the published Material Plan.

CNC research: [Vortex](https://www.vortextool.com/mobile-app) gives tool-specific
MDF/particleboard feed references (about 13.3 and 19.7 m/min for the two
documented two-flute examples). These do not estimate the entire sheet cycle.
A [manual melamine example](https://www.woodworkingcanada.com/r5/showkiosk.asp?listing_id=4129304&switch_issue_id=51090)
uses 0.5 min loading/program selection, 4 min machining, 3 min unloading,
and 0.5 min cleaning. [KOMO](https://komo.com/wp-content/uploads/2020/07/Material-Handling-Automatic-2.0-2019.pdf)
reports about 50 seconds for its automatic exchange. [Router-CIM](https://cimtechsoftware.com/routercim_online_help_current/nesting_bridge_parameters.htm)
assigns common lines by cutter diameter. The owner approved planning defaults
of five minutes loading, three minutes removing parts and scrap, and two
minutes cleaning per processed sheet, with manual sheet exchange. These
are approved estimate inputs, pending shop measurement for calibration.

The owner approved a drawing-only calculator with 10 minutes setup per
compatible stock batch, an 8 mm standard cutter and 8 m/min planning feed.
The offline pilot `use_cases/wood_cnc_calculation.py` estimates drilling at
10/20/30 seconds per eligible finished part by area (0.15 and 0.50 m²
boundaries). It uses 3 seconds per blank/pass as a transition proxy,
with half a minute per tool change and zero changes for one cutter. The
thick-stock scenarios (two passes over 22–40 mm, three over 40–50 mm and a
long-reach alternative over 32 mm) are estimating assumptions. The [CMT 8 mm
example](https://www.cmtorangetools.com/eu-en/router-cutters-chucks-for-cnc/solid-carbide-up-downcut-spiral-bits)
has 32 mm of cutting length; [Leitz](https://www.leitz.org/fileadmin/Downloads/Lexicon/EN/Leitz_Lexicon_Edition_7_-_05_Routing.pdf)
lists longer variants. Validate actual tooling, fit and passes in the shop.
The separate solid wood scenario supports ready glued panels or individual
planed blanks, preserves grain and uses a 6 m/min pilot feed with a two-pass
allowance on typical stock. Keep raw lumber preparation and solid-edge
profiling, sanding and finishing as separate operations. Validate species,
thickness, usable blank dimensions, clamping, feed and passes on a real job.
Lev2 has no solid stock assigned in its saved Part-to-Material Plan mapping.

Edging is a distinct operation with sides, metres and machine time. The
owner confirmed 7 m/min of feed, 10 minutes per tape batch and 12 seconds per
side on 16 November. Use EVA hot melt as the standard dry-interior estimating
profile. Solid wood lipping is a separate special order. Treat exposed and
semi-exposed sides and floor/moisture-exposed edges as needing protection.
Omit an edge only when its protected construction or material treatment is
known; the drawing-only estimate carries a visible allowance and reviews
unknown joints. The owner approved dry mating edges without tape when
required for fit, and the standard grooved construction for 6 mm HDF backs
and drawer bottoms. Budget no tape on those captured edges. Groove machining
belongs to the mating panels and still needs a separate machining allowance.
[AWI](https://awinet.org/standards/requirements-manufactured-wood-casework/aesthetic-4/)
specifies edging for exposed and semi-exposed casework edges.
[SCM](https://www.scmgroup.com/en_BE/scmwood/products/joinery-machines.c884/single-sided-automatic-edge-banders.885/me-35.791)
supports the conveyor feed example, and [Algolan](https://algolan-express.co.il/)
publishes reference tariffs of ILS 6/m for 17 mm and ILS 11/m for 28 mm, ex VAT.
[Etzel Tsidky](https://etsel.tsidky.co.il/materials-and-prices/) lists regular
and wide 1.3 mm edging at ILS 9.50/m and 14.50/m including VAT. Obtain tape
type, material inclusion, minimums and actual edge bander limits. Budget
nonstandard exposed curves and mitres through a capable supplier. Apply an
explicit provisional 1.5 multiplier only to measured nonstandard metres that
lack a direct quote. Etzel Tsidky's published edging service is straight only.
Reject separate edging charges when the supplier bundle
already includes them. Use the supplier's net bundle amount and add standard
Israeli VAT once, with gross and tax visible separately.

The offline calculator exposes `CncParameters` and `EdgingParameters` as
named machine estimate settings and reports the effective settings in each
replay. Feed, timing, thickness/pass tiers, cutter classes and drilling tiers
are configurable. A persisted source and an editor for machine parameters can
follow after approval of the calculation model.

The offline replay `tools/replay_wood_cnc.py` passed seven targeted tests
and ran on saved Lev1, Lev2 and Adda without changing their Material Plans.
Lev1: 12 sheets, 62 blanks, 202.457 m after subtracting 9.341 m common
LDSP cuts, 223.499 m counting depth passes and 223.904 pilot CNC minutes.
The confirmed B02 veneer edging is 11.78 m. The detailed Lev2 replay on
15 November found 16 sheets and 100 blanks in the partial layout. It used
191.408 m of path, 245.426 CNC minutes including 26.500 drilling minutes,
and 101.056 m over 155 edge passes in 65.437 minutes under the original role
templates. The 16 November replay gives 152.716 m over 231 edges, taking
88.017 minutes with the broader coverage. The new allowances include both
long edges of the plinth and cabinet tops/bottoms, plus the full outline of
case sides and open shelves while their interfaces are unconfirmed. CNC time
reproduces unchanged, as does Lev1's approved 11.78 m of B02 veneer edging.
Lev2's saved `cb_parts_material_demand_v1` purchase route calculates wood
sheet counts from summed area × 1.10, divided by sheet area and rounded up.
It bypasses the per-part fit filter. The saved quantities reproduce as 12
LDSP, 4 HDF and 1 veneered MDF, including the oversized demand areas. The
CNC layout used 11 LDSP, 4 HDF and 1 veneered MDF for the placeable subset.
Reconcile stock formats before interpreting that difference as a purchase saving.
Labor V1 leaves the purchase quantities intact, verified against the saved
controls and the first deployment's runtime. On the same Parts and Material
Plan snapshots, Lev1 purchases 12 sheets and lays out 12, Lev2 purchases 17
and lays out 16 with two B05 carcass sides 2535 × 620 × 17 mm left unplaced,
and Adda purchases 20 and lays out 21 with five unplaced pieces. In Adda,
HDF 6 mm alone uses 8 sheets versus 6 purchased. Resolve these group-level
differences before using the layout to set purchase quantities.
Offline format check: splitting the 2886 mm plinth into two test pieces of
1443 mm and filling one 2800×2070 sheet each of LDSP and HDF with compatible
parts gave 16 sheets for 105 dimensioned blanks (10 standard LDSP, 3 standard
HDF, 2 large sheets and 1 veneered MDF). A dedicated large sheet for each
long-stock group gave 18. A whole plinth fit in a 17-sheet trial with a
hypothetical 3000×1500 LDSP format. All trials passed stock boundaries and
8 mm spacing. Confirm finish, stock, work envelope and plinth seam before
adopting a format. The 0.192734 m² LDSP demand is the contrasting end of
the kitchen worktop, not an unidentified cabinet part. Parts Check preserves
its polygon. Material Demand passes the area only and assigns 17 mm LDSP as
a construction assumption. A conservative 635×419 mm blank fit on standard
LDSP sheet 10 of the 16-sheet split-plinth scenario, if the finish matches.
Owner correction on 16 November: route the contrasting end with the
worktop and exclude it from LDSP. Oversize concealed HDF backs use joined
standard-format blanks. Do not procure oversize stock solely to keep a back
in one piece. The offline trial split B05 into 556×1250 and 556×1251 mm.
With the short-axis orientation tried first for ungrained HDF, all 15 HDF
blanks fit on four 2400×1220 sheets. This gives 16 sheets for 106 blanks
including the two-section plinth: 10 standard LDSP, one 2800×2070 LDSP,
four standard HDF and one veneered MDF. The exact HDF seam was a test.
Close the chosen seam locations and stocked format for the visible sides,
four veneered corner panels, two plinth end joints, and the
existing 17 vs 15 door count discrepancy. The 14 grooved HDF positions are
now explicit edge-tape exclusions under the approved construction default.
Adda has ten oversized wood rows.
These unit-cost and time estimates are partial. No production hook.

ACTIVE, P1, USER DIRECTION. Build the sheet layout in Parts within Analyze
and publish it with the checked physical parts. Feed the deterministic
layout with compatible stock formats, and preserve a link from each blank
and placement to its original part. Concealed backs and plinths permit
splits. Visible facade panels require one piece. Publish unresolved stock
and geometry explicitly. Calculation reads the same saved layout for
material purchasing and CNC workload. Final aggregation combines the
calculated estimates. The product Calculation stage is distinct from the
legacy vision call with that name. First replay Lev2, Lev1 and Adda from
saved Parts before changing the published Material Plan path. The current
runtime still publishes Parts Check, then builds the existing Material Plan.

ACTIVE, P1, USER REQUEST. Wire the approved Israel default for subcontracted
cabinet-sheet CNC into the offline replay, then verify it before integration.
On 16 November 2026 the owner approved ILS 245 ex VAT per standard 2440×1220
mm melamine-faced chipboard sheet at 17 mm, including stock and straight
cutting for kitchen carcasses. Apply the same default to Lev2 fronts with
unspecified material. The ILS 225 median for explicitly white stock remains
a price reference. The 17 mm prices are median published material-plus-cut
prices from Algolan, Alfandari and Egoz and match the reviewed
`bundled_panel_service` benchmark in
`db/sql/2026_09_28_manufacturing_cost_parameters_israel_benchmark_v1.sql`.
Alfandari and Egoz specify 2440×1220 mm. Algolan does not publish a sheet size.
Egoz limits ordinary cuts to eight rectangular parts per sheet. The open
listings do not establish nationwide market shares or included standard
drilling. The owner also approved ILS 12 ex VAT once per physical part where
drilling or internal machining is needed or assumed. Exclude cut-only parts
and suppress the allowance if the selected quote already includes that work.
Algolan publishes this supplement for specified extra internal features at
any thickness. The use for assumed drilling is a Coasterly allowance.
USER QUESTION, 16 November: review whether the allowance overstates standard
drilling. Lev2 applies it to 86 parts from role and thickness templates.
Algolan's terms cover specified internal work such as shelf holes, rebates
and LED channels. Validate the billable subset and supplier inclusions
before changing the rate or treating the ILS 1,032 as a job quote.
Labor V1.2.8 saved Lev2: the generic supplier price values the 2800×2070
sheet at ILS 245, while the in-house area reference is ILS 585.63 for that
sheet alone. The other 15 sheets total ILS 3,673.94 in-house versus
ILS 3,675 under the supplier allowance. Confirm the supplier's wide sheet
price and billable drilling on the same quote before judging the price
gap or drawing conclusions about supplier margin.
Research follow-up, USER REQUEST, P1 pending. Use matched material,
thickness, format and services for the make-versus-buy comparison;
freight is outside this comparison. [Mazonit](https://www.mazonit.co.il/prdFiles/melamin16.pdf)
lists 2800×2070 melamine at 17 mm but does not quote this job. Do not
treat the wide-sheet in-house reference or a standard 2440×1220
melamine service tariff as a wide-sheet supplier quote. The same
flat rate makes a different error on Adda: 7 HDF 6 mm sheets are
ILS 1,715 under the supplier allowance versus ILS 734.37 in-house
stock; the 17 plywood sheets are ILS 4,165 bundled versus ILS 4,311.83
in-house stock. The ILS 5,532 vs 7,141 result sums the two displayed
cards, not a matched supplier quote. [WOODWEB](https://woodweb.com/knowledge_base/Cost_Per_Sheet_for_CNC_Part_Cutting.html)
shows volume and scope affecting per-sheet rates; [C.R. Onsrud](https://cronsrud.com/when-does-a-cnc-machine-make-sense-for-cabinetmakers/)
uses 20% as a scenario assumption for doors and fronts, not a market
benchmark for CNC subcontracting. V1.2.9 now separates sheet rates by
material, thickness and format. Pending supplier validation covers actual
stock, cuts, drilling and supplied-file scope on Lev2 and Adda.
The Lev2 check placed all 79 standard-format LDSP blanks on ten 2440×1220
sheets capped at eight parts (nine sheets with eight, one with seven). Ten is
the count lower bound. The 2400×1220 search found eleven with that cap. The
cap belongs to the supplier's terms, not the general layout. The illustrative
ten-sheet ILS 245 rate with ILS 12 allowed for all 79 parts gives ILS 3,398 ex
VAT and ILS 4,009.64 payable, excluding the large sheet and other materials.
For other stocks, match material, finish, thickness, sheet size and included
operations. Record preliminary net material-plus-straight-cut reference
rates for the first replay. Use ILS 225 for explicitly white 17 mm melamine,
ILS 310/340 for white/coloured 28 mm melamine, ILS 210 for raw plywood 17 mm,
and ILS 290 for white two-sided HPL plywood 17 mm (three-provider medians).
Use ILS 230 for standard raw MDF 17 mm as a rounded single-provider reference.
[Etzel Tsidky](https://etsel.tsidky.co.il/materials-and-prices/) lists ILS 210
for the stock and ILS 60 for standard cutting, both including VAT. The public
price does not give a cut limit or include confirmed drilling, contour routing
or finishing. Coasterly finishes raw MDF in-house. Keep Algolan green MDF at
ILS 210/230/310 for 17/19/22 mm and birch plywood at its listed thickness rates
(e.g. 18 mm ILS 280, 30 mm ILS 450, format unlisted). For glued pine 2440×1220
use rounded midpoints ILS 465/565 at 18/28 mm from Alfandari and Egoz. Egoz oak
butcher block costs ILS 520/1,050 at 20/40 mm for 2500×1000. For straight PVC
edging use provisional ILS 7/m at 17 mm and ILS 12/m at 28 mm, rounded from
the Algolan and Alfandari rates (ILS 6/7.50 and ILS 11/12.50 respectively).

Procure MDF with natural veneer already bonded on both faces and no lacquer
when finishing in-house. Keep grain and specified veneer edging explicit.
[Alfandari](https://alfandari.biz/פורניר/) offers pre-bonded MDF and
[CNC machining](https://alfandari.biz/שירותים-לנגרים/), with no published
veneer price or stock count by variant. [Makor HaFormica](https://makorhaformaika.co.il/catalogs/veneer/)
supplies bonded veneer on 1220×2440 or 1220×3050 MDF. [Mazonit](https://www.mazonit.co.il/קטלוג-מוצרים/2395/שינוקי)
offers factory-lacquered Shinnoki MDF at 2790×1240×19 mm as a separately
specified finish. [Bemida](https://bemida.co.il/product/פורניר/) displayed
ILS 575.30/m² and ILS 1,671 total on 16 November for 16.5 mm MDF with crown-cut
oak veneer at 2420×1200 mm, with straight cut to size and no finish, edging or
add-ons. Its [CNC request](https://bemida.co.il/cnc-dxf/) lists oak-veneered
MDF at 16.5/28 mm under stock materials. Available quantity and CNC quote
are still unknown. The same retail configurator publishes ILS 155.70/m²
for standard raw brown MDF 17 mm with straight cut to size. Obtain separate
prices for a full bare sheet and CNC. Confirm reverse-face specification,
available quantity and VAT before presenting this as an actual wholesale tariff.
Keep ILS 575.30/m² as an observed retail price for a straight-cut part.
The virtual profile uses the budget allowance listed above. At the same
2420×1200 size with straight cutting and no edging, [Yam HaPirzul](https://www.yamhapirzul.co.il/product/סיבית-מלמין/)
displayed ILS 406.56 (ILS 140/m²) for 16.5 mm graphite melamine chipboard.
Bemida's oak MDF price is 4.11 times that retail chipboard price. Russian
board-only examples give 4.65–5.97 times for 16 mm two-sided oak MDF compared
with 16 mm oak-look melamine chipboard. These ratios describe the selected
quotes and still leave the local full-sheet veneer price open. No comparable
package tariff was verified for the exact Lev2 raw 6 mm HDF; use a matching
quote or separate stock and machining rates.
Israeli straight-cut benchmarks include [Camisa](https://www.camisa.co.il/product/מדף-mdf-לוח-מתועש/)
at ILS 45 for up to 12 cuts on one ordinary MDF sheet and Etzel Tsidky at
ILS 60 including VAT for standard cutting. They do not itemize the cutting
component of Bemida's veneered MDF price. Compare a matching whole-sheet
price, a straight-cut quote and any drilling on the same specification.
Thickness-based passes change estimated time and toolpath when billing is
based on time or machine travel. Use the quoted price for a per-sheet bundle.
Store hours and cut-metres as supplier overrides, with a billable-time or
path definition and a supplier-specific rate. Woodi publishes ILS 600/hr
including VAT (ILS 508.47 ex VAT) for custom CNC. No comparable public Israel
wood-router per-cut-metre rate was verified. Whole-job quotes are outside the
automatic calculation. Leave unmatched stock, custom decor, oversize and
machining inclusions visible. Use the stored Parts layout to count sheets.
Remove only material and work actually covered by the supplier quote. Keep
the legacy per-job calculator out of the new path. Verify profile override,
no duplicate stock or machining charges, and VAT on the offline Lev2 control.

The owner approved ILS 55 gross/hour for CNC on 15 November, equivalent to
ILS 68.75/hour with the 25% employer load. Retain ILS 50 gross/hour for
ordinary workshop labor. Existing Estimation applies the employer load once
to ordinary labor. Machine costs and supplier invoices use their own rates.
Confirm the asset rate for each machine and a full supplier quote before
comparing complete route costs. The previous market example was
[Maof](https://www.maof-hr.co.il/job/232614/) at ILS 52/hour.

DEFERRED, P1, USER DIRECTION. Retire the old Labor Engine after the new
Calculation path is accepted and removal checks pass. The existing Python
module currently has only a test caller. Preserve the separate Company
Machinery and operation/service catalog readers.

Historical reference, 3.15.7. The new Calculation direction supersedes the
September plan to extend the v0 runtime. Keep the
[Labor foundation checkpoint](LABOR_FOUNDATION_3_15_7_CHECKPOINT_2026_09_30.md)
and [September plan](MATERIALS_LABOR_NEXT_CHAT_HANDOFF_2026_09_30.md) as
reference evidence. Reuse only material verified for the new path.

ACTIVE, pending Railway deploy, auth regression: pressing Enter while focused
in the Sign in password field must submit Sign in, never trigger Forgot
password. The local 29.09 observation proved that Streamlit selects the first
form submit button, which was Forgot password. The local implementation is
complete. Preserve recovery and verify it in the real authenticated production
browser after Railway becomes available.

UI follow-up, local Price Source: inspect and correct the observed green-on-green
status treatment. Reuse the accepted production status-token hierarchy, then
validate the actual rendered local and production states. Do not infer the
cause from the local screenshot alone.

0. Backlog, cross-agent failure observability: record every attempted run before
   network, file, model, or persistence work begins. Keep an internal failure
   record with agent name, company-safe correlation ID, input type and URL/file
   metadata, stage, bounded diagnostics, timing, model/provider metadata, and
   sanitized error. Build an internal review queue with retry, evidence view,
   grouping by failure signature, and alerting for repeated or systemic failures.
   Scope: Detection, Estimation, Price Source, Material Identity, and future
   agents. This is internal only, must not expose one company's content to
   another, and must not slow the happy path. The current Tsidky URL fetch
   failure is the first acceptance case.

1. Finish 3.15.4 Price Source integration with the shared Material Resolution
   Core. Detailed checkpoint: `notes/PRICE_SOURCE_MATERIAL_RESOLUTION_3_15_4.md`.
2. Run the first representative production Price Source through the resolver
   and accept exact, shortlist, and unmatched behavior with real evidence. The
   second Tsidky run is not accepted: service separation improved, but canonical
   resolution and the bounded Identity Agent failed their acceptance criteria.
3. Build the internal material identity review interface as task 3.15.5. Staff
   must be able to inspect the source evidence and bounded shortlist, link an
   existing reference material or create a reviewed new identity, preserve an
   immutable decision audit, and publish a confirmed alias for future imports.
   This is an internal Admin workflow, not a required company-user action.
4. Optimize Price Source end-to-end latency as task 3.15.6. Benchmark URLs,
   PDFs, spreadsheets, and photos separately; measure fetch or upload, parsing,
   model time, legacy material and offer persistence, identity resolution, and
   final UI refresh. Batch remaining row and offer writes, avoid repeated reads,
   preserve accuracy and audit behavior, and add honest stage progress or a
   recoverable background workflow for genuinely long runs. The first URL
   baseline was more than two minutes: 60.6 seconds in the model, about 31
   seconds in legacy persistence, and about 36 seconds in the original
   sequential identity stage. The identity stage is already batched; its new
   production timing remains to be measured.
   Coatings pricing coverage is a separate deferred input task: seek an
   evidence-backed Israel B2B catalog or invoice from a professional factory
   coatings channel, beginning with Sayerlack through its Israeli professional
   representative. Do not seed Israel baseline prices from retail suppliers or
   foreign retail prices. Preserve real purchase-pack prices. A price-per-liter
   figure may only be a comparison fact inside a comparable product line, never
   the estimation fallback price.
5. Complete operations, labor, machinery, and subcontractor reference models.
6. Replace the legacy Estimation Agent only after those inputs are verified.

- 3.15.4 Price Source Material Resolution integration: active, P0. The
  implementation candidate routes every activated Price Source row through the
  shared resolver after extraction, so historical rows can be processed without
  repeating OCR. Exact identity links the private company material to the
  reference catalog. Shortlists and unmatched identities remain private and
  enter the review buffer. Resolution events are append-only, same-version
  batch reruns are idempotent, and resolver failure does not invalidate a
  completed price import. Production currently has zero Price Source rows, so
  the historical pass correctly examined zero rows. The first production URL
  then extracted 47 rows: 41 price-ready, one unresolved, and five excluded;
  identity resolution produced two exact links and 39 bounded shortlists. That
  run exposed a latency regression: sequential identity writes added about 36
  seconds after the 60.6-second agent call and about 31 seconds of legacy row
  persistence. The resolver candidate now batches candidate, source-row, and
  audit writes. A 40-row regression test enforces one write per destination
  table. Full suite: 657 passed. Production timing acceptance remains pending.

  P0 production acceptance blocker from the second Tsidky run on 29.09: v5
  extracted 51 rows, with 37 active prices, five evidence-based unresolved rows,
  and nine operation-service rows correctly excluded. This fixes the earlier
  error where four edge-banding application rows became materials. Preserve and
  regression-test this rule for cutting, drilling, machining, edge-banding
  application, assembly, installation, and delivery on similar supplier pages.
  Canonical resolution is not accepted: zero rows linked, 36 returned
  `no_compatible_identity`, and one returned a shortlist. The resolver currently
  treats a canonical material's missing stored specification as a conflict with
  every extracted attribute, so useful candidates disappear before the agent.
  Change retrieval so only explicit contradictory hard attributes reject a
  candidate; missing canonical attributes reduce confidence and remain visible
  to bounded comparison. Add controlled family-to-category retrieval for sheet
  materials and solid timber without widening automatic-link rules. Correct
  Israeli timber section notation such as `5/2.5` to an evidence-based 50 x 25
  mm section instead of `5 x 2.5 mm` or diameter. The bounded Identity Agent
  produced no recorded decisions in this run; stop swallowing that failure,
  record its error and timing, call it only for rows with useful bounded
  candidates, and preserve the 90 confidence plus no-hard-conflict auto-link
  gate. Reprocess the persisted source rows through the corrected resolver
  without repeating URL extraction, then accept service exclusion, candidate
  recall, automatic links, review routes, latency, and immutable audit together.

- 3.15.3 Material Resolution Core: completed, P0. The deterministic candidate
  resolves exact supplier SKU, company alias, market alias, hard attributes,
  then a maximum-five shortlist. The production read-only benchmark returned
  797/797 correct unique alias matches and 201/201 correct unique supplier-SKU
  matches, with zero false resolutions across five collision keys. The additive
  schema migration is applied to production. The active resolver is
  `material_identity_v1`; all four protected tables were verified through the
  service role before 3.15.4 began.

- 3.15.2 Israel material baselines and furniture-core completion: active, P0 by
  owner direction. The production activation checkpoint is verified: 280
  active v1 baselines cover 280 distinct materials, retain 331 evidence links,
  have complete approval metadata, and expose confidence 10 to 65. The next
  checkpoint is also complete: the isolated company-first resolver handles
  VAT-exclusive normalization, compatible units, multiple supplier ranges,
  price-scope separation, baseline fallback, and explicit review results. A
  production batch resolves all 280 active catalog materials, but production
  has no company material offers yet. Next, Price Source must link recognized
  company items to `reference_material_id`. Automatic Estimation fallback,
  widened identity linking, and private-data market learning remain separate
  decision gates.

- 3.15.1 Israel Reference Catalog foundation: completed at `1f8d6ab`.
  The ordered master plan is `notes/ISRAEL_REFERENCE_PROGRAM_PLAN.md`. Its
  Packages A through J preserve the accumulated material and price work and add
  the approved shared Price Source, identity-candidate, market-learning,
  operations, review-governance, and Estimation-readiness sequence. Production
  now contains the verified schema, identities, profiles, candidate offers, and
  aliases recorded in `notes/ISRAEL_REFERENCE_CATALOG.md`; continuation moved
  to 3.15.2.
  Replace the empty legacy material, work-time, and machining-points foundation
  with a multi-market reference architecture. Global material, operation, and
  labor-role identities remain separate from market-specific prices, local
  specifications, and productivity standards. Israel is the first explicit
  market (`IL`, `ILS`), and cross-market fallback is forbidden. Company data
  remains first priority; an exact Israel baseline is second; unsupported scope
  returns `needs_review`. The schema candidate deliberately contains no invented
  price or time seeds. The candidate taxonomy now contains 82 material
  categories, 43 physical drivers, 77 operation identities, and 29 labor roles.
  The first seven sourced Israel batches add 76 exact material identities and
  85 observed offers: 24 panel offers, 16 fixed-price Blum hardware offers, one
  galvanized steel stock-length offer, five coating/consumable offers, and 14
  solid-wood/OSB offers, nine PVC edge-band offers, plus sixteen acrylic offers
  covering eight raw sheets and eight cut-to-size equivalents.
  `notes/ISRAEL_REFERENCE_MASTER_CHECKLIST.md` is now the fixed coverage
  denominator: 395 materially distinct estimation cells across wood, metal,
  glass, stone, plastics, hardware, fasteners, coatings, consumables,
  upholstery, electrical components, installation, and packaging. Current
  evidence closes 2 cells and partially covers 21; 372 remain empty.
  None is promoted to an active market baseline from a single or incomparable
  source. Continue source coverage and independent-source comparison before
  activation. Before additional broad source harvesting, integrate the accepted
  shared Material Resolution Core contract with Price Source. Ordered backlog:
  (1) define the shared reference, company, source-offer, and identity-candidate
  cards; (2) unify category, specification, unit, alias, scope, provenance, and
  confidence vocabularies; (3) add the candidate lifecycle and immutable review
  audit; (4) route Price Source through exact SKU, company alias, Israel alias,
  hard filters, and a maximum-five shortlist; (5) link matched company items to
  `reference_material_id` while keeping unmatched usable items private; (6) add
  a separate eligibility gate for anonymized market observations; (7) make
  reviewed identities and aliases available to future imports through a
  versioned resolver index; (8) specify merge, split, deprecation, remapping,
  and historical reprocessing behavior; (9) build the staff review tool after
  the lifecycle and permissions are verified; (10) apply the complete migration
  chain to a clean database and test idempotency, tenant isolation, rejection
  cases, and reprocessing before activation. The review tool is explicitly in
  backlog and is not part of the current schema-contract revision. Contract:
  `notes/ISRAEL_REFERENCE_CATALOG.md`.

- 3.14.1 CNC / Laser costing foundation: active, P0 by owner direction. The
  owner promoted this task to the highest current priority on 28.09. Follow
  `notes/CNC_LASER_FINISH_PLAN_2026_09_28.md`. C1 production schema is verified;
  C2 read-only Staff Admin has a tested implementation candidate awaiting live
  acceptance. The material catalog remains preserved but paused until the CNC
  subsystem reaches its production checkpoint. The calculation engine is
  demand-driven and runs only a required process for one
  homogeneous part group. CNC `Yes` means in-house. CNC `No` uses a narrow
  panel-saw plus manual route only for simple low-volume rectangular work and
  otherwise uses a CNC subcontractor. Sheet laser `No` defaults strictly to a
  subcontractor; rough basic in-house cutting is a rare explicitly confirmed
  exception. The active CNC route has one explicit estimate level
  from 1 to 5; level 3 is the effective untouched default and is not feedback.
  Explicit changes append a bounded behavioral-calibration event without
  estimate cost or customer content. The local candidate passes 514 tests.
  `db/sql/2026_09_28_cnc_estimate_levels.sql` and the broader manufacturing
  parameter migration were applied to production on 28.09. The isolated
  deterministic router, exclusive calculator dispatch, four pure calculators,
  reserve-level selection, supplier-minimum handling, inclusion boundaries,
  parameter snapshot IDs, and scenario fixtures are implemented and pass the
  full suite locally. Active parameter resolution now enforces exact scope,
  containing thickness bands, provider isolation, units, currency, effective
  dates, approval, provenance, and explicit missing or ambiguous review states.
  It never selects the nearest unsupported scope. None of this is connected to
  current Estimation results. Continue with Revision A migration review and the
  read-only Admin parameter library.

- 3.12.1 Price Source Agent accuracy: historical tracking, superseded by active
  3.16.7 for current implementation and acceptance. Preserve the following
  revision history as evidence, but record all new Source Agent work only under
  `notes/PRICE_LISTS_REBUILD_3_16_7.md`. Improve real supplier-source
  extraction, material-type classification, unit normalization, confidence,
  and ready-versus-unresolved decisions while protecting the accepted 3.10.1
  Price Catalog UI checkpoint `d18b533`. The approved v3 candidate adds row-level
  Material Type, document number and totals, VAT evidence, semantic duplicate
  protection, and Source Details timing and TC. Automated verification and a
  representative production evidence pass remain required. Revision 2 now
  separates extracted and active counts in the completion notice, shows time
  and TC immediately, removes manual Price Source reruns, and restores native
  file-delete hit testing. Revision 3 removes confidence as an activation gate,
  blocks only price-critical VAT and package-conversion uncertainty, standardizes
  normalized names, and adds row-level Review, Edit, and Remove. Revision 4 moves
  those actions into the main catalog, exposes unresolved rows in a visible Needs
  review block, removes whole-source deletion, and repairs the client-only stuck
  Extracting prices state. Revision 5 treats repeat uploads as row-level update
  checks: exact duplicates skip the agent, changed inputs report new, updated,
  unchanged, and unresolved counts, unchanged offers are not rewritten, and
  missing rows are preserved. It also restores the accepted compact catalog
  geometry after the row-action visual regression. Revision 6 opens only the
  original source from Source/View, paginates Needs review for responsive row
  actions, marks only activation-blocking fields, removes duplicate editor
  headings and row gaps, and suppresses non-informational hover tooltips.
  Revision 7 preserves that geometry, lowers the Needs review labels by 3 px,
  removes duplicate fragment reruns, and reuses a tenant-scoped read snapshot
  for fast UI-only actions while invalidating it after every data mutation.
  The owner accepted revision 7 in production at `d99a594` as the fast working
  Price Lists interaction checkpoint. Visual polish is not final, but further
  agent-accuracy work must preserve this version. Revision 8 adds internal
  source-family and revision metadata for recurring files and URLs while
  retaining exact-duplicate short-circuiting and row-level new, updated,
  unchanged, and missing behavior. Revision 9 prevents invalid multi-document
  selections from entering processing. Revision 10 block A adds first-class
  internal-estimate and customer-sale provenance, keeps internal rows reviewable
  until their isolated offer lane exists, and deterministically excludes selling
  prices from material costs. Revision 11 adds an explicit server completion
  marker so a completed run cannot leave the optimistic Extracting prices state
  behind. Revision 12 makes that marker processing-cycle aware, so an old idle
  marker cannot immediately cancel the next click's progress state, and removes
  the misleading zero unchanged count from unresolved-only duplicate results.
  Revision 13 establishes the MVP uploader contract: multiple JPEG/PNG pages
  remain one logical document, while PDF, XLSX, and CSV keep only the first
  selected document. In a mixed selection, the first file selects the route:
  photo-first keeps all JPEG/PNG pages, document-first keeps only that first
  document, and a compact note explains the rule when files are rejected.
  Photos retain a four-column, two-row scrollable grid; a single document gets
  a centered enlarged card with a readable name. Revision 14 block B1 adds a
  first-page PDF preview and structural XLSX/CSV template identity so renamed or
  value-updated workbooks remain auditable revisions of one source family.
  Revision 15 extends real previews to XLSX, CSV, JPEG, and PNG, blocks a second
  PDF/spreadsheet against the document already rendered in the uploader rather
  than only filtering the latest picker batch, and keeps every completed
  Extract result visible until the next Extract attempt. Sequential JPEG/PNG
  pages remain supported as one photo document. Revision 16 isolates the
  invalid-second-document drag state: the accepted chip and preview stay
  visible, only the existing card border turns red, leaving the zone clears the
  red state immediately, and the yellow explanation appears only after reject.
  The owner accepted the complete uploader behavior in production at
  `1a2d7ca`; this is the rollback checkpoint for upload selection, previews,
  repeat-result feedback, and occupied-zone drag indication.
  Revision 17 block B2 is now a tested production candidate. Internal estimates
  activate only when VAT and package conversion are resolved, stay in the shared
  Material Prices catalog without a fake supplier, and version within their
  recurring source-family lane. Supplier, unknown-supplier, unrelated internal,
  and reviewed-row offers remain isolated. The full suite passes with 403 tests.
  Production acceptance remains pending for one internal workbook, its changed
  revision, and coexistence with a supplier offer for the same material. After
  that evidence, source-level VAT confirmation is block C. Mixed-document
  queueing remains deferred under 3.12.3, and resolver priority remains deferred
  until both offer lanes have production evidence.
  Revision 18 block C1 is now a tested candidate. Needs Review can apply one
  explicit currency and VAT basis to a persisted internal source without another
  agent call. Complete positive unit prices can enter the B2 internal lane even
  when line quantity is zero; unresolved units or conversions stay in review;
  deterministic non-material cost rows are excluded. The full suite passes with
  407 tests. Production acceptance on the latest internal workbook remains
  required before C1 becomes a checkpoint.
  Contract: `notes/PRICE_SOURCE_AGENT.md`.

- 3.12.2 Cross-agent Token Cost observability: pending, P1 after the Price
  Source Agent cost display establishes the shared convention. Show compact
  `TC X.XXX` per completed run and total cycle from persisted provider usage
  without double counting. Preserve model, prompt version, input/output tokens,
  configured pricing source, and unavailable-cost state. Apply to Detection,
  billable OCR, Naming, Estimation, and future agents.

- 3.12.3 Batch Price Source ingestion: deferred after MVP, P2. Let an owner drop several
  independent PDF, spreadsheet, and image documents in one action, split them
  into logical sources, and process them through a bounded sequential queue.
  Each source needs its own validation, progress, result, retry, duplicate or
  revision decision, timing, and TC so one bad document cannot block or obscure
  the others. Preserve the existing rule that several JPEG/PNG pages may form
  one logical document; grouping mixed photos into documents needs an explicit
  user or deterministic grouping contract before implementation.

- 3.12.4 Existing email registration guard: tested candidate, P1. After an
  invitation signup is submitted, treat Supabase's obfuscated existing-user
  response and explicit `email_exists` response identically. Keep the signup
  form open, mark Email, and show `This email already has a login. Sign in or
  use another email`. Do not create a pending legal registration, legal event,
  company, or membership, and do not consume the invitation. The full suite
  passes with 409 tests. Production acceptance with one existing address and
  one fresh address on the same unconsumed invitation remains required.

- 3.9.1 Machinery and production routing foundation: active, P1. Add a compact
  16-capability profile across woodworking, metalworking, and finishing while
  retaining the 27-row database catalog for compatibility and history,
  with wood CNC and metal laser cutting as separate first-class capabilities.
  Company owners record explicit in-house availability, minimum technical
  limits, costing basis, and optional regular subcontractors only for operations
  that are realistically outsourced. Saved rows collapse to a summary and
  multi-value capabilities use selectable pills. The additive Supabase migration was applied on 24.09:
  all five new tables are available, the catalog contains 26 active rows, new
  company tables are empty, anonymous catalog access is denied, and all 124
  prototype `company_machines` rows remain untouched. The owner/member Profile
  UI, deterministic production-context snapshot, and automated scenario
  coverage are implemented locally and 291 tests pass. The real owner/member
  production pass, mobile/keyboard pass, commit, deployment, and acceptance remain pending. The production
  context is not sent to Anthropic until the owner explicitly approves transfer
  of private machinery, supplier, and pricing data or approves a sanitized
  payload contract. Continue from `notes/MACHINERY_FOUNDATION.md`.

- 3.8.1 Railway hosting migration: accepted production checkpoint. Preserve
  production checkpoint `bbb8297` and retain the Streamlit Cloud deployment as
  rollback while the existing Cloudflare wrapper runs against Railway at
  `app.costerly.ai`. The
  wrapper selects the Railway backend only for the staging hostname and uses
  the selected backend origin for all transition handshakes. Acceptance
  requires clean hard refresh, Sign in, Upload to Profile, Profile to New
  Estimate, Profile to Upload, and Sign out cycles without gray, white,
  unstyled, or mixed-screen frames, plus complete correlated runtime telemetry.
  Direct Railway testing is not visual acceptance because it bypasses the
  Cloudflare transition wrapper. The owner explicitly approved switching the
  production wrapper backend to Railway after confirming the direct Railway
  runtime was materially faster. The owner completed repeated Sign in, Profile,
  New Estimate, return, and Sign out cycles and accepted the result as fast and
  production-ready. Trace `a6152e2d-517a-4faa-a125-311c46faa3ef` measured the
  initial Auth reveal at 4.011 seconds; accepted warm styled reveals were mostly
  0.677-1.356 seconds with one Python run. Known acceptance gap: one first
  Profile cycle after a repeated Sign in hit the five-second mask timeout and
  reached ready at 10.869 seconds, and the owner observed one negligible broken
  frame. Retain both as follow-up evidence rather than claiming zero visual
  defects. Verification: 238 tests passed. Checkpoint commit: `4b8b24a`.
  Protected production checkpoint: `bbb8297`.

- 3.8.2 Password recovery: closed by owner on 24.09 without further production
  acceptance work. The working flow and email changes remain preserved at
  checkpoint `f1de50e`; do not treat the former Gmail and full-matrix follow-up
  as active unless the owner explicitly reopens it. The historical contract and
  unresolved verification record remain in `notes/AUTH_PASSWORD_RECOVERY_HANDOFF.md`.
  The completed implementation added a user-visible
  Forgot password flow using the existing Supabase Auth account and the final
  branded application origin. Reuse the accepted Sign in visual and transition
  system, keep account-existence responses neutral, use a single-use expiring
  recovery link, and enforce the registration password policy on reset. Verify
  the actual Supabase recovery-mail transport and redirect contract before
  implementing the production send path. The recovery email and browser-session
  handoff now reach the Reset password form. Production password submission
  was verified by the owner on 23.09: the form changed the password, returned
  to Sign in, and the new password authenticated successfully. The remaining
  active scope is production visual acceptance of the Sign in feedback layout:
  Password and Forgot password share one label row, feedback appears only when
  needed below the input, moves the primary button by one compact line, and
  disappears immediately when the user resumes editing. Production recovery
  acceptance must cover partial Sign in input, syntactically invalid email,
  wrong credentials, recovery immediately after a failed Sign in, and reset
  validation in strict order: password policy first, password match second.
  Server-rendered field markers must replace stale client validation state, and
  every new feedback response must become visible even when Streamlit reuses
  the previous DOM container. Production verification of this sequence remains
  pending. The production recovery mail must also use the repository subject
  template
  `Reset your Costerly AI password [{{ .TokenHash }}]` so every
  request has a distinct subject and mail clients do not thread separate
  recovery attempts together. The HTML template must remain in its light
  Costerly AI palette in dark-mode mail clients, using email-compatible color
  declarations rather than relying on client theme defaults. The hosted
  Supabase template is external state and both changes must be verified
  independently after applying the repository values. The 24.09 Gmail iOS
  screenshot verified that the light background and logo survive dark mode,
  but Gmail still inverted the main paragraph to white. The repository
  template now applies the Gmail blend-mode text guard and removes the nested
  gray page, bordered card, and rounded card treatment in favor of one flat
  white message surface. Production verification remains pending after the
  updated HTML is copied into Supabase and a new recovery message is generated.
  Continue from `notes/AUTH_PASSWORD_RECOVERY_HANDOFF.md`. The owner established
  a mandatory scenario-first UI rule on 24.09: every interface revision begins
  with a complete agreed behavior matrix, and implementation, automated tests,
  and production acceptance must follow that same matrix. Do not resume 3.8.2
  through isolated visual patches.

- 3.8.4 One-time team invitations and access removal: completed and accepted in
  production. The owner confirmed the additive Supabase migration was applied
  on 22.09. Each freshly generated bearer link is not tied to an email, expires
  after 24 hours, and is consumed atomically by the first successful membership
  creation. The Users tab lets only the owner generate a link and remove a
  member after confirmation; the owner cannot remove themself. Removal deletes
  only the `company_members` relationship, not the Supabase Auth user. The
  legacy `company_join_links` table remains untouched as a rollback surface but
  is no longer read by the new application path. Verification covered one
  successful registration, rejection of the consumed link, member removal,
  fresh access denial for that member, and preservation of Profile -> Users
  after link generation. The owner-facing raw token is plain text with a
  dedicated Copy action, never a navigable link. The Join registration screen
  reuses the accepted Sign in heading, full-width submit geometry, validation,
  loading spinner, and retained-screen transition behavior, without the
  redundant explanatory subtitle. The owner accepted the production result on
  22.09. Implementation commits: `013a67b` and `15d5aea`. Railway required a
  manual Deploy Latest Commit because the expected GitHub autodeploy did not
  trigger; that deployment-integration defect remains a separate follow-up and
  does not invalidate the accepted invitation behavior. Verification: 244 tests
  passed.

- 3.8.5 Railway GitHub autodeploy reliability and build timing: completed, P1.
  GitHub `main`
  accepted commits `b9f27d4` and `785d828`, and Cloudflare Pages deployed the
  same source automatically, but Railway did not create a deployment until
  `Deploy latest commit` was triggered manually. Verify the service Source is
  connected to `kzhivin-lgtm/costerly-app` on `main`, Autodeploy is enabled,
  Wait for CI is disabled while no GitHub Actions workflow exists, Watch Paths
  are empty, and Deployments has no skipped or approval-waiting pushes. Then
  prove the repair with one harmless GitHub commit that produces a Railway
  deployment without manual intervention. The baseline deployment exposed
  approximately 112 seconds of build work, including 51 seconds for pip, while
  Railway displayed more than four minutes end to end. The current experiment
  replaces `requirements.txt` with the standard `pyproject.toml` plus `uv.lock`
  path recognized by Railpack 0.39.0 and Streamlit Community Cloud. Local cold
  dependency preparation completed in 7.49 seconds and installation in 0.197
  seconds. Commit `bf0581d` proved the repair: Railway created deployment
  `4dec029a-5989-419c-8be8-751f1e41c954` automatically 16 seconds after the
  push timing mark, selected uv on Railpack 0.39.0, passed its healthcheck, and
  reported success after 193 seconds. Explicit build steps fell from about 113
  seconds to about 72 seconds, a reduction of roughly 41 seconds or 36 percent.
  Approximately 114 seconds before server start remain outside the itemized
  build steps and belong to Railway scheduling and deployment orchestration,
  not dependency installation. Verification: 263 tests passed and both the
  direct Railway health endpoint and `app.costerly.ai` returned HTTP 200.

- 3.6.2 Hard-refresh Sign in reveal stability: preserve the accepted in-button
  spinner and one-run Sign in while preventing partial Upload DOM from appearing
  after Command-Shift-R. Production trace
  `eaf99421-c863-4886-ac74-e34f8d56298b` measured Sign in at 1.106 seconds with
  one Python run, target visibility at 1.077 seconds, and app-ready only 29ms
  later. Replace the insufficient two-frame release criterion with 120ms of DOM
  quiet and a 450ms fail-open. Status: accepted production checkpoint at
  `fb1ad97` (v3.6.2). The user confirmed fast Sign in, the accepted in-button
  spinner, and no partial screen in the tested hard-refresh cycle. Protected
  rollback points: v3.5.11 (`aa05a5d`) and v3.6.1 (`f334338`).

- 3.6.1 Labor Costs table compaction: fit the complete worker summary table
  inside the Profile content width without horizontal clipping. Stack Edit and
  Remove vertically in a narrow action column, show `Hourly` and `Monthly` only
  in the table, omit the employment factor from Pay Details, and size the
  controlled-value columns around their longest supported labels. Shorten the
  managed Position labels, remove Cabinetmaker / Joiner and Purchasing Manager
  from new selections, and hide the optional clear control in the three Labor
  Costs selectors without changing their dropdown action. Existing archived or
  active records retain their stored codes; the retired cabinetmaker code is
  presented as Carpenter. Status: accepted in production at `f334338`
  (v3.6.1); the user confirmed the compact table result. Protected rollback
  checkpoint: v3.5.11 (`aa05a5d`).

- 3.5.2 Profile and Auth performance stabilization: keep v3.4.2 (`86117ba`)
  as the emergency rollback boundary without treating it as a measured speed
  baseline. Split the first Profile path into lazy module import, Profile shell,
  styles, header, tabs, and active content. Use complete production traces to
  identify the earliest slow boundary before changing behavior. Restore warm
  Profile and Auth transitions to the previously accepted range, retain native
  Streamlit actions, encrypted Fast Resume, sessionStorage fallback, route
  restoration, and the Cloudflare transition mask, and accept only after two
  complete user-visible cycles show no broken intermediate screen.
  Production evidence for candidate 3.5.6 identified and removed a redundant
  Upload-to-Profile rerun: navigation now changes screen state in the native
  Profile button callback before the next script render. Acceptance remains
  pending a deployed full-page reload with matching wrapper/server build and
  two clean cycles. The next isolated target is the 1.9-second synchronous
  browser-session store measured during Sign in.
  Regression protection now includes a shared callback-safe screen setter, a
  source test rejecting widget navigation followed by explicit rerun, a
  wrapper/server build handshake with one guarded reload, and per-transition
  Python-run counts. Production acceptance must show matching builds and
  `python_runs=1` for both Profile directions. Status: accepted production
  checkpoint at `aa05a5d` (v3.5.11). The user confirmed satisfactory behavior,
  the in-button Sign in spinner, and clean transitions. The first cold Upload
  to Profile remains somewhat slower than repeated transitions and is accepted
  for this stage rather than retained as an active defect.

- 3.1.12 Refresh route persistence: after browser refresh, restore the same
  authenticated product screen and, where applicable, the same nested tab.
  Apply one explicit navigation-state contract to Profile, File Review,
  Objects, Object Detail, Registration, Company Setup, Auth, and future screens.
  Preserve authorization checks and never restore a company-scoped resource
  without revalidating access. The current revision mirrors only safe route
  state into the outer Cloudflare URL, forwards it to each new Streamlit iframe,
  restores the selected Profile tab and persisted RFQ/estimate/object context,
  and reuses the existing Supabase ownership checks before rendering protected
  resources. Auth and invite-driven screens remain derived from their existing
  authorities. Active Processing intentionally fails safe to Upload because its
  file bytes and futures are not durable yet. The first production revision
  restored Profile after shared account controls had already rendered, causing
  duplicate `company_sign_out` keys. The corrected revision restores Profile
  and its tab before account controls render. The Cloudflare transition layer
  now covers both Profile to Upload and Upload to Profile while the restored
  screen is assembled. Status: accepted production checkpoint at `e48bb71`;
  the user confirmed refresh preserves Profile and its selected tab, no
  duplicate-key error remains, and both transition directions are clean.

- 3.1.11 Profile to Upload transition integrity: identify and remove the
  intermediate stale or partial screen visible after Continue to upload.
  Preserve the accepted Profile and Upload layouts, native button behavior,
  transition telemetry, and the v3.1.10 navigation callback. Production logs
  confirm a 0.712-second click-to-ready transition with only 0.291 seconds of
  server work and a 1.3ms Upload render; the visible defect is Streamlit's
  incremental client DOM patch while the old Profile marker is still present.
  The current revision reuses the Cloudflare startup mask only for this
  transition, reveals the iframe on the correlated Upload `app-ready`, and has
  a five-second fail-open timeout. Status: accepted production checkpoint at
  `4738cb3`; the user confirmed no intermediate screen in either direction
  between Profile and Upload.

- 3.1.10 Company Profile navigation and Overhead Expenses copy: restore the
  accepted v3.0.57 full-width tab rail on the current stateful, lazy-rendered
  tabs without reverting the v3.1.8 performance improvement. Use Overhead
  Expenses consistently in the table heading, save action, success message,
  and save errors. Remove the current React Aria selection underline, emphasize
  only the active tab, and remove the zero-height save bridge from document
  flow, including its outer Streamlit element wrapper, so Overhead Expenses
  starts at the same height as Contacts. Rename Price List to Price Lists.
  Preserve the working expense persistence path and defer Sign out sizing,
  Save Contacts, and Save Company Details. Status: production work-in-progress
  at `9ab5814`. The rail, active-tab bold treatment, plural `Price Lists`,
  Overhead Expenses copy, working Save, and removal of the red React Aria
  indicator are visually confirmed. A small residual vertical offset remains
  between the Overhead Expenses card and the other tab contents. Do not add a
  guessed negative margin. The accepted rollback boundary is `b58b1f5`, restored
  without history rewriting at `6a403b0`. Production telemetry then confirmed
  that the remaining whole-page jump is not scrolling or tab CSS: the transient
  zero-height `scroll_parent_to_top()` component occupies one 16px root layout
  gap on the first Profile render and disappears on the tab rerun. The current
  revision moves that utility component into the hidden Sidebar while preserving
  its scroll-reset behavior. The remaining Expenses-only offset was addressed by
  limiting `@st.fragment` to the save bridge instead of wrapping the complete
  tab. Profile to Upload navigation now changes screen state in a pre-render
  callback, preventing a partial Profile delta before the Upload rerun. Status:
  accepted production checkpoint at `3f8c80a`; the user confirmed the page no
  longer jumps, the Expenses alignment is correct, and Save remains functional.

- 3.1.9 Auth transition integrity: execute Sign in and every Sign out through
  native Streamlit callbacks before the next script render. Remove the
  intermediate Login/Profile render that can expose a broken screen or two
  logos. Preserve the current cookie, sessionStorage fallback, telemetry,
  native click behavior, and accepted layout. Status: functional production
  acceptance at `8182c51`. Clean Sign out measured 0.75-1.22 seconds and clean
  Sign in measured 1.29 seconds, with no broken screen observed. A telemetry
  follow-up closes failed Sign in transitions so later successful timings do
  not inherit stale correlation IDs.

- 3.1.8 Profile latency optimization: preserve the accepted six-tab geometry
  and working Save Expenses path, but render only the selected tab. Reuse the
  company access already verified in the current Python run and load the
  company profile row only for Contacts or Company Details. Status: accepted
  production checkpoint at `4c6d628`. Repeated Upload to Profile improved from
  3.36 seconds to 1.06-1.12 seconds, with server time reduced from 2.36 seconds
  to 0.29-0.30 seconds. The first cold transition improved from 4.23 seconds
  to 2.66 seconds.

- 3.1.7 Internal transition telemetry: measure Sign in, Upload to Profile,
  Profile to Upload, and Sign out from the browser click to the next rendered
  screen. Correlate each result with auth network time, company access lookup,
  Profile load, screen render, and Python reruns. The browser observer is
  passive and bubble-phase only. It must never cancel, delay, disable, or
  replace a native Streamlit click. Status: production measurements complete.

- 3.1.6 Streamlit runtime regression test: production was observed on unpinned
  Streamlit 1.64.0 while the verified local environment uses 1.58.0. Pin 1.58.0,
  rebuild production, and compare the same deep iframe startup boundaries. If
  startup does not improve or protected behavior regresses, revert the pin.
  Status: rejected. The first 1.58.0 Login took 7.06 seconds, followed by four
  iframe-only traces that never reached the auth component and timed out after
  8.26-8.39 seconds. Production is pinned back to 1.64.0 to prevent drift.

- 3.1.5 Deep iframe startup telemetry: split the embedded Streamlit startup
  gap into component script, component render, browser storage read, callback,
  and final app-ready boundaries. Record production Python, Streamlit, and
  Supabase versions before deciding whether to pin currently floating runtime
  dependencies. Status: implementation ready for production verification.

## Working rule
- A broken core layer must be repaired and validated at its actual integration point. Disabling or bypassing it is not an acceptable primary fix; fallback behavior is only an additional production safety mechanism.
- Every new two-file benchmark cycle starts two fresh instances on separate unused ports and opens both Chrome tabs automatically so `page-23.pdf` and `Металл (1).pdf` can run in parallel under the same code version. Keep older benchmark servers and result screens available for side-by-side comparison; stop them only on explicit request or when resource/port conflicts require cleanup.

## Historical Active ledger
- 3.1.2 Pilot Fast Resume: remove the initial browser-session rerun with a
  30-minute encrypted partitioned resume cookie, retain sessionStorage as the
  compatibility fallback, and keep Supabase as the authority for user and
  company access. Ship disabled first, then verify production enablement,
  fallback, expiry, tamper rejection, and two Sign out / Sign in cycles.
- 3.1.1 Production Observability Foundation: persist correlated browser and
  server timing boundaries without blocking render, changing UI geometry, or
  recording credentials, PII, file names, or RFQ content. Apply the Supabase
  migration and Cloudflare Function secrets before production verification.
- Company Profile follow-up after the v3.0.59 Save Expenses checkpoint:
  diagnose the duplicate heading observed after Sign out, then verify Contacts
  and Company Details remain on their selected tab after Save. Recheck the full
  sign-in, upload, profile, save, logout, sign-in, and reload cycle before
  declaring the checkpoint stable. The Other Spendings migration is applied.
  Do not change the accepted table geometry or the working Expenses save path.
- 3.2.1 Labor Costs: replace the placeholder with an owner-only employee cost
  register. The first production candidate uses one informal `Worker name`
  field, managed Department and Position lists, Monthly Salary or Hourly Rate,
  Average Hours per Month for hourly workers, and a derived Monthly Bruto total. The
  personnel records live in `company_employees`, separately from the Estimation
  `labor` catalog. Net salary, tax, pension, National Insurance, and total
  employer burden remain deliberately out of scope until their calculation
  contract is defined. The initial production version at `b6a3cd8` is an accepted
  rollback point. The current revision moves saved workers above the form, uses
  the Overhead Expenses typography, uses three-column role and hourly rows,
  removes numeric steppers, resets every field after Add, and opens owner-only
  editing from a small pencil beside the worker name. The rejected native-grid
  rewrite was reverted. The pencil is now before the name so edit controls form
  one vertical column. The selector fix targets Streamlit 1.64 React Aria groups,
  inputs, buttons, and option states while retaining the older BaseWeb rules.
  Status: accepted production checkpoint at `1df98c5`; the user confirmed the
  pencil alignment, vertically centered selector text, and purple focus states.
  The current minor candidate removes the extra Add Worker card top margin and
  limits bold disabled styling to calculated text inputs so the disabled
  `Select position` placeholder stays regular weight. Status: accepted
  production checkpoint at `dfcf5ef`; the user confirmed the final spacing and
  selector presentation.
- 3.2.2 Users invitation link: replace the loose heading and code block with the
  existing Users table-card design, keep the owner-only link clickable, and use
  the same compact 12px inter-section gap as Labor Costs. Status: visually
  accepted and pushed at `dff220c`; 186 tests passed.
- 3.2.3 Compact Profile header: remove accumulated Streamlit gaps above the
  visible header, equalize the page-to-title and title-to-tabs spacing at 34px,
  use actual 36px Profile action buttons, align their visual axis with the logo,
  and expose Projects as a disabled placeholder pending its route and data
  contract. Status: visually accepted and pushed at `1f30416`; 186 tests passed.
- 3.2.4 Profile transition compatibility: keep the accepted v3.2.3 action
  alignment and bind the existing Profile-to-Upload transition curtain to the
  stable `profile_to_upload` key instead of visible copy. Status: accepted in
  production as part of v3.2.5.
- 3.2.5 Profile navigation priority: rename the file-workspace action to
  `New Estimate`, keep `Projects` first and `Sign out` last, and prioritize the
  profile tabs as Overhead Expenses, Labor Costs, Price Lists, Contacts,
  Company Details, and Users. Remove the manually maintained build-version
  secret override and enforce matching Streamlit/Cloudflare versions in tests.
  Status: accepted in production at `b372d3d`; 187 tests passed.
- 3.3.1 Authenticated home composition: preserve the accepted Upload logo size
  and position exactly, reduce the three-line product credo, place compact
  Projects, Profile, and Sign out controls between the credo and native upload
  card, and keep Projects visibly disabled until its route exists. Status:
  accepted in production at `cf35d9b`; the full Sign out label is visible, the
  two lower gaps are code-defined at 32px, and 188 tests passed.
- 3.4.1 Company logo normalization: rename the Profile tab to Bank Details and
  add a separate owner-only Company Logo card below Save Contacts. Accept PNG,
  safe self-contained SVG, and first-page PDF sources, normalize them without AI to
  a private 1024px square PNG card, retain only its private Storage reference,
  and instrument conversion, upload, database update, cleanup, and load.
  Status: accepted production checkpoint at `2a6ac0f`; the supplied SVG was
  converted, previewed, saved, and persisted in production, and 203 tests
  passed. Separate PNG and PDF production checks remain pending.
- 3.4.2 Company Logo saved-state UI: hide the empty right-side preview frame,
  keep Drop or Upload available for replacements, align the two-column saved
  composition, use a full-width active Change Logo action backed by the native
  picker, apply the shared 32px Profile action gap, keep drag-over purple, and
  dismiss the success notice after five seconds. Status: accepted in production
  at `32497dc`; 204 tests passed. Closed.
- Profile success-message consistency: move success feedback above Save actions
  across the remaining Profile tabs and use a common dismissal rule without
  changing persistence handlers. Status: deferred to a future block; Company
  Logo already follows the intended placement.
- Auth UI follow-up: improve Sign out press/progress/completion feedback without changing the accepted Sidebar session component, adding JavaScript click interception, `pointer-events: none`, capture handlers, or focus-based infinite spinners. Preserve v3.0.51 refresh persistence and verify two consecutive Sign out / Sign in cycles.
- Unified Detection/OCR experiment sequence — quality first; every step must preserve the stable 3-object and 15-object boundaries before the next step begins:
  1. Make benchmark run IDs unique so repeated runs cannot overwrite prior object results. RFQ OCR uses the V2 rendered-pages route. Naming is text-only and receives locked Detection facts plus OCR snippets, never the PDF again.
  2. Validate the V2 rendered-pages OCR route on `mistral-ocr-4-1`. Mistral retired `mistral-ocr-4-0` on 2026-09-30, which produced `400 Invalid model` in production. Structured vision annotation remains part of the V2 evidence contract. Record OCR completeness, p50/p95, dimensions, tokens, and total time.
  3. Continue the dimensions work already started. Bind every external dimension to the same object index, evidence page, and OCR region; never promote a component size to the whole-object envelope; when axes conflict, return unknown plus a concise clarification instead of guessing. Do not add another full-document pass.
  4. Make Naming text-only. Keep the separate Naming Agent and immutable object list, but stop sending it the PDF again. Pass indices, evidence pages, relevant OCR snippets, and locked Detection facts. Preserve current naming quality and target 2–3 seconds.
  5. Parallelize the first document stage. Start the single Direct PDF OCR request and visual-only commercial object locking at the same time. Join once both finish, then reconcile OCR evidence against the locked object IDs without a second full-document analysis.
  6. Parallelize the post-lock stage. After object IDs and order are immutable, start short Naming and technical OCR enrichment as parallel branches. Neither branch may add, remove, merge, split, or reorder objects.
  7. Completed in v3.0.35: File Review waits only for OCR, Detection, and the authoritative result save. Naming v4 now runs in the background, updates only unchanged provisional names, and no longer blocks the user; full OCR and runtime diagnostics also remain outside the critical path.
  8. Completed in v3.0.40: Processing uses measured Golden stage weights, an ease-in Detection curve, and OCR page-count pacing buckets; the early sprint and slow finish are removed without changing backend work.
  9. Run the acceptance benchmark. Use fresh files and at least three cold runs per file; compare object boundaries, names, dimensions, OCR completeness, p50/p95, tokens, cost, and total user-visible time.
  10. Prepare production concurrency later. Add organization-wide limits, backpressure queueing, 429 handling, and visual-only Detection fallback. Keep one PDF as one OCR request; do not restore per-page fan-out.
- Closed routing experiments:
  - Rendering pages while earlier pages entered OCR produced about 3.5 seconds of overlap on the 11-page file, but is superseded by Direct PDF because the main route no longer renders pages.
  - The 4-versus-6 page-worker experiment is retired. Future concurrency control applies across whole PDF requests from different users, not inside one document.
- Objects Estimation: manual sale price override should stay authoritative after self-cost changes, with manual label and SC-changed notice.
- ACTIVE, P1, V3.1, USER REQUEST, 2026-11-20. Restore Overhead and include
  Materials + current Labor + Overhead in the persisted Self Cost and Objects.
  Owner explicitly approved the full aggregate after scope clarification, not
  just the previously hidden section. Reuse overhead_engine and the accepted
  Labor calculation, now shared by server pricing and Object Detail. Profile
  Overhead Expenses/Pricing Cost remain authoritative; saved capacity610=2016h.
  Protect Material Plan purchase/allocation totals, manual hours, per-item
  quantity normalization, one payroll load and one final VAT; preserve manual
  sale overrides and separate Delivery/Installation. Existing modern saved
  estimates upgrade deterministically when loaded, without recognition or AI.
  Store one diagnostic row (zero charge) with all component amounts, original
  source references and pre-V3.1 totals. Unchanged basis skips writes. Profile
  Save invalidates only the current company's Objects/Detail/overhead context.
  New/edited Material Plan publication and saved Labor hours update full SC.
  Pending/partial costs stay explicit subtotals, not a fabricated completed sum.
  V2.10 checkpoint/runtime0df74a4f protected. Rollback must restore previous
  totals from diagnostic rows as well as code; retain Anthropic Key2 config.
  No Detection, provider, authentication, new AI call, polling or timer changes.
  Existing parallel Labor fragment renders independent Labor/Overhead areas;
  one-shot DOM observer reconciles edits during the company read and stops on
  resolution/error or editor teardown. User approved the new V3 block/version.
  DEPLOYED, awaiting owner production acceptance, not an accepted checkpoint.
  Runtime f051b8cc:419 unit checks, seven browser suites, exact-SHA GitHub gate
  and active remote no-bypass rule verified. Desktop/mobile saved SC and Objects
  agree; ready-screen Overhead renders after the navigation cover detaches.
  Railway8281f753-034b-4a16-9d82-1ac804d9e4bb ACTIVE; public wrapper/Core
  match estimation-v3.1-b20261119231652-restore-overhead-detection-v8.4.29.
  Owner sees Overhead. Ada material blocker resolved and accepted in V3.2 on21Nov;
  the separate three-component edit/save/reopen checks below remain pending.
  Owner check after repair: verify three components/full SC, edit/save/
  reopen hours and matching Objects. No new recognition required. Paid calls0.
  Evidence: handoff workspace outputs/overhead-v3.1-20261120/.
- Add deterministic delivery and installation pricing from project subtotal / overhead settings.
- Improve catalog matching: save matched material/labor rows and mark weak matches as `needs_review`.
- Run estimation for all detected objects, not only the first object.
- Design Objects Estimation status refresh without Streamlit stale-DOM fragments.
- UI copy: enforce the product rule that the final sentence in a user-facing
  text block has no trailing period. Preserve internal periods and meaningful
  question marks, exclamation marks, and other punctuation. Password recovery
  and shared Auth validation copy now follow this rule; the remaining product
  copy still needs an audit.
- Upload: continue first app/file-load optimization; warm refresh now uses the grey screen/app-ready path, but cold start after reboot can still show one Streamlit skeleton.
- Upload performance follow-up: lazy-load screens and cleanup are done; revisit `.streamlit/config.toml`, cold-start behavior, and optional post-deploy/reboot prewarm.
- Processing: review processing-screen text wording and keep its current position as the layout benchmark.
- Objects Estimation: reduce the large vertical gap between subtitle and pricing table column headers.
- Objects Estimation: add a small blue spinner next to the running Self Cost per Unit percent.
- Objects Estimation: format object quantities as whole units, not 1.0, after estimation completes.
- Objects Estimation: Delivery and Installation should not show Self Cost pending state or Pending review buttons; keep review/status area empty for project-level rows.
- Objects Estimation: keep Delivery and Installation as project-level percentage allocations and show their sale price inputs without fake object status.
- Object Detail: show AI Confidence when available.
- Object Detail preview source and selection: tracked under Object presentation
  previews above, including the existing File Review crop and full-page
  Calculation discrepancy.
- Object Detail to Objects Estimation navigation: remove stale screen fragment flicker on return.
- Estimation 9.10 Object Detail presentation. ACTIVE, P1, USER REQUEST.
  Align Required Material, show piece only under Purchase Unit, and put
  stock sheets, glass, hardware and LED in the requested order. Show a
  collapsed Elements table with one row for each matching part type and
  size across Blocks. Both saved Adda objects passed browser checks with
  editing and return navigation. Railway deployed `b86906d`. Owner
  verification in an authenticated production session is pending.
- Estimation 9.14 Materials quantity behavior and Lev1 costing checkpoint.
  COMPLETED, OWNER-ACCEPTED, P1, USER REQUEST. Three production runs and
  offline replay agree on 28 part rows, ten purchase lines and 2,923.99 ILS
  self cost excluding VAT. This closes the Materials editor iterations
  9.11 through 9.14. The accepted flow previews costs locally, preserves
  untouched quantities, saves once, and displays read-only unit prices.
  Runtime `estimation-v9.14-checkpoint`. See the
  [release record](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#estimation-914-production-checkpoint).
- Lev1 Parts and Material Demand audit. ACTIVE, P1, USER REQUEST. After
  the 9.14 repeatability checkpoint, trace the saved run
  `run_f837297d641e489880b162626eaf5916` for unexpected Parts counts,
  repeated sheet material variants, and 10 Assumption Fallback rows.
  Compare with the current 28-row control, which still uses six allowances
  totaling 1,200 ILS and has 29 open findings on 9.14.
  Estimation 9.15 adds equal horizontal drawers and a common nominal
  thickness when vector gaps and compatible finishes support it. Lev1
  verifies one 40 mm veneer MDF requirement for the seat, ribs and right
  upright. Catalog coverage for that thickness, the contrasting tabletop
  construction and the remaining Parts Check findings are still open.
  Estimation 9.16 moves the veneer decision into Understanding and
  carries its source into Parts. Fresh Lev1 and Lev2 controls verify the
  veneered MDF choice and the plain-colour exclusion. Solid wood needs
  a verbatim drawing note. Catalog coverage stays open.
  Railway deployed 9.16 at `c279799`; production runtime verified.
  Fresh Lev1 `run_c085a65508e247349f6b2bb673a13d7d` failed acceptance
  with seven openings marked as doors despite matching Detection boxes.
  Parts priced unmeasured sheet cuts as pieces, producing 7,000 ILS
  in two allowances. Initial Front requests are identical in offline
  reconstruction. Estimation 9.17 verifies both the frame recovery with
  a Detail label and the supported-extension geometry without the
  Detection edge. Fresh Lev1, Lev2 and Adda Estimation runs used saved
  Detection inputs. Adda reproduced the accepted 2/7 block split and
  one straight-object mirror. Keep tracking Adda mirror repeatability
  and incomplete sheet demand. Railway deployed `2a4a548`; runtime
  and checkpoint tags verified. Fresh Lev1
  `run_037c9562735b4213854d5fd44f7e611e` matched three Blocks and three
  drawers. Front counted two supports, Parts and purchasing retained
  one on the Detection-linked path. Seven of 11 purchase lines matched;
  materials were 3,693.42 ILS versus 3,551.72 ILS. Verify attachment
  of the corroborated support pair on both Planner paths and material
  coverage of the seat. Production 9.21 verified both supports and all
  29 Parts dimensions. Its nine sheet lines include four LDSP positions.
  The 9.23 production repeat confirms the seat loses usable finish
  evidence before Parts. The current normalizer still maps the ribs to
  40 mm. Restoring the successful 9.16 finish cues in an offline replay
  reunites the seat with the ribs and right upright at 40 mm veneered MDF.
  The 9.24 candidate recovers corroborated finish and reuses compatible
  provisional sheet stock inside Parts. Offline Lev1 goes from nine to
  eight sheet positions. Lev2 and Adda Parts replays match their controls.
  Confirm the new finish cues on a fresh Lev1 model response, especially
  the visible backing and underlayer. The owner approved production
  deployment before this fresh verification. 9.24 is live at `ce2408c`.
  The 9.24 experiment binds visual finish to a surface, reads explicit
  stock before fitted sizes, and costs an eligible 40 mm veneered panel as
  two 20 mm cuts. Lev1 now has seven sheet positions in the saved replay.
  Fresh model surface evidence still needs verification, particularly
  for the frame backing and tabletop underlayer. Review the source overlay,
  Parts and purchase demand before accepting the production result. See the [9.24 experiment](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#estimation-924-finish-and-compatible-sheet-stock-candidate).
  Production Lev1 9.24 missed the finish on the seat and both uprights,
  assigned a slat-panel side cue to the cabinet base, and increased the
  sheet list from nine to 11. Keep this witness for the next repair. Bind
  finish to the owning surface and track rejected and missing evidence.
  P1, USER REPORT. Compatible sheet allowances can appear twice when
  procurement keys differ by demand role. Check family, finish, size,
  format, price and cut compatibility before shared nesting. Preserve
  separate ownership, usage and provenance. The saved LDSP 40 mm pair
  nests on one fallback sheet in the diagnostic. See the
  [production audit](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#first-production-lev1-regression).
  9.25 passes the archived failure and two fresh Understanding responses
  with six sheet positions and one allowance for supports. Lev2 and
  Adda saved Parts, block envelopes and Front counts match. Fresh Lev1
  Upload confirmed six sheet positions, 29 Parts and one support allowance.
  Purchase acceptance remains partial. Verify the ownership and finish
  of the central backing and flag a catalog sheet when a single cut does
  not fit it. The 2180 x 1530 mm backing exceeds the quoted 2440 x 1220 mm
  veneer sheet, and the CB Parts path estimates sheet counts by total
  area with a waste factor. Retain projected versus printed
  thickness trace and retain the 9.23 rollback reference. See the
  [9.25 release record](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#estimation-925-finish-evidence-and-compatible-sheet-purchasing).
  Preserve explicit drawing materials. Reuse finish and nominal thickness
  where the evidence links panels, prefer compatible stock already in the
  material plan, and map thick finished panels to face layers and, where
  needed, a core or spacers. Check the resulting purchase demand against
  the saved Lev1, Lev2 and Adda controls. The [material audit](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#lev1-sheet-material-audit)
  records why the smallest historical lists are not acceptance controls.
- Object Detail approve action: remove stale screen fragment flicker after clicking Approve.

## Historical Later ledger
- Large-PDF Detection routing: prevent Claude HTTP 413 before starting expensive work. Estimate the complete Messages payload size, including Base64 expansion, OCR context, prompt, and schema; never retry a non-retriable 413 through the fallback model. When the inline payload would approach the 32 MB Messages limit, upload the PDF once through the Anthropic Files API and pass its `file_id` instead of Base64. If the referenced document still exceeds the model context, split it into controlled page groups and reconcile one package-level object set. Persist OCR, upload, Detection, and failure timings for unsuccessful cycles.
- Audit and replace brittle layout code in Objects pricing rows and Upload dropzone when the current estimation/overhead flow is stable.
- Polish negative/error states with project button styles.
- Add XLS proposal export.
- Add missing-object second-pass detection flow.
- 3.7.1 Company Price Sources: retained historical agent/import work, with the
  source-first UI superseded by active task 3.10.1. Production candidate adds one-source upload or
  public-URL ingestion, optional department selection with automatic material-type classification, automatic supplier and
  document classification, unit-preserving normalization, private versioned
  offers, unresolved-row quarantine, source inspection, and private source
  storage. The owner applied the additive database migration before deployment;
  `233 passed` on the production candidate. Verify one photographed invoice and
  one static public supplier page on production. Existing `materials` and the
  current Estimation resolver remain unchanged until import evidence is accepted.
  First production URL test exposed output truncation on the 15k-character
  Rotenberg catalog page; the extraction budget was raised from 8,192 to 32,768
  tokens and explicit max-token failure handling was added. The same page then
  exposed a model arithmetic mismatch, so ready-row normalized prices are now
  calculated deterministically. The final no-write diagnostic completed in
  48.252 seconds with supplier `Rotenberg 1929`, document type `price_list`, and
  48 of 48 rows validated as ready. Production persistence still requires a
  user-visible retest after the hotfix deployment. A later production URL test
  failed before the agent: the page returned only 190 bytes and no readable HTML
  text. Script-only or protected pages now receive a specific instruction to
  upload a PDF, screenshot, or photo. A no-write automatic-category diagnostic
  on the Tsidky page inferred `Sheet Materials`, identified the supplier, and
  validated 39 of 42 rows as ready. Production still needs the exact failing URL
  to determine whether a safe dynamic-page importer is justified. Production
  user testing on checkpoint `4a5fd9a` confirmed that Sign Out no longer reveals
  an unstyled Auth screen and that two automatic-category URL imports completed
  in 22.9 and 9.5 seconds. Both persisted as `partial`, with zero ready prices:
  one returned 27 unresolved rows, the other 6 unresolved and 1 excluded row.
  Price ingestion therefore remains active work, not an accepted completion.
  The preceding session measured Upload to Profile at 3.65 seconds. Its Profile marker
  reached the DOM after 0.68 seconds and its server work was about 0.72 seconds;
  roughly 2.97 seconds were spent waiting for the late general `app-ready`
  component before the Cloudflare transition mask was removed. Checkpoint
  `a626462` reuses the verified styled-target event path for both Upload to
  Profile and Profile to Upload. It verifies screen-specific computed styles before
  revealing either target and leaves the general `app-ready` event unchanged for
  final server-run telemetry. Production trace
  `3ae650ed-7e9e-4b15-b333-3e4691e4c227` measured two Upload to Profile styled
  reveals at 704ms and two Profile to Upload styled reveals at 663ms and 895ms,
  each with one Python run. The user accepted the navigation speed. No further
  transition change is pending unless a new production regression is observed.


## Completed history

### Estimation V3.2 source-bindings repair, accepted21November2026

- COMPLETED, P1, USER REQUEST, Ada Display cabinet missing material costs,
  2026-11-20. Mechanism and version effects verified; exact historical onset
  trigger UNKNOWN. OWNER APPROVED V3.2 implementation and gated publication20Nov.
  Base V3.1/f051b8cc restored, diagnostics retained, Detection unchanged from
  that base. Prompt-only trials were insufficient: an identical previously8/8
  request misassigned C14 instead of C19 and lost the cabinet geometry. Final
  method independently transcribes original pixels inside EVERY native contour,
  retaining original claims and all other source evidence.89 Ada panels require
  one extra Haiku call; batches90 preserve all contours on larger views. No loop,
  OCR change, expected count or per-file IDs. Non-mirror transcriptions retained.
  Empty/wrong-owner frozen controls now both restore7/19/133 and no unpriced
  materials. A full fresh trial exposed an additional Locator singleton claim
  occupying a neighbouring cabinet plane despite correct labels. Final native
  admission requires an in-plane claim or positive source contact, preserving
  original proposals and allowing existing native growth to recover ownership.
  Three captured fresh reply sets replay7/19/133/no unpriced, with all10 prepared
  requests exactly equal to their captured requests. Final additional fully fresh
  run passed2/7/24 Vanity and7/19/133 Cabinet, no unpriced materials. Published
  main07ac05d2 after exact-SHA CI518 checks/seven suites150.863s, artifact verified,
  remote ruleset27499066 active/no bypass. Railway7953171072 success21:41:26UTC,
  actual CoreV3.2. CORRECTION21Nov: actual public wrapper JavaScript BUILD_VERSION
  and embedded Core both match the V3.2 stamped build. The old V9.7 HTML meta
  is stale in committed source, not proof of a deployed executable mismatch.
  Pages deployment succeeded. Authenticated Cloudflare dashboard confirms the
  failing separate Worker has no custom domains or zone routes; no config or
  routes changed. Owner manual Cloudflare login completed. V3.2 delivery verified,
  Owner21Nov reports first production Ada run appears successful. Amounts and
  persisted output not independently inspected, repeatability not yet accepted.
  Owner explicitly accepted the fix and requested a full checkpoint21Nov.
  Historical onset remains unexplained; its investigation is no longer a
  release blocker. Accepted runtime07ac05d2 and checkpoint details:
  notes/ESTIMATION_V3_2_SOURCE_BINDINGS_CHECKPOINT_2026_11_21.md. Earlier statuses below are history.
  COMPLETED diagnostic, P1, USER REQUEST21Nov: exactly6 fresh paid calls to
  second-stage direct-label review, six distinct provider response IDs and
  identical prepared input.6/6 pass: all89 contours reviewed, both mirrors at
  C16/C19, no unresolved contours.12 network-blocked local controls (empty and
  wrong initial direct_labels for each fresh second-stage answer) preserve all10
  prepared stage requests and restore Vanity2/7/24, Cabinet7/19/133, no unpriced
  requirements, identical base material totals2720.64/8586.68 ILS ex VAT. These
  are base materials before formula consumables/Labor/Overhead, not full SC.
  Actual token cost at verified official rates USD0.0070142 =0.70142 US cents
  for all6, no unknown-usage calls. No OCR/Detection/other paid stages, no DB or
  runtime changes. This validates the isolated stage, not six fully fresh
  Calculation runs or owner UI acceptance. Evidence, raw replies, scripts and
  final receipt: outputs/estimation-v3.2-label-stage-six-20261121/REPORT_RU.md.
  Current receipt outputs/estimation-v3.2-20261120/release.json. Native arrow
  contact preserves all122 former Ada hits and adds9 edge contacts. Normal UI
  gate restored and final exact-SHA CI passed. See release note above.
  New chronology: creation7Nov23:47 Israel in V7.4 experiment; main-history
  commit88f261dd12Nov12:45; earliest found saved real empty reply20Nov12:09;
 17Nov19:18 is earliest current-pattern report, raw not retained. Thirteen unique
  early V7.4/V8 replies contain labels, none empty. Actual Railway boundary logs
  show same deployment/replica and no intervening restart/config edits. Key
  rotation19Nov is later. Audit now includes189 compressed/uncompressed November
  sessions, no events in exact onset gap. Runtime unchanged. Details/proposal:
  outputs/ada-direct-label-history-20261120/REPORT_RU.md. Explicit V1.2.23 rollback
  was subsequently authorized20Nov for owner testing.
  Paid diagnostics authorized. Prompt strengthening is not an accepted repair.
  Owner now fixes PDF/crops/Detection as identical: stop input/archive
  comparisons, investigate algorithm changes only. Latest closure checks17
  routing/request/parsing/binding/assembly functions unchanged13Nov–current;
  remote main f051b8cc confirmed. No rejected-mirror filter active on Ada,
  opening-pair grounding retains input roles;21 raw replies show no mirror
  label moved into another output field. Historical onset still UNKNOWN.
  Owner authorized the provider support inquiry, then explicitly rejected
  mailbox access. Gmail connector returned USER_NOT_LOGGED_IN; no mailbox
  data read and no message sent. Do not request/retry Gmail access. Support
  draft onset-investigation/PROVIDER_TRACE_REQUEST_DRAFT.txt remains unsent;
  official Console route only if resumed. Owner clarified: asks the last actual
  correct full Ada calculation, NOT the last checkpoint. Answer is Labor
  V1.2.23/Estimation9.38,17Nov17:04 Israel, estimate suffix20261117150118:
  Vanity2883.88 + Corner9101.88 =11985.76 ILS ex VAT,14143.20 incl VAT.
  These are legacy Materials-owned SC, not current Materials+Labor+Overhead.
  V1.2.21 is only the earlier checkpoint, not the requested last good run;
  fresh control also failed, so it is not a verified rollback remedy.
  Current requested history is relative to V1.2.23 through live V3.1/f051b8cc;
  public version.json and remote main reconfirmed. UPDATE20Nov: owner explicitly
  confirmed full production rollback to V1.2.23/582343a1, then fresh Ada testing
  and gradual restoration of later releases. Rollback DEPLOYED/P1, owner
  acceptance pending: publication447b4892, Railway deployment7941308058 success;
  fresh production wrapper/Core both V1.2.23. OWNER TEST20Nov reproduced
  the deficit: latest saved Vanity2883.88, Display1543.36 ex VAT. Historical
  recheck confirms V1.2.23 really produced the17Nov good sums2883.88/9101.88
  (primary object rows, Parts hash cfbd6c58 and matching runtime trace/build;
  Railway7856929105 active before the calculation). The same version also
  produced a later failure; it is not an established stable recovery baseline.
  Owner now explicitly asks for a stable recovery version, including whether
  V1.2.22 qualifies. Stable baseline remains UNKNOWN: V1.2.22 was previously
  rolled back after a stuck Detection report; V1.2.21 fresh unchanged control
  also produced the material deficit. Do not label either stable or redeploy
  another candidate solely because its version precedes the first saved failure.
  Stable-base search20Nov: full historical map found V9.7/c7056886 with two
  consecutive complete Ada production calculations after Railway7763599278
  active13Nov11:05:46UTC, before V9.8 active11:59:20UTC. Both preserved2/7
  blocks,24/133 rows,7/19 block measurements, zero unpriced rows, equal cost
  line sums2409.87/8575.88. Three fresh unchanged-code repeats completed all
  nine original model stages and Material Engine each:1/3 complete. Corner
  block/dimension/part outcomes6/0/102,7/19/133,6/0/129. REJECT V9.7 as a
  stable recovery base. Marked-view request hashes are identical across all
  three repeats and prior V1.2.21/V1.2.23 controls; replies direct_labels=[] /
  C16+C19 /[]. No provider-root-cause inference.27 new authorized Anthropic
  calls, configured project costUSD0.761693; no OCR, production writes or deploy.
  Initial summary reporter failed after saving complete pipeline/material
  results, cost-dictionary aggregation corrected and all summaries recovered
  locally, no repeat API calls. Evidence saved in handoff workspace
  outputs/ada-stable-version-search-20261120/summary.json. Stable deployable
  current-stability version still UNKNOWN; do not select releases by lucky
  fresh repeats. OWNER CLARIFICATION: asks to choose a historically repeated
  successful baseline, not to replace that criterion with today's trials.
  Historical anchor CONFIRMED: Estimation V9.7/c7056886. Direct reread of both
  original estimates confirms identical net self costs2409.87/8575.88, totals
  2843.65/10119.54 incl VAT, stored13Nov13:11/13:14 Israel; separate uploads,
  Parts157 rows each and full cabinet geometry. Original object names differ
  but object IDs/Parts match. Evidence: historical-provenance.json in the same
  artifact folder. Recommend this exact commit as a historical rollback anchor;
  current 1/3 result is preserved and does not negate historical success.
  No V9.7 deployment performed; production remains V1.2.23.
  LATEST OWNER STEERING: find the MOST RECENT historical error-free run/base,
  do not keep selecting V9.7 solely for exact-commit repeat counts. A fresh
  filename-independent read of24 stored Parts events for the Ada document
  confirms latest full success17Nov17:04:57 on V1.2.23/582343a1, followed by
  the first same-release defect. The latest confirmed release BEFORE that
  affected release is V1.2.21/c84ece4c: Ada Parts finished17Nov14:51:38 Israel,
  current read of original object records confirms net2883.88/9101.88, VAT
  totals3402.98/10740.22,2/7 blocks,24/133 rows, cabinet19 dimensions. Exact
  Railway window14:42:41–15:24:01 Israel. No full Ada calculation exists in
  the V1.2.22 window. Historical pre-defect anchor is V1.2.21, separately from
  absolute latest successful run V1.2.23. Existing failed fresh V1.2.21 control
  remains recorded; do not claim present-day stability. No further deploy or
  model call. Evidence: outputs/ada-latest-historical-version-20261120/selection.json.
  OWNER APPROVAL20Nov: explicit full rollback to V1.2.21/c84ece4c.
  DEPLOYED, PENDING OWNER ACCEPTANCE/P1: publication1bc0098f, Railway
  deployment7948556392 success20Nov17:46:46UTC, protected exact-SHA CI passed.
  Local564 historical+18 publication checks passed;455 runtime files and
  runtime dependency pins match c84ece4c. Fresh public wrapper/Core both
  estimation-labor-v1.2.21-finished-mirrors-detection-v8.4.29, trace
  fa62661c-27db-4c22-94e8-4c9e3d8b9125. Isolated browser shows Sign in;
  owner auth/fresh Ada not tested. No paid calls or business-data writes.
  Evidence: handoff workspace outputs/rollback-v1.2.21-20261120/release.json. Block Assembly/expired-overlay changes from
  V1.2.23 are intentionally removed; Sheet Processing/CNC and original mirror
  costing remain. Provider Key2 and existing database totals stay intact.
  This supersedes the V9.7 proposal; no additional paid recognition is needed
  for publication. Owner fresh Ada acceptance follows matching live builds.
  OWNER RESULT/APPROVAL20Nov: latest V1.2.21 production run reportedly has the
  same deficit. Owner now explicitly requests full old Estimation V9.7/c7056886
  deployment for comparison, followed by incremental restoration. ACTIVE/P1,
  full runtime restoration and corresponding original regressions through the
  existing exact-SHA gate/publisher. Preserve Key2, DB/catalog/profile data and
  all later test definitions. No new paid calls needed. V9.7's fresh1/3 result
  stays recorded; deployment is a controlled historical comparison, not a fix.
  Owner also asks how identical failures can persist outside code. Identical
  marked-view requests yielded complete vs empty direct_labels on old source,
  confirming present output variation; historical onset/provider regression
  remains unproven. No V9.7 recognition change authorized by this deployment.
  CURRENT OWNER DIRECTION20Nov: no code/prompt/model/condition changes and no
  deployment. V9.7 publication STOPPED, local preparation only. Investigate our
  actions around last complete Ada17Nov17:05 and first defect19:18; owner does
  not accept provider-bug speculation as the lead. Audit actual Costerly chat
  tool actions as well as Git, deployment, config/data and restored-run path.
  Expanded audit of53 Costerly session files found zero recorded agent/tool
  events between17:05 and19:18; main commit582343a1 remained active. Historical
  user message19:20:54 explicitly reports internet disconnect/laptop closed,
  Login recovery then Last Estimate→Review→Continue unexpectedly recomputed.
  Initial and restored launches use the same job, including a fresh DB OCR read;
  source inspection rejects the simple missing-OCR-on-restore explanation.
  OWNER HYPOTHESIS20Nov: a saved defective calculation survives deployments.
  VERIFIED mechanism in deployed V1.2.21: Parts report reuse is scoped to
  company/run/estimate, checks input IDs and source hash, and has no build-version
  condition. Reopening the same saved estimate can therefore preserve its defect.
  REJECTED as the sole explanation of the latest fresh failure: run5dc281ad has
  nine new model events20Nov17:55:04–17:56:12UTC; saved Parts and Material Plan
  both point to its new estimate20261120175147, with24/130 matching part rows.
  The new plan itself contains the incomplete geometry and hardware-only costs.
  First17Nov defective estimate also has fresh model calls and a distinct saved
  report. Do not confuse report reuse with provider prompt caching (tokens0).
  NEW ESTIMATE isolation check requested by owner20Nov: inspected exact deployed
  V1.2.21 source. Header callback resets run/estimate/source/launch/detail state,
  clears workflow query parameters and advances upload-widget generation.
  Last Estimate retains only the prior File Review snapshot under its old run;
  newly processed uploads receive server UUID run IDs. Parts reuse is scoped
  to company/run/estimate, detail caches to estimate/object, material reads and
  overrides to estimate. Six existing targeted historical tests PASS (3.52s):
  reset, retained widgets, detail/prefetch reset, header callback, outer route,
  saved Parts ownership/content. These are local checks, not owner acceptance.
  Production verification: New Estimate -> upload Ada -> File Review Continue ->
  completed Objects. Compare previous/new run and estimate IDs, fresh per-stage
  usage, Parts report identity, Material Plan source and both visible object
  identities. Do not infer isolation from a spinner, delay or matching sums.
  OWNER RUN VERIFIED20Nov20:48 Israel: owner clarified the latest message meant
  inspect their new run, not launch another. No additional paid calls launched.
  Public version.json still V1.2.21. Fresh runb9c93bdc started20:42:01, new
  estimate20261120184303, two new revision1 inputs linked to new OCR event.
  Nine fresh Parts model calls20:43:24–20:44:37, all succeeded/cache-read0.
  Parts, Material Plan source, both saved object records and all material
  lines belong to the new run/estimate, with no norm/purchase overrides.
  Vanity now2883.88ex,24 parts/7 dimensions/no unpriced; Display1543.36ex,
 130 parts/6 blocks/0 dimensions/7 unpriced. Thus fresh generation reproduces
  the cabinet defect; same-saved-report reuse does not explain this run.
  Live browser rendering was unavailable (no attached Chrome/native service),
  so this verifies server records, not the owner's visible DOM. Read-only
  evidence /private/tmp/costerly-ada-owner-new-estimate-20261120T184303/summary.json.
  Evidence in /private/tmp/costerly-ada-hypotheses-20261120/. No new paid calls.






  Owner stopped current-run checking and requested historical version proof.
  No repair, new deploy or paid call authorized by that verification request.
  Evidence: outputs/ada-v1223-owner-latest-20261120/historical-good-confirmation.json.
  Local568+18 checks and exact-SHA
  GitHub gate passed, no-bypass ruleset verified by publisher. No new paid calls
  or database writes. Evidence: outputs/rollback-v1.2.23-20261120/release.json. Preserve the
  later contract/tests and no-bypass publication rule, validate the exact legacy
  runtime with its original regression tests. No recognition fix claimed.
  Database records and Anthropic Key2 remain intact; fresh test is required.
  Do not infer provider regression or treat omission permissibility
  as the answer to why the behavior changed after the successful series.
  Month audit20Oct–20Nov:50 saved Detection successes,3 failed calls,
  25 Estimation attempts/22 uploads,22 hash-verified Parts reports.
  Earlier16 successful Parts really had19 measurements; each has its own
  fresh marked request. Preserve those verified successes.
  Strong boundary: SAME run0208ed33,17Nov17:04 success vs19:18 failure,
  identical PDF/Detection/immutable inputs/native geometry. Actual Railway
  V1.2.23/582343a1 covered BOTH. V1.2.24 later selected prior saved success;
  V3.1/Overhead did not exist yet. Two fresh20Nov uploads repeat the failure.
  Early model reply can omit direct labels; empty direct_labels accepted,
  planner loses centre block; corner_casework rejects whole cabinet,
 19 measurements→0,7 unpriced requirements. Independent review cannot
  recreate the earlier missing block.54 binding/100 Assembly checks preserve
  correct readings/reports. Current exact historical failed raw is unavailable.
  Full source comparison, isolated Git exports: V9.17/2a4a548d,
  V9.33/adaa7de9, V1.2.21/c84ece4c, V1.2.23/582343a1.
  Eight full Parts/Materials raw-reply replays: EVERY version gives7 blocks,
 19 measurements,133 parts with complete reading,6/0/130 with incomplete.
  NEW concrete change: V9.37/ffdbd9fb,14Nov22:23 commit,22:24:53 Railway
  success (GitHub environment costerly/staging). pending_sheet now retains
  known sheet material with unit/quantity null instead of per-piece fallback.
  One FIXED bad Parts before/after exact commit: base27256→1456 ILS,
  missing prices1→7, geometry0 in both. Prior amount is a controlled replay
  with today's catalog, NOT an actual historical healthy cost. The old
  algorithm priced six geometry-less groups at200 ILS/piece. Fixed GOOD
  Parts stays6722.09/0 unpriced on both sides. This code change explains
  visible blanks when geometry is missing, not why a fresh reading changed.
  Parent/commit finished-glass V1.2.19 control both1456/7 unpriced, excluded
  as the source of that price transition.
  NEW fully fresh ORIGINAL-instruction version comparison,18 paid calls:
  same17Nov successful immutable input/PDF/Detection/current frozen catalog.
  V1.2.21 now FAILS:6/0/130,7 unpriced,base1456 (1543.36 with policies).
  V1.2.23 now PASSES benchmark:7/19/133,0 unpriced,base8586.68 (9101.88).
  All9 stages fresh each; no prompt modification. Compiled contexts equal,
 8/9 exact wire requests equal; only downstream Native Locator differs.
  Direct-label-only reciprocal crossover,4 offline controls: old6→7 blocks,
  new7→6, every other raw field/reply retained within each recording.
  Detection owning code (entire agents dir, rfq_processing, originals,
  Detection context compiler) unchanged13Nov–17Nov; same source event and
  input_payload at the actual boundary. Later19Nov changes cannot cause it.
  Historical PDF overlay jobs do not overlap the failing early read. Scope
  and hashes of source/export/wire comparisons retained in evidence.
  Earlier generic completeness instruction8/8 plus one full fresh focused
  Parts matched all15 material rows and9101.88; diagnostic evidence only,
  not approval or proof of a reliable production repair. Inventory retains
  reviewed_with_open_findings/source_inventory_verified=false.
  Total50 paid calls,1.052676 USD at configured project rates, not invoice.
  The initial local JSON set/string pricing artifact was invalid, corrected
  with identical59 family codes; its results remain excluded.
  Exact first historical failed raw/HTTP bytes and direct Railway config/
  process history are unavailable; do not invent provider drift or a culprit
  commit for the onset of incomplete semantic replies. No new runtime edits,
  production writes, rollback or publish. V3.1 full acceptance still blocked.
  Evidence: workspace outputs/ada-materials-v3.1-diagnosis-20261120/
  onset-investigation/VERSION_COMPARISON_RU.md, full-version-matrix.json,
  fixed-report-pricing/, fresh-unmodified/, direct-label-crossovers/,
  nov14-target-deployments.json, month-audit/REPORT_RU.md, paid-call-ledger.json.
  PRODUCTION CAUSAL COMPARISON VERIFIED20Nov, two successes/one failure:
  dbf4fba3(21:15),337dc8f2(21:31),985db97e(21:38 Israel) all have the SAME
  marked-view-001 canonical body fingerprint41e249a340928974e6798772ca1e36658ca645122e01c0f59d35e2058e60899c.
  Actual Haiku5.5 replies contain C16/C19,C16/C19,[] respectively BEFORE JSON
  parsing/binding. All end_turn,6131 input tokens,612/621/535 output tokens,
  thinking0/cache0/service standard. Cabinet outcomes7/19/133 and9101.88ex,
 7/19/133 and9101.88ex,6/0/129 and1543.36ex; Vanity2883.88 in all three.
  This verifies present response variation on the SAME actual production body,
  not just local reconstructed parity. Upstream island-map fingerprints differ
  (normal run-specific context); downstream native-locator changes after blocks.
  Seven offline Front/Assembly controls on the actual captured replies confirm:
  add ONLY direct_labels to failed reply ->6 to7 blocks; remove ONLY that field's
  bindings from successful reply ->7 to6. Swapping only eight alternate stroke
  readings keeps the original block count, so strokes do not cause this loss.
  Exact own-code amplifier: tools/estimation_casework_geometry.py:165
  corner_casework requires exactly one mirror_upright role; missing central
  block makes it return{} before resolving any cabinet envelope. This is a role
  requirement, not a literal total-block-count==7 guard. Then missing geometry
  leaves7 sheet/finished-glass requirements unpriced under the known policy.
  Code/production unchanged, paid calls0. This confirms the current failure's
  trigger and cascade, not why the historical success frequency changed17Nov.
  Preserve historical-onset investigation as OPEN; do not call a provider bug
  or a new code regression proven. Next repair/design discussion requires owner
  approval; do not auto-retry/rewrite prompts/drop evidence as an implicit fix.
  Evidence outputs/ada-production-two-good-one-bad-20261120/{comparison.json,
  controls/summary.json}; full production replies and offline controls retained.
  DIAGNOSTIC DEPLOYED20Nov: exact SHA7d631d354506df02b9fffe5830ab3fc463d79f58
  passed570+24 local checks and GitHub UI release gate44799513069. Publisher
  verified active ruleset27499066/no bypass and promoted the exact SHA. Live
  wrapper and Core both estimation-labor-v1.2.21-b20261120190513-parts-trace-
  detection-v8.4.29; Core health200. Railway/GitHub deployment7950312126.
  Production log persistence VERIFIED by owner fresh successful Ada20Nov21:15–
 21:18 Israel, rundbf4fba3/estimate20261120191552. All9 actual responses and
  request fingerprints persisted, no diagnostic errors. Raw Haiku5.5 marked
  response contains C16/C19 mirror labels,612 output tokens/end_turn/cache0.
  Cabinet7 blocks/19 dimensions/133 parts/no unpriced; saved9101.88ex. Vanity
 2/7/24/no unpriced,2883.88ex. This verifies this calculation and telemetry,
  not a root-cause repair or repeatability. No additional paid calls by agent.
  IMPORTANT new actual production success fingerprint41e249a340928974e6798772ca1e36658ca645122e01c0f59d35e2058e60899c
  differs from local reconstructed marked control1605de98. Do not infer that
  request changed between production success/failure: preceding production
  failure has no captured body fingerprint/raw reply. All historical/last
  failed/new successful Parts have identical geometry-audit b85c313c; four
  source-inventory request fingerprints match local controls, front-related
  request fingerprints differ. Content/encoding difference not localized.
  Preserve this actual successful production trace as the comparison baseline
  for the next captured failure; do not substitute local reconstruction for it.
  Evidence /private/tmp/costerly-ada-diag-owner-success-20261120/summary.json.
  Full provider response and request_fingerprint now retained in private Parts
  request usage events; compare marked fingerprint1605de98... with saved control.
  Validated full-source helper backup5,212,374 bytes, compression9, exclusions and
 5MiB limit unchanged. Prior oversized archive failure and unintended candidate
  branch commit recorded in handoff; final published commit follows valid backup.
  Evidence outputs/parts-diagnostic-v1.2.21-20261120/release.json. The old V9.7
  checkout remains stopped/dirty/preserved. Current attached diagnostic checkout
  is the source for the next capture investigation. This is not a checkpoint.
  DIAGNOSTIC RELEASE APPROVED20Nov: owner explicitly approved only diagnostic
  logging on current V1.2.21. Runtime algorithms, prompts, conditions and pricing
  stay fixed. New isolated worktree codex/parts-diagnostic-v1.2.21 preserves the
  stopped dirty V9.7 checkout. Existing private usage event records canonical
  request SHA256, provider request ID and full provider response before parsing
  and binding. Logging failure cannot change the original calculation outcome.
  No extra model call or database schema change. Exact legacy gate pins the
  complete diagnostic runtime file hash, checks every other historical file and
  dependency pin, and executes historical assertions against the candidate file.
  Publication still requires exact-SHA GitHub UI release gate and publisher.
  Local gate PASS:570 historical candidate-runtime regressions +24 publication
  and strict diagnostic-policy checks. Exact-SHA GitHub CI pending; production
  remains publication1bc0098f until promotion and Core/wrapper verification. No recognition fix
  claimed. Offline controls: four sequential Parts pipelines confirmed no sticky
  degradation; two actual historical input revisions reconstructed7/19/133 with
  fixed full replies. Context differs only by input UUIDs; only island-map's
  reconstructed request changes, marked reader and the other seven stay equal.
  This corrects any blanket statement that all historical requests were equal;
  no original17Nov HTTP capture exists. Proposal's five offline controls preserve
  original requests/outcomes for complete, omitted, malformed, truncated and
  trace-error cases. Evidence /private/tmp/costerly-ada-hypotheses-20261120/.
