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

## Published exact-SHA release

LaborV4.3 published29November2026, work reference3.17.4.6 retained. Exact runtime
`4c55f530d2499b2c20e773a75570843504d1ceaf`, build `labor-v4.3-b20261129152331-material-groups-detection-v8.4.29`.
Normal `tools/promote_ui_release.py SHA --publish` promoted86c06133 to this SHA;
GitHub main ref independently matched. Detection remains8.4.29. No new
Estimation release, catalog policy, price formula, physical quantity or schema.

- Full local gate:1413 Python checks/all11 browser suites,551.430s.
- Clean exact-SHA [UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/46280699818/job/141401964770):
  run46280699818, job141401964770, all1413/11 passed,563.592s.
- Official artifact15318417217, ui-contract-4c55f530d2499b2c20e773a75570843504d1ceaf,1813936bytes;
  SHA256 `9cd5698f54a2e92c40750051201e352e1a942522d3a16f7755d10f6b6f462b5f`.
  Digest, ZIP CRC, exact clean SHA, every stage exit0, all11 suites and four
  Navigation group-contract receipts were independently checked locally.
- Main ruleset27499066 active, strict UI release gate from trusted App15368,
  no bypass actors, deletion/non-fast-forward protections retained. Real remote
  state checked after publication, not inferred from source or local hooks.
- Candidate source archive5230403bytes, CRC passed; all18 staged files match ZIP
  bytes. SHA256 `1a0f4b90abcc36e626bda75bf721e4c5aad2c44df1edfbd422e2fdbb293a186f`.
  Existing backup helper, exclusions and5242880byte limit retained.
  Owner's71 journal lines and untracked node_modules symlink preserved/excluded
  from commit. This is a source backup, not a new accepted preservation checkpoint.
- Core deployment8147620396, provider label `costerly / staging`, success
 16:03:05UTC. Provider label alone is not proof of public production delivery.
  Public CUA browser then showed exact4.3 Core DOM and wrapper meta, ready iframe1.
  Anonymous Sign in only, not authenticated Object acceptance.
- Uncached public version.json and Core health returned200 at16:03:54UTC,
  exact build and `ok` respectively. These agree with actual browser delivery.
- Cloudflare Pages141402033869 success. Independent legacy Workers Builds
 141403347824 failure: output provides a build link only, textnull/annotations0.
  This existing deferred integration is not claimed fixed or a passed check.
  It did not replace the required trusted gate or actual delivery checks.

UI behavior contract and the existing mandatory gate include the approved
nesting. Only the superseded zero-nested-details expectation was replaced.
Financial, scoped receipt, disabled/retry, auth, recovery, progress and persistence
assertions remain. Earlier local failed attempts are retained above and privately.
New grouping is technically deployed; owner's fresh authenticated Object
acceptance remains open. Catalog work stays explicitly deferred. Fully accepted
V3.11 and partialV3.12 checkpoints, filename/logout deferrals remain unchanged.
No separate backup checkpoint or full user acceptance is claimed.

## Owner acceptance correction

29November owner rejected two product outcomes in4c55f530: Furniture leg appeared
outside the categories, and category titles/numbers/case/heights/arrows differed
from existing Labor. Earlier automated passes proved only the then-written
contract, not complete catalog coverage or visual equality with Labor. Same
objective, work3.17.4.6 and releaseV4.3, no new work block. Prior price work stays
deferred. No full acceptance or preservation checkpoint is claimed.

Read-only real object420vL5TzR56p:15 material rows; Furniture leg has persisted
family purchased_fabricated_component, sourceA,2 pieces at200ILS, total400ILS.
The group classifier omitted that catalog family. SourceA itself is not filtered.
The live catalog has59 active families and14 active categories. Private evidence:
outputs/labor-v4.3-material-groups-correction-20261129, no writes/model calls.

| Reachable case | Required outcome | Verification |
|---|---|---|
| Canonical family/C,I,A | Category follows catalog family, never price authority or misleading display words | All59 live-family coverage + renamed rows + real Booth seat |
| Generic fabricated component | Hardware group even without exact SKU/price match | Assumption plan/render regression |
| Incomplete source type | Reuse existing source-to-catalog taxonomy and known purchase form | Alias/legacy controls |
| Truly untyped legacy row | Conditional neutral collapsed category, never flat/lost row or invented semantic type | Unknown/null/zero controls |
| Group closed/open/keyboard | Original local disclosure and draft/receipt retention | Existing Navigation/Calculation |
| Visual presentation | Exact existing Labor subgroup title/value/arrow/height/spacing, caps and states | Computed-style comparison desktop/mobile, real-data visual QA |
| Edit/Save/Approve/navigation | Existing financial/scoped/auth behavior, prices and total unchanged | Entire existing gate retained |

