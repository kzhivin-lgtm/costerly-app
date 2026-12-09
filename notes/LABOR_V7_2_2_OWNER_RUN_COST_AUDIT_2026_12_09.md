# Labor 7.2.2, Furniture: owner-run cost and source audit, 9 December 2026

[verified] The financial snapshot reconciles to 8948.68 ILS ex VAT, but the
complete physical/financial benchmark is not met. Reused semantic units restore
the three wood surfaces. A front-role decision breaks cabinet grouping and the
shared front-to-plan registration, removing both cabinet depths. A later costing
fallback also substitutes cabinet width for unknown drawer-slide length.

Analysis only. Runtime source edits, deployments, model calls and production
writes: zero. Existing work 3.17.4.43 acceptance and 3.17.4.25-.27 findings.

## Sources and completion

PDF: `/Users/qb/Desktop/SAMPLES/Lev/furniture_corr.pdf`, SHA256
`14114e33885e8b378d0a95a46d3ec92d172f74fb5d3454c2c24c58922afac07e`.
Actual build: `labor-v7.2.2-b20261209071953-units-purchase-prices`.
Company 080, employee rate 125 ILS/hour.

- First run `run_29a460433733492facb9dd2d278d91a9`: Detection 2 objects,
  no Estimation started. Front and plan were split, not the presentation render.
- Second run `run_c88af81f9b2e43a5bddc5cc9cca28c15`: Detection 1 object.
  Estimate `run_c88af81f9b2e43a5bddc5cc9cca28c15_estimate_20261209081131`.
  Actual object status `review_required`, progress 100, saved 08:14:12 UTC.
  Plan `needs_review`, Parts `gaps_found`, source inventory unverified.
  Parent rfq_estimates.pending is stale, not a pending model job.
- The owner's requested two-minute monitoring ended at the first check because
  the calculation had already completed. No background automation was created.

Immutable report SHA256
`c569f0d59c5ff963662fea5f029503c27cb045358a1cd1c8234ecf9eb37be6f7`
was verified against downloaded bytes. Saved initial registry SHA256
`cf61d5c5d92bd2e2c79821b9d64cc9c49fcfa9c89d3f67011220a4bd71bde8db`.
Evidence and diagnostic scripts: `/private/tmp/labor722-owner-runs-20261209/`.

## Separate Detection ID failure

Both Membership replies proposed joining the front and plan. First reply cited
`V7-001 SF00086` and five similar View-plus-fact strings. Every fact exists and
belongs to the displayed View. Shared source-reference canonicalization does not
handle this compound spelling, so two semantic facts were rejected with
`unknown_source_fact`. Dimensions and measured pixel spans alone did not merge.
The second reply used bare SF IDs and both semantic facts were accepted.

Controlled compiler replay changed only those six strings, after checking exact
known View membership. Accepted semantic facts 0 -> 2, same-object edges 0 -> 1,
proof components 2 -> 1. No fuzzy numeric, identity or provenance correction.
This is a bounded reference-normalization gap, not evidence that code-issued IDs
were never implemented. Further direct inspection established a broader contract
gap: the source_fact_ids item enum is added only when
`len(fixed_view_ids) + len(shown_fact_ids) <= 96 and not split_membership`.
The actual visibility receipt marks all102 source IDs as text_shown in this
single-page run, so the enum condition was false regardless of whether two or
three Views are counted. The base evidence schema permits arbitrary strings.
`strip_schema_for_claude` preserves enum, so it is this construction condition,
not stripping enum, that omits the constraint. The source-reference enum also
explicitly excludes split_membership. This is not proof that every large HSL
run failed, but it rules out a claim of unconditional ID-choice coverage.

The compound string was assembled by the model from two code-issued labels.
Supplemental input actually presents a View label next to a bracketed SF ID,
so this is an unsupported reference spelling, not an invented source number.
The downstream compiler correctly rejects an unknown string, but missing
evidence then changes object grouping. Restrict emitted reference selection
at every owning boundary; do not silently turn a contract failure into a
negative physical/membership conclusion. Preserve independent valid facts.

The threshold originated in12f1d2d4 (Labor7.1.4), not7.2.2. No recorded rationale
was established in this inspection. Do not merely raise96 to another ceiling,
truncate evidence, or add a standalone prompt/regex patch and declare the class
closed. Acceptance must inspect actual outgoing request schemas for ordinary,
large and split paths, one-page102-source input and saved15-page HSL inputs,
with complete evidence, cross-page identity, model-call count and latency
preserved. No new paid model call was authorized or made. Do not weaken
source/hash/ownership checks, or describe semantic mistakes as reference typos.

## PDF review and correction of the provisional door conclusion

The owner questioned whether a panel is explicitly fixed and requested direct
PDF inspection. The native drawing was rendered and the full page, enlarged
front and rotated vertical captions were inspected.

