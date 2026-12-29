# Detection 14.9 staging checkpoint, 29 December 2026

The owner accepted [d47f3fcc](https://github.com/kzhivin-lgtm/costerly-app/commit/d47f3fccc9b7ee0778feb21f3ad860362359b29f) as the baseline for blocks 1 to 6, Preparation through Membership Input. The decision permits moving on to the design of block 7 in a new conversation. The current grouping, Ownership, Registry quality, browser latency and Calculation have separate acceptance criteria. Production was unchanged.

- Runtime tag `detection-v14.9-staging-checkpoint-2026-12-29`. Build `labor-v14.3-detection-v14.9-b20261229130507-qa`. Both QA surfaces ran this commit.
- Records tag `detection-v14.9-checkpoint-records-2026-12-29`. Only checkpoint records and the existing backlog differ from the runtime. Use the runtime tag to reproduce staging. Start future work from the records commit after reconciling any newer work.
- [Versioned block map](detection_13_blocks.json) and [feature list](detection_13_features.md) have 39 implementations. The owner declined the 6.6 experiment. No version bump for this decision.
- [Detection Gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/52530269697) and [UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/52530269640) passed on staging. A candidate UI retry passed on the same commit. The separate Workers check failed. These facts are distinct from branch protection and are recorded in the [backlog](TODO.md).
- The [14.3 baseline](DETECTION_V14_3_STAGING_CHECKPOINT_2026_12_28.md) remains reproducible. Its scope ended after OCR rereading.

## Physical Floor 06 benchmark

[verified] Same 15-page source, 66 depictions and 19 information regions. One-to-one CoreBBox IoU at least 0.50. The sample of 162 dimensions is a position-aware control. Association with an island is not proof of item ownership.

| Measure | 14.8, three runs | 14.9 6b9a0e02 | 14.9 4a7b1025 |
|---|---:|---:|---:|
| Selected readings | 9,790 each | 9,790 | 9,790 |
| Dimension controls read / linked to an island | 162 / 162 each | 162 / 159 | 162 / 162 |
| Depictions matched out of 66 | 65, 65, 63 | 62 | 62 |
| All regions matched out of 85 | 81 each | 78 | 78 |
| Type on 73 common sites | 56, 55, 61 | 63 | 61 |
| Role on 66 common single-role sites | 65, 65, 63 | 64 | 64 |
| Issued IDs and delivered crops | 88, 89, 93 | 92 | 87 |
| Overview images / context pages | 13 / 15 each | 13 / 15 | 13 / 15 |
| Seconds from server start to Membership review | 119.40 mean | 123.56 | 141.80 |
| Seconds to first server File Review render | 243.09 mean | 248.86 | 254.39 |

The original checkpoint 8ad241df matched 82/85. On the 74 common locations across that run and the two new runs, 14.3 Type scored 60, and 14.9 scored 64 and 62. This comparison has a different intersection from the 14.8 comparison. Version 14.3's 63 primary images included page overviews. The present boundary preserves an individual crop for every island plus selective overviews. The preparation objective is met despite remaining upstream losses.

## What the change explains

[verified] Discovery and Verification prompts and schema definitions stayed unchanged. With the same two sets of Haiku answers, switching only the local Classification checks from 14.8 to 14.9 changed six of 179 island outcomes. Correct Type went from 129 to 133 of 156 matched sites. Correct Role went from 133 to 135 of 142 single-role sites. Replaying 14.9 reproduced all 179 saved Type, Role and modifier results. Local PNG encoding is not byte-identical to staging.

- Keep the whole-view check and the measured projection checks. The first run removed three false detail flags. Two false flags still cost Product View. Both initial runs missed the real detail flag on page 3.
- Retest the one-axis safeguard. It restored the TV Unit front elevation offline on bda63860. Neither new run exercised that branch. No fresh TV Unit 14.9 measurement.
- Geometry still varies before Classification. In the first run, the page 11 repeat proposed a correct lower-right view that the gap filter rejected. Verification covered 18.6 percent of the expected area. The second run lost two side proposals on page 13. Treat these as upstream limitations when comparing candidate pairs.

## Continuation

The owner workspace contains the Russian feature assessment in `benchmarks/detection/Detection-14.9.md`, measured evidence in `benchmarks/detection/classification-14.9/staging-comparison.json`, and private, checksummed inputs under `benchmarks/detection/checkpoint-14.9/`. Keep private drawing data out of Git. Use the handoff `DETECTION_14_9_BLOCK_7_HANDOFF_2026_12_29.md`. Evaluate pair nomination separately from model grouping on fixed inputs. Preserve one run-scoped ID per island, three roles, strict Type evidence and the full 6.3 handoff. The only actionable project backlog is [TODO](TODO.md).
