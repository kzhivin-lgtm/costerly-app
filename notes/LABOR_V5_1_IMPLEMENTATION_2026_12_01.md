# Labor V5.1, frozen Summary and metadata suggestions

Status: technical delivery completed; Summary owner-accepted. Partner/Project and Approving owner checks remain unknown. Checkpoint preservation requested. Authorized
by the owner on 1 December 2026, “Хорошо, делаем 5-1”. Baseline: accepted V4.11
runtime `d1c82ec0`, records checkpoint `1f5e3704`. Existing work references:
Summary 3.16.5, Approving display 3.17.4.6, autocomplete 3.17.4.8. The latter is
the next distinct objective after assigned 3.17.4.7, checked against project
records and GitHub issue search before assignment. Product release V5.1 and
proposal Vn remain separate counters. TODO.md owns outstanding work.

## Agreed scenarios before acceptance

| Trigger | Expected result | Verification |
| --- | --- | --- |
| Generate accepted prices | Both documents use one immutable version/calculation | Backend publication order and browser actual PDF/XLSX downloads |
| Download again | Same version and stored bytes, no calculation/provider call | Browser repeated download and frozen publication retry controls |
| Change materials/work/commercial inputs | Both links revoked, next confirmed generation uses next Vn | Existing change/confirm/version controls, now covering both links |
| XLSX upload, PDF upload or reference failure | No successful ready reference, retry keeps first version | Parameterized failure/retry controls |
| Open older issued PDF | Previous filename/availability and frozen content preserved | Legacy filename/read tests and history browser controls |
| Open Summary | Accepted revision-5 layout, logo, C2/D2/E2, numeric date, fixed heights | OpenPyXL assertions and independent LibreOffice rendering |
| Type T, TV, TVD, Т or a wrong-layout prefix | Existing Tverskaya/Тверская suggestions; two errors exclude | Pure matcher and live File Review browser scenarios |
| Focus any Project/Partner/Client value | Value clears locally; empty blur/Escape restores it without an empty write | Browser cancellation/no-write controls |
| Select an existing canonical project | Valid company/parent scoped ID, no fuzzy auto-merge | Matching/selection tests and native input commit path |
| Approve object | Display “Approving: Booth Seat”, persisted name unchanged | Existing calculation browser scenario |

## Data and issuance decisions

Use the established `finalize_project_estimate` snapshot and private
`project-proposals` bucket. No parallel version store, pricing engine or new
database columns. The additive storage migration permits XLSX alongside PDF,
preserving private visibility, 10 MiB limit and existing MIME types.

The exact accepted workbook is the template. Export fills it from frozen
material purchases, object saved material projection and saved Labor metrics.
Purchases are counted once at project level, commercial copies do not multiply
them again. Compatible auxiliary rows may aggregate, different suppliers,
specifications or units stay separate. Parent Labor stages cover their children
once; saved pay/taxes/total already include employer load. Delivery/installation
currently have commercial percentage prices, no saved labor hours/payroll, so
they are not invented as manufacturing Labor. M+L excludes Overhead/Management.
Unknown cost remains `n.a.`, never zero. Currency must be ILS. Reconciliation
compares saved totals within 0.02 ₪ for existing per-line allocation rounding.

Render/upload XLSX before the PDF ready reference is committed. A failed pair
retains the immutable version for retry. Both paired uploads use no-upsert, a duplicate
retains the first stored bytes; all other storage failures propagate. New links
are `<Name>_V<n>.pdf` and `<Name>_V<n>_Summary.xlsx`; old issued PDFs retain legacy
names. Signing existing links selects small snapshot projections, never the
complete calculation. History retains batched signing.

## Input interaction and latency contract

Reuse native `st.text_input` and the established File Review metadata callback.
One delegated client controller is installed on root render, outside the live
timing fragment. Trigger: focus, input, keyboard or explicit option selection.
Scope: File Review Project, Partner, Client metadata only. Frequency: local
filtering per input event, no per-letter requests, observer, timer, polling loop
or rerun. Company-scoped names/IDs load once per company/run and cache in the
session; failed catalog reads leave manual entry actionable. Focus cancellation
restores the original text before blur. Saving a changed value uses the existing
callback once and keeps its accepted late-ACK/navigation behavior. Controller
reinstallation removes old listeners, pagehide cleans up, scroll/resize closes
the popup. Multiple other interactions do not wait for matching or extra reads.

