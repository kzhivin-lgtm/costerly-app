# Labor V5.7, grouped addition forms

Approved3December2026, continuing work3.17.4.11(Add Material) and3.17.4.12(Add Work).
Build `labor-v5.7-b20261202222513-grouped-addition-forms`. Baseline runtime3a5f2334/V5.6 and records47804d57.
Last fully owner-accepted checkpoint remainsV5.4; V5.6 composers were rejected
in the owner's screenshots, despite successful automated technical delivery.

The owner approved all nine proposed navigation groups and authorized publication.
The Add DTO now supplies groups/family membership over existing priced choices.
37 currently eligible families/488 variants fit those nine groups exactly once;
the current full59-family registry is covered for later priced variants too.
Group/family/constant parameters with only one determined option are skipped.
All selection state stays in the existing local form and existing delegated
change handler. Only Done sends the existing request. Price keys, company scope,
SQL/RPC/cache/executor, purchase rounding and all calculation code stay unchanged.
No DB migration, background worker, new listener, observer, polling or model call.

Numerical composers now use the actual existing contenteditable numerical field,
shared Material/Labor classes, suffix and quiet focus. The earlier native input
was affected by base.py's global native Sans font and browser focus outline.
A focused browser comparison also caught inherited body line-height rather than
table line-height; the new form inherits the table's1.24 context. Existing fields
are unchanged. Pointer caret uses the existing shared wrapper path; keyboard
focus delegates to its common end-caret helper in the existing focus listener.

Add Work removes the visible label and measures the real HOURS column heading
once on open, with94px input followed by Cancel/Done at12px. The previous code
measured the summary total at the right and stretched a label into its offset,
which wrapped buttons. No new resize callback was added. Desktop alignment and
compact no-wrap controls are checked at1280/960/390. Preserve all existing source
axes/48px data rows, Material type/thickness Done, Save/Approve/navigation locks,
manual extra hours, Overhead/VAT and frozen PDF/Summary behavior.

Prepublication verification: targeted102 domain/grouping tests passed. Existing
mandatory Calculation suite now compares real input dimensions/font/border/ring
against existing Material fields, focus-unit/caret, actual Hours alignment and
adjacent actions, while retaining previous Add/Cancel/Done/Save/reopen/Approve
and financial checks. Final local/clean exact-SHA gates and public delivery are recorded below. Fresh owner acceptance remains separate.


Targeted browser checks passed:9 actual catalog groups/37 families each visited,
filtered families and single-family skip, no production/project write; the existing
fixture Add/Cancel/Done/Save/reopen/Saved-Approve flow also passed. Numerical input
font/weight/height/border/radius/focus ring match actual Material fields, default
width94px retained (narrow table cells may independently clamp to92px). Hours align
with the real heading and both12px action gaps stay on one row at1280/960/390.
Desktop Material, desktop/mobile Work screenshots were visually inspected.
A test's direct focusOffset comparison was corrected to text Range length because
shared end-caret collapses at the container's end, not necessarily a text node.
An empty editable keeps a1ch hit area, avoiding zero-width empty fields. These are
focused technical checks; final local/clean remote gates and public parity are recorded below.


## Verified publication, 3 December 2026

[verified] Runtime `4e6c28cfc43f9efe441dccd926e545005da34017`, build `labor-v5.7-b20261202222513-grouped-addition-forms` published by
`tools/promote_ui_release.py --publish`. It verified the trusted exact-SHA gate
and active strict main rule with no bypass, then advanced main from3a5f2334.
Railway reported success2026-12-02T22:48:59Z. No SQL migration was needed.

Local full gate on the same exact SHA passed1734 Python tests and all
11 browser suites in776.534s. Working differences
were only protected unrelated notes and untracked local artifacts/dependencies.
Clean GitHub gate passed1734/11 across4 exact-SHA shards,293.573s aggregate time.
Workflow46986349957, gate143844154155:
https://github.com/kzhivin-lgtm/costerly-app/actions/runs/46986349957/job/143844154155.
Official artifact15662452169, SHA256
`5fa5dabe0905f77769fd8e1d82e98eca27180b9ab14c9e8aeac9be8833de408f`. ZIP CRC, four shard hashes and independent
reaggregation passed. The separate legacy Workers Builds check143843138204
failed with unknown cause; Pages and the mandatory UI gate passed. The protected
publisher and actual public delivery confirm the supported release path.

Public HTTP200, actual Core, wrapper meta, executed wrapper and version.json all
matched at2026-12-02T22:50:09.976Z. First tab active, reload ownership retained,
secondary tab blocked with zero Core requests before grant, close/handoff passed.
Receipts: shared Documents `.artifact-work/labor-v5.7/remote-official/`,
publisher-receipt.json, railway-status.json, public/public-delivery.json.
Local report: outputs/labor-v5.7-final-local/gate-report.json. Targeted screenshots
and the9-group/37-family read-only browser receipt are in
outputs/labor-v5.7-target/run6/. No model call or production project edit was used
for the grouping diagnostic. Existing price identities, calculation rules,
DB/catalog sources, row categories and issued documents were not changed.

[unknown] Fresh owner acceptance ofV5.7 remains pending. These checks do not claim
fresh model recognition or production click timing. Last owner-accepted full
checkpoint staysV5.4; no new backup/checkpoint was created. Owner checks: Add
Material group→family→parameters→quantity, existing-style numeric focus/unit;
Add Work hours/Cancel/Done in one row without a label; then Done/Save/reopen and
Approve with the expected full totals. No additional feature work was started.
