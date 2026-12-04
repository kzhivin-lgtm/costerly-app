# Labor V5.18: owner run, shelf, materials and processing

4December2026. Diagnostic-only iteration. Runtime/main5b0c7c069d8b925ced9887a840b34f7c08a3ec3d, records branch39c097f0 independently confirmed on GitHub. No runtime, catalog, company settings, estimate or deployment writes. No new model calls. Existing .25-.28 remain the physical/source/material-completeness outcomes. New approved user outcomes .31 handles benchmark and .32 Sheet Processing simplification are pending implementation, no release number assigned.

## Assessment and exact evidence

[verified] The execution criterion is met: Detection and Parts Check complete. The completeness/correctness criterion is only partially met: the upper shelf now exists, but lighting/groove/radius, stock compatibility and facade finish remain incomplete. The price must not be treated as a complete quote.

Exact screenshot route /o/5f7o87BRPZST resolves to company080 Wooden Heart, run_bdd05b21b964478f90a914d5adfc166f, estimate run_bdd05b21b964478f90a914d5adfc166f_estimate_20261204112841, object-001. Source furniture_corr.pdf. Execution4December11:28–11:31UTC (13:28–13:31Israel). One locked commercial object,52Parts rows. Saved cost self-cost6217.55exVAT,7336.71includingVAT; review_required, partial=true. Source inventory verified=false, source coverage reviewed_with_open_findings. Build is labor-v5.18-b20261204103312-names-components-laminated-plywood.

Hash-verified saved Parts Check b81fa761a0be90b3e252dd6bbd5e1f19581708becf217db30a395d28b7687332. Source PDF14114e33885e8b378d0a95a46d3ec92d172f74fb5d3454c2c24c58922afac07e equals the visually reviewed local original. All GET receipts, original model responses, source page/crops and narrow causal replays are retained under .artifact-work/labor-v5.18-owner-audit in the Documents workspace. A first report lookup mistakenly filtered batch event by object_id; the event has object_id=NULL. Saved records were reused and the report was located by estimate_id, not by issuing another run.

## Shelf and source lighting

[verified] fixed_open_shelf now exists as source-component-2a9c0e853988f92b97e8, qty1,1900×200mm. Its30mm thickness is a construction assumption. Source-component audit bound,4/4observations represented, no corrective call/rejection. This establishes physical recovery, not all downstream operations.

[verified] Source says a butcher shelf with a groove for integrated lighting and a rounded right corner R20cm. Understanding retains these requirements. Groove requirement req-ac9a3eafa95a2c35de14 has roles fixed_open_shelf + led_strip_run; the following OCR block req-ac5ced33645a2660348f contains the continuation תאורה מובנה. Both end unresolved/scope_or_alternative_requires_adjudication. No lighting fixture/strip/profile/driver is present in the actual material plan. The drawing specifies built-in lighting, not a detailed LED electrical specification.

[verified] Earliest supported application failure: apply_source_requirements requires a unique existing physical part for EACH role, including a led_strip_run that the later handler would have to create. That guard prevents entering the shelf-light handler. A second independent failure is line-local matching: b0013 ends with עבור גוף, while תאורה is in b0014; the handler tests the individual quote for תאור/lighting and misses the combined phrase. A bounded2×2causal experiment used only the actual saved shelf/requirements: original roles or original fragmented quote creates no fixture; uniquely binding to the existing shelf AND joining the two actual adjacent source fragments reaches light_fixture creation. This is a diagnostic counterfactual, not an approved rewrite of source refs/roles or a runtime fix. A proposed missing-identity cause was rejected: actual shelf already has instance_ref and adding it has no effect. Rejected experiment evidence is retained.

[verified] R20 is retained as a manufacturing requirement, but solid_wood recipe profile=false, unsupported_geometry=false; saved operations have no radius or lighting-groove step. The source is recognized but not translated into performed/priced work. A source requirement being retained_on_parts does not prove execution.

Proposed coherent repair for .25-.27: preserve connected multi-block evidence spans; bind the existing carrier independently from new components produced by its operation; generate explicit attached lighting demand and manufacturing features from source-bound semantics; retain unresolved type/price through the existing review mechanism; feed the same physical features to Parts, Demand and Labor. Keep strict ownership/source checks, no filename special case, no extra unconditional model loop or UI notice.

