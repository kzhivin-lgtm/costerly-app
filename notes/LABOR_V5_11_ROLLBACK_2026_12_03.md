# Labor V5.11, owner-requested rollback

Work3.17.4.19, rollback published and technically verified, fresh owner acceptance pending. Explicit owner request3December2026 to roll backV5.14 to
V5.11. Target `5fec2628beb70379077d0810d5b407143b762eee`, original build `labor-v5.11-b20261203124806-restored-review-timings`. Pre-rollback main62613905,
branchcd81be16. No new major/block. Full accepted checkpointV5.4 unchanged.

Restore all runtime/test/tool/migration-file differences to exact published
V5.11, except3synchronized build/version markers `labor-v5.11-b20261203164806-rollback-from-v5.14`. Timestamp-only
ordering in existing wrapper update protocol accepts the newer rollback build.
Product behavior isV5.11, not a selective mixture. V5.12–V5.14 commits, notes,
company data and immutable issued history remain available. No DB/schema/data
rollback, forced reset or force push. Protected foreign DONE41/LEGACY71/TODO
strategy52, node_modules and outputs untouched. No backup archive created.

Git parity confirms only3marker files differ from target; each matches source
bytes after marker substitution. GitHub workflow, publisher and aggregator are
unchanged from V5.11. Existing gate still requires all4clean exact-SHA reports.
Restoring target tests with the requested product rollback is explicit owner
scope, not removing assertions to pass a failed new implementation.

Baseline: target official artifact15726277391, source SHA exact,1765Python/
11browser/4shards, verified SHA256deba53e158a5962a5c60920578a1967d269eb89d28dd74e35d38b8bc64105e8d.
Reuse that same-day verified unchanged functional baseline. Fresh local unit
and native Navigation/Project/version group plus fresh full exact-SHA GitHub
1765/11 are required; no claim of a fresh full local11suite run. Public actual
Core/meta/executed wrapper/version.json/reload/blocked-tab/handoff required.
No model call or business write. Fresh owner acceptance remains separate.

## Verified rollback publication

New runtime/main `d7feb209afdd10b7c6fbb403ab2d21a36c80d3ce`, original source `5fec2628beb70379077d0810d5b407143b762eee`, build `labor-v5.11-b20261203164806-rollback-from-v5.14`. Final promoted/Railway subject Labor V5.11: roll back to verified V5.11 runtime. Runtime/tests/tools match target after only3build substitutions. Local1765Python passed36.4s, Navigation/Objects/version3browser suites passed182.451s. Verified unchanged-source original V5.11 official1765/11 baseline reused, not described as a fresh full local UI run. Fresh clean exact-SHA1765Python/11browser/4shards passed363.282s. [UI gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47155069084/job/144431416343). Artifact15750713026, SHA256 `241806b48f77cf1166562bfdd31b1dd38f530682c165e78f3654a8138067e532`, CRC/report hashes/reaggregation passed. Protected strict main publisher/no bypass and Railway passed. Actual public Core/meta/executed wrapper/version.json/reload/blocked secondary tab/zero Core-before-grant/handoff matched2026-12-03T16:58:48.992Z. No SQL or business data write. Commits/history ofV5.12–V5.14 retained as ancestors, no force push. Full accepted checkpointV5.4 remains separate. Original owner workflow and current business data were not replayed through a model; fresh owner acceptance pending. Protected foreign notes and untracked paths remain excluded.

Additional anonymous pre-deploy V5.14 idle-tab observation was inconclusive after383s: no automatic update completion observed, no native focus trigger exercised. Stopped this optional observer after separate actual public fresh entry/reload/version/handoff passed. Do not claim automatic idle transition verified or a new regression diagnosed. Owner should reload the already-open page. No product code was changed for this observation.
