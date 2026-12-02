# Labor V5.5 design refinement, work3.17.4.10

Owner approved the compact inline sketch and deployment. Latest explicit version
is Labor V5.5, superseding the earlier proposed5.6. Candidate build
`labor-v5.5-b20261202145240-compact-material-editor`. The externally visible commit/
deployment title starts Labor V5.5; internal work numbering is unchanged.
Current published initial V5.5 is a2ad7b0a; accepted full checkpoint remains V5.4.

## Approved before/after and protected behavior

Before: selectors immediately start preview, cold pencil assembles several
catalog families through sequential reads, cross uses the same covered preview,
excluded input text keeps its dark explicit color, Front category follows Panels.
After: a separate editor-local choice applies only on Done; Cancel/Escape leave
applied values alone. No visible field headings, intrinsic-sized native selects,
14px arrow inset,12px Cancel/Done gap, no blank Loading/Done editor. A cold fallback
shows only a blue pencil spinner. Source axes/nesting/grid and48px minimum cells
are unchanged. Front panels first. Cross is an immediate local purchase draft,
without a request or page cover. All material rows support restore; real stock
uses the existing active-demand purchase projection and derived coating/policy
rows suppress only material cost. Original physical demands/routes/Labor remain.
Saving derived exclusions explicitly updates the owning full-cost result.
SVG cross/restore geometry is centered; excluded text/input descendants are gray.

Approve uses accepted V5.4 saved-result confirmation. Unchanged and Saved paths
introduce no new re-estimation, catalog wait or write before confirmation. Dirty
material Save uses the existing opaque status surface with Approving until its
acknowledged write, then hands off to existing Project navigation. This introduces
no extra watchdog, spinner stack or shared transition state. Explicit Save still
locks footer navigation and reports its own pending/error/Saved states. Failures
remove the material cover, retain drafts and permit retry. Other screens/fonts,
Object CAPS, quantities, manual overrides and frozen issued outputs stay protected.
Project object-name Title Case is presentation-only and preserves uppercase
acronyms/stored names. The existing technical metrics wrap without clipping R2.
Add Material and Add Work remain disabled placeholders. Earlier general
punctuation/Project-Partner-Client save capitalization remain pending.

## Prepared catalog architecture and interaction cost

Additive SQL `db/sql/2026_12_02_sheet_editor_catalog.sql` stores56 explicit source/
purpose/target compatibility rules over the existing catalog families. A single
server-only RPC returns normalized current reference positions, company items/
offers and pricing/default policies in the existing resolver contract. It is
company-scoped, rejects direct anonymous/authenticated execution and introduces
no parallel source of material prices. Dry-run transaction/rollback, ACLs and
application were checked before runtime publication; the old runtime ignores it.

Shared read cache: company key,60s TTL, at most8 entries. Compiled choices include
catalog revision and exact source group. Done explicitly refreshes the company
catalog and checks the selected option/price. Initial estimation or an owned cold
card can prepare the catalog via the existing2-worker material executor. At most
2 preparation futures are pending; records bounded to8 companies. A ready future
is reused. Preparation never blocks navigation, mutates an object, reruns a page,
or polls. It may finish after leaving because its read-only result serves that
company; UI responses after closed editor are cached and clear the pencil spinner.
No new timer/observer/background executor is added. Ready choices arrive in row
metadata; a normal pencil opens synchronously without a bridge/database request.
Cold fallback retains one existing owned editor request, without page cover.

## Evidence and remaining acceptance

Server measurements on frozen actual ADA: options for8 groups1.047s cold/.031s
cached. Live prepared RPC2.553s cold/.0059s cached,1 request,56 rules; selected
MDF18 replacement has exactly the same selection keys/material costs as the old
resolver control. Preparation is asynchronous, these are not measured production
click latencies. No paid model calls. Private operator receipts and controls are
in Documents `.artifact-work/labor-v5.5-refinement/`.

Full local and clean exact-SHA GitHub gate, official artifact and actual public
Core/wrapper parity remain mandatory before publication. Current owner acceptance
is pending. Browser scenarios cover local select/Cancel/no writes before Done,
synchronous prepared open, cold spinner/close/reopen, whole-stock rounding,
inline cross/gray fields/restore/Save/re-entry, three Approve states plus failures
and timeout recovery. Python covers all-material stock/derived exclusions, full
cost refresh, company cache isolation, bounded nonblocking preparation and DB
rules. Only explicitly superseded selector-trigger/name-display expectations
are changed; no suite/assertion/deadline/ruleset is weakened.
