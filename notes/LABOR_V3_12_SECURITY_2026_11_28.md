# Labor V3.12 MVP access and input hardening

Owner-approved28November2026, continuation reference3.17.4.6. Baseline is the
accepted V3.11 checkpoint, runtimea4052c00, records0fab9396. No new work block
or separate architecture numbering is assigned.

## Approved before/after and scope

1. Shared catalog compatibility view: revoke browser-role/PUBLIC DML, retaining
   existing SELECT and server service-role access. No catalog data is changed.
2. Employee access removal: after the existing server-guarded removal RPC succeeds,
   deliver one logout rerun to that user/company's native Streamlit sessions.
   Clear local auth, cached company state and browser session/resume cookie via
   the existing auth flow. Existing fresh-login membership lookup prevents
   restored company access. Failure of removal sends no logout.
   The owner explicitly rejects periodic authorization checks/heartbeat and a
   broader auth redesign. These proposals are cancelled for this MVP iteration.
3. Reject negative/nonfinite sale-price overrides at DB and server-read boundaries.
   Explicit0 stays valid. Historical proposals and application rows are not rewritten.
4. Encode filename data safely for its enclosing HTML script. Preserve exact
   filename text, preview order, upload controls and existing UI behavior.

## Runtime discipline and protected behavior

Logout trigger: one accepted access-removal action. Scope: matching server-side
user/company IDs in this Streamlit runtime's active/disconnected sessions.
Frequency: once per removal, no timer/poll/request/observer/background listener.
Dispatch uses the existing event loop and connected transport; a marked active
session reruns once, a disconnected session clears on reconnection. Markers are
consumed on auth clearing and stale session IDs pruned at the next removal.
Queued company-access checks cannot reuse a marked cached identity.
No auth provider/key changes, schema for sessions or new network endpoint.

Streamlit1.64.0's native session-manager adapter is isolated in
state/member_logout.py. Alternatives were a15s authorization heartbeat or an
additional distributed push channel; owner rejected the former and requested
the simplest MVP logout. This delivery is process-local, not a multi-replica
revocation service. Production replica topology is not established by local
tests; extending to several runtimes requires a later explicit decision.
Client-controlled expiry and broader reauthorization hardening remain deferred
by the owner's scope, not claimed independently repaired here.

Protect all prior saved-estimate, tenant/admin boundaries, transition masks,
fast Back/Last Estimate/reload, numeric Escape/empty blur/explicit0, APPROVING/
APPROVED, price confirmation, quantity, progress readiness and PDF/history rules.
No paid model calls or financial-engine changes are needed for this patch.

## Scenario matrix and evidence

- Temp SQL fixture/rollback: anonymous/authenticated catalog writes denied,
  SELECT retained, service-role writes retained.0/positive prices accepted;
  negative/NaN/infinity rejected. Existing invalid production price count0.
- Python: failed removal cannot kick users, scope excludes different company/user,
  disconnected marker consumed, revoked cached identity rejected and existing
  browser clear command used. Negative/nonfinite loader values rejected,0 retained.
- Real Streamlit/Chrome: two idle sessions for one member exit on the owner's
  single removal click, with no member interaction. Owner/other user retained,
  storage/cookie clear, stale tokens/fake expiry/relogin cannot restore membership.
- Existing auth suite retains rotation, stale-cookie fallback, rejected token and
  fresh-sign-in/deploy-refresh cases. Filename canary does not execute and exact
  multilingual/quote/script-like filename round-trips unchanged.
- Full local UI contract and exact-SHA remote release gate remain mandatory.
  No failing assertion, existing scenario or publication barrier is weakened.

[verified] Focused268 Python checks passed10.39s. Temporary SQL contract passed.
Focused full auth/browser sequence passed, including two-session logout204ms
and inert filename canary. These are synthetic local results, not production
latency or authenticated owner acceptance. Full candidate verification pending.

