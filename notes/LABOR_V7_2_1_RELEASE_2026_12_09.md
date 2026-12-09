# Labor 7.2.1: First-launch handoff source identity

Status: published and technically verified9December2026. First-launch hash
repair accepted by deterministic regression checks; fresh model-output and owner
acceptance of full Estimation remain pending. Owner explicitly authorized repair,
real first-launch handoff verification and deployment. Work3.17.4.43 continues, no new block.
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


## Published verification,9December2026 (23:41UTC8December)

Runtime90df4b79e3d587d1ab238e9628336db3787803df, deployment source title
Labor 7.2.1: Preserve Source Hash on First Estimation Launch.
Buildlabor-v7.2.1-b20261208232417-handoff-source-hash.
Full local gate passed2279Python/6subtests/11browser,757.792s. Clean exact-SHA
GitHub gate passed the same complete set in4shards,495.864s:
https://github.com/kzhivin-lgtm/costerly-app/actions/runs/48186643710/job/147908203561
Official artifact16230690534, SHA256499db9d2305dcb795455a3400521ae3aca049285ae6dfa12e35246f4d872ee49:
191-file CRC, all4shard report hashes and independent reaggregation passed.
Protected publisher verified the trusted gate and strict non-bypass main ruleset
and promoted this exact SHA. No unchecked main push.

Railway deployment8394715531 reports success23:38:40UTC for this SHA. Its source
commit has the correct Labor7.2.1 title; direct dashboard title was not separately
inspected. Actual public Chrome23:41:11UTC: Core marker, wrapper meta, executed
wrapper message and version.json all equal the expected7.2.1 build. Reload,
secondary tab (0buttons/0Core requests before grant), automatic handoff passed.
Evidence:/private/tmp/labor721-release/{verified-gate.json,verified-public.json,
deployment-final-status.json,official-artifact/}; local complete report:
/private/tmp/labor721-local-gate/gate-report.json.

The specific missing-hash regression is repaired and its real first-launch path
is tested using the immediate actual handoff return, not reloaded DB rows.
Validation implementations are byte-unchanged from24bab0a0, and absent/wrong
hash tests still reject. The saved owner's failed run was not rewritten or
restarted. No paid model call or production financial write. The model boundary
was deliberately replaced in deterministic integration verification; full fresh
Estimation accuracy, OCR unit ambiguities and the3prior inventory findings
remain separate acceptance work. Next: repeat Furniture1's complete calculation.


Fresh owner run9December2026 confirms the live hash fix on build7.2.1:7model
requests/140.538s, report published and financially projected. Full model-output
acceptance fails: all3surface depths still unknown. The resolved document unitcm
survives in the registry, but semantic parsing/validation still requires the
literal OCR unitס״מ and rejectsס"ח. PartialSC5131exVAT/6055inclVAT
omits unresolved wood/related work. No source-size regression for1110 or40mm.
See LABOR_V7_2_1_FRESH_RUN_ANALYSIS_2026_12_09.md. Proposed repair is separate from
this completed first-launch patch, no runtime change during analysis.
