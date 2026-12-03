# Labor V5.8, owner review and version-history diagnosis

[verified] Published runtime6e96c21caec63ddfb70f8939276fa293d9ef103a. Owner review3December11:53–11:56 identified incomplete Done semantics, naming and sheet-pencil scope. No new deployment has been made; isolated Done persistence and shared display naming are being prepared locally. Approved Approve performance task remains withdrawn.

## Current behavior and intended outcome

Work Done updates local draft/DOM and only Save persists. Material Done previews on server, also requiring later persistence. Owner expects Done to complete adding, including real cost recalculation and persistence, with Adding Work/Adding Material. Owner confirmed: save only the addition and retain other unsaved edits for Save. Local implementation is under verification, deployment is not authorized. Do not claim a changed visible price proves a write.

MFC / LDSP currently exists only as Add-menu label. Owner now requests shared family display naming across Company Catalog/Reference/estimate, preserving IDs and immutable issued history.

Read-only actual route pa_qXyYCGst7: object-002, company610, run_a56873e1d7d943118b1d320d96d85492. LDSP8mm is recorded under additional_materials as10m² manual purchase, no fabricated parts. Selected stock is P2 one-sided. Six reference8mm variants(one/two-sided andP2/P3/fire-retardant) share family+thickness identity and only differ in prose, so menu omits a meaningful choice. This is selection identity, not just a caption. No price/catalog mutation done.

Pencil is emitted only for sheet_scope, which requires supported sheet-family and actual bound part IDs. Manually added sheets use purchase_scope and get exclusion only. Existing Gypsum12.5mm cb-material-012 is also purchase-only, outside wood-sheet physical scope, therefore has no pencil. All original supported plywood rows do have pencil. Owner criterion is broader: all original sheet purchases should be editable. Owner subsequently confirmed that manually added rows should have no pencil, preserve that behavior. The original Gypsum limitation is recorded separately, without silently expanding physical wood-sheet routing.

## Version history, next-block discussion

Adda V1–V4 are four independent immutable calculation snapshots, one original Adda.pdf/source_file_id/hash. V4 uses another estimate_id, so screens/projects.py::_calculation_groups creates another Calculation layer. Removing this presentation split does not require merging/deleting historical records. Recommend Project→Versions for one original, Project→File→Versions for several originals; newest first and dates/amounts/PDF/XLS retained. Owner additionally requires each version to show its own frozen included object names/quantities, since ignored objects can differ by version. Snapshot.rows already provides issued composition; future File Review restoration must also retain ignored states for all originally recognized objects.

Each version has frozen estimate,object totals,lines,Material Engine plan,norm/pricing/purchase overrides and original file ref. A future Open for editing should clone the selected snapshot into a new working draft, leave old issued outputs immutable, preserve its saved prices until an explicit edit and reuse recognition. It must not merely link current mutable run or start a new paid recognition. Full File Review/Detection input is not separately frozen in these snapshots, so exact historical File Review reconstruction remains unverified. New versions should preserve that input if this route is adopted. No implementation/schema/new work block authorized yet.

## Evidence and checkpoint

Private read-only query/replay evidence: `/Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.8-review/saved-private.json`, `inspect_saved.py`. Production was not written. Existing1737/11 release receipts remain valid for the published implementation, but do not establish owner acceptance of the changed Done requirement. Full checkpoint requested; archive must explicitly retain these open findings and separate source preservation from an accepted fix.

## Local correction candidate

Isolated Done uses the same existing save bridge with only the addition edits. It bypasses an unrelated cached preview and retains the rest of the client draft. Work additions are calculated against the saved hour baseline; a pending manual override is rebased by the added hours and remains unsaved. Existing regular Save and approval routes are unchanged. Shared formatter/Front/Add MFC_DISPLAY_NAME handles known family/legacy labels. `db/sql/2026_12_03_mfc_family_display_name.sql` is prepared for a future authorized release, not applied.

Targeted72 Python tests passed. Focused browser passed both Done writes, other dirty input retention, same Additional Work field retention(saved2.5, pending5, add1 => saved3.5 and visible6, then Save6), reopened persistence, unchanged manual-row pencil policy, costs and saved Approve. Initial operator test selected a collapsed CNC input; corrected setup opens a real editable visible Labor input, without any deadline change. Full local/clean remote gate still pending.

The first full candidate234d28bd gate found one old expected Project label(LDSP18mm) after the approved shared rename. The complete row still matched purchase2, unit price211.99 and total423.98. Updated only the approved visible-name expectation, plus the existing Front dropdown/name expectations, preserving all prices/quantity/route assertions. No gate/deadline removed. The first archive exceeded the older5.2MiB operational size bound(6,633,179bytes exact tracked source); the generic backup helper remains unchanged, the complete archive is retained under a scoped7MiB checkpoint bound with full inventory/byte checks.

## Verification separation and retained failure evidence

Candidateaea8298f:1750 Python tests passed. The full local Calculation suite passed200.902s, including existing header-font assertions, isolated additions, all costs and approval paths. Its GitHub Calculation job144177656656 failed at the unchanged header-font assertion: observed16/16/16px instead of18/18/26px; no CSS file changed in this candidate. Other clean GitHub groups/Python passed. Root cause of the remote-only font observation remains unknown. No test, CSS, assertion or deadline was modified to conceal it. Manual workflow dispatch and the connector rerun endpoint both returned403 for their integration/token; no permission escalation or GitHub setting change was made. This notes-only record triggers another normal clean CI run with identical executable code. Both attempts remain evidence.

Added rows retain no pencil by explicit owner confirmation. Original Gypsum purchase-only editing and exposing one/two-sided reference identity remain recorded limitations, not silently implemented technology changes. Future per-version composition includes saved included names/quantities and must retain ignored File Review states if editable historical restoration is adopted.


[verified] Final local full gate1750/11 passed656.654s. A fresh clean run on unchanged executable code passed1750/11; the earlier remote-only font observation remains a retained non-deterministic failure with unknown root cause. No design/assertion/deadline change followed. Official runtime artifact independently reaggregated and verified. Full local checkpoint verification/tags are in checkpoint.json. No deployment/production DB write.