[verified] The side caption is `סגירה 2 ס״מ`, a 2 cm closure/filler at the narrow
edge. It does not identify the central 36 cm right-cabinet face C20. The right
group's three 36 cm faces show handles at the top; dimension chains show 72 cm
plus 36 cm. The phrase "labeled fixed part" in the role-review response has no
exact quote or grounded callout for C20. The plan also gives the right cabinet
depth 35 cm, and the left cabinet caption gives 45 cm.

[likely] Five hinged doors is the better drawing interpretation. Historical
five-door runs and the earlier owner statement are corroboration, not authority
over the PDF. A genuine fixed filler exists, so do not conflate "a fixed part is
present" with "C20 is fixed". If a different source or callout establishes a fixed
C20, retain that role and repair geometry independently. No role should be
forced merely to obtain the historical totals.

## Why the missing dimensions propagate

Saved initial Front returns 4 drawers and 5 doors. `front-role-review` changes
C20 to fixed_surface with evidence "Dashed diagonal only, labeled fixed part".
The remaining C19 and C21 become separate 360 mm bands; the prior 1080 mm band
is absent. Native fixed-side attachment requires one unambiguous adjacent owner,
so the interior fixed span does not restore the original enclosing span.

The geometry trace is directly confirmed in offline saved-response replay:

| Variant | Front bands | Calibrated front-to-plan route | Cabinet depths |
| --- | --- | --- | --- |
| Actual C20=fixed_surface |1240;360;360|empty|unknown;unknown;unknown|
| Only C20 role changed to hinged_door |1240;1080|view-001 -> plan C02|450;350|

Actual: 57 Parts rows, 20 inventory issues. Single-factor variant: 55 rows,
4 issues. It restores a unique owned-span calibration anchored to plan C02;
then depth_geometry resolves both C01 and C02 footprints. With actual roles,
no route exists, so depth_geometry is not called for either block. Thus even
unchanged left block B01 loses its 450 mm.

This is a downstream causality test, not a product fix or fresh model acceptance.
Three of seven request fingerprints match, not byte-exact seven-request replay.
The final saved physical behavior is reproduced. A first instrumentation rerun
failed before executing the pipeline because its output directory already
existed; it was discarded and rerun in separate trace directories. This is not
a model or product failure.

Owning code: `tools/probe_estimation_v8_native_blocks.py::review_front_roles /
attach_reviewed_sides`, `tools/probe_cb_block_boundaries.py::elevation_groups`,
`tools/estimation_orthographic_geometry.py::calibrated_owned_routes /
orient_elevations / depth_geometry`.

Missing depth propagates to carcass-side width, top/bottom width, internal shelf
width, drawer-side length and drawer-bottom length. Back panels can still be
computed from front width and height. The screenshots reproduce the stored
data, so centering or input styling cannot repair this.

## Secondary slide-length substitution, confirmed

Actual Parts drawer_slide.length is null, with the intended rule "Cabinet depth
minus 100 mm, rounded down to a 100 mm step". However the material-source
measurements.length becomes 1240 mm, with reason "Estimated one linear run along
its owning block". Material specification.depth_mm is consequently 1240.

`use_cases/estimation_cb_material_demand.py::_estimated_part_dimensions` applies
the generic owning-width fallback when only length is present. It incorrectly
includes drawer slides. Later the hardware branch uses that measurement as
depth_mm. The previous run had 300 mm throughout. Current purchase: 4 sets at
200 ILS assumption = 800; previous: 4 sets at 72 ILS reference = 288.
The 512 ILS increase is not evidence that the same hardware became dearer.
Preserve a slide's unknown length rather than substitute frontage, and keep
valid linear-run estimates for the roles that actually use that axis.

## Full financial reconciliation

| Disjoint cost | Current ILS | 7.2.1, Company080 ILS | Delta ILS |
| --- | ---: | ---: | ---: |
| Materials |4836.61|2032.45|2804.16|
| Employee pay |2199.17|2010.49|188.68|
| Taxes/social |549.81|502.63|47.18|
| Loaded employee Labor |2748.98|2513.12|235.86|
| External Part Coating |722.70|not evaluated|722.70 included now|
| Overhead |640.39|585.45|54.94|
| Ex VAT |8948.68|5131.02|3817.66|
| VAT |1610.76|923.58|687.18|
| With VAT |10559.44|6054.60|4504.84|

Pay/taxes are components of loaded Labor and must not be summed again.
User display uses whole currency; exact values above are reconciliation inputs.
Known employee hours 17.593375 vs 16.083972. Both snapshots are partial.

