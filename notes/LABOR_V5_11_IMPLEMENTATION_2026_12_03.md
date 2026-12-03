# Labor V5.11, restored File Review loader repair

Status: root cause reproduced and repaired locally, full release checks pending. Work3.17.4.13 retains its number: repair of the approved historical File Review outcome, no new block. Previous technically published runtimeV5.10 dd1909f170c63a3f7c2a69e2a54ae3c53e5d1a99 failed owner acceptance for this outcome. Full accepted checkpointV5.4 remains protected. All unrelated notes/local paths remain untouched.

## Owner failure and confirmed cause

At2026-12-03T12:43:00.743743Z the V1 restore RPC succeeded for company610 and created run_revision_fc12f52cf2ab415099426e77926cf870. At12:43:01.879660Z the callback reported TypeError; the browser correctly retained actionable Projects and closed its failed cover. Thus this was not a failed SQL restore or an absent historical snapshot.

Read-only replay of that exact persisted draft through the actual load_file_review_data reproduced TypeError: NoneType object is not a mapping at the restored timings merge. A restored run has restore/source receipts and no rfq_processing_cycle. _latest_runtime_timings correctly returns None; the new V5.10 caller incorrectly assumed a mapping. Fix only defaults the optional timings to an empty mapping for the restored branch. It adds no model call, write, query, timer, rerun or UI behavior. Ordinary File Review timing behavior is unchanged.

The previous native bridge test replaced the complete File Review loader, hiding this integration defect. The existing browser scenario now uses the real loader/normalizers, mocking only external repository reads and persistence; its restored usage receipt deliberately has no OCR cycle. New Python cases cover both ordinary and restored runs without a processing cycle, source identity, ownership and saved names/quantity. No existing assertion/deadline/tolerance is relaxed.

Read-only before/after replay on the exact failed owner draft now returns2objects and its private source identity. Production writes0. The already-created retry-safe draft is retained; no historical row/document is replaced. Migration is unchanged and no new SQL application is required.

## Separate plywood18 observation, diagnosed without changing policy

Latest full Adda run600e6df560d3406ca0e4609a754e89a7, estimate suffix20261203120744. Plywood18 Company Catalog price267ILS/sheet,3sheets,801ILS. Saved stable object-order policy assigns all3purchased sheets/801ILS to object-001 (Vanity Unit), then object-002 (Corner Display Cabinet) has zero additional purchase. Its body/front requirement costs are consequently0, not an absent catalog price. Sum of matching per-object requirement costs remains801ILS. Actual settle_material_purchases replay reproduces the persisted allocations and costs exactly. This validates the mechanism and cost conservation, not an independent physical cutting-layout certification. No request to replace the cross-object stock allocation policy has been inferred; that consequential product change needs explicit owner agreement.

Evidence root: /Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.10-owner-review. Private production-inspection.json, loader-replay-before/after.json, plywood-allocation-replay.json. No paid recognition or production data correction was run.

## Publication plan and protected behavior

Release build: labor-v5.11-b20261203124806-restored-review-timings. Final promoted subject begins Labor V5.11. Keep All Projects hierarchy/22px/arrows, issued snapshots/PDF/XLS, provenance and numbering, frozen historical rates, Parts Check bindings, current Done/Save/Approve and stock allocation intact. Full local gate plus clean exact-SHA GitHub gate, official artifact/4shards/CRC/reaggregation, protected publisher and actual Core/wrapper/reload/handoff remain required. Fresh authenticated owner acceptance remains separate.
