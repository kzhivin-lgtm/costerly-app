# Detection 14.3 staging checkpoint, 28 December 2026

The owner accepted [2919ef9](https://github.com/kzhivin-lgtm/costerly-app/commit/2919ef9e8a0732f0fc127f7010079519f1a0bf92) as the baseline from Preparation through OCR rereading. Use the runtime tag `detection-v14.3-staging-checkpoint-2026-12-28` for reproduction. The separate records tag `detection-v14.3-checkpoint-records-2026-12-28` contains the decision and backlog. Production, Membership, File Review latency and Calculation are outside this acceptance.

[Block versions](detection_13_blocks.json) · [Feature catalog](detection_13_features.md) · [Detection Gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/52331978890) · [UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/52331978928)

## Evidence

[verified] Same 15-page Floor 06 PDF and provisional reference, one live staging run per version. Region matching uses CoreBBox IoU at least 0.50. Control containment measures whether an entire label fits in any BBox. It does not verify ownership.

| Measure | 14.2, 4f31c409 | 14.3, 8ad241df |
|---|---:|---:|
| Dimensions read / fully enclosed, out of 162 | 162 / 160 | 162 / 162 |
| Depictions / information matched | 64/66 and 16/19 | 65/66 and 17/19 |
| Matched regions / unmatched predictions | 80/85 and 7 | 82/85 and 10 |
| Accepted types at 79 shared locations | 61 | 64 |
| Correct stamps / other stamp predictions | 14 / 1 | 14 / 6 |
| External crop requests / additional confirmations | 23 / 0 | 21 / 0 |
| PDF extraction, seconds | 33.65 | 20.38 |
| Review decisions / zones | 4/8 | 4/7 |
| Island Verification, seconds | 19.16 | 20.73 |
| Server start through rereading, seconds | 146.44 | 135.18 |

[verified] All 48,715 retained PDF lines matched. The new live Discovery included the full left elevation on sheet 9. Running both local inspection versions on that same response produced identical boxes and seven zones. Recovery helped on the archived 14.2 input. The live change in region count cannot establish the recovery effect. TV Unit matched 13/13 on paired local replay. No live TV Unit comparison for this release.

The [12.5 checkpoint](DETECTION_V12_5_STAGING_CHECKPOINT_2026_12_17.md) measured product grouping on a different document. Its grouping results remain separate. Use the same frozen 14.3 evidence to isolate future Membership changes. Preserve the original strict Type reference. Measure false merges, splits, unclaimed views, shared context, time and input volume separately. See [open work](TODO.md).
