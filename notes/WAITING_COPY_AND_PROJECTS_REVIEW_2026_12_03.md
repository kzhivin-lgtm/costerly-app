# Waiting copy inventory and UI discussion, 3 December 2026

[verified] Inventory read from deployed Labor V5.9 runtimeecd2e770f148496ef9f47f4f06efc835b15bb5dd. The owner has now approved the waiting indicators and requested an All Projects mockup before implementation of the next three-part package. No runtime patch or deployment in this design iteration.

## Main waiting covers

- Loading…
- Opening New Estimate…
- Opening File Review…
- Opening Project…
- Opening Object Detail…
- Opening All Projects…
- Opening Profile…
- Opening Admin…
- Updating app…
- Changing material…
- Adding Material…
- Adding Work…
- Approving: <Object Name>
- Signing out...
- Reading your file...

Sources: ui/workflow_transition.js:91–100,375–383; ui/js_guards.py:2459; cloudflare/index.html:137,312,725; ui/processing_stage.py:9. The generic Opening destination map also contains Login; sign-out uses its specific Signing out status.

## Smaller local indicators and button states

Loading catalog…(Price Lists); Loading Object Detail(fallback spinner); Updating 1 price / Updating N prices(independent price writes, no ellipsis). Save/calculation button labels: Saving… and Calculating…. Sources: screens/company_profile.py:2633,2862; screens/object_detail.py:175; ui/js_guards.py:2473.

## Terminal recovery text, not a progress animation

This page is taking longer to open.
The app update is not ready yet. Reload to retry.
Could not open this page.
Button: Reload page

Source: ui/workflow_transition.js:340–345. The earlier owner request to remove final single periods remains pending; it has not been globally applied in the material-editor releases.

## Owner decisions, implementation after mockup approval

Animate one→two→three dots repeatedly on waiting covers except Approving, and on local Loading catalog / Updating N prices. Preserve Loading Object Detail wording with the same animated suffix. Keep Saving with the existing spinner and Approving: Object Name. Show no Calculating label anywhere: the existing button uses Saving without changing preview/persistence semantics. Rename object navigation to Opening Object…. For Last Estimate specifically use Opening Last Estimate…; other File Review routes retain their own destination wording.

The owner now requests the All Projects sketch for approval, followed by three blocks: historical File Review reopening, All Projects structure, unified indicators. Next release label is planned as Labor V5.10 after current V5.9; the final promoted Git commit must start with Labor V5.10. This is not a work-number assignment or a claim of implementation.

## Verified current indicator contexts

- Loading catalog…: inline spinner/status in Profile → Price Lists, inside a pending Material prices department, during the refresh after source deletion, and in an opened Source library whose source list is not ready. Not the Add Material selector. Sources: screens/company_profile.py:2629,3070,4390,4443.
- Updating 1 price / Updating N prices: inline Price Lists status while edited price rows are pending persistence/reconciliation. N is the number of pending price rows. Source: screens/company_profile.py:2838–2865.
- Loading Object Detail: native spinner inside the Object screen only when a usable saved/prepared object snapshot is unavailable and the fallback data loader runs. It does not itself start a new estimate. Source: screens/object_detail.py:123–180.
- Opening Object Detail…: navigation cover when opening the Object screen, distinct from the loader above. Source: ui/workflow_transition.js:91–100,375–383.
- Calculating…: temporary label on the existing Object Save Changes button while a preview request is pending, for example replacement pencil → changed material/thickness → Done. Usually the Changing material cover is above it. Not a separate Calculate button. Exclusion X does not directly submit that preview request. Sources: ui/js_guards.py:2473; ui/object_detail_sheet_editor.js:98–121.
- Saving…: label on that button during a real save, with its existing spinner. Add Material/Work Done uses real save with its specific Adding cover. Sources: ui/js_guards.py:2473; ui/object_detail_sheet_editor.js.
- Last Estimate currently maps to file_review and inherits Opening File Review… from the generic destination map. The requested action-specific Opening Last Estimate… is not yet implemented. Source: ui/workflow_transition.js:63,91–100,375–383.

## Owner review and Project versions

Owner confirms Add Work works in the ordinary live path and MFC / LDSP looks correctly rendered. This does not claim separate manual acceptance of every isolated-draft/Approve scenario.

All Projects navigation currently opens a page headed Partners. Owner approved the heading All Projects with partner groups retained. After the indicator explanation the owner requested the sketch again, with an explicit visible indication of partner grouping. The interface patch awaits this design approval.

Historical-version Open for Editing is not implemented for old or new runs. New calculations do not reveal the missing button. Current V5.9 deployed additions persistence/name changes only. The pending next block retains newest-first frozen versions, per-version amounts/date/PDF/XLS and included object names/quantities, optional source-file grouping, new editable draft from the selected snapshot, and verification/preservation of ignored File Review states.


## Version/subversion proposal shown in the sketch

Owner proposal: reopening an issued calculation V4 and saving a new calculation version yields V4.1, then V4.2. Uploading and calculating the same original file afresh yields the next major V5. Agent recommendation, still for approval: all revisions in that branch continue V4.3 etc., including when reopened from V4.1, without deeper V4.1.1 nesting. Existing issued snapshots/PDF/XLS remain immutable. The event that creates an issued revision versus ordinary Save Changes still needs agreement before altering persistence.

Mockup: Partner → Project → Versions, no Calculation group. When there is one source file its name appears under the project without an extra hierarchy level. Multiple source files retain a meaningful source-file grouping. Main versions newest first; revisions newest first inside their base version. Each saved version exposes date, total, PDF/XLS, included object names/quantities, and Open File Review. Restoring historical ignored object states remains a technical acceptance requirement, not assumed solved by the mockup.

Preview source: /Users/qb/.codex/visualizations/2026/12/01/01a23121-4a48-73f3-a627-e9eb93ab9bf2/all-projects-versions.html. Example V5/V4.1/V4.2 and the second named partner are illustrative; they are not actual newly saved production records. The local File Review view demonstrates selection only and performs no persistence.


## Final owner approval, superseding the sketch proposal

Owner explicitly approved all three implementation blocks, preserving current UI rather than copying the sketch's redesign. Exact hierarchy always includes File: Partner→Project→File→Versions→Subversions. Grouped by Partner accepted. Add only Open File Review and the agreed headings/structure; a version has an arrow only with subversions,22px indentation. Only work originating in All Projects Open File Review may create a subversion; a fresh upload/full cycle creates a main version. This is Labor V5.10, work3.17.4.13 plus waiting-copy continuation3.17.4.6. See the implementation protocol and authoritative TODO for current evidence/status; older pending/cancelled-sketch statements above are historical discussion, not the current decision.