Current material subtotal has one unpriced/null requirement, laminated 17 mm
carcass plywood. Null is not a priced zero. Known stock is 1.48974 m² facade
MDF, 1.348908 m² 5 mm backs, 0.22968 m² plinth plus 0.630148 m² drawer ends,
1.6536 m² wood, 15.24 m ABS and 13.056 m PVC. Hardware is 4 slide sets,
8 handles, 8 hinges, 1 shelf kit, 1.9 m LED plus a driver and profile.
Consumables 228.14, packaging 45.63. Workbook lists all 17 material rows.

Plinth and drawer-end plywood share one 110 ILS sheet: 29.38 + 80.62.
Plinth's zero incremental purchase quantity does not make its allocation zero.
Do not multiply each scoped row independently as if it buys another sheet.

Current leaf work hours / loaded cost: sheet processing 4.912017 /767.50;
solid wood 3.233442 /505.23; block assembly 3.593750 /561.53;
hardware fitting 2.604167 /406.90; additional assembly 1 /156.25;
trial fit 1.5 /234.38; packing .75 /117.19. Parents are not resummed.

Overhead is monthly 7280 /200 capacity hours *known employee hours, rounded by
source line: rent466.22, arnona83.57, electricity31.67, water6.16,
insurance17.59, depreciation17.59, machine consumables17.59, management0.
It also remains partial while production hours are missing.

## Restored wood, remaining scope errors

Wood recipe: left1900x460x40, right1110x360x40, shelf1900x200x40.
Net areas .874 +.3996 +.38 =1.6536 m², volume66.144 litres at40 mm.
Coating two faces and edges 1.9368 +.9168 +.928 =3.7816 m².
The aggregate3010x460 is not used as one rectangle for cost.
Direct binding does not independently prove shelf thickness; its recipe uses40
as an assumption. This distinction remains in the workbook.

Protected external coating formula is unchanged: equivalent recipe hours
4 +3.7816*(40/60 -4/30) =6.016853 hours, times existing100 ILS, plus
3.7816*(22+10) materials/consumables =722.70 ILS. Do not add those coating
materials to the materials subtotal again. These are supplier recipe hours,
not additional employee hours in the labor/overhead allocation.

Current wood recipes incorrectly set groove=true on both worktops as well as
the shelf. Source lighting groove and right rounding belong to the shelf.
The 10 cm caption is gypsum behind the cabinetry, not shelf depth. Shelf
mounting versus purchased floating-shelf kit remains a scope question.

## Benchmark limitations

- 7.2.1 /080: same source/rate, 4 drawers/5 doors, 2 blocks with450/350 depths,
  but worktop/shelf widths and wood prices were unknown. 55 rows, 5 issues.
  Its MDF2.97934 m² includes exterior sides absent from the current known MDF.
- 7.1.2 /610, run_e9d826c0fcd2408bac06137febe800ee: useful geometry reference,
  4 drawers/5 doors, 2 depth-resolved blocks, all wood widths. Still partial,
  55 rows/5 issues. Stored exVAT7849.43, different company and coating route.
  Its saved material lines4643.65 differ from full-cost material snapshot4769.66.
  Do not mix these captures into a single invented historical reconciliation.
- 7.1.7 /080, run_9e8d703182e848a5aae38536853b750e: exVAT9227.37,
  old effective wage about50 ILS/hour, 4 doors/3 depth-unresolved blocks,
  57 rows/19 issues, coating6.519776 m². Not a correct physical benchmark.
  Its historical material line ledger does not reconcile with the full-cost
  snapshot. Do not assume both captures represent one consistent pricing state;
  compare snapshot to snapshot only.

Thus there is no verified all-correct historical price to replace8949 with.
Known omissions coexist with overcounts, so8949 is not a proven lower bound.

## Deliverable, verification and proposed next batch

Workbook: `outputs/01a2547a-46ef-7e52-9971-1d960510d435/Labor-7.2.2-Cost-8949-Benchmark.xlsx`
under `/Users/qb/Documents/ChatGPT/Costerly/`. Six tabs, all72 material rows,
224 Parts rows across four snapshots, disjoint labor, operations, allocation,
surface/volume comparisons and source controls. Formula reconciliation and an
input propagation/restoration test passed; formula error scan empty; every
authored sheet rendered and inspected. Workbook is an actual-snapshot audit,
not a replacement production estimator.

Recommended repair, awaiting a scoped implementation decision: ground role
reclassification to its actual callout/geometry; retain enclosure/plan geometry
independently of movable versus fixed facade roles; remove wrong-axis fallback
for slide lengths; extend bounded issued-reference handling. Keep strict source,
hash/company/run/ownership guards and coating formula. Verify actual Parts ->
Material Demand -> sheet processing/SolidWood/Coating/packing -> total, plus
neighboring fixed-panel and opening cases. Fresh recognition remains separate.
