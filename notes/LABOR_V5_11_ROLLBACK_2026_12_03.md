# Labor V5.11, owner-requested rollback

Work3.17.4.19, active. Explicit owner request3December2026 to roll backV5.14 to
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