## Hebrew material, Oak and incompatible stock

[verified] הפלטה העליונה והמדף: בוצ'ר means “upper plate and shelf: butcher block”. It describes the material for both physical elements, not an extra unknown product. Oak means oak timber. The source specifies butcher construction, not oak species or a lacquer finish. Ready purchased panel versus manufacture from boards is a production assumption, not an explicit procurement instruction in that phrase.

- Shelf cb-material-010: ready_panel recipe present,1900×200,0.38m²,30mm assumption. No compatible30mm reference remains, species is unresolved; global fixed200ILS/sheet allowance is applied, with generic2440×1220format. Raw Hebrew source text leaks into the display label. It represents the shelf, not duplicate purchased material for all worktops.
- Worktop cb-material-008/-009: source surfaces1900×460 and1110×360mm. Gross rectangle areas0.874+0.3996=1.2736m² are correct for the accepted dimensions. Parts retain an aggregate3010×460box used by Solid Wood/Coating instead of consuming the same separate surfaces.
- Worktop material demands lack solid_wood_recipe. Consequently reference_stock_context does not enforce ready-panel thickness compatibility. Live timber Pricing Key is species-only; default16e394d6 adds oak/secondary_thickness_mm20 despite source specification thickness_mm30. It selects Oak20mm edge-glued,2×1000×1000 sheets at675ILS=1350ILS.
- A narrow exact-data replay reproduced both paths. Propagating only the already derivable ready-panel recipe into worktop facts excludes the wrong20mm candidate. Shelf uses that filter already and falls back to A. This isolates inconsistent stock semantics, not a need to loosen the resolver.
-1900mm cannot fit a1000mm stock length without an explicitly planned joint. Purchasing by area alone did not establish a valid cutting plan; no such joint work is priced.
- Visual source dimension chains show4cm thickness across the upper worktop. Runtime did not bind it and used30mm. The component API supports thickness, but this response supplied only length/width. The image-thickness validator additionally demands a lexical thickness label, which is a limitation for graphical dimension chains. Fix source dimension-role binding, not a silent40mm constant.

Proposed .26-.28 work: one source-backed stock form/thickness/physical-surface description consumed consistently by Resolver, purchasing, Solid Wood and Coating; dimensions restrict purchasable stock even when not part of the commercial Pricing Key; consistent ready-panel quantity/unit; canonical English display, raw Hebrew remains evidence. Defaults remain labeled assumptions and cannot contradict a proved source dimension.

## Panels and facade finish

[verified] Four drawers, two inner shelves per modeled cabinet and450/350mm body depths are present. This is not full panel acceptance. Right moving facade C20 became90×760mm, while the source labels the moving bays360mm. C19 is360×760. The exact earlier scaling/anchor mechanism for90mm remains unknown, no repair inferred just from total counts. The right cabinet body width/door bay/fixed panel require closure against the same dimension chain.

[verified] Source finish גמר הנגרות: אקרילי של בלורן או שווה ערך is retained on front parts, but the demand contains only Laminated plywood17mm two-sided. No acrylic finish/layer/service is priced. Plywood may be a substrate; it does not discharge the explicitly specified acrylic facade finish. This remains .25/.27/.28, not a justification to change all body stock again. Linen interior decor is also a source requirement, not an assumed timber species.

## Labor, Coating and machinery

[verified] Live company machinery: wood_cnc_router=not_in_house, wood_panel_saw=in_house, wood_edge_bander=in_house, finish_wet_spray_booth=not_in_house. Offline exact-data calculate_sheet_processing reproduces route panel_saw. In-house is applicable for saw/manual-drilling/edging; it does not claim a CNC exists.

[verified] Solid Wood1.5838125active person-hours concerns one ready shelf and an aggregate worktop, not all32carcass sheet pieces. Ready-panel route includes selection/control, final sizing and handling; no board machining/glue-up.25min selection/control is a provisional20min×1.25planning norm per physical item. Two batch keys also differ by JSON30 versus30.0; that batching identity is not normalized. Timings are not measured workshop production results.

