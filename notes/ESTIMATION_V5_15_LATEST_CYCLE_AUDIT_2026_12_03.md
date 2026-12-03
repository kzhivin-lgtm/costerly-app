# V5.15 latest cycle: dimensions, material duplicates and Hebrew context

Work 3.17.4.23, diagnostic objective completed, priority P1. Owner requested
analysis of the latest incomplete cycle and duplicate material rows, then added
an explicit Hebrew-context audit. No repair, new model call or deployment was
requested. Before numbering, remote main ec988a08 / branch47bc461c and local/
remote notes were checked: .22 latest distinct objective, .23 free, same block.
Production and accepted checkpoint V5.4 remain unchanged. No runtime edits,
production writes, commits, new AI calls or deploys were performed in this audit.

## Assessment and exact evidence

[verified] Stroke-admission repair meets its narrow geometry criterion; full
physical calculation, row aggregation and semantic-context use do not meet the
product criterion on this run. Do not call nonzero total successful costing.

Company080 Wooden-heart. Source furniture_corr.pdf, one object Base cabinets.
Run run_6d2f4190f2d14173bed23777e14cd9ec.
Estimate run_6d2f4190f2d14173bed23777e14cd9ec_estimate_20261203203550.
Created20:36:07UTC /22:36:07Israel,3December2026.
Build labor-v5.15-b20261203201653-restored-v5.14-thin-cad-geometry.
Source SHA25614114e33885e8b378d0a95a46d3ec92d172f74fb5d3454c2c24c58922afac07e.
Parts report SHA256378573a1cd61982035e1692c0117c1c0436aa8ccc8c17dda6dc1ec3dd0c3d298,
read with the existing company-bound integrity-checked loader.

Parts Check succeeds as an operation but has gaps_found / reviewed_with_open_findings.
It contains2blocks, both dimensions_pending, and37part rows. Every length/width
field is null, including all33non-slide rows; four slide rows are count-based
hardware and do not need sheet area. These are preliminary generated part rows,
not37dimensioned manufacturing pieces. Inventory has19dimensions_pending,
5identity_pending and3ownership_pending findings, plus unassigned sheet findings.

Plan: needs_review, material_geometry_required and cb_parts_review_required.
One costable demand,24catalog candidates, six unresolved material requirements.
Only runners are selected/priced: four pairs,8physical runners,320ILS. Sheet
materials and worktop have no area/quantity and no cost. Full saved summary:
materials339.20 (320+16consumables+3.20packaging), partial labor348.96 /5.5833h,
overhead203.22, net891.38, VAT160.45, total1051.83, partial=true. This is an
incomplete cost basis, not a fully calculated object or a catalog-price absence.

## Why dimensions did not resolve

[verified] The normal Detection dimension inventory has zero occurrences for
the two owned views. Its separate coordinate OCR audit supplies5labels on the
front and2on the plan, including1900/760/450mm values. Thus some numbers were
read and passed to Geometry. Dimension units in the ordinary Detection inventory
remain unknown; the separate coordinate audit carries cm normalization.

Actual offline replay of saved provider responses reproduces2blocks/37part rows
and the production native source-audit hash
c715eb10febc73edbeb800f827912a1d407fdf7394f6cc0fcaab584014d52928.
Three of five request fingerprints match; front and front-role-review differ.
Do not claim a byte-exact five-request replay. No new provider request was made.
The final physical failure and source geometry match independently.

Instrumentation of tools/estimation_block_geometry.py::printed_spans on the
actual saved view frames and OCR inventory gives0arrow tips,0candidate dimension
spans,0bound dimensions, for both the ordinary per-path and fragmented same-style
routes. In contrast to the repaired contour extractor, this step requires
opposed sloping legs forming arrowheads at dimension endpoints (arrow_tips),
then a continuous dimension span between such tips (path_spans).

[verified] The source uses architectural diagonal tick marks at dimension ends.
Those are not V-shaped arrowheads; no supported endpoint pair is found. Numeric
labels therefore never become physical scales/envelopes, even though contour
and OCR evidence exists. No local OCR fallback is configured on this production
route (dimension_reader=None). Free-form model prose mentioning1800/1100/450mm
is not silently used as source-bound Geometry, correctly avoiding invented sizes.
The repair should support actual dimension notation with source witnesses and
units, not copy dimensions from descriptive prose or relax all matching guards.
It must also check numeric OCR coverage, which currently contains only7labels.

## Hebrew: OCR succeeds, requirements do not survive into costing

