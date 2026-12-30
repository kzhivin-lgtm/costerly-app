# Detection 14.13 staging checkpoint, 30 December 2026

The owner accepted blocks 1 through 7 after the Floor 06 and TV Unit checks. The boundary is the Candidate Pair Queue, including evidence and eligibility. Grouping, shared ownership, the Object Registry and production readiness remain open. Labor stays at 14.3. The [previous checkpoint](DETECTION_V14_9_STAGING_CHECKPOINT_2026_12_29.md) covers blocks 1 through 6.

## Reproduce the release

- Runtime tag `detection-v14.13-staging-checkpoint-2026-12-30` fixes [809014ae](https://github.com/kzhivin-lgtm/costerly-app/commit/809014ae79beea282cc3b969e9807e4a457c2b2e). The QA wrapper, iframe destination and healthy Core were checked against that SHA and `labor-v14.3-detection-v14.13-b20261230130532-qa`.
- Records tag `detection-v14.13-checkpoint-records-2026-12-30` adds only notes to that runtime. Start further work from the records commit after reconciling newer changes. No new build, staging deployment or production change accompanies the tags.
- [Detection Gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/52759455815) and [UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/52759455866) passed. The UI run reused the [candidate tests](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/52757788788) on the same SHA. GitHub did not require these checks on staging. The separate legacy Workers integration failed. Both QA providers succeeded.
- [47 active subblocks](detection_13_blocks.json) and [feature catalog](detection_13_features.md). Preserve the 6.6 decision, the single 7.3 fingerprint including 7.4, the 7.5 and 7.7 scoring rules, the combined 7.8 and 7.9 selection and 7.10 queue. Keep numbering. See the [dimension contract](detection_14_dimensions.md) and [benchmark](DETECTION_BENCHMARK.md).

## What passed

[verified] Matched both revisions on identical saved inputs. Two fresh Floor 06 runs and one fresh TV Unit run reached File Review. Both PDFs matched their reference file hashes. The live queue and the replay agree on pair identity, scores, reasons, projections and source links.

| 14.13 QA | Floor 06 85b9b603 | Floor 06 a24b279f | TV Unit f9692fb4 |
| --- | ---: | ---: | ---: |
| Islands and delivered crops | 91 | 97 | 13 |
| Physical regions matched | 77/85 | 79/85 | 13/13 |
| Controls read and represented in document frequency | 162/162 | 162/162 | 21/21 |
| Controls directly linked to an island | 161 | 161 | 21 |
| Primary fingerprint positions | 1,006 | 1,055 | 17 |
| Technical Q / X | 65 / 31 | 65 / 28 | 3 / 0 |
| Render Q on separate route | 28 | 62 | 3 |
| Detection / complete server cycle, seconds | 249.0 / 343.4 | 228.5 / 294.6 | 17.3 / 27.5 |

- Floor 06 sheet 7 is a projection candidate in both runs. Only 14.13 recovered it on the second input and on the original 14.12 input. The end marked as detail keeps 12 positions and 23 source observations as supporting evidence. It cannot start an item. Agreement on candidate admission is separate from a positive grouping decision.
- On TV Unit, both algorithms retained the same three technical pairs on each fixed inventory. A wider section box recovered 30 mm. The lower elapsed time included fewer verification calls. Keep the upstream boundary case open.
- The 18-input replay preserved 576 technical Q, 300 X with 429 reasons and 243 render Q. Two item 07 plan-to-elevation links on Apartment survived with zero score across seven inventories sharing OCR. Fresh Apartment validation remains pending. Open issues include classification and scope, ambiguous cross-sheet candidates, review latency and the outstanding [backlog](TODO.md).

Private inputs are in the owner workspace at `benchmarks/detection/checkpoint-14.13/`. Use `verify.py` to validate the frozen inventories. The release evidence is under `benchmarks/detection/candidate-pair-queue-7.10/release/`. No original documents, raw responses or credentials are part of the tags.

## Boundary with block 8

The owner authorized study of Membership. Preserve the 7.10 inputs and measure actual grouping on physical views. Start with the two saved TV Unit responses and the Floor 06 sheet 7 boundary. Compare proposals, localization, accepted evidence and components separately. A complete coverage flag may include standalone views. The [initial diagnostic](DETECTION_BENCHMARK.md) shows why an ID permutation control is essential before changing the Membership prompt or schema.