Suggestions normalize case/spacing, transliterate Cyrillic, recognize visual
characters and wrong keyboard layout. First 1-2 characters require a prefix;
from 3 characters one insertion/deletion/substitution is allowed. Results rank
canonical prefix first, then corrected forms, eight options maximum. Parent and
company scope constrain the catalog before matching. A selected canonical name
resolves a unique existing scoped ID after the accepted metadata write; final
approval checks stale selection against company/project/Partner again. Ambiguous
matches never merge automatically. Manual text remains available.

The owner’s examples specify transliteration and typo tolerance, not arbitrary
meaning equivalence. Semantic synonyms/translation remain an open follow-up in
TODO.md; no claim of ML semantic quality is made.

## Evidence and remaining boundaries

Initial focused checks: 76 passed. Full first unit pass: 1539 passed, 5 failed;
confirmation context and purchase-row interface were corrected, 123 relevant
checks then passed. Initial browser runner lacked packaged Chromium; rerun uses
installed Chrome through the existing COSTERLY_CHROME option. Full local and
clean remote exact-SHA gate still required. Browser fixtures, deployment checks
and fresh owner use are separate evidence. Existing unrelated LEGACY journal
edits are excluded from this release.


Final candidate evidence before publication: full Python contract 1546 passed
in 35.34s (runner 36.443s), then 9 focused history/catalog checks passed including
two added cases. The previous navigation group passed all 3 suites in216.793s;
the full local run also passed the extended explicit-name-selection Navigation
in152.392s and continues through all 11 suites. A read-only production issued
control exported15 materials and4 Labor stages, totals5874.14/2499.25 ₪, without
creating a version or modifying a calculation. Independent LibreOffice rendering
of the separate Booth Seat saved control preserved the approved compact layout.
Both documents use first-write retention, including retry after reference failure.
The storage MIME receipt is retained with the release evidence. Deployment and
owner acceptance are still pending; this is not a new accepted checkpoint.


## Published verification

Runtime `cfb76cd2de99e1dea1c32db40691b5d94abb829e`, build `labor-v5.1-b20261201121941-summary-project-suggestions`. Local full gate11 suites
passed752.290s, final Python1548 passed32.71s; final compact history6 checks passed.
Clean exact-SHA remote1548/11 passed231.342s execution, workflow46646421278,
gate142641488036, official artifact15487843935. Digest/CRC/four clean shards
independently recomputed. Remote main rule27499066 active, strict/trusted app15368,
no bypass. Normal protected publisher; actual Core/meta/executed wrapper/version
parity and blocked-no-Core/reload/handoff passed `2026-12-01T12:36:10.590Z`.
Real read-only issued control exported15 material rows and4 Labor stages,
totals5874.14/2499.25 ₪. Real private XLSX upload/download/duplicate retention and
cleanup passed, no project version created. MIME addition preserved private bucket
and10 MiB limit. Catalog warm read351ms on actual shared HTTP/1.1 client; this is
a read diagnostic, not end-to-end owner latency acceptance.

Public hosting initially still served V4.11, then the same normal rollout
converged. A bare urllib public request was rejected403 by the public edge;
the real Chrome probe returned200 and passed all four build identities and
tab scenarios. No second deployment or relaxation was used. The superseded
f94b2ff4 gate was cancelled when the compact-label candidate replaced it.

The separate Workers Builds check142642957198 was still in_progress after
actual Pages/Core delivery; no success/failure is inferred for it. Required
UI gate, Railway status and Cloudflare Pages passed. Its pending state does
not establish a failure of the verified public runtime.

Evidence root:
`/Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.1/`.
Official artifact digest:
`75673db79a08c12be2af5cd07319d2090c6e74bc66be919722fd2373716d8b35`.

Owner fresh end-to-end acceptance and arbitrary semantic translation remain
open in TODO.md. No new backup/checkpoint, production estimate or proposal
version was created for verification. Record changes preserve the independently
added strategy backlog and pre-existing LEGACY journal changes outside this commit.


## Owner checkpoint decision,1December2026

The owner accepted Summary (“summary окей”), explicitly said suggestions and
Approving were not checked yet, and requested a checkpoint. Expecting no errors
is not evidence of acceptance. The only requested Summary refinement is assigned
to the next deployment: MATERIAL/B9, used-in-object/C5, unit/QTY/material money
D:G2.3, fixed10pt in position rows without dynamic shrink. Widths are interpreted
as cm in the existing LibreOffice layout, not raw Excel character units. The
current runtime/template are preserved. Future acceptance and the exact pending
change live in TODO.md. Checkpoint records:
[LABOR_V5_1_PRODUCTION_CHECKPOINT_2026_12_01.md](LABOR_V5_1_PRODUCTION_CHECKPOINT_2026_12_01.md).
