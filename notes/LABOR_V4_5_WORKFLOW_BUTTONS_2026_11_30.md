# Labor V4.5: workflow action roles and nested row alignment

Owner requested and authorized implementation/publication30November2026 after
reviewing V4.4 production screenshots11:37 and11:41. Existing work3.17.4.6,
same ongoing Labor/MVP stream, no new block. GitHub main version was read as
V4.4. Baseline runtime78fe2fbef8cc349f2de637e474ab4dcf81a5e565, records47c39892.
V4.4 design was liked, but owner reported badge/list/button inconsistencies.
This is partial visual acceptance, not full production-flow acceptance.

## Approved before / after

1. Materials: the parent triangle axis now locates the left edge of C/I/A badges,
   rather than the material name. Names follow17px badge+6px gap. Reserve that
   column for unmarked/formula rows too. Front panels remains on the parent axis;
   existing category membership, numeric columns, editors and source meanings stay.
2. Secondary Labor details (coating, hardware, additional work, trial installation,
   packing) retain their real list semantics/row keys but lose bullet dots. Reuse
   normal table-cell type/42px rows/borders and align text with the nearest parent
   triangle axis. No fabricated disclosure or C/I/A badges. Keep reference-list
   receipt reconciliation and retained DOM nodes.
3. Object header amounts18px/400, Total26px/700, desktop40px gaps, previous
   caption/right/baseline axes. Source preview, name/QTY, padding and action placement
   remain. Narrow views retain usable reflow, with12px amount gaps to fit six-digit
   values at the requested larger sizes. Owner targets desktop, no mobile redesign.
4. Profile: internal button families stay IBM Plex Mono with their previous role
   sizes/weights. The shared top navigation returns to its ordinary shared rendered-text
   contract across all pages. V4.4's broad family rule unintentionally included it;
   exclude navigation at the owning Profile selector instead of changing global nav.
5. File Review, Project and Object main action bars share one CSS role rule:
   IBM Plex Mono16px; primary CONTINUE TO PROJECT/GENERATE PROPOSAL/APPROVE use
   bold700/uppercase/lilac. Secondary Back to Upload, Back to File Review,
   Back to Project, Save Changes and Set Prices use400/normal case. Save Changes
   has capital C on initial render and subsequent client reconciliation.
   Existing Saved/APPROVED soft-green confirmations, generated Download Proposal,
   disabled, calculating/saving/approving, error/retry and locks retain their states.

These owner-approved changes explicitly supersede only V4.4's name-at-axis,
16/24px amount sizes, all-Profile-buttons-including-nav font expectation, and
previous secondary action weight/case/Save label. Previous functional and
interaction requirements remain protected.

## Verification matrix and release boundary

- Existing Navigation: actual native button label styles and HTML links on all
  three bars, primary/secondary roles; common top navigation matches the initial ordinary header.
- Existing Calculation: badge starts at parent axis, name follows17+6px; widest
  real/source selector preserved;18/26px six-digit/long-name geometry and40px
  desktop gaps. Packing/coating reference rows match material body typography,
 42px/border, correct parent indent and no marker. Existing row receipt/node
  retention, writes, financial/quantity/material/focus/keyboard/error flows stay.
- Existing Profile suites: internal text buttons Mono, shared nav Sans, original
  role sizes and all save/retry/recovery scenarios.
- Full tools/run_ui_contract.py local and exact-SHA trusted GitHub gate remain
  mandatory; normal promote_ui_release publisher, actual public Core/wrapper
  delivery and separate owner production acceptance. No new model calls,
  callback, timer, observer, background work, data schema or pricing rules.

Do not touch the owner's71 journal lines or node_modules symlink. Preserve
fully accepted V3.11 and partial V3.12/V4.3 checkpoints. Glass/mirror/LKM pricing,
filename/logout checks and legacy Workers integration remain deferred.

## Diagnostic verification

First full local attempt:1489 Python passed25.172s. The added Navigation family
assertion failed8.156s because it assumed the parent button's Space Grotesk was
also the native paragraph's actual family. The ordinary label is Source Sans;
Profile's broad V4.4 label override was the defect. Revised the new assertion to
compare actual visible label family/size/weight/case with the initial unchanged
ordinary header on every screen, and explicitly reject Mono in shared nav.
No old check removed and no product-style compensation added for this test error.