[verified] The full original page was visually compared with OCR. All substantive
clauses below are present in the saved OCR and frozen input evidence (20blocks).
This rejects a blanket inability to read Hebrew on this document. It does not
establish performance on all Hebrew drawings.

| Source requirement | OCR | Actual downstream result |
| --- | --- | --- |
| אקרילי של בלורן או שווה ערך, light acrylic finish | Present | Understanding says finish not explicitly specified/unclear; no bound acrylic finish requirement |
| הפלטה העליונה והמדף: בוצ'ר, worktop and shelf material | Present | Main worktop material has no resolved family; generic board assumptions replace missing source identity |
| בתוך כל הארונות: 2 מדפים בגבהים זהים, two equally spaced shelves inside each cabinet | Present | No internal fixed-shelf part rows generated |
| אופן פתיחה: ידית רוכבת, stated handle type | Present | Front component pass labels four leaves door_without_handle; no handle part rows |
| פנים הארונות: פשתן, cabinet-interior linen decor | Present | No role-bound interior decor requirement; the word must not be blindly treated as textile |
| Shelf rounded at right, against column at left, groove for built-in lighting | Present | Described/read in some passes, but lighting remains view_ownership_pending and no lighting part/demand is generated |

Source depth callouts35/45cm and upper panel36/46cm are read in component evidence.
Semantic errors also exist: Island Map calls מקום עבור מקרר משרדי a mobile
air-conditioning space, although it means office refrigerator. Other passes
identify the refrigerator correctly; no claim that an air-conditioner was priced.
C21 is first called a door, then reclassified as fixed surface with the reason
labeled cabinet side filler. Whether that last leaf is correctly classified needs
separate source adjudication, do not adopt its count as an accepted benchmark.

[verified] The earliest context loss is in classify_islands, not OCR storage.
It filters all frozen OCR text into a narrow material_notes allowlist. Rebuilding
its actual text context yields material_notes={} and none of the six tested
Hebrew clause fragments. The input contains the clauses; the compiled context
drops them. Some Hebrew material taxonomy exists: בוצ'ר / בוצ׳ר / בוצר is
recognized as solid timber. But this family is not admitted by the narrow board
allowlist unless the separate explicit-solid-wood predicate passes; it returns
false for those expressions and for English butcher block too. This is partly a
language-independent contract gap, not simply missing Hebrew aliases. The stock
note reader also expects restricted English/Russian role + material syntax.

The later independent full-sheet pass does see the whole page image, but emits
physical findings/boxes, not a general role-bound schedule of manufacturing
requirements. It reads a lighting callout yet leaves it unassigned; it does not
recover the missing two-shelves/finish/handle requirements. Thus do not say no
model ever saw the Hebrew text. The failure is preserving and applying it across
stages, alongside individual model interpretation mistakes.

## Material duplicates, latest and old cycles

[verified] Latest projection contains four identical MFC / LDSP17mm rows with
null quantities/costs. Their fact requirements represent carcass, visible-front,
visible-body and internal stock, all with the same assumed17mm family/spec.
_object_detail_material_rows appends each unpriced requirement separately;
there is no semantic aggregation at this branch. It also discards requirement
identity from these projected rows, causing the four rows to share one generated
purchase-scope token.17mm and MFC are construction assumptions, not declarations
from this source. This is not a fourfold financial charge in this run: all four
are unpriced. Front/body independence remains a distinct accepted behavior.

[verified] A deeper defect is reproduced on old Lev2 run_768c6d38d52d4669af9980a28fbf7cfd
and its restored revision run_revision_f0050537c12049fea5e194c57607bf37, independent
of Front Panels. Two non-front groups point at the same MFC17 stock2400x1220.
One owns only B05:carcass_side:001, but the actual allocation for that part uses
CNC stock2800x2070. In sheet_panel_controls, saved groups are rebound to the
first basket matching either their exact part demand or a shared requirement ID.
The broad requirement fallback selects the earlier normal basket, which does
not contain this part. sheet_rows then matches allocations with the same broad
OR, so the two scope projections overlap27demand IDs.

Controlled local experiment: set only that group's saved key to the correct
CNC basket. The unchanged function overwrites it with the wrong normal basket.
Remove only the broad requirement fallback from that diagnostic input (empty its
requirement_ids while preserving exact part IDs): binding stays on the correct
CNC basket. No production plan or code was changed. The exact historical write
which first persisted the wrong key in these old snapshots remains unknown.

