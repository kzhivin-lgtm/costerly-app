# Labor V5.4: confirmation of saved results

Status: technical delivery verified; owner accepted the current V5.4 working cycle and requested a full checkpoint on2December2026.
Authorized by the owner on 1 December 2026: implement V5.4, check all three
Approve paths and unchanged Back, then deploy. Continuation of 3.17.4.6 and
3.17.4.8, no new product block. V5.3 was the delivery baseline. The separately verified V5.4 checkpoint now records owner acceptance of this stage; legacy deferred scopes remain deferred.

## Confirmed cause and scope

The V5.3 owner run showed an accepted approval followed by a browser readiness
timeout. The server action took 10.13 seconds, including 6.17 seconds writing
and 3.43 seconds preparing the return. The unchanged 15-second browser deadline
expired after the accepted write. The precise cause of the lost ready receipt
remains unknown. Recovery reopened the outgoing Object.

Purchasing previously used `material_review_order` as an approval queue.
Editing an earlier object truncated that queue and reset the entire tail,
including objects without changed costs. Explicit Save also invalidated every
Object/Labor cache. Approve then rebuilt Labor and reread Project prices.
Presentation cache absence was shown as Estimating even for terminal objects.

## Approved behavior and implementation

- Initial calculation and explicit Save finish shared-stock allocations before
  a result can be confirmed. The existing allocation engine and manual purchase
  overrides are retained. A stable saved object order replaces click order.
  The historic JSON field remains compatible; it represents allocation order,
  not confirmation membership. New snapshots identify the allocation policy.
  Editing one stock does not rebuild unrelated stock. No mass migration of
  existing estimates or issued documents runs during Approve.
- Approve verifies ownership, terminal status and the saved object revision,
  then updates only that object's confirmation. A conditional update rejects
  concurrent edits or a restarted calculation. It neither rewrites material
  lines nor recalculates costing. An accepted duplicate is read-only.
- Save then Approve confirms the saved result without another calculation.
  Dirty Approve uses one Save with its real dependencies, waits for its durable
  response, then confirms. A failed Save retains edits and does not approve.
  Legacy restored drafts retain their existing delta-save path.
- Save merges committed receipts into affected detail snapshots and refreshes
  the canonical commercial projection once before acknowledging Changes saved.
  Physical quantity/front changes prepare affected Labor views during Save;
  purchase-only and hours edits reuse ready views and their saved overrides.
  Unaffected neighbours and their approval flags remain cached. A genuine
  dependent cost change can still invalidate the affected neighbour.
- Warm Approve and unchanged Back return the cached Project. Background detail
  preparation is read-only. Terminal calculation status stays Review/Done while
  a missing view prepares behind the covered Object route. Project has no
  presentation-only polling interval; the actual estimation interval remains.
- The Save button displays a blue spinner before Saving. It stops on success
  and failure. No additional save overlay or heartbeat was introduced.
- Reload recovery uses the shared button style and a 24px text gap. For an
  Object-to-Project transition it reloads a validated, read-only Project route,
  never repeats the mutation. The watchdog remains 15 seconds.
- Project/Partner/Client disable native autocomplete. Existing scoped app
  suggestions, first-letter matching, transliteration, keyboard layout,
  one-error allowance, clear-on-focus and Escape/empty restoration remain.
  Company sharing and the underlying ownership schema are unchanged.

## Verification and acceptance boundaries

The targeted browser control passed both A→B and B→A, preserving both Done.
Twenty warm no-edit returns preserved prices and statuses with no Estimating
frame or new Object/Labor/Overhead preparation. Local unchanged Approve was
287–308ms, Save→Approve 286ms, dirty Approve 835ms, Back 297–338ms. These are
isolated local fixture measurements, not production latency claims.

The controlled lost-ready test let the write succeed, suppressed the Project
ready receipt, waited for the real 15-second timeout and recovered Project
without a second approval write. This does not reproduce the owner's unknown
original DOM/readiness failure.

Read-only replay of saved real ADA inputs preserved LED 5h + glass boxes 8h +
mirrors 3h = 16h. Glass I 1098.14₪, mirrors C 350₪ and 420.07₪ remain priced
through the catalog. Other Assumption, solid manufacturing/coating, manual
edits and frozen PDF/Summary are protected by the full regression gate.

