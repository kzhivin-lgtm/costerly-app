# Labor V5.21, fresh furniture owner-run,5December2026

[verified] Product acceptance is partial, complete worktop geometry/pricing criterion is not met. Diagnostic-only work3.17.4.25-.28, no runtime/catalog/company/estimate changes, no deployment, no new provider calls.

Source furniture_corr.pdf, SHA25614114e33885e8b378d0a95a46d3ec92d172f74fb5d3454c2c24c58922afac07e, Company080. After run_d50e2c6b44464862b0ffcb20e4316578, estimate suffix20261205113205, final buildlabor-v5.21-b20261205131016-worktop-shelf-front-ownership. Before run_a4bb67b2608a4ba4a70dc2b42043e0e4, V5.20, same source bytes/company. These are distinct fresh recognitions, so before/after alone does not prove every semantic difference is caused by code.

## Timing

Server estimate-row creation11:32:47.571994UTC to terminal progress11:35:46.981520UTC:179.410s (2m59.4s), versus140.506s (2m20.5s), +38.903s/+27.7%. This is a durable server interval, not a measured browser click-to-ready receipt. Detection/upload to first File Review render37.409s, separate from Estimation. Prepared estimate ID timestamp11:32:05 is NOT the calculation start.

| Stage, critical path and gaps | V5.20 seconds | V5.21 seconds |
| --- | ---: | ---: |
| Source handoff/native preparation to first provider call | 14.560 | 23.477 |
| Parallel Front/component discovery/Understanding | 41.899 | 67.346 |
| Front role review and dispatch gaps | 3.568 | 4.191 |
| Inventory review and deterministic Parts preparation | 13.132 | 14.079 |
| Worktop/shelf binding plus one correction | 18.111 | 28.646 |
| Catalog/material/layout/report preparation | 29.376 | 25.145 |
| Persistence, Labor/Overhead/totals and terminal progress | 19.861 | 16.526 |
| Total | 140.506 | 179.410 |

Parallel provider durations after: Front9.061s, component discovery16.950s, island-map66.726s. Do not add their durations sequentially. Understanding output2426→3996tokens, duration41.615→66.726s; this explains the main observed critical-path increase, not a proven long-run speed distribution or historical code-only cause. Worktop/shelf calls15.534+12.995s; correction failed validation rather than timed out. 82% is material_plan_ready; the following synchronous build_sheet_layout precedes materials_ready88%. Exact82% dwell is not durably logged, so do not label the whole25.145s as82% or claim a measured hang. Runtime table run_id is a UUID browser execution identifier, not the RFQ run string. Exact metadata RFQ/estimate lookup returned0events; no cross-user runtime interval dump was obtained.

## Before/after result

Core quantities preserved:2carcasses,4drawers/8slide rails,4internal shelves. V5.20 fifth door became1fixed panel: doors5→4,hinges10→8,handles9→8. This fresh result matches source C21 better. Source shelf changes unknown quantity/dimensions→1physical1900×200mm; integrated fixture1allowance remains, attached to shelf. Shelf depth is no longer lost.

Worktop recognition observes2physical surfaces with length1900/1110 and source depth46/36cm. But validated outgoing worktop has unresolved footprint, no area/cost. Previous outgoing worktop was incorrectly1900×350mm with200ILS allowance. New result therefore loses calculable worktop geometry/price, although it discovers more source evidence. Predeploy same-version control had both surfaces1900×460 and1110×360, so one successful control did not establish stable fresh recognition.

Thickness30mm construction assumption versus source40mm and external coating pricing remain open. Full price3638.47ILS exVAT is partial: materials2052.50 + labor1002.25 + overhead583.72 =3638.47 exactly. Known material rows conserve2052.50; worktop and unresolved coating are not priced. Previous3039.68 versus current3638.47 does not prove estimate improvement. Labor8.966→16.036h requires separate recipe-level reconciliation, not an unsupported claim that the recovered shelf explains the whole increase.

Additional verified comparison: B02 carcass top/bottom/back and two internal shelf clear widths1046→687mm, after the right fixed panel is excluded from the door-owner envelope. Counts remain equal; correctness of that envelope/width requires separate source adjudication and is not assumed from the better C21 label. B01 non-horizontal dimensions remain equal. The Labor increase mainly comes from Sheet Processing0.400→7.263h, not recovered shelf alone. Other work: solid wood0.769→1.439h, assembly5.547→5.417h, preparation/packing2.250→1.917h. Saved Sheet Processing partial=true→false, underlying route/layout inputs need reconciliation before calling the new hours correct. See part-dimension-diff.json and saved-cost snapshots.

## Confirmed earliest failure and isolated experiment

Initial dimension notes cite observation IDs aff729.../4afc... as source_ref, rather than actual OCR ledger/image sources. The existing numeric validator rejects the width46/36cm notes as unbound. It retains shelf1900×200, keeping this independently measured component protected.

Correction returns valid image-referenced worktop depths, but also repeats that protected shelf with a changed dimension-reference representation. repaired() compares the raw component to preserved, then treats the same physical shelf as a change to an independently measured component. It raises `Component correction changed an independently measured component`; the outer call retains the initial result, losing valid worktop repairs as collateral. No lost Detection membership or inability to read Hebrew is required to explain this failure.

Scoped offline replay reproduces exact final Parts and this exception. Both horizontal provider-request fingerprints match production. Upstream Front and Front-role-review fingerprints differ, so a whole-pipeline exact-request claim is explicitly invalid; other upstream fingerprints match. No network/production writes. One-factor experiment removes only the protected shelf from the saved corrective response, runtime unchanged. Existing preservation automatically retains shelf and accepts both worktop surfaces1900×460/1110×360; every non-worktop Part remains exactly equal. This confirms the repair boundary, not a deployed fix or a fresh model test.

Recommended pending proposal: keep protected components immutable but ignore harmless repeats or isolate invalid component corrections, accepting independently valid sibling repairs. Test actual source-ref variants, measure no quantities/pricing loss or duplication. Performance: first bound Understanding output and separate preparation/catalog/persistence timings, preserving required evidence; do not add synthetic progress or another model retry. No fix/deployment authorized by this diagnostic request.

Evidence root: /Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.21-owner-audit. records.json, hash-verified parts-check.json, before-after.json, timing-phases.json, scoped-replay-receipt.json, one-factor-receipt.json. Invalid full fingerprint replay retained as exact-replay-receipt.json, not a passed check.

## Understanding growth and repeated shelf clarification

[verified] Same Sonnet4.6, one Understanding call, no retry. Expanded conditional worktop/shelf instructions are appended in classify_islands. Input12681→15268tokens (+20.4%); output2426→3996tokens (+64.7%), duration41.615→66.726s (+60.3%). Raw source_requirements11→26, their serialized text3497→7708characters. Current accepted12/rejected14; all14 rejected requirements cite view-001/view-002 instead of the immutable OCR ledger. They contain graphical callouts/dimensions that the existing OCR-only requirement boundary cannot admit under those references. This is excess output and a prompt/output-source discipline gap, not14new physical parts. Actual extra latency caused only by each particular prompt change remains an inference across distinct fresh recognitions, not a randomized causal timing test.

The repeated shelf is from the initial accepted response of THIS cycle, not an old estimate/database cache. The corrective prompt requests the same full component schema, includes previous_components and protected_components, and explicitly permits omitting protected components. Model instead repeats the protected shelf while changing a length source reference. Raw-object comparison misses exact equality, then same-physical guard rejects the entire correction. That protective boundary is overly broad: it blocks independent valid worktop repairs, even though the shelf is already safely retained. Recommended correction remains a proposal pending owner approval.
