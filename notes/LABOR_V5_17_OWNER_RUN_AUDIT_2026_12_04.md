# Labor V5.17: owner run, shelf completeness and edited name

4December2026, diagnostic-only iteration. Published runtime bcc58641, branch
1e47361e confirmed on GitHub. No runtime, SQL, catalog/settings or production
record changes; no new model calls. Existing task outcomes .25-.27 (physical
source completeness) and continuation3.17.4.6 (canonical edited name), no new
number/block/release label assigned.

## Assessment and immutable evidence

[verified] Latest real Wooden Heart/company080 run:
run_7174eca9f61e49958b3e61306a5c5181, furniture_corr.pdf,
4December09:11-09:14UTC (11:11-11:14Israel). Runtime telemetry confirmsV5.17.
Detection succeeds,1commercial object,1immutable input,53Parts rows.
Estimate run_7174eca9f61e49958b3e61306a5c5181_estimate_20261204091203.
Saved self-cost exVAT5122.71, VAT922.09, total6044.80ILS; partial=true,
material_plan_needs_review, not a complete quote for the whole source item.
Main worktop material has no dimensions/price; the upper wall shelf is absent
from physical parts/material demand. Existing cabinet_shelf rows are internal
shelves, not the upper floating shelf. The nonzero total is not completeness.

Saved Parts Check artifact SHA256:
ad0e40d205d3d6492ce113691efbca64f4367d600cbde9095db44e9b5b474dd5.
Original source SHA256:
14114e33885e8b378d0a95a46d3ec92d172f74fb5d3454c2c24c58922afac07e.
Local artifact root: .artifact-work/labor-v5.17-latest-owner in the Documents
workspace. Raw GET receipts, provider responses, immutable input, hash-verified
report and causal-replay.json are retained. An initial unfiltered runs query
sorted text created_at=unknown ahead of dates and was discarded as a latest-run
selector; the actual run is selected by company080 usage-event timestamps.

## Where the upper shelf disappears

[verified] Source visual review and persisted evidence show the shelf is INSIDE
G-P001-01 elevation envelope(368,361,1908,1559). Front and Top are both in the
immutable object input. It was not removed as an Island by Detection.
Discovery explicitly describes cabinetry with shelves. Naming's Base cabinet
is not an authority for the physical BOM.

[verified] Understanding describes an upper floating shelf, butcher block,
lighting groove, R20 rounded right corner and200mm depth. Hebrew context is
read and source requirements retain it. The component call also returns a
fixed_open_shelf candidate and a separate worktop. Therefore the loss is after
recognition, at source-to-physical-component binding.

[verified] Exact saved binder rejection chain:
1. Shelf width20cm quote is attributed to OCR b0007. That immutable paragraph
   actually says only a light colour and top plate/shelf butcher material,
   not the shelf-depth callout. It correctly fails unbound_component_dimension_note.
2. Worktop lengths190/111 are quoted as bare image numbers with asserted cm.
   They fail printed_number_or_explicit_unit_missing, even though normalized
   source dimension anchors are available elsewhere in the geometry context.
3. Both shelf and worktop claim native:view-002:C01. Shared physical ownership
   is rejected for BOTH components (ambiguous_physical_component_ownership).
   Accepted source components=0, all5observations unassigned. There is no subsequent
   successful ownership/dimension reconciliation before Parts publication.
4. Composer retains only a generic unresolved shared_worktop, no fixed_open_shelf.
   source_inventory_verified=false; source_coverage=reviewed_with_open_findings.
   The system records the unresolved loss internally but proceeds with the cabinet
   subtotal. The owner therefore sees an omitted physical feature.

[verified] Offline replay of the actual raw component response, observed sources,
immutable ledger and saved dimension anchors reproduces ALL five rejection reasons.
One-factor counterfactual removing only the duplicate C01 claim gives2accepted
components but retains3dimension-note failures. This isolates the ownership
mechanism; it does not establish which component owns C01, does not repair the
geometry and is not a candidate product fix. No validator was relaxed.

## Edited File Review name

[verified] rfq_detected_objects, rfq_object_estimates and the immutable input all
contain Base cabinet. No successful rfq_object_name_write provenance event exists
for this run. Kitchen cabinet was not durably saved before the estimating handoff.
This is earlier than a mere stale Project display. Absence of an audit event does
not prove a callback never ran or why a write failed.

[verified] A narrow offline reproduction on the current code separates two orders:
- Widget already says Kitchen cabinet, prepared launch bundle still says Base cabinet,
  name on_change has not committed, then Continue. Callback launches Base cabinet
  and projects Base cabinet because it does not capture the latest widget state.
- Same setup, but accepted mocked name commit runs before Continue. Both launched
  name and Project row are Kitchen cabinet. No network or real DB write in either.

[likely] The prepared-navigation boundary can explain the report. [unknown] The
actual browser's name callback/CAS ordering cannot be established from current
value-free telemetry. Continue was at09:12:06.903UTC, completed0.377ms and displayed
Project in one run. Do not claim the exact browser race has been directly observed.
Check the late-input, Enter, blur and deferred-Naming/CAS scenarios before repair.

## Owner requirement and proposed next-release work

Owner explicitly accepts either a whole commercial item including its wall shelf,
or a separate commercial shelf, but never silently omitting it. Recommendation:
keep the already locked1commercial object here and represent the upper shelf as
its own physical component inside it. No Detection regrouping is necessary to
repair this observed loss. Physical-component identity must not depend on Naming.

Proposal, not implemented:
- Preserve each recognized source feature through physical ownership, dimensions,
  parts and material demand. Reconcile a shelf/worktop source conflict before
  composing costs, rather than only recording that both were rejected.
- Use typed existing source refs/dimension anchors for sizes. An image-recognized
  callout must carry its actual image source/crop, not an invented OCR reference;
  a bare number must bind a calibrated dimension or explicit unit policy.
  Keep containment, shared-ownership and source-grounding checks.
- Capture accepted latest edited name into the SAME prepared launch snapshot,
  projection and persisted canonical object before any immutable input is built.
  Preserve the fast read-free transition, CAS/concurrent edits and frozen issued
  history. Do not add a blocking unrelated reload or duplicate identity store.
- Acceptance matrix: recognized shelf stays in the same commercial object's Parts
  and material/labor demand, distinct from internal shelves; worktop surfaces do
  not reuse shelf ownership; wrong refs/conflicts remain explicit; names edited
  with Enter, blur or immediate Continue reach Project/Object/new snapshots and
  survive deferred Naming. Verify a real authenticated flow before publication.

No implementation or new deployment is authorized by this diagnostic record.