Full exact-SHA local/clean GitHub results and actual public Core/wrapper
delivery are recorded below after completion. Owner Chrome form-history
suppression and authenticated production speed require the owner's run.

## Owner checklist

1. Open a ready object, change nothing and Approve. Return directly to Project,
   keep the same prices, show Done, retain the neighbour's state.
2. Change one material quantity or Labor hours, Save Changes, wait for Saved,
   then Approve. The second action only confirms the saved result.
3. Change a value and press Approve directly. Save once, confirm once and return
   to Project. The edited value must remain when reopened.
4. Confirm A then B, repeat in reverse order, then open/back ten times without
   edits. Both Done and all prices remain; no false Estimating.
5. During Save, the blue spinner appears inside the button and stops afterward.
6. In Project/Partner/Client, no email/numbers/browser-history popup. Existing
   scoped suggestions still work; blank/Escape restores the previous value.
7. If the rare transition timeout occurs, use Reload page. Accepted confirmation
   must remain saved and recovery should open Project. No need to force it.

The checklist was the release handoff. On2December the owner accepted the normal working cycle and explicitly requested a full checkpoint. Individual manual receipts for every checklist item are not inferred. Future UI punctuation and name capitalization are next-deploy only.

Candidate build: `labor-v5.4-b20261201225647-saved-result-approval`.


Preflight metadata diagnosis: native React acknowledgements can briefly restore
the previous name before the new value's own render arrives. Setter/event traces
identified React, not the autocomplete script, as the old-value writer. The
same rapid consecutive-edit failure was reproduced with the unchanged V5.3
metadata files, including a 150ms save delay. This is not a V5.4 regression.
The layout contract now observes the real server callback result through a
passive fixture-only receipt in the existing catalog marker, the completed
Streamlit render, DOM value and persisted value, before starting its next
independent edit. No product metadata pipeline, timeout, polling or observer was
added. The separate rapid-reentry edge is recorded in the authoritative backlog.


The approved early Review behavior also changed the readiness boundary in the
Objects UI control. The Dashboard zero-read/write/rerun assertion is retained;
the test first opens cold Review under the cover and returns from the fully
ready Object before measuring that independent click. The complete Objects
suite passed this control, including existing pricing, proposal and document
checks. No product code changed in either test-readiness correction.


Full remote browser verification also found the global `button` font rule
(`!important`) overriding the custom recovery font. The shared retry style now
uses the same explicit font precedence as other Costerly actions. The held
bridge placeholder control waits for the actual Object root, which is the
existing CSS scope, before retaining its zero-height/hidden assertions. No
watchdog or action timeout was increased and no assertion was removed.


Legacy compatibility control: changing only the global saved order could make an
untouched old draft stock project as two sheets instead of one, even with the
same line and object costs. This candidate defect was caught before publication.
Settled purchases now have a receipt on each affected stock line. Untouched
legacy drafts keep their previous project projection; already completed legacy
manual purchases retain their quantities/costs. Front edits use the same policy
helper. Three controls cover repeated unrelated Save, completed old manual
purchases and an initial shared sheet fully allocated before any approval.
77 focused calculation/export controls passed. No production estimate was
migrated or rewritten. The complete recovery suite also passed the font/spacing
and original 15-second watchdog controls.


The remote held-placeholder artifact confirmed a covered intermediate render:
Object markup coexisted with the outgoing Project DOM before screen CSS was
fully reconciled. Waiting only for an Object root was insufficient. The
transport-only material bridge skeleton is now hidden by the existing global
base stylesheet independently of route/root readiness. The original immediate
held-placeholder assertion is restored; screen timeouts and business skeletons
remain unchanged. This fixes the owning style lifecycle instead of delaying the
assertion.


## Published result

