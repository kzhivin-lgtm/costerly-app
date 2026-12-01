# Labor V4.11: restore V4.9, canonical isometric terminology and mark alignment

Status: published, technical delivery verified; owner acceptance pending. Explicit owner authorization,
1December2026. Existing UI/PDF work3.17.4.6 and tabs3.17.4.7, no new block.

Baseline: published V4.10 `65d9ea4b98a0aadcb1502bca6a91509b23e9f896`, exact V4.8
product tree except build labels. Owner reproduced the same Detection validation
failure after rollback. Restore all23 V4.9 runtime/test/tool paths from
`fab9fc1a9db87a1a13eaacd09181acd2285b94d1`, preserving history and unrelated edits.

Build: `labor-v4.11-b20261201092737-pdf-tabs-isometric-alignment`. Detection prompt versions remain unchanged.

## Approved changes

- Entire V4.9: compact pure-white native PDF, automatic normalized catalog/Profile
  company logo and immutable issuance; Processing/Approve/Sign-out copy; public
  wrapper links, read-only modified Approve; native single working tab, ordered
  automatic close handoff/reload preservation where supported, static placeholders
  and manual refresh otherwise. No button, no polling or new reconnect mechanism.
- Discovery ingress converts exact isometric_3d alias to primary isometric_technical
  before Membership and every downstream consumer. Immutable-input normalization
  audit retains original spelling, ID and page. No fuzzy inference, target/proof/ID
  weakening, extra provider request or new semantic class. isometric_technical first
  appeared18November eb56dd4c and became attachment policy19November e0b20646.
  isometric_3d is observed in model responses, not an older repository policy term.
- Processing/File Review/Object move the full mark/title group by0.1818348em,
  derived from SVG x19.4823/120 at1.12em. Company profile uses the same artwork at
  its established42px, shift6.818805px. Size and visible mark/text gap preserved.
  Project's prior left-fit mark stays unchanged.

- Local rollback-upgrade control reproduced a blocked first entry from an orphan
  legacy reload ticket. V4.11 writes protocol2 ownership records and reserves only
  protocol2 reloads. Live legacy tabs remain protected by the same native lock;
  native order/presence and all current reload/handoff tests remain. The gate-less
  rollback's unconsumed legacy reservation cannot indefinitely block fresh entry.
  No timer, TTL, polling, new lock namespace or stored business content is added.

## Evidence and boundaries

Evidence root: labor-v4.11-verification under the current chat's visualization root.
Local14 focused checks passed. Full Python1525 passed17.65s (runner18.214s).
Offline full run_detection_agent replays successful baseline and both failed
production response sets, each yields one object with exactly Discovery,
Membership and Same-sheet provider stubs, network forbidden. Original alias audit
is empty for baseline and has the two observed groups for failed inputs.
Frozen OCR is the successful saved package; the failed full OCR ledger is absent.
This proves the observed response compatibility repair, not a fresh provider run.

Full local gate passed:1525 Python and all11 browser suites,564.148s. Measured
alignment and preserved gap pass at desktop/mobile widths. All previous tab
reload/FIFO/static/BFCache/auth checks and legacy-ticket upgrade control pass.
Runtime `d1c82ec09e40f4967d2e72c4d573e110c23d1ed0`, build `labor-v4.11-b20261201092737-pdf-tabs-isometric-alignment`. Local1525/11 passed564.148s; final unit1525 passed. Clean exact-SHA remote1525/11 passed256.269s execution, workflow46618604124, gate142544847305, artifact15472570171. CRC/digest/four clean shards independently checked. Protected publisher and actual public Core/meta/executed wrapper/version parity checked2026-12-01T09:46:35.189Z; blocked tab no Core, working reload and close handoff passed. PreviousV3.11 fully accepted and
partialV3.12/V4.3 checkpoints remain valid references. Fresh owner acceptance of
RFQ/PDF and live interaction is separate. Preserve unrelated legacy journal.


Delivery evidence is recorded after publication; these record-only updates remain
local and are not represented as part of the exact runtime commit above. No second
publication is needed for the runtime.


Auxiliary check boundary: Cloudflare Pages142545913918 and mandatory UI release
gate142544847305 succeeded. Existing legacy Workers Builds integration again
failed, latest check142548329875, build133793b9-e2d0-4671-9460-a3a6e3b1bf64. Cause
unknown, remains in its existing deferred backlog. No infrastructure change or
second application deployment was performed. Actual public V4.11 Core/wrapper
and tab behavior were independently verified.


Owner follow-up,1December2026: fresh Lev_1.pdf passed and logos checked. This
confirms the original failure did not recur in the reported fresh cycle. PDF,
all routing/auth/tab scenarios and a fully accepted checkpoint are not implied.
Remaining owner acceptance: V4.9 tab/reload/handoff/public-route behavior,
Processing/Approve/Sign-out copy and newly generated company proposal PDF.


Owner final current-stage acceptance1December2026: secondary-tab placeholders and
Review/Back checked, globally good, full checkpoint and detailed new-chat handoff
requested. Approving object-name Title Case is a next-deploy request only. It is
not implemented in this runtime. Previously deferred scenarios remain separate.
