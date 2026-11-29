# Labor V4.3: grouped Object Details Materials

Owner approved29November2026: «принимается, делай новую версию, накатывай с такой вложностью».
Next release after authoritative local/GitHubV4.2 is LaborV4.3. Existing work reference
3.17.4.6 is retained; no new hierarchical block/number is invented. Runtime baseline
86c061339557befac724c870e80edd2b166749bd, records a67269ae. Owner provisionally
accepted ordinaryV4.2 UI, not a new preservation checkpoint. Last fully accepted
checkpointV3.11 and partialV3.12 remain unchanged.

Approved mock: four groups for Adda corner cabinet, Panels & timber, Glass & mirrors,
Hardware & electrical, Finishes & consumables. Metal appears only for structural
metal, never merely for an LED profile or a hinge. No permanent Other category.
One original Materials total, group totals, one nested disclosure level. Only
nonempty groups appear, with Front panels inside Panels & timber. Groups initially
closed, several may remain open. The owner postponed catalog/finished-price work;
no price, quantity, allocation, Parts, Labor, Overhead, approval, database or
supplier-policy change is authorized by this UI request.

## Accepted scenario matrix and protected paths

| Scenario | Result | Verification |
|---|---|---|
| Initial Object / Materials expand | Parent keeps original compact state; present groups initially closed, totals visible | Existing Navigation + new nested controls |
| Group toggle, Enter/Space, several groups | Native details, independent state, parent collapse retains child state; no rerun/read/write | Browser journal and native controls |
| Empty/type-free/partial inputs | Empty groups hidden; old untyped rows remain in their original table inside Materials, not dropped or relabelled; unknown totals stay unknown | Python renderer/negative controls |
| Structural metal versus lighting/hardware | Metal only for structural purchases; functional LED/hinge classification takes precedence | Generic family/name controls |
| Group totals | Each row exactly once, original grand total/line IDs/quantities/source markers retained | Pure snapshots, HTML and browser totals |
| Local required/purchase/object quantity draft | Subtotals track the same existing preview math; zero, empty blur, Escape retain accepted semantics | Existing Calculation augmented group checks |
| Front change, new coating group, failure/retry | Existing single pending feedback and API path; group membership/visibility update, open groups/input nodes/focus retained | Existing Front/Coating/Save browser scenarios |
| Save/reopen/Approve/Back/unsaved guard | Same acknowledged write, errors and scope; no duplicate write or model call | All earlier mandatory suites retained |
| Narrow/wide viewport | Compact headers fit; original table columns stay aligned and scroll within expanded group | Navigation/Calculation desktop/mobile and saved real-data view |

Only the former assertion that Materials has zero nested details is superseded.
All earlier financial, state, navigation, auth, filename, persistence, progress and
interaction checks remain mandatory. No timers, observers, new callbacks, reads or
workers are added. Native disclosure is local; the existing material receipt
reconciler reparents existing row nodes into stable group bodies and recomputes
only presentation subtotals using the already computed preview costs.

## Implementation boundary

Presentation taxonomy is separate from the price resolver. It does not import
catalogs or change existing material sorting/calculation. All five group shells
are stable DOM nodes; empty shells are hidden, preserving disclosure state when
Front panels adds/removes coating rows. Unclassified legacy/custom rows use the
old ungrouped table, without adding a speculative category. Existing receipt
fields and server-authored row HTML are retained, with a UI-only group attribute.

Focused pre-extension regression:77 Python checks passed. Full local gate, exact
clean GitHub artifact, actual strict/no-bypass rule, normal publisher, served
Core/wrapper parity and owner production acceptance remain separate obligations.

## Local implementation verification, before publication

Mandatory Python selection:1413 passed. New pure-group selection17 passed,
focused pre-gate94 passed. First Navigation found empty numeric subtotal HTML
serialized as an em dash; fixed at the renderer and covered by a null/zero
regression. Next Navigation passed, Calculation exposed an adaptation error:
the helper opened Materials where the original scenario intentionally closes it.
Restored the close action and retained the collapsed-state/footer assertions.
Focused complete Calculation then passed131.074s. No financial assertion removed.

A subsequent full attempt reached passed Navigation119.444s but Calculation
failed before entering Object: the existing wrapper offline mask intercepted
Last Estimate. Server log contained no exception. This attempt is failed evidence,
not a release gate. A new complete gate is being run without parallel visual QA;
no timeout, recovery or assertion was weakened to hide the failure.

Real saved Adda object-002, production renderer and styles:17 rows, four groups,
exact totals4340.43 +2218.97 +2027.28 +2309.73 =10896.41ILS. Native Glass and
Finishes disclosures opened simultaneously, including Space keyboard activation.
At390px headers remain366px inside the page, no outer overflow; the original
purchase columns scroll inside the expanded group. Desktop/mobile visual QA is
offline, not authenticated production acceptance. Temporary viewport reset.
Private evidence is under outputs/labor-v4.3-material-groups-20261129 in the
owner's local Costerly documents directory. No model, catalog or database calls.

Full local gate subsequently passed:1413 Python checks and all11 mandatory browser
suites,551.430s. Navigation119.210s, Calculation132.506s. This is a dirty-tree
local gate, not the later clean exact-SHA GitHub artifact. Failed attempts above
are retained separately. Remote gate and public delivery are still pending.
