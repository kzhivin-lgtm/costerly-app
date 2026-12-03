# Zero-cost Estimation on V5.11, Wooden Heart

Work 3.17.4.21, diagnostic objective completed on 3 December 2026. Priority P1.
Remote main d7feb209 and branch 3080fb6c checked before assignment. No .21 in
local notes or either remote commit's notes. Same 3.17.4 block, previous work .20.
Scope: inspect persisted production evidence and offline deterministic replays.
No runtime edits, new model calls, production writes, commits or deploys.
Production remains owner-requested V5.11 rollback; full accepted checkpoint V5.4
is unchanged. A successful repair or correctly priced estimate is not claimed.

## Persisted result

Company 080, Wooden-heart. Source furniture_corr.pdf, one detected object,
object-001 Reception counter. This is the office joinery composition, distinct
from furniture_2_corr.pdf (one wardrobe incorrectly split into two objects).

- Run: run_49d6a0c5881e4a0680a480a7f6be8216.
- Estimate: run_49d6a0c5881e4a0680a480a7f6be8216_estimate_20261203193350.
- Source SHA256: 14114e33885e8b378d0a95a46d3ec92d172f74fb5d3454c2c24c58922afac07e.
- Estimate created 19:35:12 UTC (21:35:12 Israel); object updated 19:37:17 UTC.
- Server build: labor-v5.11-b20261203164806-rollback-from-v5.14.
- Object status review_required, progress material_plan_needs_review, total 0.
- Parts Check event succeeded, but its object status is gaps_found: 0 blocks,
  0 parts. source_coverage is reviewed_with_open_findings, not complete coverage.
- Material plan needs_review / cb_parts_review_required. Demand 0, candidates 0,
  material lines 0. This does not establish a missing Company Catalog price.
- Saved cost summary: materials_batch 0, labor hours 0, labor cost 0, overhead 0,
  total 0, partial true. previous_totals were null before full-cost aggregation.
  The only estimate line is the full-cost diagnostic row, not a material charge.

## Earliest supported cause: native geometry is filtered out

[verified] Source has 3431 drawing paths. The source capability is not image-only.
Native PDF text extraction returns only 44 characters, but persisted OCR and
vision responses contain readable Hebrew and dimensions. Labels for drawers,
base depths 35/45 cm, top depths 36/46 cm, and main/return dimensions reach the
understanding stage. A blanket Hebrew-reading failure is rejected. Accuracy of
all individual model interpretations is not established: one shelf description
incorrectly says MDF and a return dimension is inconsistent in prose.

[verified] tools/estimation_native_islands.py:226-229 keeps only black segments
whose raw PDF stroke width is at least .65 points. The front crop has 2623
black segments; only 8 pass. Its discarded widths are .48 (168 segments), .36
(894), .24 (1348), and hairline 0 (205). The surviving 8 produce 2 contours.
The top crop has 761 black segments, all below .65, so it produces 0 contours.

Controlled offline experiment: hold source, crop, color, snapping (.75), minimum
area (500) and polygon processing fixed; vary only stroke threshold .65 -> .24.
Front yields 27 contours from 2418 segments instead of 2 from 8; top yields 2
from 761 instead of 0. Recovered front boxes include the four stacked drawer
leaves and door leaves visible in the original crop. This confirms the filter
removes relevant geometry. It does not validate every recovered contour or a
complete estimate. A global lowering to .24 is not an approved production fix;
false contours, annotation outlines and other accepted sources need validation.

## Additional broken handoff: observed faces cannot become native blocks

[verified] Front model returns 11 semantic observations (4 drawers, 7 doors), all
candidate_id null. These are model observations, not verified physical totals.
The seven-door count may include the refrigerator opening; do not adopt it as a
benchmark without source adjudication.

All returned bbox_px arrays have the pattern [x,y,width,height], e.g.
[144,663,75,55]. bind_source_front / bind_visual_roles interpret arrays as
[left,top,right,bottom], reject all 11, and replace coordinates with null.
The prompt asks for a tight pixel box without an explicit array schema while
its contour inventory explicitly uses left,top,width,height. This ambiguity is
supported by source and response, not a claim about the model's internal reasoning.
Three of six separate component-review boxes also exceed the 0..1000 coordinate
range, producing invalid_source_target_coordinates.

[verified] build_report in tools/probe_cb_block_boundaries.py:443-460 requires
candidate_id to exist in the native contour map. All 11 null IDs are unbound,
even if bbox syntax is made valid. native_locator skips objects with no blocks;
raster_locator handles a supported axonometric extension, not a general fallback
for this orthographic cabinet with no source-grounded blocks. No block or part
is created. Printed-dimension inventories are empty at this downstream stage,
even though dimensions were read earlier by OCR/vision.

Offline replay uses saved provider responses only, socket connections blocked.
Baseline reproduces gaps_found / 0 blocks / 0 parts. Counterfactual changes only
the front response representation to explicit {x,y,w,h}, supported by the existing
binder, with the same numeric values and roles. All 11 boxes become syntactically
valid, but IDs remain null; planner still yields 0 blocks / 0 parts. Therefore
coordinate normalization alone is insufficient. These boxes are not claimed to
be geometrically accurate after conversion.