[verified] Saved17.0697h total is7.4025sheet processing +1.5838solid wood +5.4167assembly/hardware +2.6667preparation/packing. It excludes unpriced coating, lighting/groove/radius; full job duration is not established. Solid wood40mm thickness and actual stock dimensions must be resolved before accepting those hours.

[verified] Lacquer is wood_lacquer_default for butcher shelf/worktop, not a source requirement. Coating area3.8634m² uses the aggregate worktop rectangle. Saved material rate22ILS/m² gives84.99ILS lacquer, consumables10ILS/m² gives38.63ILS. Coating batch route not_in_house, hours=NULL, total work metrics=NULL because no wet-spray booth; this is an unpriced external operation, not a zero-cost coating. A supplier-inclusive coating quote must replace only its included costs, preserving other costs and avoiding duplicate paint/material labor.

## Handle price research and next UI requirement

[verified]8Edge handles at200ILS each are not a supplier quote. material_engine_adapter._ASSUMPTION_ALLOWANCE_ILS is a global fixed200ILS allowance; no compatible Company/Israel candidate was available. It accounts for1600ILS here. Source אופן פתיחה: ידית רוכבת correctly supports an edge-mounted handle.

Observed4December2026 primary shop examples:
- Saiktiv profile128mm white/black31ILS, RITA128mm45ILS, RITA64mm32ILS: https://www.saiktiv.com/kitchen-cabinet-handles-saiktiv
- Yadiot DOMICILE AL50, aluminum rear-mounted,150/200/300mm, listed21–25ILS and current promotion14.70–17.50ILS, VAT included: https://yadiot.com/product/ידית-רוכבת-דגם-al50/
- Pony0372edge handle search listing23ILS; page unavailable to direct open. Do not rely on it as the sole price anchor.

Recommendation, not a national statistical average or applied change: Standard Edge Handle,30ILS/piece excludingVAT as an editable estimating benchmark, compatible company quote first.8pieces=240ILS rather than1600ILS. No invented length/species/brand. Exact long/designer/fridge handles require their own compatible offer. Supplier retail examples and the proposed exVAT benchmark are distinguished; no claim that every source page explicitly states VAT.

Owner requests the next UI: Sheet Processing opens to mutually exclusive In-house / Subcontractor choices; Elements stays. Remove the visible comparison overload and Subcontractor sheet rates table; applicable in-house breakdown may stay nested. The selected route must persist and affect Object/Project/PDF consistently. A stock-inclusive subcontractor package replaces its included sheet stock/cutting/edging and internal work only. Hardware, lighting, unrelated solid wood, assembly and other items remain. Current UI only compares routes, it is not already this manual persisted selector. Functional change needs the normal full scenario matrix and a separate authorized publication; none applied in this diagnostic iteration.

Priority: complete physical shelf features and finish/dimension propagation first (.25-.28), then compatible stock/defaults and handle benchmark(.31), then the requested compact route UI(.32). These are general pipeline contracts, not furniture-specific patches. Existing V5.18 runtime and rollbackV5.17 remain untouched. Full accepted product checkpointV5.4 is not superseded by this owner review.

## Owner scope clarification after the proposal

4December2026. The owner requires universal handling through the existing pipeline, for a shelf, wall cabinet or any other recognized item. All item-owned OCR remains evidence; distinct requirements must keep their physical owner and connected source spans. No wholesale rebuild, replacement engine or parallel requirement system is authorized. Correct supported omissions only and preserve the previously working control set.

Dimension checks already exist (source/frame/unit binding, projection/calibration, typed dimensions and component/parts coverage). The coverage helper marks populated dimensions represented; it does not by itself establish agreement with each printed panel dimension. The90mm right facade is a verified mismatch, while its exact upstream cause remains unknown. Diagnose the existing binding/projection first rather than adding a new geometry pipeline.

The owner explicitly approves30ILS/piece as the ordinary handle fallback and repeats the Sheet Processing simplification. Actual200ILS in this run is the global runtime allowance, not a matched catalog offer. Implement the30ILS handle-family exception with exact company prices still first, keeping unrelated allowances intact. No runtime or catalog edits were made in this clarification-only answer.