Normal basket physical demand19.810964m2 is displayed as16.360070+19.810964 =
36.171034m2. Its purchase remains8sheets, and displayed costs1070.48+1296.28 =
2366.76 match the basket total2366.76. Thus inflated displayed consumption and
incorrect splitting are confirmed; a doubled final charge is not established.
The third same-name row is a genuinely different physical format2800x2070,
3.1434m2,1sheet585.63. Do not merge it by text label with2400x1220 stock.

Function AST comparisons: unpriced-row projection and saved-group rebinding are
identical inV5.11/V5.14/V5.15. sheet_rows differs11->14 only by whole-sheet
assignment/manual-state projection, and is identical14->15. The implicated group
matching is not introduced by theV5.15 stroke repair. Old snapshots are projected
through the current renderer, so the bug is visible on old data without new
recognition. Historical Adda front/body duplication remains separately allowed.

## Proposed priorities, not approved implementation

1. Physical geometry: support source dimension endpoints/ticks and verified units,
   then ensure both cabinet envelopes and non-hardware parts receive real sizes.
   Recheck the exact source and accepted controls without new arbitrary pen gates.
2. Context: carry the existing frozen OCR declarations with source refs, role,
   material/finish/count/operation and ownership into the relevant existing stages.
   Preserve uncertain substrate identity, do not translate away provenance or
   infer product family from a lone word. Require all source clauses accounted for.
3. Aggregation: first fix part-to-basket identity and disjoint scope allocations,
   then consolidate genuinely identical material within the existing semantic
   scope. Preserve Front Panels separation, distinct stock formats, manual
   controls, whole purchases, area totals and cents. Handle unpriced rows and IDs.

No new version/work block or repair number is assigned by this diagnosis.
Owner's V5.15 full-cycle acceptance is unsuccessful on this source; narrow
geometry recovery remains verified. The next action requires approval of a
coherent repair scope, not another unmeasured deployment.

Local evidence root:
/Users/qb/Documents/ChatGPT/Costerly/.artifact-work/estimation-v5.15-latest-cycle-20261203.
Key files: latest-records.json, older-records.json, parts-check.json,
detection-context.json, replay_latest.py, offline-replay-receipt.json,
offline-replay/block-geometry.json, material-projections.json,
dimension-binding-audit.json, island-map-text-context.json,
hebrew-context-audit.json, old-stock-group-binding-audit.json,
diagnosis-summary.json. Private source/model/production snapshots stay local.

## Owner direction: systemic product redesign proposal

The owner rejected a sequence of fixes tailored to individual files and requested
a systematic product restructure for reliable operation. Hebrew is the primary
input language for MVP, pilots and initial customers. This is approval to prepare
the target design, not approval to rewrite runtime, schema, prompts or publish.
The preceding diagnosis remains evidence, while its three-fix roadmap is
superseded as the proposed implementation sequence. No new work/block/release
number is assigned before scope and numbering are agreed.

Proposed product criterion: a usable automatic preliminary estimate of the whole
commercial item, with source requirements preserved, coherent construction and
traceable assumptions. Preserve the established approximate-estimate principle:
Company Catalog / Israel Reference / Assumption Fallback and construction norms
may complete unknowns, but assumptions cannot masquerade as source facts. No new
customer-approval flow, mandatory UI notice or proposal-blocking policy is implied.

Target design for agreement:

1. Extend the existing immutable source package and contracts to retain source
   text/image evidence and interpreted requirements, including global/local
   applicability, quantities, conditions, exclusions and conflicts. Source quotes
   remain in their original language with page/region refs. Every significant
   clause receives an accounted-for disposition; a narrow material keyword filter
   cannot delete it. Full source evidence is stored once; bounded relevant
   requirements are supplied to stages, not the full OCR repeated per object.
2. One canonical item model separates commercial objects, assemblies, physical
   parts and view appearances. Structure, dimensions, material layers, finish,
   fittings and manufacturing operations use explicit links. Source, derivation,
   versioned construction assumption, unknown, not-applicable and actual zero
   are distinct value states. Geometry supports document capabilities and
   notation classes, rather than one line weight/arrowhead/exporter convention.
3. Material needs, material specifications and purchasable offers/formats are
   different identities. Each demand component is allocated without overlap;
   legitimate core/veneer/edge/finish layers remain separate needs. Consolidate
   compatible needs within accepted semantic scopes while retaining Front Panels,
   stock formats, manual edits and shared project buying. Model output never
   chooses final catalog prices or performs financial arithmetic.
