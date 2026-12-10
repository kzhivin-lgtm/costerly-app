# Costerly AI Project Map

This file explains where code belongs so the project stays understandable.

Estimation 9.4 Parts Check uses the accepted File Review PDF handoff and
publishes a private report from Objects. Work 3.17.4.6 and verification
are recorded in [Estimation 9 Parts Check from Upload](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md).

## Current Labor 7.3 runtime

Labor7.3, work3.17.4.43, [release and fresh owner audits](LABOR_V7_3_NODE_CONTRACT_2026_12_10.md). Production54e018c18c9266f7a91c6dfd574096ddd5333b90, build labor-v7.3-b20261210094720-node-contract. Technical publication/Core/wrapper checks passed; fresh source-quality acceptance failed on Ada geometry and Furniture1 fixed-panel preservation. Shared node/Part identity and labelled/native geometry entry points are recorded in the release note. Current investigation/proposal: [universal contract audit, section10](ESTIMATION_UNIVERSAL_CONTRACT_AUDIT_2026_12_10.md#10-повторный-аудит-labor-73-узкие-шаблоны-и-предложение-изменений). It identifies active recovery/recipe restrictions and proposes changes to the existing pipeline; no new runtime or release is implied. TODO remains authoritative. Previous7.2.6b72bea1b and its block-source work are historical, see [record](LABOR_V7_2_6_BLOCK_SOURCES_2026_12_09.md).

## Detection 9.1 behavior and protected prior checkpoint

Protected previous runtime cf549469, build detection-v9.1-b20261209193727-island-types. Its Detection/OCR behavior is retained unchanged in Labor7.3. Start from the [full handoff](DETECTION_V9_1_FULL_CHAT_HANDOFF_2026_12_09.md) and [checkpoint](DETECTION_V9_1_PRODUCTION_CHECKPOINT_2026_12_09.md); earlier checkpoints below are historical. The shared existing-type guide is agents/prompts/detection_view_type_guidance.md, injected by agents/prompt_loader.py. Mistral dispatch is in agents/mistral_ocr_delivery.py, current deadlines12/60/14seconds, maximum4parallel requests per file. OCR profile/schema is in agents/ocr_contract.py, the pipeline in agents/ocr_rendering.py and use_cases/rfq_processing.py. Six-run timing evidence and unresolved annotation/transport cause are preserved in the9.1record. TODO remains authoritative; no new paid A/B or paused geometry continuation is authorized by a preservation checkpoint.

## Labor 7.1.7 Detection checkpoint

The [accepted HSL baseline](LABOR_V7_1_7_PRODUCTION_CHECKPOINT_2026_12_08.md) records the protected runtime,
per-page evidence and rollback. The page dispatch deadline is selected
in `agents/mistral_ocr_delivery.py`. At that historical7.1.7checkpoint the multipage first
attempt was20seconds. The current9.1runtime uses60seconds, one-page12seconds,
and retry14seconds as described above. Use the archived Registry outputs and object
anchors when verifying the Detection to Estimation handoff.

## Labor 7.1.6 Detection checkpoint

The accepted HSL object counts and known per-page gaps are recorded in the
[Labor 7.1.6 checkpoint](LABOR_V7_1_6_PRODUCTION_CHECKPOINT_2026_12_07.md). The production entry point is
`use_cases/rfq_processing.py`. Page OCR delivery and timing are in
`agents/mistral_ocr_delivery.py`. Local Membership uses the existing
view-reference normalizer in `agents/detection_ordinary_membership.py`.
The archived run inputs, Registry outputs and overlays are kept in the
private checkpoint directory. The [release history](RELEASE_HISTORY.md)
records the published runtime, and [ToDo](TODO.md) tracks follow-ups.

## Private security inspection

Owner-requested initial V3.11 security inspection completed28November2026.
Read-only metadata/code and local synthetic checks, no runtime or access changes.
Private findings and evidence:
/Users/qb/Documents/ChatGPT/Costerly/outputs/labor-v3.11-security-inspection-20261128/report.md.
Owner-approved MVP remediation is published as Labor V3.12; TODO remains the only backlog. This report
is separate from the immutable accepted V3.11 checkpoint and is not published.

## Entry Point

- `app.py` sets Streamlit page config, applies global CSS, initializes state, and routes to screens.
- It should stay small. Business logic does not belong here.

## UI Layer

Release history is maintained only in [Release History](RELEASE_HISTORY.md).
Current UI acceptance and protected behavior are in [UI Guidelines](UI_GUIDELINES.md)
and [the verification procedure](../tests/ui/README.md).

- `screens/` contains one Streamlit screen per file.
- `ui/` contains shared view helpers. Project pricing/documents live in
  `ui/objects_pricing.py`, workflow rendering in `ui/objects_workflow.py`,
  Object presentation in `ui/object_detail_view.py`.
- `styles/` owns CSS. `styles/base.py` defines shared tokens;
  `styles/objects.py` and `styles/object_detail.py` own screen presentation.
- `ui/browser_session.py` owns the tab-scoped Auth storage bridge. Keep it inside
  the hidden Sidebar, outside the main layout. Reads occur during bootstrap;
  browser store/clear commands remain callback-free.
- `state/member_logout.py` adapts the pinned native Streamlit session manager
  for one-shot process-local employee logout, not periodic authorization.
- `use_cases/estimation_progress.py` owns estimation progress receipts.

## Application Layer

The current Labor continuation point is documented in
[`ESTIMATION_LABOR_NEXT_CHAT_HANDOFF_2026_11_14.md`](ESTIMATION_LABOR_NEXT_CHAT_HANDOFF_2026_11_14.md),
historical context. Current continuation is the [Detection9.1handoff](DETECTION_V9_1_FULL_CHAT_HANDOFF_2026_12_09.md); the [LaborV4.11handoff](LABOR_V4_11_FULL_CHAT_HANDOFF_2026_12_01.md) remains historical. Sheet Processing lives in
`use_cases/sheet_processing.py` with the CNC and panel-saw calculators; Block
Assembly lives in `use_cases/block_assembly.py`. Both consume the saved Parts
Check used by Materials. The legacy `labor_engine.py` is not the new runtime
entry point. Existing Part Coating, Management/Overhead and final rollups are implemented.
Remaining Additional Assembly extensions are scoped in ToDo, not an instruction
to rebuild existing stages.

- `use_cases/` contains product flows such as processing an uploaded RFQ.
- `use_cases/rfq_processing.py` runs detection, writes the result to Supabase, and loads File Review data.
- `use_cases/estimation.py` starts object estimation by creating pending estimate records from detected objects.
- `use_cases/machinery.py` owns the 27-code storage catalog, the 16-capability
  Company Profile subset, outsourceable-operation boundary, company/supplier
  validation, Supabase persistence, and the bounded production-context snapshot
  used by future routing.
- A screen calls a use case. It should not call Claude, Supabase, or file parsing directly.

## Domain / Data Layer

- `models/` will define data contracts used by UI, services, validation, and database code.
- `validation/` will validate and normalize external responses before UI uses them.

## External Integrations

- `agents/` contains LLM detection orchestration, prompt loading, and detection schema validation.
- `agents/detection_agent.py` selects the Page 23, Ada, and ordinary
  Detection paths and owns the Registry handoff. The visual fallback shares
  structural admission with the native-graphic Page 23 path.
  `agents/ocr_rendering.py` runs Mistral and local coordinate OCR.
  Coordinate readings are bound after Membership in an audit.
- The
  [V8.4.26 production checkpoint](DETECTION_V8_4_26_PRODUCTION_CHECKPOINT_2026_11_12.md)
  indexes the current rollback tag, owner Uploads, and saved render review.
- The baseline for the ordinary supporting-View experiment is
  `detection-v8.4.22-before-supporting-views-checkpoint-2026-11-11`.
  Its production and replay evidence is indexed in
  `notes/evidence/detection-v8.4.22-before-supporting-views-checkpoint.json`.
- The V8.4.9 local post-cleanup checkpoint is
  `detection-v8.4.9-post-cleanup-checkpoint-2026-11-10`. Its exact replay
  inputs and restore instructions are indexed by
  `notes/evidence/detection-v8.4.9-post-cleanup-checkpoint.json`.
- The regular V8.4.9 production release and full experimental archive are
  indexed by `notes/DETECTION_V8_4_9_PRODUCTION_CHECKPOINT_2026_11_10.md`.
- V8.4.12 adds exact short same-sheet coverage to final Fingerprint
  scoring in `agents/schemas/detection_registry_schema.py`. The release
  and rollback are indexed by
  `notes/DETECTION_V8_4_12_PRODUCTION_CHECKPOINT_2026_11_10.md`.
- V8.4.13 expands ordinary Detection's vertical dimension evidence band
  and lets same-sheet measurement sequences and complementary short
  Fingerprints prove membership. See
  `notes/DETECTION_V8_4_13_DIMENSION_MEMBERSHIP_2026_11_10.md`.
  The same record indexes the November 11 full production checkpoint
  with the 13-object Floor 06 Upload and the render exclusion audit.
- `db/` contains Supabase client and repositories.
- `db/sql/2026_09_24_machinery_foundation.sql` is the additive Machinery schema
  and catalog seed. It does not modify the prototype `company_machines` table.
- `db/sql/2026_09_28_manufacturing_cost_parameters.sql` is the additive,
  Platform Staff-only versioned parameter registry for the demand-driven CNC
  and sheet-laser calculation strategies. It does not affect current Estimation.
- `db/sql/2026_09_28_cnc_estimate_levels.sql` stores append-only explicit CNC
  estimate-level changes for behavioral calibration without estimate cost or
  customer content.
- `db/sql/2026_09_28_reference_catalog_foundation.sql` separates global
  material, operation, and labor-role identities from market-specific evidence,
  prices, and time standards. Israel is the first market; it seeds no estimates.
- `db/sql/2026_09_28_reference_catalog_taxonomy_v1.sql` seeds only controlled
  category, labor-role, and physical-driver identities, with no prices or time
  assumptions.
- `db/sql/2026_09_28_israel_reference_prices_panels_v1.sql` stores the first
  sourced Israeli panel-material identities and candidate offers without
  manufacturing an unsupported market average.
- `db/sql/2026_09_28_israel_reference_prices_hardware_v1.sql` stores exact
  fixed-price Blum hardware observations from an Israeli retailer, preserves
  the VAT evidence, and normalizes candidate prices excluding VAT.
- `db/sql/2026_09_28_israel_reference_prices_metal_v1.sql` stores the first exact
  Israeli galvanized-steel stock-length observation with VAT, cutting, delivery,
  and purchasable-length boundaries preserved.
- `db/sql/2026_09_28_israel_reference_prices_coatings_consumables_v1.sql` stores
  exact varnish, adhesive, solvent, and abrasive package observations while
  blocking normalization where VAT is unresolved.
- `db/sql/2026_09_28_israel_reference_prices_solid_wood_v1.sql` stores exact
  planed-pine sections, OSB sheets, and a glued-pine panel with nominal versus
  actual geometry and VAT-normalized market units.
- `db/sql/2026_09_28_israel_reference_prices_wood_surfaces_v1.sql` stores exact
  Israeli PVC edge-band rolls with decor identity, roll geometry, VAT evidence,
  and normalized linear-metre prices.
- `db/sql/2026_09_28_israel_reference_prices_plastics_v1.sql` stores eight
  clear cast-acrylic thicknesses and keeps raw full-sheet pricing separate from
  cut-to-size laser pricing.
- `notes/ISRAEL_REFERENCE_MASTER_CHECKLIST.md` is the 395-cell material and
  purchased-component coverage denominator used to plan and measure Israel
  source collection.
- `db/sql/2026_09_28_remove_legacy_machining_point_rules.sql` removes the unused
  machining-points table after the runtime read dependency is removed.
- `engine/` will contain estimating/routing logic when we bring that part back.

## Project Notes

- Latest preservation: [Labor V4.3, partial owner acceptance](LABOR_V4_3_PRODUCTION_CHECKPOINT_2026_11_29.md).
  Runtime24f7f019,915 exact files, independent restore1489 checks/four offline
  controls; all available current-chat records and both priorV3.11/V3.12 sealed
  checkpoints included. V3.11 remains fully accepted. Runtime is not redeployed.


- `notes/TODO.md` is the only unfinished-task queue, including the nearest plan.
- `notes/DONE_LOG.md` records completed outcomes and verification/acceptance.
- `notes/RELEASE_HISTORY.md` records versions, runtime SHA and release evidence.
- `notes/LEGACY_WORK_JOURNAL_2026_11_29.md` preserves the pre-reconciliation journals.
- `notes/` also stores detailed architecture contracts and immutable release receipts.
- `notes/WORK_RULES.md` stores working rules for debugging and project changes.
- `notes/AUTH_PASSWORD_RECOVERY_HANDOFF.md` stores the closed 3.8.2 historical
  Auth and password-recovery contract.
- `notes/MACHINERY_FOUNDATION.md` stores the 3.9.1 scenario matrix, catalog
  boundary, routing priority, and verification state.
- `notes/CNC_LASER_COSTING.md` stores the 3.14.1 protected Machinery boundary,
  Admin information architecture, scenario matrix, parameter precedence, and
  staged delivery plan.
- `notes/ISRAEL_REFERENCE_CATALOG.md` stores the 3.15.1 multi-market boundary,
  Israel fallback contract, evidence rules, and staged catalog plan.
- `notes/ISRAEL_REFERENCE_BASELINES_3_15_2.md` stores the active 3.15.2
  checkpoint, protected data, baseline rules, delivery sequence, verification,
  and decision gates.
- `notes/ISRAEL_REFERENCE_READINESS_2026_09_28.md` records the reproducible
  normalized-price and source-depth starting metrics for 3.15.2.
- `notes/ISRAEL_REFERENCE_SOURCE_REGISTER.md` records candidate Israeli market
  sources, their valid use, and evidence gaps before catalog activation.
- `notes/ISRAEL_REFERENCE_COVERAGE.md` tracks every furniture-material domain as
  observed, partial, or missing so common retail items cannot masquerade as a
  complete fallback catalog.
- `notes/LEGAL_CONSENT_VERIFIED_REGISTRATION.md` stores the 3.11.1 Terms,
  Privacy Policy, verified-signup, repeat-acceptance, and production acceptance
  contract.
- `notes/PRICE_CATALOG_UI.md` stores the 3.10.1 material-first Price Lists UI,
  source-library boundary, and scenario matrix.
- `notes/PRICE_SOURCE_AGENT.md` stores the active 3.12.1 extraction contract and
  the accepted `d99a594` Price Lists interaction rollback checkpoint.
- `notes/PRICE_LISTS_REBUILD_3_16_7.md` is the authoritative closed Price Lists
  rebuild contract and historical scope. Current unfinished outcomes live only in TODO.md. `notes/PRICE_LISTS_CHECKPOINT_3_16_7_2026_10_08.md`
  records the owner-accepted Price Sources UI checkpoint, protected behavior,
  and the narrowly deferred performance measurement.
- `notes/OBJECT_QUANTITY_AND_DETAIL_DRAFT_CHECKPOINT_3_15_24_2026_10_03.md`
  stores the canonical quantity, Object Detail draft/Approve architecture,
  rejected component-rerun path, Materials-zeroing root cause, migration, and
  production acceptance matrix for 3.15.24.
- `notes/PROCESSING_FILE_REVIEW_HANDOFF_CHECKPOINT_3_15_25_2026_10_03.md`
  stores the accepted Processing to File Review cache handoff, bounded browser
  observer handshake, rejected zero-delay experiment, verification evidence,
  and rollback points for 3.15.25.
- Keep notes short and update them when structure changes.
