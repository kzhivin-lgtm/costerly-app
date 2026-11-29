# Labor V3.12 production preservation with partial owner acceptance

Owner requested29November2026 while the detailed chat handoff was being prepared.
This checkpoint preserves the exact published V3.12 and verified evidence. Archive
completion means preservation integrity, not full owner acceptance. Price input
is owner-accepted; filename visual and employee/two-session logout manual checks
remain explicitly DEFERRED in TODO. Previous fully owner-accepted V3.11 remains
immutable. Existing work3.17.4.6 continues, no new block or deploy number.

## Exact identities

Runtime: `9919392ee963084139985bbd10916de0087cf59d`.
Build: `labor-v3.12-b20261128211518-mvp-access-input-detection-v8.4.29`.
Runtime tag: `estimation-labor-v3.12-production-checkpoint-2026-11-29`.
Records tag: `estimation-labor-v3.12-checkpoint-records-2026-11-29`.
Exact final records SHA and verified remote refs are in checkpoint.json and
verification/remote-refs.json inside the archive. Runtime/main are unchanged.

Archive:
/Users/qb/Documents/ChatGPT/Costerly/backups/estimation-labor-v3.12-production-checkpoint-2026-11-29/

## Preservation and verification

[verified] Exact900 runtime files,5140934 source ZIP bytes. SHA256:
`2ef87e99988302165e807cdceaaaf615f1d6d5ddc5a22ce7589c0f8aa959441f`.
The existing backup helper validates unchanged exclusions and5MiB limit. The
established per-file compact ZIP method preserves every byte; no guard removed.
Independent Git bundle restoration compared every source byte. All1258 retained
Python checks passed24.179s and all4 frozen network-blocked material controls
passed. No new paid calculation or production business-data write.

Retained complete clean local1258/10 browser suites636.691s and exact clean
remote1258/10 suites522.399s, run46234700846/job141258038672, artifact15300290157.
Official artifact SHA256:
`2b07e315c9634345528799ae8e362e75b6a0657db0919c984d4b9f6d696b1cfe`.
Previously verified digest/CRC/exact SHA/all required exits are retained. The full
browser gate was not rerun solely to preserve the already published source.
[Release, applied SQL and rollout evidence](LABOR_V3_12_SECURITY_2026_11_28.md).
Fresh main/trusted strict no-bypass ruleset27499066/runtime gate are independently
read during preservation. Final records pass the documentation-only gate before
the records tag is published. Final remote-ref/gate receipts are in the archive.

Source and records ZIPs/inventories, Git bundle, manifest, restore/replay tools,
source locks/contracts/tests, complete release evidence/failed diagnostics,
applied migration/ACL/CHECK receipts, immutable PDF controls and four material
controls are preserved. Detailed private chat handoff/audit are local archive
records, not public source.71 pre-existing local-only historical-journal lines
are separate in uncommitted; node_modules/installed dependencies/credentials/live
DB dump are excluded from exact source. Final records ZIP is the committed
snapshot, without those71 local insertions.

## Restore and rollback

Restore only into a NEW empty path:

```sh
python /checkpoint/verify_checkpoint.py --restore /new/empty/path --output /outside/checkpoint/restore.json
python /checkpoint/replay_checkpoint.py --source /new/empty/path
```

Add --unit --python /locked/environment/bin/python for1258 retained Python
checks. Recreate dependencies from the preserved source locks. Final independent
restore verifies both runtime and records source against the tagged bundle.

Production rollback is a newly stamped forward revert through the full exact-SHA
UI gate and normal publisher. No force push. Preserve issued ProjectFile/version/
PDF history and nullable metadata, never restore the old unique-per-estimate
constraint. Retain V3.12 browser catalog DML restrictions and finite/nonnegative
sale-price CHECK even when reverting UI. Do not reopen an access hole for rollback.

## Explicit remaining limits

- Manual filename and employee/logout owner checks remain deferred, not failed
  and not silently completed. [Current queue](TODO.md).
- Native logout is one-shot/process-local; production replica topology unverified.
  Owner rejected periodic authorization/heartbeat. Broader expiry/auth redesign
  is not claimed independently fixed.
- Further transition optimization and rare post-deploy Last Estimate timeout are
  deferred. Prior ready-delivery failures with unknown cause remain evidence.
- Separate legacy Workers Builds is failed on638ab00e at29November09:14UTC,
  check141285530480. Target Pages succeeded. No Workers repair is claimed.
- The new detailed handoff is a dated snapshot, not another backlog. Follow
  TODO/DONE_LOG/RELEASE_HISTORY for changing current state.

[Previous fully accepted V3.11 checkpoint](LABOR_V3_11_PRODUCTION_CHECKPOINT_2026_11_28.md).
