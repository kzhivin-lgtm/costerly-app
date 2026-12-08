# Labor7.1.10

Status: candidate. Owner explicitly accepted the arch sketch and authorized
implementation and the next deployment8December2026. Runtime commit/Railway
name must be `Labor 7.1.10: Object Save, Subcontractor and Pricing UI`.
Build: `labor-v7.1.10-b20261208171825-save-scope-pricing-ui`.
Work3.17.4.6/.11/.12/.32/.35/.36/.39/.40/.41/.42 continues in the existing block.

## Valid checkpoint and protected behavior

Previous production runtime d06298fd30e6d6136917d1f44024968ef63fd093,
build labor-v7.4.1-b20261208150858-save-route. Its technical gate passed, owner
Save/Approve acceptance failed. Detection7.1.7 stays accepted. Do not change
Detection/Estimation recipes, subcontract coating calculation, catalogs,
issued history, download areas, or input outlines/dimensions. No paid runs.

## Evidence and fix

Read-only data for route /o/p-67IBSRlybK, estimate
run_adf3a97dd3d54afab6a69ec133c89d76_estimate_20261208152954. Unlike the prior
post-write Decimal×float bug, required-area validation fails before writes:
`This material row has no editable requirement.` The visible sheet group has
mixed purpose ownership, empty exclusive requirement_ids and exact part IDs.
Price alone passes. Split only the edited group's requirement ownership with
the existing front/sheet patch, keeping the saved offer and unrelated geometry.
Reuse existing norm persistence, allocator and fact publication, no new schema
or catalog/Parts rebuild. Same physical data in In-house mode replays2m²,
1sheet,500ILS and reopens the result locally. Current saved route is external;
new projection correctly removes its package-covered stock from editable
Materials. This replay performs zero production writes and is not live owner
acceptance.

Subcontractor receipt amount2196.07 is partial/layout_partial, its complete
quote is unknown. Display—rather than a fabricated0; keep unknown fee editable.
Remove operational breakdown, retain its calculation. Package filtering now
handles mixed scopes via source_requirement_ids, preserving LED and hardware.
Confirming missing physical geometry is the next Estimation task, not this fix.

UI: existing arch %18px/400 and Optional gap5px, text axes for route/supplier,
Block Assembly and Overhead. Focus hides empty hours dash and₪, preserving
original input box/ring/axes. Save Prices, Leave Without Saving, switching route
status, Saving Project; minimum captions min amount, percentage hints unchanged.
Absent coating stays hidden by the existing rule; known unresolved coating is
retained, as are manual hours. Downloads and File Review exception unchanged.
Validation failures now record their save phase without logging draft payload.

## Verification

Local targeted regressions and real-data isolated replay pass. Full local
Python gate passed before the final additional two-scope regression. Full
browser groups and clean exact-SHA GitHub gate are pending at candidate creation.
Release may only use tools/promote_ui_release.py after the trusted UI release
gate succeeds. Verify Railway title and Core/wrapper/version parity after deploy.
Owner live Save/Approve and complete supplier quote remain separately pending.
