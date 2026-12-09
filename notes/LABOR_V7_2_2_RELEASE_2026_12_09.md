# Labor 7.2.2: Document Units and Purchase Price Saves

Status: owner-approved implementation9December2026, verification/publication pending.
Work3.17.4.43 (shared facts), existing3.17.4.11/12/.38 (Object save/prices/UI).
Branchcodex/labor-v7-2-2-units-object-prices. Runtime checkpoint90df4b79/Labor7.2.1.
Protect unrelated7.1.10 release-note changes and the node_modules link.

## Agreed behavior and changes

Reuse the established Detection unit inference. Its final resolved unit is stored
in the cycle-scoped registry and consumed when normalizing semantic dimensions.
Do not re-infer a unit for each caption or demand a correctly OCR-read abbreviation
after the unit is resolved. Explicit local units retain precedence. Unknown or
conflicting units, ranges and other dimensional quantities remain local unresolved
claims; independent dimensions in the same sentence/block survive. Original text,
normalized typography, source IDs and inheritance reasons remain available.

Shared quote normalization handles spacing, Unicode quotes and dash variants.
Anchor resolution still requires the exact physical value, owned scope and a
code-issued source/reference or its existing unambiguous alias. Numeric/source
identity and cross-run/company/hash integrity checks remain strict. No new unit
inference algorithm, generic OCR call, cross-run cache or model retry is introduced.
Other uncertain source text remains available to interpretation; this is not a
claim that arbitrary spelling or numeric errors can always be corrected safely.

Object Unit Price saving uses the existing price-only write and dependent-cost
projection. Actual7.2.1 runcc69266 records3TypeError failures in that path.
The saved JSON contains labor_hours as text, and reprice_overhead_materials compared
it to integer0. Converting that accepted numeric value at the comparison fixes
the reproduced failure, without recalculating unchanged Labor/Coating/monthly
allocations. Existing integer prices, manual offer propagation, purchasing,
input styling, catalogs and issued history remain protected.

Workflow step labels now read Save Prices / Save Project, matching the existing
buttons. No new UI, pending state, timer, observer or request is added.

## Verification

Before repair, persisted-hours regression fails with the same str-versus-int
TypeError; the live numeric fixture passes. After repair the targeted160tests
pass, including real first-launch handoff and missing/wrong hash rejection.
Additional cases cover independent dimensions after a range, conflicting unit
context and typography without changing reference/value/owner identity.

Offline actual saved Furniture1 responses through the real Parts pipeline restore
1900x460x40 and1110x360x40 worktop surfaces and1900x200x40 shelf. All7archived
responses validate, with0new model calls. Other3inventory reconciliation findings
remain. This proves the deterministic dimensional repair, not fresh recognition
or full source/financial completeness. Evidence:
/private/tmp/labor722-verification/{registry.json,report.json,stages.json,replay.log}.

Saved actual price snapshot reproduces the old exception and, after repair,
passes incremental costing with identical Labor/Coating. Full persistence/receipt/
reopen replay, complete local gate, clean exact-SHA remote gate and public deployed
version checks must pass before publication is declared verified. No production
financial write or paid recognition run is part of this verification.

## Publication contract

Use synchronized Core/wrapper/version markers and the commit title
Labor 7.2.2: Reuse Document Units and Preserve Purchase Prices.
Publish only with tools/promote_ui_release.py after the exact SHA passes the
trusted UI release gate and current non-bypass main ruleset validation.
Then verify Railway delivery and actual public Core/wrapper/version/reload/tab
handoff. Local tests, offline recognition replay and owner acceptance are separate.
