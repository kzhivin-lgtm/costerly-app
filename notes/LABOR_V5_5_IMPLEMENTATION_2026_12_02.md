# Labor V5.5, work3.17.4.10

Candidate build `labor-v5.5-b20261202095622-sheet-material-editor`.
Protected accepted runtime/checkpoint: Labor V5.4 `789a54db2d095c3800e3bf8f46285738c3afa3eb`.
V5.5 remains unaccepted until the owner verifies a fresh production run.

## Approved behavior

Existing material rows receive small17px pencil/cross actions after the C/I/A
circle, a lowercase italic purpose/total-parts subline, and48px minimum height.
All existing horizontal source axes, nesting, grid columns and vertical centering
are preserved, including the existing14px compact-mobile inset. Material names
and headings retain accepted formatting. Front panels are a separate category
only for actual front parts, even if their stock equals carcass stock. Shared
stock is rounded once. Add material and Add work are disabled UI placeholders.

The inline editor reads compatible priced company/reference catalog variants
only on pencil click, using the existing bounded material executor. It reuses
existing six sheet material/finish recipes and selects the nearest available
thickness when type changes. Known part L/W/count and stable part ownership
remain unchanged. Effective material/coating source facts change together, so
replaced plywood does not continue coating the same parts under LDSP.

Scope quantities and purchase exclusion are estimate-local saved-plan settings.
Manual required/purchase quantity edits preserve Labor; package quantities stay
whole. Both body/front purchase edits accumulate on common stock. Cross excludes
purchasing, retains a gray struck row and its displayed amount, all physical
allocations/Labor and manual quantities, and restores them reversibly. Stock
planning is projected over active demands while original manufacturing demands
remain canonical. Purchase settings survive restore; unrelated stock prices are
not normalized merely by opening/rendering the card.

Existing ownership checks, preview/save receipt ordering, stale-choice rejection,
V5.4 Save/Approve/cache/navigation and frozen issued proposal outputs remain
protected. No new polling, timer, observer, LLM call, Parts detection/rebuild or
background queue was introduced. Catalog options are cached for the current view.
The obsolete standalone Front picker is no longer rendered. Existing front patch
API remains for compatibility; the new scopes extend that implementation.

## Verification and boundaries

New sheet domain/runtime tests verify independent ownership/geometry, shared
rounding, compatible catalog variants, effective coating routes, exclusion and
restoration, manual quantities, simultaneous shared-stock edits and foreign-scope
rejection. Calculation browser checks cover1280/390 axes/centering/icon size,
preview/cancel/rapid changes/save failure/retry/re-entry, disabled Add placeholders,
exclusion/restore and saved thickness on re-entry. Existing release gates stay
required; superseded standalone-picker geometry assertions were replaced only
where the owner explicitly changed that UI.

Frozen actual ADA replay changes10 known body parts plywood16 to MDF18, retains
all L/W/count and front choices, excludes/restores purchasing without losing
manufacturing geometry and restores cost. This is offline evidence using saved
actual ADA/catalog data, not fresh model recognition or owner acceptance.

Out of scope: composition/CAD editing, new solid-wood conversion, functional
Add forms. Earlier punctuation/capitalization requests remain pending in TODO.
After technical publication, the owner should verify type/thickness then Save,
front/body independence, cross/restore including saved re-entry, quantity edits
without Labor change and the accepted fast Approve/Back behavior.

Saved manual scope purchase quantities also follow their parts across type/stock
replacement. The verified case splits a shared LDSP stock with front quantity2
from body automatic1 into separate stocks, preserves1+2 and matching displayed/
planned costs, and removes the obsolete combined-stock override. Targeted
sheet/front/runtime61 tests and final Python1719 passed on runtime content
`ab30cf42aca59d81d5b17f817eb3e584ad7d99fc`.

The first exact-SHA CI attempt46858944789 passed Python/navigation/profile and
all Calculation functional assertions, then Chromium Page.captureScreenshot
failed on its final recovered-Project screenshot. This is a failed gate, not a
successful release. GitHub connector and credential-based API both rejected
rerun-failed-jobs with403. A records-only commit triggers a fresh full gate over
identical runtime/test content; no assertions, timeout or screenshot removed.


Second CI attempt46860381818 reproduced the same Chromium screenshot protocol
failure after functional approval recovery assertions. Blind reruns stopped.
Diagnostic question: does the failure require accumulated Calculation suite
history, or does isolated Approval recovery fail too? The next run moves the
unchanged complete Approval scenarios before the other Calculation scenarios
and logs the recovered viewport/DOM surface before the same mandatory screenshot.
Every assertion, screenshot and timeout remains. Success isolates suite-history
dependence; another failure yields viewport evidence for a different repair.


Diagnostic run46862006018 rejected suite-history accumulation: the isolated
recovery still failed, now with `Execution context was destroyed ... navigation`
at the surface read. Confirmed test race: Project/Done/is-ready can describe the
pre-reload document, already rendered behind the intentionally swallowed ready
receipt. The Retry click starts an asynchronous outer navigation. Capture was
racing that navigation. The fix awaits the actual main-frame navigation and its
DOMContentLoaded before existing Project/readiness/one-write assertions and the
same screenshot. Original Calculation test order restored; production code and
all existing time limits/assertions remain unchanged.