4. The same canonical model feeds material purchasing, manufacturing/Labor,
   overhead and one saved financial basis consumed by UI and PDF/XLS. Existing
   deterministic engines and historical issued snapshots are preserved unless
   a specific reviewed replacement is justified. Version the interpretation/
   construction basis; migrate through the current system, not a parallel product.
5. Hebrew support includes quantifiers and applicability, abbreviations/units,
   punctuation variants and mixed Hebrew/Latin/SKU text. Material vs finish vs
   decor is resolved from role/context, not literal translation (for example
   cabinet-interior פשתן is decor, not necessarily textile). A bounded Hebrew
   lexicon shares canonical domain IDs with other languages. Vendor/model
   selection follows measured Hebrew benchmarks, not assumptions about language
   ability. Full UI/proposal translation is a separate scope decision; correct
   preservation/display of original Hebrew data is required regardless.
6. Acceptance is end-to-end source coverage and engineering/financial correctness
   on representative independent sources and human-reviewed expected models.
   Check requirement application, construction, dimension/unit consistency,
   demand completeness, disjoint allocations, purchase/price reconciliation and
   equivalent Hebrew/English/Russian briefs. Vary pen weight, page scale, layout
   and source format without changing meaning. Judge model uncertainty separately
   from exact deterministic arithmetic; a passed JSON validator or contour count
   does not prove a correct estimate. Preserve existing UI contracts and freshness.

Recommended transition: agree this product/contract model and benchmark first;
then implement the shared interpretation/requirements and coherent item model;
then adapt existing geometry/composition, material and financial consumers to it.
Compare old/new behavior offline on saved evidence and run approved fresh cycles
on the representative matrix. Roll out only after measured end-to-end acceptance.
Time, cost, model-call budget and bounded schema limits must be measured and
shared across prompt/normalizer/schema/validator/audit. No duration or new model
choice is promised by this proposal. No runtime or production change was made.

### Mapping the redesign onto the existing implementation

Owner asked for a concise current/proposed/module comparison, not a generic
new-product description. Existing Detection, immutable input/evidence, Parts
Check/Composer, Material Engine, Labor/Overhead and proposal/version systems
already provide the architecture's main layers. The proposed restructure is
primarily the contracts and data flow inside Estimation. Start at the saved
input/requirements contract, not by rebuilding Detection. Detection retains
commercial identity/view membership/quantity/source evidence; the known false
wardrobe split is a separate defect in that responsibility. The inspected latest
run already supplies the original file, full relevant OCR and one locked object.

Change map: classify_islands/probe_estimation_v8_3 for source requirements and
applicability; estimation_block_geometry for source-bound dimensions/notation;
estimation_geometry_parts and estimation_cb_geometry_parts for applying those
requirements to a coherent construction with versioned assumptions;
estimation_cb_material_demand/estimation_sheet_materials for disjoint demands,
correct stock identity and grouped rows. Feed the same construction into existing
materials/Labor/Overhead and saved financial basis. Preserve the established
engines, catalogs, UI/history and immutable proposals, revising an existing
calculator only if its own contract is shown insufficient. No implementation
or version/block assignment follows from this planning clarification.

### Terminology layer, proposal requested by owner

Owner asked whether a Hebrew terminology dictionary with analogies, abbreviations
and spelling variants is justified. Recommendation: yes, extend and unify the
existing taxonomy/alias normalization, do not create a competing material
classification or price-selection pipeline. Existing price_source_taxonomy.py
already includes Hebrew plywood, edge-band, butcher and unit variants.

Proposed entries contain canonical domain concept/type, original Hebrew aliases
and abbreviations, contextual meanings/ambiguities, examples and counterexamples,
optional English/Russian equivalents and provenance/version. General vocabulary
and supplier/company-specific aliases retain appropriate scope. Normalize terms
into shared concepts; keep catalog selection in Resolver/Engine.

This layer assists the ordinary Estimation interpretation and catalog matching.
Phrase-level quantities, applicability and exclusions remain interpreted into
structured requirements, not replaced by word substitution. Unknown terms and
source clauses are retained for contextual interpretation, never discarded by
a dictionary allowlist. No separate model call per term is proposed.

Start by inventorying/reusing current aliases, then broaden construction, finish,
hardware, operations and units; test actual Hebrew clauses plus spelling variants
and contextual counterexamples. Changes are proposals within the pending systemic
redesign, not approved runtime/schema implementation or a new work/block.