Second full local attempt:1489 Python passed23.345s; Navigation failed the new
actual-label Mono check11.933s. A focused12.094s browser diagnostic confirmed a
native Markdown DIV between button and paragraph declares Source Sans/400/14px,
so p:inherit inherits that DIV rather than the Mono button. Replaced the shared
inheritance assumption with explicit label family/size and inherited custom role
variables for weight/case. No global navigation change. Reference rows reuse the
existing table-cell font inheritance instead of a separate font declaration.

Third full attempt:1489 Python passed23.192s. Navigation reached Object and
confirmed Mono16px/700/uppercase APPROVE, but the added exact color test sampled
rgb126/71/196 during the existing140ms hover transition rather than either
endpoint. The test now waits for actual existing button animations to settle,
without disabling animations or changing runtime behavior. No arbitrary sleep.
Reference-list spacing is scoped directly to its owning work-body to override
framework list defaults; shared table-cell typography remains reused.

Fourth full attempt:1489 Python passed23.487s. Navigation passed the new action
roles/header equality checks through current/old/narrow/restored contexts and
all existing transitions, then the added nav helper incorrectly required a
header after the deliberate Sign out -> login transition (90.301s). Login
intentionally has no header. Scoped only that new helper to non-login screens;
all earlier auth/logout/transition assertions remain. Runtime was unchanged.

Fifth full attempt:1489 Python passed23.366s, Navigation passed135.275s.
Calculation reached the new coating-row comparison71.860s and measured list
text16px versus13px for material cells. Extended the existing table-cell rule
with a more-specific reference-row selector, so framework li defaults cannot
override the same shared size/line-height/border/min-height declaration. No
separate type scale and no new test criterion. Follow-up is targeted Calculation
before the next mandatory complete gate.

Targeted Calculation passed completely149.650s (150.943s harness), including
coating/packing row equality and source-list node retention after receipts,
header18/26px six-digit cases on desktop/narrow,40px desktop gaps, badge origins
and all pre-existing financial/edit/save/approve scenarios. Final candidate build
`labor-v4.5-b20261130100717-workflow-button-roles-nested-rows-detection-v8.4.29`
is coherent in Core/wrapper. Run the complete final gate before committing.

## Candidate preparation while full local verification completes

Final-build local unit23.172s, Navigation134.091s and Calculation151.019s passed.
The unchanged full gate is still running its remaining suites. Prepare a normal
reversible candidate push so the independent clean exact-SHA remote gate overlaps
remaining local verification. Publication is prohibited until both full gates
finish successfully and artifact/enforcement checks pass. No check is skipped
or reduced, and no checkpoint is established by candidate creation.

Pre-commit source packaging reuses the established V3.12/V4.3 lossless per-file
compression through the unchanged create_backup helper, exclusions and5MiB guard.
Generated .pytest_cache was preserved with local gate evidence before packaging;
no source or owner record removed. Verify ZIP CRC and all staged bytes.

## First remote candidate blocked, authentication render diagnostic

Candidatec426ad1788383daed157ce4e1b0b6b80fcd417b0 was NOT published. Its complete
local gate passed647.491s. Remote run46398265392/job141777746022 passed unit,
Navigation, Calculation, Objects, both Profile suites, screen recovery and version
refresh, then failed Auth resume499.986s at member_logout.mjs:26: old authenticated
DOM marker count1 after the sign-in form and browser-session clearing were seen.
There was no server traceback. No UI role/typography criterion failed remotely.

Official failed artifact15368903202,1891023bytes, SHA256
`6515b0a56bc94686bf7fe2d4283002faf9dc19a7aa1ae379bf67ca222d5a0da8`,
digest/CRC checked and retained with full job/server logs. Production stayedV4.4.

