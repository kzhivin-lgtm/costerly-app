# Labor V5.2: solid wood, coating, cubic purchasing and Summary

Work 3.17.4.9, Summary continuation 3.16.5. Owner explicitly authorized implementation and deployment on 1 December 2026. Prior production checkpoint: V5.1, runtime cfb76cd2de99e1dea1c32db40691b5d94abb829e. This release does not establish a new accepted checkpoint.

## Approved behavior

Only evidenced solid wood activates manufacturing. Dry purchased boards, no kiln/log processing. Source finished geometry is preserved; raw purchasing uses stock allowances. Reference 2000×1000×40 from 50 mm boards: 11 blanks 2200×110×50, 0.1331 m³. Quantity two: 0.2662 m³. Manufacturing excludes all coating preparation. One/two compatible tops: 260.74375/481.4875 person-minutes (4.35/8.02 h). Shared machine setups once, clamping/glue-up per panel. One time allowance 1.25, no second efficiency discount. Timings remain provisional estimating norms, not measured industrial performance. Physical configuration quantities are separate from commercial copies.

Ready purchased panels skip rough machining, glue and calibration; finished purchased components skip manufacture/coating; a narrow board has no glue-up. Explicit complex contours/cutouts, missing geometry and unavailable machining are partial, with the existing manual-hours override. Existing Front panels replacement must remove the former solid manufacturing.

Wood lacquer 40 min/m² and oil 35 reuse the existing complete recipes, two finished faces plus edges. Normal filling/sanding/dust/primer/intercoat (lacquer) or oil/wiping/cleanup are shown as INCLUDED steps, never a second full-cycle charge. Oil does not inherit lacquer primer/intercoat steps. Major repairs/cracks/epoxy are unknown/manual. Existing gloss/patina modifiers remain bounded; combined effects remain unapproved/unknown. Existing MDF/veneer/plywood recipes, wages, payroll, coating materials and consumables remain unchanged. The 1.25 manufacturing allowance does not change coating.

Purchasing extends the existing volume_direct engine and company/reference price route. No raw-stock price is fabricated from a retail glued panel. Company cubic offers preserve VAT and explicit raw thickness; piece offers merely normalized to m³ remain discrete. Missing valid raw stock quote remains unresolved. The live Israel Reference contains 168 cubic positions; its species-only key requires rough-sawn/grade filtering. Generic oak reference uses European oak, walnut American walnut, maple hard maple, select grade by default, explicitly audited. Explicit species/grade retain priority. These are existing modeled prices, not supplier quotes. Read-only reference replay selected European Oak rough-sawn select at 7020 ILS/m³, yielding 934.362 ILS for 0.1331 m³ before display rounding. No catalog rows or live estimate records were edited for this control.

Summary: B 9 cm, C 5 cm, D:G 2.3 cm; Arial 10 positions without shrinkToFit. Four fixed row heights and alignment/precision/version/date retained. Part Production exports the combined saved sheet+solid total once. Frozen issued PDF/XLSX bytes remain immutable; a newly generated proposal version is the corresponding export snapshot.

## Protected paths and verification

Existing Parts/material plan and Labor read/save/receipt paths are extended; no LLM calls, request-per-keystroke, timers, polling or new database structures. Compatible cross-object solid batches invalidate/recompute all solid owners when physical quantity changes. The existing acknowledgement carries the audit and canonical work totals; browser quantity preview keeps setups once. Existing Saved/reopen/Approve, immutable versions, company isolation, single working tab, auth and accepted styles remain protected.

Initial targeted checks passed 109 tests. First full runner: Python 1619 passed, browser launch could not start because Node was absent from PATH. This was an environment failure, not passing UI verification. Final full local and exact-SHA remote gates, publication and served build verification are pending. No owner acceptance is claimed.

## User acceptance checklist after publication

1. Fresh explicit solid-oak top 2000×1000×40, dry boards 50: raw purchase 0.1331 m³; source thickness remains 40; I or company m³ price is visibly attributed.
2. One top 4.35 manufacturing hours, two compatible tops 8.02; two independent batches approximately 8.69. No coating prep in manufacture and no repeated time allowance.
3. Ready glued panel skips gluing/rough preparation; finished component skips production; narrow part skips gluing. Unsupported cutouts/major repair are review/manual.
4. Lacquer versus oil uses finished area 4.24 m² per top, separate Part Coating. Ordinary prep is included; oil has no lacquer primer. Existing MDF/veneer controls unchanged.
5. Manually edit Solid Wood hours, Save, leave/reopen, check retained value and once-only Self Cost/Overhead. Change QTY, inspect pending preview and acknowledged result.
6. Generate a new proposal version and download paired ADA_Vn.pdf / ADA_Vn_Summary.xlsx. Check widths, Arial 10, fixed row heights, whole-shekel values, saved combined production, header/version/numeric date. Open an older issued pair and confirm unchanged.