This owner request supersedes the old flat legacy fallback and independent
64px/title-case Material header design. Neutral legacy category is conditional,
not a permanent additional empty category. No new request/timer/model call for
categorization or disclosure; existing assumption metadata must reach the UI.


Correction implementation evidence:150 focused Python checks passed, including
all59 live Global families, source-authority independence, assumption DTO and
unpriced-family retention. Full mandatory Python selection1489 passed. The first
browser attempt failed a new comparison because the test selected Labor Hours
instead of Total; title/value/arrow/padding/height styles already matched. Fixed
the diagnostic selector, retained the exact axis assertion. The next Navigation
passed all four contexts136.638s: identical computed mono13/700/16.12px,
uppercase titles, colors, spacing, triangles,42px summaries and Total axis.
Screenshots of actual production renderers were inspected on desktop/mobile.
Calculation then passed151.670s, earlier financial assertions retained.

Offline real Booth seat:15 rows, Panels3885.96ILS, Hardware688.00ILS (including
Furniture leg400.00ILS), Finishes761.52ILS, grand total5335.48ILS unchanged.
No row is outside a category or in Other for this saved object. SourceA remains
visible and does not affect category. No model/production write was used for
this diagnosis. Truly untyped legacy rows alone use conditional Other materials.
This is a UI projection of existing catalog families, not a price resolver or
catalog taxonomy replacement. No per-row or Object-open catalog query is added.
Runtime categorization remains synchronous/local with saved family metadata.

Correction full local gate passed:1489 Python checks and all11 mandatory browser
suites,649.589s. Navigation136.638s, Calculation151.670s. Computed title/value
fonts, weight, case, colors, line heights, padding,42px rows, filled arrows and
Total axes match existing Labor in current/old/mobile/restored contexts. Earlier
first attempt failed a new test selector that compared Material Total to Labor
Hours; the selector was corrected to Labor Total, with no criterion weakened.
Real production-renderer screenshots were inspected at desktop and mobile.
This remains a dirty-tree local gate; clean exact-SHA remote verification and
public delivery are still required before publication.

## Published acceptance correction

29November2026: runtime `24f7f0197311cd607664579ed814522d8d4c9159`, build `labor-v4.3-b20261129163911-catalog-groups-labor-style-detection-v8.4.29`,
normal publisher promoted4c55f530 to this SHA. Work3.17.4.6/releaseV4.3 retained,
Detection8.4.29 and existing prices/formulas unchanged. Initial4c55f530 owner
rejection remains recorded; this correction still needs fresh owner acceptance.

Local full gate1489/11:649.589s. Clean exact-SHA GitHub gate1489/11:608.461s,
[run46286519462/job141420280140](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/46286519462/job/141420280140).
Artifact15321115287,1937889bytes, SHA256
`11f4a10faa5d754b9b8d2307c7ff7f5afd493bd9c3ed889bff6e8ebc1ec7533f`.
Digest/CRC/clean SHA/all stages/all11 suites and four exact Material/Labor style
receipts checked independently. Source archive5239200bytes, CRC/all17 staged
files match, SHA256 `474585b9cf6e41639e050adaa99b6df3bd56695495fbe4db5c601f0503e32653`.
Existing backup helper/exclusions/5MiB limit retained; owner journal71 lines and
node_modules preserved outside commit. Not an accepted preservation checkpoint.

Remote ruleset27499066 active/strict, trusted App15368, no bypass, independently
read after publication. Core deployment8148411637 success17:05:48UTC, provider
label costerly / staging; actual public delivery independently confirmed in CUA:
new exact Core DOM/wrapper meta, iframe ready1. Anonymous Sign in only. Public
uncached version.json/health200 matched at2026-11-29T17:06:40.065278+00:00.
Pages141423691506 success. Independent legacy Workers141423633840 was in_progress
at the final delivery read, not claimed passed or fixed; existing deferral stays.
No new timer/request/callback on grouping, no model/DB/schema/price-policy change.
Fresh authenticated owner Object acceptance remains open; V3.11 fully accepted,
V3.12 partial and filename/logout deferrals remain unchanged.