Runtime `789a54db2d095c3800e3bf8f46285738c3afa3eb`, build `labor-v5.4-b20261201225647-saved-result-approval`. Полный local gate:1703 Python/11 browser suites, 781.2s; clean exact-SHA GitHub1703/11, [UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/46764966841/job/143067982106), run46764966841. Официальный artifact перепроверен по SHA256/CRC и четырём shard receipts. Публикация через tools/promote_ui_release.py, protected main обновлён без обхода. Фактические Core, wrapper meta, executed wrapper и version.json совпадают; reload, вторая вкладка без Core и handoff прошли 2026-12-01T23:21:14.932Z. 2 декабря владелец принял текущий этап V5.4 и запросил полный checkpoint: быстрый Approve, нормальные переходы, работающий Saving spinner, отсутствие лишних/повторяющихся подсказок в Project/Partner/Client. Это owner-приёмка его обычного рабочего прогона, а не отдельная ручная квитанция на каждый автоматизированный сценарий. [Checkpoint V5.4](LABOR_V5_4_PRODUCTION_CHECKPOINT_2026_12_02.md).

Exact-candidate browser receipts:

```json
[
  {
    "scenario": "unchanged pair",
    "order": [
      "object-001",
      "object-002"
    ],
    "approveMs": [
      432,
      442
    ],
    "backMs": [
      368,
      382,
      355,
      376,
      368,
      363,
      385,
      366,
      374,
      379
    ],
    "noEstimating": true,
    "noNewPreparation": true
  },
  {
    "scenario": "unchanged pair",
    "order": [
      "object-002",
      "object-001"
    ],
    "approveMs": [
      448,
      431
    ],
    "backMs": [
      372,
      367,
      371,
      365,
      377,
      391,
      367,
      374,
      385,
      377
    ],
    "noEstimating": true,
    "noNewPreparation": true
  },
  {
    "scenario": "Save then Approve",
    "approvedMs": 421,
    "oneSave": true,
    "oneConfirmation": true
  },
  {
    "scenario": "dirty Approve",
    "approvedMs": 872,
    "oneSave": true,
    "oneConfirmation": true
  },
  {
    "scenario": "dirty Save failure and retry",
    "retainedEdits": true,
    "noPrematureConfirmation": true,
    "oneConfirmation": true
  },
  {
    "scenario": "lost ready receipt",
    "watchdogMs": 15000,
    "recoveredProject": true,
    "oneConfirmation": true
  }
]
```

An earlier identical local run completed the functional assertions but timed out taking the final diagnostic screenshot. The unchanged candidate passed the full rerun; no tests or timeouts were relaxed. Screenshot infrastructure root cause is unknown.

Local runtime/test sources match the candidate. Existing unrelated notes remain uncommitted; the official GitHub checkout is clean. The V5.3 metadata rapid-reentry edge remains a separate pending backlog item, not a claimed fix.

## Owner acceptance and preservation,2December2026

### Labor V5.4: принят рабочий цикл и запрошен полный checkpoint

**completed: owner acceptance текущего этапа2декабря2026, продолжение3.17.4.6 и3.17.4.8.** Владелец подтвердил быстрый Approve, нормальные переходы без прежнего ложного Estimating в его прогоне, Saving со спиннером и отсутствие лишних/повторяющихся значений в Project/Partner/Client. «Всё достаточно хорошо работает», «делаем полный checkpoint». Это закрывает текущую live-приёмку обычного цикла. Не приписываем владельцу отдельные три Approve, оба порядка, десять Back, forced timeout или все языковые примеры, они покрыты техническими тестами либо остаются unknown как owner-проверка.

[verified] Runtime `789a54db2d095c3800e3bf8f46285738c3afa3eb`, build `labor-v5.4-b20261201225647-saved-result-approval`; local и clean exact-SHA1703/11 passed, фактическая Core/wrapper parity и handoff подтверждены. Полный checkpoint сохраняет точные Git/ZIP исходники, evidence, контрольные входы, прежний V5.1 с V4.11, отдельные чужие notes-правки. Независимо восстановленный runtime прошёл1703 Python checks и network-blocked Materials4/Detection3 replays. [Checkpoint V5.4](LABOR_V5_4_PRODUCTION_CHECKPOINT_2026_12_02.md).

Пунктуация UI и заглавная первая буква названий записаны только на следующий деплой в TODO; функциональный код и production сейчас не менялись. Отдельная ранее существовавшая metadata ACK race не закрыта. Исходная редкая потеря ready не объявлена диагностированной.


The universal timeout page and its button remain present. The owner's latest clarification concerns punctuation, not deletion or resizing. Earlier exact action-token parity wording was inaccurate: recovery currently uses42px/6px while generic action tokens use56px/10px. No new geometry, typography or runtime change is included in this checkpoint.
