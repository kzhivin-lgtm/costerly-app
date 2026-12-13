# Detection 11. Production checkpoint, 13 December 2026

The owner requested a recoverable baseline for the deployed iteration. Acceptance is partial. Keep this baseline available while investigating grouping. Approval to retain it does not imply approval of every output.

* Runtime `55fcddf6650336d35691af14dbf5ef0950e7c491`, build `detection-v11-b20261213150500-membership`, tag `detection-v11-production-checkpoint-2026-12-13`.
* The separate records tag is `detection-v11-checkpoint-records-2026-12-13`. It adds this document only. Keep main on the deployed commit.
* Previous production commit `aad331177bef3ef255767aa6a3fc1d6fddae289f`, tag `detection-v10.14-pre-v11-rollback-2026-12-13`. No internal switch between versions. Restore through a normally gated release with a newer build stamp.
* [Required GitHub release check](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/49113271488/job/151079641233) passed on the exact runtime. Four reports, eleven browser suites. The local release suite passed 2,702 tests. A separate extended run had 744 passes and two pre-existing failures involving the Last Estimate selector and perspective naming, both reproduced on 10.14. Live wrapper and Core matched. The second production login probe confirmed both inputs and Sign in.

## Observations

Six user runs reached File Review. Paired OCR returned all 38 pages. Two repeated small-document runs for each of two cases reproduced the expected grouping. One partner spelling varied. Both larger inputs still missed the correct partition. The 11-item case yielded 12 cards. Two separately numbered items merged, the shared plan stood alone and a further item split. The 13-item case yielded 24 cards with five fragmented items. Four were not offered as groups by the main model. For the other, a witness was excluded from the proposed group and the remaining proposed edges did not meet the individual thresholds. Four focused questions added no links. Two previously missing renders were attached. A malformed decision prevented both render outcomes on another sheet.

## Boundaries for future changes

Keep technical grouping separate from attribution of common sources and from naming. Preserve shared sources, provider provenance, existing calculation inputs, and accepted UI behaviour. Keep code-issued IDs stable. A shared sheet never proves common ownership. Retired generation paths belong in Git. Continue to read earlier persisted projects.

Candidate experiments only. Isolate contradictory item identifiers, test retention of supported joint hypotheses, isolate malformed render decisions, measure the time spent recompiling and test reuse of immutable inputs. Compare the same frozen inputs across the whole set before authorizing runtime changes. Track wrong links, missing views, shared ownership and latency separately. The private archive holds the original evidence, scoring inputs and restoration instructions. No customer documents or credentials belong in this records commit.