Replay native source-audit hash exactly matches production:
ecc171456cad9d8470affbbb748592dd4d377ad50c9d08759b9b3ea08288711e.
Three of four effective request fingerprints match. The front request does not;
its historical byte difference is unknown. Replayed response binding and native
geometry are independently checked, but do not call this a byte-exact four-request
production replay. No new model completion or paid end-to-end run was made.

## Why a technical success becomes a numeric zero

[verified] The request succeeds as an operation but records open coverage issues.
calculate_cb_materials has no source parts to turn into demand. It preserves a
needs_review plan. apply_material_plan_allocations can initially leave totals
null for the unpriced checked object. Later full-cost aggregation accepts the
presence of a Parts Check record as a planned basis, sums empty projected
materials to 0, receives partial labor with 0 hours, and apportions overhead over
0 hours. _full_cost_summary preserves partial=true but also calculates numeric
self_cost_total=0. _recalculate_object_estimate_totals then persists that value.
The database confirms this transition through previous_totals null in the saved
summary. The exact user click invoking the recalculation is not established.

This is not a correctly completed zero-cost estimate. It is an uncomputed object
being represented by a zero amount, despite the internal review/partial flags.

## Release attribution and correction of earlier assessment

[verified] Six implicated files have identical Git blobs in original V5.11
5fec2628 and V5.14 62613905: native extraction, visual-front prompt/binder,
V8.3 pipeline, native block planner, locators, and cost aggregation. The same
furniture_corr source on V5.14, run_5e93d93f938145c881a88a062048afda, also has
zero total with review_required. The earlier .20 assessment based on status
alone was incomplete: reaching review_required did not establish useful pricing.
There is no established V5.14-specific cause for this zero incident. This finding
does not erase the separate earlier exceptions and Supabase 503 diagnosis.

## Proposed next work, not approved for implementation

1. Repair source-grounded geometry coverage before pricing: make native evidence
   admission work for this PDF's legitimate thin CAD lines, preserve accepted
   sources, and specify the route for observed faces without native IDs. Align
   coordinate schemas across prompt, response, binder and audit. Do not guess
   parts from prose or invent IDs to force success. Any new route or core behavior
   change requires owner approval under AGENTS section 5.
2. Separate an uncomputed object from a real zero cost in the existing result
   contract. Agree the product behavior before UI changes; do not add unrequested
   banners, weaken review checks, or hide the geometry defect with a warning.
3. Verify against this exact file and furniture_2_corr's one-object identity,
   then run a fresh approved end-to-end calculation and accepted-source regressions.
   The .24 experiment and coordinate-only replay are diagnostics, not acceptance.

Local evidence root:
/Users/qb/Documents/ChatGPT/Costerly/.artifact-work/estimation-zero-080-20261203.
Key files: latest-pipeline-records.json, inputs.json, parts-check.json,
ocr-result.json, response-front.json, response-island-map.json,
response-v9-front-components.json, replay_zero.py, replay-results.json,
native-filter-audit.json, stroke-filter-counterfactual.json,
failure-path-source-comparison.json and diagnosis-summary.json.
Private production/model payloads stay local. No commit or upload.

## Owner-approved local geometry repair and V5.15 continuation

The owner first approved fixing the stroke-admission cause and checking recovered
geometry, then explicitly approved publishing complete V5.14 plus that fix as
Labor V5.15 (release work3.17.4.22). The earlier diagnosis-only restriction and
withdrawal remain historical; this approval authorizes the stated continuation.
No downstream coordinate/planner/cost change is included.

The .65 threshold was already present in the initial extractor commit88f261dd
on12November2026. No recorded justification or owner agreement was found. Raw
PDF pen thickness was being used as a geometry-admission gate. Remove only that
condition, admit black native strokes at every weight including true hairlines,
and retain the established closed-face, crop and area checks.

Actual patched extract_islands, network blocked, preserves source hashes and
finds27front contours/2plan contours in furniture_corr (10.189s). Overlays confirm
closed boundaries of four drawers, door leaves and plan footprints. These are
27candidate contours, not27verified material parts. furniture_2_corr yields10/36
contours in1.436s; its separate Detection identity issue is unchanged. Lev2
accepted control yields14/0/31/24 contours in0.261s; its full view records, including
IDs, polygons and arrow/X-mark bindings, exactly match the frozen baseline.

Fifteen generated-PDF tests cover seven stroke weights, actual0w hairlines, two
page scales, open dimension lines, nonblack strokes and minimum area. Together
with existing arrow/front/orthographic/runtime checks42passed. No successful
fresh model recognition or fully priced estimate is claimed. New geometry changes
the model input, so old responses are not evidence of fresh recognition.

Evidence in the existing local root: compare_stroke_admission.py,
all-black-admission-comparison.json, verify_geometry_fix.py,
geometry-fix-verification.json, geometry-fix-furniture_corr overlays/packet,
geometry-fix-furniture_2_corr and geometry-fix-Lev2_control. Release evidence and
publication state are recorded separately in the V5.15 protocol.
