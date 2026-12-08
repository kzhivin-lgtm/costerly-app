# Labor 7.2.1: First-launch handoff source identity

Status: active, owner explicitly authorized repair, real first-launch handoff
verification and deployment9December2026. Work3.17.4.43 continues, no new block.
Branch codex/labor-v7-2-1-handoff-hash. Protected runtime24bab0a0/Labor7.2.
Prior7.1.10 release-note changes and node_modules link remain untouched.
Build labor-v7.2.1-b20261208232417-handoff-source-hash.

## Confirmed cause and minimal repair

Fresh Furniture1 run run_080815ff16414f34b514bef8d8712d68 fails before Estimation
model requests. The database insert includes original_content_sha256, but the
live created_inputs return omits it. Parts Check receives that live return;
build_context correctly refuses registry_snapshot without unique source identity.
The archived DB-row replay and earlier test did not cover this difference.

The repair returns original.content_sha256 in each created_inputs item, using
the same trusted value already persisted. No validator, registry, source hash,
company/run/proof policy, cache path, normalization, model prompt, UI layout,
cost formula, SQL schema or storage policy changes. Three build stamps advance
in sync. Existing issued reports and historical calculations remain untouched.

## Verification contract

The integration test now feeds result['created_inputs'] directly into the real
context builder and the real run_parts_check_for_estimate worker. Registry
publication/download, source validation, PDF preparation and report publication
run against in-memory storage; DB/network and model-backed computation are the
explicit test boundaries. Cached reports are forbidden, model invocation is
forbidden. A two-object first launch shares one registry. Missing and wrong
source hashes and tampered Detection proof must still fail.

Before the repair this test failed with Registry input has no unique original
identity. After repair37targeted tests pass, including the legacy handoff's new
return metadata expectation. Existing three obsolete shadow-handoff tests have
pre-existing full-page-vs-crop failures, recorded in7.2 notes; they were not
weakened or counted as passing.

The real saved fresh Furniture1 PDF/OCR/objects were passed through actual
persist_estimation_inputs, then its actual return directly into the real worker,
without test-side enrichment or DB reload. First-launch registry/context/report
boundaries passed:110observations/62measurements/1110mm retained. Missing hash
and wrong hash still rejected. Model-backed computation is replaced here;
this verifies the failed deterministic boundary, not fresh recognition or full
estimation accuracy. Modelcalls0, productionwrites0. Evidence:
/private/tmp/labor72-fresh-audit-20261209/verify_first_launch_721.py
/private/tmp/labor72-fresh-audit-20261209/labor721-first-launch-verification.json

## Release verification

Full local tools/run_ui_contract.py and clean exact-SHA GitHub gate required.
Publish only through tools/promote_ui_release.py after trusted gate success
and current non-bypass main ruleset validation. Then verify Railway and actual
public Core/wrapper/version/reload/secondary-tab handoff. Pending at candidate
creation. Do not equate this deterministic repair with full model acceptance.