First candidate370b1bfb exact clean remote1258/all10 passed541.331s, official
artifact15282375811 digest8e4cc4bf2abb02c16337c78cbde8ccca2928af31e71712495016520dc7e73272
verified. First local run stopped at a calculation-page load timeout, no server
exception; cause unknown. Unchanged-code local replay passed that scenario and
all preceding suites, then exposed an added harness error: filename test selected
bare python when VIRTUAL_ENV was absent on macOS, spawn returned ENOENT/statusNULL.
Focused execution had supplied VIRTUAL_ENV; CI supplies it through uv. Correct
the test to use the checkout's .venv/bin/python fallback, preserving all canary
assertions. No product runtime, existing scenario, limit or gate is changed.

## Publication and rollback

SQL: db/sql/2026_11_28_labor_v3_12_security.sql, explicitly authorized view
permission and price-constraint changes. Apply transactionally after verification,
then retain ACL/constraint receipts; no row updates or live destructive tests.
Publish only through exact successful trusted UI release gate and normal
tools/promote_ui_release.py. Verify real Core/wrapper/meta/version after rollout.
Version identity and final SHA/gates/deployment receipts are added on completion.

UI rollback uses the preserved V3.11 source with a new forward version through
the normal full gate. Keep the catalog-write restriction and price constraint;
never reopen this security hole or delete issued proposal history for UI rollback.

## Owner acceptance after publication

Use a disposable invited Team Member account, not the owner's account. Open
two sessions for it, remove access in the owner's Profile/Users and observe
both sessions return to Sign in. Owner remains usable. Reauthenticate the removed
member and confirm company access is unavailable. Normal0/positive price works;
negative input cannot become a saved negative price. Upload a valid source with
quotes/Cyrillic/Hebrew in its filename and verify unchanged preview/text.
Direct-API/SQL and script-canary adversarial tests are the agent's responsibility.

## Verified publication29November2026

[verified] Published exact commit9919392ee963084139985bbd10916de0087cf59d,
build labor-v3.12-b20261128211518-mvp-access-input-detection-v8.4.29.
Runtime is byte-identical to370b1bfb; only the filename-test Python fallback and
ordinary release receipt differ. Full clean local1258/all10 passed636.691s.
Exact clean remote1258/all10 passed522.399s, run46234700846/job141258038672.
Official artifact15300290157,1772803bytes, SHA256
2b07e315c9634345528799ae8e362e75b6a0657db0919c984d4b9f6d696b1cfe verified
for digest/CRC/clean exact SHA and every required exit. Four retained frozen
material controls passed with network blocked on the identical product runtime.
CI two-idle-session logout226ms, owner/other retained, stale-token/relogin and
filename canary passed. These timings are synthetic, not production guarantees.

[verified] Approved SQL applied28November21:18UTC transactionally, invalid
existing prices0, no application-row writes. Browser catalog INSERT/UPDATE/DELETE
false for anon/authenticated, SELECT preserved and service-role UPDATE true.
Both nonexecuting browser UPDATE plans now fail42501. New finite/nonnegative
sale-price CHECK is validated. SQL SHA256
58c643255047ab2dec7842fd7a4678d22e646ed4c6d747afa7a7587a4ac86334.

Normal publisher verified actual strict trusted Actions15368/no-bypass main
rule27499066 and published the exact checked commit. Railway deployment
b75c4e3e-69fe-405e-9a5d-cf9bed3ed5b2/GitHub8141519412 and Pages141260683679
succeeded. Fresh anonymous browser06:55:26UTC29November observed Loading then
Login; actual Core DOM, wrapper meta/executed telemetry/version.json and health200
all agree on V3.12. This does not claim authenticated owner acceptance.
Separate legacy Workers integration remains deferred, not part of UI/Core/Pages
release success. No test/gate was weakened. Existing71 unrelated TODO lines and
node_modules symlink remain outside this change.

Permanent evidence:
/Users/qb/Documents/ChatGPT/Costerly/outputs/labor-v3.12-mvp-security-20261129/.
Owner real-cycle acceptance pending; accepted V3.11 full checkpoint remains.

## Owner review29November2026

[verified] Owner confirms minus is immediately removed from sale-price input;
positive and explicit0 accepted. This price interaction is owner-accepted.
Filename visual check and test-user/two-session logout check are DEFERRED BY OWNER,
not failed and not completed manual acceptance. Their implementations and prior
automated evidence remain verified. Current queue is notes/TODO.md.
