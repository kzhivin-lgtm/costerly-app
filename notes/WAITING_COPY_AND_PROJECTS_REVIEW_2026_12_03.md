# Waiting copy inventory and UI discussion, 3 December 2026

[verified] Inventory read from deployed Labor V5.9 runtimeecd2e770f148496ef9f47f4f06efc835b15bb5dd. Discussion only, no copy/animation/header patch or new deployment is authorized by this review.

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

## Proposal, pending agreement

Unify progress punctuation and animate one→two→three dots repeatedly on textual waiting covers, fixed total width/anchor so labels do not shift. Keep one pending indicator, preserve existing Save spinner and existing Approving: Object Name convention until explicitly changed. No timer/rerun/network loop is needed for a later CSS-only suffix animation. No change made now.

## Owner review and Project versions

Owner confirms Add Work works in the ordinary live path and MFC / LDSP looks correctly rendered. This does not claim separate manual acceptance of every isolated-draft/Approve scenario.

All Projects navigation currently opens a page headed Partners. Owner considers partner grouping logical and wants to discuss the page title. Agent recommendation: heading All Projects, partner groups inside unchanged; alternative Partners remains a discussion, not approved replacement.

Historical-version Open for Editing is not implemented for old or new runs. New calculations do not reveal the missing button. Current V5.9 deployed additions persistence/name changes only. The pending next block retains newest-first frozen versions, per-version amounts/date/PDF/XLS and included object names/quantities, optional source-file grouping, new editable draft from the selected snapshot, and verification/preservation of ignored File Review states.