A separate local diagnostic used the unchanged auth fixture and original logout
assertions with CPU4x, four synthetic browser contexts and read-only DOM traces.
All original access checks passed; two idle sessions finished logout397ms. It
captured the visible login form alongside a stale old authenticated marker,
removed39ms later. Owner/other session remained; old/forged token and re-login
checks still rejected company access. No real users, provider IO or production
mutation. Diagnostic files are under member-logout-diagnostic in the evidence root.

The verification fix waits for detachment of the old marker as the completed
render endpoint, retaining every original zero-marker/token/cookie/owner/other/
stale-token/re-login assertion. All removal waits share one15s deadline and a
final elapsed-time assertion, rather than extending timeouts per condition.
Auth runtime, membership policy and its fixture are unchanged. This is not a
restart of the owner's deferred manual employee-removal acceptance. Next candidate
retains the same V4.5 runtime build because only verification/records changed.

Corrected Auth suite passed19.709s (21.012s harness). The separate CPU4x run
with the same original access invariants passed432ms, retaining a45ms intermediate
stale-node trace. Auth implementation/app/fixture byte comparison againstV4.4
shows no changes. Next complete local and exact-SHA remote gates run concurrently
on the revised verification candidate; publication still awaits both successes.

## Published exact-SHA release

Published30November2026 via the normal promote_ui_release publisher, runtime
`de9b03b7aae35a525fd3dfe261711841d1fc5533`, build `labor-v4.5-b20261130100717-workflow-button-roles-nested-rows-detection-v8.4.29`.
Main was read independently after publication and matched the exact runtime.

- Complete local final gate1489 Python/all11 browser suites passed699.413s.
  It began as a development dirty-tree gate before candidate creation; the
  independent verification confirms all19 candidate files remained byte-identical
  throughout. Candidate and remaining local/remote work overlapped; publication
  happened only after both complete gates passed, no selection reduced.
- Clean exact-SHA [UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/46402095609/job/141790894315):run46402095609/job141790894315,
  1489 Python/all11 browser suites passed599.975s, official report clean.
- Official artifact15369958294,2019449bytes, SHA256
  `267cea98ca04690e60a75270a4f1da38b5ac677bc02105f0a139f5cd7afee527`. Official digest, ZIP CRC, clean exact SHA, every stage
  exit0, all11 suites and retained File Review/Materials receipts validated.
- Source backup5230038bytes under unchanged5MiB guard, ZIP CRC and
  all19 candidate files match. SHA256`4470e3f031841f232b1999a68a5d7594b506272fd5b26b5f8becb074983f2c9d`. Owner journal71 lines
  and node_modules preserved outside commit. Generated pytest cache preserved
  intact with test evidence, no source removed. This is not a full checkpoint.
- Ruleset27499066 active/strict, GitHub Actions App15368, no bypass, main
  deletion/non-fast-forward protection. Real remote state checked independently
  before and after publication, not inferred from repository configuration.
- Core deployment8163637036, provider label costerly / staging,
  success2026-11-30T10:52:38Z. Actual public CUA load
  separately showed exactly V4.5 in Core DOM/wrapper meta, iframe is-ready,
  visible Sign in. Anonymous delivery, not authenticated owner acceptance.
  Public version.json/Core health evidence is in public-delivery.json.
- Отдельный legacy Workers check141798854321 имеет статус completed/failure; прежняя отложенная интеграция не объявлена исправленной.

Evidence root:
`/Users/qb/.codex/visualizations/2026/11/29/01a226a6-3c6e-78c1-9017-007d7ecf2f10/labor-v4.5-verification/`.
Retains failed/targeted attempts, final local-auth-final gate and independent
local-auth-final-verification.json, official-ui-contract and its independent
validation, candidate-auth-backup, post-publish remote and public-delivery JSON.
The separate legacy Workers output provides only build7aaccb95-6b4e-4e98-ac01-519be24982d8,
annotations0, no failure cause. It is recorded, not diagnosed or repaired here.

Implementation/publication technically complete. Fresh authenticated acceptance
of the three action bars, Object details and Profile remains open in the same
TODO entries. No new fully accepted checkpoint. Preserve V3.11, partial
V3.12/V4.3 checkpoints and all unrelated deferrals. No new workstream started.