Additional Assembly expansion, glass/mirror purchase pricing, electrics and transition optimization remain pending in the authoritative TODO, outside V5.2.

Local verification update: after Node PATH was corrected, packaged Chromium was absent; the established installed-Chrome option is used. First real browser run passed current-wrapper transitions then failed the legacy-wrapper refresh with the offline shield intercepting a Profile click. No product cause is established. Python 1653 passed; full gate remains required. Ready-panel reference pricing now enforces the finished thickness; finished components require their own quote. Solid detail rows and batch metadata reconcile through the existing save receipt without replacing hour inputs.

Candidate 8923269f was rejected by the full UI gate: the NEW solid fixture omitted the existing required material requirement_id, preventing its Project load. The real Parts-to-plan producer already supplies it. Corrected the fixture contract; desktop/mobile Solid checks then passed quantity preview 4.3→8.0, manual save, canonical Part Production and reopen. Also retain four decimals for cubic material inputs so 0.1331 m³ never displays as 0.1; Summary retains the owner's two-decimal quantity display. Existing legacy-wrapper scenarios passed unchanged in the second full local run (navigation 122.271s); no cause/fix of its earlier transient timeout is claimed. The next candidate still requires all gates.

## Current delivery status, 2026-12-01T18:35:17.604936+00:00

[verified] Implementation and technical gates pass. Runtime `57c53bb7428964b29483ece491f579f8fd786cda`, build `labor-v5.2-b20261201174534-solid-wood-coating-summary`. Full final local1653 Python/11 browser suites passed594.461s; exact-SHA GitHub1653/11 passed247.914s, workflow46710973177, gate142873534389, artifact15521268041. Independent artifact digest/CRC/four clean shards and aggregate verified. Normal protected publisher updated main from cfb76cd2 to57c53bb without bypass.

Public verification is PARTIAL: actual Core build is V5.2, wrapper meta/executed build and version.json still V5.1. The principal costerly-app.pages.dev/version.json also reports V5.1, excluding a custom-domain-only discrepancy. Cloudflare check142870327066 confirms only the candidate branch PREVIEW57c53bb. Workers check142878311604 remains in_progress; its role in the Pages discrepancy is unknown. Railway reports success. No repeated deployment, security change or bypass was attempted.

Cloudflare API credentials are not configured in the existing local secrets/environment. Native browser access is unavailable. The in-app dashboard reaches its existing-account login with explicit “By continuing, I agree” terms. The owner was asked to complete that login; the visible Cloudflare tab is marked for handoff. No terms were accepted by the agent. Production wrapper completion requires this access or a verified normal rollout state change. All approved code is concrete, committed and reviewable, preview is deployed; fresh owner/model-output acceptance remains open.

Resume: observe the Cloudflare tab after login, inspect actual Pages production deployment/source SHA, complete the authorized wrapper release for the verified candidate through the established host. Then run the existing public probe, require Core/meta/executed wrapper/version equality and blocked-no-Core/reload/handoff, and only then execute the guarded record_delivery.py. It must not run while public-delivery.json is absent. Evidence root: `/Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.2`.

## Clarification after the owner's Railway observation

[verified] Railway and the actual served Core both run V5.2. The Cloudflare source diff from cfb76cd2 to57c53bb contains only the wrapper meta build string, BUILD_VERSION and version.json; no new solid/coating/purchasing/Summary behavior depends on a new wrapper implementation. Owner functional checks can start now. The agent prematurely treated Cloudflare login as the required next step. That request is withdrawn, no login/terms were performed; the temporary tab is no longer present.

The existing repository AGENTS.md still requires verifying published Core/wrapper versions. That release-verification gap remains open, not silently waived or counted as passed. A subsequent public probe still confirmed Core V5.2 versus wrapper/version V5.1. Workers check142881132000 reports failure (completed18:22:56UTC); its relationship to the Pages production version is unconfirmed. Do not claim this is the cause or alter hosting without evidence. Diagnose the normal host path before requesting any manual action. The owner correctly observed that V5.2 itself is already running on Railway.
