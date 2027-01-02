# ToDo: незавершённые задачи

Единственный актуальный бэклог. Обновлён8декабря2026.
Выполненные результаты находятся в [Done Log](DONE_LOG.md), состав публикаций
в [журнале версий](RELEASE_HISTORY.md). Исходные записи сохранены в
[историческом журнале](LEGACY_WORK_JOURNAL_2026_11_29.md#source-todo).

Статусы: **active** (делаем сейчас), **pending** (запрос сохранён),
**blocked** (нужна зависимость/решение), **deferred** (отложено до указанного
условия). **unknown** означает, что текущая приёмка не подтверждена.
Приоритеты: P1 высокий, P2 обычный, P3 низкий. Приоритет не разрешает начинать
задачу и не отменяет отложенный статус. Существующие номера работ сохранены;
релиз Labor V3.12 и номер работы 3.17.4.6 относятся к разным системам.

## Ближайший план

### Model calls across all cycles

**P1, active, cross-cycle model diagnostics, Detection 13.4.4, 27 Dec 2026.**
[owner approved] Build and deploy to staging. Assess from the owner's
fresh RFQ. No additional paid replay or production publication.
[owner] Make every Claude call and failure traceable in development
and QA, including Detection, all checks, Membership, Calculation and
other callers. Include OCR diagnostics in the same run history.
[verified] 7077c84 routes the SDK through messages.create, stream and
count_tokens in agents/anthropic_adapter.py. Offline SDK 0.111.0 tests
reproduced identical RuntimeError classifications without verification
receipts for HTTP 400, 429, timeout and connection errors. A 429 followed
by a 200 retained only the last response at the application boundary.
Counting returned None on HTTP 400. Calculation can time out before
its worker returns. Provider success and application acceptance differ.
[implementation] Reuse app_runtime_events, server logs and agent_usage_events.
Identify run, estimate, stage, batch or zone, logical call and individual
HTTP attempts including nested retries and fallback. Carry context
across workers. Preserve request IDs, redacted errors and validation
paths, request and contract fingerprints, queue and stream timings,
usage when known, and accepted or rejected outcomes. Log missing or
late responses and audit persistence failures independently. Avoid
plaintext document contents or secrets in routine logs. QA request and
response bodies stay on the designated QA instance only, gzip by call ID
under /tmp/costerly-qa-model-calls with owner-only access, a 512 MiB
capacity and seven-day expiry sweep. Redeployment can remove them sooner.
The private archive is best effort. No uploads to the shared database.
Check server.model.qa_archive for storage errors. Link events by
metadata.rfq_run_id and metadata.call_id. Only the original usage
ledger is billable. [verified] Mocked 400 responses on streaming and
token count retain status, request ID and type. A mocked 429 then 200
kept both attempts. Fresh staging behavior requires an actual run.
[acceptance proposed] A single run lookup explains the actual sequence
from input to outcome, including parallel calls, no response, partial
stream, invalid reply, rejections and unavailable storage. A replay
or a logging failure must never resubmit inference or double cost.
No change to model settings or workflow planned with the audit.
[verified gap, P1, 1 Jan 2027] The local Floor 06 16.0 A/C experiment
called the SDK directly. Those requests bypassed the Costerly event hooks
and captured no nested provider message. A local control now preserves
the application adapter, HTTP hooks and a private error receipt with zero
retries. Both real bodies passed simulated 400 checks. The separately
approved text-only 16.0 schema check verified one live failure through
the standard local runtime logger. The request ID, attempt, status and
type match the private nested message receipt. No shared writes.
The three subsequent probes also recorded complete local traces, including
the new array schema accepted with a token cap. This verifies only the local probes.
See the
[16.0 incident](DETECTION_BENCHMARK.md#detection-160-floor-06-ac-1-jan-2027).

**P1, active, owner decision 26 Dec 2026.** Review each model call by task
and output. Identify the actual next consumer, the decision it changes and
the effect of omitting it. Distinguish audit storage from downstream use.
Check one changed field at a time offline before proposing a change. Start
with Discovery and apply the same review as each subsequent call is revisited.

### Calculation, Wooden Heart and Labor 11

**P1, active. Wooden Heart staging scope, owner target morning of 22 Dec 2026.**
The owner narrowed the next experiment to the hall wardrobe and TV unit.
Evaluate product composition, part instances, measurements, specifications
and quantities by intended material. Keep catalog binding and final pricing
for a later pass. The owner accepts examining a defensible high allowance for
uncertain preliminary quantities. Exclude duplicate supply, unrelated items
and invented hardware. Compare saved inputs and fresh UI uploads separately.

**P1, active. Labor 11, simplify Calculation.** The owner requested starting
Labor 11 and explaining the last 10.3 failure first. See the completed audit
and its Labor 11 diagnostic baseline in the project workspace,
`LABOR_11_CALCULATION_AUDIT_2026_12_21.md` and `outputs/labor-11-audit/`.
The 60% to 58% overlap experiment restored two drawers but yielded oversized
bottoms. Supplying existing section widths to the shelf helper restored the
TV shelf count in isolation but gave the wrong material. Neither is a fix.

**Owner decisions.** Use general physical relationships across files, products,
languages and layouts. Keep benchmarks out of runtime decisions. Use Front
before Understanding with original evidence. Remove the 60% parent overlap veto
and keep uncertainty local. Assemble selected views by the plan before issuing
parts. Count common parts once while preserving the original cards and choices.
See the project manifesto and `outputs/labor-11-audit/LABOR_11_CONTRACT.md`.

**[verified] P1, active, quality.** The one approved live series is spent.
The local series on `codex/labor-11` completed all 18 calls. First pass returned
20 hall, 0 TV and 5 kitchen rows. After deterministic corrections, replaying
the same responses with 18 matching request fingerprints gave 32, 13 and 55.
One island footprint, two occupied wall runs and seven TV shelf spans are
represented. The 225 archived control rows retained their roles, quantities,
dimensions and material hints. No fresh repeat, UI, purchasing or release
acceptance. No customer estimate is ready. See `outputs/labor-11-audit/FIRST_SERIES.md`
and its per-part review and demand CSV.

**[verified] P1, active, benchmark follow-up.** The owner requested a comparison
through the actual Object Details row builders. See
`outputs/labor-11-audit/BENCHMARK_COMPARISON.md`. The offline Elements projection
shows 20 hall, 13 TV and 46 kitchen rows. The hall Materials projection has 11
purchase lines plus two policy rows. All three plans require review. The
TV stone and island HPL hints have no effect on the stock selected in two
controlled comparisons. The wall and island name shelf zones but issue zero
shelf parts. Track physical coverage separately from purchase coverage. The
agent recommends tracing the first material substitution before changing
recognition. Browser and fresh-upload behavior remain unverified.

**Open acceptance.** Keep the differing section and detail readings attached
to the intended physical element across selected cards. Resolve missing or
duplicated material demand, equipment openings, ambiguous shared fronts,
exposed returns and hardware. Measure quantities against the benchmark,
including independent products and repeated views. Preserve access controls,
ignored items, versions, purchasing and saved estimates. Detection was fixed at 11.19 for the baseline.
The 11.19 TV upload reached File Review but failed the single-item requirement.
See the two Detection findings below.

**P1, active, owner staging evaluation.** [verified] Labor 11 with Detection 11.19
reached staging at `407fdd33`, previously `d7432198`. Both GitHub UI gates
passed. Pages and Railway agreed on the commit and Chrome verified login
and reload. The owner retried the wardrobe and ran the kitchen. Both working
estimates require review. The TV stopped before Calculation. The owner
requested diagnosis and comparison before changing ownership. See the workspace
record `outputs/labor-11-audit/STAGING_OWNER_RUNS_2026_12_22.md`. The owner
approved a staging release and one isolated fresh wardrobe and TV series
up to $2 combined. Do not save customer projects or touch production.

**P1, active, Detection 11.20 compact replies and Calculation.** The owner reported a wardrobe upload
failure on 21 December at 23:26 UTC. Discovery exhausted 8,192 tokens before
the value of a coordinate. The second upload also exhausted 8,192 tokens.
Its cutoff was inside a string, so the existing retry ran and succeeded at
7,559 tokens. The owner requested short JSON across Detection and Calculation,
including retries. Keep the original downstream fields and decisions.
The local candidate expands compact replies for all scenarios and configurable
OCR annotations. Eight Discovery records and 24 Front and Understanding replies
round-tripped offline. The successful wardrobe example fell from 7,911 to
4,443 characters. The unit gate passed. See the staging comparison for three
additional pre-existing test failures. Provider acceptance, token savings,
first-attempt completion and recognition remain unverified. Check against
the authorized series. Keep the current grouping algorithm and clarify
caption coverage and supporting detail in the existing instructions.

**P1, active investigation, TV product ownership.** The owner reported four TV
cards instead of one. The primary review separated component sections and
the publisher promoted two material samples to standalone items. Check that
supporting evidence stays accessible without creating extra items, including
on sheets with multiple independent products. A same-sheet comparison could
complete without affecting that partition. Preserve the two shelf sections
and both material samples as evidence for their intended parts. The proposed
short reply change alone cannot establish ownership. No grouping change approved.
The first 11.20 QA attempt called a rendering a title block, then drew an
inverted second box over it. The overlap guard stopped the correction.
The owner approved one TV retry within the original combined $2 ceiling.
Clarify only the existing anchor instructions and retain the overlap guard.

**P1, deferred by owner, kitchen.** Resume when requested. The owner wants
repeatable assembly without new stages, file-specific rules or a return to 12.x or 13.x.
Use the 11.x behavior as the basis. The relevant grouping and binding functions
matched in 11.9 and 11.19. Three readings yielded 4, 4 and 2 cards. Incomplete
OCR changed routing. Technical plan coverage varied even on the ordinary route.
The only local item on the finish sheet received notes intended for the kitchen.
Test existing inventory, ownership and Calculation handoff separately. Protect
independent items and true single-page documents. Check both island faces,
one shared worktop, wall passage and targeted finish notes in Calculation.
Manually passing scoped text worked offline. It does not establish recognition.
No ownership change approved. Kitchen run `85a65232` produced 25 wall rows
and zero island parts, ILS 5,796.72 ex VAT. The wall included the 960 mm
opening and the island lacked a usable envelope. Saved inputs reproduced
the working bill and cost.
See `outputs/labor-11-audit/FIRST_SERIES.md` and the staging comparison.

**P1, active evaluation, wardrobe and TV Calculation.** The owner approved
Labor 11.1 for the next staging experiment with Detection 11.20.
Wardrobe run `4a80bbb2` had 28 Parts rows,
16 Elements and ILS 7,041.67 ex VAT. A shared plinth and two local widths
prevented the section split. Manual section assignment restored shelves,
pull-outs and handles but left 20 hinges. Assigning consistent fixed roles
across the repeated Front observations as well yielded 32 rows and 12
provisional hinges. **Owner clarification.** Treating the two fixed fields as
doors with hinges is acceptable for this estimate. The actual surface areas,
finishes, shelves and hardware remain essential. Six hinged fields with manual
section and face dimensions gave 34 rows, 18 hinges, two handles, two acrylic
sheets and one oak-veneered sheet. Neither exact row count nor perfect motion
classification is required. The 11.0 overview reached Understanding only
on fully selected sheets shared by multiple cards. A single-owner overview
experiment preserved selection boundaries in the two samples. [verified]
11.1 produced 34 rows, six local shelves, two pull-outs and two handles.
Fresh QA at `ae080667` detected one wardrobe. Discovery finished in 5,327
tokens. Two faces initially inherited the full envelope. The rule against
creating duplicate faces also blocked measuring existing ones. Restrict
that guard to creation. The same responses now yield two acrylic sheets
and one veneer sheet with 18 provisional hinges. Verify on staging.
TV replay retained seven 30 mm spans and separated the lower shelf profile
from sheet thickness. Stone subtype needs review. Check the recess, shared supports and actual
inventory. Compare the same captured answers before and after changes.
For TV, preserve seven shelf spans, two distinct section
profiles, one lower shelf and the specified material. The original stone text
alone still led to plywood pricing in a local test. See the paired experiments
in `outputs/labor-11-audit/STAGING_OWNER_RUNS_2026_12_22.md`.

**P2, pending, staging availability during updates.** [verified] The owner saw
an update warning while Pages served an older build than Core. Railway QA and
Pages QA success reports were 116 seconds apart. The same-tab failure and
recovery were reproduced. See `outputs/labor-11-audit/FIRST_SERIES.md` in the
project workspace. Only report readiness once both revisions agree and the
browser opens the app. A change to the rollout order or refresh logic would
need a separate decision. Preserve active calculations and avoid reload loops.

**P2, deferred by owner. Calculation cost optimization.** Revisit after quality
can be measured on the accepted physical inventory. Retain stage and document
timings, usage and costs with the evaluation.

[verified] Незакоммиченный опыт после 10.3 не прошёл приёмку. На сохранённых
ответах первичные запросы совпали 18/18, изменённые Review не воспроизводили.
Шкаф 32, кухня 29, ТВ 4, в закупку попали 65/65, готовы 0/3. У ТВ семь
полок теряются при обработке нескольких пролётов. В кухне два найденных
по контурам ящика дали дно 1048 мм для секции 800 мм в локальном опыте.
Проверять ширину секции, обе стороны острова, выноски и лист отделки.
У шкафа проверить стыки стоек, верхние механизмы и 17/18 мм.
Для непосчитанных карточек проверять выдачу и повторное открытие отдельно
от локальной суммы всех вспомогательных расчётов.

#### Исходные проверки Labor 10.2.3 и 10.3, Detection 11.18 и 11.19

[verified] 21.12.2026 собран исходный бенчмарк в рабочей папке
`outputs/labor-10.2.3/lev-benchmark/benchmark.md`. Диагностика в
`diagnosis.md`, измерения в `baseline.json`. Готовых смет 0 из 3.
Шкаф разобран ниже. Обе попытки ТВ-зоны остановлены HTTP 400 в same_sheet
на схемах 28 и 36 пар. Кухня `run_589db8589cea41fe9d00dc3928eea9ad`,
образец Milano выделен отдельно, требования листа 115 не дошли до кухни.
Остановка на measurement coverage, 64 повторных ссылки. Локальные проверки
с изоляцией повторов без новых вызовов Review дали 0 деталей. Регистрация
смешанной мебели не связала три развёртки с планом. Сборка полного запроса
локально не воспроизвела его серверный хеш. Это исходная проверка 10.2.3.

**P1, blocked. Выпуск на staging приостановлен по результатам приёмки.**
[Критерии и ограничения проверки](LABOR_10_3_ACCEPTANCE.md). По просьбе владельца
сначала проверить свежие ответы до публикации. [verified] Кандидат `d138808b`,
21.12.2026, локальный цикл с реальными OCR и Claude и каталогом Wooden Heart.
Готовых смет 0 из 3. Сводка и журнал в рабочей папке
`outputs/labor-10.3/results.md` и `outputs/labor-10.3/metrics.json`.
Через интерфейс staging проверять после исправлений и решения о выпуске.

* **P1, pending. Understanding → Parts, исходная 10.3.** [verified] По запросу владельца
  разобраны два расчёта кухни и один ТВ на сохранённых ответах 10.3,
  совпали отпечатки 26 из 26 запросов. В первом разборе все 50 предложений
  об изготовлении стали review, прямой путь вернул 19, детали получили 7.
  Ни одна из 18 предложенных связей с родителем не стала рабочей.
  После создания строк потерь нет, 28 из 28 в закупке. Подробности
  в рабочей папке `outputs/labor-10.3/understanding-to-parts.md` и `trace.json`.
  Согласованный позднее опыт со структурированными ролями выполнен локально
  и остановлен. Итог выше. Сохранение принадлежности и масштаба размеров
  до раскроя, разделение пропуска и противоречия остаются критериями.
* **P1, pending. Шкаф и ТВ.** При штатных тайм-аутах в первой серии оба источника OCR
  недоступны, резервный разбор дважды вернул оборванный JSON на 6 144 токенах.
  Проверить отказ обоих источников. Следующие результаты получены с увеличенным
  ожиданием OCR только в тестовом скрипте.
* **Шкаф на d138808.** 32 строки из 32 дошли до закупки, ₪5 348,46.
  Сверить пять замечаний этого входа отдельно от 11 в последнем повторе, связи требований и толщину
  торцевых полок (17 мм в Parts, лист 18 мм в закупке).
* **Кухня на d138808.** Штатно 4 строки, в повторе 24 строки только корпусов.
  Обе стороны острова пришли раздельно без плана, лист отделки стал изделием.
  В обоих случаях без уточнения те же потери. Проверить передачу видов,
  отделки и габаритов до Parts, фасады и фурнитуру до закупки.
* **ТВ на d138808.** [verified] Реальный HTTP 400 восстановлен, 36/36 пар,
  0 строк. Проверить размер, объявленный повтором без основного значения,
  и назначение каменной полки. Диагностический выбор четырёх первичных
  показаний дал 9 строк с неверной глубиной и лишним корпусом.

**Контрольные точки на архиве.** Замеры
21.12.2026 учитывают все изменения, включая исправление двух лишних дверей.

* Шкаф `run_87e6f865c91d48a492837f3a59594a3d`. Переход 24 → 32 строки
  без потерь, шесть полок с требованием дубового шпона и две панели.
  Частичная себестоимость ₪4 200,73 → ₪5 348,46. Открыто 8 замечаний.
* Кухня. Сохранились 145 показаний, дошли 8 строк двух корпусов.
  Глубина третьего спорная (500 и 850 мм). Воспроизведение с пустым ответом
  на уточнение. Проверить реальный ответ, принадлежность планов, остальной
  состав, фасады, отделку и перенос требований на закупку. Не выдавать
  неполный результат за готовую смету.
* ТВ-зона. Разделение после отказа компилятора проверено на обоих наборах
  пар, синтетические формы приняты провайдером. Свежие результаты выше.

**Предыдущие наблюдения по шкафу.** До 10.2.3 прогон шкафа не прошёл приёмку состава.
Исходная версия для сравнения 10.2.1. Выпуск в прод
требует отдельного решения владельца. Шкаф прихожей, 21.12.2026,
`run_c815f71a6b414070a3365513832a9917`. Единицы верны. От Continue to Project
до записи цены 155,2 с, момент показа в браузере неизвестен. Локальный повтор
свежего ответа совпал со staging (14 строк Parts, ₪2 270,94 без НДС).
Три прежних ответа с тем же полным каталогом дали 30/31/30 строк,
₪5 907,14 / 5 932,52 / 5 918,30. Прежние суммы на неполном снимке цен
не использовать для сравнения. Все суммы предварительные.
До публикации все три отчёта имели composition_check.complete=false
и no_actionable_conflict при 11, 6 и 13 замечаниях. Пропуск Review
не подтверждает полноту. Для приёмки разобрать каждое замечание по исходным
элементам и количествам, отделить повторы и границы от реальных потерь.
Статус перехода в Parts фиксировать отдельно от получения цены и прохождения CI.
Проверить привязку фасадов к корпусу между видами, тип верхних панелей,
размеры фасадов, петли и ручки. Проверить на свежем ответе шесть боковых полок
и переход дубового шпона в закупку. Сверить внутренние полки,
неподвижные панели, исполнения и реальные цены кромок ABS, PVC и шпона 24 мм.
Ниша робота задаёт геометрию, сама по себе она не закупочная позиция.
Расхождения сохранять в аудите. Частичный итог не считать полной сметой.
Аудит перехода в Parts выполнен. В run_c815f71a6b три контура отклонены
до привязки через дочерние элементы, в Review переданы ручка и цоколь.

[verified] 10.2.3 опубликована на staging 21 декабря 2026. Коммит
`d7432198b4c449099d11f4b2b1a48e358c550ff8` прошёл
[проверку кандидата](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/50874363298)
и [проверку staging](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/50875837122).
В браузере подтверждены страница входа и версии оболочки и Core.
На рабочем сайте осталась 8.13. [Критерии](LABOR_10_2_3_ACCEPTANCE.md)
и [результаты по входам](LABOR_10_2_3_RESULTS.md). Сверка экземпляров между
видами, защита при Review и привязка отделки проверены на сохранённых ответах.
Четыре архива шкафа дали 32/32/33/32 строки. На двух реальных ответах ранний
кандидат получил 19 и 0 строк. Окончательный код при повторе тех же ответов
дал 32 и 32. Все суммы остаются частичными. Сохранены 225 исходных строк
Furniture 2, ADA и Gruzenberg и ещё 38 на двух дополнительных ответах.

Открыто в рамках той же задачи. Отделить реальную дополнительную полку от
границы отсека, уточнить тип открывания и петли, согласовать толщины 17/18 мм,
проверить незакрытые ссылки на цоколь и производственные пометки.
В проверке без Front возвращена подписанная штанга по однозначной привязке
на внутреннем виде. Открывание дверей остаётся неподтверждённым.
[verified] Сравнение с шестью локальными повторами выполнено 21.12.2026.
Staging `run_87e6f865c91d48a492837f3a59594a3d`, 24 строки вместо 32–33,
₪4 200,73 без НДС вместо основных ₪5 348,49. От клика до записи цены
165,39 с, до завершения на сервере 169,06 с. Показ цены в браузере неизвестен.
Боковые виды 002 и 003 начинаются ниже подписей. Оба OCR сохранили текст,
но он не привязан к видам. Вход Labor содержит 0 локальных подписей против
35 в S21. Understanding и Front распознали полки, Front также увидел панели.
Повтор с Review и без его поправок дал те же 24 строки и цену. При возврате
подписей в рамки и привязке в памяти восстановились 6 торцевых полок со шпоном
и 2 панели, 32 строки, ₪5 348,46. Разница ₪0,03 объяснена шириной створок.
Прежний тест без label у Front сохранял исходные подписи OCR. Сравнение
и построчная сверка в рабочей папке outputs/labor-10.2.3/staging-87e6f865/.
Предложение, пока не согласовано. Проверить передачу однозначной соседней
подписи с сохранением геометрии и защитой от чужой подписи. Сохранить 24 строки
и вернуть обе недостающие группы без дублей. Выкладки и новых вызовов не было.
Два ранее разрешённых расчёта использованы.

**P1, pending.** Владелец запросил оценку ADA по полным старым расчётам.
Сопоставление со стендовой версией на доступной витрине выполнено. Для приёмки
обоих предметов нужен также сохранённый вход прямой тумбы совместимого формата
и результаты Front. Проверить две основы зеркал, подсветку по месту и длине,
толщину и материал деталей. Известную лишнюю столешницу старого расчёта
не использовать как целевой результат.

### Изолированная тестовая площадка и выпуск стабильной версии

**P1, active, owner release instruction 26 Dec 2026.** Ask for explicit
approval before each deployment, including isolated staging. Local testing
and approval of a proposed fix do not authorize deployment. Keep production
approval separate and specific to the tested revision.

**P1, active.** 16 декабря владелец разрешил второй сервис с оплатой по фактическому расходу. По запросу владельца оставить `app.costerly.ai` и `core.costerly.ai`
для партнёров. Проверять новые версии отдельно и переносить только проверенный
коммит после подтверждения владельца и штатного UI release gate.
[verified] При проверке 15 декабря `staging.costerly.ai` открывает рабочий Core.
Единственное окружение Railway с именем `staging` обслуживает продакшен.
Владелец подтвердил обязательный порядок выпуска через стенд, затем отдельное
согласие на перенос проверенной версии. Локальная проверка маршрутов выявляет
общий рабочий сервер у двух доменов. 16 декабря локально прошли 3145 штатных
unit-тестов и 12 отдельных проверок стенда. Включение новых тестов в CI пока
не согласовано. Второй сервис `costerly-qa` создан в пустом окружении `qa`
текущей подписки, включён автосон. Локальный запуск проверяет ветку, окружение
и отдельный проект Supabase. Нужны подключение тестовой базы, развертывание
ветки staging и переключение тестового домена после проверки.
Приёмка требует проверить, что публикация тестового коммита и действия тестового
аккаунта не меняют рабочую сборку, данные, авторизацию и события партнёров.

### Detection 13.3 and 13.3.1, OCR transfer and island boundaries

**P1, active, owner run evaluated 26 Dec.** Detection 13.3 on 13.2.2
`e25437d`. Keep all five input sources. Use Haiku 5.5 for Claude calls
throughout Detection, including conditional review, Membership and its
follow-ups, retries, Naming and Document Identity. Keep Calculation and
Membership grouping rules unchanged. No ADA branch or Sonnet fallback.
Revisit a general solution only if benchmarks warrant it.

Owner approved 13.3 for isolated staging only on 26 Dec.
Owner TV unit run `1eedb62f` was compared with `6423134d` on the identical
PDF. No production approval or permission
for agent-initiated paid inference. **Deferred** by
the owner, comparisons with 11.21 until the model choice is controlled.
After approval, compare fresh owner runs on this sheet and other layouts
against the physical references below. Track elapsed time and per-stage
tokens separately. Do not use cost or a change of model as evidence of
better recognition. Test repeatability before accepting a checkpoint.

[verified] **Keep for live testing.** Two offline replays of the accepted
initial Discovery answer from `6423134d` produced the same local inventory
and geometry. Evidence was remapped by location and text. Two obsolete
links were removed, one to the rejected Rapid reading and one to the
corrupt paragraph. No replacement links or extra islands were supplied
by the fixture. Provider responses downstream were mocked. Detection Gate
checked all 32 blocks against staging. 18 block revisions changed,
including blocks that share code. Its 542 offline tests passed. The
separate, overlapping application suite passed 4,100 unit tests. The project benchmark stores per-region
measurements in `benchmarks/detection/tv-unit/6423134d/local-13.3-metrics.json`.

[verified] **Staging deployed, 26 Dec.** All 11 local browser suites
passed on clean commit `cc01d79c7db43e4f4a213468d23be556da3a58f1`.
Candidate Detection Gate 51939713020 and UI contract 51939713058 passed
before the staging push. Staging had no enforced branch checks. Detection
51941085654 and UI 51941085663 passed on staging. Cloudflare Pages QA
160592124982 and Railway QA 8861081948 succeeded. The live staging shell
and server revision matched the commit, the iframe pointed to staging Core
and health returned ok twice. Build `labor-v14.3-detection-v13.3-b20261226102043-qa`.
Main stayed at `fb86692b`. No agent-initiated model run.

[verified] **Live TV benchmark, partial pass.** Compare the saved owner
runs in `benchmarks/detection/tv-unit/1eedb62f/staging-13.3-metrics.json`.
The offline replay below used a different Discovery response.

- **Keep OCR selection and label expansion.** Both runs had five sources,
  21/21 values entering Discovery, words on 22/22 raster lines (one list
  dash differed), 24 stamp tokens, one raster and 17 vectors. The base
  fact list improved from 15 to 17 drawing labels. Including supplementary
  RapidOCR, saved observations improved from 16 to 17 because Rapid had
  already preserved the plan 4000. Front 1600 replaced 0091. The two
  incorrect stamp names and broken Russian paragraph disappeared.
  All 17 labels fit the correct outer boxes, including the shelf 30 mm.
- **Missed the goal, verify links and geometry before accepting.** Both
  found nine graphical islands. Correct context increased from two to
  three. The materials heading had no owner and the local heading rule
  skips unlinked text. Correct text links rose from 19/22 to 21/22.
  Haiku corrected floor_plan to top_view but preserved eight extra links
  on the front (three side, five top) despite flagging the error.
  [verified] This is a Discovery ev-list error. Registry projection drops
  ev. In saved cycle facts SF00044–46 belong only to the side and
  SF00047–51 only to the top. None belong to the front. The model's
  extra references did trigger review. They do not demonstrate incorrect
  downstream ownership. The whole-raster patch duplicated neighbors and
  was rejected. Description
  and stamp pointed to disjoint graphic candidates. The three projection
  cores averaged 74.1% IoU vs 65.3%. Front omitted the detached slab and
  top retained four external dimensions. Retest with this saved answer.
- **P1, active, Detection 13.3.1, deployed to QA staging on 26 Dec.** Owner
  approved the prompt, schema and all readers through selective rereading.
  Owner TV unit run `55d59691` on `18d2e63` assessed against 13.3
  `cc01d79`, run `1eedb62f`. Cross-file verification and owner acceptance
  are pending. No production release or agent-run inference. Membership
  and Document Identity remain deferred.
  - **Keep.** Both replies use the same island fields (t, core_bbox,
    bbox, optional mods). Python issues IDs and derives local coverage
    after projection and correction. Merged OCR and candidate IDs are
    inputs. Only explicit exclusions require region_id and why.
    dimension_unit replaces drawing_scale only when Python needs a vote.
    Keep detail as a modifier. Resolve parents later by Python ID. No
    parent call or kv extraction here. The full stamp remains an island.
    Revisit the separate fixed corner crop at Document Identity.
  - **Keep.** A padded number can touch the wrong neighbour. Send the
    local conflict for verification instead of expanding on that contact.
    Do not count the same conflict again on a PDF backdrop. Separate
    captions before looking for a dimension gutter. Preserve clipped
    strokes at shared core and outer edges after rescaling. Recompute
    missing readings after a correction. The existing Gate now maps
    field paths to prompt rules, readers and tests. 16 of 32 blocks
    revised (1.1, 3.1 through 3.8, 4.1 through 4.6, 5.1).
  - **[verified] TV unit, run 1eedb62f.** Two fresh Haiku Discovery
    calls on the same page with the saved 13.3 OCR. One fresh Haiku
    verification for the disputed 30 mm between sections. Reused this
    answer for the identical second verification request. Replayed both
    through final local edge protection and reread selection. No new
    OCR, grouping, Identity or Calculation calls. All five inputs present,
    21/21 dimension positions, 22/22 lines by words (one missing dash),
    24/24 stamp tokens, 17/17 vectors and the raster preserved. Zero
    eligible reread crops. All 129 paired readings, directions and
    corroboration matched the original. The publisher watermark remains
    on the page outside the islands.
  - **[verified] Keep on this case.** 12 initial islands each time.
    Python recovered the shared materials heading. Both final outputs
    matched 13/13 types and locations vs 12/13 on staging. The corrected
    shelf includes 30 mm. All 17 drawing labels stayed inside their own
    boxes, extra dimension references fell from eight to zero. Mean core
    IoU on front, side and top rose from 74.1% to 96.3%. All cores matched
    across the two replies. One diagram envelope varied by one pixel.
    Four envelopes include 98.7% to 99.9% of their hand-marked reference
    rectangles. No labelled dimension or caption was clipped in scoring.
    Evidence under `benchmarks/detection/tv-unit/1eedb62f/` in
    `local-13.3.1-metrics.json` and `tv-unit-13.3.1-overlay.png`.
  - **[verified] Local checks.** Detection Gate against cc01d79 passed,
    565 nested tests and two gate tests. Python release suite passed
    4,101. Broad collection passed 5,015 with 11 failures reproduced
    on the unmodified 13.3 source (UI, pricing, catalog and Estimation
    handoff). Updated two obsolete Discovery test fixtures, including
    the model-to-source pixel conversion.
  - **[verified] Staging release.** Synced the shell and runtime build labels.
    Released `18d2e631aa4df91faf1ceefecded92f53e33c7d1` with build
    `labor-v14.3-detection-v13.3.1-b20261226124942-qa`. Local release
    checks passed on this SHA (4,101 Python tests and 11 browser suites).
    Candidate Detection 51950156836 and UI 51950156862 passed. Navigation
    initially failed at Save Prices after a simulated error and passed a
    retry on the same SHA. Cause unknown. Checked both gates before updating
    staging because the branch has no enforced rules. Staging Detection
    51951820419 and UI 51951820558 passed. QA Pages 160625767888 and
    Railway QA 62592742198 succeeded. Two public checks confirmed the
    wrapper, manifest, QA iframe host, health and matching server SHA
    at 13:07 and 13:08 UTC. Main stayed at fb86692. No production release.
  - **[verified] Owner staging benchmark, 26 Dec, keep on this sheet.**
    Matched PDF and 200 dpi raster hashes. Five sources complete. All 85
    merged readings and ten candidate boxes matched 13.3. Six of 129
    paired records changed confidence only. Both runs captured 17/17
    drawing labels, four sizes in notes, 22/22 lines by words, 24/24
    stamp tokens, the embedded raster and 17/17 vectors. One list dash
    persisted as a separate equals sign. Two side dimension boxes remain
    broad. No additional crop reread was requested.
  - **[verified] Retest first-pass coverage.** One valid Discovery call
    instead of two. Both accepted replies identified 12 islands. Before
    repairs 13.3.1 missed seven captions entirely and left both section
    dimensions out of their boxes. Python recovered captions and the
    materials heading. One verification call restored the 30 mm and
    200 mm labels. Final coverage and correct types rose from 12 to
    13 of 13. Zero extra islands. Mean IoU of the same 12 outer boxes
    rose from 92.8% to 94.2%, the three main cores from 74.1% to 96.4%.
    All 17 dimension labels remained inside their respective boxes.
    Extra dimension records went from eight to zero despite two partial
    overlaps. Cores differ by at most 1 px from the two local trials,
    outer boxes by up to 32 px. No claim of identical geometry.
    Evidence in `benchmarks/detection/tv-unit/55d59691/` under
    `staging-13.3.1-metrics.json` and `tv-unit-staging-13.3.1.png`.
  - **P1, active, owner samples.** Report four criteria only: OCR
    completeness and accuracy, island coverage and boundaries, island
    types, and selective rereading. For each conflict, check whether
    rereading was warranted, triggered and resolved the disputed value.
    A successful response alone does not establish a correct resolution.
    Keep owner summaries short. Exclude Membership and timing unless asked.
  - **[verified] Hall wardrobe, staging 13.3.1, run `e3dcd31f`, two
    sheets, missed the goal.** All 24 graphical dimensions present in
    Discovery readings (15+9), alongside wrong 081 081 for two ~180
    labels. Five disputed rereads. Page 1 Mistral annotation 3 malformed,
    OCR event failed. Paired crop data also contain spurious 60 and 4 mm.
    Both headings, two side captions, top caption and pull-out shoe shelf
    callout remained outside final boxes. Page 2 isolated 1000/360/1360
    from their front view as a section. The shelf detail was labelled
    exploded_view. Verification rejected an out-of-scope correction
    on page 1 and logged missing or duplicate verification on page 2.
    Retest conflict handling, caption coverage and type rules across
    upcoming samples. No implementation change or acceptance implied.
    [verified] A single material caption ended at 245 px in a 239 px
    Mistral image. In a copy, changing only that edge changed malformed
    to populated. The Google derived line 081 081 had its own ID outside
    the individual 081 conflicts. All five disputed crops admitted some
    rows on replay. Proposed: reconcile only the disputed occurrence
    with original readings.
    **P1, active, 13.4 duplicate handling, local replay passed.** Record the
    constituent word IDs of each derived line. Resolve the source
    readings first, then build the final line from selected readings.
    A line cannot vote independently or restore a rejected reading.
    Preserve repeated dimensions at different locations.
    **P1, active, 13.4 Mistral recovery, local replay passed.** Validate each
    label independently, recover its coordinates from other sources, then
    reread the affected region if needed. If unresolved, keep the text
    without a trusted location. Retain raw data for diagnostics.
    [verified] On the byte-matched 200 dpi wardrobe raster, clipping y2
    from 245 to 239 cleared the validator but left x2 at page pixel
    2035. The label ink extended to about 2098. Proposal only: tolerate
    crop overflow for local recovery on the page, require corroborated
    location and full ink coverage before accepting the working box.
    Keep the physical page boundary strict.
    [verified] The live handoff retained two versions of the caption.
    Spatial grouping skipped the unlocated Mistral annotation. Google
    g252 was a derived line with extra spaces inside the parentheses.
    Offline, ignoring those spaces produced one match within the source
    image. Its box with the existing 4 px margin ended at 2100 and
    covered the visible label. Proposed: match a unique local occurrence
    before selecting text and geometry separately. Check printed ink
    coverage and neighboring labels. A match by text alone is unsafe.
    [verified] Primary Mistral OCR only, TV 55d59691 and wardrobe
    e3dcd31f, three sheets. All 21 image rectangles fit the page. Of
    48 inner annotation boxes one exceeded its image (above). Of the
    47 valid ones, three missed the printed center before fusion (TV
    side ~350 and 360, wardrobe sheet 1 side 360). All three contained
    the center after fusion. Center checks use TV reference.json and
    manually selected wardrobe preview regions with dark-pixel extents,
    not full glyph containment. The invalid caption survived twice,
    unlocated from Mistral and located from Google. TV raw image boxes
    and annotation strings matched 13.3 on the same raster. Floor 06
    lacks the primary receipt for this check. Mistral correctly read
    both wardrobe ~180 marks. All nine texts from image 3 reached
    Discovery (e41-e49), eight with Mistral coordinates. Google e125
    located the last caption. The failed document_ocr status did not
    prevent persistence. On sheet 2 the numeric join rejected g25/g26,
    yet the independent Google line builder emitted g245 without member
    IDs. Both individual conflicts remained open. Proposed regression
    cases: carry both real ~180 positions without a third reading,
    and keep a confirmed, spaced thousands value as one measurement.
    Proposal only: test suppressing inner coordinates separately from
    removing Mistral before any switch.
- **Pending proposal, check the measurement handoff.** Source-linked
  structured measurements covered 13/17 printed drawing positions vs
  12/17. Both builds omitted both approximate 350 labels and the 30 mm
  and 200 mm section labels. Both classified street number 21 and sheet
  117 as mm. Preserve these as text. No conclusion about pricing or grouping.
  - **[verified] Floor 06, run `ec78cb91`, 15 sheets, missed the goal.**
    OCR completeness failed despite 15 matching page pairs and 226
    successful crop requests. The saved Discovery inputs had 4,274
    readings. A location probe matched 1,233/1,235 digit-only native
    words one-to-one. Two remaining 2s overlap another 2 each. This
    does not validate all printed dimensions or image-only content.
    Of 47 requested checks 26 failed, including 23 missing or duplicate
    replies. Twelve pages flagged. Reviewed overlays for 99 final
    islands. Title block limited to the logo area on several sheets.
    Evidence in `benchmarks/detection/floor-06/ec78cb91/`.
    [verified] Two matching-PDF Haiku receipts on Dec 16, edfb70fc and
    4e2f2756, found all three drawings on 14 in five-page batches.
    Exact prior release unknown. Current Discovery made eight initial
    calls plus four retries. Keep batching per owner. The two initial
    cores shared by 7 and 8 exactly match candidates c2/c3 of 8 in
    input pixels. The narrow one was pure white on 7 at 200 dpi.
    Sheet 7's large core covered three candidate centers. All three
    failed the 13.2 merged-view size filter (2.43%, 11.65%, 10.56% vs
    12%). Two pairs passed the existing whitespace and OCR tests offline.
    [verified] Correction to the assessment on 14: the retained view
    was section B-B (caption below the box), called technical_3d.
    Only clipping was checked there. The missing plan and front view
    generated p14z1/p14z2. Neither had a unique valid answer. A reply
    with just p14z4 passed schema in a three-zone batch. The caller
    logged missing/duplicate answers and continued without retry.
    **P1, superseded by 13.4.1 on QA, 13.4 Floor 06 missed the goal.**
    [verified] Staging commit `19d1f33` reached the public QA shell and
    Railway QA on 26 Dec at 18:28 UTC. The manifest, iframe route, Core
    revision and health matched. Main stayed at `fb86692`, Labor 14.3 on QA.
    The first candidate `5483683` exposed five outdated fixture cases.
    Updated only the test inputs, keeping all assertions. On `19d1f33`,
    4,101 local Python tests and 11 browser suites passed. Both GitHub
    gates passed on candidate and staging. Staging reused UI run
    51987968442. Wardrobe and repeatability remain open.
    Preserve multi-page Discovery. The 13.4 goal of three primary
    requests on Floor 06 was superseded by adaptive groups in 13.4.1.
    Every conflict requires an explicit decision. Assess OCR, island
    recall/bounds, type and recovery through rereading. No Membership,
    Assembly Set or Document Identity redesign. Compare all four criteria
    with 13.3.1 and report stage timings separately. No production approval.
    - [verified] QA TV unit 829d7e4b vs 55d59691. Keep OCR and bounds
      for retest. Five sources, 21/21 reference numbers, 17/17 drawing
      labels in the right boxes and 13/13 islands. Type regressed from
      13/13 to 12/13. The front compartment diagram became a section.
      One check expanded the box to include 30 mm. No external rereads.
      Server start to first File Review render fell from 63.4 to 52.5 s.
    - [verified] QA Floor 06 5f573f42 vs ec78cb91. Keep three Discovery
      batches (7/6/2) and faster rereads for retest. 15/15 Google and
      Mistral page pairs. Matching native digit tokens at their centers
      in merged input found 1,231/1,235 vs 1,233. Two overlapping 2s
      remain. On 2, 518 replaced 178 under an overlapping callout. On
      14 two adjacent 2s became 22 and one 2. Full OCR receipt absent.
      Island coverage regressed. Native digit centers in any final box
      fell from 982 to 695, including administrative numbers. Sheets
      with a title_block fell from 13 to 5. On 12 only one clipped
      drawing remained out of three. On 14 all three drawings returned
      but the stamp covers just the logo and the plan is mistyped.
    - [verified] 87/87 check replies, 28 corrections and 59 no_mistake.
      On 12 all twelve replies kept the result. p12z1 and p12z5 had
      no corresponding islands. apply_checks accepts a reason and
      excludes untouched candidates without testing claimed coverage.
      Proposed next check: compare a claimed existing drawing against
      actual same-page coverage before accepting the exclusion. Check
      stamp coverage and type independently. Successful requests do
      not prove resolution of OCR conflicts. No live rerun requested.
    - **P1, active, restore Discovery quality before advancing.**
      Owner requires no regression against earlier successful regions.
      [verified] On the same 15-page source, all 117 candidate rectangles
      and their origins are identical across 13.3.1 and 13.4. TV 13.4
      initially returned 12 islands. Python restored the shared heading.
      The final TV geometry passes 13/13, with one type error.
      [verified] Created a provisional manual Floor 06 reference after
      reviewing the original and both results. 66 depictions plus 19
      information blocks, counting the identification strip once per
      drawing sheet. The historical 99 outputs were never ground truth.
      One-to-one same-page core IoU >= 0.50 is an exploratory location
      check only. No production rule or owner-approved threshold.
      Initial to final matched views: 13.3.1 48 to 52, 13.4 24 to 40.
      18 old matches lost and six new matches gained. The result is
      worse at all sampled thresholds from 0.30 to 0.70. On sheets
      8-13, 24/26 prior input candidates match the depictions.
      13.3.1 matches 24 before and after checks. 13.4 goes from 1 to 13.
      On 12, two excluded candidates (c1,c2) have no intersection
      with any final bbox. Replayed apply_checks locally.
    - [verified] Budget consumed, four approved Haiku Discovery calls
      on 8-13, no OCR, model verification, paid retry or Membership.
      With identical local page inputs and current prompt, one six-page
      request matched 0/26 in 4.558 s. Sheet 9 had a stamp bottom of
      1345 on a 976 px page. No view there matched even before rejection.
      Three two-page requests matched 20/26 in 8.746 s sequentially.
      Still worse than the 24/26 goal. On 10 and 11 the four returned
      cores overlap pairwise at 94-99.8% IoU. None equal exactly, so
      the cross-page signal misses all four. Strong local support on
      11, none at the same threshold on 10. No downstream comparison.
      Historical Dec 16 batches of five included all three views on 12.
      [likely] Batch pressure contributes. The exact model failure and
      individual effects of omitting vector lists, prompts and aliasing
      remain unisolated. The adapter maps requested keys p8...p13
      to a...f, retaining page identifiers only in field descriptions.
      **P1, local verification passed, not released.** In 13.4.1
      preserve page, zone and dimension_unit keys through serialization
      and isolate duplicate keys before accepting the affected page or
      zone. Fresh Discovery replies matched their page keys. Verification
      keys and duplicate handling were tested offline. [verified] In 13.4
      compact_json.prepare rewrites page keys and verification zone keys
      to letters, retaining original names as descriptions. The optional
      dimension_unit becomes a root-level a when requested (inactive on
      Floor 06). The extra short-key instruction conflicts with explicit
      original keys. The 23 types, two modifiers, box and decision field
      names match. Valid page, zone, patch, unit and Mistral annotation
      samples round-trip locally. No evidence assigning the observed
      geometry failure to aliasing alone. [verified] On a duplicate-key
      fixture, compact_json.restore discards the first value before
      unique_fields sees it. No live duplicate established. Inspect the
      serialized schema and raw responses when revising this contract.
      The same compactor affects Membership, Naming and Document Identity.
      Defer downstream behavior changes to their respective stages.
      [verified] Both Dec 16 Floor 06 runs had Mistral anchoring off.
      With 6/4/5 pages they matched 44 and 54 of 66 at the initial
      geometry check. Server cycles took 208 and 204 s. In 11.21,
      ordinary Discovery used two requests in flight and compared
      coverage before replacing views. These are separate observations.
      13/18 matches lost in 13.4 have a matching candidate. In the
      paired experiment, checking similar cores against same-page
      candidates flags all four misplaced page 10 cores, none on 11.
      This signal alone finds no such pair in the 13.4 staging output.
      Of 70 missing zones, 11 logos and seven small PDF fragments all
      got no_mistake. Six PDF/Mistral pairs cover near-identical areas.
      [hypothesis] Replaying recorded 13.4 verification durations in
      two slots with the retry barrier gives 77.8 vs 135.5 s for calls
      only. No provider contention or other stages modeled.
    - **P1, active release convention, Detection feature inventory.**
      [owner requested, first edition 13.4.9] Keep [the feature catalog](detection_13_features.md)
      aligned with [the block map](detection_13_blocks.json) in each release.
      Add, edit or retire the individual bullet with its implementation.
      Retain block IDs and actual revisions. Keep results in [release history](RELEASE_HISTORY.md).
      The Russian owner snapshot is in the benchmark workspace as
      `benchmarks/detection/Detection-13.4.9.md`. This is a manual release
      step. Detection Gate does not verify the wording of these bullets.
    - **P1, deferred by owner, Detection 13.4.9, Floor 06 geometry and verification.**
      [owner stopped experiments] Resume only on request. The current
      benchmark is a staging observation, not blanket product acceptance.
      [owner approved staging, verified 27 Dec 2026 17:14 UTC]
      Release a24e2fbb740f5f675457dbe2ca38fd7e55350fe3 promotes candidate
      966196d unchanged except for the release manifest (22 revised blocks).
      Candidate Detection 52141424508 and UI 52141424574 passed. The first
      Profile attempt timed out awaiting app-ready for account after 10 s.
      Local group and remote failed-job retry passed without changing code
      or deadlines. Cause unknown. Staging checks 52143169041 and 52143169061
      passed. Cloudflare shell and Railway QA served the same commit with
      build labor-v14.3-detection-v13.4.9-b20261227163610-qa. Route and health
      verified. No production deployment.
      [owner requested audit, verified 27 Dec 2026] Re-scored nine saved
      staging runs under one preliminary reference. See the measurements,
      commit history and block map in benchmarks/detection/floor-06/8391d493/series-13.4.json.
      On the same 74 matched targets, 13.4.4 through .8 scored 49, 56, 47,
      49 (fallback) and 53. Single runs cannot establish a winning prompt.
      [keep, local] Removed unused frame and check_only arguments, model and
      page_image_diagnostics plumbing, obsolete imports, routing comment and
      repeated 3.9 description. Kept transforms, patch validation, RFQ metrics,
      compatibility flags and historical reporting keys.
      [keep, local] Removed 15 redundant symbol entries covered by whole
      modules in 3.3, 3.6, 4.2 and 5.4. Identify each draft revision by
      its content and prevent staging a draft. Branch 680b5f0 reused
      3.3@1.12 and 3.7@1.5 with different content from release 078a2b8.
      No collisions within the released line. 3.8 joins by Python ID
      after 3.9 resolves numbers.
      [keep, saved inputs] Enforce the same 95% duplicate threshold on
      both boxes with compatible evidence. Recover supported views on a
      same-page retry without losing adjacent views or annotations.
      Use 3% local tolerance per axis (1 to 6 px) for rounding and repair.
      Final containment, competing content and duplicate thresholds stay
      strict. A disputed caption on 6 still requires a reread. No change
      to reconstructed reread zones on three saved OCR runs.
      Floor 06 8391d493 local replay, 9 to 5 verification zones. Removed
      the duplicate on 7, recovered both left views on 11, suppressed the
      1 px false alarm on 12. Reusing compatible verification decisions,
      78 to 80 of 85 matches, 62 to 64 of 66 depictions. Six readings
      outside instead of twelve. The five unmatched reference targets
      include shared views and headings. No lower matched scores on
      saved 13.4.4 through .8 or TV Unit (13/13) before verification.
      [retest, Classification] Nine live interleaved Haiku trials on
      89 identical numbered b82b03f5 crops, 80 eligible references.
      .5 scored 47/60/59, .6 scored 61/60/60, .8 scored 62/66/45.
      .6 retained all 13 title_block labels each time but lost plans.
      .8 lost all 13 to specification_table once. Keep the runtime
      prompt unchanged. Proposed follow-up, test title_block protection
      separately from plan criteria before changing Classification.
      Evidence in benchmarks/detection/floor-06/local-13.4.9/{geometry,classification}.json.
      [verified locally] Detection Gate 33 blocks, 732 offline tests.
      4,104 unit tests and all 11 local browser suites passed over two
      browser invocations after fixing the test interpreter environment.
      [verified staging, 27 Dec 2026, Floor 06 cbd6eec1] Compare to
      8391d493 on 13.4.8. Evidence in benchmarks/detection/floor-06/cbd6eec1/island-types.json.
      [keep OCR] 15/15 pages, all 5 sources, archive read back. Same
      4,090 texts per page in aggregate, one coordinate differs by 4 px.
      Rereads confirmed 8 dimensions, 19 remain disputed as before.
      [keep targeted fixes, missed overall geometry] 7 matched 9/9, both
      left views restored on 11, no check on 12. Overall 74/85 vs 78/85,
      drawings 59/66 vs 62/66. Readings outside increased from 12 to 27.
      [verified] Same saved inputs on both code revisions before model
      review scored 71/85 each with 13 vs 12 verification targets. The
      live verification gained two sections on 3 and the note on 4.
      7/12 decisions accepted, including 2 corrections. No additional
      valid decisions on retry. Full post-review local comparison excluded
      because the saved correction p3z3 did not round-trip losslessly.
      [proposed, P1] Investigate merged views and tall side frames on 13,
      missed closeup and circular detail on 3, and missing table on 9.
      Check rejected and unsupported no_mistake decisions against pixels.
      [retest Classification] 55 vs 53 on 71 common locations. 14/14
      title blocks, one extra on 10. No prompt change in this release.
      [verified timings] Through rereads 171.7 vs 185.0 s. Verification
      21.4 vs 44.1 s, rereads 39.7 vs 28.3 s. First server File Review
      render 281.1 vs 352.8 s after selection. Browser readiness unknown.
    - **P1, prior staging evidence, Detection 13.4.8, Island Classification correspondence.**
      [owner approved, verified on staging, 27 Dec 2026 16:01 UTC]
      bb3448824b97cd1d5d73aee525eff47603c36582 passed candidate checks
      (52133192059, 52133192188) and staging checks (52134086116, 52134086149).
      Cloudflare and Railway QA both served that commit with build
      labor-v14.3-detection-v13.4.8-b20261227155119-qa. Health and route matched.
      Production unchanged. Owner review of the measured result pending.
      Keep permanent IDs in Python. Match each [number, type] within its
      request. Keep valid rows and retain provisional types for ambiguous
      or missing numbers. Preserve Discovery, OCR and the type criteria.
      [verified, keep numbered format, 27 Dec 2026, Floor 06 8391d493]
      benchmarks/detection/floor-06/8391d493/island-types.json. One call,
      all 89 numbers usable, 36 labels changed, 7.41 s including prep.
      Partial response handling was not exercised. On 78 matched locations,
      accepted types rose from 51 to 55 (13 gains, 9 losses). On 77 common
      locations, 54 vs 51 in 13.4.7. One run does not establish repeatability.
      [keep OCR] 15/15 pages, all sources, archive read back, 4,090/4,090
      merged readings match 13.4.4 within 2 px. 19 disputed dimensions.
      [retest geometry] 62/66 vs 65/66 drawings. Full BBox coverage for
      misses on 3 and 5. Two left views cut on 11. Verification accepted
      5/9 decisions in 44.1 s. Through rereads 185 vs 150 s. Browser ready
      402 vs 331 s from file selection, including 49 s after server render.
      [owner approved, replayed in 13.4.9 above] Pages 11 and 12.
      First answers identical. Solo retry found 4/4 on 11, but Python
      rejected upper left as would_absorb_existing_view and filtered the
      lower left as unrelated. Four numeric readings outside on 11.
      Also review identical spatial duplicates with different initial types
      on 7. This is separate from response number integrity.
      [owner experiment, verified locally, no deployment] Compared ordered
      types with [number, type] on all 89 frozen Floor 06 b82b03f5 crops.
      The 19 older trials preserved ID order but did not test removing IDs.
      Evidence in benchmarks/detection/floor-06/b82b03f5/classification-format-trial.json.
      Same numbered crops, single Haiku request, four trials per arm. Only
      80 reference matches. Types alone returned 94/114/90/106 entries
      (median 9.00 s), no usable batch. Numbered pairs gave exact coverage
      four times (median 10.20 s). Accuracy 57/55/46/66 of 80, mean 56
      vs provisional 54. One valid batch called all 13 stamps sheet_index.
      [partial, retest] 14/14 stamps, one false title_block on 12/plan.
      9/10 matched sections correct, 11 false section predictions.
      Only 1/6 side_elevation and 4/14 top or local plan matches correct.
      Compare these groups on frozen crops before any new category change.
    - **P1, prior staging evidence, Detection 13.4.7, RapidOCR, island verification and Classification.**
      [owner approved, deployed to staging, verified 27 Dec 2026 15:28 UTC]
      c4a693aeaeabbba35af51bf24e84eea99af742e5 passed the candidate
      Detection Gate and UI release gate (52129077355, 52129077396) and
      staging checks (52130046499, 52130046504). Cloudflare wrapper,
      manifest, Railway QA revision and health matched. Production unchanged.
      [verified, partial, staging b82b03f5, 27 Dec 2026] Floor 06 owner run.
      benchmarks/detection/floor-06/b82b03f5/island-types.json contains
      a four-release comparison on the same 85 provisional targets.
      [keep] All five sources on 15/15. Archive read-back verified. All
      4,090 merged texts from 13.4.4 matched within 2 px, plus one entry.
      49 reread windows, 93 receipts, 20 disputed dimensions.
      [partial] 65/66 drawings, 15/19 information matches. Two sheet 13
      headings are inside view boxes. All seven checks answered but sheet 4
      lost its stamp before review. A note took its type. no_mistake left
      117 of the 136 outside readings there. Sheet 9 dimension now covered.
      [missed the goal] Duplicate ID in Classification discarded the whole
      response. All 89 provisional types survived. End-to-end accepted
      matches on 13.4.4 through .7 were 54, 59, 52, 54 of 85, and 50, 57,
      48, 50 on the same 75 matches. Through rereads 144/192/206/150 s.
      File Review app_ready at 330.746 s from selection, including later stages.
      [proposal, P1, pending owner approval] Validate stamp coverage
      independently of a no_mistake answer. Hold prompt tuning.
      Classification correspondence is tracked in 13.4.8 above.
      [open, P2, proposal] Of five outside readings, four are sheet codes.
      The remaining dimension on 9 (303, e66) already fell outside on
      13.4.6. The 29 px gap passes the box distance test, but no ink at
      the prior boundary in the shared strip confirms the next step.
      Check chain continuity across the full dimension line before proposing
      any change to edge growth. No new partial or outside IDs.
      [verified locally, retest on staging] Time starts when a worker reads
      a page. Check progress every 12 s or sooner on completion. Stop waiting
      on that page after 45 s and bound additional collection at 90 s.
      Keep complete labels, including late results available at collection.
      The native worker cannot be interrupted safely. Log in-flight and
      queued omissions separately. On the same 15 local Floor 06 pages,
      two workers with two ONNX threads each were faster than one thread
      each (median 21.04 vs 22.13 s). Keep two. Three final runs returned
      519 numeric labels and unchanged geometry each. CPU contention and
      end-to-end staging timings require a new upload.
      [verified, one live verification pass with recorded OCR and Discovery]
      7/7 decisions in two calls (19.93 s provider time), down from 9 zones
      and two rejections in 6b546604. Sheet 7 needed one targeted retry.
      Use the same graphic coverage rule as validation. Retain rejected
      geometry locally in the registry. The bottom on 7 and cut on 8 matched.
      Deduplicate the heading frame on 13. A blank OCR duplicate no longer
      vetoes a dimension chain on 3. Outside readings 29 to 5, partial 4
      unchanged. 65/66 depiction and 18/19 information matches. Still
      missing a whole cover and the open view on 5 at IoU >= 0.5. Seven
      unmatched predictions remain. TV Unit matched 13/13 plus one extra.
      [verified, partial] All 14 real stamps were correctly located before
      Classification overwrote them with unknown in 6b546604. Two local
      13.4.6 controls both identified the stamps in the raw answers but
      each returned the unsupported generic elevation label, invalidating
      the entire batch. Exact cause of the original model output unknown.
      Restrict t to the same 23 types on the wire. Keep title_block on
      unknown only with two independent field names. Prior reply replay
      52 to 66 of 81 with the stamp rule alone. The cover stays unprotected.
      [verified, retest] Final Haiku prompt, identical 90 local crops from
      6b546604, 70/72/71 of 81 aligned, all stamps and 21/21 front/rear,
      10/14 top and local plan, 8/11 section with one false section each.
      Corrected frames, 72 and 74 of 83, 10/12 section with four and two
      false sections. Watch bottom vs section, plans and shelf close-ups
      vs material_sample. TV Unit dimensioned front was labeled render.
      Prefer the projection when flat and dimensioned. Two final trials
      matched 13/13. One Classification call per trial. No new Discovery,
      cloud OCR, rereads or Membership. Compare fresh staging results and
      time through rereads before accepting. Local evidence under
      benchmarks/detection/floor-06/local-13.4.7/experiment.json.
    - **P1, prior staging evidence, Detection 13.4.6, retry, OCR and Classification.**
      [verified, 27 Dec 2026 14:33 UTC] Owner-approved staging deployment
      fed8c58e780342cd374f7df2a94ce1ab52103f87. Cloudflare Pages manifest,
      wrapper, QA Core revision and health matched. Detection Gate and UI
      release gate passed (candidate 52122336331 / 52122336346, staging
      52123268484 / 52123268503). Production unchanged.
      [verified, partial, one staging run 6b546604 vs 3bed68e2] See
      benchmarks/detection/floor-06/6b546604/island-types.json. Exclude
      Membership. Score types only after matching geometry.
      [missed the goal, P1] RapidOCR completed 9/15. At collection timeout
      10 and 11 had started, 12-15 had no attempt. Two workers and a 12 s
      interval without a completed job left six pages out. Other sources
      complete. Merged readings 4,090 to 4,012. All net differences on 10-15.
      Diagnose queue wait and in-flight time separately before changing
      the watchdog. No evidence of 78 independently lost dimensions.
      [verified] Four earlier same-PDF runs with recorded source status
      (13.4.1, 13.4.3, 13.4.4, 13.4.5) completed 15/15 each. The reader
      has not changed since 13.2.2. In 6b546604 two completed jobs alone
      took 33.36 and 23.23 s. The reason for the slowdown is unknown.
      [approved, tested in 13.4.7] Time each active page separately,
      retain queued pages and bound total waiting. Compare two workers
      with one ONNX thread each against the current two each on cold and
      warm runs. Require complete coverage, identical evidence and report
      latency through rereads. Do not duplicate a running job.
      [keep, retest] Reread stage 39.60 to 22.97 s. All 101 receipts for
      53 windows recorded. 20 confirmed, 32 disputed (21 dimensions), six
      unlocated. OCR through rereads 192.49 to 206.14 s. See save entry.
      [partial] 63/66 drawing cores, 18/19 information regions. On sheet
      11 all four were present from the first pass. Only sheet 8 had a
      layout retry, so the revised tie-break on 11 is not live-proven.
      Outside readings 64 to 29, including 16 on 3 beyond the right edge
      and nine on 7. Verification 15 to nine targets, seven decisions
      accepted in two calls. Still missing the bottom view on 7, cut
      merged into the front on 8. Two duplicate headings on 13.
      [missed the goal, P1] Classification improved 34 to 48 of 63 drawings
      but dropped 18 to four of 18 information types. All 14 matched
      title_block islands became unknown and changed role. On the 76
      shared targets, 13.4.5 to 13.4.6 fell from 58 to 48 correct despite
      drawing types increasing 42 to 46 of 60.
      [approved, tested in 13.4.7] Keep a supported title_block when
      Classification returns unknown. Retaining just the 14 correct labels
      on the saved result would yield 66/81 vs 52/81. A cover fragment
      also had the provisional type title_block. Use independent layout
      and field evidence, not a blanket lock or location rule.
      [approved, tested in 13.4.7] Test a separate caption cue inside
      the existing BBox even when CoreBBox coincides with it. The
      top-view title on 6 and B-B section title on 11 were filtered out.
      A title alone is insufficient. On 14 both titles were sent yet
      both views became front_elevation. Compare footprint vs height,
      local room context vs item geometry, cut locator vs actual cut and
      constructed components vs finish-only samples. Reuse 90 frozen
      crops and one pass per trial. Do not change geometry or add calls
      to the live cycle. Protect the 21/21 front or rear matches.
      See benchmarks/detection/floor-06/local-13.4.6/experiment.json.
      [verified offline, retest] Choose clipped replacements within a
      retry already requested. Require separate same-page graphic and
      OCR support and preserve context and prior readings. Floor 06
      replay reproduced all 15 original targets. Only sheet 11 changed,
      1/4 to 4/4. Total 62 to 65 of 66 drawing cores and 15 to 8 targets.
      The remaining sheet 5 drawing is present with core IoU 0.493.
      Information remains 16/19. TV Unit retained all 13 matches.
      [verified offline, retest] An earlier alternative Discovery
      response on sheet 9 improved from 4/6 to 6/6 with 11 to 0 targets.
      No change on saved 13.4.4 repeats. Keep the changed geometry
      out of the controlled Classification comparison below.
      [verified simulation, retest] A bounded write queue overlaps
      storage with OCR and drains before the manifest. With recorded
      latency, 51 windows took 26.72 s on the baseline and 13.85 s
      with the queue alone. Use only Google for locating unplaced
      Mistral text. Mixed windows still use both. With both changes
      13.71 and 13.69 s, 97 receipts for 97 calls. Retest actual elapsed
      time, completeness and decisions on staging after approval.
      [proposal, pending] On sheet 13 each heading and its outer band
      cover identical OCR IDs. Verify once per genuinely shared target
      and preserve a standalone heading even if no single view owns it.
      Keep sheet 4 note and sheet 8 split as controls. Do not waive
      unresolved conflicts or change verification without agreement.
      [owner approved experiment, block 3.9 revision 1.3, missed the goal]
      Require a proven cut in the item, permit a compatible local section
      designation and prefer side_elevation in a two-way tie. Saved
      decision tree and exact prompt in benchmarks/detection/floor-06/
      local-13.4.6/classification-1.3.md, ID pairs in classification-1.3.json.
      [verified] One fresh Haiku call returned all 88 Python IDs from
      3bed68e2 on the same boxes. Compare the same 78 matched references
      only. Versus the 13.4.5 staging response, section fell 4 to 2 of
      11, losing sheets 3 and 10 to side_elevation. Both false sections
      on 13 persisted. Other types stayed 55/67 in aggregate, with
      two gains and two losses including note 033. 42/62 drawing types
      and 15/16 information types. Total time 12.437 s locally versus
      9.983 s on staging. Encoded PNG sizes differ across hosts.
      [owner approved, block 3.9 revision 1.4, local, keep and retest]
      The owner approved optional margin_text after repeated improvement.
      Use existing short OCR lines inside the BBox that extend beyond the
      CoreBBox. Crop pixels, fixed IDs, same output schema. Use a compatible
      caption or direct evidence of a cut. Keep ambiguous end views as
      side_elevation. One Haiku call per trial. See live outcome above.
      [verified] See classification-repeats.json and classification-trials.json
      under benchmarks/detection/floor-06/local-13.4.6. Three byte-identical
      request repeats per variant on 88 fixed crops. Score only the same 78
      provisional matches. Local 13.4.5 control 58/54/57, sections 3/6/4
      of 11 with 3/8/2 false positives. The revised axes rule without the
      margin input scored 54/52/54, sections 5/4/7 with 6/2/8 false positives.
      With margin_text (axis) 66/66/67, sections 8/7/9, zero false sections,
      6/6 side views and 19/19 front or rear views in every trial. Median
      local elapsed time 17.38 s versus 13.95 s for the original control.
      Prefer this over the higher peak of exterior_cues which lost up to
      three side views. Separate rejected variant projection returned an
      invalid type. The existing whole-response fallback preserved all IDs.
      The integrated path reproduced the tested request and all three label
      and role sets with unchanged geometry and OCR. One document only.
      Detection Gate verified 33 blocks and 701 checks. The separate unit
      suite passed 4,104 tests. All three GitHub browser groups passed.
      See staging results above for the owner's first fresh cycle.
      [pending] The horizontal and right cuts on sheet 3 were missed in
      every trial. Check its circular detail and the sheet 15 top view for
      variability. The framed note on 4 changed from text_notes on staging
      to heading in all three trials, also missed in local controls. Check
      top_view versus architectural_plan and render versus material_sample.
      Retest with fresh geometry and other documents before acceptance.
    - **P1, prior staging evidence, Detection 13.4.5, standalone Classification and selective OCR.**
      [verified, partial, Floor 06, staging 078a2b8, run 3bed68e2]
      See benchmarks/detection/floor-06/3bed68e2/island-types.json.
      All five sources reported complete on 15 sheets. The same 4,090 merged
      reading texts as ff568f95 reached Discovery. Two boxes shifted by at
      most 2 px. Rereads fell from 84 to 51 windows and 49.8 to 39.6 s.
      Of 53 decisions, 17 confirmed, 30 disputed (20 dimensions) and six
      unlocated. Retest accuracy on disputed dimensions. For the failed
      document_ocr write see the Floor 06 save and File Review entry.
      [keep, retest] One classification call applied to 88 ID-stamped
      crops in 10.0 s including preparation. Same 62 matched drawings:
      35 correct in 13.4.4, 32 before and 43 after this pass. Sixteen
      gains, five losses. Retest section (4/11), plans and material samples.
      [missed the goal] 62/66 drawing cores versus 65/66. The retry for
      sheet 11 had 4/4 correct. Only upper right was added. Upper left
      hit would_absorb_existing_view and the lower two had no gap match.
      56 of 64 outside OCR readings are on this sheet. Four unresolved
      verification zones on sheets 11 and 13. Through rereading 192.5 s
      versus 144.2 s including 30.4 s versus 4.4 s for verification.
      [verified offline] Replayed the exact seven pre-verification
      zones and coverage on sheet 11. Substituting the four saved
      repeat views, keeping the original title block, matched 4/4
      cores, zero outside positioned readings and zero zones. The
      deployed output matched 1/4 with 56 readings outside. Retest
      a general selection rule across pages before changing behavior.
      [verified] Verification used 14.8 s plus a 5.9 s retry with no
      accepted additional decisions. Two apparent note frames on
      each of sheets 11 and 13 were rejected twice. Keep the note on
      sheet 4 and the split on sheet 8 as positive controls.
      [profiled, see 13.4.6] Blocking crop storage and per-call writes.
      Of 51 windows, 16 confirmed at least one decision, six had
      partial evidence only and 29 had no accepted observations.
      One additional dimension chain resolved before calling OCR.
      A four-window FIFO replay reproduced 28.12 s. Excluding storage
      and ledger waits gives 10.24 s with fixed provider times. This
      is a simulation, not a measured speedup. Preserve all records.
      [P1, owner priority after OCR and verification] Improve section
      classification. On the 11 matched sections, four classified
      correctly, four became front_elevation and three side_elevation.
      Two side_elevation views on 13 became section. Preserve accuracy
      on non-sections and compare against the same frozen crops.
      [owner direction, tested under 13.4.6] Keep section distinct.
      Prefer side_elevation when only a side profile versus a cut is
      ambiguous. Require positive evidence of a cut in the item. Four
      of seven actual misses were front_elevation, so avoid a universal
      side fallback. Let an explicit local section caption
      corroborate compatible geometry, never override it. Check both
      end views on sheet 13 and sections on sheets 3, 5, 12, 14 and 15.
      Keep the 13.4.5 staging control separate from candidate results.
      [owner approved, 27 Dec 2026] Isolated staging only. Preserve the
      13.4.4 Discovery, Verification, retries and island geometry. Python
      issues final IDs and stamps each BBox crop. Classify once by default.
      Split only for volume. Keep every provisional type if any batch is
      invalid. Recompute roles after acceptance. The original paid-call
      limits applied to 13.4.5. The owner since authorized the necessary
      paid Classification trials for 13.4.6 on the same Floor 06 crops.
      [verified, experiment] Floor 06 ff568f95, 86 fixed crops, 65 matched
      drawings. Baseline 38/65 and 16/16 matched information blocks.
      With visible IDs one Haiku request gave 48/65 and 14/16 in 24.955 s
      ($0.004096 at configured rates). Two parallel requests gave 45/65
      and 15/16 in 22.471 s ($0.004234). Both correctly labeled 14/14
      title blocks with extra predictions. Both dropped section from
      8/12 to 4/12. Owner accepted the regression for staging only.
      Without printed IDs, the array response scored 35/65 and 33/65.
      Using 86 required schema keys failed in one batch. Evidence in
      benchmarks/detection/floor-06/ff568f95/island-classification-visible-ids.json.
      [retest] Compare fresh RFQs with the same benchmark, including
      section versus elevations, information types, OCR conflict dispatch,
      actual cost and time to File Review. The bundled font differs from
      the local pilot. No fresh end-to-end claim from offline replay.
      [missed the goal, superseded] The shared-prompt candidate 71f9ef2
      regressed geometry on sheets 3 and 14. Keep the recovery, retry
      selection and contour experiments out of the release. Historical
      analysis is in commit 680b5f0, notes/TODO.md. Revisit oversized
      core on sheet 7 only in a future geometry task.
      [verified offline, retest] TV archive yields zero reread windows.
      On Floor 06, full readings reconcile tags on 8 and 14. Sheet 9
      remains disputed. Check the dimension chain on 13 and rule out
      a lost drawing dimension where envelopes overlap. No claim on
      provider latency from the 85 archived decisions.
      [verified] On Floor 06 ff568f95 all eight duplicate crop inputs
      across 84 windows were in stamps (76 distinct hashes). The 16
      stamp targets were eight dates, seven contact fields and a floor
      label. Omitting just this administrative work would leave 68
      windows, including the savings from identical inputs. No elapsed
      time improvement measured. Ten VEN disagreements involve a word
      and its own composed line after rereading. They are not ten proven
      avoidable calls.
      [owner approved] Apply document-independent rules to tag variants,
      resolve minor text variation in Python and preserve each location.
      Skip additional OCR for title_block and legend. Retain primary
      evidence for Document Identity and subsequent consumers.
      [owner approved] Review substantive material and technical differences
      in Python before scheduling a new OCR window.
      [verified] 13.4.4 already normalizes spaces around a hyphen for
      letter prefixes followed by digits. On 8 and 14 the whole tags
      agree. A constituent word competes with its own line on the crop.
      [owner approved] Group linked words before comparison. Keep minus
      signs, digits, units and differing codes distinct. Reuse identical
      pixels with the same provider and settings within one run and
      decide each occurrence separately. Preserve drawing dimensions
      when the drawing and context envelopes overlap.
      [owner approved] Compare full alternatives for one
      printed occurrence or cell after handling formatting and fragments.
      Require a changed identifier, sign, unit, quantity, value, grade,
      finish or material. For ordinary words require support from a
      material field, specification row, swatch or explicit leader.
      Never auto-merge different codes by edit distance. Resolve a unique
      agreement of at least two independent sources after geometry checks.
      One engine repeating itself is one source. Otherwise reread a
      consequential conflict once. If still disputed, retain the variants
      in diagnostics without marking either confirmed. Keep ordinary
      prose observations when evidence cannot support a winner.
      [verified offline, 13.4.4] Comparing only full crop readings
      confirmed the tag on sheets 8 and 14. On sheet 9 the hyphen was
      absent in one reading, so space normalization alone did not settle
      it. A single nonnumeric crop could confirm a disputed technical
      code in a synthetic replay. Guard both selection and confirmation.
      [owner approved] Separate adjacent dimensions by endpoints,
      extension lines and interval totals when available. Cover
      slashes, dots, open/closed
      and reversed arrows, origin marks, boxes, triangles, custom ends
      and missing markers in raster and vector drawings. No splitting
      by spacing or digit count alone. Preserve ambiguous evidence.
      [verified, provisional benchmark] In the owner's workspace under
      benchmarks/detection/floor-06 see reference-types-provisional.json
      and {86488d2a,ff568f95}/island-types.json. Matched by core geometry
      before scoring types. 13.4.4 accepted 38 of 65 matched depictions
      (37 preferred, one alternative). 35 of 53 matched single-answer
      depictions and 16 of 16 matched information blocks. The unmatched
      open view, split cover and two included headings are separate.
      Same 59 locations in both runs scored 32 then 35, eight gains and
      five losses. The earlier run had 20 failed verification zones.
      No proof of repeatability. Of 14 top and local plan views only
      one received an acceptable type. Eight were called front elevations.
      On sheet 4 text_notes is correct. Both sheet 8 replacements kept
      assembly_view instead of section and front_elevation. Sheet 10
      includes a spurious floor_plan over part of the title block.
      [owner] Reclassify each split output from its own visible geometry.
      [verified, 13.4.4] Haiku verification shares the Discovery type rules.
      Boundary-only corrections keep the provisional type. The new pass
      follows verification. The benchmark group "base" labels a location on sheet 7,
      not a JSON type. Its top versus underside is provisional.
      [owner approved] [3.9 Island classification](detection_13_island_classification.md)
      is the decision tree for all 23 types, including the five visual
      questions for technical drawings. Detection Gate protects the document.
    - **P1, prior staging evidence, Detection 13.4.4, Floor 06 baseline.**
      [owner approved] Count evidence fully enclosed by an island BBox
      even when Discovery excluded the same graphic. Preserve the
      discrepancy in diagnostics. Permit a nested numeric subsequence
      inside the same label without losing a reading. Consolidate matching
      duplicates only with matching type, modifiers, evidence and at
      least 95% IoU of both boxes. Admit supported retry additions
      independently, preserve valid original views and labels, and
      require the complete replacement set to split a merged view.
      Keep real coverage gaps available for review. Log attempts across
      all Claude paths as described above. No prompt or schema change.
      [verified] Floor 06 ff568f95 matched 65/66 drawing cores and 16/19
      information cores. 54 of 81 matched types accepted. Two decisions
      on two zones. Rereads still took 84 windows for 85 tasks. 144.2 s
      through rereads. Preserve the agreed grouped-view exceptions.
    - **P1, Detection 13.4.3, previous staging comparison.**
      [owner] Grow at 40 px of clear paper in the 200 dpi page frame.
      Find captions by alignment, scale rows and repeated placements.
      Check actual enclosure before and after targeted review. Keep the
      original drawing cores during label growth. Staging only after
      passing gates, fewer errors and no regressions. No production.
      [verified] Compared the saved Discovery and OCR of 59828b45
      (07e10d7, Floor 06) with the same inputs and fresh Haiku review.
      Three deterministic replays reproduced the final result with the
      same request digest as call 3. All 27 PDF dimensions and all 19
      caption groups returned to the intended reference views, with
      no other owner for these groups. No fully enclosed reading lost.
      Of 4079 located readings, 3972 to 4073 fully enclosed. Outside
      105 to five sheet codes. One oversized OCR box still partial.
      Eleven readings have no position. This measures placement only.
      Keep 14/14 stamps, N33 on 4 and both complete views on 8.
      Core IoU >= 0.50, 64 to 65/66. The open view on 5 remains loose.
      TV Unit unchanged at 13/13 with no review call. Use fresh RFQs to
      retest other drawings, first-pass recall and end-to-end latency.
      [verified] 18 to two zones. Four authorized Haiku checks used.
      A nested split on 8 was wrong. Check the visible strip and keep
      each half of the previous envelope when two cores are confirmed.
      Final live trial before that last Python fix took 40.66 s with a
      second request on 8. Final replay accepts the first reply (12.32 s
      provider time) without repeating it. Estimated 27-28 s including
      local processing, no fresh timing claim. No new OCR, Discovery,
      Membership or File Review runs. Evidence in main workspace under
      benchmarks/detection/floor-06/59828b45/verification-13.4.3.json.
      [verified] Owner-authorized staging release 7077c84, 27 Dec 2026.
      Detection gates 52085464794 and 52086909674 passed. Local 32
      blocks, 649 tests, 4104 UI Python tests and all browser suites.
      UI release gates 52085464763 and 52086909652 passed. Candidate
      auth_resume.mjs:63 first observed a stale user marker alongside
      the sign-in button. The unmodified profile group passed again
      locally and on the GitHub retry. Cause unverified. See the
      repeated 14.9 observation below. Both Pages checks and
      Railway QA 8878318664 succeeded. Manifest, shell and Core revision
      confirmed. Isolated QA browser reached Sign in without an error.
      No new RFQ, no production release. Main confirmed at fb86692b.
      [verified] Fresh staging Floor 06, run 86488d2a, 27 Dec. Discovery
      returned 93 islands on 15 sheets. Verification missed the goal.
      All 20 zones on eight sheets failed with RuntimeError. No checks
      or provider receipts were recorded. The error detail is unknown.
      OCR reread finished for 79 regions (158 successful provider
      events). Registry completed at 09:27:22 UTC. File Review server
      render succeeded at 09:29:55, 6m24s after upload acceptance.
      [verified] Offline cross-check, 59828b45 against 86488d2a.
      With the same 13.4.3 code, swapping OCR left both counts intact.
      Previous Discovery (88 islands) produced two zones. Fresh
      Discovery (93) produced 20. All 15 candidate maps matched.
      The 13.4.2 controls produced 18 and 25 zones respectively.
      Only the note on 4 recurred. Six covered PDF fragments on 15
      were also excluded, four readings from one chain on 9 became
      separate targets, and expanded stamps overlapped on 4, 5, 6.
      The other seven zones cover two clipped regions, two framed
      notes and three potential drawing gaps. The isolated retries on
      7 and 11 showed zero remaining outline gaps but both replacements
      were rejected. The audit lacks the rejected boxes and reason.
      Fresh result meets 59/66 provisional core matches at 0.50 IoU,
      14/14 stamps. Saved-input acceptance reached 65/66 with review.
      [verified] Local replay reproduced zone reasons and grouping.
      One target edge differed by 1 px. Both attempts used one batch
      of 20 zones with 28 images each. Offline failures were simulated.
      The exception handler preserves only the class, no HTTP status,
      reason or request ID. Railway has no matching lines at 09:25 UTC.
      [verified] No entry in the accessible Claude Console Messages
      log in the approved UTC interval 09:25:00 to 09:25:10 on 27 Dec.
      This does not establish whether Anthropic received the request.
      A replay of the same fresh Discovery with 13.4.2 produced 25
      targets, versus 20 on 13.4.3. See cross-cycle diagnostics above.
      [verified] Causal probes on copies of 86488d2a, no provider calls.
      Discovery model, prompt, schema and eight primary page batches
      matched. Exact requests may differ. Clearing only the six exclusions
      on sheet 15 removed six missing signals with unchanged geometry.
      On 9 the 40 px search accepted all four nearby readings. The
      contained OCR fragment ", 15" vetoed each expansion as unrelated
      evidence. Removing only that veto preserved all inputs and took
      four signals to zero. On 4, 5 and 6 both pieces of the title panel
      expanded to 98-99.6% core IoU. One stamp per page removed all three
      duplicates and preserved the separate note on 4. These probes
      explain 13 review zones. They do not validate a general fix.
      [verified] The seven other targets are on sheets 3 (1), 4 (1),
      7 (1) and 11 (4). Only the note on 4 recurred from the earlier
      pair. The fresh Discovery separated both views on 8. Moving just
      the outer left edge on 3 back by 4 px removed its clipping signal.
      On 11 restoring the earlier left edge of the lower left envelope
      removed both the clipping and the uncovered ven-01 signal.
      On 7 two absent end views produced one review zone. Zone count is
      not a quality metric. Preserve the independent core and label
      coverage checks. These observations are diagnostic, not thresholds.
      [approved for 13.4.4] Resolve covered fragments, nested dimension readings
      and duplicate stamp expansions in Python before model review.
      Keep unresolved areas and evaluate against reference coverage.
      [P1, pending] Identify the original provider error, preserve safe
      diagnostics per attempt, and distinguish failed review from a
      successful registry. Recheck fresh and fixed inputs separately,
      including TV Unit. Classification and Membership remain deferred.
    - **Detection 13.4.2, previous QA baseline, Floor 06 reviewed.**
      [verified] Owner approved staging only. QA served 07e10d7 with
      Labor 14.3 as of 26 Dec 2026, 23:18 UTC. Main stayed at fb86692.
      GitHub Detection and UI gates passed for the candidate
      (52022771547, 52022771575) and staging (52023558904, 52023558888).
      Staging verified the candidate's existing UI reports. Both Pages
      builds and Railway QA deployment 8870972127 succeeded. Public
      manifest, shell, iframe, health and Core revision matched. The
      separate shell tab showed the existing one-tab guard. Direct QA
      Core rendered Sign in. No new RFQ or paid call during deployment.
      Compare against 7896f73 using the saved baseline below.
      [verified] Keep the grouped review. Resolve identical duplicates
      and unambiguous labels locally. Preserve independent gaps, group
      related signals, show adjacent cores without edit rights, and
      do not turn OCR padding into a new view. Do not invoke Haiku
      for type uncertainty alone. Pack whole zones by estimated tokens,
      encoded bytes and image count with 15% headroom. Send each full
      sheet once per request. Retry only rejected keys once.
      [verified] Retain all 13 TV Unit regions and boxes on the saved
      input, 0.49-0.55 s locally with no Haiku verification. Floor 06
      used the saved first inventory of QA run 31eaa8d1, same-source
      raster, paths and OCR. The two accepted grouped views on 3 and 8
      give 64/64 matches in both revisions (63/66 on the original
      reference). Both missed views recovered on 3 and 5. All 14
      stamps retained, both false additions on 10 removed, N33 on 4
      recovered. Enclosed readings 3994 to 4022 of 4079 located.
      No previously enclosed box lost. 11 readings have no position.
      [verified] Initial Haiku decisions clipped a recovered outline,
      missed labels and later dismissed a separate note. Preserve the
      corresponding isolated contour, closed paths and scale line.
      A dismissed standalone framed note now retries only when it
      still lies outside all boxes. Two offline replays reproduced
      the final output with matching request digests. Paid scope used
      four Haiku checks plus one authorized retry of 4 and 5 only.
      [verified] 31 to 14 zones, 7 to 2 calls including retries.
      Final requests took 11.312 s for 14 and 14.243 s for 2.
      Input tokens 138201 to 58324. Paired local CPU-side wall times
      21.01 and 20.58 s, with two 1 px differences from QA when
      rerendering the old baseline. [estimate] Including provider
      waits under the two-worker policy gives about 58 vs 46 s for
      verification alone. No new OCR, Discovery or downstream calls.
      [verified] Floor 06, owner staging run 59828b45, 26 Dec 2026.
      Persisted all 15 sheets, 88 Discovery islands, 89 final,
      14/14 title blocks, 18 decisions and 83 reread decisions.
      The comparison manifest verifies 15/15 rendered sheets, matching
      primary pixels and Mistral annotation profiles. No standalone
      document_ocr receipt found. Full primary OCR replay is unverified.
      Saved detector-only records and checked the readback in
      benchmarks/detection/floor-06/59828b45/ under the main workspace.
      [verified] Keep batching. Eight Discovery batches plus one retry
      on 8. Haiku review went from seven calls to two, including a retry
      for one zone on 5. Provider duration sum 53.408 to 19.172 s.
      Two corrections returned. On 3 the patch repeated the input
      boxes. On 4 the standalone N33 note was added. Original 66-view
      reference, CoreBBox IoU >= 0.50, 54 before and 64 after review.
      Two separate sections on 3. On 5 the drawing fits a loose box
      (0.493). On 8 the shared box is acceptable but a partial extra
      island remains and the sheet is flagged. Retest edges, extra
      stamp fragments on 2, 4, 10, 15 and the three-piece cover.
      [verified] Island coverage before the 13.4.3 update. Compared
      runs 31eaa8d1 and 59828b45 on the same 15 sheets. All 4090
      reading texts match by sheet and ID. Seven OCR boxes changed
      by up to four pixels with no effect on the comparison. Of 4079
      located readings, 105 outside vs 72 previously. 38 always out,
      65 previously enclosed and two partial fell out, 34 now enclosed.
      All 67 were outside at initial Discovery. Of 105, 27 real PDF
      dimension labels on the two sections on 3, two merged misreads,
      71 observations at 19 captions and scales, five sheet identifiers.
      On 3 Python refused entire dimension expansions when A-A and B-B
      would also enter the box. The 1167 by 1320 px reading "11" put
      nine editable islands in one zone. Haiku answered about the stamp
      and samples. Verify final enclosure independently of the answer.
      The first offline control had one rejection. A targeted replay
      matched 18 zone rectangles, reason sets and editable indices. One
      sample edge differed by 1 px. Only live records used for scoring.
      [assessment] 26 signals grouped into 18 checks. One useful new
      note, ten zones still missing relevant labels (73 observations),
      two with wrong scope, five addressable locally. Three observations
      in a read-only neighbour on 5 and 29 outside local check crops.
      Haiku's 16 no_mistake replies and unchanged correction on 3 do
      not prove coverage. No new paid calls. Classification deferred.
      [owner proposal] Starting at a view, grow each side repeatedly
      over nearby groups until a clear gap separates it from other
      content. [verified] On the original Floor 06 raster at 200 dpi,
      sheet 3 has 14 and 30 px gaps to the side chains, 22-23 px
      between columns, then 84 and 100 px to neighbouring graphics.
      The B-B caption is 107 px below its drawing. On 13 all four
      view captions have an 89 px gap. Only one was fully covered.
      [proposal] Use local text scale, aligned dimension chains and
      actual strokes for growth. Do not propagate through empty BBox
      corners or absorb neighbouring cores. Test caption groups by
      alignment, scale line and repeated placement independently of
      the dimension gap. Keep settled edges when a label is ambiguous.
      Check the 27 dimension occurrences, all 19 caption locations and
      unwanted expansion on independent drawings before choosing a rule.
      Evidence under benchmarks/detection/floor-06/59828b45/
      outside-and-verification.json and output/pdf/
      Floor06_Detection_13.4.2_vs_13.4.1_OCR_Islands.pdf in main workspace.
      [verified] In 82 paired crops spanning 57.288 s, 23 decisions
      confirmed, 54 disputed (seven partial), six unlocated.
      [pending] TV Unit on QA and fresh repeatability. Owner paused
      evaluation after rereading. Classification and Membership deferred.
      [P1, deferred by owner scope] File Review reopening. First server
      render succeeded, then a new session failed at file_review.py:649.
      No cycle or source reference receipt in the query. Empty timing
      HTML reproduced the Streamlit exception on creation and refresh.
      Check persistence and handle absent timings before testing restore.
      No application changes. First visible render time unverified.
      Evidence in the main workspace under
      benchmarks/detection/floor-06/31eaa8d1/verification-13.4.2.json,
      verification-13.4.2.png and edges-13.4.2.png.
    - **Detection 13.4.1, QA baseline and earlier experiments.**
      [verified] Owner approved staging only. On 26 Dec at 21:42 UTC
      the staging shell and Railway QA both served 7896f73 with Labor
      14.3. Manifest, iframe, service health and Core revision agreed.
      Core rendered Sign in. The separate shell smoke tab displayed
      the second-tab guard. No new RFQ or paid call during deployment.
      Main remained fb86692. GitHub Detection and UI gates passed on
      codex/detection-13 (52011697550, 52011697523) and staging
      (52012588216, 52012588406). Staging reused the UI artifacts.
      The separate Workers check 160818261755 failed with zero
      annotations. Both Pages checks and Railway QA succeeded. The
      existing Workers investigation remains deferred.
      [verified] Owner's QA run 31eaa8d1, Floor 06, 15 sheets.
      First File Review render after 427 s. Replayed logged changes,
      reproducing all 90 final types, cores and envelopes. Original
      reference, CoreBBox IoU >= 0.50, Discovery / Python / final:
      drawings 51/61/63 of 66, information 5/15/15 of 19. Of these,
      title panels scored 4/14/14 of 14. All were identified on
      first pass, six only around lower fields and four around logos.
      Python improved 10 drawing matches on sheets 5, 7, 13, 15
      and all 10 partial stamp matches without adding islands.
      [verified] Owner accepts the two adjacent views sharing a box on
      sheet 3 and the section/elevation sharing one on 8 in this run.
      Headings inside corresponding envelopes on 13 are acceptable.
      Scoring those two unions gives 52/62/64 of 64 drawings. This
      does not establish edge precision or a general merge rule.
      Model verification added a real detail on 3 and drawing on 5,
      plus two false fragments on 10. Both missing zones reproduced
      from PDF dimension clusters with saved OCR positions. Centers
      missed existing envelopes by 40 and 12.5 px. The model had no
      existing scope or read-only island boxes for those two zones.
      The near-identical-box check accepted the partial duplicates.
      [verified] Haiku verification only. 31 zones in six calls with
      a six-zone cap, then four rejected decisions in one retry.
      Both true additions came on retry. Final decisions included 23
      unchanged, four boundary corrections and two false additions.
      Provider durations sum to 53.408 s, about 37.189 s with paired
      execution and the retry barrier. Exact wall time unavailable.
      [superseded by 13.4.2] Offline triage retained both true misses:
      handle 10 unique OCR edge extensions in Python when no other
      reading or core is touched, keep two enclosed stamp fragments
      as context, combine two signals for the same gap on sheet 5.
      Reconstructed inputs gave 18 zones, three primary calls under
      the six-zone cap. All eight corrections stayed in scope, including
      both false ones. Supply nearby cores for review.
      [implemented in 13.4.2] Owner accepted removing the
      six-zone cap for Haiku verification. Pack complete zones by
      payload budget with headroom, count and send each full sheet
      once per batch. Preserve all local crops and keyed decisions.
      Keep targeted retries. Both true additions required the retry.
      On saved inputs, two parallel batches fit all 31 primary zones
      and one fits the preliminary 18. No live timing or recall yet.
      [implemented in 13.4.2] Extend triage. A text or dimension cluster
      alone cannot demonstrate a new view. With no independent marks,
      close fully covered readings and combine uncovered ones with
      the applicable existing boundary review, showing nearby cores.
      Protect unclaimed visual evidence even without OCR. Include
      unclaimed framed notes. Do not trigger on type uncertainty
      alone pending the owner's separate classification review.
      [verified] Offline signal selection only. Starting from 18,
      two fully covered text groups cleared, four were routed to
      existing zones including both false additions on sheet 10.
      One new uncovered note on sheet 4 matched N33 at IoU 0.94.
      13 proposed zones retained both real misses and all four
      boundary decisions. Reconstructed with saved OCR, same-file
      candidate metadata and local raster. On separate saved local
      inputs, Floor 06 went from 43 to 23 and TV stayed at zero.
      This preliminary estimate predates the 13.4.2 Haiku tests.
      [verified] Cover title, date and revision were separate from
      Discovery onward. The cover prompt gives no grouping rule.
      Six nested stamp fragments on 2, 4, 5, 6 and 10 also predated
      model verification. Three OCR boxes exceeded stamp envelopes by
      up to 8 pixels on 2, 6 and 14. No associated text loss established.
      [pending] Review partial duplicates and cover grouping. Retest
      core tightening on 3 and 14 and the original left edge on 15.
      N33 returned in the 13.4.2 local test. Island acceptance pending.
      Evidence: benchmarks/detection/floor-06/31eaa8d1/ in the main
      workspace (before-after-islands.png, overlays, geometry).
      Owner deferred categorization. Membership was out of scope.
      No production authorization. The following evidence predates deployment.
      [verified] Local update over ab87902. Owner approved the island
      and verification update, with no deployment. Keep 95% duplicate
      merging separate from coverage. Use native paths and raster marks
      on each page. Candidates remain search hints. Retry a batch page
      once for a likely omission, protect existing islands, labels and
      context, and send remaining conflicts through local inspection.
      Follow measured contours and ruled title panels without trimming
      evidence. Preserve sparse paths and separate components.
      [verified] 32 blocks passed Detection Gate, 10 revisions in this
      update. 612 Detection tests and 4,104 UI contract unit tests passed.
      The browser suites below refer to the first build only.
      [verified] A further 12/12 Haiku Discovery calls used with saved
      OCR. TV, eight Floor batches, a page 9 frame retry and repeats
      of 7-8 and 13-14. Stop here. No other model calls or deployment
      authorized. The final geometry ran locally on the recorded replies.
      Keep measured geometry. TV matched 13/13 cores, outer boxes and
      types, with the materials heading recovered locally. Discovery
      3.97 s, local inspection 0.36 s. Floor 06 took 27.16 s and 9.46 s
      respectively. Core matches rose from 51 to 62/66 versus the first
      local build. On the same fresh reply Python improved 52 to 62
      (45 to 57 at 0.70 IoU). No prior 13.4.1 match lost. The provisional
      0.50 IoU score is for the benchmark only. 15/19 information regions
      including 14/14 title panels. All 2,948 readings previously fully
      inside a BBox retained coverage. This does not verify attribution.
      Keep recovery in saved replay. It took pages 7 and 13 and rejected
      a broad replacement on 8. Page 7 reached 8/8 on both fresh replies
      after local processing, page 13 reached 7/7 twice. Retest page 8.
      The second reply merged two views, falling from 3/3 to 2/3.
      Offline checks flagged it. A further live retry was out of budget.
      Missed the full target. Page 3 has a merged pair and a missing
      circular detail. Page 5 has one loose plan at 0.49 IoU. End views
      on 7 were labelled front_elevation. On 8 the plan was called
      section and the cut floor_plan. No complete type reference.
      Retest actual verification on 3 and 8. Type consistency deferred.
      43 Floor zones vs 53. All reached the offline verifier. A blanket
      simulated no_mistake left one measured gap open after retry.
      Live verification, fresh OCR, rereading and first visible File
      Review latency still require separate testing and authorization.
      Evidence under benchmarks/detection/{tv-unit/829d7e4b,floor-06/5f573f42}/
      local-13.4.1-update-metrics.json and local-13.4.1-update-sheet-7.png
      (Floor 06) in the owner workspace.
      First local build ab87902 and original diagnostics follow.
      Owner resumed the build on base 19d1f33. No deployment. The
      Detection Gate passed all 32 blocks (14 new revisions) and the
      nested suite passed 604 tests. The final UI Python run passed
      4,104 tests. All 11 local browser suites passed. The separate
      historical Last Estimate source assertion remains deferred below.
      No change to Membership or Identity.
      [verified] 12 of 12 paid Haiku Discovery calls used with saved
      13.4 OCR in the first run. No live OCR, verification,
      rereading, Membership or end-to-end File Review timing.
      Keep literal keys, source-preserving graphic merge and per-sheet
      coordinate checks. TV retained 75 readings. Floor 06 retained
      4,090 readings and 117 proposals as 107 regions with source boxes.
      All nine reconstructed primary request hashes matched dispatch.
      Every reading ID and text was present. Round trips on 75 and
      4,079 located readings differed by at most 1 and 2 source pixels,
      respectively. The other 11 Floor readings already had no box.
      Full fresh OCR completeness remains unknown.
      TV unit 829d7e4b, 7.49 s for Discovery plus 0.69 s local inspection.
      Retest. 12 raw islands plus the materials heading recovered in
      Python, 13/13 matched cores and outer boxes at IoU >= 0.50 and
      13/13 types including the diagram. 21/21 number readings, 17
      individually boxed drawing labels. One leading dash absent from
      the saved text. Both section envelopes intersect the OCR rectangle
      for 30 mm. Neither contains it fully. Retain the open conflict.
      Floor 06 5f573f42, eight primary groups in pairs, 30.60 s for
      Discovery plus 17.33 s local inspection using source PDF linework.
      The three old provider calls alone took 17.55 s sequentially.
      Retest batching. First replies matched 50/66 depictions versus
      24 in 13.4 and 48 in 13.3.1. Five older 13.3.1 matches were lost.
      On 8-13 the corresponding counts were 22, 1 and 24 of 26. At 0.70
      IoU the overall counts were 41, 17 and 44. Python reached 51/66
      at 0.50 with five depictions completely uncovered. Missed the goal
      for document context. Just 2/19 matched and 1/14 full title panels.
      No full type oracle. On 8 the plan was classified as a section.
      53 zones vs 87 previously. A synthetic blanket no_mistake replay
      delivered all 53 zones and kept one measured drawing open after
      the targeted retry. No inference about live verification quality.
      [verified] The three standalone probes were separate from the
      primary result, 13.57 s in total. On 7, 8 and 13 the matching
      scores changed from 3/8 to 8/8, 2/3 to 2/3 and 4/7 to 5/7.
      Automatic recovery did not fire. On 7 the six matched candidates
      became three despite all eight drawings being found. That
      score rejected the better reply. Each of the six first cores
      is within one pixel of a Mistral proposal. Missed the goal for recovery.
      [verified] Page 7 replay, no new model calls. The normal retry
      never ran (6/6 anchors matched). Feeding the diagnostic reply
      to improves_layout returns false. All six old cores each contain
      a distinct tighter core from the repeat. The subsequent local
      check flagged one missing zone p7z1 covering both omitted ends.
      Grouping original PDF segments by shared endpoints yielded two
      disjoint outlines there, uncovered in the first reply and matched
      at IoU 0.84 and 0.85 in the repeat. This is a local observation,
      not a validated detector on other drawings or scans.
      [verified] Follow-up offline diagnostic on the whole sheet, with
      no candidate boxes or reference targets in the detector. Group
      source vectors by shared pixel endpoints. Of 12 groups with at
      least four vertices and nonzero box area outside all first cores,
      only two have standalone OCR numbers alongside both axes. Each
      also shares its 98 by 222 pixel extent with a represented group.
      Both are the omitted end views and both are covered on the repeat.
      These corroborating signals can trigger one sheet-level retry.
      Do not require repeated dimensions for every drawing or infer
      island count from component count. Superseded by the update above.
      See benchmarks/detection/{tv-unit/829d7e4b,floor-06/5f573f42}/
      local-13.4.1-metrics.json, local-13.4.1-islands.png (TV) and
      local-13.4.1-sheet-7.png (Floor 06) in the owner workspace.
      [verified] 117 proposals comprise 61 Mistral regions, 46 embedded
      PDF images and 10 text clusters. The 46 PDF placements match the
      source within one pixel. Ten match the same depictions as Mistral,
      14 are logo placements and 22 are small fragments. Every reference
      depiction overlaps one proposal by at least 80% of its own area.
      52/66 also meet IoU 0.50. On 3 and 7 two projections share a
      proposal. On 15 two areas are only partially covered. This is a
      candidate check, not an assertion of complete OCR. No fixed target
      count for candidates. Google and Mistral returned all 15 pages and
      RapidOCR references occur on every page. Native text lacks Hebrew
      words for independent matching. Full persisted OCR is missing.
      Separate paired Discovery experiment, prior to verification: all
      seven printed depictions on 10/11 had matching candidates. Four
      predicted cores on 10 match the drawings on 11 at 81-91% IoU.
      Evidence: 5f573f42/pair-10-11-core-comparison.png.
    - Keep full vector geometry in Python. Send complete pages, merged
      OCR and candidate boxes in page-scoped records. Bring relevant
      segments into local checks. On stored inputs, omitting the full
      segment lists reduced primary context characters by 80.6% while
      preserving all 4,274 readings and 117 candidates. The planner
      estimated that the old 6/4/5 groups each fit the token budget.
      Validate recognition separately. No paid requests in this probe.
    - Validate cores against page ink, check disjoint regions without
      the 12% filter, check uncovered drawing clusters and captions,
      and verify all stamp cells. Owner direction: classify drawings
      from visual geometry independently of captions. Keep captions in
      evidence and BBox. Distinguish receding depth edges, the five
      face projections and cut material in the shared definitions. Check
      the same drawings with and without captions, including open
      cabinets, sections, axonometric drawings and details.
      Require one response field per zone, retry only invalid zones
      together, recheck patches against the source and retain unresolved
      cases explicitly. A local schema probe rejected one answer to
      three checks that the current reply schema accepted. Fresh model
      behavior now has the partial QA evidence above.
    - [verified] Manually reviewed both prompts and the actual keyed
      reply schemas. All 23 types match. Keep detail and reference as
      optional modifiers. The owner declined a new automated name check.
      Keep the existing version gate.
    - Owner confirmed the local-first reread sequence. Reuse the
      approved derived-line fix above. Match complete occurrences and
      resolve unambiguous independent agreements, check page contours,
      then try local RapidOCR for disputed numeric values. External
      rereads are reserved for remaining conflicts and anomalies.
      [verified] Floor 06 contained 108 reading conflicts and five
      sequence checks. In a read-only probe, 13 conflicts compared a
      Google reading to a composite containing it. Another 28 had matching
      full code strings after normalizing hyphen spacing, over 90%
      overlap of the smaller box and no competing Rapid reading in that
      location. These 41 are candidates for local reconciliation only.
      Preserve ambiguous grouping and differences such as 3.00/13.00,
      60/09 and 27,15/37,15. Recheck other sources and position before
      a local decision. Verify decisions and exceptions against print
      before eliminating a reread. Never cap outstanding conflicts.
    - [verified] Local 13.4 replay with saved OCR, matching 200 dpi
      rasters and local RapidOCR kept the 33 TV marks. Wardrobe retained
      both approximate 180 positions and suppressed the extra joined
      line. One invalid Mistral box recovered from Google g252, ending
      at x=2100. Five potential crop conflicts fell to three, all still
      disputed on the stored replies. Keep the raw observations.
    - [verified] Floor 06 saved input estimate yielded three batches.
      Replaying old islands on the original pages flagged a white core
      and a merged drawing on 7, retained the corresponding core on 8
      and raised a type conflict and two missing regions on 14.
      These are local signals only. Retest new model output, time,
      and repeatability on fresh runs before acceptance.
    - Recheck the same inputs, especially sheets 7, 8, 14, on repeated
      runs and held-out cases. Record per-block gate revisions before
      release. Preserve previous TV/wardrobe gains. Measure time to end
      of rereading separately from saving or File Review.
- **P1, deferred by owner, progress stalls and rushed finish.**
  [verified, historical] Detection 13.2
  removed the Processing plan prepared event in 1923454 without updating
  the UI reader. On 13.3.1 staging the 15-sheet trace omitted this event.
  Offline execution of the current progress JS without a plan reproduced
  23.997839% at 210 s, published as 23. All 29 older completed cycles
  on this PDF supplied a plan. Local 13.4.1 restores the work plan before
  Discovery, with separate verification, rereading and saving signals.
  [Verified, 16.4] All three signed-in runs contained the plan event.
  The original missing-plan failure was not observed. The owner still
  sees pauses and a jump near completion. Replaying current progress JS
  with recorded stage times and two history inputs per run produced
  79.3–85.9% to 99.2% in 0.70–0.99 s. Actual browser pacing is unknown.
  [Proposed, P1] Measure stage boundaries, first editable screen and
  populated fields during the blocks 11–13 scheduling review below.
  Calibrate the final curve after block 14 readiness stabilizes. Reuse
  existing events. No artificial wait, no early 100%. Check small and
  large runs, background tabs, failure, cancellation and user edits.
  Treat a confirmed freeze or false completion separately and promptly.
- **P1, active, Floor 06 save and File Review.**
  [verified] Detection 15.0, 31 Dec 2026, 9c5aa461. The Registry audit
  failed before the RFQ and cards were written. 57014 at 08:44:45 UTC,
  then 520 twice, then 521 checking the event ID. Other runtime requests
  timed out. Two readbacks found no Registry audit, RFQ or cards.
  The exact error sequence reproduced offline. Actual failed bytes and
  database cancellation cause remain unknown. A scripted Floor 06 B
  audit measured 10.34 MB raw, 7.12 MB in drawing_text and 1.27 MB
  compressed. The 14.13 archived audit for B was already 10.60 MB.
  [verified, failed audit only] Detection 15.1, f7297302. The failed
  Registry receipt and its 444,068-byte archive were read back with
  matching digest, size and RFQ scope. Verify the successful path and
  File Review after the Membership issue below is resolved.
  [Owner approved, verified locally] The complete
  Registry audit now uses private immutable gzip storage. SQL receives a
  small receipt with File Review projections and an idempotent event ID.
  Restore checks owner, run, size and digest. Failed runs retain their
  own audit. Only successful events can qualify as published evidence.
  Legacy inline evidence remains readable.
  Two Floor 06 inputs and TV Unit round-tripped offline. The simulated
  57014/520/520/521 outage left one recoverable archive, no false
  acknowledgement and no publication. Confirm successful writes and
  private read-back on an authorized staging run.
  [verified locally,
  13.4.6] Owner approved a private gzip archive plus a small ledger
  reference. Reuse content-addressed Storage. Validate owner, digest
  and run on retrieval and accept old inline events. Track archive
  bytes and each write phase separately, plus post-provider wait and
  fusion timings. Exact read-back on historical Floor 06 and TV Unit.
  The same historical PDF had no retained vectors. Current local
  extraction adds 48,715 segments, 9.65 MB of compact JSON. Historical
  package with these segments and new rereads measured 16.24 MB,
  archived to 1.54 MB in memory. [unknown] Exact failed payload size
  and upstream cause of HTTP 520.
  [verified, keep, 13.4.6 Floor 06 run 6b546604] Saved 26.51 MB as
  3.26 MB in 2.55 s. Repository read-back verified run, company, digest
  and source PDF. Both OCR statuses reported incomplete due to RapidOCR.
  Upload to File Review browser ready 553.37 to 354.03 s. Worker return
  after the cycle timer 157.24 to 3.66 s. [open] First File Review server
  marker still preceded browser readiness by 54.47 s, including a 15.94 s
  transition timeout. Isolate the browser wait and upload-to-worker gap.
  [verified] On staging
  13.4.5, run 3bed68e2, primary OCR persistence again reported HTTP 520.
  No document_ocr event was found. Original saved. The 329.8 s server
  timer omitted another 157.2 s before the worker returned, including
  synchronous OCR persistence and 15.1 s waiting for the original.
  First File Review server marker at 488.7 s from worker start. A 15 s
  transition timeout preceded File Review readiness at 530.8 s on the
  same trace. Retest durable OCR retrieval and time through browser
  readiness. Isolate slow writes before attributing all delay to OCR.
  [verified] Recurred
  on 13.4.3, QA 86488d2a, 27 Dec 09:29 UTC. Railway logged 520/521
  on OCR handoff and PGRST002 on the source reference after verification.
  Ledger has neither document_ocr nor rfq_source_original. The cycle
  receipt reports saved original storage. Registry and cycle persisted.
  This later incident cannot establish the cause of the 09:25 failure.
  [verified] QA 13.4,
  5f573f42, 26 Dec UTC. Saving started 18:39:20. Railway costerly-qa
  logged Supabase 520 on document_ocr at 18:40:41, then 521 on source
  reference and cycle diagnostics at 18:40:42. Browser trace 8a79b
  timed out on processing_to_file_review at 18:40:57 and reported
  dropped progress and company_access_retry at 18:42:06. The RFQ,
  registry, cards and previews persisted. Read-only recovery could
  fetch cards and ledger, without OCR, original reference, final
  cycle or first-render receipts. The physical original is not known
  lost. [unknown] Cause of upstream failures, exact failed access
  query and visible recovery. Verify same-session Reopen project,
  durable handoff and recovery after transient failures without
  repeating recognition. Keep authorization checks. No fixes shipped.
  [13.4.9 staging retest, cbd6eec1] Still observed the 15 s transition
  timeout at 17:20:34 UTC despite first File Review server render at
  17:20:20. Browser ready was absent on this trace and cycle. No claim
  of visible completion or failure. Check the handoff on a fresh trace.
  [verified] The 13.4 File Review transition observer stops after 15 s and
  releases the progress screen on timeout only for a matching review.
  app.py offers company_access_retry as a warning and a Reopen action,
  distinct from the exception and processing-error signals. [likely]
  The timer can obscure recovery. Local 13.4.1 tests handle 520/521
  (including HTML), lost acknowledgements and exhausted retries with
  a single event identity. Cards keep their run and object keys.
  All 14 controlled browser scenarios passed, including stopping the
  timer, exposing the access retry and reopening the existing review
  after 15 s without a second upload. A persistent outage can still
  leave optional receipts missing. Retest the authenticated transition,
  durable records and time to first visible File Review on staging.
  [verified] Prior 13.3.1 worker started
  13:20:30 UTC on 26 Dec. Registry committed and cards present. Last
  stage Saving results at 13:28:44. Naming event persisted at 13:29:28.
  An independent Supabase status read returned 521 before subsequent
  successful reads. No saved document_ocr, source receipt, cycle, failure
  or first-render event as of 13:34:16. QA health passed. No evidence
  assigning the missing handoff to 521 alone. Check QA worker logs and
  persistence outcome for this run before retrying. No rerun authorized.
- **P1, retest timing on new files.** [verified] QA 13.4 Floor 06
  reached the next stage after 298.9 s and saving after 338.5 s.
  Primary OCR took 44.3 s. Verification start to first reread was
  166.9 s, with 16 calls including a retry. 43 external crop pairs
  took 25.1 s through manifest. Address false positives and incorrect
  decisions before increasing verification traffic.
  [verified] Prior 13.3.1 Floor 06 first OCR stage
  53.6 s. Previous three runs used four crop pairs each. After removal
  of the cap, 113 serial crop pairs (108 conflicts and five sequence
  checks) took 191.382 s from first request through manifest. Each pair
  waits for both providers, response storage and ledger writes. Prior
  median server cycle for 29 runs was 212.901 s. Proposed experiment:
  bounded parallel crop processing with ordered output, preserving all
  candidates, and explicit per-stage timing. A scheduling simulation
  reusing the 113 observed pair intervals gives 96.2 s with two slots
  or 48.7 s with four, assuming unchanged service and storage durations.
  These are estimates without provider contention. Check actual latency,
  rate limits and output equivalence before adoption. The saved 13.3.1
  run reached Membership after 420.85 s. Time to saving was 493.56 s.
  No new limits approved.
  For 13.3 to 13.3.1 on the TV unit,
  Discovery plus the verification interval fell from 16.820 to 13.875 s.
  OCR rose from 7.464 to 24.622 s. The extra wait for parallel RapidOCR
  grew from 1.673 to 17.459 s. Its text-region detection grew from 1.081
  to 15.194 s, initialization from 1.911 to 4.407 s. One attempt, under
  1 ms in queue, no recorded CPU throttling. Process CPU delta over OCR
  rose from 5.481 to 35.599 s. Cause unknown. First logged File Review
  moved from 46.480 to 63.400 s. Server time 42.900 to 59.548 s. Check
  whether detection time varies on subsequent runs before changing OCR.
  Earlier baseline through 13.3. Server time 95.882 to 42.900 s, first render event
  98.787 to 46.480 s from start. OCR 22.094 to 7.464 s including Rapid
  wait 14.517 to 1.673 s. Discovery 11.629 to 9.285 s, both retried stamp
  validation. Review 22.940 to 7.535 s (three zones to two). One run per
  build cannot isolate model effects. No acceptance of repeatability yet.

**Earlier offline replay only, same saved Discovery answer as 13.2.2**

- Select the working transcript before issuing evidence IDs. Correctly
  linked words covered 22/22 raster lines, up from 19. One list dash still
  differs. Both names in the stamp matched PDF and Google. No rejected
  0091 or damaged text copies reached the checked requests. For the same
  saved paired OCR, the final fact inventory retained 17/17 drawing labels
  instead of 15. Previously, a redundant Google line could veto its own
  confirmed value (front 1600 and plan 4000). Preserve unresolved readings
  for local OCR without inventing a winner.
- Enclose a single view's caption and allow overlapping cores. Keep shared
  headings once with page or group scope. The nine graphic views stayed
  distinct. The two headings became separate context, giving 13/13
  reference regions with expected types instead of 11/13. All 17 drawing
  labels fit their own envelopes instead of 16. Check actual glyphs when
  padding overlaps another view. The shelf includes the full 30 mm label.
- Follow visible contours separately from provider boxes. The three
  projections retained their detached components and excluded all 13
  external labels from the core, previously none excluded. Render coverage
  rose from 93.7% to 99.8% of its approximate reference. **Retest** pale
  edges on other drawings. The two sample boxes preserved their contents
  but overlap with the reference fell from .958/.981 to .946/.945.
- **Retest** model quality and speed. The three prior review zones were
  resolved locally on this saved answer. That does not predict the number
  of zones or latency on a fresh answer. Check missed ink in large PDF
  containers, competing captions and visually overlapping views.

#### Baseline on isolated staging and the 13.2 incident

**P1, active, owner run evaluated 26 Dec.** Evaluate two outcomes against the
original sheet. The TV reference for source d499cf85f9 is in the project
workspace under `benchmarks/detection/tv-unit/reference.json`. It records
17 drawing measurements, four more values in the description, 22 raster
text lines, 24 visible PDF tokens, one embedded raster and 17 PDF lines.
Check nine graphical regions and four context groups individually. Allow
shared headings as context. Island count alone cannot decide acceptance.

- Check OCR and source coverage. Compare every printed occurrence, value,
  unit, position, text block, graphic and vector with the stored evidence.
  Distinguish recognition errors from losses during merging or transfer.
  Count omissions, extra readings and misplaced evidence separately.
- Check Discovery and verification. Compare the final islands against a
  sheet inventory fixed independently of model output. Inspect both boxes,
  type, captions, leaders, exclusions, missing islands, duplicates, splits
  and merges. Report changes introduced by verification separately.

Neither OCR provider agreement nor centre containment measures full coverage.
Do not score product ownership, item counts, Membership or Calculation here.
The prior staging approval covered 13.2.2 only.

[verified] Staging deployment completed 26 Dec. Candidate `e25437d` passed
Detection Gate (51928305648), UI release gate (51928305593, second attempt)
and all 11 local browser suites. The first remote Objects test saw a disabled
saving button but timed out measuring it. The unchanged job passed on retry.
Staging checks 51929797758 and 51929797809 passed. The staging branch had
no active required checks. Both gates were checked before pushing.
The staging wrapper, embedded QA server and revision endpoint matched
`e25437debb780c97767772e09db6cfc853d87d5b` and health returned ok twice
after a transient 502. This confirms deployment only.

[verified] Owner staging run `6423134d`, 13.2.2, same PDF. **Keep** the
pixel transform on this case. Offline round trips through the two logged
image sizes deviated by at most 1 px for 87 readings, 10 candidates, 17
lines and 22 boxes. This measures the transform, not model localisation.
All five sources completed. Correct alternatives were present for 17/17
drawing values, 4/4 values in notes, words on 22/22 raster lines and 24/24
visible PDF tokens. One list dash differed. One embedded raster and 17/17
vector lines were preserved (maximum endpoint error 0.48 px).

**13.2.2 findings, addressed locally in 13.3.** OCR handoff and island geometry
missed the goal. Once an OCR conflict is resolved, pass only the chosen reading to
all consumers. Keep rejected readings confined to original provider audit
data. Prevent re-entry through numeric labels, text and table copies, or
rereads. This supersedes the prior instruction to supply all alternatives.
Agent proposal pending discussion for genuine ties: reread the local region
and retain a single flagged location if the value cannot be resolved.

Derive core_bbox from the visible depiction independently of Mistral.
Remove the 20% growth cap for justified bbox expansion. Follow the callout
and enclose the full label, unit and leader. In this case the padded OCR
rectangle crossed the next core by 14 px while the actual text did not.
Removing the cap alone would leave the second rejection condition active.
Retest nearby competing callouts and shared headings as well.

- The accepted 1600 retained Rapid's rejected 0091 as a separate unmarked
  reading. Three correct Google lines (e69-e71) were present but unlinked.
  Only a garbled Mistral paragraph (e7) reached the notes island for those
  lines. The paragraph and individual lines fail the same-box test. Correct
  text links covered 19/22 raster lines despite an empty missing-readings list.
- All nine graphical depictions were separate and typed correctly. Eleven
  islands included the description and stamp but absorbed the two shared
  headings into front and stone. All nine cores reproduced Mistral bounds
  within 1 px, including 13 external dimensions on the three projections.
- Eight automatic expansions on six islands raised fully enclosed linked
  readings from 50/60 to 58/60, drawing labels from 14/17 to 16/17. The
  shelf section links e83 but ends at x=1467. All visible 30 mm glyphs
  fall in the adjacent floor section. Growth needed 33.5% and the padded
  reading touched the next core. Sonnet returned no_mistake. The other
  outside link is invisible publisher metadata in the stamp. Compare the
  original PDF crops under `benchmarks/detection/tv-unit/6423134d/`.
- The first Discovery failed stamp-field validation. Retry succeeded.
  The whole-raster verification patch referenced 16 stamp IDs outside
  its local scope and was rejected. The other two checks left the shelf
  and stamp unchanged. No fresh inference by the agent. One sheet only.

**P1, active, owner decision 26 Dec.** Preserve usable Discovery results
when the candidate list or a local verification is faulty. Keep geometry
and OCR references strict. Local 13.2.1 includes the three-task contract
below. Staging approved for 13.2.2. Production remains unapproved.

**P1, active, frame alignment. Owner decision 26 Dec.** Preserve one
oriented page grid in Detection through the File Review and Evidence handoff.
Convert to the measured pixels of each supplied model image only at the
boundary. Return all model geometry to page pixels before local checks.
Keep downstream decisions out of scope. The staging decision above supersedes
the earlier local-only hold.

The first live Discovery returned layout
in pixels of the 1985 x 1404 review image while the supplied coordinates
and frame used 3308 x 2339 page pixels. Only 2/73 linked OCR centres fell
inside their assigned envelopes. Scaling that same response from review
pixels to page pixels placed 66/73 inside. The second live Haiku trial
used review-image coordinates for all inputs and mapped the reply back
offline. It reached 78/79. These are containment checks, not recognition
accuracy. The original 13.2.1 trial used a separate script.

[verified] The 2,000 px review renderer cap predates 13.2. It yielded
120 dpi here. 13.2 kept both known image sizes in Python but sent only
the page dimensions in Discovery and accepted reply boxes directly.
13.2.2 fits each image to both model vision limits before sending. Python maps
evidence, candidates, vectors, both island boxes, detail proofs, review zones
and patches. The TV sheet uses 1985 x 1404 for Discovery and 1307 x 924 for
verification. The crop is a zoom. Replies use the full image grid for that
call. The canonical page remains 3308 x 2339. OCR crop offsets, rotated and
padded Membership crops, outlines, overview annotations, identity fields,
previews and stored view boxes now use the corresponding page transforms.
Historical OCR keeps its recorded page dimensions when a different preview
raster is present. A regression test caught the opposite precedence.

[verified] Local 13.2.2, keep the transform and retest live. The saved
second Haiku reply on source d499cf85f9 reproduced 78/79 linked OCR centres
and 8/9 linked graphic intersections in the app. Its outgoing geometry matched
the successful trial. A network-blocked replay with four no-change decisions
and simulated Membership preserved all four view cores and four final boxes
in the frozen evidence registry. All three mock File Review references matched
their packages and preview crops rendered. No object-count or UI acceptance.
Synthetic PDF rotations at 0, 90, 180, 270, EXIF orientation, mixed page
sizes, invalid corrections, provider windows and edge pixels are covered by
`tests/test_detection1322.py`. Detection Gate verified 32 blocks against
`3fdfdeb`, with 453 offline checks and 2 gate tests. The standard unit
profile passed 4,100 tests. Browser checks are recorded above. Local replay metrics
are in `/private/tmp/costerly-1322-local/tv-replay.json`. See the live
owner run above for the independent OCR and island assessment.

**P1, pending, evidence assignments. Agent finding, defer to the approved
association work.** On the TV replay the publisher string from the lower
left was linked to the title block on the right. Graphic c3 is over the
sample but linked to notes. The existing dimension halo attached SF00029
(`117`, inside the title-block area) to the render and extended its bottom
from 2052 to 2173. The fresh run separated stone and veneer, correctly
linked c3 and returned top_view. The hidden publisher link persisted.
Do not tune to this file or alter ownership
rules as part of the pixel fix.

Earlier feasibility experiment, superseded by 13.3. An isolated process
with the review model overridden addressed all seven mocked requests to
Haiku on the saved TV input. 47 focused tests passed with the override.

**P1, pending, verification latency.** [verified] On staging run
`6423134d`, Haiku Discovery used 3.790 + 3.248 s. One Sonnet verification
batch took 22.178 s (23.1% of 95.882 s elapsed). Offline replay of the
accepted Haiku output through Python alone matched all eight local repairs
and the final sheet exactly, including its mistakes. Sonnet Membership
took 24.7 s for the stage, with 15.841 s for the main call and 8.524 s for
shared sources. Keep the model choices for Discovery, verification and
Membership independent. Agent recommendation for discussion: reserve vision
review for competing semantic interpretations after deterministic checks.
Test the benefit against a Python-only baseline on multiple sheets.
The Haiku trial above supersedes the earlier Sonnet model choice.

Replay of the saved responses
reconstructed six copies of the page and six crops in the first Sonnet
request. Wall time 39.57 s, 21,108 input and 1,661 output tokens. Timing
by network and generation phase is unavailable. The planner counted every
image at OCR dimensions, splitting ten zones into six and four. Using
actual image sizes in the same estimate gives 81,077 against a 105,000
budget for all ten zones. Sending one page per batch gives 47,633.
These 13.2.1 estimates include the output allowance. 13.2.2 budgets actual
model pixels and packed visual tokens. The four replay zones fit one request.
Proposed after the frame fix, reuse the page once per request, keep zone crops and independent edit
scope, measure first token and generation times, and verify bounded reasons.

[verified] Same TV sheet, stored 13.1 OCR, no fresh OCR or Membership.
Live 13.2.1 returned 10 islands on the first attempt without candidate
accounting errors. Ten conflict zones required two batches. The authorized
single Sonnet call handled six zones. The external test limit stopped the
second batch before transmission. Offline replay with an unavailable second
batch accepted three of the six corrections and preserved the rest with a
page flag. The second Haiku trial had four zones and no live verification.
Two Haiku calls and one Sonnet call consumed 40,639 input and 3,447 output
tokens, estimated USD 0.091085 using project rates. No budget remains.
No complete live verification or File Review acceptance. Local evidence
is in `/private/tmp/costerly-1321-local/`. Retest before deployment.

**P1, completed, Detection 14 staging evaluation before Membership.**
Owner approved the release scope through 2.8 and the associated OCR
rereading changes on 28 Dec 2026. The implementation and local replay
are complete. The owner ran TV Unit and Floor 06 and subsequently accepted
the [14.3 checkpoint](DETECTION_V14_3_STAGING_CHECKPOINT_2026_12_28.md).
The live comparison is recorded below. Keep this evaluation separate
from any future changes to Discovery, Verification or Classification.
Check new drawings and scans before wider adoption. Membership input
experiments remain separate. No production approval.

[Verified staging, 28 Dec 2026] `11d90d8fbf8e3373b2c7d602dd4c2d9bdd682b5c`. Candidate checks
52277738330 and 52277738311 passed. The latter required an unmodified
Navigation retry. Staging checks 52279677215 and 52279677227 passed.
The staging branch did not require checks remotely, so both were confirmed
before the fast-forward. The wrapper, manifest, frame target, health and
Railway QA revision matched. Deployment 8901107633 succeeded. The full
offline comparison through crop scheduling reproduced 13 Google and
8 Mistral requests with dispatch intercepted.

[Verified staging comparison, 28 Dec 2026] Floor 06 069ebbcb against
cbd6eec1 at 13.4.9. Primary marks supported 162/162 native controls
by PDF source position, previously 152. Dimension cases still disputed
fell from 19 to 3. Keep the local evidence for this drawing and retest
on other inputs. Reread candidates 50 to 20, windows 48 to 13, receipts
91 to 21. All 6 confirmations in 14 were local. Of the other 14 cases,
5 had partial readings, 3 were unresolved dimensions and 6 stayed
unlocated. Crop time including writes fell from 19.11 to 5.75 s. The
stage ledger also covers Membership preparation. Time through that
stage fell from 171.68 to 112.60 s. Both OCR archives read back.

[Verified attribution, 28 Dec 2026] Reapplying 14 to the recorded 13.4.9
primary sources produced the same 1,476 mark texts per page as fresh 14.
1,474 boxes matched exactly. Two text boxes on page 12 varied by up to
2 px. All 22 previously combined marks in line-assembly-2-5.csv disappeared
as joined values. Each old region intersects the expected separate marks.
These are overlapping checks on one drawing. Keep 1.4, 1.5, 2.5, 2.7 and
2.8 here. Retest independent files. Of 28 accepted fragments across five
partial sequence decisions, zero passed the measurement predicate. All
21 receipts succeeded. Compare external rereads with a local-only control
on fresh files by additional correct dimensions and labels, false
confirmations and wall time before changing routing. No change approved.

[Verified timing] Keep Render on this sample. All 15 primary PNG hashes
matched between staging runs. Render went from 28.35 to 10.62 s. First
and last page submission went from 9.50 and 27.77 to 3.00 and 10.13 s.
External crop call span went from 17.25 to 2.86 s. Final write wait went
from 1.67 to 2.79 s. The earlier run included an 8.87 s Google request.
Fewer calls and writes are repeatable on replay. Exact latency is not.

[Verified, retest geometry and classification] Strict reference matches
74 to 76 of 85, accepted types on common locations 54 to 57 of 70.
Outside readings increased from 27 to 57, including 32 on sheet 5.
The proposed repair mixed the missing view with an existing plan and
was rejected. On 8 the narrow section was dismissed as already covered.
Review those two misses, the merged cuts on 3 and the short CoreBBox
on 9. TV Unit 4a97558e matched 13/13 regions, 12/13 types. The 30 mm
shelf label extends outside its BBox. Classification replaced a correct
front_elevation with render. No live TV Unit 13.4.9 run was found by
hash. On identical stored inputs 13.4.9 and 14 produced 33 identical
primary marks and zero reread requests. Staging measurements in
benchmarks/detection/{floor-06/069ebbcb,tv-unit/4a97558e}/island-types.json.

[Verified, 28 Dec 2026, fixed Discovery replies] Replayed both sets of
initial sheets with each stored page inventory. All 30 original local
coverage, gap and target records reproduced. Swapping inputs changed
zero local BBox or CoreBBox coordinates, gap lists or review targets.
The same repeat proposals were accepted or rejected. With fixed final
13.4.9 boxes the two reading sets left 27 and 27 entries outside. With
14 boxes they left 56 and 57. The extra entry is the split of 101 into
10 and 1 on page 5. Page 8 already missed the narrow section in the
first answer in 13.4.8 (8391d493). Verification added it then. In 14
it accepted no_mistake. Fresh responses may depend on the changed OCR
context. Suggested next comparison, repeat batches 4–6 and 7–8 with
identical images and only OCR context varied. Keep Verification separate.

[P1, pending, existing File Review timing investigation] Both transitions
timed out before the browser readiness event. It arrived 119.6 s and
75.4 s after the first server render started on Floor 06 and TV Unit.
Verify time to first visible frame before inferring a user-facing delay.
No Membership, UI or deployment changes in this comparison.

[Verified local build] Floor 06 replay with recorded primary OCR and
islands produced 20 triggers, 6 interval resolutions, 13 windows and
21 planned provider requests versus 50, 1, 48 and 91 on 13.4.9. There
were 112 local model calls versus 114 in the trial below. The sets of
confirmed values and their contributing readings matched the trial
on all 15 sheets. See the subsequent staging measurements above.
The local rendering and inspection paths processed TV Unit and Floor
06. All 15 Floor 06 PNGs matched the old local hashes.

- 1.5 PDF graphics and 5.3 Reread execution. Owner accepted local access
  to short segments for disputed dimensions. Python checks printed
  values against marked intervals before crop OCR. Leave ambiguous cases
  on the usual path. Retest beyond the Floor 06 replay below.
- 1.4 PDF text. Owner accepted for Detection 14. Refine native text boxes
  with glyph positions and retain writing direction and source observations.
  For ambiguous joins, use the original text runs alongside the dimension
  intervals in the existing local check. Preserve distinct overlaid labels
  and the raster path for scans. Retest independent drawings before wider adoption.
- 1.3 Render, implemented for staging. Owner approved the two-process
  experiment for the next Detection 14 staging build. Keep PyMuPDF, 200 DPI,
  PNG, rotation handling and visual coverage. Dispatch each ready page to
  OCR without waiting for the full PDF. Keep the current coverage method
  for the first comparison to isolate the worker change. Compare against
  13.4.9's four threads on the same staging resources with native extraction
  and OCR running. Measure first and last page handoff, CPU, peak memory,
  dispatch, queue delays and time to complete primary OCR. Protect single-page
  latency, concurrent uploads and the three quality criteria. Retest scans
  and physical content rotation. Deployment requires separate approval.
  [14.2, P1 active] Staging release preserves PNG and visual coverage,
  takes frame dimensions directly from PyMuPDF and moves the audit to
  the render worker. Measure raster and PNG thread CPU and elapsed
  time separately. Confirm dispatch and primary OCR latency on QA.
  [Retest] Five separate local runs per version suggested faster Render,
  13.42 to 12.81 s. Three alternating pairs gave the opposite result,
  11.88 to 12.66 s. The audit itself took 4.73 to 2.05 s summed over
  workers. Last sheet dispatch moved from 11.52 to 12.48 s. No reliable
  Render speedup. Keep a separate warm-worker control on the same host.
  [14.5 retest, P1 active] 1fe1613e vs 4956bceb, identical PDF and
  render settings. Thread CPU for raster and PNG on sheets 1 to 6
  rose from 5.37 to 36.04 s, then fell from 3.35 to 2.78 on 11 to 15.
  Railway QA minute samples reached 2.86 of 8 cores during OCR. Host
  contention remains unconfirmed. Owner approved Render and RapidOCR
  timing diagnostics in 14.6. Retest on staging. Compare CPU
  quota, throttling, run queue and overlapping work by stage on the
  same deployment before changing workers. Keep the raster identical.
  [14.7, owner approved, P1 staging retest] Removed the passive
  background histogram retained by 14.2. Read actual frame sizes from
  PyMuPDF or an encoded header. Local QA retained 16/16 original PNGs.
  [14.11, measured] Across 11 matched runs 1.3 took 8.23 to 55.52 s.
  In the slow run 8.11 s elapsed before the first raster task. The
  next 45.42 s cover the worker span. Raster plus PNG thread CPU
  increased to 79.26 s from 10.22 s on 14.10. No measured local
  quota throttling. Continue the paired experiment below under 2.4.
- 2.4 RapidOCR, P1 active. The owner approved server preload and a
  concurrency trial. Two workers with two inference threads each
  had less tail wait than 2 x 1 or 1 x 2 on Floor 06. Keep 2 x 2.
  [14.5 retest] Both engines were warm. Time attributed to detection
  summed across parallel workers grew from 18.27 to 133.29 s. Recognition
  fell from 14.52 to 6.91 s. Sheet 15 queued for 44.05 s. Compare the
  finish of the final job with collection start. In 14.6 compare signed
  last_finish_vs_collect_seconds, join_seconds and collection_seconds.
  Timed out runs have no final finish delta. Do not sum cgroup counters
  for overlapping stages.
  [14.7, P1 staging retest] Keep warm 2 x 2 threads.
  In 14 offline trials baseline median was 24.58 s, no-spin 24.47 s,
  dynamic scheduling 24.63 s, one then two workers 26.04 s, deferring
  both until Render 27.36 s. Identical image and reading digests. No
  demonstrated speed gain. The two isolated warm processes recovered
  a stalled worker twice (3.27 and 3.29 s with an injected 250 ms limit).
  Both files retained all reading digests. Floor 06 averaged 18.83 s
  vs 18.12 s for threads. Summed peak RSS was about 1,617 vs 1,080 MiB
  (upper bounds, not simultaneous memory). Do not adopt the experiment.
  Revisit if staging reports persistent workers_busy despite healthy CPU.
  [14.11, P1 deferred by owner, keep current tuning] 165/165 pages warm and complete in a
  single attempt. Extra RapidOCR collection took 2.16 to 25.56 s.
  Keep the current 2 x 2 configuration and overlapping starts. Twenty
  offline trials did not demonstrate a repeatable end-to-end gain.
  If latency work resumes, isolate Render, RapidOCR on fixed PNGs, both together, then
  both with native inspection on the same QA instance. Alternate
  order, compare warm and idle starts, worker CPU and a fixed compute
  control. Compare placements only if isolated work also slows down.
  Require unchanged pixels, readings, coordinates, dimensions and
  ownership. Verify full local readiness and full QA latency on Floor
  06 and TV Unit before changing defaults. No new deployment approved.
  [Verified locally] Blocked outbound connections, warmed both workers
  with pinned assets and reused them for two successive numeric jobs.
  Reused the two prewarmed engines on first use, rerun, page reload and
  a second browser context on one server. The 2.8 local crop path loads
  its own engine once per calling thread. With networking blocked, first
  two independent loads took 44 to 46 ms, then 7 ms on reuse. Leave that
  path unchanged unless it materially affects measured latency.
  The 6,319,431 bytes are in the image. Rebuilding a missing or changed
  model layer still fetches both files. A process restart reloads RAM.
  [Saved evidence] On 82264129 removing RapidOCR from page and local
  reads changed 1,476 marks to 1,378, 22 reread candidates to 47 and
  preserved 162 control dimensions. On 81b35109 marks went from 33 to
  18 and reread candidates from 0 to 9. The enabled replay reproduced
  all marks, support and boxes on all 16 sheets. Keep RapidOCR.
  [P2 deferred, proposal] When the owner wants to freeze model assets,
  separate the asset manifest from application code in the build cache.
  A cold builder still needs a pinned source or a prebuilt image.
  No persistent customer-result cache requested or enabled.
- 1.5 PDF graphics, proposed only. Select lines using source geometry at
  200 DPI rounded to 0.001 px before display rotation. Verify the additional
  borderline segments on other documents before any runtime change.
- 2.5 Line assembly, implemented for staging. Owner accepted for
  Detection 14 after the offline experiment below. Block a false thousands
  join or split an incoming string only when printed runs and marked spans
  support one partition of the same digits. Keep the original evidence,
  units, signs, real thousands and decimals. Pass ambiguous cases through.
  Retest on other documents, including true grouped thousands and scans.
  Compare actual mark selection and crop requests through 2.8 and 5.3.
- 2.6 Page pixels, owner accepted the unchanged implementation for
  Detection 14 after the offline comparison on Floor 06. Keep existing
  transforms and use the approved 1.4 glyph coordinates. Defer the extra
  optical box adjustment unless a new document shows missing values it
  could recover. At 2.8 check direction
  conflicts including the inverted 56 and 61 on p9 before a local reread.
- 2.7 Working bounds, implemented for staging. Owner accepted for
  Detection 14 after the local test below. Keep contour fitting, retry and the
  usual 10 percent padding. If another number enters the box and native
  glyphs are uniquely mapped, trim only the affected side up to the actual
  outlines, rounded outward. Never shave a digit to enforce separation.
  Preserve original bounds and the fallback for scans, ambiguous glyphs
  and unsupported fonts. Retest independent PDFs before wider adoption.
- 2.8 Reconciliation, owner approved and implemented for Detection 14. Keep physical identities from
  2.5 when two printed runs and successive marked intervals overlap.
  Match full codes across providers at one location with a visible dash.
  Reuse exact local crops on the same page at the same angle. Accept a
  single rotated native number only with a visible, uniquely matched glyph
  run and one marked interval verified at an independent scale. Preserve
  source observations and the fallback when evidence is incomplete.
  Retest scans, multiple scales, overprints, code variants and TV Unit.
- 3.2, 3.3, 3.5, 4.1 and 4.6. P1, completed 14.1 evaluation. Owner approved Detection 14.1
  experiments, build and isolated staging deployment on 28 Dec 2026.
  Keep the page input and initial batching. Test recovery before a layout
  retry. Follow-up cases are tracked under the 14.3 checkpoint.
  Test PDF outlines and blank gaps for missing and grouped views.
  Check that BBox includes attached labels and CoreBBox excludes external
  annotations. Test repeated layout hints for stamps and keys.
  [Verified offline, 069ebbcb] Both omissions were flagged after the first
  Discovery. Starting from one overlapping graphic candidate per gap, a
  trial used overlapping vector path bounds on 5 and aligned strokes on 8.
  Provisional CoreBBox IoU against the reference was 0.851 and 0.982.
  Using the candidate as the core scored 0.492 and 0.970. On 8 a separate
  chain of 25, 45 and 70 extended BBox through the caption with the existing
  geometry check. Only N31 stayed outside. On 5 the recovered BBox masked a
  separate framed instruction. Retaining the existing framed_note as a
  separate text_notes proposal reproduced its saved final box. This used
  the first-pass note signal. The recovered drawing type was unknown in
  both trials. No fresh Classification or model calls. The 162 OCR controls
  refer to selected intact native numbers. 1,288 primary marks passed the
  measurement predicate, which also admits dates and codes.
  [Verified offline, all 15 sheets of 069ebbcb] The first proposal cropped
  the circular detail on 3 (IoU 0.123) and repeated a box on 11. Revised
  trial after first Discovery, before a retry. Require a unique uncovered
  graphic candidate per gap, no competing core or explicit exclusion,
  vector paths or repeated aligned strokes covering the gap, and an
  independent labelled chain with matching sum and geometric scale.
  Use the closest unambiguous interval for each numeric label. Retain
  standalone framed notes. Add only, otherwise defer the entire sheet.
  No page IDs, expected values, reference boxes or saved verification
  patches in selection. The first chain check assigned 120 to two possible
  intervals on 5. Nearest assignment confirmed 35 + 50 + 35 = 120.
  On 8 the chain was 25 + 45 = 70. In both cases type remains unknown
  until Classification. The note on 5 reproduced its original box.
  All six original gaps reproduced. 3 and 11 retained the existing path.
  The circular detail on 3 is still missing. Sheet 11 retained 5/5.
  Three runs per variant retained the same final local geometry. Matched
  76 to 78 of 85, unmatched predictions 13 to 13, readings outside 57 to
  18, unlocated 11 to 11. No prior CoreBBox lost. Only the neighboring
  envelope on 8 retracted from the newly recovered caption. The control
  matched staging coverage and scope counts. Four one-pixel differences
  and a 61 px core edge difference on 6 were shared by both replay arms.
  Verification zones 8 to 3 with two batches still required. Reused saved
  accepted patches only for unchanged scopes. No fresh model responses.
  Median incremental rule time 0.199 s over 11 runs. Two paired local
  checks including the rule and excluding model time measured 16.06 vs
  14.40 s. Avoided repeat time at recorded durations 5.211 s. Live
  latency and response quality remain unknown.
  [Retest] 28/28 perturbations deferred, no additions on 13.4.6–13.4.9.
  On 11 other sheets, 33 masked matched depictions yielded 14 without
  gap signals and 19 deferrals. Zero recoveries on this extra challenge.
  [Verified 14.1 replay] The integrated planner kept all eight batches.
  The sheet with the most PDF segments (21,971) had no gap. Raw line
  count alone is a poor reason to split batches. Local recovery removed
  retries on 5 and 8 and retained the one on 11. The final inventory,
  verification scopes, checks and coverage matched the experiment.
  TV Unit replay matched the same 14 control end to end through review.
  Both runs shared a 7 px heading edge and a 1 px render edge difference
  against archived staging. No change in reading coverage. Check live
  behavior and other drawings before declaring a stable checkpoint.
  Evidence in
  benchmarks/detection/floor-06/069ebbcb/vector-recovery-offline.csv.
- 4.2, completed experiment. Keep existing visual conflict rules. On
  Floor 06, crossing lines indicated 182/264 synthetic clipped views but
  also fired on 8/66 intact references. Continuing lines caught 94/132
  synthetic splits with 0/175 signals on separate pairs. A shifted exact
  vector signature missed all 66 one-pixel shifts while geometry kept all.
  The independent-axes test resolved none of four archived merged zones,
  and no independent chain settled the six archived association cases.
  Similarity alone cannot decide a conflict or trigger a model call.
- 3.6 and 3.9, completed experiment. Keep the current labels, roles and
  prompt. Two paired Haiku runs per file on the same numbered crops,
  reversed order. Structural hints were available on 37/91 Floor 06
  islands. Exact types 66/78 twice without them, 61 and 62 with them.
  Roles 72 and 73 vs 71 and 70. The recovered cut on 8 was correct.
  The one on 5 was called top_view instead of section in every run.
  No hints eligible on TV Unit. The changed prompt alone returned 13/13
  vs 12/13 twice, insufficient evidence for a vector effect. No changes
  to 3.8, initial OCR, Membership or cross-view links.
  Treating three elevations as interchangeable left both baselines at
  66/78. It raised both vector trials to 63/78. Keep exact scoring.
- [Verified, 14.1 candidate 45766b6] Fresh local Haiku with existing
  OCR took 78.52 s for Floor 06 (Discovery 24.04, Verification 39.33,
  Classification 14.93). Matched 78/85, including 62/66 depictions.
  Ten unmatched predictions, 61/78 types. Twelve readings outside, three
  partly covered, eleven unlocated. Two of eleven zones still failed.
  TV Unit 15.24 s, 13/13 regions, 11/13 types. No new local addition in
  either run. Running 14 on the exact same recorded requests reproduced
  all islands, types, targets, failures and coverage on both files.
  These timings exclude primary OCR, rereading and Membership. Two Floor
  batches differed in encoded byte length from the staging archive.
  [Retest, 3.3] Splitting sheets 4 to 8 from two to four batches raised
  first-pass matches from 18 to 23. Unmatched predictions rose from nine
  to ten. The narrow view on 8 remained merged. No new packing rule.
  Evidence in benchmarks/detection/{floor-06,tv-unit}/local-14.1/experiments.json.
- P1, proposed follow-up to 4.2, pending owner decision. Differentiate
  an oversized occupied core from two adjacent views inside one core.
  Diagnostic only, no automatic edits. A single independently supported
  inner outline identified exactly two candidates on the fresh inputs.
  On 5, CoreBBox IoU for open rose from .493 to .851 with the proposed
  geometry. On 8, the proposed cut matched .982 but simply replacing the
  existing box would lose the front. The same signal on 13.4.9 included
  an already-correct cut (.970). Require evidence for the second view
  and protect existing geometry before proposing a split. Keep this out
  of the missing-view rule. Test other drawings and untouched controls.
- P1, completed 14.1 comparison after three staging runs.
  The owner selected 14.3 as the subsequent checkpoint.
  Repeat on a new drawing before generalizing.
  [Verified deployment, 28 Dec 2026] Detection 14.1 commit
  45766b65b86146c7355599281f4989a0a2bd88bc. Local Detection Gate 33
  blocks and 763 staging-profile cases, including 17 recovery controls.
  Local UI contract 4,104 tests and 11 browser suites. Candidate Detection
  52294611674 and UI 52294611499 passed before staging. Branch protection
  was absent. Staging Detection 52296403247 and UI 52296403483 passed,
  the latter using the tested candidate reports. Cloudflare Pages QA
  161733479625 and Railway QA deployment 8903184253 succeeded. Shell,
  iframe target, build, both revisions and health matched at 12:39 UTC.
  The browser showed the secondary-tab notice without an accessible
  original tab during deployment verification. No production push.
  [Verified owner runs, 28 Dec 2026] 4a97558e to 81b35109 (TV Unit)
  and 069ebbcb to e4b2610c (Floor 06) reached File Review. OCR text
  preserved throughout. TV matched 13/13 with 13 correct types.
  Floor matched 76 to 82 of 85, including the circular detail on 3.
  Keep local recovery on 8 for evaluation (section, core IoU 98.2%).
  No local recovery on 5, final core IoU 49.2%. Missed goal on 11,
  a good retry core failed the existing BBox coverage check. On 75
  common targets, correct types went from 61 to 60. Floor elapsed
  through rereading rose from 113 to 224 s despite fewer Discovery calls.
  [Verified repeat, 28 Dec 2026] Floor 06 run 82264129 reached File
  Review, 162/162 control dimensions, 81/85 core matches, 56/81
  accepted types. The 75 shared locations scored 61/60/50 for 14,
  14.1 first and repeat. All 12 zones received valid decisions. Page 8
  had its section on the first pass. Page 11 was restored on retry.
  Page 5 retained all content in a wide core (49.3% IoU). Both page 3
  cuts were grouped. Elapsed to reread end fell to 177 s, OCR to 42 s.
  Lasting changes require retest. No checkpoint approved. The owner
  comparison of blocks 3.1-3.9 and 4.1-4.6 and the evidence links are
  in benchmarks/detection/Detection-14.1.md. Review the page 11 retry
  decision separately from duplicate merging.
- Detection 14.2, P1 completed Floor 06 comparison. Isolated staging only.
  Compare fresh TV Unit and Floor 06 with 14.1 (81b35109 and both
  e4b2610c and 82264129). Score OCR completeness and rereading,
  island coverage and boundaries, then strict Type on common matches.
  Time Render, RapidOCR preload, queue, recognition and residual wait
  separately from end-to-end time. No checkpoint or production approval.
  [Local candidate 8df97c9] Detection Gate verified 33 blocks, 768
  staging-profile tests and 75 top-level checks passed. The local UI
  unit contract passed 4,104 tests. The local startup and cache probe
  passed. Fresh owner runs and server warmup timings remain open.
  [Verified staging 2026-12-28, 15:03 UTC] Detection 14.2 bafa817,
  Labor 14.3. No runtime differences from 8df97c9. Candidate gates
  52319541728 and 52319541936 passed before promotion. The staging
  branch was unprotected. Both staging checks 52320887481 and
  52320887766 passed. Cloudflare Pages QA 161816694199 and Railway QA
  deployment 8906239052 succeeded. There was a transient HTTP 502
  during cutover. Full revision, wrapper, target, health and the guest
  sign-in form verified after cutover. No production push.
  All 11 local browser suites passed on the release (857.54 s).
  Paired local primary processing without remote providers went from
  27.91 to 27.16 s on Floor 06, RapidOCR tail from 1.50 to 0.91 s.
  Exact raster, coverage, frame, RapidOCR and numeric outputs matched
  for both PDFs. Do not infer a File Review latency from these times.
  The candidate catalog and local evidence are under
  benchmarks/detection/Detection-14.2.md.
  [4.1, verified locally] On the same 12 zones of 82264129 inspection
  took 16.77 to 19.77 s for 15 pages, preparing inputs 0.76 to 1.06 s.
  [Verified owner run 4f31c409, 28 Dec 2026] Floor 06. Keep 1.3 and
  2.4 for retest. Same 3,988 merged text entries, 162/162 controls,
  48,715 PDF lines, 107 candidates and 1,641 RapidOCR text/box pairs
  as both 14.1 runs. Render 16.98 s, all 15 pages prewarmed, no
  timeout. RapidOCR collect 0.072 s, native PDF join 16.64 s. OCR
  44.53 s. Block 4.1 inspection cost 22.03 s in Discovery. Through
  rereading 146.44 s. First File Review server marker 325.74 s from
  selection. Browser transition timed out without a ready event in
  the observed trace. Server timing does not establish visible latency.
  [14.2 missed boundary goal, revisited in 14.3] 80/85 cores, 59/77 common types
  vs 62 and 52. Of 63 outside readings, 45 on sheet 9 and 14 on 10,
  including controls 303 and 86. Replay suggested before rule changes.
  On 9 the partial left elevation triggered no layout retry. Both
  reviews addressed four isolated text labels, no accepted decision.
  On 10 the right-hand dimension chain triggered no zone. Check for
  incomplete graphics and uncovered dimension chains without extra
  calls on covered controls. Retest both PDFs, TV Unit still pending.
  Evidence in benchmarks/detection/Detection-14.2.md and
  benchmarks/detection/floor-06/4f31c409/island-types.json.
- Detection 14.3, P1 completed. [verified staging] Owner-approved isolated
  deployment 2919ef9 on 28 Dec 2026, verified at 16:03 UTC.
  Both release gates passed for the candidate and staging. Shell,
  Railway QA, iframe, health and clean guest sign-in form verified.
  Owner accepted the [staging checkpoint](DETECTION_V14_3_STAGING_CHECKPOINT_2026_12_28.md)
  on 28 Dec 2026 through the end of OCR rereading. No production promotion.
  [verified] Floor 06 staging 8ad241df vs 14.2 4f31c409. Same PDF,
  all 162 controls read. Full containment 160 to 162, matched cores
  80 to 82 of 85, accepted types on common regions 61 to 64 of 79.
  PDF extraction 33.65 to 20.38 s with identical 48,715 lines.
  Start through reread 146.44 to 135.18 s. Upload to first server
  File Review render 325.74 to 338.09 s. One live run per version.
  No matching 14.2 TV Unit run
  in the release window. Keep the 14.1 TV Unit run 81b35109 and
  the paired offline 14.2 replay separate. See the versioned catalog
  for links to gates, baselines and the three quality criteria.
  [verified locally] Reusing the fill sequence kept the full native
  evidence identical on both PDFs. Endpoint indexing and a conditional
  OpenCV line search reduced inspection time. Forced OpenCV and the
  candidate produced identical inspection results on 60 archived sheets.
  Skipping the line search on every page remains rejected for mixed input.
  On 4f31c409, recover the measured projection on p9 and the outer rail
  on p10. With fixed inputs, 80 to 81 of 85 cores, control containment
  160 to 162 of 162, outside records 63 to 5. No lost matches in six
  replays. The other five inventories were unchanged on paired local
  images. This does not establish fresh Discovery repeatability.
- P1, pending, island boundaries after 14.3. On 8ad241df both versions produced identical local
  inspections and seven zones using the same archived Discovery input.
  Retest the p9 schedule and nested duplicate. The schedule was absent
  from Discovery and linked_label expanded the right elevation over
  the whole OCR table. The p5 cut has an oversized core. The cover is
  fragmented. Both p13 headings were added and retyped as text_notes.
  Check tables for independent structure before expanding adjacent views.
  Compare unmatched predictions (7 to 10) with the original references.
  Preserve the p9 and p10 dimensions and all 162 enclosed controls.
  Check repeatability, TV Unit, another layout and a mixed scan.
  Compare OCR, BBox and core coverage, exact types, verification
  decisions, render, RapidOCR, PDF join and elapsed through reread.
  Keep Membership out of scope. See benchmarks/detection/Detection-14.3.md.
- 4.3, P1 completed experiment, missed the quality goal. Owner kept
  runtime batching unchanged. Three Haiku requests with identical
  scopes. A single call took 23.81 s and matched 81/85. Concurrent
  groups of six took 17.72 s, accepted one more decision on first pass
  but matched 80/85 and missed the page 8 stamp. No retries in either
  arm. The 31.26 s first text delay on QA was part of the 35.40 s
  request, with the first event at 7.02 s. Provider-side split unknown.
- 4.1–4.6, P1 pending, review quality and latency. Reduce repeated work
  on the same annotation and avoid reprocessing unchanged geometry. Keep
  batching unchanged. Four zones remain on 4f31c409 vs eight on staging and nine
  in paired 14.2 replay. On fresh 8ad241df, four of seven zones
  resolved in two calls. All three rejected decisions concern one
  caption under the p9 schedule. Haiku 16.53 to 12.33 s, finalization
  1.93 to 7.26 s, total verification 19.16 to 20.73 s. Check repeated
  work on edited pages before changing the model or batching.
- 3.9, P2 pending. 3.9 and 4.3 trials were excluded from 14.2.
  [14.5 retest, 1fe1613e] The p1 revision label became a title_block
  and entered the template comparison. All 14 actual stamps remain.
  Recheck cover labels separately. Low layout similarity (0.1798 here)
  is supporting evidence only. P8 has a plan above a section and
  elevation. Discovery merged the lower drawings. The repeat labelled
  the shared box front_elevation but still spanned both outlines.
  Verification returned no_mistake on p8z1. Classification kept both
  drawing boxes as section. Retest mixed views, including sheets where
  only sections are valid. Keep image delivery independent under 6.2.
  [P1 staging retest, 14.6] Inspect no_mistake_evidence after every
  accepted no_mistake. Frozen p8z1 reports both outlines inside a
  shared core across the gutter. Two p13 zones have no center owner.
  Preserve model decisions. Reassess these signals against the pixels.
  [Owner, P1 ongoing] Track role-changing Classification mistakes. Frozen
  controls include TV 712779d3 front to render, 1fe1613e p13 two product
  projections to floor_plan and p3 section to side_elevation. Evaluate
  both lost and false Product Views. Track merged geometry, modifiers,
  ambiguous plan types and same-role errors separately. No rule approved.
  [P1 experiment completed, missed the goal] Purpose, visual form, then
  Type versus the 14.5 prompt on identical reconstructed inputs, four
  paired Haiku runs per file. Floor 06 Type 264/320 to 249/320, Role
  270/284 to 260/284 on unambiguous controls. Lost Product Views rose
  from 4 to 16, false ones fell from 9 to 7. Section hits rose from
  35/44 to 39/44 while side_elevation fell from 16/24 to 4/24. TV Unit
  stayed at 12/13 Type and 11/12 Role per run, front called render in
  all eight calls. Median call seconds 10.70 to 10.42 and 2.89 to 2.00.
  Retained the 14.5 prompt. Below, the subsequent tests isolate cut
  evidence and dimensioned projections versus render.
  [P1 analysis, proposal only] The trial also removed the ordered
  first-match instruction and regrouped labels. It does not isolate
  purpose ordering. On the same unambiguous Floor 06 controls, A fixed
  42 provisional Role errors and introduced 8 over four repeats. B fixed
  43 and introduced 19. Preserve reassignment and score both directions.
  First isolate the render definition in A. Distinguish projection of
  the whole item from local recesses in a shaded elevation. Protect true
  perspectives. No new prompt, policy or call approved.
  See benchmarks/detection/classification-14.5-sequence/ in the
  Costerly workspace. No product changes.
  [P1 experiment completed, prompt retained] Keep the 14.5
  Classification prompt for now. On the same 105 islands, four
  repeats each, a new render definition missed the TV facade in all
  four. Giving the model the earlier Type and both measured axes and
  paired marks reproduced all 92 provisional Floor labels unchanged
  in every repeat. Do not adopt those prompt experiments.
  [P1 approved for staging, 14.6] Candidate E uses the provisional Type
  only in Python. Resolve conflicts using dimension lines on both axes,
  a local section mark with corroboration, or an aligned elevation with
  an explicit side title or three compatible measured projections.
  On unchanged 14.5 answers Floor Type 264 to 275 of 320, Role 270
  to 281 of 284, Product View errors 13 to 2. TV 13/13 and 12/12
  each repeat. On the saved 14.5 Floor result the gain was one scored
  Type and one Role. One change on sheet 5 is outside the benchmark.
  Confirm against new files with dimensioned perspective views,
  mixed cuts, remote references and repeated modules before checkpoint acceptance.
  Reuse existing full OCR strokes without re-extracting the PDF.
  See benchmarks/detection/classification-14.5-geometry/ for the
  prototype, 17 controls and evidence. Production code in 14.6 replayed
  all 11 saved label sets without changing the experimental result. No
  new prompts, images or model calls. Fresh classification is pending.
  [P2 owner deferred] Retain provisional Type and current role handling
  in Discovery. Revisit simplification only after classification work.
  With saved Discovery answers and frozen local inputs, collapsing
  five flat projection labels left every geometry and review zone
  unchanged on 16 sheets. Substituting unknown everywhere raised
  review zones from 8 to 58 on Floor and from 0 to 1 on TV. This did
  not test a changed Discovery prompt.
  Owner approved the stamp protection in local 14.3 after replay.
  Two distinct field labels in a provisional title_block protected
  72 true stamps across seven saved runs. One change on 82264129,
  p9 (56 to 57 of 81, roles 72 to 73). No new false protection.
  [verified] 8ad241df protected the true p9 stamp. All 14 matched,
  six additional title_block predictions vs one previously. The guard
  was not applied to these six. Check independent stamp and legend
  layouts and fresh crops. Review the six excess assignments on cover,
  samples and information blocks. Track section (11/13 to 10/13), plan
  confusion on p4, p8 and p14 and the p13 headings on fixed inputs.
  [P2, integrated nested-stamp safeguard, broader review deferred] Test whether
  strong letter predominance identifies non-product text regions. In
  6b9a0e02 the actual p9 title_block survived. Classification promoted
  a nested text_notes to front_elevation. Its core was entirely inside
  the stamp and all 69 ev references were shared with it. Letters as a
  fraction of letters plus digits in distinct ev boxes/text after stripping
  table tags were 94.8% vs up to 78.3% at 33 matched single-role Product
  View sites in five Floor 06 runs. One document cannot set a universal
  cutoff. Compare text alone with containment, repeated stamp evidence
  and independent drawing geometry. Include heavily annotated views.
  Keep the narrower confirmed nested stamp correction from 7.1.
  Keep flexible elevation scoring as a separate deferred experiment. Global
  structural hints remain rejected. Keep exact Type and Role.
- 5.1–5.4, P1 pending, value of external rereading. [verified locally] 14.3 preserves all 17
  previously confirmed dimension decisions across three saved runs.
  A continuous, independently read chain at another scale recovered
  two separate printed numbers on p3 in each run. This is one physical
  case. The expanded p9 scope also restored an eligible conflict settled
  by the existing sheet-scale proof. [verified] On 8ad241df seven
  local confirmations including the p3 split, 13 windows and 21 calls
  vs 14 and 23. Neither run fully confirmed another case externally.
  Reread 25.08 to 26.11 s. Audit three remaining dimension disputes
  and separate crop work from preparation. Compare external calls with
  local-only results before proposing any removal. Track the seven
  outside, four partial and eleven unlocated readings separately.
  Retest a scan, a second detail scale, true grouped digits
  and an independently labelled legend. No blanket exclusion by type.
  [P1 pending, 14.5, 1fe1613e] Retest punctuation in a material field
  overlapping a title_block and specification_table. On p11 to p15
  ten disputed rereads compared adjacent words to parentheses. Removing
  just these decisions in memory restored 20 Google tokens and changed
  nothing else in the inventory. Google word boxes overlapped punctuation
  from the same paragraph. The same 26 false pairs existed in both
  runs. In 14.5 a specification_table activated ten material decisions.
  [P1 14.6 staging retest] The same-paragraph atomic token check
  separates the 26 parenthesis/word pairs in the stored inventory,
  including the ten material decisions. Keep numerical, signed and
  technical conflicts and competing materials. Check that selected text
  remains available after a fresh run and reassess reread counts.

[Verified local screen, Floor 06 `cbd6eec1`] Reproduced 48,715 retained
segments page by page. The working index also omits 820,650 short and
72,077 other off-axis straight segments. In 18/19 disputed dimension
regions there was an omitted segment with midpoint inside the reading box
expanded by one shorter side on each edge (908 unique segments). Doubling
that margin still gave 18/19. These include possible glyphs and noise.
No corrected OCR values or measured runtime gain from this screen.

[Verified offline, 1.5, Floor 06 `cbd6eec1`, 13.4.9, 28 Dec 2026]
Local experiment only. The 48,715 original segments matched the saved
index exactly. Simply passing all omitted lines to the existing chain
check solved 0/19 disputed regions and lost one local control match.
Local PNG hashes differed from staging. The separate vector experiment
used the exact PDF and saved primary readings without crop responses or
pixels. Estimate scale from other agreed labels, test ordered printed
values against intervals, require end marks on short spans, and hold
ambiguous or overprinted labels. Against visual inspection, 15/19 regions
were fully accounted for. Three used retained segments directly. Nine
more could be inferred from gaps in the retained lines, with short
strokes giving direct confirmation. In three regions (p3 twice, p15 once)
short strokes supplied the otherwise missing middle tick. Other long
oblique lines added no wins. Held two overlapping annotations on p2,
a non-dimension caption on p9 and an overlapping zero on p10. In eight
other controls, seven outputs matched the drawing and one abstained.
These are exploratory results on the same drawing used to develop the
rule. Retest independent drawings, multiple local scales and scans before
considering runtime changes. No deployment or measured time savings.
Evidence in benchmarks/detection/floor-06/cbd6eec1/vector-dimensions-1-5.csv.

[Verified offline, 1.4, same Floor 06 replay, 28 Dec 2026]
Changing span positions and grouping to glyph runs alone preserved 15/19
disputes and 7/8 controls, with no new resolutions. Compared 44 native
labels with visible strokes in the Poppler render. For 16 labels at 90
or 180 degrees the median absolute cross-axis centre error at 200 DPI
fell from 13.35 to 1.20 px. Six equal-value PDF/OCR pairs then passed
the existing same-position predicate. Some later working boxes had
already corrected the shift. No measured end-to-end OCR or call savings.
Separately, matching distinct PDF text operations to pairs of drawn
ticks supported one extra dispute and one control. On p10, 0 and 2 were
overprinted. Both ticks of the 0 coincide. Preserve that observation,
while 2 is the positive interval corroborated by Google and RapidOCR.
On p9 two 2 labels have distinct intervals. Both cases abstained when
a required marker was removed. Still hold both p2 overlays and a p9
non-dimension caption. This order-based association is exploratory.
Retest across PDF exporters and genuine leading zeros before adoption.
Evidence in benchmarks/detection/floor-06/cbd6eec1/vector-pdf-text-1-4.csv.

[Verified offline, 1.3, Floor 06, 28 Dec 2026]
13.4.9 Render at 200 DPI, four workers. Applied 0/90/180/270 degrees
relative to the existing PDF /Rotate values. 60/60 displayed pages
rendered. Each 15-page pass took 11.86 to 12.89 s locally for rendering
and PNG encoding. All 1,347 spans, 3,698 glyphs, 46 image placements
and text directions matched after inversion (box delta below 0.89 px).
Antialiasing differed. In both directions every dark sample (gray <= 200)
had a sample of gray <= 245 within a 2 px square radius. This checks
visible strokes, not pixel identity or fresh OCR accuracy.

All 941,442 straight segments were present. In 1.5, 35 distinct segments
on pp 2, 3 and 9 crossed 2 or 8 px selection thresholds due to subpixel
rounding. A source-only comparison without rounding changed the original
set. Rounding the projected lengths to 0.001 px before rotation retained
48,860 identical segments across angles, including all 48,715 originally
indexed plus 145. Replaying 19 disputed and eight control regions with
the same OCR readings and freshly rotated geometry preserved all decisions
with either filter. No provider calls, runtime changes or deployment.
Evidence in benchmarks/detection/floor-06/cbd6eec1/render-1-3-rotations.csv.

[Verified local timing investigation, Floor 06, 13.4.9, 28 Dec 2026]
The staging render timer (28.349 s) includes dispatch (4.639 s) and
synchronous visual occupancy measurement (18.707 s), concurrent with
four render threads. Only 0.043 s elapsed between the end of a check
and the next delivery across 14 transitions. This does not measure
isolated raster cost. RapidOCR collection later waited another 20.356 s.
Locally with no OCR, the first inline check took 8.30 s wall time and
0.18 s on its own thread. Same coverage and PNG bytes across ten trials.
Four threads with current checks took 13.75–14.05 s, two threads 14.70 s
once, two processes 6.57–6.63 s. Adding asynchronous optimized coverage
to the process experiment yielded only a small further difference.
Live speedup and memory costs are unknown. No runtime change or deploy.
Evidence in benchmarks/detection/floor-06/cbd6eec1/render-1-3-timing.json.

[Verified offline, 2.5, Floor 06 `cbd6eec1`, 13.4.9, 28 Dec 2026]
Recovered the four input counts on all 15 pages (11,687 rows). Replayed
all 70 composites with matching IDs, text and original boxes. Used glyphs
and marked intervals from the PDF with calibration on other native labels.
No crop outputs or accepted marks were used as evidence for splitting.
Count distinct calibration values to avoid duplicate parallel contours
outvoting the actual scale. Multiple scales still need independent tests.

Of the 70 composites, 19 resembled grouped thousands at 13 locations.
All 19 joined distinct dimensions on visual inspection. The trial vetoed
18 at 12 locations. A shifted parallel pair on p4 remained ambiguous.
Kept the conservative window. With 15 percent more search room the other
pair passed, but the upstream split set also changed. One saved disputed
crop referenced a generated join. In the separate 19 disputed regions,
one join was vetoed, five compact input strings were split and three
already spaced strings mapped to distinct intervals. Two of eight control
regions had compact strings split. These overlap earlier 1.4 and 1.5
results. No additional resolved regions or avoided OCR calls claimed.

Compared to stored marks, 22 distinct accepted entries combine dimensions
on the drawing (14 agreement, eight local_reread). Split proposals matched
the visible intervals. Zero false splits on 162 other held-out single-run
numbers and their 317 matching optical observations. A synthetic grouped
2415 stayed intact. Missing strokes or glyphs yielded no changes.
Median paired overhead over seven local replays on all 15 pages was
0.090 s for the join veto and 0.185 s total including incoming strings.
Includes building the local indexes from in-memory strokes and glyphs.
Excludes extraction, later reconciliation and OCR. No runtime change.
Evidence in benchmarks/detection/floor-06/cbd6eec1/line-assembly-2-5.csv.
Samples overlap. Do not sum them as separate wins.

[Verified offline, 2.6, Floor 06 `cbd6eec1`, 13.4.9, 28 Dec 2026]
Checked the 11,687 primary inputs on all 15 pages. Replayed native PDF
projection (1,347), Vision polygons (8,384), numeric RapidOCR (523),
Mistral image labels (1,243) and checked the 190 nonempty Mistral page
block boxes as a multiset per sheet. The saved placements were reproduced
after the existing edge dispute and recovery steps. Five image labels
recovered and six stayed unlocated. On p6 the Hebrew heading that extended
3 px outside its image initially fit the tolerance. A conflicting Google
reading triggered the intended deferral. On p5 two instances of 35 inside
the same image make a value-only assignment unsafe. Also reproduced 147
Google crop projections. The 96 archived Mistral crop observations have
no original local polygons for an equivalent independent round trip.

The baseline reproduced all 1,188 first-pass agreements including support
IDs. Holding line candidates fixed, 1.4 glyph positions for single numeric
runs gave 1,224 agreements, with 36 additions and no lost agreements.
This is earlier agreement, not 36 additional correct dimensions. On p9
shifted native boxes left 56 and 61 apart from the corresponding optical
groups. The local reread at zero degrees supported 99 and 19. The 1.4
replay grouped native and Mistral correctly before local rereading.

The additional 2.6 trial required a unique physically supported interval
and separate optical corroboration for a moved label. It identified 24
orientation disagreements with Google. The trial kept the original text
and directions. It improved the estimated centers of 18 Mistral labels
from 17.75 to 2.00 px median largest-axis error against the independently
rendered Poppler strokes. All 18 were already correctly accounted for
elsewhere. The extra shift added and lost zero agreed values, including
with 2.5 joins and splits simulated separately. It did not change results
on the 19 disputed and eight control regions after 1.4. No regression
among 162 held-out labels (317 optical peers). The shifted set changed
from 14 to 30 when varying the search distance by 15 percent.
Seven local repetitions added 0.114 s median with 2.5 indexes available
or 0.261 s rebuilding from pre-extracted geometry. No fresh OCR, final
reconciliation, live timing or deployment. Proposal for 2.8, retest on
independent drawings before introducing new direction rules.
Evidence in benchmarks/detection/floor-06/cbd6eec1/page-pixels-2-6.csv.

[Verified offline, 2.7, Floor 06 `cbd6eec1`, 28 Dec 2026]
Used the 200 DPI frame, 1.4 glyph positions, 1.5 marked spans, simulated
2.5 joins and splits and unchanged 2.6 projection. Held values, sources,
direction and agreement logic fixed. The 1.3 worker schedule is outside
this measurement. Matched working_box to _confirmed on all 1,067 plain
numeric first-pass agreements. Of those, 1,052 mapped to distinct PDF
text runs. Left 15 unscorable labels untouched.

Scored visible pixels by comparing the original render with in-memory
copies that hid spatially disjoint text operations. Verified all glyph
IDs and the unchanged render before hiding labels. Counted differences
of at least 16 gray levels at 200 DPI. The trial used embedded font
outlines without these scoring masks. Using the native box alone cut
44 mixed boxes to 43. Trimming only edges facing another printed number
reduced 44 to 31 and foreign pixels from 1,181 to 479 (59.4 percent).
Boxes enclosing the center of a second printed value fell from nine to
one. All 44 improved. Thirty cannot be separated with an axis-aligned
rectangle retaining all their own visible pixels. No island inclusion
changed against the saved inventory. Thresholds 1, 8, 16, 32 and 48
all gave fewer mixed boxes and zero own-digit clipping in either arm.

Separately held 84 saved local-read decisions fixed where one printed
run remained identifiable. No clipping, one unavoidable overlap before
and after. All 162 intact controls across the two sets stayed unchanged.
First-pass inputs covered references from 12 of the 19 disputes and
five of eight control regions, without claiming new dispute resolutions.
Seven local passes on the 15-sheet input gave 0.116 s median for the
1,067 working boxes vs 0.145 s with the trial (+0.029 s). Reused primary
rasters, 1.4 glyph data and 2.5 spatial indexes. Included outline retrieval
and fitting. No fresh OCR, full-cycle timing or deployment.
Evidence in benchmarks/detection/floor-06/cbd6eec1/working-bounds-2-7.csv.

[Verified offline, 2.8 and downstream crop routing, Floor 06 `cbd6eec1`, 28 Dec 2026]
Held 11,687 primary observations and 83 islands fixed on 15 sheets.
Rendered locally at 200 DPI. PNG hashes differ from staging. With the
existing 13.4.9 code and local RapidOCR the marks and local read logs
matched on all pages. Reproduced all 50 triggers, the local chain match,
48 sent windows and 91 request keys. New counts are offline routing
results. No new provider OCR, Discovery, runtime edits or deployment.

| Trial | Local model calls | Compare median | Triggers | Chains before crop | Unique crops | Google | Mistral |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 13.4.9 | 350 | 3.75 s | 50 | 1 | 48 | 48 | 43 |
| Approved 1.4, 1.5, 2.5 and 2.7, unchanged 2.6 | 236 | 3.20 s | 33 | 6 | 26 | 26 | 21 |
| Same inputs plus experimental 2.8 | 114 | 2.39 s | 20 | 6 | 13 | 13 | 8 |

Three paired warm runs in rotating order produced identical decisions.
Compare includes image decode and local recognition with earlier glyphs,
indexes, splits and 2.7 fits available. Excludes 1.3 scheduling, provider
time and subsequent chain checks. Replaying the latter for nine remaining
dimension flags took 1.13 s with cold diagnostic caches, about 0.02 s warm.
The original provider span was 17.25 s including a single 8.87 s Google
call on p13 removed by the approved changes. Simulating four FIFO pairs
with saved provider durations gave 15.34 to 2.63 s. Replacing durations by
provider medians gave 5.64 to 1.73 s. Neither predicts File Review latency.

Of 122 local reads saved by 2.8, 87 had independent interval support,
23 involved code fragments and 12 repeated an identical crop and turn.
The first trial allowed 95 interval matches. Eight were unstable when
calibrating only with independent agreements, so retain those local reads.
24 full codes were corroborated, including all 12 old technical disputes.
On p12 the new 78 vs 01 conflict was a dimension crossing a code. Preserved
both 78 and VEN-01. All 24 additional code matches abstained on each of
seven negative perturbations. Keeping separate intervals recovered three
pairs of 2 on p12 that the initial simulation regrouped and skipped. All
100 distinct printed runs from 87 split observations reached distinct
marks within each partition. The six overlapping digits still share ink
inside their boxes. No own-digit clipping in the six or 87 interval checks.
162/162 held-out labels agreed in both new trials, 152 in the baseline.

Of 19 original disputed dimension regions, 12 matched before the final
chain check and four more passed it. All eight controls were accounted
for. Preserve the overprinted zero on p10 even though only 2 spans a
positive interval. Three flags remain open, two overlapping labels on p2
and a caption on p9. Five sequence alerts and six unlocated labels over
five windows explain the other ten windows. Do not add these savings to
earlier individual estimates. This is one development drawing.
Evidence in benchmarks/detection/floor-06/cbd6eec1/reconciliation-2-8.csv.

**P1, completed, 6. Membership Input Preparation.** The owner accepted
the [14.9 staging checkpoint](DETECTION_V14_9_STAGING_CHECKPOINT_2026_12_29.md)
on 29 December through blocks 1 to 6. Keep 6.6 off. The 14.3 checkpoint
remains available through rereading. Floor 06 delivered 92/92 and 87/87
crops with all three roles, 13 independent page overviews per run,
9,790 selected positions and the 15-page context in both. This accepts
the boundary. Open upstream cases, the TV Unit retest and product
grouping remain separate. Entries below retain the evaluation history.
[14.6, P1 blocked, 29 Dec 2026] Floor 06 630216f7, same source as
1fe1613e. Browser stopped at 67%. Server failed 465.5 s after the OCR
stage began. No File Review, full registry or document_ocr receipt.
14.3 was retained at that point. The 14.7 repair and 14.9 acceptance follow.
- [P1 staging retest, Ownership boundary] The primary request returned normally
  with 96 images in 7.18 s. Ownership returned HTTP 200 and end_turn in
  2.94 s with 25 images. compact_json.expand raised ValueError on line
  71. Reproduced on the current Ownership prompt with the matching prompt
  fingerprint. Only source_links uses a positional string row. The wire
  schema admits both 3 and 5 entries, while strict zip requires exactly
  source, anchor, mark and witness. Actual bad length unknown.
  [14.7] Approved minimal fix uses required named fields. Empty lists
  remain valid. Malformed rows are counted separately from valid links
  and notes. Verify the live response on both files.
  The decoder predates 14.6. The new non-object crops also reach Ownership
  through its negative Object View filter. Confirm intended scope before
  changing it. No causal attribution to the larger input.
- [P1 pending, latency and receipts] Floor 06 406ac91a (14.11)
  took 383.4 s vs 254.3 s on a1d50e5b. The repeat e07b4f59 took
  201.5 s with fewer optional reviews. The slowdown did not repeat.
  Compare matched review workloads and render, RapidOCR and inspection
  CPU before attributing the remaining variation to infrastructure.
  [verified, 30 December] 2ee2465f finished OCR in 31.732 s but failed
  in 7.2. Include it in OCR timings only. Registry assembly timing
  review is deferred by the owner until Membership. Compare matching
  optional review counts before timing Python assembly. See the Detection benchmark and the 1.3 / 2.4
  follow-up above for the scope of the remaining investigation.
  Earlier observation. Last Discovery answer to Island
  verification took 200.89 s vs 11.57 s in 14.5. Local layout, inspection
  and input preparation share this interval. Persist validation_timings
  before downstream failure to distinguish the cause. Verification calls
  accepted five of six zones in two attempts. p9z1 remained rejected.
  Classification applied 83 labels. Browser progress is forecast-based.
  Check terminal error delivery and keep server events distinct from
  progress estimates. No new progress timer proposed.
- [P1 pending, incomplete OCR] Primary OCR lasted 124.88 s vs 104.19 s.
  Manifest failed with all 15 page and 90 crop Google/Mistral receipts
  present for 48 reread windows. The manifest reports 22.03 s for crops.
  Determine which primary readiness check failed and preserve per-page
  readiness on failure. This did not stop the primary Membership call.
  [14.7, owner approved for isolated staging, P1 retest] Scope ends at Membership
  input except the minimal Ownership contract fix above. Keep complete
  crop delivery, selective page overviews and punctuation separation.
  Retest Classification, Island Verification, rereads and token estimates
  on full inputs. Do not attribute the 14.6 failure to a proven timeout.
  [Native PDF] The same 45 s document deadline succeeded on all four
  stored 13.4.6 to 13.4.9 controls and seven 14 to 14.5 controls, with
  a 41.43 s high. With versus without the private OCR marks on the same
  current extractor, two offline runs each, mean 9.77 vs 8.63 s and
  21.00 vs 6.15 MB. Keep the marks. Local IPC only, eight transfers per
  format, identical reconstructed payloads: 107 ms whole vs 86 ms for
  per-page messages plus 5 ms partitioning. No staging speed claim.
  [14.7 verified offline] Stream complete pages into parent memory.
  Retry outstanding pages once within a shared 90 s total and 45 s
  inactivity limit. Recovery, late failure, ordering, retained marks
  and missing-page status passed offline. Preserve a single archive.
  Independent timing receipts require staging verification.
  [14.7, P1 staging retest, partial] Floor 06 192bfedf on 8a3b8b7f
  reached the File Review server marker in 216.58 s. All sources on
  15 pages, 162/162 held-out dimensions, 91/91 crops, 13 overviews,
  9,790 mapped OCR rows. Native PDF succeeded on the first attempt.
  Render 27.78 s, PDF 22.54 s, RapidOCR wait 11.61 s. Retest latency
  variability. No live retry. The combined_review route did not test
  standalone Ownership in that run. See owner benchmark
  benchmarks/detection/floor-06/192bfedf/comparison-14.7.json.
  [14.7, verified retest] Floor 06 ae7d891b and TV Unit 63d799aa
  reached the File Review server marker in 229.51 s and 40.48 s.
  Full OCR diagnostics, 162/162 and 21/21 control dimensions,
  89/89 and 13/13 crops, 13 and 1 overviews. Both standalone Ownership
  calls returned successfully on technical_groups. This verifies the
  call path, not the semantic accuracy of the assignments.
  [P1 pending, Verification and Classification] The two 14.7 runs
  matched 62/66 and 63/66 depictions under the same CoreBBox rule.
  Review p7 duplicate, p8 merged section and false no_mistake, p13
  three rejected zones and five preliminary Product Views changed to
  section. The 78 matched sites shared with 14.5 scored 61 correct
  Types in both runs. Preserve complete input separately from quality.
  [14.7, owner requested review, verified] Retain the distinction
  between provisional Type after Verification and Classification on
  frozen boxes. The repeat improved from 51/79 to 64/79 on Type and
  59/69 to 67/69 on Role. TV Unit stayed at 13/13 and 12/12. Both
  Floor 06 runs accepted no_mistake for the same merged p8 image.
  [14.7, verified prompt comparison] Both Type vocabularies match.
  On frozen boxes pre-Classification, Haiku and local results scored
  59/47/63 of 80, 51/63/64 of 79 and 13/12/13 of 13. Local checks
  recovered 14 title blocks, three sections and one measured elevation.
  On benchmark-matched views the two Floor runs had six correct and
  seven incorrect Product View to section changes. See the owner
  benchmark benchmarks/detection/classification-14.7/prompts.md.
  [14.8 on staging, P1 partial, retest] Both Type decisions
  remain. Classification receives no provisional label. Use the existing
  Python check on the same post-Verification ID. Preserve positive cut
  evidence even on agreement and require affirmative evidence to recover
  a projection. No extra call. A prior caption-only replay improved 16
  Role outcomes on two PDFs but cannot protect all uncaptioned cuts.
  [Verified locally] Fresh paired Classification on frozen crops scored
  125 to 135 correct Types of 159 and 134 to 137 Roles of 139 across the
  two Floor 06 inputs. TV Unit stayed at 13/13 and 12/12. No change
  to any of 193 IDs, boxes or evidence links at Membership Input.
  On the saved Floor 06 outputs Python alone recovered five of seven
  false sections. The 14-run replay covers only these two documents.
  Local and GitHub gates passed on the staging release 2429fef3.
  [Verified, owner runs] TV Unit bda63860 and Floor 06 c977e1fb reached
  the first File Review server render in 41.63 s and 239.52 s. Both
  had complete OCR sources. Read 21/21 and 162/162 control dimensions.
  Floor 06 matched 65/66 depictions and 16/19 information blocks. The
  p8 cut is now separate. On 77 shared sites Type was 61 and 63 in
  14.7 vs 60 in 14.8. Role on 65 shared sites was 60 and 63 vs 64.
  [Keep] Python recovered both p13 top views on a frozen model answer
  vs the 14.7 check. On 81 matched sites Classification and Python
  corrected 14 Types and broke four, raising Type from 52 to 62.
  [Verified, partial] Two more owner runs on the same Floor 06 source,
  6f3de9ff and e1e8d57a, reached File Review in 238.04 and 251.71 s.
  All three 14.8 runs linked 162/162 controls and matched 81/85 sites.
  Run 3 gained both p13 headings but lost separate matches for 7/A_end
  and 11/lower_left. Both repeats had zero false sections on matched
  sites, with 12 and 11 of 12 cuts correct. Type on 75 common sites was
  60 and 62 in 14.7 vs 59, 57 and 62 in 14.8. No repeatable Type gain.
  Membership Input Role on 68 shared single-role sites including
  modifiers was 61 and 64 vs 67, 67 and 65. No new TV Unit run.
  See benchmarks/detection/classification-14.8/repeats.md.
  [P1 retest] Compare the prompts on the same verified crops for
  whole-floor vs local plans, horizontal views and paired end views.
  Separate model output from the Python check. Review p6 side as
  section, p7 end views as front and the duplicate p13 end after split.
  [Historical 14.9 retest target] TV Unit 63d799aa vs bda63860. Matching
  Discovery prompt and schema hashes, candidates and OCR. Discovery
  returned front_elevation both times but separated the floor shelf
  only in bda63860. Both parts had OCR evidence, so the current split
  guard excluded the pair. Classification returned render on both.
  Both Python versions detected X and Y on the first crop but only Y
  on the second. The horizontal dimension chain is in view 8. See
  output/pdf/tv-front-14-7-vs-14-8.pdf in the owner workspace.
  [Verified offline, approved for 14.9] The one-axis trial changed only
  bda63860 view 4 of 478 islands. Its own 1 600 dimension spans 97% of
  the height with both endpoints. Require four full edges, an interior
  divider reaching both sides and no strong perspective. Kept 34/34
  previously correct render labels including 6f3de9ff p5. No measured
  render among 47 references. A simulated dimension and flat prior
  exposed 5 false overrides with loose edges and 0 with strict edges.
  Retest on an independent dimensioned render and a new measured view.
  See the owner workspace under benchmarks/detection/
  classification-14.8/one-axis-trial/report.md.
  The 30 mm reading survived without a link. Verification rejected the
  extension twice for crossing 14 pixels into a neighbouring core.
  Evaluate the boundary and ownership before changing any guard.
  See benchmarks/detection/classification-14.8/staging-comparison.md.
  [Missed the goal, discarded] Two shared Discovery and Verification
  prompt changes, including the isolated detail clarification, failed
  to protect geometry. Keep the 14.7 prompts and modifier behavior.
  [P1 retest on 14.9] Protect whole views from detail without losing local
  features. In e1e8d57a the 71/71 modifier-free score omitted 9/left
  and both p13 top views. All three arrived as Supporting Evidence
  with detail present since Discovery. [Verified offline] Both models
  returned front_elevation for all three. Removing detail in memory
  restored three Product View roles but left both p13 Types wrong.
  The existing plan_title_and_aligned_width predicate recovered both
  top views when evaluated directly. The live branch requires an
  unmodified projection called section. See the owner overlay in
  output/pdf/detail-14-8-e1e8d57a.pdf.
  [Verified offline, P1 retest] The owner approved a local trial of
  whole-view evidence and broader projection checks. Use 14.8 Python
  on all five frozen Floor 06 answers to isolate the two rules.
  Type 321 to 334 of 402, single-role sites 353 to 361 of 367 with
  modifiers included. Twelve of fourteen false detail flags cleared.
  Two genuine flags survived, both on the same p3 edge section.
  Three runs lacked its flag at Classification input, and e1e8d57a
  still has diagram there. Two false flags remain on 192bfedf p4 and
  p7 with missing axes. Neither TV Unit result changed. Checked all
  478 inventory entries. A shared partial width caused a false edit
  on a negative control. Requiring matching largest measured widths
  passed 36 controls with the same real-data scores. See owner report
  benchmarks/detection/classification-14.8/detail-trial/report.md.
  [14.9 on isolated staging, P1 retest] Integrated the
  whole-view modifier check, projection Type checks with the overall
  width safeguard and the strict one-axis render rule. No change to
  the model contract. The actual Classification and Membership Input
  handoff reproduced the combined trial edits on 478/478 saved islands,
  including both true detail flags and 34 previously correct render
  labels. No ID, geometry or evidence changes. Compare fresh TV Unit
  and Floor 06 runs to 14.8, separating geometry from Type and Role.
  [Verified deployment] d47f3fcc on Pages QA and Railway qa. Staging
  Detection Gate 52530269697 and UI gate 52530269640 passed. Health
  recovered after a transition 502. Verified the guest login.
  [14.9 Floor 06, verified, partial] Staging 6b9a0e02 and 4a7b1025
  read 162/162 controls with 159 and 162 linked. Both matched 78/85
  vs 81/85 in all three 14.8 runs. On the 73 shared regions Type was
  63 and 61 vs 56, 55, 61. Role including modifiers was 64/66 in both
  vs 65, 65, 63. Replay reproduced all 179 final classifications.
  Same Haiku answers with 14.8 vs 14.9 checks gave 65 to 68 and
  64 to 65 correct Types. The first run cleared false detail on both
  p13 tops and p15 top. Both runs restored Product View on p9 left and
  both p13 tops. P7 top and p11 lower left still had false detail in
  the first run. Both fresh Discovery runs missed the p3 detail flag.
  [verified, live retest complete] TV Unit f709ab2e on 14.10 matched
  13/13 regions. The front was front_elevation and Product View before
  7.1. This satisfies the front outcome. The one-axis fallback itself
  did not fire. The front had already been classified correctly.
  [P1 pending, Classification and spatial links] The shelf section
  became photograph during Classification. Its 30 mm label already
  lacked a 6.3 link in bda63860 and f709ab2e. Both issues repeated on
  14.11 in 2d14c39e. In 14.12 run 2c4d54a9 the shelf was a section,
  yet the 30 mm reading still lacked an island link. All 13 Types
  matched, including the front. [verified] In 14.13 f9692fb4 the shelf
  remained a section. Its wider outer box restored 30 mm. Moving the
  right edge back removed that single link on the same input.
  Keep the spatial case open and monitor
  the shelf on repeat runs. Preserve the neighbouring view and
  positive photo controls. See the 14.10 benchmark and the earlier
  classification-14.9/staging-comparison.md in the owner workspace.
  [P1 proposed, Verification] Re-evaluate unused retry cores when
  independent gaps are later confirmed. The first p11 retry had a
  0.898 IoU lower-right elevation filtered as unrelated. The accepted
  correction covered only 18.6 percent of the site. In the second run
  p13 lost two side views with 0.905 and 0.939 overlap to that filter.
  Test merged A and incorrect section on B without accepting entire
  retries. Profile p3 inspection separately (2.60 to 8.53 s mean).
  [Proposed] Retest independent enlarged details with two
  measured axes and a labelled face.
  Compare actual Membership Input roles on single-role sites with
  and without modifiers. In the initial comparison six of seven
  detail occurrences affected Role, four with identical Types.
  Compare p4 paired elevations and p3 local detail
  separately from unambiguous Role metrics. Retest uncaptioned cuts
  on new documents, top_view vs plans on pp2/9/11/15 and false sections on
  pp13-15. [14.11, P1 retest] Floor 06 406ac91a lost six technical
  controls to floor_plan on pp11/15. Preserve valid architectural_plan
  on pp3/8. Retest p8 cut and p14 plan bounds. The pp7/12 detail
  flags cleared and three controls returned in this run.
  [P1 proposed, same Classification review] On repeat e07b4f59 the
  missing p8 and p14 matches returned. Nineteen of 28 additional
  fingerprint controls occurred on incorrect Types on pp3/8/9.
  Compare Discovery and 3.9 on identical crops. Include p4 plan and
  p7 bottom which missed twice. Keep geometry and Role separate.
  Two Verification attempts on 29 conflicts returned HTTP 400.
  Inspect the rejected request and provider error before changing limits.
  See benchmarks/detection/classification-14.7/check-scope.json,
  benchmarks/detection/Detection-14.8.md and
  benchmarks/detection/classification-14.8/results.json.
  Owner accepted the staging boundary on 14.9. No production release approved.
[Verified 14.5 staging, partial] Floor 06 1fe1613e vs 14.4 4956bceb
and TV Unit 712779d3 preserved all issued IDs, types, roles, Fixed 1536
crop windows and selected OCR positions. All 162 and 21 reference
dimensions present. TV has only a frozen 14.4 control for these inputs.
Rebuilding 14.4 on both new inventories kept identical OCR, island rows
and image selections. Floor encoded sizes differed from staging on 44 of
92 crops. See benchmarks/detection/membership-14.5-vs-14.4.json in the
owner workspace. Evaluate grouping after the Membership redesign.
Pass Product View, Supporting Evidence and Document Context through to
Membership. Preserve the original type, including unknown. Keep detail_parent as an optional reference
to the identified parent island and include its Python-issued ID when known.
On `3fdfdeb` the handoff collapses the roles to two classes, projects unknown
and heading to text notes and omits the resolved parent. Verify the actual
Membership request on redesign. A linked OCR reading can extend an island box.
The two-class handoff still applies on `2919ef9` in
`agents/island_inventory.py::registry_projection`. Keep the per-island
evidence and a document-wide view. Distinguish overall plans, an index,
recurring sheet layouts, stable stamp fields and changing item marks.
Distinguish multiple products from one orderable assembly with detailed
modules. Shared context may apply to several items without merging them.
Owner wants to compare identification in context, geometry, construction
and projections across the document. The proposed design uses one main
Membership decision when the input fits, Python validation and targeted
Verification only for material conflicts. Test a multi-item
plan and a single assembly. Align the prompt, JSON schema and consumers
before changing the handoff. Audit limits on notes and coverage when
batching. Preserve Python IDs. Compare Object Registry and Evidence
Package against item ownership, not just item counts. On Floor 06 `cbd6eec1` all seven accepted links
attached presentation images. The multilingual early return skipped the
technical follow-ups. Check that text language cannot bypass validation.

[Verified 14.3 input audit, 8ad241df] The owner requested the current
Membership input and a proposed downstream map. The 14.3 manifest ends
at 5.4. The approved block 6 plan below describes future behavior.
Of 92 islands, the primary call used 42 technical crops, eight
presentation crops excluded from technical grouping, one reference plan
and 12 page overviews. All 12 sections were projected to document_context.
Sheet 15 had source rows only, including two sections and a detail.
Local reconstruction matched prompt and schema hashes, 38,450 inventory
characters and crop geometry. JPEG totals differed by 83 bytes.
The six-fact cutoff omitted the printed 405 on sheet 5 from the local
view line despite its presence in the dimension inventory. The 16,000
character supplement ran out inside the sheet 3 stamp. Check per-island
coverage and local dimensions, including late sheets, before optimizing
the transport. See the private 92-row export under
benchmarks/detection/floor-06/8ad241df/membership-input-92.txt.

[Owner-approved scope, proposed execution order] Freeze the Floor 06
8ad241df inventory and post-reread evidence. Use TV Unit as a small
control, distinguishing local 14.3 replay from the live 14.1 run.
Prepare a complete local reference first. Separate upstream errors
from evidence lost at the boundary and later grouping mistakes.

- 6.1 Island Inventory, completed and accepted locally. Replaced
  image and source aliases and the two-class handoff with the original
  Python-issued ID, Type and Role. Checked every island in primary and
  Ownership requests. Floor 06 `8ad241df` (14.3) kept 92 unique IDs
  and 42 / 29 / 21 roles. TV Unit `81b35109` (14.1 input) kept 13
  and 3 / 7 / 3. Both boxes, modifiers and all 12 sections survived.
  No parent was inferred for the three details. Of the 92 and 13 islands,
  51 and 4 had individual images including the floor plan. Retained
  Registry views and the shared plan link kept the same IDs on synthetic
  replies. See `membership-inventory-6.1.json` in the respective local
  benchmark folders. No provider or grouping quality result, no deployment.
- 6.2 Island Images, completed and accepted locally. All 92
  Floor 06 and 13 TV Unit IDs have a complete BBox crop, including the
  12 Floor sections and all six sheet 15 islands. Both boxes, orientations
  and three roles were preserved. Replay with synthetic replies matched
  the 6.1 primary image selections (51 and 4) and the prepared JPEG bytes.
  The full sets are ready for the separate 6.4 and 6.7 experiments.
  - [Owner approved, P1 retest on staging 14.6] Reconcile complete image delivery
    with the current solver. 14.5 delivered 48/92 and 4/13 individual
    crops. The 6.4 experiment changed overviews only. Keep 6.4 selective. Use
    the full inventory for image delivery, with separate Product View
    eligibility and supporting links. Compare on the same inventory,
    OCR and overviews, including p8. Estimated extra visual patches
    29,553 and 2,301. Local 14.6 wire replay on these inventories
    carried 92 and 13 crops, 12 and 1 overviews. Source and overview
    windows, schema and text matched. Verify primary_crop_labels
    independently of the restricted grouping audit. Owner workspace
    evidence in benchmarks/detection/membership-14.5-image-audit.md.
  - Keep the original OCR raster until cropping. On Floor 06 a review-only
    raster gave 109/162 anchored digit matches with adaptive sizing. The
    original gave 162/162. No second render or new OCR request in the app.
  - Compare fixed 768, adaptive 768 to 1536 and fixed 1536. Median of six
    local crop runs including decode and JPEG, excluding render and network.
    Floor 06, 2.130 / 2.814 / 2.279 s, 155 / 162 / 162 of 162 local
    RapidOCR digit matches and 85.5 / 99.6 / 99.6 percent dark stroke hits.
    TV Unit, 0.111 / 0.113 / 0.094 s, 20/21 in all modes including
    the original raster. The missed value was 4000 in a text line.
  - Owner selected Fixed 1536. Adaptive saved
    15 percent of Floor JPEG bytes (9.71 vs 11.41 MB) with more resizing
    time. Faster bilinear adaptive resizing lost a control. Area filtering
    also lost one. Keep Lanczos. Retest the volume trade-off at 6.7.
    No live Membership accuracy or latency claim. See
    `island-images-6.2/index.html`, `summary.json` and `controls.json` under
    the existing `floor-06/8ad241df` and `tv-unit/81b35109` benchmark runs.
- 6.3 Island OCR & Dimensions, P1, completed locally with the approved
  Python-only SF map. See 6.7 for the subsequent admission decision and
  real model tests. Removed the per-view, character and annotation caps. Retained exact
  text, position, repeated measurements and ambiguous scopes. Separated
  dimension candidates, labels and marks, material and technical references
  and other text. Reused saved recognition.
  - Compared selected 5.4 records to both serialized Membership and Ownership
    inputs. Floor 06 retained 9,775/9,775 source references, including 41/41
    accepted reread observations and 570 rows on sheet 15. Control dimensions
    present as explicit local literals rose from 29/162 to 162/162, including
    405 on sheet 5. TV Unit kept 179/179 references and 21/21 controls.
    Its 443-character stamp entry was previously clipped to 160 characters.
  - Floor 06 retained 32 ordered chain hints. No real leader hints were
    issued on these files. Unique and ambiguous leader cases were tested
    synthetically. Late annotations and long text passed the 14.3 profile.
    Median of five warm local OCR formatting and association runs was
    0.465 s on Floor 06 and 0.007 s on TV Unit. Image and network time
    excluded. All 105 Fixed 1536 crops and the three Roles were preserved.
  - See `membership-ocr-6.3.json` and `membership-ocr-6.3.csv` under the
    existing benchmark runs. The complete Floor 06 request exceeded the
    former threshold. The 6.7 replay below supersedes that admission result.
- 6.4 Page Context, P1, owner accepted selective overviews for 14.4.
  [Verified live experiment] Compared the
  same no-SF request and Fixed 1536 crops with the existing selection
  (12 overviews), all 15 and no overviews. Inventory coordinates were
  mapped to the corresponding page frames. No crop or plan was removed.
  - Floor 06, tokens / median seconds / exact groups per trial out of 11.
    Existing selection 195,790 / 13.61 / 6,1,4. All pages 198,720 / 9.63 /
    1,1,7. No overviews 184,884 / 8.35 / 0,1,1. One valid end_turn omitted
    38 of 42 technical views. Short incomplete replies cannot prove a speedup.
  - TV Unit, all and selected are identical. No overview used 10,022
    tokens and 6.19 seconds vs 10,959 and 7.03. All six graphs correct.
  - [Owner-approved] Keep current selection. Sample size and variability
    prevent a general accuracy claim. Retest shared plans, multiple products,
    separators and leaders after stabilizing the primary inventory coverage.
  - [P1 active, owner scope clarified] Judge block 6 on the handoff of
    the supplied island inventory, crops, text, dimensions and page
    context. Grade grouping after the Membership redesign. The owner
    runs uploads. TV Unit ran on 14.5 and has no live 14.3 or 14.4 timing control.
    Keep its local 14.3 evidence distinct from live 14.1.
  - [Cancelled, owner direction] Do not use an extra page overview
    to compensate for excluded technical crops. P8 retained 620 readings,
    five reference dimensions and N31. Address the original grouping
    and classification error and the 6.2 selection rule independently.
  - [Verified staging 14.4, d24488c, Floor 06 4956bceb vs 8ad241df]
    90 of 90 issued IDs and all three roles preserved. 90 Fixed 1536
    crops match source BBoxes. 38 eligible views and nine reference
    plans sent with 13 eligible overviews. All 9,775 readings explicitly
    represented vs 964. All 162 control dimensions vs 29. One owner run
    per version. Local reconstruction matched all text positions and
    crop windows, not all encoded byte lengths. Owner evidence in
    floor-06/4956bceb/membership-input-6.1-6.4.json.
  - [P2 proposed] Measure 6.1 to 6.4 separately from OCR rereading.
    Crop generation rose from 1.81 to 6.04 s with the larger inventory
    and original OCR rasters. Primary input rose from 53,271 to 192,039
    tokens. Retest optimizations without dropping text or control values.
  - [P1 open in Membership, before measuring final grouping] Compare technical splits, merges,
    attachments, Registry and end-to-end times separately. Both runs
    logged RegistryReplayError. A local controlled reconstruction with
    saved 14.4 inventory, simulated request markers and partial responses
    reproduced rejection of an updated partition when eight Discovery
    and two Verification replies remained in the replay queue despite
    the cached inventory. Excluding only those markers let it return.
    Check replay scope without relaxing checks on actual Membership calls.
    No runtime changes. Do not attribute this to the 6.4 page selection.
    [verified] The two Floor 06 runs and TV Unit on 14.13 all retain
    render_review_pending and record RegistryReplayError at render_review.
    All three timing receipts include the render recompile. Check unused
    replies and technical partition preservation separately. The exception
    subtype alone does not establish which guard fired. Do not count these
    as completed attachments or assume the model skipped its comparison.
- 6.5 Document Context, P1, included in 14.5 for staging validation.
  - [Verified staging] All 15 Floor 06 pages indexed. Native sheet
    marks matched the local stamp on all 13 item sheets. TV retained
    its single page without inventing a native label. Both documents
    had unknown origin. No inference call. Retest the p1 false stamp
    under 3.9, and the p8 image selection under 6.4.
  Python prepares the document structure without assigning
  products. Semantic interpretation and Assembly Set remain future
  Membership decisions. No separate model call.
  - [Owner direction] No new inference. Cover the whole document, including
    cover, index, shared plans, legends and any page without Product View.
    Separate document scope from an island's Role. Preserve original IDs,
    every page and ambiguous relationships. Reuse 6.2 plan crops and
    6.4 overviews. Test a missing cover/index preview before changing
    the approved image policy. Keep structural evidence for Understanding.
  - [Verified offline, initial study] Floor 06 4956bceb had 15 native PageLabels. All
    13 item-sheet suffixes matched distinct OCR literals in their own
    title blocks. The cover's three islands had no cover type. Sheet 2
    had an architectural_plan crop. The 14 reference stamps scored
    0.875 or higher on median cross-page stroke-profile similarity.
    Two additional crops scored 0.135 and 0.547. One file cannot set a
    threshold. TV Unit has no PageLabels. Keep the full evidence on both.
    Local benchmark membership-document-context-6.5.json uses those PDF
    sources and the saved TV Unit 81b35109 inventory. Treat sheet labels
    as untrusted references.
  - [Implemented locally] Keep all sheets, reference the original IDs,
    report Type and Role counts, match PageLabels to same-sheet stamp
    literals, and compare title_block and legend profiles by Type.
    Add the compact map only to the primary comparison. Preserve 6.4
    image selection and scoped Ownership. No block 6.6 filtering.
  - [Verified offline, candidate] membership-document-context-6.5-replay.json
    records all 90 islands and 9,775 readings on 15 Floor 06 sheets and
    all 13 islands and 179 readings on TV Unit. The previous primary
    text on Floor 06 matched exactly before appending the map. Median
    time across five warm builds was 138 ms and 3.4 ms respectively.
    Image counts remained 60 and 5. Simulated replies only. The 39-block
    Detection Gate and the unit suite passed. Fresh grouping, staging
    persistence and end-to-end timing remain untested.
  - [Owner, 14.5] Check C2PA declarations independent of
    provider. Only a trusted active creation claim with the explicit
    trained media source type qualifies as generated_by_model. Separate
    model_assisted edits, unknown origin and per-image credentials.
    No visual attribution, vendor whitelist or remote manifest lookup.
    [Verified offline] Locally signed test PDF and JPEG with a temporary
    trust root, untrusted and modified credentials, repeated embedding in
    an unsigned PDF and misleading Creator fields. Real inputs had no
    embedded document credentials. Retest with an authentic provider
    export. Keep the offline signer list current on SDK updates.
  - [Pending] Compare the prepared index with source evidence on a
    multi-page assembly. In the future Membership review, test whether
    shared text incorrectly joins items. Floor 06 sheets 2 and 15 each
    have a smaller overlapping title_block in addition to the main strip.
    Counting 16 candidates as 16 independent sheets would be incorrect.
- 6.6 Context Deduplication, P1, experiment completed. Owner declined
  activation. Keep the full 6.5 input. DINOv2 integration and caching
  are deferred. Do not load or prefetch DINOv2 in the application.
  - [Owner scope] Compare title_block and legend only. Use visual
    similarity for nomination only. Keep every island ID, placement,
    local mark, change, original image and ambiguous reading. No other
    Type is eligible. The selective 6.4 request already omits dedicated
    stamp and legend images. No image removal is available there.
  - [Verified] The original 6.3 baseline had 6,180 exclusively scoped
    stamp readings. On the current 6.5 primary, run 4956bceb has 5,287.
    Its 14 full stamps scored above the two fragments by both the PDF
    profile and DINOv2. In run 8ad241df the same held for the five
    additional boxes with PDF profiles. DINOv2 could score all six.
    OCR layout alone had gaps on the partial boxes. No threshold fitted.
    Both runs are the same PDF. No new embedding dependency recommended.
  - [Verified in the offline experiment] Separate words with private
    positions can separate adjacent text in the model input. Prefer
    complete plain-text bands with identical values and compatible
    relative OCR boxes. Keep mixed, changing, numerical, technical
    and ambiguous lines local. Position maps contain only integer
    offsets. The three approved Anthropic counts included the prompt,
    text, labels and schema without images. The original 106,298
    tokens fell to 102,849 at 2% and 101,559 at 3% on 4956bceb.
    At 3%, the map avoided 956 duplicate placements in 13 stamps,
    adding about 30 ms locally. Both runs restored all 9,775 references
    and their original text and order, including all 32 dimension
    chains. No additional predictions were compressed. TV Unit
    81b35109 retained identical text and all 179 readings.
  - [Decision] Retain the complete input. No fresh model answers
    or timing comparison. Private reconstruction does not prove the
    model can use separated context. If 6.7 shows a capacity issue,
    retest whole lines with a real repeated legend and another project
    before adoption. Five synthetic controls passed, including changed
    fields, mixed scopes and repeated unambiguous and ambiguous values.
    See membership-context-dedup-6.6.json, membership_context_dedup.py
    and test_membership_context_dedup.py in the local Detection benchmark.
    Prior exact spans and table arrays remain experimental under 6.7.
- 6.7 Input Volume & Request Planning, P1, approved for 14.5 staging. Measure images and actual input
  volume. Include prompt, schema, output reserve and eventually block 7
  pair data. Aim for one document-wide Membership decision. Preserve
  comparisons between islands on different sheets. Route overflow without
  silently removing islands, page context or cross-batch comparisons.
  - [Verified staging, 14.5] Floor and TV used local routing in 1.60
    and 0.84 ms, both with 6,144 tokens reserved. No count calls.
    Floor 14.4 spent 0.737 s counting. Final assembly including planning
    took 1.010 to 0.359 s. Retest near the threshold separately.
  - [Owner approved, P2 staging retest 14.6] Compare local_input_estimate with actual input.
    An offline proxy of visual patches plus 0.45 times the non-image
    UTF-8 bytes overestimated seven saved inputs by 1.4 to 8.5 percent.
    Only two source PDFs. Retest on unrelated languages and dense
    numeric inputs. Keep the conservative count trigger separate
    until validated. No change to routing approved.
  - [Verified offline, local 6.5 without 6.6] Compared the final primary
    SDK input on TV Unit (81b35109), Floor 06 (4956bceb), and 17, 22
    and dense 22-sheet simulations. Preserve the selected OCR at the
    post-5.4 boundary when remapping sheets. Recompiling earlier changed
    one reading and invalidated the initial fixture. All five frozen
    fixtures preserve the expected island inventory and each selected
    reading by text, source, kind and box. Both 22-sheet fixtures fit
    image and body limits (93 images, 18.42 MB vs 181 images, 43.89 MB).
    See membership-request-planning-6.7.json in the Detection benchmarks.
  - [Verified, 5/5 Anthropic count_tokens calls, one per full input]
    TV Unit, Floor 06, 17, 22 and dense 22 measured 11,271 / 194,090 /
    231,836 / 295,104 / 467,899 input tokens respectively. All fit one
    primary request. The densest retains 519,813 tokens after reserving
    12,288 for the answer. Count calls took 1.57 / 23.41 / 18.86 / 30.76 /
    69.11 s locally. No answers generated or staging latency measured.
    An exploratory proxy (UTF-8 bytes excluding image data, plus visual
    patches and response reserve) overestimated all five, peaking at
    731,529. Retest the approved 80% count trigger on unrelated files
    near capacity. It is a routing threshold, not a context limit.
  - [Verified offline, 14.5] The five primary inputs matched the provider
    count fixtures by hash, with no count calls on replay. The local
    decision took 0.27 to 1.77 ms on this workstation, excluding input
    assembly and generation. The dense case reserved 14,784 tokens
    instead of 12,288. The SDK stream flag contributes another 14 bytes.
    Count actual images and bytes after final prompt selection. Use
    provider counts at the threshold or on uncertainty. Keep count
    failures unknown. Never drop evidence on a local estimate. Both
    technical and combined controls delivered the same input they
    counted. Retry a truncated answer once with verified extra room
    when the provider count is available. No grouping claim.
  [Verified 6.3 baseline] Anthropic count_tokens measured 242,653 tokens for the
  primary Floor 06 packet with 63 images, including 154,079 tokens for text,
  system and schema. The unchanged 160,000 guard rejected the identical
  request on replay before generation. TV Unit measured 11,711 tokens.
  [Owner, P1 pending] Optimize for large documents of varying density.
  The 82,653-token overage is specific to this example. Compare one,
  15, 17 and 22 pages, dense sheets and scans, including a positive link
  between distant sheets. Compare grouping, omissions, source coverage,
  runtime and actual request size. Keep one global comparison when possible.
  - [Owner-approved, completed locally] Retired the 160k and 100-image
    rules for Membership. V6.41 added them for the 200k context after a
    271,060-token Discovery request on the 22-page Morbergs file (49ca6115,
    19cc63a1). For direct [Haiku 5.5](https://platform.claude.com/docs/en/models/haiku-5-5/overview)
    check the 1M context with output reserve when counted, up to 600 images
    and [128 MB per request](https://platform.claude.com/docs/en/build-with-claude/vision).
    No change to Discovery batching or selection of crops and overviews.
    TV Unit and Floor 06 each reached one primary call with byte-identical
    inputs in offline replay. Both Ownership inputs were unchanged.
    Synthetic 17 and 22-sheet controls retained 102 and 132 images, including
    all overviews. Their token counts were simulated. No live grouping result.
  - [Experiment, retest before adoption] Six new text-only count_tokens
    calls on previously approved inputs. Floor 06 baseline 154,079 tokens.
    Keeping every cell and span in arrays saved 9,302. Shorter OCR source
    references saved 11,510. Exact stamp sequences as reusable templates
    saved 10,870. Back-references to earlier sequences saved 26,625.
    Tables plus shorter source references and templates saved 35,674.
    Do not add these overlapping savings. The original OCR text and keys
    round-tripped exactly. No change to island IDs or the active text format.
    See `membership-volume-6.7.json` in both local benchmark folders.
    The following live trial supersedes the original savings estimates.
  - [Verified, do not enable] No-SF control compared with lossless table
    arrays, exact stamp templates and both. Three real primary replies per
    distinct packet. Floor 06, input tokens / median seconds / complete
    groups out of 11 per trial. Arrays 186,490 / 10.60 / 0,1,4. Templates
    183,145 / 11.60 / 6,1,3 with two technical omissions and one duplicate.
    Both 173,841 / 10.18 / 2,0,3. TV Unit has one stamp. Arrays saved 68
    tokens, 5.93 seconds and all three graphs correct. No cross-item
    technical merges measured. Exact text recovery alone did not preserve
    reliable grouping. All 9,954 sources, 183 controls and 32 chains retained.
    Together with 6.4 this used 21 new responses and six text counts. The
    previous no-SF responses were reused. See membership-optimization-6.4.json
    in both local benchmark folders. No paid follow-up or deployment.
  - [Owner-approved, integrated locally] Keep SF identifiers
    exclusively in Python. Primary Membership receives scoped OCR values
    and cites island IDs only. Preserve local source traceability. Use
    the measured no-SF request (195,790 Floor 06, 10,959 TV Unit) as
    the reference for further token experiments. Local primary requests
    matched the six live inputs byte-for-byte. Replaying all six responses
    reproduced the original components. No deployment.
    [Verified isolated experiment] Three live Haiku responses
    per file and arm (12 total), identical images, inventory and queues.
    The candidate changed both the presentation of OCR and the proof field.
    All 9,775 + 179 source readings and 162 + 21 control dimensions retained.
    Python replay included the first proof graph only. No downstream model
    calls, product default change or deployment. See membership_no_sf.py and
    both membership-no-sf.json files under the local Detection benchmarks.
    - TV Unit, 11,711 to 10,959 input tokens, median 7.27 to 7.03 seconds.
      All six proposals grouped the three views. The graph kept 1/3 vs 3/3.
      In two controls the evidence cited only SF references. cited_pairs
      could not identify view endpoints in a three-view group.
    - Floor 06, 242,653 to 195,790 tokens, median 9.77 to 13.61 seconds.
      Median first text 7.16 seconds in both. Project the historical
      one-item-per-sheet reference onto 42 Product Views. P12 is a singleton
      and P15 has no eligible view. Of 11 multiview items per attempt,
      Python kept 6/0/1 vs 6/1/4 complete groups. No cross-item joins.
      Grouping varies substantially. No general accuracy or speed claim.
    - [Pending] Isolate view-only output from input compression. Check
      coverage of technical IDs and prevent Supporting Evidence from being
      reported as standalone. All six floor replies listed six renders and
      two photographs that way. One control also duplicated a technical ID.
      Retest actual printed mark pairs and distant links. No positive
      grounded caption pair in these fixtures. An uncorroborated P09 claim
      was rejected. Synthetic checks passed one positive and 13 negatives
      after requiring unique caption ownership. Keep the direct-proof rule.
  - [Pending] Measure actual 17/22-sheet files, account-specific limits,
    latency and output headroom. Keep 6.4 overviews and exclude 6.6
    from the baseline. Investigate duplicated context in Ownership without removing
    information necessary for attribution. Plan responses to true overflow
    without losing cross-sheet links.

[Acceptance plan] Measure preparation time and evidence coverage for
each step. Compare one optimization at a time against the full input.
Verify grouping, splits, false merges, shared sources and latency when
the Membership consumer is available. Before releasing behavior changes
update the manifest and feature catalog and run Detection Gate.

**P2, pending, Membership measurement accuracy.** On 8ad241df the
primary stream carried 63 images. The review summary counted 62 by
omitting the reference plan. The ownership request was logged as
Discovery despite its ownership receipt. Reconcile stage and image
counts against the actual requests before comparing call budgets.
The 14.4 Floor 06 receipt (4956bceb) and review both show 60 images
(47 crops and 13 overviews). The local 6.7 control still labels Ownership
as Discovery. Verify and correct stage attribution before comparing costs.

**P2, pending, Membership coordinate selection.** Compare selective
transmission of OCR and BBox
coordinates to the model. Retain every source coordinate in Python.
Test both complete and flawed inventories.

**P1, completed by owner. Block 7. Dimensional Fingerprint & Similarity.**
[30 December 2026] The owner accepted 7.10 B and closed block 7. See the
[done log](DONE_LOG.md) and [14.13 integration evidence](DETECTION_BENCHMARK.md).
P1 completed release. Detection 14.13 at 809014ae passed the candidate
and staging gates. Verified the QA shell, route and Core on that SHA.
See [release record](RELEASE_HISTORY.md). Private receipts in
`benchmarks/detection/candidate-pair-queue-7.10/release/`.
P1 verified Floor 06 on QA. Both 85b9b603 and a24b279f recovered the
sheet 7 candidate. Only 14.13 recovered it on the second frozen input.
All 162 controls retained document frequency. See the [paired audit](DETECTION_BENCHMARK.md).
P2 agent follow-up for island verification and classification. Recheck
sheet 11 boundaries (10 and 62 cm) and sheet 9 plan scope. The first
input lost four main fingerprint controls on both revisions. Retest
on independent drawings before changing upstream rules.
P1 completed TV Unit QA. f9692fb4 retained 21/21 dimensions, three
technical pairs and three render pairs. The owner accepted the
[14.13 baseline](DETECTION_V14_13_STAGING_CHECKPOINT_2026_12_30.md).
P1 pending fresh Apartment item 07 plan to elevations A and B. Keep
the two zero-score candidates and grade grouping separately.

[7.2 Dimension Normalization, P1 completed, verified on QA and replay]
On QA cd80afad, Floor 06 2ee2465f stopped with KeyError for
sheet-14-view-5 at dimension_normalization.py line 185. A view can
have a local scale but no selected lengths. The document unit vote
must use the same eligible groups for scales and pages, preserve the
view, keep all OCR and return an empty fingerprint for that view.
[Owner decision, 30 December] Include this fix in the next deployment.
Use one unit for the whole document even with 97/3 or 80/20 splits.
No independent sheet or view defaults. A literal labelled measurement
keeps its physical meaning and original source.
[verified] Defect in both 14.10 and 14.11. Deployed to isolated
staging in 14.12 at 236d7888. Passed all 44 block checks and 1,083
offline tests in the combined release. The 335
previous stress cases are unchanged. All 8,834 known links matched
on eight inputs.
Both fresh 14.12 runs reached File Review with the expected units.
The fresh Floor 06 view had dimensions. Clearing only its selected
lengths in the unit vote while retaining the printed 1:25 scale caused
the original KeyError on 14.11 and preserved cm on 14.12. The original
failed run's exact island boundary remains unknown.

[Owner decision] 7.3 Dimensional Fingerprint includes the former 7.4
Dimension Weight & Rarity. Retain numbering. The owner closed 7.5
Geometric Similarity unchanged and selected the final 7.6 Projection
Compatibility comparison for the next deployment. Completed the review
of how 6.1, 6.3 and 7.1 supply evidence. Keep pair selection unchanged.
Owner requested a proposal and sequential review of 7.1 through 7.10
(Candidate Pair Queue), starting with 7.1 Dimension Selection. These are
functional labels only. The owner closed 7.1 through 7.3 on staging after the two fresh runs.
The baseline is the accepted 14.10 release at 165cf7d7. The owner authorized integration and isolated staging of the four simplifications, merged 7.3 and 7.4, and cleanup of the processed Detection blocks only.
[verified] Integrated for Detection 14.11. Five offline inputs reproduced 29,727 OCR rows, 3,077 occurrences and 5,385 source links. All 848 comparisons matched calibration. Both release gates passed on the candidate and staging at cd80afad. The QA shell and Core served that SHA. [verified, 30 December] Fresh runs 406ac91a and 2d14c39e reached File Review. Both versions reproduced 1,525 source links on these inputs. Document weighting preserved 183/183 controls. See the live [benchmark](DETECTION_BENCHMARK.md). [verified] Repeat e07b4f59 on the same QA SHA matched 83/85, read and linked 162/162, confirmed all 162 in document rarity and preserved 1,924/1,924 source links across both versions. Keep the five simplifications on measured inputs. The owner treats the combined 7.3 and 7.4 as closed. The later failure in 7.2 is tracked separately. End-to-end acceleration and pair quality remain open. See the 30 December repeat benchmark.
See the current [handoff](detection_14_dimensions.md) and benchmark.
Earlier experiment status lines below describe their original scope.
[Owner decision, Detection evaluation] Assess the current subblock and
protect accepted behaviour upstream. Track later effects separately as
diagnostics. Queue volume, membership and scores under legacy logic do
not determine acceptance of 7.1. Assess pair quality in 7.8–7.10.
The owner workspace contains
DETECTION_14_9_BLOCK_7_HANDOFF_2026_12_29.md and the local frozen input
index in benchmarks/detection/checkpoint-14.9/frozen-index.json. Treat
6b9a0e02 and 4a7b1025 as separate fixed inputs. TV Unit bda63860 is a
14.8 control. No new runtime or deployment is part of the checkpoint.
Owner confirmed one reusable Dimensional Fingerprint per island before
Membership, spatial compatibility across projections and separation of
evidence from the right to start a product. Preserve precision, independent
matching positions, short-view coverage and chains. The 7.8 and 7.9
decision below covers local coverage, distance and shared references.
In the offline 6.7 probe, both sheets 1 and 22 reached the same request.
Matching dimensions (2415, 897, 607) alone yielded no cross-sheet pair.
A shared unique item mark yielded one. The current size search restricts
distance to one or two sheets and caps nominations at six. This measures
candidate nomination only, not the model's grouping decision.
Use the existing RegistryReplayError follow-up before assessing final
grouping. It does not block measuring nomination on frozen inputs.

[Verified offline, 14.9, 7.1 baseline] The pre-Membership path reproduced
all 33 and 30 X pairs and scores on the two Floor 06 inputs. Of 162
position controls, 159 and 162 had island links. All 117 and 97 with a
Product View link reached that view's fingerprint. Another 5 and 2 had
only section links but entered neighboring Product Views through the
dimension halo. On page 3, SF00452 and SF01829 record one printed 365 in
section B-B (view 9). It contributed 62.5 of 67.5 points comparing view
10 to page 4 view 4 in both runs. This tests attribution, not whether
the items belong together. On page 9 of 6b9a0e02, revision row numbers
1 through 10 became 10 through 100 mm in an overlapping Product View.
TV Unit 14.8 has two approximate 350 readings in Product Views skipped by
printed_reading. Keep approximation distinct from a missing observation.

[7.1, owner direction, accepted offline] Use 6.3 as the source of spatial
links. Remove independent reassignment and automatic capture of a
neighbor's dimensions. Include section as technical evidence for
comparison without allowing it to start an item. Retain original Type
and Role. Approximate dimensions count at full weight. Preserve the
qualifier and use the same numeric value and frequency as an exact
reading in 7.2–7.4. Review overlapping boxes and non-dimensional numbers.
[7.1, verified offline, first experiment complete, keep as candidate]
Block a single numeric halo assignment if 6.3 links the reading to one
different island. No other gate, geometry, Type, Role or score change.
Baseline Q and X, archived scores and post-Membership inventories matched.
The two Floor 06 replays prevented 28 and 18 foreign source references
(14 and 9 printed section positions). The primary occurrence totals went
876 to 863 and 688 to 680. Two adjacent 140 labels were already merged
in the first run. Two separate 70 labels on page 11 in the second run
stopped collapsing when the expanded box shrank. Test position matching
in source coordinates independently of envelope size in 7.1.
No loss among previously matched Product View controls (117, 97, 12).
Technical Q lists stayed at 61, 47 and 3. X went 33 to 30, 30 to 28,
0 to 0 with no new pairs. Two surviving scores rose by 17.5 in each
floor run because the existing rarity band changed. In the separate
fixed-response check, page 3 views 10 and 12 stayed in Q but their
score fell from 100 to 16. Views 10 and 11 kept 94.5 and 100.
TV Unit kept both approximate 350 omissions. Its render lost stamp
numbers 117 and 21 only in the fixed-response check. Eight repetitions
per branch and input matched. The fixtures lack a real unassigned
exterior halo match. That path is covered synthetically only.
See owner workspace benchmarks/detection/dimension-selection-7.1/
(index.html, results.json, run.py). Group correctness remains unknown.

[7.1, P1, completed and accepted offline]
Tested 16 combinations of the four changes, eight repeats on each input
per variant. Compared with first experiment B. See the owner workspace
benchmarks/detection/dimension-selection-7.1/experiment-7.1.html and
aligned.json. The initial adaptive version split shifted copies even
though the coverage checks passed. Retain those results for comparison.
The final variant pairs same-value observations across sources before
assigning alternative values to one position. It recovered all six and
five inspected shifts, including the 26 next to a 2. These examples were
used in development. The final result is a candidate, not a new release.

[7.1, sections, keep for comparison] Added 13/15/3 section fingerprints,
preserving Supporting Evidence and the original item start restrictions.
All 14/9 target labels are independent on their source sections, including
both 140s. Both 70s survived in the eligible view and 365 kept both IDs.
Inputs with represented controls rose from 117/97/12 to 149/151/13
of 162/162/21. Existing Product View coverage was preserved. TV still
misses two approximate 350s and has two empty sections. Original B to
final occurrences: 863/680/12 to 1097/1054/13. Technical Q: 61/47/3
to 102/93/15. X: 30/28/0 to 47/48/0. No model grouping was tested.

[7.1, typing, keep as candidate] 3.9 check of text-dominant islands used
stamp fields, layout, corroborated stamp overlap and projection evidence.
Only Floor 06 run 1 page 9 view 5 changed from front_elevation to
title_block. 3.6 returned Document Context. The ID stayed fixed, 13
numeric entries and 3 Q pairs left the technical set. Retest standalone
stamps and genuine text-heavy drawings independently. No fresh 3.8 run.

[7.1, adaptive placement, retest] Under a 2% window alone with section
and stamp changes, 13/21 disjoint native pairs were merged (28/29 at
2.5%). None with adaptive placement. Slot membership survived changed
bounds and rotated coordinates. With adaptive placement the 2% vs 2.5%
choice had no observed effect. The earlier percentage probe remains in
position-probe.json. Owner requires adaptive support for dots, circles,
ticks, arrows and missing marks. Real bound intervals here were ticks
and one extension case. Other styles have synthetic coverage only.
Test on independent raster and mixed-scale drawings. Use cached or
selective geometry if needed: full native extraction cost 6.91 s on
Floor 06. With vectors off for placement only, Q and X were identical,
with one extra occurrence per floor run.

[7.1, P1, next Detection deployment candidate, runtime integration pending]
Owner confirmed that approximate lengths must be retained with the
same numerical value and weight. Keep the original qualifier and source.
The durable owner workspace is benchmarks/detection/dimension-selection-7.1/.
Carry forward the 6.3 exclusive-link guard (run.py), confirmed stamp
correction and Role (3.9/3.6, retain IDs in 3.8), independent section
fingerprints without item creation, 2% search window, adaptive geometry,
same-value OCR alignment before conflicting interpretations, and the
approximation rule. Reproduce with study71.py, geometry71.py, refine71.py,
align71.py and approx71.py. The approved 14.9 runtime is unchanged.
Integrate into the owning code and validate contracts, affected revisions
and Detection Gate before proposing staging. No deployment approved.

[7.1, verified offline] approx71.py / approximate.json reproduced all
three aligned baselines then tested the candidate eight times per input.
The two TV Unit readings of ≈350 each count once. SF00038 enters view 8,
SF00044 enters view 3 and retains both original links (3, 9). Compared
with the corresponding exact 350 inputs, values, source assignments
and scores match. Product View controls 12 to 14 of 14; total represented
controls 13 to 15 of 21. Neither floor input changed. This does not test
fresh recognition or accept the final object ownership of overlapping views.

[7.1, P1, focused experiment completed and accepted offline]
The pre-Membership call supplies envelopes only. Pass the existing
core_bbox to the same resolver for competing Product Views. Respect 6.3
links, keep one owner only for a unique result, leave equal distances
unresolved. On sheet 8 of Floor 06 run 2, SF00766–68 (25, 45, 70 cm)
now enter 8.4 once each. In run 1 these stay in 8.3. Geometry alone also
admits SF06262, the 01 in VEN-01, already present in run 1. Use the
overlapping source line to exclude mark fragments, captions and scales
from length selection. Preserve the original readings, levels and links.
The vector level symbol distinguishes datum values from decimal lengths.
Do not gate small dimensions, approximate values or single OCR sources.

The four variants in finish71.py / finish71.json reproduced the previous
approximate.json baseline and were each repeated eight times on each
frozen input. Baseline occurrences 1097/1054/15. Core alone 1097/1058/15.
Filter alone 1047/1008/15. Both 1047/1011/15. After core resolution both
floor inputs lost 36 non-length occurrences each (including eight level
readings), plus 14/11 all-zero occurrences. Product View controls stayed
117/117, 97/97, 14/14. Overall representation stayed 149/162, 151/162,
15/21, without control merges or splits. Both TV Unit ≈350s survived.
See verify_finish71.py, level71.py and experiment-7.1.html in the same
owner workspace. Keep core attribution and contextual selection for
integration. Retest ambiguous notes and shifted level labels on other
projects. Runtime integration and Detection Gate remain open.

[7.1, P2, retest before enabling the optional symbol filter] The two
floor inputs repeat the same false OCR digits at an outlet (SF03790)
and a drawn component (SF08753). symbols71.py / symbols71.json tested
excluding readings on repeated vector shapes without local text, raster,
a dimension span or independent corroboration. Only those two locations
per floor input were flagged. The real SF07341 2 survived. Eight replays
gave 1045/1009/15 with unchanged controls. Both failures are from one
drawing used to develop the check. Retest on independent PDFs including
outlined text, symbols near real labels and raster content. Reuse geometry
and measure cost before enabling. Avoid a separate full PDF pass at runtime.
[verified, 7.4 experiment 1] Both negative controls recur at the exact
same page, box and literal in a1d50e5b. They contribute one of 226
positions for 20 mm and one of two for 190 mm. Recheck rare false
coincidences when widening cross-sheet search. No 190 mm match in the
frozen two-sheet-distance diagnostic pool.

[7.2, P1, first experiment completed offline, exact normalization retained]
The current builder converts with Decimal, using an explicit local unit
before the document profile. Scale statistics operate upstream. Both
Floor 06 inputs infer cm and TV Unit declares mm. One same-box probe
using 350 mm, 35 cm, 35.0 cm and 0.35 m produced three occurrences
because formatted value_mm strings disagree. Unknown units without a
local marker are excluded as unresolved_unit.
The first offline candidate uses one exact decimal spelling in mm before
grouping and retains the original, qualifier, unit basis and location per
reading. Unresolved units remain traceable outside physical comparison.
Reproduced the 7.1 finish71.json OF signatures, keeping geometry, source
links and document unit profiles fixed. Eight repeats per variant and
input. Unmodified inputs retained all 3627 source assignments and
1047/1011/15 occurrences. Controls unchanged at 149/162, 151/162, 15/21
and 117/117, 97/97, 14/14 with Product View links. Both approximate 350s
retained. Only SF08412 changed spelling in both floor runs (131.30 to
131.3). All 12 synthetic cases passed. Artificial equivalent spellings
on unchanged boxes produced 1820/1770/15 occurrences in the old variant
and 1047/1011/15 in the candidate. These are stress tests. No duplicates
due to decimal formatting were observed on the original two PDFs.
Removing span bindings after selection changed zero conversions but
added one grouped occurrence per floor input. Keep exact keys for the
next integration candidate. No pair evaluation, runtime edits or deploy.
Owner workspace benchmarks/detection/dimension-normalization-7.2/
contains normalize72.py, results.json, report72.py and experiment-7.2.html.

[7.2, P1, second experiment completed offline, vector confirmation retained]
Floor 06 sheet 13 has two 13 cm labels (SF01365/66 and SF02657/58).
Both the bbox and vector variants removed the spurious SF08412 131.3 mm
alternative from numeric comparison, retaining the OCR evidence and both
130 mm positions. No other reading changed. Eight repeats per input
gave 1046/1010/15 occurrences with 1038/1003/15 independent positions
and unchanged controls. The incremental benefit of requiring adjacent
vector spans appeared in controlled conflicts only. Box and text alone
removed 19/19 joins but also 3/8 true decimals. Requiring adjoining spans
plus two providers for each separate label removed 18/19 joins and 0/8
true decimals. Sixteen positives are four mark styles and four rotations.
Keep an unconfirmed no-vector reading pending stronger evidence. Retest
on unrelated PDFs before release. See glue72.py and vector.json.

[7.2, P1, unit sensitivity test completed offline, retest on new inputs]
Rebuilt page evidence from archived OCR, verified all frozen page rows,
and included numeric labels for the statistical branch. Both floor runs
gave 39 of 1681 values above 600 (2.32%, 169 needed). All tested cutoffs
from 200 to 2000 kept cm. TV Unit explicitly declares mm. The 1:25 scale
in the sheet 13 view independently supports cm, with the 166 span
measuring 1659.8 mm. The test never inferred values from pixels.
Of 15 deliberate synthetic scenarios, 9/13 with labelled units resolved
correctly, 4/13 incorrectly, and 2 indeterminate cases stayed unknown.
This is a stress test, not a population accuracy estimate. The owner
rejected keeping 600 as a fallback. Preserve the old rule for comparison
only in the next experiment. The 14.9 runtime has not changed.
See threshold72.py, threshold.json and experiment-7.2-second.html.

[7.2, P1, third experiment completed offline, superseded by document voting]
Owner direction for the candidate. Replace the 600
cutoff and count-based inference with plausibility of full-size furniture
under mm, cm and m. Preserve explicit local units, document declarations
and all source dimensions. Do not impose a minimum size on details.
The approved experiment validates local drawing scale using independent
spans, then uses the longest supported overall length per Product View
as a soft signal when no decisive unit evidence exists. Compare median
scores across views. Trial score for a positive length L in mm is
100 * 2^(-(log_base_3(L / 1500))^2). Half score at 500 and 4500 mm.
These are initial hypotheses, not accepted dimensions or standards.
Keep the result unresolved if the leading score is less than twice the
runner-up or reliable overall lengths are absent. Calibrate on projects
with confirmed units and evaluate separately on held-out documents.
Avoid circular inference: preserve raw positions before conversion and
do not require completed Membership. Compare the old rule, plausibility
alone and with local vector scale on masked unit controls, mixed scales,
resized drawings, missing vectors and explicit conflicts. Measure wrong
unit choices and abstentions separately. No runtime change approved.

Eight repetitions per input compared the current statistical rule with
the size score and with the combined method before any Discovery fallback.
Used the largest corroborated non-conflicting label as a proxy for overall
length per Product View. Geometry only votes with a local scale and at
least two independent spans within 5%. Same real decisions at 2% and 10%.
Old and combined methods gave cm/cm/mm. Size alone abstained for both
floor inputs (cm lead 1.89x/1.86x). All three gave mm on TV Unit after
masking the explicit suffixes. Independent neutral PDF rebinding confirmed
40/40 and 34/35 views. Two bindings for late 7.1 overlap recoveries were
absent in the earlier geometry cache, restored without changing decisions.

Controlled matrix of six objects written in mm, cm and m, with correct
scale labels and vector marks. Right/wrong/undecided out of 18: current
7/3/8, size 14/1/3, combined 18/0/0. Removing the spans reduced combined
to 14/1/3. A 7200 mm run written in cm was classified as mm by size.
Keep the combined candidate for retest only. No release. See units72.py,
units-final.json, check_units72.py, units-verified.json and
experiment-7.2-third.html in the same owner workspace.

[7.2, P1, fourth experiment completed offline, refined by final trial]
Owner direction. Estimate one document
unit for bare lengths using evidence across the entire file. Treat mixed
units as an exception. Ambiguous sheets inherit the document conclusion.
Explicit local length labels retain their own unit. Different drawing
scales can coexist without implying different measurement units.
Trial 3 already took median plausibility across all Product Views, but
one opposing confirmed vector vote could veto all others. In both Floor
06 inputs, evaluating pages 3, 6 and 9 alone places mm ahead by size
without the required lead. All 13 sheets with verified spans support cm.
Trial 4 uses one vote per sheet from confirmed vectors or, if absent,
twofold size support. Require twice the opposing sheet votes. A lone
size-only vote needs corroboration in multipage files. Multiple units
independently supported by both size and scale remain unresolved.
Consistent treatment of size votes avoided an initial anomaly where
removing the last misleading vector vote lost an otherwise correct unit.
These are experimental conditions, not runtime requirements.

Compared with trial 3, eight replays kept cm/cm/mm, including unchanged
source values and positions. Masked TV Unit stayed mm. With all vector
votes disabled the two floor inputs moved from unknown to cm based on
six confident sheets and seven abstentions each. Controlled mismatches
after binding, changing one or two sheet lengths by a factor of ten:
91 patterns on each of two runs of one floor PDF. All 182 previously
undecided cases now correct. With one bad scale on three-sheet synthetic
inputs, 54 abstentions became 52 correct and two abstentions. The 18
clean controls stayed correct. Without vectors, the synthetic result
stayed 14 correct, one error and three abstentions. Repeating views on
one dense sheet no longer overturned two independent sheets. See
document72.py, document.json and experiment-7.2-fourth.html. Retain
the document vote for further testing. No application edits or release.

[7.2, P1, local unit experiment completed offline, keep for integration]
The initial profile
extractor can make a local 18 mm label the document default before
the vote. Keep the local reading intact. In local_marker72.py and
local-marker.json, treating a localized suffix separately when two
other sheets independently agree by scale and size corrected three
constructed examples. Without confirmed spans the error persisted.
This diagnostic is separate from trial 4. In the final trial, local labels
kept their own units. Treat a prior hint as local only if all indicated
units and pages have localized measurements. Preserve general declarations
and unresolved conflicts. This protected two prior guards lost in the
initial prototype. All 11 trial 4 guards now reproduce their earlier
answers, including the remaining whole-document scale failure.
Trial 4 to final, deliberately different single measurement suffix with
valid geometry: 0 to 18 of 18 correct document units. Without geometry:
14 correct, 1 wrong and 3 unresolved in the final candidate. The 18 mm
note on both floor inputs and the 1.8 cm TV Unit note converted to 18 mm
without changing the surrounding cm/cm/mm. All 3625 original source
values and 182 prior one- and two-page stress results were preserved.

[7.2, P1, final experiment completed offline, retest common scale errors on new drawings]
Of 11 extra checks a
10x PDF reduction retaining the original scale made the vector vote
choose mm instead of cm. Multiple ticks on one resized page do not
independently validate paper scale. Test independent sheet references,
wrong scale labels, missing and invalid vectors and withholding a choice
where evidence conflicts. Include unseen projects and long furniture.
Keep incorrect decisions and unknowns separate. No change to production
or to the accepted upstream stages. Under a common factor-of-ten error,
both floor inputs changed from wrong mm to unknown. TV Unit has no
matching scaled spans. In controlled cases with two independently
labelled lengths per view, compute mm per point only in that view and
verify against two different bare spans. This restored 18/18 correct
unit decisions under wrong geometry or a wrong scale caption. Without
references, trial 4 made 18 wrong decisions and the final candidate
made 4 wrong decisions with 14 abstentions. Strict size corroboration
prevented errors by withholding all 18, but withheld 4 of 18 clean
controls too. Retest on unrelated drawings. Do not force a physical
size or silently lose bare labels. Live acceptance remains untested.
See final72.py, final72-verified.json, final_report72.py and
experiment-7.2-final.html under the 7.2 owner workspace. No release.

[7.2, P1, completed offline, owner accepted main variant for next deployment]
Keep exact mm values, provenance and local qualifiers, and suppress a
suspected joined reading only with independent and geometric support.
Use final72.py select with the combined defaults (scope, guard and
calibrate enabled, strict disabled). Do not restore the 600 cutoff. A single
outlier must not overturn a well-supported document unit. Judge routine
use separately from systematic scale corruption across every sheet.
Retain the main final candidate with local unit scope,
independent span checks and one vote per sheet. Prefer the existing
twofold document lead to unanimity. Preserve genuine declarations,
single-sheet support and unresolved evidence. Withdraw the proposed
extra model call. Do not enable the stricter diagnostic mode. Keep
common-scale errors as a known limitation for validation on new
documents. Integration, Detection Gate and deployment remain pending.

[7.3, P1, completed offline, owner accepted for next deployment]
At 14.9, anthropic_adapter.py conditionally computes technical view
fingerprints before Membership and rebuilds dimension_inventory over
registry groups with core boxes and a different vertical halo (80 vs
96 px). Replayed both floor inputs and TV Unit, matching archived
request rows and full registry inventories. Occurrences changed from
876/688/12 to 884/701/15. Added photos and renders account for 8/9/3.
Common technical views had zero removed or reassigned readings. Core
boxes added four on Floor 06 run 2, sheet 8 view 4. Accepted 7.1 already
keeps 250, 450 and 700 mm once and excludes the false 10 mm from VEN-01.
The halo difference had no incremental effect. Retain photo and render
source evidence outside the technical matching inventory.

[Verified offline, 7.3] Keep one immutable fingerprint per eligible view
from 7.2, including sections and empty views. Order source references
and issue existing D tokens by upstream SF number. Reproject from page
coordinates in the requested box and add pixel hints without reassigning
readings. All 53/50/6 views, 1038/1003/15 positions, 1046/1010/15 readings,
1830/1780/15 references and 1233/1246/0 anchored sources preserved.
For 78 Product Views use actual registry envelopes, for 31 sections
retain source frames as the old registry has no section rows. 117 local
boxes changed, with no change in page pixels. Enlarging the frames by
10 percent per side also kept every position and all 29/26/0 input
chain matches. With shuffled evidence and fixed SF IDs, 7.2 preserved
grouping but 1929 to 1990 occurrence IDs changed across the three
inputs per permutation. All 24 candidate digests matched their own
reference. No fresh recognition, runtime integration or release.
Owner workspace benchmarks/detection/dimensional-fingerprint-7.3/
contains baseline73.py, fingerprint73.py, experiment73.py, verify73.py,
chain_audit73.py, experiment-7.3.html and the serialized fingerprints.

[6.3, 7.1 and 7.6, P1 active, 30 December 2026]
[Owner decision] Deploy to isolated staging after a successful final
competition trial. Include the 7.2 file unit fix. Keep 7.5 unchanged.
[verified] Deployed to isolated staging in 14.12 at 236d7888. The 6.1
inventory remains unchanged. See the [release checks](RELEASE_HISTORY.md).
In each vector mode 51 losses fell to one and 36 useful losses to zero.
All 873 control readings and the three recovered relationships survived.
Of 39 section combinations, 22 remain tentative supporting evidence.
None can start or merge an item. See the Detection benchmark.
[verified] Fresh 61063d9c and 2c4d54a9 retained 183/183 document controls
and recovered two strong comparisons and a TV Unit candidate. See the
14.12 [benchmark](DETECTION_BENCHMARK.md). Both versions assign 12 end
positions to the front when its box contains the separate detail on
sheet 7. Changing only the front boundary recovered the comparison.
[P1 integrated in 14.13 and verified offline, 30 December 2026]
Use the guarded 6.3 and 7.1 variant from the [overlap trial](DETECTION_BENCHMARK.md).
Preserve the original 6.3 links, BBoxes, Type, Role and detail. Do not
grant supplemental views product eligibility. Retest the integrated
path on the ten frozen inputs and synthetic controls before release.
[verified offline] On ten inputs,
requiring separated cores, evidence along both axes and compatible
dimension lines when available restored only the sheet 7 comparison.
The end kept detail and evidence_only. All 58 prior comparisons and
1,056 controls survived per mode. Reject nearest-core-only attribution.
See the 14.12 overlap experiment in the benchmark. Retest overlaps on
independent drawings before treating the rule as universal. Recheck
the tentative sheet 3 pair of plans and elevation separately.
Retest independent drawings, including stamp fields, embedded numbers and
four marker exclusions without a matching numeric caption. When vectors
were withheld, 20 labels returned to document frequency per Floor 06.
Keep the older partial TV front ambiguous where three readings overlap.
Track the impact of the eleven scores crossing 25 at the pair stage.

[7.8–7.10, previous observations for the active candidate work below]
Of 6/5 displaced X rows, 4/0 lost rank, 1/5 fell below 25 and 1/0
did not reach scoring. On TV, 10 of 12 extra Q rows lack dimension
support. These changes alone establish neither a regression nor an
improvement.

[7.3 and 7.4, P1, experiment 1 completed, owner accepted the merger]
Use one existing DimensionInventory. Extend it with normalized physical
position counts for the whole document, including supported readings
outside technical views. Do not infer ownership. Multiple OCR readings
or island links to one position do not create extra votes. Preserve
approximation and disputed evidence. Count only printed totals. Use one
lookup for graph, printed chains and cross-sheet nomination. Keep the
accepted 7.3 views, match precision, local repetition and coverage rules.
The separate 2200 mm single-position support rule was held fixed.

[verified] All five replays and 18 synthetic cases completed. See
[benchmark](DETECTION_BENCHMARK.md) and the private owner folder
benchmarks/detection/dimensional-fingerprint-7.4. The counts were
stable across three Floor 06 and two TV Unit runs. A and B still rank
many frequent values above rarer ones. C satisfies the ordering rule.
Two documented symbol readings from 7.1 are still counted. Preserve
these negative controls and do not suppress values by size or ID.

[P1, 7.3 including former 7.4, integrated for staging, live evaluation pending]
Preserve all 42 feature IDs, including the separate 3.6 and 3.9 passes. 6.6 stays declined. The approved integration uses the second calibration at 8.838187493290917 points per unit rarity before precision and repetition. Retain 7.4 as a historical reference. See [benchmark](DETECTION_BENCHMARK.md) and the owner workspace calibration/report.md for trial evidence.

- P1. Retest Floor 06 and TV Unit on fresh authorized runs. Compare the 6.3 handoff, geometry, Type, Role, position IDs, 162 and 21 control readings, approximate labels, frequency and source links. Time the native join and memory under concurrent OCR. No live runs included in deployment.
- P2. Retest a different document that used to receive the Discovery unit question. Check batch boundaries and the document convention. Two false symbol controls from 7.1 remain counted. Review singleton links and short-view support only at the pair stage.
- P2, agent finding, deferred. Separate non-gating tests in test_agent_timing (two mocked timers, one header assertion) and test_detection_v121 (isolated uncertain view in staging mode) also fail on 165cf7d7. Revisit with their owning workstreams. Keep gate selections and runtime behavior unchanged.

[7.8 and 7.9 Candidate Pairs, P1 accepted, integrated in 14.13]
Owner decision, 30 December. Combine 7.8 and 7.9. Compare every unordered
pair of islands on the same sheet in 7.8. Avoid exhaustive enumeration
across the entire document. Reuse preprocessing
to give Membership a conservative set of justified candidates with
limited overhead. Preserve the difference between comparing views,
attaching evidence and allowing item creation.
Support multiple items on one sheet and one item across sheets. Title
blocks, captions and item numbers may be absent, duplicated or wrong.
Distance should influence priority without excluding distant matches.
Shared plans and multi-item renders can support multiple items across
the document without linking the items to one another. The single-item
sheet estimate was an informal hypothesis only. Existing benchmarks
exclude item ownership.

Selection design under evaluation. Index the existing 6.1–6.5 IDs, locations,
island and page context, localized labels, callouts, dimension chains
and normalized 7.3 positions with document weights. Nominate via a union
of independent evidence including 7.6 projections. For frequent values
intersect postings with other evidence before expanding pairs. Allow
local alternatives for sparse views using alignment and drawing layout.
Prefer reliable distant evidence over proximity alone. Reuse 7.7
measurements while testing uniqueness against all applicable peers.
Keep Type advisory and preserve the right to use an island as evidence
without granting it item creation rights. Keep separate section and
shared-source candidates from displacing supported technical pairs.
Score shortlisted pairs with 7.5. Keep stable Q and X identities with
multiple reasons per pair. Do not add votes for reused source evidence.
Owner decision, deferred to the Membership stage. Membership consumes
the candidates from block 7. The later graph currently recreates local
pairs even with a restricted input. Audit that path, the Q prompt and
recovery checks at the handoff. Reuse the pairs and scores produced
upstream. Keep an exhaustive local graph as an offline comparison control.
In 61063d9c the 71 X nominations cause 64 unused local evaluations.
The earlier calibrated trial removed 152 of 308 evaluations, preserving
156 scores and 90 selections. The earlier A-only trial selected 76.
[verified] First offline experiment on ten saved runs and 32 synthetic
scenes. B preserved all 536 technical Q/X candidates, order, reasons and
scores and avoided 338 redundant scores. C and D each missed 11 direct
local links and added 38 negative nominations on provisional labels.
Owner accepted B as the basis. See [benchmark](DETECTION_BENCHMARK.md).
[verified] Second offline experiment. Protected every original Q and X.
The strict H extension recovered 12 more synthetic X links but its 14
new real nominations were four different-item pairs across repeated runs.
One pair includes a real design reference, which is not common ownership.
The extensions are experimental. Membership and Registry remain deferred.
Owner clarification, 30 December. B is a structural and cost control.
Candidate selection may be redesigned independently. Prior Membership
grouping and the old pair list are not target labels.
[verified] The third offline trial recovered 82 of 86 single-match
observations in U with 18 of 2,022 negative controls nominated. All
86 came from only nine view combinations. U reduced X nominations
from 186 to 157 and labeled negatives from 133 to 106 on ten snapshots.
Owner accepted U as the basis and requested an external holdout on
HSL Floor 07 and Apartment. [verified] U captured Apartment 02 (4/5)
and missed 07 (9/10) on the reference and all six archived inventories.
The same OCR underlies these replays. U returned 9 vs 18 B negatives on
the Apartment reference and 56 vs 45 on HSL 07. This prompted the
item and projection retest below. See
[benchmark](DETECTION_BENCHMARK.md). No handoff or runtime changes.
Owner approved the printed item and projection experiment. [verified]
U plus corroborated printed_item_marks restored both 07 plan-to-elevation
links on the reference and all six saved inventories. Retained 02,
local comparisons and all U candidates. No additional negative or
unrated X on any of the 18 real inputs. HSL 07 still has 56 negatives.
Only the Apartment supplied a real positive split for this new route.
Projection-only added 8 labeled negatives and 9 unknowns on ten older
inputs. A copied number and matching projection labels for two different
items generated two extra negative X in the synthetic collision test.
Owner decision, 30 December 2026. Close 7.8 and 7.9 together. For the
next deployment integrate the B local traversal, U cross-sheet selection
and the optional joint item-number and projection route (NP). Carry
all U candidates. Never expand every view combination from an item
number or infer ownership. Retain 7.9 as a historical reference.
The 14.13 integration matched the accepted nominations on 18 inputs.
See [benchmark](DETECTION_BENCHMARK.md) and the private owner workspace
`benchmarks/detection/candidate-pairs-7.8/marks/`.
Do not treat existing Q/X as ground truth or reduced pair count as success.
[verified] Across the ten snapshots there are 2,081 possible same-page
island combinations and 593 current Q pairs. The difference includes
context and supporting evidence. A two-view probe on 236d7888 with
2415, 897 and 607 mm scored 47.223 on pages 1 and 2 or 1 and 3. Pages
1 and 4 or 1 and 22 had no X nomination without the shared caption mark.
The same explicit mark restored a mark-only candidate at either distance.

[7.10 Candidate Pair Queue, P1 completed, accepted by owner 30 December 2026]
Owner approved the first comparison after accepting 7.8 and 7.9.
Use the selected pairs once. Assign
deterministic Q and X IDs, consolidate multiple reasons for each unordered
pair and keep their source references. Keep supporting evidence and
render routing separate. Do not rerank or discard by score in the queue.
The 14.12 X line had endpoints, fingerprint score and author_mark.
14.13 adds explicit reasons including the joint number and projection.
[verified] Both offline formatters retained the same 576 Q and 300 X
in the technical request across 18 inputs. No duplicates or omissions.
243 render pairs followed their separate route. B made all 429 X
nomination reasons explicit and preserved both zero-score Apartment 07
links in seven inventories. Five permutations per input, 88 synthetic
scenes and alternate dispatch passed. See [benchmark](DETECTION_BENCHMARK.md).
Owner accepted B. The integration carries third-view IDs from 7.8,
item and plan references and the original 7.5 score. It preserves
the Q grammar and local OCR source map. Membership regrouping and its
later local graph expansion remain deferred to the next block.
Reuse compatible 7.7 measurements and indexes. Keep local projection
uniqueness separate from document rarity. Preserve all reasons per
pair and recheck changed frames.

[P2 agent finding, proposed for 6.7 input preparation, pending prioritization]
Profile the unchanged document lexicon lookup separately from queue work.
On six local Floor 06 replays relevant_context took 5.21 to 5.41 s per
input (approximately). Confirm a live cost before changing it. Preserve
matching terms and prompt content. No runtime change in the 7.10 trial.
In the 14.13 input audit four local lookups on two saved Floor 06
requests took 8.52 to 8.87 s each. Results were identical within each
input. Measure the actual repeated work before estimating savings.

[7.7 Visual Similarity, P1 completed, owner accepted 30 December 2026]
Keep current A unchanged. No expansion or deletion. The off trial
preserved frozen decisions but lost fallback evidence in 5 of 44
single-position cases and two positive synthetic links. See
DETECTION_BENCHMARK.md and private visual-similarity-7.7/off/report.md.

[Owner-requested cross-block audit, updated for staging 16.3, 1 Jan 2027]
The read-only review is complete. Implementation proposals remain pending.
See the owner report DETECTION_16_3_OPTIMIZATION_1_14_RU.md and private
benchmarks/detection/membership-8/detection-16-3/optimization-measurements.json.
Keep architecture.md for historical comparisons.
- P1, 8.1–8.2 consuming 6.1 and 6.7. Use existing structured views
  instead of reading the prepared request text back into the render selector.
  Keep the catalog and capacity planner. The parser is in Membership.
  Build the final request from the catalog and queue directly. On 21
  saved inputs the two selectors agreed on 634 eligible views, 1,045
  local pairs and 81 attachment IDs. Only technical_groups was exercised.
  Validate complete requests, annotation scope and fallback routing.
  [16.3, partial] Assembly still parses page and crop IDs from image labels.
  Carry structured IDs and frames through each scoped request. Check actual
  wire inputs, OCR literals, captions and image digests against the catalog.
  Technical Groups and Ownership have distinct inputs and dependencies.
- P1, 8 through 10. Profile repeated Registry work alongside the existing
  replay issue. Reuse invariant facts, images and candidates only with
  matching inputs. Eight local recompilations on three 14.13 traces
  (4, 3, 1). Separate OCR assignment, overviews, contours, pair work
  and request preparation from answer-dependent validation. Reuse the
  verified composition and shared owner links in Registry.
  [16.3, retain as regression coverage] No unconditional legacy replay on
  the ordinary staged path. On edb9d79a the Registry stage markers were
  64 ms apart. Check invalidation when verification changes owners or
  merges groups. Do not use 14.13 replay counts to estimate current savings.
- P1, 7.3, 10 and 11. [Owner deferred, 30 December] At the Fingerprint
  handoff to Evidence Package, carry the primary and additional dimension
  records with source IDs, page coordinates and ownership. Reuse 7.3
  without reselecting dimensions, assigning them again or rebuilding
  frequencies in 11. Reconcile COCR references before retiring the
  coordinate builder. Preserve aliases and conflicts in Cycle Facts,
  Calculation and saved estimates. Keep this separate from the BBox trial.
  [16.3, diagnostic] Of 179 supplementary occurrences, 146 overlapped a
  primary occurrence of the same view and mm on edb9d79a. Inspect the other
  33 (2 different views, 4 different values, 27 unmatched by location).
  Verify source aliases and actual occurrences before removing any rows.
- P2, 6.2, 11, 12 and 14. Reuse compatible crops, OCR lookups, source codes
  and immutable evidence. Preserve manual edits and provenance.
  [16.3, proposed] Share page renders and frame transforms across Registry,
  Naming and Preview. All 13 edb9d79a targets share the source box but
  need distinct crops. Index OCR once per revision. Keep printed product,
  drawing and sheet marks separate. Profile OCR archive encoding (4.307 s
  of 6.383 s persistence) and deep copies separately. Keep durable receipts.
- P1, 3, 6.2–6.3 and 13.1–13.2. See the existing deferred full title-block
  task below. Keep the overview and a fallback for missing stamps.

[verified, owner-requested deployment and evaluation completed]
Floor 06 a1d50e5b and TV Unit f709ab2e on 165cf7d7 were frozen and
independently replayed for 7.4. See the [benchmark](DETECTION_BENCHMARK.md).
Zero changes to 108 island IDs, geometries, Types or Roles across
7.1 through 7.3. Keep these results separate from upstream run variation.
On future runs track the page 7 and 12 detail modifiers and Floor 06
cycle time. The remaining TV Unit issues are tracked under Classification.
New weights
can affect nomination, 25-point edges and 40-point batch support, so
measure them separately. No production release.

Review each existing rule before replacement. A score is not a calibrated
probability. [Owner idea, deferred] Revisit DINOv2 only as a separate
visual comparison experiment if needed. Before `1923454` it ranked native
PDF image pairs within a page. It could not establish ownership alone.

[Verified offline, Floor 06 `cbd6eec1`, 13.4.9, integration deferred]
The 61 primary request images included no separate stamp crops. The
proposed 98-image input is a different baseline. On 83 page-aligned
200 dpi BBox crops, cached DINOv2-small `ed25f3a` with its default center
crop and normalized CLS scored sheet 4 views 4/5 at 0.947 despite printed
spans 324/394. Sheet 13 views 2/3 scored 0.993 across different options.
Do not use similarity alone to suppress a view. All 83 pixel crops were
distinct. Across the 14 full stamps, grouping the ordered PDF words and
integer boxes relative to each first word gave five templates. The compact
UTF-8 JSON round trip preserved all 365 word boxes and texts in 3,799 vs
9,728 bytes. This excludes optical OCR, graphics and all other inputs.
No Haiku comparison of quality or whole-request savings. See the earlier
[Page23 trial](DETECTION_V5_37_NATIVE_XOBJECT_EMBEDDING_WITNESS_CHECKPOINT_2026_10_24.md).

[Offline follow-up, same run and encoder] On sheet 6 the provisional
reference crops for top and front scored 0.428, best 0.462 rotating the
front by quarter turns. Printed dimensions support complementary views
497 x 60, 497 x 110 and 60 x 110. The run classified the top as front.
Owner accepts spatial compatibility across projections and wants to prevent
false negatives. Test consistent width, depth and height assignments even
with uncertain types. Rotating a flat image cannot reconstruct a different
projection. Keep candidates from geometry and author references
regardless of visual rank or budget
competition. Consider Page23-like embedded image pairs only as additional
visual clues. No special routing or new Classification call approved.

**P2, deferred by owner until the next Island Classification review.**
Keep only Type and Role. Compare the existing exact labels with scoring
`front_elevation`, `side_elevation` and `rear_elevation` as interchangeable
for Membership, or try a coarser Type. Preserve the original benchmark
for comparison. Test ambiguous views and effects on product counts and
ownership. Score role-changing mistakes such as `section` separately.
No new field, type merge or benchmark change has been approved.
[Offline scoring only, 28 Dec 2026] On 70 common reference locations,
allowing the three elevations would change 54 to 57 accepted types in
13.4.9 and 57 to 58 in 14. Membership effects remain unknown.
[Offline replay, 14.2 study] On three Floor 06 runs, scoring elevations
interchangeably gave 63/76, 68/82, 59/81 vs 62/76, 67/82, 56/81.
No role gain and no TV Unit change. Retain strict scoring.
[Diagnostic, Floor 06 `cbd6eec1`] For each of 74 matched 13.4.9 BBoxes,
copying the preferred provisional type from its nearest DINOv2-small
crop on a different sheet matched 51/74 allowed types vs 57/74 in the run.
It fixed five and broke eleven. It matched 14/14 full stamps but called
two other crops stamps. These are within-document retrieval results only.

**P2, deferred to the next Understanding review in Calculation.** Owner
wants to reuse the document structure and item-specific evidence already
established in Detection. Preserve page and island references. Check which
observations can be reused before repeating model work. Depends on the
Membership output contract.

**P1, active. Block 8. Membership.**
Owner authorized the transition on 30 December after the TV Unit check.
The owner accepted Stage I input, Stage II assembly decisions for
8.3–8.7, the 8.1 English prompt and the 8.8 output for integration.
Detection 16.1 replaces the failed 16.0 A/C task for isolated QA evaluation. Preserve IDs, coordinates, original Type, Role and detail_parent,
including unknown types and verified parent references. Use the existing
7.10 queue. Distinguish the decisions for technical grouping, supporting
links, shared ownership, annotation assignment and validation.
An island may supply evidence without creating an item.

[verified] The [entry diagnostic](DETECTION_BENCHMARK.md) reproduces a
grouping change when only ID order changes during localization. Agent
proposal for the first comparison. Keep the two TV Unit responses fixed
and preserve group evidence without deriving arbitrary pair links from
the first ID. Measure components after mapping back across permutations,
check false joins on independent objects, Floor 06 sheet 7, shared
sources, missing views, rendered attachments and input size. Preserve
explicit pair endpoints and witnesses. No change to deployed logic
approved. Revisit the structured handoff finding under block 7.

[8.1–8.2, P1 owner decision] Python alone issues internal IDs within the
existing entity types. Membership references issued island, pair and
source IDs verbatim. Return groups using member references. Only the temporary Membership item_id is issued by the model in 16.0.
Never use printed product numbers as internal IDs.
Python assigns object_id in Object Registry. Validate references against
the issued set by type and scope. Flag invalid references without
guessing replacements or treating failed comparisons as negative.

[8.1, P1 owner direction] Every retained 7.10 pair requires comparison.
Q and X describe how pairs were selected. Neither queue membership nor
the score proves a common item. An omitted comparison is never a negative.
Keep the existing queue as the worklist. No new all-to-all search.
Account for attachment comparisons without giving renders merge authority.
The earlier agent proposal to require a separate verdict for X only is
superseded. Output decisions are deferred, including how to verify coverage.

[8.1, P1, 15.x owner decisions] Identify each distinct item to be manufactured,
determine which islands depict or support it, and justify each assignment.
Assemble items, assign supporting evidence, identify standalone items and
account for every island. Use English for the design. Include topology
in Geometric & Visual Compatibility and one concise sentence per material
criterion. Explain both the item and competing links for a solo view.
Reuse derived vector measurements. Map existing named sources to their
uses. The future English prompt must explain how to perform each task.
Assign supporting evidence during assembly. Provide the evidence once
across Membership. Refer to source IDs for every additional use. Do not
resend the same input with a different task. Check the full call trace.

[historical 15.x, P1, replaced by 16.0] Use three final island statuses, Member, Standalone
and Unrelated, with no separate Unresolved. Use Unrelated if no link
is established and the view does not establish a standalone item. Preserve
the difference between an unrelated subject and insufficient evidence
in the explanation. Owner approved Review Required as a separate flag for
material ambiguity, with a focused question and issued IDs for block 9.
Missing comparisons remain coverage errors. Owner approved a justified Role exception for the
first experiment. Retain original metadata. Allow an exception only if
needed and reconcile any affected comparisons omitted because
of the original Role. In a24b279f, sheet-7-view-4 had a detail modifier,
a supplemental projection and zero technical Q. This does not establish
a classification error. Proposed input map and decision criteria in
`benchmarks/detection/membership-8/input-8.1/membership-design.md`.

Link plans, notes, renders and photos to one or several items during the
first assembly. Preserve the 7.8 multi-item rule. A shared source cannot
join otherwise independent items. Include OCR notes without a Discovery
island and reuse confirmed scope. The 8.4.27
Floor 06 comparison found zero positive render decisions globally and
four valid attachments with focused inputs. Preserve that control before
retiring a separate pass. Recheck these assignments on 15.0 staging.

[verified] All 201 primary island crops use the outer bbox once. Both
inventory sections repeat the 201 IDs and Types. Ownership repeats all
ISLAND OCR sections, every island row and 61 images. In the three runs
strong_dimension_pair_review and group_review reuse 18 and 34 images.
All 12 strong-pair questions also appear as group signals.

[P1 owner approved, 7 to 8] Prepare 7.5 once before Membership and reuse
the result on unchanged evidence. Preserve chains and evidence envelopes.
On these inputs early scores and features matched all 226 local pairs.
Keep 7.8 selection and transmit one 7.10 queue. Test score visibility
separately with identical Q/X evidence. Check false joins, missed links,
assignment of shared sources and complete coverage. A score and the
matches used to compute it cannot count as independent evidence.

[historical 15.x, P1, 8.1] The earlier English prompt is in the
private study membership-8/input-8.1/membership-prompt-8.1.md.
It covers 8.3 through 8.7 within one primary call using the agreed input.
Retire the separate Ownership call by including shared source links and
ambiguous annotations in that pass. No second image delivery.
Use the agreed 8.8 output for 8.2. Test the integrated block before
connecting 9 and 10. Validate provisional groups and form the final
Object Registry only after verification. See the private 8.1 design
and reuse-audit.json for details.

[8.1, P1 integrated in Detection 15.0, staging acceptance pending]
Stage I input mapping accepted in the private Membership design above.
Move local scoring earlier without changing the 7.5
formula. Pass 7.7 comparison results to both consumers for identical
inputs. Retain matched features alongside scores for selected cross-sheet
pairs at the 7.8/7.9 handoff and attach grounds to Q/X in 7.10. Preserve
pair selection and IDs. No separate redesign of blocks 1 through 6.

[8.3–8.7, P1 owner decision] One accepted same-item link to any member
joins a view to the whole item. A–B and B–C need no direct A–C proof.
Compare A–C if issued. Missing support differs from evidence of conflict.
Shared support cannot merge owners. Preserve this under ID permutations.

[8.3–8.7, P1 Stage II owner direction] Design without a second numeric
merge score after Membership. Keep 7.7, Python reference and coverage
checks and a single verification stage. Use the existing merge behavior
as the offline control. Do not propagate borrowed support recursively.

[P1, active, owner reopened 7.5 under Membership] Evaluate the score
and use of 7.3 document frequency. Keep the accepted runtime as control.
On 21 frozen inputs, current vs unit multiplier vs direct rarity won
358/358/320 of 584 provisional comparisons. Only 27 distinct positive
reference pairs. No proof of item accuracy. See the private Membership
design, size-evidence/report.md. Isolate display of the scalar in the
first comparison with identical candidates and measured evidence.

[7.5 under 8.3–8.7, P1 owner-requested offline comparison completed]
The 21-input A/B/C comparison and 29 synthetic checks are in the private
Membership design under size-evidence/abc/report.md. Of 560 provisionally
labeled queued pairs, A connected 104 positives and 13 negatives, B 115
and 35, C 141 and 70. Automatic reinforcement missed its false-join goal.
Uniqueness alone versus B gave −2 positives and +3 negatives. Group
support alone gave +29 and +33. No new Membership answer was evaluated.

[7.5 under 8.3–8.7, P1 second offline experiment completed]
The private size-evidence/abc/within-sheet/report.md records 21 inputs
and 22 synthetic cases. Direct compatible / incompatible counts on the
original controls were A 92/13 and B 103/35. One wholly local round
changed them to 103/20 and 114/35. Of B's 37 ungraded additions, 20 were
direct and 17 followed from connectivity. Provisional drawing review
found 14 compatible, 18 support, four suspect repeats of one wall pair
and one uncertain. No live model quality claim.

[P1 active, owner priority] Verify each criterion on direct links before
optimizing evidence strength, grouping and island statuses. Separate
identity, support, contradiction and absent evidence in the audit.
Check missed as well as accepted direct relations.

[P1 completed offline comparison, Documentary Relations experiment 1]
The private membership-8/input-8.1/documentary-relations/report.md records
21 inputs from four documents. On 202 queued reference observations A and
B each had 40 correct, 0 false and 162 missed. Full printed marks in B
removed two synthetic collisions. C added direct callout-to-caption
matching and reached 117/0/85. Reusing the issued 7.8 plan as a source
anchor in a separate check reached 118/0/84 and all three Apartment 07
references in 7/7 sets. C found all 17 synthetic links but confused a
finish letter with an elevation call in one of 33 cases. No live change.

[P1 completed offline, Documentary Relations experiment 2]
Owner selected C with the 7.8 plan anchor. The private
membership-8/input-8.1/documentary-relations/second/report.md records the
21-set replay and 71 synthetic cases. On the original inputs, 151 of 202
queued references were recovered versus 118. A second archived OCR of
the same HSL 07 PDF, with reused vector callouts, brought this to 165.
Two old HSL 07 controls on sheet 10 have no direct call. Preserve the
frozen denominator for comparisons and use 14 direct HSL 07 references
for the corrected view. No observed wrong final claims. Scoped lookup
found 55/56 Floor 06 and 14/14 Apartment 02 unissued references.
Keep the failed proximity-only variant out of integration.

[P1 completed, owner accepted Documentary Relations for integration]
See membership-8/input-8.1/documentary-relations/final/report.md. On
the 21 fixed inputs both vectors and a pixel-only fallback with OCR
recovered identical 179/202 issued and 69/70 scoped references. OCR
and boxes alone found 48/202. No false final claims observed. Synthetic
cases passed 79/79 with vectors and 78/79 with bitmaps. A single richer
HSL 07 OCR archive produced 14/14 with both methods, yielding 193/200
on the corrected key. The remaining seven issued and one outside miss
repeat Floor 06 sheet 8 with no number after the elevation heading.
All nine unmapped Apartment sheet 12 calls lack source islands.

[P1 integrated locally, fresh verification pending] Use C with the 7.8 plan,
scoped marks, verified caption owners and pointer references. Prefer
existing vectors with page pixels as fallback. Keep direct evidence
separate from identity. Check source coverage in one live run,
missing source regions and the cost of reusing raster crops on scans.
Retest the isolated repeated-symbol miss. Test support-only delivery for
the 55 Floor 06 observations and explicit cross-sheet nominations for
Apartment 02 before any queue change. The issued queue is unchanged.
[P1 completed, owner closed Dimensional Compatibility for integration]
Experiment 1 complete offline. Retest before integration. Across 21 saved
inputs and 582 provisional measurement controls, A/B/C had 340/139/47,
329/67/58 and 375/67/12 correct/false/missed with vector support.
Without vectors C had 351/73/36. All 46 recovered controls with vectors
came from Floor 06 sheet 7. Both chains worked for all six issued
top/bottom pairs. Two runs excluded the top view upstream. Check these
separately. TV Unit lost the wrong 350 mm match in 5/5 but also lost
200 and 360 in bda63860. C passed 31/35 synthetic cases with vectors,
30/35 without. No scoring, grouping, runtime or deployment changes.
Owner selected C. Experiment 2 complete offline. C2 restores all 11
lost controls in both paths. The frozen key gives 380/0/7 with vectors
and 356/0/31 without. Seven references on Floor 06 sheet 14 pair 910 mm
on adjacent modules. With those corrected the counts become 380/0/0
and 356/0/24. HSL 07 sheet 8 now uses the right 1280 mm interval with
vectors and abstains without them. TV Unit and sheet 7 checks retained.
Synthetic C2 passes 47/50 and 46/50. No runtime or deployment changes.
Owner selected C2. The independent offline trial exposed a cross-sheet gap.
Adda_2 yielded A 6/6, C 3/6 and C2 0/6 issued positive measurements
on two cross-sheet pairs in both modes. A also treated LED 3000 as length.
Two other pairs with three positives were outside the rebuilt queue.
All 24 masked misses on Floor 06 reproduced. Hand-marked raster spans
restored 17 diagnostically. The seven 3060 prefix checks need a chain
path without native anchors. The automated results remain unchanged.
Owner-approved cross-sheet trial completed offline on 22 inputs.
Scale recovered three Adda heights. Turning the axis and validating
the shared ruler restored the other three. Both modes recovered 6/6.
Checking for a repeated sequence withheld 12 misleading matches on
three HSL 07 pairs, leaving 0/255 incompatible X pairs with support.
Masking those other witnesses brought all three pairs back. Synthetic
94/100 and 92/100, one false pair in both modes. All Q stayed intact.
Owner accepted the cross-sheet logic for later integration. Offline
raster experiment completed on 22 inputs. Local line limits recovered
7 positions, inner boundaries 10 and prefix chains 7. All 24 recoveries
matched native occurrence and source IDs. Reviewed controls now give
386/0/0 in both modes. The HSL 07 4740 chain is support only because
one source was used earlier. All 68 new pixel cases passed. The previous
100 retained one false pair in both modes. All 361 X pairs unchanged.
Owner closed the criterion after the raster experiment.
[P1 integrated locally, fresh verification pending] Retain C2, cross-sheet scale and turns,
shared-line checks, document repetition and raster recovery. Preserve
the queue, approximate readings, source positions, units, 2% tolerance
and weights. Reused evidence contributes once. Keep one-axis support
distinct from identity.
[P2 pending verification] Follow up on an independent scan, the extra
masked HSL 07 1280 interval, missing nominations, the 458 reading and LED
annotations. Keep the 36/28 sheet 13 alternatives for the item review.
See membership-8/input-8.1/dimensional-compatibility/raster-check/report.md.

[P1 completed, owner closed Geometric & Visual Compatibility for integration]
Use corrected inner and outer spans, room context, furniture dividers
inside the actual product rail and short connected returns. Treat them as
support only unless identity is independently established. Preserve all
issued pairs and the raster fallback. The third study restored all six
lost Floor 06 sheet 15 comparisons and supported Apartment 03 on all seven
inventories. No labeled false pairs, seven additional contextual matches
and four new synthetic false hits on identical visible twins. Integrated
locally, fresh acceptance pending. Retest fitted partial returns and short axes
on sheet 13. Avoid double counting TV Unit dimensional evidence.
See membership-8/input-8.1/geometric-visual/third/report.md.
[P1, Structural Continuity, accepted for integration] One archived group
observation became two structural hints without a pair-specific join.
Split follow-up cannot express the required witness. Group review uses
different checks. No demonstrated false merge from these examples.
Experiment 1 on 22 inventories and 30 synthetic cases partially met the
goal. Additional compatible / incompatible pairs beyond the first three
criteria were A 24 / 28, B 3 / 0 and C 23 / 0. A is the current validator
on common inputs. Only three archival model responses were available.
C was selected by the owner. Experiment 2 recovered Apartment 02 in
both modes and Floor 06 sheet 14 with paths. C2 added 25 compatible
pairs with paths and 24 without, no labeled incompatible pairs and
two ungraded HSL 07 pairs. It preserved the 14 correct and 28 rejected
alternatives and recovered three shelf pairs from pixels. All 69 synthetic
checks passed in both modes after revising support and arrow checks and
testing both rail ends. C2 supplies the fourth observation in the
accepted assembly design. Integrated locally, fresh acceptance pending.
Retest sheet 14 raster and ambiguous repeated dividers on independent drawings.
See membership-8/input-8.1/structural-continuity/second/report.md.

[P1, Membership 8.3–8.7 integrated in 15.1, live acceptance pending] The owner
accepted assembly with all four criteria after the final offline replay.
[verified locally] The working candidate computes all four observations
from source evidence before the single request. Comparison with the
frozen decisions covered all 1,410 Q/X pairs on 22 inventories in each
mode. Confirming scripted answers preserved the component memberships
and directed owners. An explicit refusal still cannot act as a link.
The accepted joint rules remain provisional until model verification.
See membership-8/input-8.1/joint-membership/integration/report.md.
[P1 local experiment verified, 15.1 QA partial] Floor 06 f7297302 spent
11.824 s on preparation and 3.598 s on evaluation. A failed run cannot
establish end-to-end latency. Preserve the 1.5 and 7.1
source reuse and selective ruler rendering in the candidate. On eight
Floor 06 inventories local native Membership preparation and assembly
fell from 25.91 to 12.02 s median. All 22 inventories matched in
each mode, including the order of registered sources. The two original
loaded adapter timings are not a QA delta. Confirm elapsed time, memory,
model verdicts and audit persistence under normal load when approved.
Keep calibrated bitmap extraction and the two-page gray cache for now.
Retest variation in bitmap symbol tracing on HSL 07 and an independent
drawing before optimizing that path. See the private
membership-8/input-8.1/joint-membership/optimization/report.md.
[P2 pending verification] For the four native sheet 8 inputs, the exact
coordinate check differs by up to 5.20 px between RGB and monochrome
rasters. No changed decisions. Retest contact stability near the matching
tolerance on independent drawings before changing the rendering path.
[verified, 4ff68003] The deployed joint route includes the instructions,
block 7 signals and generic graph rules. The four accepted localized
evidence algorithms and joint physical checks were absent there. The 22
queue fixtures used explicit exclusions. The three adapter fixtures used
scripted solo views. Neither reproduced the physical comparison ledger.
In a synthetic check against the deployed schema and resolver a dimension
statement labeled Structural Continuity passed without a joint. Two
paraphrases of the same measurements under different criteria passed as
combined evidence. Measure independence against the underlying facts.
Compare each issued pair with the frozen criterion outputs, directed
support and joint grouping before claiming parity. Track native and
raster paths separately. See the private schema-8.2/report.md audit.
Replayed 1,410 pairs on 22 inventories.
Any signal as identity connected 64 incompatible pairs. Scoped groups,
one parallel expansion and attaching sources whose targets already form
one group covered 178/243 compatible pairs, zero known incompatible and
152 ungraded. The owner approved the second offline comparison. Recovered
35/37 multi-target associations and 24/28 dimension-only comparisons.
Total 237/243 compatible with paths, 0/323 labeled incompatible, 236
ungraded including 92 additions. Preserved all 178 earlier positives.
Held out eight suspect wall pairings. 26/28 synthetic controls passed.
The owner approved the final offline replay. All four Floor 06 sheet 7
misses recovered with localized inset and opposed end evidence. Native
241/243 compatible, 0/323 incompatible, 243 connected ungraded. The
two shared layouts remain sources. Without paths and projection triples
201/243, 0/323, with the TV Unit trio still missing. Both prior synthetic
false merges now require review, as do two positive twins. All 25 extra
checks passed, including five early copy links prevented before grouping.
Identical outer dimensions alone cannot decide identity. Agent suggests
checking five HSL 07 cases in the primary
Membership pass. Six review questions affect 10 previously automatic
ungraded connections. Retain the audit of the earlier 33 technical
observations and the 17 induced sheet 7 pairs before acceptance.
See membership-8/input-8.1/joint-membership/second/report.md and
membership-8/input-8.1/joint-membership/final/report.md.
The 16 synthetic status cases passed. Of 74 historic standalone labels on
two Floor 06 runs, 58 have a compatible peer in the provisional key.
Keep standalone assessment and ownership in the same pass. Preserve
three final statuses, Review Required for material ambiguity, coverage
checks and transitivity of proven identity links. Retest on independent
drawings before runtime acceptance.
See membership-8/input-8.1/joint-membership/report.md.
Legacy batch expansion admitted a view on dimension score 40 alone in a
synthetic anchored case. The drawing review covered TV Unit f9692fb4
views 3/4/9 and Floor 06 a24b279f sheet 3. Retest model use of shared
sources, note scope, conflicts and justified
solo views. See Stage II in the existing private Membership design.
The 8.1 prompt was accepted for integration. These findings describe the
pre-integration studies.

[8.8, integrated, fresh acceptance blocked below] The owner accepted the decisions in
membership-8/input-8.1/membership-design.md under 8.8.
One decision per Q/X with evidence, scoped attachments and annotations,
one accounting per island and focused Review Required questions.
Derive provisional items in Python from the decisions to
avoid duplicate group lists. Preserve solo and shared-only items.
Keep coverage errors distinct from negative results.

[8.2 history, first live comparison failed acceptance] See
membership-8/schema-8.2/report.md. Anthropic rejected the initial compact
grammar. The owner approved one additional TV Unit request for the
revised grouped form. Six completed calls, 285/285 pair IDs per form,
zero complete Membership decisions on three inventories per form.
Ordinary covered 52/55 positives and joined 18/52 negatives through two
sheet 13 merges. It returned no Floor 06 statuses or criterion evidence.
Grouped covered 3/55 with zero false joins, marking all 279 Floor 06
pairs insufficient. Both joined the TV trio and mishandled its render.
No completion reached 6,144 tokens. All six answers were archived locally.
Agent recommends retaining individual verdicts as the control, requiring
scoped evidence for positive and conflicting decisions, and testing full
island and annotation accounting and contradictions. No new calls approved.
Owner requests per-run token reporting. Keep provider usage separate
from local estimates. Floor 06 B had 2,556 OCR headers for 330 scopes.
The 15.0 replay uses the existing 6.3 grouping. B kept all 9,790 source
records and 330 headers, with exact aliases recorded in Python.
For the integrated block compare the primary call against both former calls
(13.687 s and 12.099 s total per run). Report verification time and
end-to-end Detection separately.

[8.1–8.8, history, Detection 15.2 failed live acceptance]
Owner closed Standalone, Unrelated and Review Required for integration.
Use routing B, measured neighborhood, projection support B, documentary
review evidence and source consistency C. Keep the 14.13 checkpoint.
[verified] Floor 06 8f1692b5 on 7340840 failed before Registry and File
Review. Python fixed 19 pairs. Haiku answered 75/75 but returned zero
of 66 OPEN island actions and no ownership or note rows. The wire schema
accepted the empty arrays. The call ended normally at 2,756 of 16,112
output tokens. 8.8 blocked 60 missing final statuses, including six
Product Views. Six additional OPEN islands gained Member from pairs.
All three missing notes were among the 66. Reconciliation C was never
reached. Archive read-back and local replay confirmed all 69 errors.
Owner approved mandatory OPEN IDs in 8.2 and a local live model trial
on 8f1692b5. [verified] Two schemas with ID keys exceeded the provider
grammar limit before inference. The third enforced one letter per
decision. Haiku produced 75 insufficient_evidence and 66 conditional
standalone codes with only one reason. The unchanged 8.8 gate accepted
92/94 comparisons and 21/87 statuses. Reject this format.
Local replacement requires the literal IDs with each verdict and the
conditional explanation in the same island record. Keep 8.8 strict
and never infer Unrelated or Review from absence. [verified] 22 saved
controls and two previous Floor 06 replies retained their results.
All 489 negative controls blocked. [verified] The owner authorized
one additional request for the inline format on 8f1692b5. The API
rejected the schema with HTTP 400, "Schema is too complex." No model
answer reached 8.8. Coverage is unknown. No retry or deployment.
Reject this candidate. The approved 15.3 experiment below retains fixed
record fields with Python validation and a narrower worklist.
Private evidence in membership-8/schema-8.2/validation-8.2/required-ids/.
On fresh Floor 06 and TV Unit runs verify complete original Q/X and
island coverage, actual owners and counts, useful review questions,
one request, private archive read-back, File Review and elapsed time.
See DETECTION_BENCHMARK.md for the controls and outstanding gaps.
Block 9 requires separate approval.

[Detection 15.3 Membership, P1 active, staging live acceptance failed]
[verified] Floor 06 e4553e1c on 03e02b6 stopped before Registry.
Haiku returned 90/90 OPEN rows, but every COMPARE used an empty
insufficient_evidence (84/84). Q029 lacked its required VERIFY reason.
All 36 SOURCE dispositions were missing, including five note IDs.
Coverage was 115/116 pairs and 52/89 island statuses, with zero pending.
See the Floor 06 incident entry in DETECTION_BENCHMARK.md.

Owner decision. Use exactly Member, Unrelated and Need Review for
islands. This supersedes the earlier status vocabulary. Preserve the
single-view product scenario and account for every Q, X and source.
Prevent a blanket transfer of undecided comparisons to review.

[verified offline, P1 active] The owner requires mechanical verification
of the final Haiku request before interpreting any model experiment.
In the local candidate the 8.1 captions preserve Role, overview scope
covers open tasks and the 6.4 page order is restored. Check the exact
request digest before streaming. Use the final serialized request,
original IDs, evidence and benchmark on every replay. On 22 controls
and three Floor 06 reconstructions the SDK body matched the verified
envelope. Keep the distinction between assigned source metadata and
physical ground truth.

[verified live, P1 active] A separately approved single call on e4553e1c
used the checked d2a7423 envelope with low effort. No retries or deployment.
90/90 IDs, 84/84 COMPARE without observations, no accepted additions.
Q043 and Q050 missed. 8.8 failed at 115/116 pairs and 42/89 statuses.
No SOLO or SOURCE task was resolved. The normal adapter reproduced the
coverage from the same answer. That control used the earlier 15.3
prompt and schema, which allowed insufficient_evidence with no
observations on COMPARE. Only B/C used the observation contract then.

[retest] Both authorized e4553e1c observation requests were consumed.
B missed one SOLO and one SOURCE. C hit the output budget without text.
Neither request specified staging's low effort. Do not infer an effort
effect or accept quality from those calls. The owner deferred effort
experiments until delivery is verified. No further paid call or release
is authorized. Retain the final HTTP envelope check on each experiment.

[verified offline, integrated locally] The owner approved the full B/C
contract. The routed prompt, schema, resolver and HTTP receipt now use
the same observation format and mandatory SOLO and SOURCE rows. The
fingerprint header directs measurement citations to the issued pair.
Keep the neutral no_direct_link distinct from incompatible and preserve
scoped review as an explicit decision. All 22 controlled assemblies and
137 individual omission checks passed. These controls do not establish
the quality of new model decisions.

[verified live, P1 active] One further approved low-effort call used the
integrated contract on the reconstructed e4553e1c case. Every issued ID
returned, with an additional FIXED ID in sources. The ordinary adapter
and resolver both rejected the response. 116 answered comparisons,
76 of 89 statuses, no pending, zero new accepted links. Q043 and Q050
remained unconnected. Four proposed cross-partition joins were blocked.
Keep delivery and rejection checks. No acceptance or deployment.
See the integrated contract entry in DETECTION_BENCHMARK.md.

[verified offline, P1 active] Owner requested a facts-only replay of
the last Haiku answer. The experiment kept five of 14 proposals with
two directions corrected and added Q029, Q043 and Q050. The same
eight pair decisions were available from Python evidence alone.
The graph connected 28/28 compatible and 0/24 incompatible controls
on this case. 64 comparisons remain ungraded. No 8.8 acceptance.
The original SOURCE ledger left two bad anchors and one extra ID.
Independent conservative selection left 17 SOURCE findings without
a proven owner or exclusion. See the facts replay benchmark.

[verified offline, diagnosis complete, P1 acceptance still active]
Owner paused tuning for an end-to-end review. Across two archived
responses to the same 90 pair rows, no positive verdict occurred on
the 64 rows without registered intervals. On the latest reply eight
combined verdicts lacked a second criterion. Two valid group attachments
on sheet 7 failed despite the observed registered spans. Six directed
source references were retained locally without explicit transmission
as directed uses. Earlier errors prevented final scope reconciliation.
See the end-to-end Membership diagnosis in DETECTION_BENCHMARK.md.

[pending, P1, proposal] Preserve title field provenance. Distinguish
PDF labels and drawing names from proven sheet numbers. Verify the
13 structured fields against the printed headings and other formats.
Keep original OCR and never infer product identity from a label alone.

[verified, P1 retest] Owner requested the Floor 06 no-hints experiment.
One new low-effort reply recovered both sheet 7 controls and used all
four criteria. The known negative connections stayed at zero. 8.8
regressed from 76 to 59 statuses as more SOURCE entries claimed
membership without a usable owner. See the no-hints benchmark.
Retest on other documents before attributing the change to any one
field or adopting the input change. No release or new paid call.

[historical 15.4, P1, Membership 8.2 JSON Schema, superseded by 16.0] The owner approved the block 8
architecture, 8.1 input and worklist, five observation tasks and the
English prompt for integration in
benchmarks/detection/membership-8/input-8.1/membership-prompt-8.2.md.
The owner approved the fixed answers and issues format for experiment.
The offline schema and first report are in
benchmarks/detection/membership-8/schema-8.2/observations-8.2/.
The former provider decision schema is now private to Python.
Use one primary request organized by sheet and source, one explicit
result for each open Q/X and observation types appropriate to the
participants. Python assembles items, ownership and final statuses.
The first offline replay recovered the 28 graded compatible links in
both provisional graphs. Neither archived reply passed the worklist
or 8.8. Ownership experiment 2 reviewed 20 distinct missing sources
on the drawings. See observations-8.2/ownership-2/report.md. The
diagnostic recovered 4 of 17 and 8 of 18 dispositions, including
three document context cases in the second reply. Both still fail.
Ownership experiment 3 supports one N33 corner with two runs on Floor 06.
In both offline replays four uses went to N33, including the schedule
once, and the local instruction went to N27. See
observations-8.2/ownership-3/report.md. Pending owner acceptance and
independent testing. 8.8 still fails with eight and five gaps.
Ownership experiment 4 recovered 3.6, 3.13, 4.2 and the rear region of
3.3. The historic run left its foreground unresolved. The owner has
since confirmed both uses when N26 is split. That run still verified only
four of five uses on one drawing.
See observations-8.2/ownership-4/report.md. 8.8 fails at 85 and 88
of 89. Retest the other gaps with hints (3.2, 3.7, 5.3 and 13.8).
Next proposal, test 11.2 paired section proof before issuing tasks.
An omitted issued task stays a processing gap. Review requires a
grounded ambiguity and an explicit consequence, with no target count.
Retest measured 7.6 triples and paired cut markers across documents.
The visual probe and English text checks are exploratory. Test the
remaining region, technical detail and multi-owner findings using
the approved observation format. Check the 11 missing alternative
assessments and extra or missing task IDs without manufacturing answers.
Provider acceptance, actual output budget and quality are unverified.
Give each source-to-owner use one authoritative
representation. Reconcile directed pairs with SOURCE status and prevent
a photo from becoming a technical identity. Check the frozen-group
rule across documents.
Preserve directed evidence, including the six out-of-queue pointers,
and test owner views against a concrete region, feature or reference.
Separate document observations from graph proof strength and final statuses.
Retain existing coverage checks and verify Registry handoff only after
8.8 passes.

[historical, P1, Detection 16.0 local build, 1 Jan 2027]
Rebuild block 8 Membership from the accepted 14.13 boundary at 7.10.
The local candidate on codex/detection-16-0 starts at ed5fcc3. The 15.4
graph, routing and observation response remain offline comparison controls.
The common A/C contract is integrated. See the [offline replay](DETECTION_BENCHMARK.md).
The following 16.0 contract superseded the 15.x instructions for the A/C control.
A sole technical view is a Member with a single_view_ids entry. Keep
Unrelated and Need Review distinct. Material questions may coexist with
confirmed uses. Send one basis for the whole pair and only extra island
witnesses in refs. 22 additional frozen inventories and two SDK controls
passed mechanically. See the full live comparison below for diagnostic grades.
[historical failure, P1, 1 Jan 2027] Both original Floor 06 attempts failed with
HTTP 400. The SDK sent one verified body per arm. No model output, usage
or 8.8 result. See [receipts and diagnosis](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-ac-live.md).
[verified keyed-schema failure, P1, 8.2, 1 Jan 2027] A separate, owner-approved
[one-request check](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/schema-probe/live.error.json)
reproduced HTTP 400 with the unchanged output_config and no drawings.
The compiled grammar is too large.
[verified, missed the goal] A second owner-approved text-only request
removed only the two ID enumerations from the provider schema while
retaining all 116 required keys and full Python validation. Identical
HTTP 400. Keep the [failed variant](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-ac-live.md#id-enum-removal-with-all-116-required-keys)
isolated.
[completed diagnostic, P1, 1 Jan 2027] The owner-approved [one-key control](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-ac-live.md#one-required-pair-control)
was accepted with HTTP 200 after removing the other 115 properties and
requirements. No other request changes. The 32-token cap tested admission
only.
[verified, 8.2 array approved, 1 Jan 2027] The [array test](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-ac-live.md#decision-array-with-pair_id)
passed provider admission with HTTP 200 on one minimal text-only request.
Both Floor 06 arms use the accepted output_config. Validation of ID
domains and coverage remains in Python. The two original A/C requests
and four separate probes exhaust the scoped approvals.
[completed comparison, P1, 1 Jan 2027] A separate owner authorization
covered the [full array trial](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-array-live/report.md). One logged call per arm,
no retries or deployment. Both returned 116/116 unique issued IDs.
[verified, original array trial] Both failed 8.8. Preserve the array checks. Trace the
missing source decisions (A still 25 after diagnostic ID lookup, C 30),
zero supporting uses, Q018 verdict/basis conflict and Q086 cross-option
link. A valid 8.8 result and physical acceptance remain open. No arm
selected. The two authorized calls are exhausted.
[completed diagnostic, P1] [Nine-pair offline review](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-array-live/pair-review.html) of the
two saved answers. No inference. Use Q023 and Q028 to check combined
evidence, Q054 for a third view and Q019 for directed support.
[completed diagnostic, P1] [8.1 prompt and input wording review](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-array-live/prompt-review.md).
Seven image exclusions in A cited technical identity. C reused one
basis for all 26 cross-sheet decisions. No causal effect measured.
[completed offline, P1, 8.1, 1 Jan 2027] The owner requested the
[revised prompt and input instructions](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/prompt-revision/report.md).
Clarify directed support, verified dimensions, alternative explanations,
plan witnesses, optional observations and the basis of a refusal.
Both schema hashes and all queue rows were preserved. The previous
live requests match after undoing only the reviewed instructions.
[verified, P1, 1 Jan 2027] [Revised 8.1 and short IDs, live A/C](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/overview-ids/live/report.md).
One logged attempt per arm, no retries or deployment. A returned 116/116
no_direct_link, zero items, one review covering four sources, and 85
unaccounted sources. A failed 8.8. Diagnostic A+B 0/13. C lost the
connection before HTTP response headers. Usage and quality unknown.
[completed diagnostic, P1] Owner requested the [11.x comparison](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/comparison-11/report.md).
Recounted five 11.17 runs and compared the 11.21 technical task with
14.13 and revised A. Old primary grouping varied from 0 to 79 matched
technical pairs. Dimension recovery and focused calls could restore
groups. Both 14.13 large inputs also produced only one proposal.
[historical 16.0, P1] The 16.0 physical acceptance test failed. The owner paused calls for diagnosis.
Both attempts are exhausted. The latest C transport failure is unscored.
A missed Q023, Q028, Q053 despite its own shelving observation, Q019
support and the Q054 plan witness. A's verdicts preclude all 12 multi-view
reference items. N41B needs one physical set and two separate options.
The current flat technical group fails connectivity without a cross-option
link. Discuss this distinction before changing the contract.
[active, P1, Detection 16.1 Membership, 1 Jan 2027] The owner authorized
local implementation and paid experiments until an acceptable assembly,
preserving useful work from 1 through 7 and the earlier Membership tests.
[Verified Floor 06 evidence](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-1/report.md) on frozen e4553e1c. Two
independent technical answers and two independent residual ownership
answers produce the same 13 complete physical items after Python checks.
One group for the coordinated N26 set. Preserve two options within N41B.
The historical 16.0 and 15.4 controls remain available.
[Verified, 1 January] Isolated QA deployed 22fd208. The wrapper and
Railway matched. Both release gates and 11 local browser suites passed.
[Active, P1] Fresh [Floor 06 staging run a0d461c8](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-1/staging/report.md)
failed before File Review. Ownership supplied all 28 sources, but the
schema admitted unrelated source 1.1 with owner I01 and region whole.
Python stopped at owned_exclusion. Require coherent exclusions on the
wire and preserve the strict validator. Recheck technical omissions and
conflicting dispositions from the separate partial OCR diagnostic.
The separate local run with complete OCR failed at unresolved_partition
Q110 on the sheet 13 options before Ownership. Verify both options
inside N41B. Repeat the physical check through File Review. No production approval.
[Active, P1, Detection 16.2] Owner approved scoped review and isolated staging.
Preserve independent groups while holding the disputed source or partition
for review. Verify both fresh N27 splits against the shared plan. See the
[raw groups](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-1/staging/raw-groups.json).
[Verified locally](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-2/report.md) The two previous errors now yield scoped questions.
Both paid control pairs on e4553e1c matched the complete 13-item key.
The staging replay accounts for 88 sources and 136 pairs. The separate
technical-only replay never had an ownership response.
[Verified, isolated QA](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-2/release.json) Detection 16.2 at 0c25846
passed both release gates. Cloudflare Pages QA and Railway QA served the
same revision. The sign-in smoke test passed. Health recovered after a
transient HTTP 502 on cutover. Main stayed at fb86692.
[Verified, P1] [Fresh staging run fdfc8c47](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-2/staging/report.md)
reached File Review on 0c25846 with 16 cards. N27 kept the instruction and
N41B separated both options. Isolation worked, physical completeness failed.
[Active, P1] [Local block 8 candidate](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-2/staging/strong8/report.md).
The original 4/27 Ownership shortfall repeated on the first inventory.
Only two of 22 remaining targets received responses, both exclusions.
The second inventory returned all 22. Explicit count instructions failed
to ensure coverage. Proposed next test, subject to owner decision, is to
require one disposition per issued target without losing shared uses.
Preserve valid answers and scoped review on partial replies.
[Active, P1] N26 split into four groups. A section misclassified as a product
view suppressed the measured set. The local subset test recovered both
references and the B-B caption. Haiku still proposed one and three cards
in separate focused trials. Local full-input calls now kept both portions,
two plans and two cuts under one item twice. No false standalone plan or
section. The first still missed illustrations and the edge detail. Retest
the two-owner interpretation, independent products and shared sources.
[Verified, P1] [Fresh staging run 7005e801](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-2/staging/second-run.md)
on the same PDF and build recovered 13 groups, N26 as one set, 38/38
technical sources and 28/28 supporting uses. Ownership answered 27/27.
The earlier 4/27 failure remains open. No 8.8 questions were raised.
[Active, P1] Check unsupported partitions and whole generic legend assignments.
The A-A pointer plus two registered spans was present in all four inputs.
One focused trial recovered N31 but split N26 and N41B. Prompt alone failed.
Gate option splits on independent evidence and verify nested sources
irrespective of preliminary type. Do not exclude all title-block content.
The N31 elevation boundary moved by five pixels. Replaying that edge alone
reversed the layout barrier. Q051 then required false alternatives.
N33, NT35 and N51 received title-block fragments in published uses.
[Verified locally, retest] The two full inputs kept N31 together and the
N33 schedule attached. The second excluded all three repeated legends.
N41B preserved both triples twice. In the first case a local recovery added
after observing the model proposal reunited two single-option groups.
One question remains on N41B in the first run and N26 in the second.
Require independent controls before accepting these changes.
[Verified locally, P1] Changing only the sheet 3 OCR caption from
DRAWING NAME to its Russian equivalent disabled coordinated-set detection
on both inputs despite unchanged stamp_match, pointers and dimensions.
The plan became eligible as a product twice and the cut once.
[Verified locally, 16.3] Require the registered mark in the title block
when the English heading is unavailable. Both inputs kept their measured
sets, cuts and complementary links after Russian and Hebrew substitutions.
Retest on independent layouts. Removing one shared photo citation
also disabled the recovery of two separate option groups in the first
response. The 16.3 repeat reproduced this omission. Ownership subsequently
confirmed the whole photograph for both views. Recheck the same layout
proof with the validated shared use at 9.1. Retain the single product
question and the independent-product negative controls. See the
[Python sensitivity checks](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-2/staging/strong8/report.md#python-sensitivity-checks).
[Pending, P2] Review Naming for N29 (Glass partition) and N29B (N298).
Both recurred in edb9d79a despite correct Membership. Include the N26
set named Display cabinet. Keep membership and naming scores separate.
[Pending, P2] Investigate the recurring separate Workers Builds error and
QA switch-over 502. Check provider logs before proposing infrastructure changes.
[Active, P1] Owner requested the physical benchmark review before block 8
generalization. [Five verified files and 36 working positions](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/physical-reference/README.md).
[Completed, P1, owner decisions] Accept N26 together or split. Require
the shared render for the set or both recipients. Accept N57 together or
partitioned into real components, retaining shared plan uses. Prefer one
TV Unit set with its floor shelf. A separate shelf card is also valid.
Keep one grade per reference position. No automatic EX for a permitted split.
[Active, P1] Check role mapping, local recipients and the accepted splits.
On Floor 07 count 32 physical depictions and keep the N57 chain as dimensions.
Apartment needs four shared technical regions and three locators across
05/06 and 08/09. Map TV Unit base and supporting evidence and scope the
Adda sheet 1 notes. Freeze per-position omissions
and compare roles against each inventory before scoring. The 22 archived
inventory controls are offline transfer checks only.
[Pending, P1] Owner acceptance and a fresh upstream control on a different
document with its own physical map. Proposed study after reference signoff.
Compare the current candidate and revised Python on both Floor 06 inventories,
Floor 07 lookalike kitchens, Apartment 02 and 07, TV Unit and Adda_2. Reserve the Silver Park joinery PDF outside this set
for a final blind evaluation. Freeze physical boundaries and owners before
scoring. Vary IDs, language, native text availability, layout, orientation,
scale, common photos and type labels independently. Include both true
alternatives and separate lookalikes. Record per-rule gains and new errors
alongside the 8.8 dashboard and review counts. Keep the proposed full vs
compact input ablation deferred. No claim about an isolated causal factor.
[Pending, P1] Extend the staged model contract for different technical
portions of one island and independent instructions embedded within an
already assigned technical view. Test with the existing 16.0 projection
controls. Test the owner-approved split uses of the N26 render at 8.6.
[Pending, P2] Recheck measurement and feature wording in brief model
rationales against the original facts. Do not transfer generated prose
as a dimensional fact. Preserve the independent logging and gate records.
[Owner approved, P1] Keep 8.8 immutable. Membership Verification has three
stages. 9.1 Coverage & Conflict Detection checks all items and islands,
including unflagged conflicts. 9.2 Targeted Resolution asks Haiku only about
disputed uses or groups, once. 9.3 Final Membership validates affected items
and references. No recursive review. Compare 8.8 to 9.3 including regressions.
The earlier nine-stage proposal is superseded. The owner requested an isolated staging trial of both blocks together.
[Verified locally, partial] [Saved-input experiment](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-2/staging/review-probe/report.md).
fdfc8c47 retained 20 of 24 pending islands and an unresolved N26 set.
7005e801 released three incorrect title-block uses and held N31 options.
Both clean controls were unchanged. The model returned all 29 rows with
the array schema after an HTTP 400 for the per-source keyed schema.
[Pending, P1] Retest on independent documents. Preserve N41B options and
the genuine N33 schedule. Verify real joins and split ownership on unseen inputs. A synthetic join
checks that group references, notes and evidence move together in 16.3.
[Completed, P1, trial only] [Detection 16.3 isolated QA trial](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-3/report.md).
[Verified, delivery] [Staging receipt](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-3/release.json). Cloudflare Pages
QA and Railway QA served 9178291. Both gates passed for both branches.
The three approved verification stages now feed Registry in the QA profile.
[Verified, P1] A fresh Haiku response on the first inventory held both
local elevations as a question. The first candidate lost N33 and leaked
three sources to N27. Withhold this candidate. The revised draft needs
an independently marked schedule and multiple registered spans covering
the contested sheet. Require a directed reference for foreign ownership.
Keep ambiguous boundaries visible. Retest incomplete and independent sets.
The first two saved-input tests retained 13 cards each. Verification
restored 19 of 20 affected uses in the first input without moving
uncontested evidence. The incomplete plan fragment remains open.
The second kept its complete physical evidence. One item question per
input. All six saved-input results including the repeats kept 13 cards.
Five retained a question. The held product returned without cross-sheet
leaks. The late shared use restored the single N41B on the repeat.
The two controls with no actionable questions skipped the verification call.
Local Chrome showed 13 distinct rows for both inputs and a verification
timeout. Three archived incidents and five optional failures were tested.
[Verified on staging, provisional physical score] edb9d79a reached File Review.
13/13 positions, TV 38/38, SE 28/28, zero wrong owners or extras.
The 8.8 output survived unchanged. All 97 sources and 13 groups were
checked. No 9.2 call. The 115 issued comparisons were accounted for.
[Verified, P1, missed goal] [Four live 16.3 runs](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-3/four-runs.md).
Floor 06 repeated with a false N41B split. Floor 07 omitted N76B.
Apartment missed 04, split 02 and 07, and merged 05/06 and 08/09.
All four retained the same visual groups after verification. Seven
apartment notes changed scope. Complete accounting missed product errors.
[Verified, staging delivery] [16.4 report](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-4/report.md) and [receipt](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-4/release.json). Both QA endpoints served 288a9e0. Keep physical acceptance open. Fresh local calls produced 13/9/11 cards. A 26-zone schema was rejected without images. Batching at 12 retained all zones, with no HTTP 400 in the final three runs.
[Completed, P1, owner-requested evaluation] [Three signed-in staging runs, 288a9e0](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-4/three-runs.md).
All 32 cards matched the stored groups. Provisional physical A+B 13/13,
9/9 and 3/11. Initial OCR saved 57.9 seconds across three documents.
Membership took 13.9 seconds longer and used 3.0 times the input tokens.
One run per PDF cannot establish repeatability. Retest the two floor text
reconstructions before attributing any change to exact prompt content.
[Completed, P1, owner-requested analysis] [16.4 architecture, loss review and proposed checks](/Users/qb/Documents/ChatGPT/Costerly/DETECTION_16_4_MEMBERSHIP_AND_LOSSES_RU.md).
[Aggregate controls](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-4/architecture-audit.json).
The implementation proposals below remain pending owner approval.
[Completed, P1, owner-requested diagnosis] [D, Verification and Shared Source Ownership](/Users/qb/Documents/ChatGPT/Costerly/DETECTION_16_4_SHARED_SOURCE_OWNERSHIP_RU.md)
with [aggregate evidence](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-4/ownership-trace.json).
[Completed, P1, owner-requested diagnosis] [Four runs, dimensions, Adda, plan index and verification](/Users/qb/Documents/ChatGPT/Costerly/DETECTION_16_4_DIMENSIONS_AND_ADDA_RU.md)
with [160 pair observations and frozen controls](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-4/dimensions-adda-trace.json).
[Completed, P1, owner-requested follow-up] [16.5 decisions and open questions](/Users/qb/Documents/ChatGPT/Costerly/DETECTION_16_5_DISCUSSION_RU.md)
and [numeric and verification controls](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-4/verification-and-m-controls.json).
[Verified follow-up] [Annotated plans and label expansion](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-4/plan-and-stamp-controls.json).
[Verified follow-up] [9.2 questions and replies](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-4/verification-model-trace.json).
[Active, P1, owner approved for isolated staging] Detection 16.5 covers the full-sheet
classification, general plan evidence under D and shared source work through
8.8 described below. Keep the existing block 9 running unchanged. Defer all
block 9 changes to the next iteration. Compare the 8.8 draft and actual
final assignments separately on both versions. Live recognition, physical
acceptance and repeatability need their own evidence.
[Completed, owner-requested collaboration rule] Before acting on a
dictated message, summarize all questions, tasks, constraints and deferrals
for the owner, then address them in order. See the project manifesto.
[Active, P1, owner approved] Include complete selected OCR in Membership and
Verification in Detection 16.4 on isolated staging. The change removes
length priority, character truncation, heading suppression by substring and
count, the fallback number cap and the 2–100 character and upper-quarter
restrictions on page text. Keep the actual request capacity checks.
The Apartment probe found a remaining gap for damaged or numeric marks
without letters. Preserve their location and original readings as possible
identifiers separately from normalized spans. Supply each mark with its
local caption and coordinates, retaining the original fact IDs. Confirm
coverage on the wire.
See DETECTION_BENCHMARK.md for the offline checks on four archived runs.
[Verified locally, 16.4] All 286 sources and 261 comparisons were included.
The retained inputs yielded 13/9/11 cards for Floor 06, Floor 07 and
Apartment after handling disputed shared technical portions in 9.2.
Retest physical ownership, region placement and repeatability on fresh
runs before accepting the new path. Card counts are not grades.
Resolve the mismatch between the three archived floor technical task text
hashes and the local reconstruction before using those replays for exact
comparisons. Three fresh local runs measured request volume and timing.
Four archived inputs retained all 14,800 selected text references with
repeated uses counted. Verify repeatability and grade the complete
physical evidence before acceptance.
[Completed, P1, owner-requested explanation] [Initial Hebrew OCR and text selection](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/ocr-nine-sheets/postprocessing/hebrew-comparison.csv). Reproduced the 7.2 excerpt cutoff. See DETECTION_BENCHMARK.md for the distinction between OCR and excerpt loss.
[Completed, P1, owner-requested diagnosis] Checked RapidOCR's pinned decoder
and raw text on the four saved runs. The recognizer has no Hebrew alphabet.
The separate measurement-only admission rule is intentional. See
DETECTION_BENCHMARK.md for the Latin control and the numeric false reading.
[Completed, P1, owner-requested assessment] [Apartment Hebrew, pages 7, 8 and 11](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/ocr-nine-sheets/postprocessing/apartment-hebrew.md).
[Verified locally, partial] The nine-sheet controls yielded 680/820 dimension fields and 240/318 drawing text fields. Google was unavailable on Floor 06 pages 5 and 7. Check mixed codes separately. Apartment still has 51/66 Hebrew drawing fields and 0/9 complete marks. Keep the larger OCR task deferred until after Membership.
[Verified on staging, missed goal] Nine frozen sheets gave 655/820 dimension
and 261/318 drawing text matches. Apartment Hebrew 50/66, mixed marks 0/9.
Keep raw recognition distinct from full positional text delivery.
[Verified, 16.4] Of 269 correct raw drawing text fields, six turned
into mismatches and two went missing. Trace those eight selection
decisions independently of the mixed-code problem (0/9 before and after).
[Active, P1, owner approved] Improve recognition of damaged and conflicting
item marks and captions in Detection 16.4 using the existing
localized reread path. Retain both readings and evaluate exact code, full
caption and correct spatial binding on the frozen reference. Check Hebrew
words and mixed item marks separately, including the short prefixes.
Include a check for labels mistaken for digits before accepting numerical
readings. Any proposed extra Hebrew reader needs a Hebrew-capable vocabulary.
Retain a separate test of available evidence and text delivered to Membership.
[Deferred, P1, owner request] Revisit broader technical notes and material
legend transcription after Membership and Verification.
[Completed, P1, owner-requested assessment] [Non-dimension text recovery](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/ocr-nine-sheets/postprocessing/text-fields.csv).
265/318 drawing text fields matched after selection, including 84/101 notes.
Only 44/170 material legend fields matched. The score measures local text
availability and requires all words in a field from the same provider.
[Completed, P1, owner-requested benchmark] [Nine-sheet OCR baseline](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/ocr-nine-sheets/README.md).
Compare the same pages before postprocessing, with dimensions first, title
blocks and the remaining left column separate. All four archived runs replayed.
Use these cases for the pending dimension checks below. OCR quality remains partial.
[Completed, P1] [Postprocessing comparison on the same 820 labels](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/ocr-nine-sheets/postprocessing/README.md).
The 163 remaining gaps include 149 on N76B and one newly lost reading on Apartment p7. Keep the reconciliation task below open.
[Completed, P1, owner-requested review] [N76B overlay](/Users/qb/Documents/ChatGPT/Costerly/output/pdf/detection-16-3-ocr-n76b.pdf). One duplicate PDF paint explains one of the 149 recorded gaps. Use 148 unique gaps on N76B for visual review. Frozen counts remain reproducible.
[Completed, P1, owner-requested review] [Overlay of all 14 remaining gaps outside N76B](/Users/qb/Documents/ChatGPT/Costerly/output/pdf/detection-16-3-ocr-14-dimensions.pdf). Verified 6 missing and 8 incorrect or merged labels across three sheets.
[Completed, P1, owner-requested inspection] [16.3 preparation audit](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-3/preparation/audit.html).
See DETECTION_BENCHMARK.md for the nine-sheet scope, limits and repeat.
Original storage passed. Preparation acceptance remains partial.
[Deferred, P1, owner request] Revisit difficult dimensions during verification
when OCR recovery work resumes. No implementation or live calls requested now.
- Evaluate a focused model review of dense, repetitive structures such as
  partitions and shelving when tick marks, geometry and individual readings
  do not resolve the chain. Use the original crop, adjacent structure and
  available Python evidence. Distinguish merged digits from separate values.
  Check cases where filtering rejects an otherwise supported level mark.
- Use the two overlays above as regression cases. Cover both N76B chains,
  the alternating 1 and 11 on Floor 06 p5, and the Apartment p7 level 90
  read by all three engines but excluded. Include the overlapping 2, 6, 2
  and the 3 read as 70 on Apartment p11. Check why 2620 mm survived unbound.
- Before normalization, reconcile text operations, overlapping numbers,
  direction markers and finish codes. Retest the 19 false entries and 30
  possible duplicates or shifts. Preserve genuine repeated dimensions and
  distinguish coincident duplicate paint. Measure recoveries, false additions
  and losses at the original locations on the nine sheets and independent
  drawings. The examples are test cases only.
- [Verified, 16.4] Raw 544/820, retained 655/820. Of 112 recovered
  matches, the selected source was native PDF text for 110 and chain
  resolution for two. Two long numeric rows overlap 75 and 74 N76B
  reference locations. The other eight sheets retained 616/632.
  Apartment p11 lost 190 after Mistral 190 and Google 1.90 each
  repeated its own reading. Keep this case alongside true decimals.
  [Proposed, P1] Test interval-level recovery and selection reversals
  separately. Score availability, correct view and final owner separately.
[Active, P1, owner approved] Detection 16.4, prevent a single Type,
Role or modifier error from hiding an ordered product. Scope is isolated
staging. Physical performance and repeatability require separate evidence.
- [Verified locally, partial] Floor 07 matched 32 physical depictions including N76B. Apartment 02, 04 and 07 are present. 05 and 06 have correct mark facts but their drawing sides are reversed. The 08/09 shared plan was withheld after overlapping boxes in 9.2. Keep these scoped questions open. Verify ownership against local printed marks, alignment and corroborating projections on independent inputs. Check shared note handling and presentation of open questions separately from the quantity flag. No fixed sheet, mark, language or side rules.
- [Verified on staging, partial] N76B and 04 returned despite no initial
  technical targets. Apartment sheets 3 to 5 lost plans inside title_block
  crops. Floor 07 retained title-strip content on N76 and N76B.
  [Active, P1, 16.5 boundary protection] Test separating mixed islands before administrative
  exclusion. Check preserved drawing portions and rejected pure stamps.
  [Verified, 16.4] Apartment 3.2, 4.2 and 5.2 retained plan readings
  inside the core. The printed 42 on 5.2 is outside the core. Include
  extension lines and labels before accepting an isolated plan region.
  [Verified, 16.4] All three Discovery rectangles were separate from the
  stamp table. Island Verification expanded them via linked_label by
  2.26 to 3.37 times in area. None was a 4.3 edit target. All three
  subsequently became title_block. The isolated edge label check attached
  the observed table to each view even with no vector connections.
  [Proposed, P1] Check for independent table and stamp structure before
  growing a view in block 4. Send ambiguous boundaries to 4.3. Retain
  real captions, useful schedules, extension lines and both source
  references. The lost-claim check in 9.1 is deferred with block 9.
- Keep original classification as a hint.
  Make every island visible before the item roster freezes. Use page and
  source evidence independent of the label to identify possible products.
  Supporting Evidence is a final relationship to one or more items. Check
  unrepresented positions even on sheets that already have a product.
- Compare identical saved inputs while varying Type or detail only. Cover
  N76B, Apartment 04 and 08, the detached N74 chain and repeated N33 plan.
  Preserve valid support, headings and shared regions. Measure missed and
  extra products, assignment, tokens and latency on independent drawings.
[Active, P1, owner request] Distinguish repeated Floor 06 tuning from layout,
routing and verification effects before resuming broader OCR work.
The physical comparisons for all four 16.3 runs are recorded above. The
7.2 cutoff was traced to text delivery. The Apartment routing and schema
probe is in DETECTION_BENCHMARK.md. Compare independent layouts before
attributing differences to tuning. Provider effects remain unknown.
[Verified, 16.4] 25/27 single-position single-sheet products were usable.
Within Apartment 3/5 such products were usable vs 0/2 continuations and
0/4 sharing technical drawings. All 34 first-call rows stayed on one sheet.
[Verified, independent layout] Adda 09eeb056 formed two multi-sheet
orders and assigned all six front, side and top views correctly. No hard
one-order-per-sheet rule. One run cannot measure the effect of the hints.
[Proposed, P1] Separate the document roster from sheet coverage in the
instructions. Compare this change and the impact of prelisted marks in
separate controls. Do not infer a causal effect from the three runs.
[Active, P1, owner approved] 8.3 Documentary Relations in 16.4.
Use 8.1 and 8.2 to record mark, caption and source for every order
before grouping. Check distinct positions against local evidence on a
shared drawing. Bind mark, caption and region to supporting facts. Preserve
explicit sets, variants and cross-sheet views. Reuse the existing technical
region handoff and allow evidence to correct the initial role. Test 04,
05/06 and 08/09 against the position map with 02, 07, N26, N41B and N57
as controls. The owner approved Type and Role as provisional signals in 16.4.
[Verified on staging, partial] D returned all 33 marks. Apartment 02 split,
05 and 06 lost all valid portions, 07 lost two elevations and 08/09 lost
the shared plan. The 03 elevation was incomplete before Membership.
[Active, P1, owner approved for 16.5] Reserve the existing floor_plan type
for the overall project, apartment, or floor layout. It commonly fills the
sheet, spans several connected rooms and locates distinct marked products.
These are supporting cues. A local installation relative to walls or
openings is architectural_plan. A product projection from above is top_view.
Use the same distinction in Discovery, verification and Classification.
Give block 3 the whole sheet, including 3.9, with target identities and
locations. Preserve island crops for downstream uses. Keep floor_plan as
Document Context with possible item links. Use it as a document index under
Documentary Relations (D). Include OCR callouts, comments and lists.
Account for orientation and location anywhere in the file. A plan filling
the sheet is important. Keep marks, installation locations and explicit
quantities distinct. Do not count a plan as a fifth independent criterion.
[Verified, 16.4] Three of eight floor_plan islands were general maps.
Five were technical views of products. The Apartment register recovered
10/11 codes. Removing page 2 from the register computation erased the
index. Neither floor generated a register in that path.
[Verified, 16.4] Ownership lists an overall floor map as an example of
unrelated context. Floor 07 source 2.2 was classified as unrelated in
9.2 despite the answer identifying kitchen locations. Apartment 2.2
remained open despite visible callouts. Floor 06 2.2 was already
unrelated when 9.1 ran.
[Verified, 16.4] The three maps already had floor_plan before final
Classification. The five extra floor_plan labels were assigned in 3.9
from separately scaled crops. The effect of supplying whole pages is untested.
[Active, P1, 16.5] Preserve an unreadable map as context. In 5 use
existing local rereading for disputed identifiers. In 6.4–6.5 retain
marks, endpoints, comments, lists, original coordinates and explicit counts.
Start with existing calls. Use relevant references in 8.3–8.4 for search,
then assign substantiated regions and instructions in 8.5–8.7. Revise the
overall floor map example in Ownership. One map entry cannot establish
an order, merge, deletion or quantity by itself. Test 3/3 maps and preserve
all five technical views, small details, large single-item drawings, a
small map, absent, repeated, rotated and conflicting marks. Check coverage
and cost of full-page 3.9 separately. No new M or pair selection rules.
[Deferred, P1, next iteration] Compare the extracted index in both
directions in 9.1. Supply local callouts and competing views to 9.2 for
actual disputes. Preserve the current verification contract in 16.5.
[Proposed, P1] Preserve open orders and evidence references through invalid
regions. Validate both local identity and projected portions before acceptance.
[Verified, 16.4 controls] A rejected zero-area claim can disappear before
the claimant list is built. A region task can then repair a plan but not
its companion elevation. The three disputed Apartment crops delivered
zero of seven physical uses. [Proposed, P1] Preserve candidates before
coordinate validation, including a file with no other usable group. Protect
confirmed portions. Check multiple disconnected uses per recipient, with
explicit evidence for each fragment before any Calculation handoff.
[Verified, Adda 09eeb056] Both initial claims on 1.1 lost their regions
on transfer to Ownership. Only I01 received the whole source. Published
technical references cover 7/8 expected images. The six specification
lines on 1.3 had no recipients. Check note applicability separately.
[Active, P1, owner approved for 16.5] Keep one source with recipient IDs and
locations per recipient. Preserve claimants, including provisional order
keys, when roles change. Derive whole or regional use. Keep unknown
locations open and avoid transferring nearby measurements. Retire the
four-way use proposal. Test both perspectives and seven Apartment uses.
[Verified, 16.4] The 8.8 technical_views helper keys regions by view.
The compiler also requires a unique view ID per item. Preserve multiple
disconnected regions for one recipient without duplicating that item or
the original drawing. Exercise the unchanged verifier and Registry path.
[Deferred, P1, owner approved, next iteration] Compare the identified order positions with
assembled items in 9.1. Refer conflicting counts and assignments to scoped
verification. Use the four archived inputs to test omitted orders, shared
regions, repeated marks across sheets and conflicting option groups.
Preserve the clean first case and the seven valid note repairs.
[Verified on staging, partial] Questions fell from 34 to 27 without a
visual assignment change. [Proposed, P1] For repeated marks provide both
fragments to 9.2, and supply possible recipients for omitted continuations.
Replay the three receipts and test independent layouts before a new rollout.
[Verified, 16.4 controls] The verifier accepted swapped owners and
one-unit corner boxes. Two separate order keys for the same printed
mark raised no automatic group question and a proposed join was blocked.
[Proposed, P1] Test valid mirrored projections, wrong sides and partial failures. Limit
the existing resolution step to issued, applicable actions, including
repair of invalid shared boundaries, assignment of a missing technical
view and corroborated reconciliation of distinct keys. No blind same-mark
merges or repeated model loop. Test prompt, schema, application and the
actual Registry projection together. Keep the original 8.8 evidence.
[Verified, 16.4] The recovered sheet 10 mark was missing from the local
9.2 checklist and R18 lacked a candidate recipient. Ten initial role
conflicts came from views also in support_only and 13 from empty owners.
[Proposed, P1] Carry the triggering evidence and candidate recipients
into each dispute. Address whole uses and multiple noncontiguous portions,
requiring an evidence reference and allowing explicit abstention.
[Verified, four runs] 9.1 covered 203 islands and seven notes across 34
groups. Nine accepted decisions changed no visual assignments. All five
schema-valid R18 answers failed to attach the two missing elevations.
Supplying I06 alone still hit incomplete_group for every active decision.
[Proposed, P1] Test the full action from prompt to Registry for a missing
view and a displaced shared source. Prevent a review answer from silently
validating an unsupported whole-island assignment.
[Verified, four signed-in runs] 24 issued source tasks received 47 rows
including 23 unissued IDs. Ten source answers and all seven regular group
answers requested review. Both portion lists were empty. Testing all 35
regular group actions independently against the seven saved questions
allowed keep on three and no membership change on any. The case coverage
is limited to these questions.
[Deferred, P1, owner approved, next iteration] Redesign 9.2 and 9.3 together.
Retain full inventory coverage in 9.1 and one conditional model pass.
[Deferred, P1, owner approved, next iteration] Extend 9.1 with three checks.
Flag potential false splits across distinct keys for the same printed
mark with corroborating references. Check missing assignments against
the order and plan evidence and trace original claims through role changes
and failed regions. Check each physical region against its recipient,
leader endpoint and corresponding view after rotation or mirroring.
Report a concrete discrepancy without an automatic change of owner.
The precise triggers and resolution actions still need agreement.
[Verified, 16.4] All 23 unissued source rows used technical view IDs
already in the 8.8 inventory. The local R18 text missed the 07- token
held in the index for both sheets. Its item and pair lists were empty.
[Proposed, P1] Issue only executable actions, separate comparison evidence
from editable targets and validate owner cardinality by kind. Preserve
held claims. Return one decision with a concrete reference or a specific
missing fact per issued dispute. Evaluate bounded attachment and recovery
of previously claimed regions before allowing ID creation or retirement.
Define action and acceptance
for missing views (07), potentially repeated orders (02) and regional
ownership (05/06 and 08/09). Verify through Registry. These specific
actions and automatic acceptance conditions need separate agreement.
[Pending, P1, agent proposal] Prevent unresolved administrative notes
from becoming confirmed item instructions. N76B 11.3 was marked unrelated
with a nonempty owner in 9.2. The fallback retained 87 of the 93 sheet
annotation records in the local Understanding input. Check mutually
exclusive response shapes and protected note delivery on N27. Retain
the source in audit and verify the actual Calculation handoff again.
[Pending, P2, agent observation] On edb9d79a, 8.5 duplicates a front
inside 8.3 on N31. All its readings and vector indices are contained.
Test general containment against separately detailed sections before
changing Discovery. Review p5z3 on sheet 5, where an annotation crossed
a drawing, and the four observed evidence role differences. Preserve
the correct owner of each view. See the staging section in the report.
The 22 transfer controls check accounting and draft preservation only.
Do not close the cross-document generalization or physical audit here.

[approved, covered in the 16.0 local candidate] Preserve single views and
scoped source uses alongside every issued pair in the 8.8 contract.
On 70575545 all 36 mapped historical Product View pairs were queued,
including nine across alternatives. Each of the 46 mapped or provisional
pairs outside the queue involved a SOURCE absent from Q/X. These are
inventory findings only. See the integration-15.4 reference101, queue104
and islands92 tables and the 11.17 checkpoint evidence/hsl-routes.json.

[active, P1, owner requirement, block 8 integration] Trace each approved
behavior from its available inputs through the executed code to 8.8 and
an independently expected physical outcome. Enforce two-way consistency
between the response instructions, JSON Schema and Python consumers.
Every requested output must be representable. Every field, enum and
condition must have a documented meaning and a tested consumer.
Keep reasoning instructions and Python-only state separate.
[owner requirement, P1] Check excess as well as missing behavior. Map each
model instruction to an approved decision or an explicit result. Each
requested result must have a defined representation in every applicable
schema branch, including direction, scope, cardinality and optionality.
Flag unsupported tasks, duplicate reporting and unused fields even if
the prompt and schema use matching words. Review prose against the
approved rules in addition to automated contract checks. For A/C the
15.x instruction to report each independent fact separately is superseded:
assess all four criteria, emit relevant codes and one basis per pair.
Test a multi-criterion pair and inject the old reporting rule as a
negative control. Do not add output fields just to mirror instructions.

[P1, 8.8 Membership Output accepted by owner 1 Jan 2027] Pass Items,
Technical Views, Supporting Evidence, Shared Sources, Pair Decisions,
Island Statuses, Review Required and Coverage to block 9. This approves
the functional output. Both original array answers and the revised A
failed live validation. The revised C has no response to validate.
Keep benchmark grades separate from the block 8 output. Distinguish
correct grouping, completeness and sufficient evidence for a preliminary
estimate. Retain strict completeness. A missing redundant view can be
immaterial. Assess the information lost and the consequence for the item,
not the island type, area or raw count.

[P1, evaluation criteria accepted by owner 1 Jan 2027] Grade each physical
reference item once before block 9. A is complete and correct. B is correct
and sufficient for a preliminary estimate despite immaterial omissions.
C identifies the item but has a material gap or a disputed assignment.
D is incorrect, including a missed item, false merge, split or confirmed
wrong assignment. Use A+B over all reference items as the primary measure
and A over the same denominator for strict completeness. Report extra
items, wrong assignments, unassessed cases and technical failures separately.
Count review questions, pending islands and affected items independently.
A disputed second use of a source does not cancel a confirmed one.
These are benchmark grades only. Live block 8 acceptance remains open.
[P1, active reporting rule, owner accepted 1 Jan 2027] Include one plain
text line in Membership result discussions. Use the same approved layout
in the existing File Review Dashboard when implemented (UI pending).
Example only, not a run result:
`A+B 92,3% | A: 9 B: 3 C: 1 D: 0 | TV: 35/35 SE: 15/19 ERR: 0 EX: 0`
TV and SE are covered/expected technical views and supporting evidence.
ERR counts wrong assignments and EX counts extra items. Keep unknown or
unscored values distinct from zero. Do not infer quality without a reference.

[historical 16.0, P1, 8.3 through 8.7] Use one
document-wide Haiku assembly. Python prepares inputs and checks 8.8. Keep blocks 1 through 7. Reuse the measured
evidence from all four criteria with source references. Separate it from
provisional graph decisions and group-dependent delivery in the 15.x
request. Let Haiku propose the items and scoped uses. Have Python compile
8.8 and check contract coverage. Retain the earlier graph and ownership
as offline controls on identical inputs. Compare to the physical key
when they disagree. Consider those checks for block 9, without silently
changing initial membership. No second semantic assembler in block 8.
Distinguish an absent link from demonstrated separation.
Count a shared observation once. Keep scoped uses separate from technical
identity. Test both merge and split disagreements, including competing
owners and conflicts across a whole group. Pass unresolved alternatives
with their evidence to block 9 without disturbing confirmed assignments.
[owner correction, active] Do not exclude Dimensional Compatibility or
Geometric & Visual Compatibility as a sole basis for identity. Assess
the specific evidence within each criterion. Consider a rare registered
span, a distinctive arrangement of common spans on one sheet and a
distinctive physical feature visible in corresponding positions.
[Verified, 16.4] M appeared on 35/36 order rows. Of 160 comparisons,
49 carried a dimensional signal and 23 got same_item with M. Apartment
had 10 pairs with exact shared values and no dimensional signals. No X
compared sheets 4/5 or 9/10. With all other conditions held, substituting
two shared level marks also passed the continuation test for 02.
[Verified clarification] Numeric equality matched 206/206 distinct
pair-value combinations on Floor 06, 369/369 across all four saved queues.
38 of 73 Floor 06 pairs with exact values had M. Three more had only
chain matches. This assesses prepared values on issued pairs only.
No general matching-threshold change is justified by these counts.
[Deferred by owner, P1, outside 16.5] No change to M or pair selection
this round. On eight reference sheets 616/632 values matched after
processing. N76B separately matched 39/188. This does not measure
ownership or recall of needed pairs. Deferred proposal for later review:
recover dimensions for reinstated views,
retain measured endpoints and distinguish level marks from physical spans.
Test D-based nomination without a shared axis. Protect Adda X1 and keep
N68/N70 separate even with five common values including a rare height.
[approved A/C contract] Any one criterion can suffice if the evidence
identifies one item across the views without a credible competitor or
unresolved contradiction. Treat frequency and uniqueness of the match
separately. Combine independent weaker observations under the same test.
Retest starting a group and adding a view against the saved controls,
including repeated copies, duplicate OCR, different axes and drawing
colors reused as conventions. Check color delivery and attribution, as
the current Membership Python raster path uses grayscale. Block automatic
merging across explicit separations. Preserve conflicting evidence for review.
The owner requested criterion-specific responsibilities and a rule for
evidence strength. Earlier agent proposal deferred: a Python strength
rating would duplicate semantic judgment for model-only observations.
Distinguish a specific match that resolves identity, one that narrows the
candidates and generic resemblance. Keep missing data and contradictions
separate. Do not infer uniqueness from an incomplete comparison set.
The owner reaffirmed the 7.10 comparison worklist. Haiku compares every
retained Q/X pair. Keep the selection, ID, order and endpoints fixed.
Do not hide locally decided pairs or infer rejection from an omission.
[owner approved, 1 Jan 2027, 8.1 prompt and 8.2 schema for A/C] Compare A (pair IDs and endpoints)
and C (same queue plus observations on all four criteria) first. Keep
the common approved prompt and JSON Schema identical in both arms. B and D remain
optional proposals. Omit Python
groups, assignments and route labels throughout. Hold the inventory,
images, effort, output contract and validation constant. Check repeated
8.8 coverage, item quality, errors, extra items, actual input and output
tokens and elapsed time. See the e4553e1c offline input budget in
DETECTION_BENCHMARK.md. Local application integration approved. Both
initial live requests used the rejected keyed schema. The replacement
array passed full pair coverage in both arms. Neither passed 8.8.
[owner approved for A and C only] Use a pair_decisions array. Require
one record per issued Q/X pair_id. Reject unknown, duplicate and omitted
IDs in Python before grouping. Preserve the original queue directions
and the raw array. Use verdict, criteria (D, M, G, S), basis (one brief
factual explanation per pair) and refs (additional witnesses only).
Keep direct identity, directed use, incompatibility and no direct link
distinct. See the offline response sizing in DETECTION_BENCHMARK.md.
Output size and pair coverage measured in the full trial above.
[8.8 Items, owner approved for A/C, integrated locally, no accepted live answer] Return items with a temporary item_id,
technical_views, identity pair_refs, supporting_evidence, annotations and
one concise basis. A directed pair_id resolves a source and an owner view.
For off-queue uses give source_id and basis. Scope a partial use to its
region or text. Resolve each use once and check that the target belongs
to the stated item. Example for e4553e1c: Q054 for the N33 elevations,
Q055/Q059/Q057 for render uses if supported, and separate uses of plan
9.2 and schedule 9.8. These references illustrate format, not a model run.
[completed offline, P1, 1 Jan 2027] [Short IDs on rendered overviews](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/overview-ids/report.md).
A previously repeated 13 long labels. The final JPEG checks now match
47/47 on Floor 06 and 4/4 on TV Unit in both arms. All captions and
ordered endpoints match. An inconsistent overlay audit blocks dispatch.
Retain the historical raw responses. Revised A used short IDs in one
review. Technical-view ID adherence remains untested with empty items.
C returned no response in the revised trial.
Use the reversible string alias
"page.view" in typed ID positions, including image captions, queue
endpoints, scoped measurement references and exceptions. Keep Q/X and
item IDs distinct. Preserve original IDs and literal OCR in Python.
Reject unknown IDs, ambiguous mappings and numeric JSON references.
Test the final serialized request and decoded response end to end.
Justify single views, account for exclusions and flag material questions
separately. Preserve supported uses while another use is disputed.
[8.6 Shared Source Ownership, approved 16.0 contract] Establish
each source use independently during the same Membership pass. Scope
the use to a visual region, text or table entry, or the whole source
when explicitly applicable. Reuse an issued pair as evidence when
available. Count distinct item owners after deduplicating repeated view
references. Preserve source coordinates and avoid identity links through
shared evidence. Use the N26 render to test ownership. Require one use
for the set, or both foreground and rear recipients for a split. A missing
use must survive review even if the other recipient is correct.
[8.7 Annotation Assignment, approved 16.0 contract] Scope each
instruction within embedded notes, separate text islands and uncovered OCR.
Trace its addressee through callouts, wording and the affected view or
source region. Distinguish an intended item from an example it cites
(Floor 06, 4.7, SF04455). Preserve specific, shared, sheet and document
scope, original locations and unresolved alternatives. Reuse the same
source reference across applicable items without duplicating the text.
[covered on Floor 06, P1 preflight] Define ownership outside Q/X and comparisons of
two supporting images, reconcile pair and item decisions, and map the
physical reference to the frozen inventory before grading A+B. Check
prompt, schema and Python handling in both directions. Preserve the
8.8 worklist gate independently of item accuracy.
[owner concern, P1] Imperfect Type and Role can hide technical views
and sources from the queue. Carry the existing justified Role exception
into the A/C design discussion. Preserve original labels and all issued
IDs. Proposed: assess actual use against the full island inventory during
assembly. Record consequential exceptions with evidence, including any
missed comparison for block 9. Avoid a separate classification pass.
See the e4553e1c local queue sensitivity check in DETECTION_BENCHMARK.md.

[verified offline, P1 active, 1 Jan 2027] Owner requested the common
A/C 8.1 prompt and 8.2 schema with a two-way audit before generation.
The isolated draft and its 8.8 consumer passed 305 consumer checks and
18 more negative controls. The final SDK bodies match after removing
the 52-pair C observations. The generic 15.4 compressor renames the
issued pair keys. Keep the literal A/C path under test. See the
[preflight report](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/report.md).
The local build approval covered application integration. The later two-request result is recorded above.

[completed, P1, owner decisions, 1 Jan 2027] Floor 06 item count and quantity reference resolved. See the [sheet review](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-physical-review.md).
The provisional map covers all 89 IDs and agrees with 52 previously
graded comparisons. The missing historical matches are two N30 end
views and the N31 plan. The full N31 cut in 8.3 overlaps partial 8.4.
[owner decision] Accept one or two N26 items and one item per sheet
4 through 15, including N33 and N41B. Either 13 or 14 items is valid
with the right composition. Preserve both N26 portions in either case.
The two N41B options belong to one item. No technical group count target.
[owner approved, 1 Jan 2027] Floor 06 N41B reference quantity for 10.4
is 1 set. The single marked location on sheet 2 supports this decision.
Keep the alternatives separate. One set uses either one 166 cm backrest
or two 83 cm sections. The choice of option remains unspecified.
Check variant attribution and the consequences of lost or redundant evidence.
The current physical reference supersedes the old 3.3 foreground exclusion.
[verified offline] The [working map](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-ac-rubric.json)
covers 38 core views, 28 supports, one note and 22 context IDs. These are
provisional scoring roles. Physical scoring still requires real A/C results.

[active, P1, application controls passed offline] Verify the approved contract against fresh answers once authorized.
Derive the response instructions and 8.2 from one contract. Extend the
existing Detection Gate with positive and negative checks through the real
application entry point and the final SDK request. Demonstrate failure
on omitted wiring, fields, references and ownership direction. Exercise
the same path with unmodified provider responses. Require separate evidence
for offline behavior, fresh generation, repeatability and staged delivery.
Trace every approved requirement from its inputs to 8.1, 8.2, the Python
consumer and the expected 8.8 outcome. Check the reverse path for every
output field and enum value. Keep independent expected cases outside the
generator. test_membership_delivery.py checks the 16.0 literal fields alongside
the historical 15.4 control, including missing and repeated source checks.
Local 15.4 candidate control, 1 Jan 2027: a SOLO missing its alternative
passes the JSON Schema but audit rejects it as missing_alternatives.
This is a limit of structural validation, not a new live incident.

[superseded by 16.0, P1, 15.4 live Membership acceptance] Staging verified at
ed5fcc3 on 31 December. Local and remote release gates passed. The
shell, QA core and live sign-in matched. No fresh inference in this
release check. See the integration-15.4 report in the benchmark folder.
Owner approved integration and staging verification. The observation contract now reaches routing,
SDK preparation, Python graph and scope validation in the application.
Single-view proofs keep their own shape and original task slots.
Both archived replies reproduce the measured partial results and fail
closed.

[verified, P1 historical control, 15.4 incident 70575545] Floor 06 failed before
assembly at membership_review_contract. 85/85 open pairs and 13/13
SOLO returned. 41/43 SOURCE returned, two missing, six FIXED extras,
one order error, 38 invalid pair_refs across 17 sources, no typed
directions. The schema accepted the response. Archived conversion
supplied directions from existing anchors and did not validate live
generation. See integration-15.4/incident-70575545.json.
[verified locally, P1 superseded 15.4 proposal] Owner approved mandatory issued task keys,
source_id and target_id, and Python cross-references. The candidate removes
pair_refs. The saved reply still fails with two absent responses, six extra
IDs and 32 missing directions after a shape-only conversion. No owner was
inferred from refs. All 141 single omissions blocked. Structural controls
passed on 22 inventories. No new paid requests or deployment. Provider
grammar size and live completeness remain unverified.
[owner request, P1 active] Audit the entire Floor 06 document against
the same-file 101-pair checkpoint. See integration-15.4/floor06-70575545.html.
Keep option separation on sheet 13 distinct from the historical one-card
comparison. Recheck with the full island boxes and final 8.8 output.
[proposal] Retain compact endpoint boxes and membership evidence scopes
in failed-run audits so the original geometric benchmark can be replayed.
Check a fresh Floor 06 and a TV Unit for the exact worklist,
both sheet 7 connections, N33 and N27 scope, region evidence, 8.8,
the archived receipt and File Review. Do not certify live model quality
from a replay or an injected complete response. No production approval.
[completed, owner handoff] The owner workspace contains
DETECTION_14_TO_15_4_MEMBERSHIP_HANDOFF_2027_01_01.md and its HTML and TXT
companions. The 47/101 direct comparisons measure provisional queue
coverage only. Final correctness and actual review rates remain unknown.

[15.3 pre-release history]
Plan from 15.2 (7340840). Keep the four criteria, existing routing and
the entire original inventory and queue. Change the input and decision
contract. The owner approved guarded selection and isolated staging only.
Keep Labor 14.3 and the production revision unchanged. No new paid model call.

[verified offline, partial] The isolated adapter passed the 8.8 accounting
gate on 22 controlled inventories with 1,410 comparisons, 865 statuses
and 172 pending islands. Groups and owner uses matched the control.
Independent note answers were synthetic. The median estimated input
reduction per request was 3.18%. Two replays produced identical results.
The incident 8f1692b5 retains 94/94 comparisons. Only 41/87 statuses
are established on the saved failed answer, including 14 administrative
contexts. Missing actions and three missing notes still block 8.8.
The new worklist asks for 12 solo decisions and 40 source dispositions.
Estimated input drops from the recorded 257,835 to about 230,353.
Keep qualified readings such as H=60, do not turn adjacent column
headers into field values, and preserve mixed technical evidence.
All crops remained needed under the tested dependency rules.
692 checks and 82 existing tests passed. The contract probe with
scripted dispositions covered 84 statuses and three pending islands.
This first experiment used no new provider call or staging release.
Retest with a fresh owner run before accepting Membership.
See membership-8/schema-8.2/validation-8.2/experiment-15.3/report.md.

6.5 Document Context. Test the structured stamp handoff first.
Prepare optional printed sheet numbers and titles, item numbers and names,
projection labels and explicit references once in Python. Reuse existing
OCR, sheet matches, item fields and projection evidence. Keep source IDs,
printed forms, page and item scope distinct. Omit absent fields. Retain
original crops, coordinates and readings for audit and Document Identity.
Test the input change offline. Send resolved fields once in
place of administrative stamp text and crops. Preserve technical notes,
shared evidence and ambiguous fragments. Keep explicit 8.8 accounting for
every ID. Compare saved Floor 06, TV Unit and Apartment inputs for missed
fields, wrong associations, pair coverage and size per request. No new
model call or reactivation of 6.6. Separate from the 8.2 response failure.

6.3 and 7.3. Suppress repeated OCR dimensions in the Haiku request only
when the fingerprint carries the required evidence. Keep uncertain and
ambiguous readings, qualifiers, original positions and source mappings.
Within a fingerprint row send the occurrence suffix once per measurement.
Restore the original ID from the island and suffix, verify exact round trips
and retain unambiguous cross-island references. Keep the full Python ledger.
No change to dimension weights or rarity.

8.1, 8.2 and assembly. Route before selecting evidence. Python settles
proven groups and directed uses. Build one request for remaining comparisons,
ownership, ambiguous roles, conditional solo decisions and review. Keep fixed
anchors, witnesses, projection sets and competing owners where needed. A
FIXED flag alone cannot justify omitting a crop. Preserve explicit ownership
or exclusion for non-solo sources. Python accounts for verified administrative
context. Require a response for every assigned task. A missing answer
must never default to Unrelated. Python reconciles owners, groups, statuses
and review, then 8.8 checks all original IDs, pairs and notes.

Regression case 8f1692b5. In 15.2 Python handled 13 independent, four group
and two directed comparisons. Of 21 FIXED islands 16 still occur in OPEN
pairs. Only 12 of 66 OPEN IDs qualify for a Standalone question. Derive
eligibility from the input. Verify 94/94 comparisons, 87/87 islands and
all notes accounted for. Test against 22 saved inventories and synthetic
cases. Compare lost links, wrong owners, false joins, input volume and
time per document. Distinguish offline results from live schema acceptance,
response completeness and actual File Review. Run Detection Gate before
an approved staging release.

[verified, P1 retest, 15.3 evidence selection] Isolating
routing from OCR, title and ID compression left the OCR and Fingerprint
sections and all image selections unchanged on 23/23 inputs. The task
lists changed. Retain original IDs in Python. Build the Haiku evidence
list from unresolved comparisons, solo and source tasks, then follow
only the references needed to decide them. The existing presence of a
projection, an alignment or a resolved use is insufficient on its own.
Check Floor 06 run 8f1692b5 sheet 6. Its three FIXED views have no OPEN
comparison, unresolved island or independent note on that sheet. Verify
possible cross-sheet uses before substituting the fixed group summary.
Keep all needed anchors, all 94 pair decisions and 87 island outcomes.

[verified offline, second experiment] Direct open tasks alone hid two
owner anchors used by saved controls and flagged 32 IDs across 13 inputs.
Reject that variant. Guarded selection preserved all checked dependencies
and controlled outcomes on 22 inputs. It omitted 12 crops, 152 OCR positions
and 96 measurements across four Floor 06 inventories. No change on 18.
On 8f1692b5 it kept the N29B callout, sheet overview and fixed uses but
omitted three sheet 6 crops, 38 positions and 24 measurements. Estimated
input fell from 230,353 to 226,269. 588 checks passed. A scripted answer
covered 84 statuses and three pending IDs. The original failed response
still covers 41/87. Fresh answer quality and live 8.8 are untested.
Owner approved the guarded variant for 15.3. The application reproduced
the selected requests on all 23 cases. Controlled 8.8 replay retained
groups, ownership, statuses and pending IDs on all 22 controls. With a
scripted answer the adapter reached Registry on 8f1692b5 and rejected
all 127 one-row omissions. No fresh provider response yet.
Floor 06 failed live acceptance as recorded above. TV Unit verification
and a successful Floor 06 retest remain open. Check each input separately.
Confirm one primary request, all issued decisions and source assignments, item
scope and pending reviews, saved audit, File Review, input tokens and
elapsed time. Reject further cuts that lose a possible owner or witness.
See membership-8/schema-8.2/validation-8.2/experiment-15.3/task-selection/report.md.

[15.1 history, first live Floor 06 blocked]
[verified] On ee4c2f0, Floor 06 f7297302, all 108 pairs were answered,
but 35 islands were absent and all six Standalone IDs also appeared as
Member. The sole review had invalid scope. No identity edge survived.
All six combined verdicts omitted supplemental observations. Both
duplicate-removal trials still had zero accepted edges. 8.8 correctly
blocked Registry. The failure archive restored successfully. Keep this
as a regression case for 8.1 and 8.2. See the private
membership-8/schema-8.2/coverage-15.1-f7297302.json.
[Owner approved, P1 active, final contract failed fresh verification]
Use one self-contained proof per pair, explicit confirmation of supplied
proposals and Python-derived Member. Apply the single conditional island
instruction only to remaining islands. Keep the strict 8.8 stop.
All 22 saved inventories and f7297302 passed controlled component,
ownership and archive checks. All 253 injected faults stopped. Two
keyed schemas exceeded provider grammar limits. The first fixed-schema
response had 108 answers but only 81 valid island statuses out of 87.
It failed. Retire the no-action variant. The owner subsequently
authorized three more Haiku calls without retries or deployment.
[verified] All three returned every issued ID and failed 8.8. The two
identical Floor 06 inputs yielded 102 and 104 valid comparisons out
of 108, with 86/87 valid statuses both times. Check unexplained VERIFY
refusals, the unestablished sheet 6 owners and variable sheet 7 groups.
TV Unit duplicated its render assignment in Q004 and source_links.
Removing that duplicate alone in a local control yielded one item.
[Routing B, integrated in 15.2, offline verification]
Remove repeated decisions and duplicate ownership. Test Python resolving
every Q/X once, retaining independently proven links and enforcing all
group and conflict checks. A proposal alone is insufficient. Ask Haiku
only for unresolved comparisons, conditional solo decisions and missing
source assignments. Route evidence-backed challenges to scoped review.
Use directed pair decisions for queued attachments and source_links only
outside that scope. Python resolves each source to its actual items once,
preserves distinct owners and merges evidence for the same use. Compare
link retention and false joins on the frozen key, sheet 6 owners and TV
render ownership. Require explanations for disputed proposals.
[verified] First offline experiment completed. B adds only one round of
independent measurements to two different members of one fixed group.
The local graph secured 192/243 known positives vs 158 for A. All 34
additional observations were on Floor 06 sheets 8 and 13. Open pairs
fell from 1,179 to 1,145 of 1,410. Controlled replays retained 241/243,
0/323 false joins and 22/22 complete inventories in both variants.
Two shared layouts on sheet 3 remain open. A temporary single owner
cannot settle a relationship while other assignments remain pending.
On f7297302 B took 17/19 direct proposals and six directed assignments.
Both saved replies then passed 8.8 and yielded the same 12 groups. A
stopped on Q077 and Q081 twice. This is offline evidence only.
Use the frozen B rule from routing-1/routing.py. Do not chain additions,
count repeated readings twice, or merge competing owners. Approval of B
does not accept the model's final groups. Fresh reduced-request quality
remains unknown. Check Q024 (declined) and Q053 (added) separately.
See membership-8/schema-8.2/validation-8.2/routing-1/report.md.
[Neighborhood B, integrated in 15.2, offline verification]
[verified] Both saved replies excluded the same five front elevations
as incomplete solo depictions. No scoped review covered those five.
On sheets 10 and 14 the only Product View had a supplied section and
plan, no same-page pair and no directed assignment. Sheet 3 view 12
had weak matches. Sheet 4 views 4 and 5 had a disputed pair Q024.
The conditional Unrelated rule allows inability to stand alone as a
reason. The resolver checks reason presence, not exclusion evidence.
[verified] Both saved f7297302 replays with routing B recovered the rear
run on sheet 3 and the front on 10 from contextual proof. Including the
nearby section and its registered divisions recovered the front on 14.
The two mirror walls on 4 remain one count question. Each local adapter
run retained 12 groups and added three. Strict 8.8 allowed 85 settled plus
two pending IDs. Controlled refusal tests across 22 inventories passed
the gate with 15 reviewed solo placements and no observed false ones,
but 77 questions and only 5/22 fully settled. Fifteen previously positive
support relations require an owner. No automatic solo or review credit.
[Owner approved, offline only] Use neighborhood of
sections and details to inform ambiguous facade decisions. Proximity
alone admitted four unproved solo items in 30 synthetic cases. Interval
matching alone admitted two. Joint filtering admitted none of the 21
negative cases, retained nine positives. Real detail cases still needed.
[Status trial 2, integrated in 15.2, offline verification]
Use Review Required for a consequential ambiguity backed by evidence.
There is no target review rate. Keep disputed IDs, competing outcomes
and the concrete decision needed. Never hide a missing decision under
Unrelated. The remaining stress cases are not a live review forecast.
The 77 controlled questions span 158 technical IDs plus 14 dependent
sources. Of these questions 62 are from nine reconstructed technical-only
inventories with unknown types (Apartment 52, HSL 07 seven, Adda three).
Floor 06 accounts for 15, including eight repeats of the same sheet 9
scope dispute. TV Unit contributes zero. Do not infer live model load.
[verified] A repeated the approved neighborhood policy. B assigned five
previously pending projections to established groups once each. Four
are repetitions of Floor 06 sheet 4 and one is HSL 07 sheet 5. B and
C closed 5/12, leaving 72 questions and 167 pending IDs. The ten new
pair associations are ungraded. The 147 groups, 15 solo placements,
226 keyed positive relations and all exclusions were identical. Zero
of 323 negatives joined. The strict gate passed 22/22 with 5/22 fully
settled. Both saved f7297302 answers retained the sheet 4 count question
Q024, 85 settled and two pending IDs. No new model calls or deployment.
C verified item 07 and projection labels on all seven Apartment inputs.
The opposing walls still need a scope decision. No physical identity
follows from the shared plan. All 52 focused cases and six invalid
handoffs behaved as expected. See the report for limits and prior gaps.
[Owner approved, integrated in 15.2] Retain status trial 2 B. Use C's documentary facts to explain Review Required,
without the experimental automatic assembly rule. Keep one use per
source and established component. Never create identity from a shared
plan. Check new assignments against independent physical cases.
[Owner request, residual status audit completed]
[verified] All 72 controlled rows cover 167 pending IDs. Of these rows
61 come from reconstructed inventories with unknown types. There were
62 generic question texts and ten with the item 07 evidence. This is
an adverse conditional-answer test. No live review rate is established.
[Agent assessment] Retain 25 count or scope questions, perform ordinary
Membership assessment first for 41, check three Adda queue gaps and
carry three local C subquestions with item 07 without dropping IDs.
[verified] Proof for recovered solo items and the resulting Unrelated
decisions can disagree. Of 22 candidate uses on the controlled data,
two were assigned and 20 had no owner. Both saved f7297302 replays
left the same four sources Unrelated, including a corroborating cut.
Inserting the missing unqueued uses in source_links passed 8.8 and
retained groups, solo placements and questions. This only verifies
the mechanical handoff, not automatic ownership or live acceptance.
[Owner approved C, integrated in 15.2, offline verification]
[verified] A retained trial 2 B with C documentary explanations. B linked
the 20 missing sources of solo evidence. Trial 3 C also accounted for
other localized off-queue calls, adding 42 uses in total for 34 sources.
The original 147 groups, 15 solo placements, all 226 positive relations
and all prior pending scopes survived. Zero of 323 negative pairs joined.
All 22 passed 8.8, five fully settled. Four additional sheet 9 plans
wait on existing owner decisions. A called facade on sheet 11 generated
one new material question. The 73 stress questions cover 172 IDs.
Both archived extra Floor 06 responses kept 15 groups and produced 13
distinct source uses, including ten additions. The original 108 pairs,
85 settled statuses and two pending mirror elevations were accounted for.
TV Unit kept one item, one attached render and five distinct source uses.
All three local adapter replays passed simulated audit restoration.
73 focused and 56 inherited checks passed. The ordinary completeness
gate alone missed ten intentional use omissions. Trial 3 caught all ten.
[Owner approved] Retain the trial 3 C consistency check. Preserve one assignment
per source and established owner with the scoped evidence, and all
directed pair decisions. Keep explicit exclusions and focused questions
with alternatives. Live reduced-request behavior remains unverified.
[Owner approved intermediate staging deployment] Require a clean Detection
Gate and UI release gate. Keep the live acceptance checks above open.
See membership-8/schema-8.2/validation-8.2/status-3/report.md.
See membership-8/schema-8.2/validation-8.2/status-2/review-audit/report.md.
See membership-8/schema-8.2/validation-8.2/status-2/report.md.
See membership-8/schema-8.2/validation-8.2/status-1/review-origin.csv.
See membership-8/schema-8.2/validation-8.2/status-1/report.md.
Do not bypass 8.8. The three-call allowance is spent. See the private
membership-8/schema-8.2/validation-8.2/report.md.
Verify the four criteria, provisional assembly, single delivery, 8.8,
audit recovery and actual groups on Floor 06 and TV Unit. Keep 14.13
as the accepted checkpoint until fresh results have been reviewed.

[15.0 history, first live Floor 06 failed]
[verified] 31 Dec, 9c5aa461. A single primary call finished in 31.713 s
with 257,982 input and 8,038 output tokens. Keep single delivery. The
archive decoded on QA had 325 unique headers, 75 Q and 24 X, each
answered once. All 99 received insufficient_evidence. All 89 island
statuses were missing, none pending. Twelve source links cannot
establish ownership in this answer. In offline omission checks, both
Floor 06 B and TV Unit returned succeeded with zero items despite missing
statuses. The adapter records coverage gaps without enforcing completion.
[8.8 verified on the failed 15.1 run, positive case pending] Stop before Registry
on invalid pair, island, evidence, assignment or note coverage. Preserve
valid scoped review alongside confirmed items and explicit exclusions.
All 22 saved queues passed the omission controls. The three saved
adapter replays rejected absent statuses and retained failure diagnostics
after one scripted primary call. No model or deployment.
[15.0 history] The QA response used
only dimensions or structure on 63 pairs with matched measurements.
The 36 other pairs received a generic response. No supplemental facts.
The deployed route lacked the localized findings. The local candidate
supplies them in the existing pair rows. The approved English prompt
and response schema are unchanged. If fresh output falls short, test one
receipt per issued pair with supporting and conflicting facts ahead of
the verdict, reuse verified references and account for every island.
Keep one request and require an independent basis for identity. Compare
frozen reviewed positives, negatives and source assignments before any
new paid trial. See membership-8/schema-8.2/report.md. The independent
persistence incident remains under Floor 06 save and File Review.

[verified] On 31 December 2026, Cloudflare Pages QA and Railway QA
served 4ff68003a1443cb768ed0862448d11580ba5df11. The initial sign-in
screen loaded without requests to the production app or Core.
Detection Gate and UI release gate passed. See the private per-run
evidence in membership-8/schema-8.2/delivery-15.0.json. No new model
requests were issued during integration or deployment.

One response now includes 8.6 shared source ownership, scoped annotations,
individual Q/X decisions, evidence and island accounting. The production
route remains unchanged. Offline replay checked delivery on both Floor 06
inputs and TV Unit. Scripted validation covered all 22 saved queues.
See DETECTION_BENCHMARK.md for per-run figures. Retest the new schema with
the staging model. Check positive and conflicting links, source ownership,
renders, solo items, gaps and actual usage per run. Keep 14.13 as the
accepted comparison until live results and owner acceptance.

[P1 pending, 8 to 9] Distinguish a repeated question from a new conflict.
Check the endpoints, evidence, task and earlier answer before requesting
review. Preserve coverage, group consistency and attachment checks.
Measure model quality separately before removing any review route.

[verified] Rebuilt technical and ownership prompts for 85b9b603, a24b279f
and f9692fb4. Their text lengths and image counts match the staging records.
The technical calls contain 133 Q and 59 X. The technical instructions call
X hints and allow links outside the list. Ownership requests on both Floor
06 inputs require X decisions after dropping all X rows. The later graph
contains local Q only. Of 93 Q excluded from technical grouping, 79 involve
a technical view and an attachment, 14 involve two attachment-only images.
Account for both scopes and see the existing RegistryReplayError follow-up.
Reconcile original item labels and normalized candidate marks. The Apartment
archive contains 07- on both sheets and mark=7 in X12 and X13 at zero score.
Private review in `benchmarks/detection/membership-8/input-8.1/index.html`.

[P1 agent proposal, deferred] Replay the saved TV Unit model answers
under ID permutations and compare evidence scope. Keep synthetic
contradictions and queue checks separate from actual model performance.

**P1, deferred to Document Identity, authorship and file provenance.**
Owner asks the existing model to distinguish a credited individual
designer or architect from a credited design practice. Preserve both
roles when supported and leave missing or conflicting evidence explicit.
Use the full stamp, cover, project credits and source references.
Keep human authorship, company credit, publishing software, and AI
processing independent. A personal name alone cannot prove freelance
status. Do not infer a generator or author from visual style alone.
Reuse the 6.5 evidence package for PDF Info, selected XMP, PageLabels
and file or image C2PA evidence. Check further publisher fields,
annotations and embedded asset metadata when reviewing identity.
Preserve unknown origin and the distinction between generation and edits.
No automatic external file upload. Keep private fields local unless
needed for a specific approved consumer. Share relevant sheet names,
revisions and source evidence with Naming and Understanding.

**P1, deferred by owner to blocks 11 through 13, File Review readiness.**
On 1 Jan 2027 the owner reserved the scheduling redesign for those blocks.
Keep the current dependencies within blocks 1 through 5.
The target is a first editable File Review with names, quantities,
document fields and previews already available, without late autofill.
Compare time to first usable screen and time to complete, stable fields
with deferred publication on both small and multi-item documents.
Preserve manual edits, saved runs, missing-field handling and failure
isolation. Keep a technical failure distinct from missing information.
Revisit the existing 3.17.4.17 late-name safeguards before changing publication.

[16.3 owner review, schedule experiment proposed, pending approval]
On edb9d79a the Naming and Identity tasks finished 0.221 s before and
1.320 s after the server render marker respectively. Browser readiness
is unknown. Compare current scheduling, early Identity alone, then both
early with identical inputs. Start from the existing 6.5 readiness point
after stamp corrections. Wait for confirmed 9.3/10 owners, stable IDs and
selected views for Naming. Separate inference and publication. Merge
only confirmed current results before widget initialization. Test late
edits, restored reviews and storage failure. Measure time to editable
screen separately from time to complete fields. On 16.2 fdfc8c47 and
7005e801 Naming resent its entire input after max_tokens. Check first
output budget separately. One 16.3 success does not establish repeatability.

[sequence to revisit at 11–13] Keep functional blocks 8 through 14.
Run Document Identity from 6.5 Document Context alongside the remaining
analysis. Use full title blocks and their OCR as specified below. Start
Evidence Package and Naming input preparation from block 6. Once Object
Registry ownership and IDs are stable, overlap object naming with per-item
evidence, preview preparation and audit persistence. Resolve the object-name
fallback for project name only if needed. Reconcile and persist before the
first editable view. Keep the two calls separate pending the comparison below.
In saved 14.13 runs 85b9b603, a24b279f and f9692fb4 the audit writes
took 44.175, 18.279 and 1.197 seconds respectively. These are historical
timings, not measured savings.

**P2, deferred owner proposal, Document Identity and Naming.** Compare
joint vs separate calls after the Membership contract is stable. Share
the prepared evidence first. Preserve document-level roles, per-object
names, language, failure isolation and elapsed time to File Review.
No approval to combine these calls yet.

**P1, deferred by owner until Document Identity work begins.** At the
start of that review, remind the owner of the TV unit stamp crop on
island 12 in run 1eedb62f before making changes. In the 13.3.1 local
replay the stamp is island 13. Discovery located the entire stamp.
The separate corner crop omitted part of it. Keep this change out of
13.3.1. At the Document Identity stage, give Document Identity the
entire title-block crop and local OCR with page, position and island ID.
Keep document context and fallback coverage if detection misses a stamp.
Use the existing identity call. When a stamp is found, use its entire
BBox instead of a fixed corner window. Check that image coordinate
conversion preserves all four edges. The 32% by 36% corner heuristic
dates to Detection 6.17 (2f4175a). [verified] On owner run 1eedb62f the
fourth kv pair failed minItems, forcing Discovery to retry. Removing kv
from saved islands left the current Identity text input identical. The
fixed lower-right crop starts at about x=2250 on the 3308 px page and
omits the designer and client labels and names. The overview and text
remain available. Test the actual handoff before claiming improvement.
Run `6423134d` retained correct native names but both identity table
sources repeated the same two Mistral name errors. The accepted title
block had no kv pairs. No downstream naming assessment.
[verified, 14.10 geometry only] The best single fixed corner covers
69.6% of the TV Unit stamp area and about 36% of the three main stamps
on sampled Floor 06 sheets. Check all edges and actual metadata fields
including the separate overview before accepting any change.

**P1, active, owner decision 26 Dec.** Remove generated island descriptions
from Discovery and verification. Find islands, locate both boxes and classify
the type. Explain exclusions, link a detail to a supported parent and handle
uncertainty without inventing a type or association. This supersedes both
the two-sentence rule and the proposal to omit explanations. Keep the
existing saved-map field compatible using the type as its label. No change
to Membership grouping rules. Included in the 13.2.2 staging deployment.

[verified] Removing only "specification" from the old descriptions changed
the notes list from 10 to 8 by dropping the two material samples. Removing
all descriptions kept all three crops, three pairs and 17 distinct OCR
references in notes. Quality of model grouping remains untested.

**P1, active.** The owner reported a failed one-page TV unit upload.
At `1923454`, 26 Dec 2026 07:45 UTC, the OCR manifest recorded a successful
Mistral delivery. Both Haiku calls returned usage. Failure event `7fd84171`
recorded only `ValueError` before Membership. The original failed field is
unknown. On the same PDF, six of the thirteen descriptions saved in 13.1
independently reproduce a page rejection under 13.2's word-count rule.
The owner chose at most two short sentences in the shared prompt. A nonblank
description satisfies the local check. All 13 saved descriptions passed in a
single offline response. The failure audit now retains per-attempt reasons
without the rejected text. Geometry and evidence checks remain strict.
[verified] Both staging services matched `3fdfdeb`. The 08:06 UTC upload
matched the PDF hash. Both Discovery attempts passed description validation
and failed candidate accounting (event `e0e2b229`). The first run's exact
cause remains unknown. The description fix met its local objective.
File Review is still blocked.

[verified] Offline 26 Dec. All four injected faults below passed the JSON
schema and reached the same Python error. When the second supplied answer
was valid, all 13 test islands survived in each case. Linking one region to
multiple islands passed. An unassigned region triggered the missing-region
check. The failed Haiku replies were unavailable, so these are controlled
tests, not a replay of the actual provider answers.

**P1, active, candidate accounting.** Replaced the proposed whole-page retry
for bad exclusions with local reconciliation in 13.2.1. Deduplicate matching
reasons, isolate unissued candidate IDs, and investigate conflicting or
unassigned regions. Only directly implicated islands can change. Each removal
needs a local index and a reason. Reject faulty patches independently and
keep the checked inventory with a diagnostic page flag.

[verified] All 14 archived TV runs had used the former ADA route, with
126 accepted anchors and no candidate exclusions. The older ordinary path
isolated bad exceptions before final validation. On the new offline controls,
all 134 original cores and types survived across the 14 inventories. Six
injected candidate faults retained all 13 test islands and 17 OCR references
in notes. A single classification conflict allowed one edit. An unexplained
deletion failed and the original survived. The timeout control retained all
islands and flagged the page. Detection Gate verified all 32 blocks against
`3fdfdeb` and 419 staging-profile tests passed. Standard unit suite, 4,100
tests passed. Live geometry still needs work as described above.

**P2, deferred to Membership.** In the forced 13.2 profile, 13 extra V12 text
tests fail on both the base and the local revision. Recheck production notes
in schedules, note limits and repeated-text receipts during the redesign.
The same V12 file passes under its default profile.

**P3, deferred to UI review.** The extra Last Estimate callback source check
in test_agent_timing fails on both the base and the local revision. Validate
actual callback behavior before revising the source assertion.

**P3, pending, streaming test fixtures.** During 6.1 the first-token and
optional wall-clock limit tests in `test_agent_timing.py` raised StopIteration
on both `2919ef9` and the candidate. Check the mocked timing sequence
against instrumentation before the next streaming change.

### Detection V10. План следующего деплоя

**Статус приёмки active, P1.** [verified] Detection V10 опубликован 12 декабря, SHA `d44ef488`. Прогон владельца проверен. Полностью собраны 4 из 11 проектных марок. Три раздроблены, две пары объединены. [Разбор 12 позиций, 50 связей и двух OCR](</Users/qb/Documents/ChatGPT/Costerly/research/DETECTION_V10_APARTMENT_OWNER_RUN_2026_12_12.md>). [Публикация](RELEASE_HISTORY.md#detection-v10-опубликован-12-декабря-2026). Название выпуска в GitHub, Railway, Core и оболочке: **Detection V10**. Последний опубликованный релиз серии, Detection 9.1 от 9 декабря, имеет runtime `cf549469` и Railway deployment `cd5de023-3c16-4b09-b94e-a23616397b2f`. Производственная база V10 и точка возврата для всего приложения: All Projects V8.2, `f858ef08`. Сохранить принятые изменения Labor, Estimation, Projects и входа. [Чекпоинт Detection 9.1](DETECTION_V9_1_PRODUCTION_CHECKPOINT_2026_12_09.md) · [Чекпоинт All Projects V8.2](ALL_PROJECTS_V8_2_PRODUCTION_CHECKPOINT_2026_12_11.md)

| Этап | Состояние | Результат и критерий приёмки |
|---|---|---|
| 1. Сохранить прочитанный текст | [verified] Передача подтверждена в свежем прогоне для SF00386, P1 | Передавать источник, исходный текст, лист, рамку изображения и вид при однозначной привязке. Если координаты самой надписи отсутствуют или недопустимы, оставить их пустыми. Общая картинка может относиться к двум предметам. До подтверждения позиции текст служит подсказкой, размерные баллы за него не начисляются. На архивном 007/008 исправление сняло ложные 35 баллов за 990 мм. Координаты всех 422 локализованных записей сохранились. |
| 2. Подключить Google для парного сравнения | [verified] 13/13 пар исходных страниц и 4/4 пары кропов, P1 | Владелец сообщил о настройке `GOOGLE_VISION_API_KEY` в Railway и локально. Проверить доступ одним тестовым запросом. В контрольном запуске подавать один и тот же PNG каждой страницы в Mistral и Google Cloud Vision (`DOCUMENT_TEXT_DETECTION`). Сохранять отдельные ответы, размеры изображения, хеши, номер страницы, время, стоимость, ошибку или повтор под общим run_id. Сравнивать слова и их координаты с ручным образцом и исходным PDF. На период эксперимента File Review использует результат рабочего Mistral и открывается независимо от доступности Google. |
| 3. Развести первичное чтение и дочитывание | [verified] Две очереди отработали. При лимите 4 отложены три кандидата. Приоритеты pending, P1 | Обе системы получают исходные страницы. Поводом дочитать фрагмент служат регулярные повторы с подозрительной геометрией, отсутствующий важный размер или конфликт источников. Одинаковые модули мебели могут иметь одинаковый размер. Повтор сам по себе ничего не удаляет. Использовать готовые PDF и RapidOCR-свидетельства, дочитывать наименьший нужный фрагмент вместе с его подписями и выносными линиями. Для парного теста отправлять обоим один и тот же кроп с привязкой к листу. Первичный проход и повтор отдельных фрагментов имеют раздельные очереди, статусы и таймеры. Успешные страницы сохраняются. Смена профиля после таймаута отражается в полноте аннотаций. |
| 4. Довести свидетельства до сборки предметов | [verified] Передача подтверждена. Приёмка группировки частичная, P1 | Проследить цепочку «марка на плане → стрелка → подпись развёртки → область вида → сметная позиция». Подписи могут стоять за внешней рамкой. Прогнать Membership на сохранённых данных перед новым обращением к OCR. Сначала фиксировать виды, чтобы сравнить влияние каждого OCR, затем проверить полный Detection. Общий вид может содержать части двух предметов, повтор одного плана не увеличивает количество. По расхождениям отдельно определить, чего не хватило на входе и что потерялось в Membership. Решение о расширении модели принадлежности принимать по результату. |
| 5. Три UI-правки | Опубликовано и проверено в Chrome, фактический почтовый клиент pending, P2 | Подтвердить точный текст `Confirming Email…`, целую карточку письма слева с небольшим отступом и ссылку `forgot password?`. Проверить реальное письмо на широком и узком экране, завершение подтверждения в той же вкладке, отправку письма восстановления и переход по ссылке. [Согласованные UI-критерии](#три-правки-после-all-projects-v82) |

Контрольный PDF выбирается по SHA-256 содержимого. Переменная `GOOGLE_VISION_COMPARISON_SHA256` позволяет задать список через запятую или отключить пилот пустой строкой. Внутри одного run_id искать `ocr_comparison_manifest`, отдельные события `ocr_comparison_page_google` и `ocr_comparison_crop_*`. Ответы в gzip JSON сохраняются в частном хранилище, список попыток Mistral остаётся в `document_ocr`. Оба провайдера получают до четырёх спорных фрагментов на запуск. Остальные кандидаты записываются в отчёт. Контрольный запуск выполнен владельцем 12 декабря. Предложение к следующему эксперименту (pending, P1): на сохранённых островах проверить, что принадлежность к одной марке и ссылка на зону общего плана дают разные решения. [verified] Сравнение Google и Mistral на тех же 28 островах выполнено 12 декабря. Mistral дал 5/11 по составу в одном из двух повторов, второй достиг лимита. У Google оба ответа оборвались на штатных 6 144 токенах. Точность завершённой Google-сборки unknown. Все 107 контрольных чисел уже есть во входе из текстового слоя PDF. Предложение владельца о взаимной проверке двух OCR, pending P1. Предложено два последовательных опыта на тех же 28 островах: компактный набор общих и спорных чтений при прежней сборке, затем отдельная проверка связей с зонами общего плана. Приоритет дочитывания до решения Membership определяет влияние на состав предмета. Проверять точный состав 11 марок, завершение при прежнем лимите и время до File Review. Предложение, pending P1, для решения о сокращении Mistral: все 30 исходных подсказок Discovery в этом прогоне пришли из графических областей Mistral. Испытать базовый Mistral для областей и Google для текста с новым Discovery. Проверить вариант без Mistral отдельно. На листах 10/12 базовый профиль вернул 2/5 областей соответственно. Требование владельца к приёмке Detection 10.1: пройти весь существующий evaluation wheel. До сравнения зафиксировать принятый состав предметов и видов для каждого файла, проверить свежие Discovery и Membership и видимые рамки. Совпадение числа предметов само по себе недостаточно. Квартиру добавить к этим проверкам. [Результаты A/B и критерий сравнения](</Users/qb/Documents/ChatGPT/Costerly/research/DETECTION_V10_GOOGLE_MISTRAL_MEMBERSHIP_AB_2026_12_12.md>).

**Detection 10.1, active P1, локальная проверка квартиры.** Последний кандидат собрал 6 из 11 марок, включая обе межлистовые, 16 карточек. В предыдущем кандидате было 2 из 11, в V10 было 4 из 11. 03, 04, 10 фрагментированы, у 08/09 правильно распределены фасады, на плане локализованы только подписи. До выкладки восстановить ранее принятые 04 и 10, затем подтвердить физические границы 08/09. Вход Calculation проверен для 16 предметов; остальной набор документов проверит владелец позже. По просьбе владельца в ходе подготовки обновлять единую сводку и давать её в ответах по выпуску. [Сводка выпуска, подтверждённое поведение V10 и варианты для проверки](</Users/qb/Documents/ChatGPT/Costerly/research/DETECTION_V10_GOOGLE_MISTRAL_MEMBERSHIP_AB_2026_12_12.md>).

**Detection 10.2, active P1, опубликован, прогон владельца проверен.** Цель на квартирном PDF: 11 правильных пакетов, каждый с полным набором своих видов, физических зон и ссылок. Входная точка: 16 карточек, 6 точных составов в 10.1. Сохранить 01, 02, 05, 06, 07, 11, включая обе межлистовые сборки и раздельные размеры общих видов.
До исправления detail в двух финальных прогонах с полного исходника все 28 областей прошли сопоставление, полностью собраны 5/11 и 7/11 марок, 14 и 12 карточек. Физические зоны 06 и 09 расходятся с оригиналом. На двух страницах марки 02 независимо от классификации проекции совпали восемь размерных пар и их положения. [verified] Исправление detail для 10.2 проверено на этих сохранённых видах. Для локального узла нужны установленный родитель, физическая зона внутри него и видимое уточнение конструкции. При недостатке свидетельств сохраняется проекция или technical_drawing. Восемь совпадений на листах 4 и 5 снова связывают два пакета марки 02 при независимых фасадах и общем номере. Подтверждённая деталь исключена из этого способа объединения. Физические зоны общих видов и полный состав каждой марки требуют проверки. [verified] Опубликован 34b89420, оболочка и Core проверены в Chrome. В свежем изолированном прогоне квартиры 11 карточек, 8/11 точных пакетов, 27/28 видов. Марка 02 собрана. Открыты распознавание ссылок 08/09, пропущенный вид 10 и противоречие Unknown/source в Document Identity. В прогоне владельца run_e5926782eab646e3abb918570242cd39 совпали 28/28 видов и 9/11 пакетов, включая 10. Марки 08 и 09 разделены, но их участки общего плана сохранены как собственные изображения. Для 08 локализация промахнулась, для 09 из двух ожидаемых зон найдена одна. Контроль для следующих опытов: сохранить корректный состав остальных девяти, особенно владение участками у 05 и 06. [Сверка по всем 11 маркам](</Users/qb/Documents/ChatGPT/Costerly/outputs/detection-v10.2-apartment-20261212/owner-ui.json>). См. [журнал выпуска](RELEASE_HISTORY.md). Для нейтрального чтения лимит 2 048 на три области, при обрыве один повтор до 4 096. Живой контроль семи областей с 4 096 вернул полный ответ, две ошибки классификации остались. В повторе Document Identity завершённый ответ с увеличенным лимитом всё ещё нарушил правило Unknown/source. Исправление реквизитов остаётся в существующей задаче Document Identity. Два ранее существовавших падения тестов воспроизведены на исходном коммите. Сводные материалы и оверлеи перечислены в [контроле 10.2](</Users/qb/Documents/ChatGPT/Costerly/research/DETECTION_V10_GOOGLE_MISTRAL_MEMBERSHIP_AB_2026_12_12.md>).

- Discovery, марка 10, лист 12. В Fusion есть пять областей, в Membership дошло три острова. Сверять инвентарь видов с исходными областями и подписями. Отдельно проверять покрытие, если одна рамка поглотила несколько подписанных фасадов или осталась непокрытая часть контура. После адресной проверки восстановить три фасада и оба фрагмента Г-образного плана с исходными координатами.
- Membership, марки 03 и 04. К номеру и описанию из штампа присоединить подпись конкретного вида и относящиеся к нему выноски. Различать собственный вид, деталь этого изделия, соседний предмет и неустановленную принадлежность. Если вердикт «другой предмет» противоречит процитированной подписи или у двух видов совпадает характерный узел, направлять их на одну адресную проверку. Соседняя надпись, номер или один размер сами по себе не дают объединить предметы.
- Общий план, марки 08 и 09. Сохранять отдельные координаты подписи и физической области, которую показывает стрелка или к которой привязан вид по геометрии. Для 08 проверить фасад A и его зону, для 09 фасады B/C и их зоны. Слабая связь остаётся помеченной ссылкой, чужие и неподтверждённые размеры не передаются.
- Эксперимент: по одному изменению на сохранённых данных. Приоритет дополнительного чтения определяется пропущенным видом, противоречием владельца или отсутствием физической зоны. Зафиксировать число вызовов, стоимость и время по сравнению с 10.1. Затем два свежих запуска квартиры в одинаковом окружении с рабочими моделями OCR. Проверка по каждой марке, числу карточек, рамкам и данным каждого владельца; включить локальную проверку ориентаций. Изменения только в Detection и сборке уже существующего выходного пакета. Остальные файлы остаются для последующей проверки владельцем. Владелец одобрил сборку кандидата и тестирование на квартире. [Разбор 10.1](</Users/qb/Documents/ChatGPT/Costerly/research/DETECTION_V10_GOOGLE_MISTRAL_MEMBERSHIP_AB_2026_12_12.md>).

**Detection 10.3, публикация completed. Прогоны владельца через интерфейс pending, P1.** Версия `c2bc7594` подтверждена на оболочке и Core. [Журнал выпуска](RELEASE_HISTORY.md#detection-v103-опубликован-12-декабря-2026). Владелец принял результаты Ada и HSL 07, включая известное разделение N76B, для выпуска и следующих самостоятельных прогонов через интерфейс. Кандидат `80a322d8` сохраняет при HTTP 400 Membership ID запроса Anthropic, полную отправленную схему и её SHA, отпечаток запроса и версию в событии. Отказ проверен на воспроизведённом ответе провайдера. Для успешных прогонов доступны отпечатки, исходные гипотезы и итоговый состав. Document Identity и File Review включены. [Проверки Ada и HSL 07](DETECTION_10_3_ADA_HSL07_2026_12_12.md). Узкий повтор только при HTTP 400 о сложности грамматики, с теми же видами и ссылками, рассматривать для включения после проверки эквивалентности допустимых идентификаторов и успешного восстановления на отклоняемой схеме. Опыт по Ada сначала провести на сохранённых ответах, отбирая только размерные связи между различными итоговыми карточками, затем проверять адресный вердикт и стоимость на evaluation wheel. Изменение правил объединения требует отдельного решения по результатам опыта. Контроль квартиры по 11 маркам, составу видов и наличию всего 021 у 08 и 09. HSL 06 оценивать отдельно по завершению API и совпадению с 13 эталонными пакетами.

- Ada, active P1. Локальная 10.3 дала 2/2 карточки, production 10.3 снова дал три, с тем же разделением и тем же восстановленным запросом Membership, что и production 10.2. Перекомпиляция production 10.3 на подтверждённой 003/007 возвращает 2/2, когда пересобраны обе гипотезы с их доказательствами. Офлайн-код 9.1 с точным запросом и новым ответом 10.3 тоже даёт три карточки. Проверка безопасного автоматического отбора остаётся открытой. В общий аудит добавить явный вердикт для адресно выбранных сильных пар, опорные признаки с ID и итог валидации. [Повторный production-прогон](DETECTION_10_3_ADA_HSL07_2026_12_12.md#ada-через-опубликованный-интерфейс). В производственном прогоне 10.2 пропущена связь 003/007 между двумя частями одного предмета. На новых OCR и видах 9.1 и 10.2 формируют одинаковый запрос Membership. Пять контрольных вызовов Sonnet прошли эталон. Отдельная адресная проверка по просьбе владельца подтвердила 003/007 за 12,69 с и $0,009045. На исходном производственном ответе простое добавление пары дало три карточки, пересборка гипотез двух владельцев со всеми исходными свидетельствами дала два точных пакета. На двух принятых Ada отбор не требует дополнительных запросов. До включения в runtime проверить ложные объединения на разных предметах и ограничить отбор на больших файлах. Причинность конкретной правки для расхождения production не установлена.
- HSL 06, active P1. В 10.3 отказ повторился. Сохранена точная схема Haiku, включая дополнительный блок conflict_pair_decisions, 43 вида и 603 разрешённые ссылки в гипотезах. В принятом Labor 7.1.7 564 источника передавались текстом с предохранителем 96 для enum, а конфликтные пары не вошли в схему. Граница убрана в `2515418e`. Зоны и межлистовые решения добавлены в `53bdb16f`. Проверить отдельно управляемую компактную грамматику и вклад дополнительного блока. В рабочем повторе сохранить исходные ответы Discovery, ссылки, решения по конфликтам и локальную проверку. Отдельно проверить сборку 13 эталонных пакетов. Локальный контроль с архивным OCR завершён с 19 карточками. HSL 07, active P1. Свежая 10.3 вернула все виды N57. У восьми владельцев точные пакеты, на листе 11 три карточки вместо одного N76B. При сужении схемы потеряна марка N/76B. Предложение: проверить исходную рамку как контекст фрагмента на N76B и отрицательном примере Ada. Приёмка: 9/9 пакетов, включая схему расположения в N76B, Ada сохраняет 2/2. В production 10.3 три территории N76B уже у одного владельца. Из 12 карточек 7 точны, отсутствует полоса N57, три вида N60 разнесены, таблица страницы 9 ошибочно стала предметом. Оценивать воспроизводимость состава на этих трёх листах. Для пар с 95–100 передавать балл и совпадения, сохранять явный вердикт с источником. Испытать презумпцию принадлежности для сопоставимых видов с сильным независимым подтверждением и проверкой конкретных противоречий.

**Detection 10.4, публикация completed. Evaluation wheel active P1.** Через интерфейс Ada прошла 2/2 и 8/8. HSL 06 завершился после восстановления HTTP 400 и выдал 17/13, из них 6 точных комплектов. Проверено: лист 3 получил дубли после визуальной перепроверки, лист 4 потерял Г-образный план с размерами 324/394, который связывал фасады N27. Предложения: сопоставлять возвращённые области перед выдачей ID, возвращать общий план в пакет, проверять краткие формы известных ID, извлекать локацию из подтверждённых строк PROJECT с отдельной ссылкой на источник. [Разбор прогонов](DETECTION_10_4_VALIDATION_2026_12_12.md#прогоны-через-рабочий-интерфейс).

**Detection, стабильность состава на разных документах, active P1.** 11.15 (`5024d4c9`) опубликована на базе 11.14 (`37dad59a`). При уточнении сильной пары учитываем неопределённые проекции, сохраняем доказанные группы и связи, изолируем независимые отказы и записываем ответ и причину. [Сверка семи архивных прогонов](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/detection-11/11.14/local-coverage/RESULTS.ru.md) сохранила 340 пар. [Серия HSL 06](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/detection-11/11.15/RESULTS.ru.md) дала 8 × 82, 79 и 51 из 82 технических пар. На этих же ответах 11.14 дала тот же состав. Стабильность худшего прогона не достигнута. Приоритет владельца, уменьшить разброс первичных предложений Membership до восстановления. [Четыре прогона HSL 06](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/detection-11/11.15/audit/primary-stability.ru.md) дали 11, 21, 3 и 0 из 21 общей эталонной пары с баллом ≥95. После сборки 20, 21, 21 и 20. [Эксперимент А, HSL 06](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/detection-11/11.15/experiment-a/RESULTS.ru.md) completed, гипотеза улучшения первичного ответа по листам отклонена. По 10 повторов, 52 фиксированных вида. Среднее по гипотезам с доказательствами 61,1 → 29,6 из 82, минимум 48 → 24. После размеров минимум 50 → 63, среднее 77,8 → 74,1. Код отсёк ошибочные межлистовые связи. Среднее время Membership 13,85 → 35,66 с, цена $0,00697 → $0,02378. В продукт не переносили. [Эксперимент Б, HSL 06](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/detection-11/11.15/experiment-b/RESULTS.ru.md) completed, гипотеза стабилизации подсказками групп отклонена. При том же контексте 11 размерных групп покрыли 74/82 пары, но в 10 повторах первичный ответ в среднем 38,9 против 61,1, минимум 1 против 48. В Б04–Б06 отдельно объявлены 48–50 видов. После размеров 69,5 против 77,8. Среднее первичного запроса 9,15 с и $0,006663. 11.15 сохраняется. [Эксперимент В, HSL 06](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/detection-11/11.15/experiment-c/RESULTS.ru.md) stopped по просьбе владельца после 5 запросов из 10. Sonnet 4.6 ответил 2/5 (55 и 51 пара, после кода 82 и 79), два подтверждённых тайм-аута и один RuntimeError. Среднее полученных ответов 85,36 с и $0,218768. Устойчивость неизвестна, в продукт не переносили. Приоритет P1 остаётся за нестабильностью первичного решения. Проверена возможность объявить 50 из 52 видов самостоятельными без обоснований при полностью учтённых ID. [Эксперимент Г, HSL 06](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/detection-11/11.15/experiment-g/RESULTS.ru.md) completed, короткий ответ отклонён. В 10 повторах первично 19,7 против 61,1 из 82, после размеров 57,7 против 77,8. Уточнений запланировано 18 против 4, в Г не запускались. Потрачено $0,057592 из $1. Отдельный локальный опыт с полными ответами 11.15 и восстановлением однозначных ссылок по OCR внутри предложенной группы дал 50 → 82 после размеров в P01, остальные девять без изменений. Предложение P1 pending, проверить на сохранённых ответах квартиры, ADA и Furniture 2 до решения о переносе. Правило владельца, отсутствие связи само по себе не подтверждает самостоятельность или исключение. Посторонние острова могут полностью оставаться вне расчёта. Различение этих случаев пока не проверено. [Анализ повторяемости 35 архивных запусков](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/detection-11/11.15/stability/RESULTS.ru.md) completed. На 17 запусках одного HSL 06 сочетание двух признаков указало на все 39 листов с дроблением. На квартире в 10/11 запусках отмечен лист 8 с двумя отдельными изделиями. Это ретроспективный отбор, восстановление не проверено. [Групповая проверка на двух худших запусках](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/detection-11/11.15/group-review/RESULTS.ru.md) completed, частичный эффект. 8 запросов Haiku, 64,67 с последовательно, $0,010747. При замене локальных вердиктов на сохранённых комплектах HSL 06 (11.14) 30 → 16 карточек, 51 → 76/101 пар. Квартира (11.7) 19 карточек и 11/29 без изменений. Новых ложных объединений среди сопоставленных нет, 7 новых пар вне оценки. Отдельный контроль правила 11.15 по авторским номерам на старых ответах квартиры дал 15 и 19/29, не результат нового запроса. [Эксперимент Д на четырёх графах HSL 06 от 11.15](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/detection-11/11.15/experiment-d/RESULTS.ru.md) completed. Только отбор от 95 между разными владельцами с одиночным техническим видом. 15 запросов, $0,021434. С групповым обоснованием вместо мягких попарных запретов 21 → 15/15/13, 13 без запроса, 14 → 13, 15 → 13. Без потерь и ложных объединений среди оценённых, 7 добавленных пар вне оценки. Два max_tokens по N42 с безопасным сохранением исходной группы. В архивном контроле из 28 сработал только N60, все возможные пары внутри выбора эталонные. Владелец одобрил перенос Д в Detection 11.16 и публикацию. [Проверка 11.16](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/detection-11/11.16/RESULTS.ru.md) повторила результат на 15 сохранённых ответах и отбор на 28 контролях. Одно групповое уточнение на выбранный лист до рендеров, 2–6 видов, 4096 токенов, без повторов. Допускается пересмотр мягкого попарного решения при полном групповом обосновании. Защищены подтверждённые группы, явные конфликты, авторские номера и общие источники. [verified] 11.16 опубликована (`ba5febc0`). [Анализ пяти прогонов владельца](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/detection-11/11.16/audit/RESULTS.ru.md) завершён. HSL 06 дал 18/20/19 карточек и 82/46/91 связи из 101, квартира 15/13 и 17/22 из 29. Из пяти групповых уточнений четыре приняты, обрывов нет, на квартире отбор не включался. Цель стабильности не достигнута. [verified] На 9 страницах без Mistral после HTTP 502 из-за зависимости от его размеров потеряны координаты 3587 записей Google при доступных локальных размерах. [verified] 11.17, локально проверена передача координат Google по общей системе координат Detection при отсутствии страницы Mistral. [Повтор на архиве и разбор групп](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/detection-11/11.17/RESULTS.ru.md), 9/9 листов, 4859 записей Google с координатами после объединения совпадений, 0 без координат. Контроль масштаба на 62 успешных листах без изменений. Владелец согласовал публикацию 11.17 только с этой правкой Google. P1 pending, проверить результат на полных циклах после выкладки. Подстановка автора из метаданных PDF отменена владельцем, [проверка 34 PDF](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/detection-11/11.17/partner-audit/RESULTS.ru.md). Квартира №10, подтверждена потеря первичной группы при проверке обоснования пар. N298, уточнение пропустило исходную пару в первом из трёх прогонов. Изменения Membership не согласованы. Отдельно остаётся проверить тип плана 7. Гипотеза владельца о неоднозначности исходника не является поручением менять выборку.

**История проверки стабильности Detection 10.5 и 10.6.** Сверить расхождения HSL 06 с 7.1.7 на сохранённых входах и ответах. Приёмка требует независимости состава задач и итоговой сборки от технических границ пакетов. Локальный тест-фикс прошёл на архивном HSL 06: три схемы доставки сохранили 1 201 пару и тот же состав на зафиксированных ответах. Предлагаемый выпуск, этапы и проверка зафиксированы в [резюме Detection 10.5](DETECTION_10_4_VALIDATION_2026_12_12.md#предлагаемый-объём-detection-105). Локальная сборка 10.5 подтверждена до запроса Membership: 15 задач, 1 201 кандидат, одинаковое повторение P11. Проверены удаление дубля MR-01 и передача плана N27 при классификации. Свежий HSL 06 выполнен после отдельного разрешения: 14 предметов, 9/13 точных комплектов, N27 собран полностью, адрес проекта получен из PROJECT. Приёмка 13 предметов и 54 видов не пройдена. По прямому поручению владельца 10.5 опубликован в 17:54 по Израилю, продакшен подтвердил версию Core и оболочки. Evaluation wheel active. Сравнение маршрутов показало, что обе версии принимают дубликат на одном и том же ответе допроверки. Кандидат плана N27 дошёл до допроверки и был отнесён к фону. Шаги, порядок замеров и защищённые эталоны Ada, HSL 07, общий план квартиры и один предмет Furniture записаны в [плане стабилизации](DETECTION_10_4_VALIDATION_2026_12_12.md#предложение-по-стабилизации-сборки). Производственный HSL 06 показал 0,921284 USD до Naming и 250,5 с на сервере. P1 для следующей проверки — сравнить локальный контекст Discovery с 10.5 на одном OCR, сохранив глобальные кандидаты и очередь Membership. Измерить цену, время и состав на HSL 06. Ограниченный параллелизм сетевых задач и повторный расчёт только графа проверить отдельными вариантами. [Исследование и критерии](/Users/qb/Documents/ChatGPT/Costerly/research/DETECTION_CONTEXT_AND_RUNTIME_STUDY_2026_12_12.md). [Разбор цены и времени](DETECTION_10_4_VALIDATION_2026_12_12.md#производственный-hsl-06-в-105-цена-и-время). Кандидат 10.6 локально активен. Офлайн HSL 06 подтвердил сокращение текста на 86,62%, сохранение глобальной очереди и одинаковые входы Membership при перестановке и повторе. Свежий HSL 06 прочитал 15 листов, но остановился на геометрии после штатной коррекции на 118,5 с. Приёмка качества и цены полного цикла открыта. [Проверка 10.6](DETECTION_10_6_VALIDATION_2026_12_12.md).

**Detection 10.7, согласовано, локальная проверка active.** База `96748f6c` (10.4) со штатной сборкой и запасной схемой Membership. Сначала сверить чистую 10.4 с эталоном квартиры 10.2. На сохранённых ответах отдельно проверить подтверждённые дубли, опорные планы и сопоставление физических отрезков. Приёмка по владельцам видов: HSL 06 — 13/54 по 7.1.7, Ada — 2/8, HSL 07 — 9/33, квартира — 11 карточек, 28 видов и не ниже 9/11 точных комплектов с общим планом у 08 и 09, Furniture — один предмет с собственными видами. Для HSL 06 проверить завершение после отказа грамматики и измерить стоимость и время относительно 10.4. Расширение пакетирования и правила Calculation вне этого кандидата. В приёмку входят унаследованные правки Naming и File Review: подтверждённая авторская марка с суффиксом ровно один раз, обычное редактирование реквизитов с восстановлением при пустом вводе, очистка только технического Unknown при фокусе, отсутствие прогноза (F …) и три правки экрана подтверждения и входа. Предлагается отдельно перенести из 10.5 чтение адреса объекта из всего блока PROJECT. Document Identity обязателен в каждом цикле на любом языке. Проверить короткое имя с регистром бренда, подтверждённый адрес только самого объекта, отдельные Partner и Client и отображение в File Review на HSL и квартире. Приёмка свежих прогонов и публикация открыты.

**Detection, объёмные документы, предложение pending P1.** Владелец предложил гарантируемый по приёмке объём до 60 листов. Рекомендация: фиксированные схемы с локальной проверкой ссылок, адаптивные пакеты Membership по токенам, изображениям и решениям, короткий межлистовой проход и повтор только незавершённого пакета. Это отдельное архитектурное решение. Проверить 15, 25 и 60 листов с плотными листами и удалёнными ссылками, учитывая все страницы, выходные комплекты, цену, тайминги и частичный отказ. [Сравнение вариантов](DETECTION_10_4_VALIDATION_2026_12_12.md#предложение-для-документов-до-60-листов).

**Дополнения к Detection 10.1 по File Review и Processing, active, ожидают полной UI-приёмки.**

- P2, Naming и Document Identity, pending. Для HSL 07 исключить двойные марки вида `N57 N57` при наличии марки в названии модели. Проверить выбор категории по собственной подписи предмета N76B и чтение всей многострочной ячейки PROJECT. Уточнение владельца: `ROOMS` — бренд с исходным регистром, `Hasselelim` — адрес. Согласованное уточнение: короткое имя проекта, желательно одно-два слова. Адрес в это ограничение не входит. Добавлять адрес, если он указан для проекта, сохраняя исходный регистр бренда. Не использовать адрес студии или другого участника. Подтверждать имя и адрес отдельными ссылками на исходный текст. Для текущего однострочного File Review подходит формат `ROOMS · Hasselelim`. Двойная марка воспроизведена и на 10.2. Кандидат на решение — снять начальную копию подтверждённой марки перед добавлением штатного префикса. Отдельно сверить корректную роль студии и заказчика при наличии подписи. [Разбор на исходном листе](DETECTION_10_3_ADA_HSL07_2026_12_12.md).

- P1, реквизиты документа. На титуле контрольного PDF оба OCR прочитали `פרויקט Y` и `weitsman sellouk / design studio`. В прогоне Project name взят со стр. 6 из списка помещений/предметов, Partner со стр. 3 из полной HTML-таблицы. Принимать семантически подходящее значение поля в пределах ячейки, строки или блока титула/штампа, с подтверждаемой ролью источника. Цель для примера: `פרויקט Y`, `Weitsman Sellouk Design Studio`, Client `Unknown` до явного указания роли. Отделить адрес от краткого имени. Проверить значения от извлечения до сохранённого File Review, в том числе сохранение ручного исправления. Решение владельца для 10.1: каждый цикл Detection обязан вызвать модельный Document Identity для всех трёх реквизитов на любом языке, включая однозначные поля. Проверять по факту запроса и его исходу. Код готовит свидетельства и сохраняет результат с защитой ручных правок. В проде 10.2 подтверждён общий отказ из-за ссылки при значении Unknown. Для 10.3 локально канонизируем пустое поле и его источник, сохраняя проверку заполненных реквизитов. По запросу владельца добавлена локальная диагностика 10.3 в document_identity_deferred. Для каждого реквизита сохраняются предложенное значение, лист и место, исходная подпись, краткое свидетельство модели и решение валидатора. При отказе видны поле и причина, при нечитаемом ответе видны стадия и stop_reason. Проверены успешный ответ, отказ по подписи и обрыв ответа на фикстурах. Новый вызов модели для этой диагностики не требуется. Проверка свежего ответа модели в production остаётся открытой. Учитывать область каталога компании, связь проекта с партнёром и возможного сохранённого клиента; различать происхождение значений.
- P1, редактирование Project name, Partner и Client, уточнение существующей работы 3.17.4.8 описано в её записи. Проверить кликом внутри строки в живом UI, включая иврит, уход без ввода, очистку, обычную правку, выбор подсказки и сохранение.
- P2, убрать прогноз `(F …s)` из Processing и File Review и удалить код, обслуживающий только вывод или сравнение прогноза с фактом. У `forecast_seconds` есть отдельный потребитель в плане отображения прогресса. Сохранить фактические тайминги и проверить ход индикатора и завершение на обоих экранах.

**Membership 10.1, этап 4, active P1, межлистовые 02 и 07 подтверждены, остаются регрессии 04 и 10.** Владелец подтвердил первичное чтение и дочитывание, а также сохранение визуального входа Discovery и Membership. Предложение по сборке: различать принадлежность одному предмету, ссылку на зону другого или общего вида и контекст листа. Проверять обоснование для конкретных концов связи по печатной марке, выноске, физическим признакам либо повтору вида. Один общий аргумент для группы не должен автоматически давать все попарные объединения. В спорных местах сохранять неопределённость. Первыми проверить межлистовые 02 и 07, общий вид для 05/06 и план 021 для 08/09. В существующем пакете для Calculation сохранять собственные виды, подтверждённые зоны общего вида, точные ссылки на источники и роль размера или примечания. Повтор того же плана не увеличивает количество; данные чужой зоны не используются в расчёте. Порядок владельца для сравнений: принудительно внутри листа, далее ближайшие листы и затем более дальние. Использовать dimensional fingerprint в коде для отбора межлистовых кандидатов, ограничить модельный пакет уникальными обоснованными парами; явные ссылки автора проверять и при неполном отпечатке. Проверить лимиты размерных кандидатов 1/2/3 на вид по охвату связей всего evaluation wheel. Старт для проверки: радиус ±2 листа, минимум 2 разных совпадающих значения, до 6 полных размерных сравнений и 2 предложений модели на исходный вид плюс адресные ссылки. На квартире офлайн 20 полных сравнений и 12 размерных предложений при лимите 2. На квартире лишь 2 из 7 межлистовых пар с баллом 100 относятся к одной марке, у 07 все 4 межлистовые пары имеют балл 0. Общий план получает локальные связи после проверки разных предметов; несколько стрелок могут указывать на виды одного изделия. При отсутствии стрелок проверять уникальную геометрию и локальные размеры, при неоднозначности оставить контекст. Считать пары, полноту эталонных связей, вызовы, токены и время. В V10 в обязательном списке основного Membership только 27 внутрилистовых пар, 16 внутрилистовых слияний, 0 межлистовых. Для 10.1 предложено передавать отобранные межлистовые пары в явный обязательный список с результатом проверки каждой пары. Предметный пакет уже существует, дополнить его ссылками на зоны. Сначала проверить правило на фиксированных 28 островах с теми же OCR-свидетельствами. В полной приёмке пройти весь evaluation wheel и проверить пакет на входе Calculation.

**Ориентация документов, active P1, требование владельца для 10.1 и последующих выпусков.** Общий принцип Costerly закреплён в [архитектуре](ARCHITECTURE.md#document-orientation). Проверять поворот документа, листа, отдельного вида и подписи, включая смешанные ориентации и сканы с повёрнутыми пикселями. Критерий: после возврата в исходную систему координат совпадают прочитанные значения, принадлежность, ссылки, количество, область и входные данные расчёта. Первичная проверка в этом выпуске на квартире; проверка прочих файлов отложена владельцем.

**Пункт 10. Общий план, P1 active, подтверждено частично.** Новая роль существующего источника и связь предмета с зоной. Требование владельца: проверить историю несовместимых ID и корректность нового контракта до выкладки. Для старых пакетов, плана 021 у 08/09 и зон 05/06 проверить цепочку от Detection до результата Calculation, идентичность источника, изоляцию фактов и однократный учёт. Нормализация произвольного типа в текущей версии даёт unknown. [План и проверка входа Calculation](</Users/qb/Documents/ChatGPT/Costerly/research/DETECTION_V10_GOOGLE_MISTRAL_MEMBERSHIP_AB_2026_12_12.md>).

**Контрольный чертёж.** Исходный прогон квартиры занял 183,5 с, из них 121,2 с OCR. Из 13 листов два вернулись после 60-секундного таймаута в облегчённом режиме. Из 28 островов система создала 28 позиций. Ручной ориентир: 11 проектных марок, 27 основных видов на листах деталировки. Сверить состав каждой марки. В частности, 004/006 повторяют план, на листе 6 проверить 55/5 и исключить ложное совпадение 990 мм, на листе 8 разделить 05/06, на листах 9–10 связать A/B/C, на листе 11 разделить 08/09 по подписям, на листе 12 собрать части плана 025/026, на листе 13 сохранить 142/50. Общий план квартиры на листе 2 остаётся источником привязок. [Оверлей и карта 11 марок](</Users/qb/Documents/ChatGPT/Costerly/output/pdf/apartment-joinery-detection-overlay.pdf>)

**Как принять выпуск.** Сравнивать верно прочитанные числа и марки с правильной привязкой, пропуски, вымышленные чтения, покрытие страниц и аннотаций, повторы, ожидание в очереди, время API, время до File Review и стоимость всего цикла. Расходы провайдеров и доплату за дочитывание показывать раздельно. Для Mistral текущие $0,052 в журнале рассчитаны по единой ставке. На Ada сохранить две группы по четыре вида, на Furniture 1/2 сверить один предмет и состав его видов, на HSL проверить охват многостраничного документа. До публикации проверить итоговый SHA штатным release gate и всеми 11 браузерными наборами. После публикации проверить версии Core и оболочки, живой OCR обоих провайдеров и пользовательский путь. Выбор основного OCR остаётся отдельным решением после сравнения.

**Отложено по решению о приоритетах.** Автоматический выбор дешёвого режима по предполагаемому типу листа имеет риск пропустить важный текст при неопределённом выигрыше. В эксперименте V10 порядок страниц не определяет их роль. Глобальные таймауты и параллелизм проверяются отдельным экспериментом, если очередь останется узким местом. Маршрутизация правил Calculation по материалам и кэширование промпта относятся к своему потоку. [Исследование Detection и Calculation](</Users/qb/Documents/ChatGPT/Costerly/research/DETECTION_CALCULATION_ROUTING_2026_12_11.md>)

### Labor V5.20: общий контракт стоимости и совместной закупки

**3.17.4.25-.28, pending P1, owner-runV5.20не прошёл полную приёмку, исправление pending:** владелец4декабря прямо разрешил исправить общий механизм и проверить полный цикл на разных файлах дляCompany Catalog / Israel Reference / Assumption Fallback. Публикация разрешена только после подтверждения сохранения стоимости и отсутствия повторной закупки совместимых потребностей. Локально2033Python/30новыхconservation cases/11browser и36полных deterministic replay на3PDF прошли; clean exact-SHA remote2033/11/4shards, protected publisher, Railway ACTIVE и публичнаяCore/wrapperparity прошли. Runtime `cc653d76`. Полная recognition/quoteприёмка остаётся отдельной pending. Main5c011b74/V5.19сверены. [Границы и матрица](LABOR_V5_20_IMPLEMENTATION_2026_12_04.md). Исходная диагностикаV5.19сохраняется ниже; отдельная recognition/40mm/coatingпроблема не подменяет этот outcome.

**[verified] Последний owner-runV5.20:** run_a4bb67b2608a4ba4a70dc2b42043e0e4, furniture_corr.pdf,21:18–21:20Israel. Известные закупки1985ILS и проекция материалов2152.91ILS сохраняются; фасад236.74ILS больше не теряется. Но одна unresolved shelf issue отключаетPanel Sawдлявсех46панелей и автоматически включаетSubcontractor без согласованной закупки услуги:0.4h/25ILS вместо7.2037h/450.24ILS, причинно подтвержденоone-factorreplay. Фанера5mm:закупка1лист, раскрой2. Полкабезразмеров, две столешницы замененыодной1900×350;C21пятаядверь,9ручек/10петель. Итог3039.68ILSexVAT/partial не принят. ПроверкиV5.20доказали перенос выбранных сумм, но не полноту закупки/работ. [Разбор и evidence](LABOR_V5_20_OWNER_RUN_AUDIT_2026_12_04.md). Приоритет:согласоватьмаршрут/работы/услуги и закупку с раскроем; отдельнопривязкуфизическойгеометрии. Эта итерация только диагностическая.

**[verified] Разбор последних десяти версий завершён:** [исторический обзор](LABOR_V5_11_TO_V5_20_REVIEW_2026_12_04.md). Первоначальная рекомендация полного возврата к5.4 отозвана после сравнения Lev2 ниже. Подтверждённые дефекты furniture и сохранность checkpoint остаются в силе; откат не выполнялся.

**[verified] Контроль Lev2 V5.11→V5.20, та же company080 и байтово одинаковый PDF:** все9block envelopes совпадают, основные штуки деталей/фурнитуры сохранены; площади отличаются менее0.04%, кромка195.986→195.956м. Разница111→110parts rows, толькоpush_latch1→0. Старые20908.12₪ содержат ручныеMDF/oil,50hingesи10чAdditionalWork; текущие14822.03₪ используют готовуюCompanylaminated17. В одинаковых условиях текущего кода старое/новое распознавание14689.62/14822.03₪ (+0.9%), свежий итог точно воспроизведён. Общий развал Estimation этим контролем не подтверждён. [Протокол и количества](LABOR_V5_20_LEV2_COMPARISON_2026_12_04.md). Полный rollback к5.4 более не рекомендуется. Сохраняются исходные задачи привязки поверхностей furniture и согласования маршрута/закупок. Отдельное наблюдение: backing packing5→6листов при только уменьшении blanks, старая5-листовая укладка остаётся допустимой; источникpush_latchразницы и оптимизацияpacking pending, не новые утверждённые реализации.

### Labor V5.21: горизонтальные компоненты, выноски и Front handoff

**3.17.4.25-.28, pending owner acceptance P1, Labor V5.21 опубликована и технически проверена5декабря:** включает English worktop/shelf blocks, сохранение полок в Parts, Hebrew reference573concepts/1473aliases, общий механизм annotations до panel topology и Front→owner→Parts. Физический состав не задан по имени PDF; полки внутри корпуса сохраняют владельца;20/30/40 приоритеты проверки дерева, не hard cap. [Спецификация](FURNITURE_INDEPENDENT_MODEL_2026_12_04.md), [реализация](LABOR_V5_21_IMPLEMENTATION_2026_12_05.md), [root-cause/history](LABOR_V5_21_FRONT_AUDIT_2026_12_05.md).

**[verified] Проверено:**2080Python/6subtests. Final Adda:3ящика+1зеркало, угловой6ящиков+2зеркала+8выдвижныхполок/16rails с реальными owner IDs(B01центр/B03слева). Furniture2корпуса/4ящика/2поверхности столешницы/полка1900×200/светильник; Lev2 9корпусов/17дверей/5ящиков/3полкиB02. Все прежние role quantities furniture/Lev2 сохранены. Source ref пояснение восстановило20cm note без ослабления доказательств. Full C/I/A matrix3PDF×3tiers×initial/reopened/manual:27passed, сохранение известной стоимости/общей закупки/issued snapshots, no network/productionwrites.

Typed physical identities теперь передаются Locator, не фильтруются как free caps/plinth; owner требует unique projected source plane и native sides, uncertain остаётся explicit pending/conflict. Existing Parts Check проверяет physical disposition отдельно от готовности carcass. Сохраняются тонкие/hairline boundaries; annotation shafts/heads и text-owned plain/dot/circle отделяются без глобального stroke cutoff. Original source/unknowns/ручные данные/Detection/финансы/UI не пересобирались.

**[verified] Публикация:** runtime `db1ec1ddb1e6212da819d87bfd114b98ed00f564`,2080Python/11localbrowser/11remote browser/4clean exact-SHA shards; protected publisher, Railway ACTIVE `608c8a97-7fa6-4f16-a938-5adbc391f1a5`, правильный titleLaborV5.21 и actual Core/meta/executed wrapper/version.json/reload/secondary-tab handoff прошли. **Pending:** свежая owner-приёмка тестового выпуска и полная экспертная комплектность сметы. Отдельно остаются40mm/construction30, extraC21door и coating/route/полная экспертная геометрия; прежние8→4иdepthunknown закрыты, не оставлять их actionable duplicates.


**[verified] Свежий owner-run5декабря, приёмка частичная:** run_d50e2c6b44464862b0ffcb20e4316578, furniture_corr.pdf,179.410s server shell→ready вместо140.506sV5.20. Корпуса2/ящики4/внутренниеполки4 сохранены, C21fixed panel восстановлен, door5→4/hinges10→8/handles9→8. Полка1900×200 есть. Но worktop dimensions/cost unresolved: observation IDs ошибочно использованы как dimension source_ref; correction исправляет глубины, но повтор protected shelf с другой формой ref отклоняет всю коррекцию. Scoped offline replay подтверждает точную причину, horizontal request fingerprints equal; one-factor omit protected shelf восстанавливает1900×460/1110×360 без изменения остальных Parts. Full pipeline exact-request claim invalid:2upstream fingerprints differ. [Аудит и тайминг](LABOR_V5_21_OWNER_RUN_AUDIT_2026_12_05.md).

**Pending proposal P1, implementation not started:** изолировать корректировки компонентов и сохранить immutable protected siblings без потери независимых valid repairs. **Pending P2:** ускорить actual Estimation, прежде всего Understanding67s и preparation/catalog/persistence, без потери evidence. Raw requirements11→26/output2426→3996tokens;14новыхview-refтребований отклоненыOCR-ledgerвалидатором, accepted12. Согласовать compact output/source discipline, не ограничивать полезный состав и не ослаблять доказательства. Точный dwell82%не сохранён. Сам свежий прогон не доказывает стабильность C21 или корректность всей сметы; labor8.97→16.04h (в основномSheet Processing0.40→7.26h) требует отдельного recipe/route reconciliation. B02внутренниеwidth1046→687mm после исключенияfixedpanel, источник надо проверить отдельно; B01sizesсохранены. Никаких runtime/catalog/estimate writes или нового деплоя в диагностике.

### Labor V5.19: точечное применение evidence и выбор обработки

**pending owner acceptance P1:** Labor V5.19 технически опубликована4декабря, runtime `5c011b74`, Railway ACTIVE;2003Python/11browser/4clean exact-SHA shards и публичная Core/wrapper parity прошли. Владелец4декабря прямо разрешил следующую версию, публикацию и проверку. Sequential labelV5.19, GitHub main5b0c7c06/records14e537cb сверены, новый блок не создаётся. Scope .25-.28/.31/.32. [Матрица и реализация](LABOR_V5_19_IMPLEMENTATION_2026_12_04.md).

**3.17.4.25-.28, active P1, последний owner-run V5.19 разобран, корректность сметы не принята:** run_3786d5bf5f4e425cba68c414bf0e66a1, furniture_corr.pdf,4декабря19:23-19:26Israel.55Parts,4131.99ILSexVAT,partial. Причинный one-factor replay подтвердил потерю фасадных1.76334m²/200ILS на join demand_id ссуффиксом:assumption и part IDs безнего; это обнуляет UI и итог. C21неподвижнаяпанель стала5-йдверью, добавленыручка/2петли. Две столешницы/полка получили3отдельныхAлиста по200из-за неполногоpricingkey; canonical names заменены rawHebrew. Полка/свет/groove/profile теперь есть, handle fallback30подтверждён; толщина30вместоsource4cm и unpriced external coating остаются. [Аудит и воспроизводимый replay](LABOR_V5_19_OWNER_RUN_AUDIT_2026_12_04.md). Диагностический checkpoint сохранён; общий allocation identity и совместимая закупка реализованы в кандидатеV5.20по отдельному прямому разрешению выше. Source-labelled role/40mm/coating остаются pending, качество полной сметы не принято.

### Свежий owner-run V5.18: комплектность, стоимость и простой выбор маршрута

Уточнение владельца4декабря, утверждённая граница следующей работы: инструмент универсальный. Все относящиеся к распознанному предмету OCR/evidence должны сохраняться и применяться через существующий pipeline независимо от того, полка это, навесной шкаф или другой предмет. Не склеивать весь предмет в одно семантическое требование: отдельные материал/размер/операция/комплектующее сохраняют общий physical owner и связанные source spans. Владелец прямо запрещает широкую пересборку цикла/новый параллельный механизм: устранять только подтверждённые разрывы существующих Understanding→Parts→Demand/Labor/Resolver, сохраняя работавший контрольный набор. Проверки размеров уже есть; сначала локализовать конкретную неверную привязку/масштаб90mm и исправить её в существующем пути. Причина90mm пока unknown, один source ref и статус represented не доказывают правильность размера. Данные от4декабря не разрешают объявить всю геометрию непроверяемой или ввести новый Geometry Engine.

**.25-.28, pending owner acceptance P1, исторический разбор V5.18, подтверждённые исправления опубликованы в V5.19:** run_bdd05b21b964478f90a914d5adfc166f, company080,4декабря13:28–13:31Israel. Cycle completed/52Parts, source bound; shelf1900×200есть. Owner-приёмка общей сметы не пройдена: LED/паз не применились, R20не попал в работу, acrylic facade finish не оценён. Точная причина LED: all-role guard требует ещё не созданныйled_strip_run, затем line-local keyword теряет продолжение תאורהиз следующегоOCR блока. Двухфакторный saved-source replay подтвердил оба барьера, identity hypothesis отвергнута. Worktop ready-panel recipe не передан, поэтому проходит Oak20пригеометрии30; полка уже проверяет толщину и уходит в A200. Exact one-factor replay отсёк20mm после передачи той же ready-panel семантики. Source worktop4cm не связан; правый фасад90mm вместо360и закупка1000mm для1900mm остаются неверифицированным физическим решением. Coating external/unpriced,17.07hчастичны. [Диагностика и первичные источники](LABOR_V5_18_OWNER_RUN_AUDIT_2026_12_04.md). Разбор не меняет runtime/данные и не разрешает filename-specific patch или ослабление проверки.

**3.17.4.31, active P1, цена30ILS/шт для обычной ручки прямо утверждена владельцем4декабря:** в actual owner-run200ILS взяты из общего runtime estimator allowance, а не из найденной каталожной строки. Точечная реализация должна установить30ILS/шт для fallback семейства hardware_handle; существующие явные Company Catalog цены имеют приоритет, остальные material allowances не меняются. Если есть именно каталожная generic handle позиция с200, менять только её после точного сопоставления, не произвольные дизайнерские/длинные ручки. Это не разрешение снижать все материалы до30. Исследование и прежняя рекомендация сохранены в [разборе](LABOR_V5_18_OWNER_RUN_AUDIT_2026_12_04.md). Реализация опубликована в Labor V5.19; локальная/remote/live проверка прошла, owner-приёмка pending.

**3.17.4.32, active P2, прямой запрос повторно подтверждён владельцем4декабря, depends .28:** упростить Sheet Processing до одного выбранного маршрута In-house / Subcontractor, оставить Elements, убрать видимую сравнительную перегрузку и Subcontractor sheet rates. Изменение выбора автоматически и согласованно меняет материалы/работы, Project и новое КП; In-house сохраняет своё применимое производство, наличиеCNC не требуется для Panel Saw. Для stock-inclusive подрядного комплекта исключать только включённые листовые материалы/обработку/внутренний труд, сохраняя фурнитуру, свет и прочие отдельные элементы. Это новый persisted route choice, текущий экран лишь сравнивает варианты. Сверка последнего номера как для .31, .32ранее не использовался. Зафиксировать полную сценарную матрицу до патча по UI contract; функциональное упрощение уже прямо утверждено, повторная общая просьба разрешить его не нужна; ручные dirty edits, Save/Approve, смена маршрута/возврат/повторное открытие, quote missing и отсутствие двойных затрат должны пройти. Реализация опубликована в Labor V5.19. Изолированная1280/390проверка подтверждает оба направления,269ILS вместо1000ILS включённого stock, восстановление после ошибки/retry и сохранение других dirty edits. Remote11browser/2003Python/live parity прошли; owner-приёмка pending.

### Labor V5.18: ручное имя, полнота компонентов и стандарт панелей

**pending owner acceptance P1, Labor V5.18 технически опубликована4декабря2026.** Продолжение3.17.4.6: последнее ручное имя при Enter/blur/быстром Continue попадает в готовый Project snapshot и durable canonical entity, без блокирующего read/write на переходе; поздний Naming не затирает ручной выбор. В тот же outcome входит заголовок `Project: Название` по прямому запросу. .25-.27: отдельная физическая полка и поверхности столешницы внутри уже locked коммерческого объекта, корректная принадлежность наблюдений/источников/размеров, ограниченная перепроверка спорной связи и контроль полноты до Parts/Demand, без ослабления strict validation или смены Detection grouping.

**3.17.4.30, pending owner acceptance P1, новый default панелей для Израиля опубликован.** Remote main bcc58641 / branch563cfae2 проверены, .29 последний distinct outcome, .30 ранее не назначен. Владелец заменяет обычный fallback MFC/LDSP17 на двухстороннюю ламинированную фанеру17mm для компаний Израиля, включая Wooden Heart080; явные материалы/толщина в source и ручные выборы сохраняются, тонкая backing5mm отдельно. Исправить единое canonical имя и свойства Company Catalog, совместимость Resolver и Israel Reference, не делать подмену по одному display label. Точный SKU компании93990486-4d71-4dc1-a7b5-a5f9e8bd3988, исходная строка `טווין 17 ממ 2* דימנוד`; цена110ILS/лист2440×1220, безНДС, offer36e23c6e-be2d-4ff7-b26e-c200be78ea19. Владелец прямо разрешил распространить эту позицию/цену в общий израильский каталог. До записи проверить raw source и точное соответствие каталожной сущности; existing issued snapshots не переписывать.

Уточнение владельца4декабря: готовая облицовка, только кромление, без дополнительного покрытия. [Исследование Twin17](MATERIAL_TWIN_17_RESEARCH_2026_12_04.md): подтверждён поставщикBoktos и110ILS/лист, изготовитель/точныйтип ламината unknown. Не повышать candidate-brand Dimanud до verified. По последующему уточнению владельца Diamond остаётся в raw/provenance как обозначение покрытия/декора, ошибочный candidate-brand снимается у точногоSKU. По последующему уточнению владельца декор ассортиментный, не участвует в подборе и цене этой позиции. Правило «основа → толщина → стороны → покрытие/декор» реализуется узким дополнением существующей нормализации Price Sources по последовательным уточнениям владельца, без новой архитектуры/parser replacement. Контроли:1*/2*,галуй, количество/формат, разные декоры с одним ключом. Явная сырая фанера под лак/масло и готовая ламинированная фанера сохраняют разные варианты в существующем редакторе. Новая позиция добавляется к прежним6вариантам, они не удаляются.


Проверки: actual owner saved source replay и fresh recognition, источник каждой принятой полки/поверхности/размера, name race Enter/blur/immediate Continue на реальном authenticated flow, позитивный выбор Company Catalog и Israel Reference в другой компании, explicit MFC/raw plywood/thickness/user choice/backing controls, общие canonical labels, full mandatory exact-SHA UI gate и official artifact, actual Railway/Core/wrapper. Полный принятый checkpointV5.4 сохраняется; technical rollback remote tag labor-v5.17-before-v5.18 -> bcc58641. Посторонние dirty notes41/71/52 защищены.

Проверенная публикация: Runtime `5b0c7c069d8b925ced9887a840b34f7c08a3ec3d`, build `labor-v5.18-b20261204103312-names-components-laminated-plywood`. Local1980Python/6subtests и все11browser suites passed (675.309s). Clean exact-SHA GitHub1980Python/11browser/4shards passed (287.142s). [UI gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47323714344/job/145012112019). Official artifact15836466557, SHA256 `6ae74c9562d37a57cd7b7f202e25c2ca2cfba9f274087216d46c0e50f9407f68`, CRC/shard hashes/reaggregation verified. Strict main/no-bypass protected publisher passed. Railway ACTIVE `467409f2-ef10-402a-ba4c-45b5178c2971`, title `Labor V5.18: review names, source components and laminated plywood`. Actual Core/meta/executed wrapper/version.json/reload/secondary-tab/zero-Core-before-grant/handoff passed 2026-12-04T11:26:05.546Z. Точная каталожная миграция committed и независимо перечитана: Company080 и Israel Reference, Laminated plywood17mm two-sided,110ILS/лист2440×1220 exVAT. Исходная private offer цена/raw17reference/issued history не переписаны. Technical rollback:remote tag labor-v5.17-before-v5.18 -> bcc58641 и сохранённые каталожные before evidence; полный принятый продуктовый checkpointV5.4 сохранён. Owner acceptance тестового выпуска и полная точность Estimation pending.

Результаты тестового выпуска: свежая furniture_corr полка1900×200 и две worktop поверхности1900×460/1110×360, final-code сохранённые Parts reports совпали. [Протокол V5.18](LABOR_V5_18_IMPLEMENTATION_2026_12_04.md). Fresh Adda всё ещё содержит11unresolved material requirements, известный furniture_2 blocker3.17.4.20 не закрывается. Общая полнота Estimation и owner acceptance остаются unknown/partial независимо от релиза.

### Остановка Detection на несовместимых рамках furniture_corr

**3.17.4.29, pending P1: реализация и тестовый выпуск Labor V5.17 verified, owner-приёмка pending.** Владелец утвердил предотвращение сбоя рамок: ранний общий guard до Membership, восстановление уникального source envelope с сохранением физического core/IDs/соседних видов, иначе максимум одна адресная координатная перепроверка на документ и строгая повторная валидация. Runtime больше не подрезает core, не выдаёт ложную успешную оценку и не повторяет correction бесконечно. Точный сбой furniture_corr восстановлен без дополнительного запроса: fresh Membership/Estimation1предмет/52детали/8material lines. Независимый свежий Discovery реально вызвал одну коррекцию title block и завершил Estimation:1предмет/53детали/6material lines, worktop material unresolved, качество partial. Adda/Lev2 frozen geometry неизменны/0дополнительных запросов; локальный Materials/Labor/Overhead положительный, persist=False/сеть запрещена. Техническая публикация: runtime bcc586418e3c5e7886dfca9a069c9f7d72ade992,1932Python/11browser/4clean exact-SHA shards, official artifact и actual Core/wrapper/reload/handoff verified. Railway ACTIVE под правильным названием Labor V5.17. Rollback remote tag labor-v5.16-before-v5.17 -> cb2bd450, full acceptedV5.4 сохранён. Владелец выполнил новый V5.17 прогон run_7174eca9f61e49958b3e61306a5c5181: Detection и весь цикл завершились, guard получил валидные рамки, прежний сбой не повторился. Полнота результата не принята: верхняя полка потеряна позже в source-component binding, разбор и следующий scope сохранены в .25-.27; повторять тот же прогон ради .29 сейчас не требуется. Не смешивать с .20 (группировка шкафа) или .25-.27 (полнота Estimation). [Протокол](LABOR_V5_17_IMPLEMENTATION_2026_12_04.md), [диагностика](DETECTION_CORE_BBOX_FAILURE_2026_12_04.md).

### Системная перестройка ядра MVP для ивритских документов

**pending P1, Labor V5.16 технически опубликован; owner-приёмка качества расчёта pending.** Владелец уточнил: требуются системное переустройство продукта и общие правила корректной работы, не набор исправлений под furniture или другой конкретный файл. Иврит становится основным языком MVP, пилотов и первых клиентов. Диагностика3.17.4.23 остаётся доказательством разрывов и источником проверок, прежняя последовательность локальных ремонтов больше не является предлагаемым планом работ.

Предложение агента: единый действующий контракт от полного source evidence через требования с областью действия к модели изделия, геометрии/конструкции, Material Demand, закупке/операциям и одному финансовому результату. Каждый значимый source clause должен быть применён, учтён допущением, признан нерелевантным с причиной или сохранён как конфликт/неопределённость. Нельзя молча терять примечания на границе стадии. Существующие immutable input/evidence, Detection identity, Company Catalog/Israel Reference/Assumption Fallback, детерминированные движки и история сохраняются, реализация перехода утверждена владельцем в Labor V5.16; результаты и ограничения фиксируются в протоколе выпуска. Основной результат MVP остаётся автоматической предварительной оценкой; более строгие ограничения на выпуск КП не утверждены и не должны подменять прежнюю политику оценочных допущений.

Иврит как основной вход: оригинальные цитаты/страницы/координаты и единицы сохраняются, общая предметная семантика отделена от языка отображения; распознаются назначение материала/отделки, кванторы, исключения, аналоги, общие и локальные условия. Общие требования извлекаются один раз на файл и адресуются соответствующим предметам/узлам. Геометрия поддерживает классы размерной нотации и разные типы PDF/изображений; evidence/derived/assumption/unknown/true0 не смешиваются. Потребность в материале и закупаемый SKU/формат разделяются; распределения не пересекаются, сохраняются слои материала, Front Panels, форматы, ручные изменения, количества и суммы. Правильность проверяется по ручным эталонам разных клиентов/типов документов, смысловой эквивалентности языков, сохранению требований, конструкции/потребностей/операций, инвариантам финансов и реальному свежему циклу. Число контуров/успешный JSON/проход UI gate сами по себе не критерии качества Estimation.

Уточнение владельца: наложить перестройку на существующий продукт. Основной scope находится в контрактах Estimation (Analyze/Geometry/Composer/Demand и stock identity), существующие Detection/immutable handoff/движки/UI/history сохраняются. Начинать с договора на вход/результат Estimation; отдельная ошибочная группировка видов остаётся задачей Detection. Карта модулей добавлена в тот же отчёт. Дополнение к предложению по вопросу владельца: единый версионируемый ивритский отраслевой словарь/алиасы с каноническим понятием, сокращениями, вариантами написания, контекстом/неоднозначностями и примерами. Расширять existing taxonomy/normalization, сохраняя supplier/company scope и единственный Resolver/Engine; словарь не заменяет понимание количеств/условий и не отбрасывает неизвестные исходные термины. Это рекомендация, реализация не утверждена. Следующий проектный результат: согласованный единый контракт сущностей/стадий, карта источников и неопределённостей, матрица качества на репрезентативных ивритских источниках и план последовательной миграции с измерением времени/стоимости. Номер нового блока/работы и версия не назначены, переход требует согласования scope по правилам нумерации. Полный перевод UI/КП на иврит отдельно уточняется; корректное сохранение Hebrew/mixed-direction исходных названий/текста требуется в любом UI языке. Новый parallel pipeline, новые модельные вызовы, схема БД, UI notices, runtime/deploy в этой итерации не выполнялись. Детали предложения добавлены к [разбору3.17.4.23](ESTIMATION_V5_15_LATEST_CYCLE_AUDIT_2026_12_03.md#owner-direction-systemic-product-redesign-proposal).

**P1, pending, предложение по оценке универсальности после Labor 6.10.** На небольшой серии ранее не использованных заданий пилотной мастерской сравнить время до пригодной предварительной сметы с ручным расчётом. Отмечать пропуски крупных предметов и дорогих позиций, допустимые допущения, ручные исправления и случаи, когда мастер начинает расчёт заново. Задания этой серии сохранить для контрольной оценки. Новые платные прогоны и изменение целевого сегмента требуют отдельного решения. При диагностике сверять неопределённость геометрии с выбором производственного маршрута и проверять, что смена отображаемого имени без смены категории сохраняет материальные потребности. Отдельно измерить стоимость пригодной сметы с учётом неудачных попыток, ожидания и правок. В исследовании предложено сначала сравнить два входа в тот же расчёт для корпусной мебели: подтверждённый мастером состав и автоматическое извлечение с возможностью исправить состав. Замерять активное время отдельно от ожидания, полноту коммерчески значимых строк и повторное использование мастером. [verified] Локальный контроль Material Engine на 6.8 оценил один лист при 2,70 м² и два при 2,71 м² без размеров отдельных деталей; при переходе закупочного порога нужно уточнять источник или показывать неопределённость оценки. Производственный раскрой остаётся отдельным результатом. Новый архитектурный scope и платные прогоны не утверждались.

**Откат Labor 6.8, P1 pending owner acceptance, опубликован 6 декабря.** Точный runtime исходной 6.8: e8c2ec03083d32883fccd45f8db94f5695246a3b. В 6.8 два живых Furniture 1 (run_379063756a064c369f710822d2577372 и run_188e5c16c5d048d1a8a69052b089e598) сохранили ₪7 732,47 до НДС; второй показал Pending при готовой смете. Furniture 2 run_aa1da7641c4d4bda9715dde3b1d0ba9c дал один Wardrobe, ₪2 782,82. Ещё один Furniture 2 на 6.8 дал ₪2 782,73. [verified] Версии подтверждены по build в сохранённых строках себестоимости, обе суммы до НДС. Откат возвращает также известные риски Pending, OCR и прежнюю обработку края Geometry. Кандидат отличается от исходной 6.8 только метками билда и TODO. [verified] Коммит a6b0912aaa7469c7388f4801b01d7365f83d9a9a прошёл GitHub UI release gate (run 47681996248, job 146186816749) и опубликован через обязательную защиту main. В 20:03 Core и wrapper отдали labor-v6.8-b20261206175450-rollback. Локально прошли 2167 Python-тестов и 6 subtests, сохранённый Furniture 2 дошёл до Parts Check. Новый живой расчёт не запускался.

### Скорость и устойчивость Detection и Estimation

**Исследование маршрутизации, completed, P1, 11 декабря.** По запросу владельца сверены текущий путь, пять production-смет, исторические HSL и внешние бенчмарки. На три стадии Parts Check пришлось 78,0% входных токенов. Предложение агента, pending P2 после проверки повторяемости: на существующем реестре в теневом режиме подобрать правила и доказательства по предмету, узлу и спорному вопросу, с расширением при неопределённости. Отложенное кэширование префикса проверить после стабилизации запросов. Решения о реализации и платном сравнении пока нет. [Исследование и критерии](</Users/qb/Documents/ChatGPT/Costerly/research/DETECTION_CALCULATION_ROUTING_2026_12_11.md>).

**Перегруженные квартирные чертежи, исследование исходника completed, контрольный документ Detection V10.** 11 декабря владелец предоставил [столярный комплект квартиры](</Users/qb/Desktop/מרים אברמוביץ נגרות 05.08(1).pdf>) и запросил оценку достаточности данных. При визуальной сверке 13 страниц установлены 11 проектных марок נ-01…נ-11, общий план на стр. 2 и деталировка на стр. 3–13. Набор пригоден для предварительной сметы с допущениями производителя. Для будущего контроля: объединять A/B позиции 02 и A/B/C позиции 07, разделять 05/06 и 08/09 на их общих листах; у 11 на плане указан шкаф для полотенец, его размеры и отдельный вид не подтверждены на стр. 13. У 03 учитывать границу с кухней. Отдельно согласовать объём поставки камня и специальных комплектующих.

Свежий production Detection на том же SHA-256 (run_99a3e9b2185a4f7ba1b1a47ef96b15f9): 13/13 страниц OCR, стр. 2 и 9 со второй попытки, 183,5 с серверного цикла, $0,141271 вместе с Naming. План стр. 2 классифицирован как document_context. Из 28 видов до Naming образовано 28 самостоятельных позиций; 59 supporting_relation, 0 принятых объединений. На стр. 12 одна марка 10 дала 5 позиций, на стр. 13 план и фасад тумбы 11 дали две Bathroom vanity. Detection не прошёл сверку с 11 проектными марками. [Постраничный оверлей и ручная карта 11 марок](</Users/qb/Documents/ChatGPT/Costerly/output/pdf/apartment-joinery-detection-overlay.pdf>) проверены по исходнику и координатам прогона. На листах 3–13 все 27 основных видов попали во внешние рамки, Г-образный план разрезан на 025/026. Общие виды 012/013 относятся к частям 05 и 06, 021 к 08 и 09. Из 59 связей 56 основаны только на совпадении размеров, 3 только на сходстве компоновки. Прямых принятых связей по маркам нет. Гипотеза 022–026 пришла без доказательств. Контроль предмета 03: у 007/008 граф нашёл 990 мм (35 баллов), у 007/009 и 008/009 размерный балл 0. На фасаде 007 и разрезе 008 вручную читаются корпус 55 см и цоколь 5 см, на 007/009 совпадает скруглённый торец. У 02 пары 003/005 и 004/006 получили 100 размерных баллов без объединения.

Аудит сохранённого OCR: из 15 отправок Mistral два таймаута ожидания заголовков через 60 с (стр. 2 и 9), обе страницы восстановлены HTTP 200 в профиле evidence без аннотаций внутри изображений. RapidOCR завершил 13/13. В 140 из 593 исходных аннотаций Mistral на остальных 11 листах координаты вышли за 0…1000, из них 118 на стр. 6. После нормализации 16 из 438 записей привязаны ко всей картинке, включая «99» для 007. Связь 990 мм между 007 и 008 недостоверна. Локальный повтор на сохранённых данных подтвердил, что адаптер распознал невалидную рамку 007 и выставил source_image_bbox_legacy. При сборке факта для Detection теряется coordinate_basis, поэтому рамка всей картинки попадает в числовой инвентарь как координаты надписи.

Владелец одобрил сохранение контекста OCR. Обработка реализована локально, статус active до проверки свежего ответа: при отсутствии или недопустимых координатах у надписи нет точной рамки. Сохранены лист, текст, координаты исходного изображения и связь с видом при однозначном полном вхождении. Числовой граф и проверка доказательств исключают такие записи. На повторе архивного и заново нормализованного ответа ложные 35 баллов за 990 мм стали нулём, все 422 исходно локализованные записи сохранили координаты. Сверка 55/5 на фасаде 007 и 142/50 на плане 028 прошла. Общий фрагмент и контекст на уровне листа проверены в регрессионном тесте. Локальные проверки прошли: 2 525 тестов основного набора, все 11 браузерных сценариев в двух запусках. Прод и свежий вызов Mistral в эту проверку не входили. На 007 запись «238» повторилась 123 раза с регулярным шагом Y=80. Согласно [описанию Mistral](https://docs.mistral.ai/studio/document-processing/annotations), аннотация заполняет пользовательскую схему по изображению, штатной позиции извлечённого значения она не возвращает. Реальные размеры 55 и 5 см присутствуют в обоих видах, в Detection только у 007 из native PDF. Контрольные позитивные примеры: на листе 11 текст Mistral содержит подписи A [08], B [9], C [9], на листе 13 план содержит 142 и 50. Проверка Calculation открыта. Передача марок и эталон группировки входят в план V10. Решение о расширении модели принадлежности принимается по сверке. [Критерии выпуска Detection V10](#detection-v10-план-следующего-деплоя).

**История 3.17.4.43, Labor7.2.6 / свежая Ada source-quality acceptance не пройдена:** технический reader и публикацияb72bea1b проверены, сохранённый контроль и live run774de079 завершаются безTypeError. Полный анализ10декабря: правильные2предмета/8видов/4страницы/71normalized dimension records, но79из92Parts rows с missing dimensions (прилавок12/24, витрина67/68). [verified] Непосредственно перед этим resolve_casework_group отправляет текущие3банка/2зеркала в straight_casework, поскольку сборщик не выдал drawer_and_pull_out_bay; straight допускает только1банк/1зеркало и возвращает пустой результат. Critical geometry исключает native source_labelled_drawer_bank/mirror_upright по basis-filter; отдельный one-factor control подтвердил0eligible nodes→1при смене только eligibility label в памяти. Реальные1000/2000assigned to wrong shelf axis, глубины408/458были предложены какthickness и заменены17мм. Недостающие основные площади заменились200ILS/piece, потеряны рассчитанные остекление/LED/зеркала/покрытие витрины. Materials, труд, overhead и external coating арифметически сходятся в12852.28ILS exVAT, это частичный состав, а не принятая смета. Старые133строки витрины/8дверей/стеклянная детализация не считаются безошибочным ручным эталоном. Outcome следующего предложенного ремонта: все экономически значимые native/orthographic nodes и зависимые Parts получают source-bound или обоснованно estimated geometry, размеры не теряются и не повторно перенормализуются. Согласование owner/physical axis должно предшествовать «подтверждению» размера. Отдельные follow-ups по semantic material identity, сохранению glass/LED/наружной заглушки и mounting kit/slide class описаны в [полном аудите](ADA_LABOR_7_2_6_OWNER_RUN_AUDIT_2026_12_10.md). Это readonly-анализ, новые runtime/model/DB/deploy изменения не выполнялись; предложенные исправления ещё не начаты. [Релиз](LABOR_V7_2_6_BLOCK_SOURCES_2026_12_09.md), [диагноз TypeError](ADA_ESTIMATION_PENDING_INCIDENT_2026_12_09.md). Работа3.17.4.43 целиком не закрывается.

Продолжение 3.17.4.43, 10 декабря, active P1, Labor 7.3 / кандидат7.3.1: согласованный общий договор узлов/Part IDs реализован в отдельном checkout. Сохранена V5.21 annotation exclusion и тонкие физические линии. Labelled сохраняет сноски, независимые pull-outs и зеркала; native bases допускаются к critical geometry; спорные проекции отклоняются локально, введена защита размеров по существующему basis, недостающие оцениваются явно; свежая проверка ниже выявила недостаточность этой защиты. Furniture1/2 на одинаковых сохранённых ответах сохраняют состав и геометрию. Ada на сохранённых и трёх новых ответах восстанавливает зависимые стеклянные детали; source-quality acceptance ещё не пройдена. Владелец сузил текущую проверку до Furniture1/Furniture2/Ada. Опубликован54e018c1 через protected publisher; обязательные2419Python/6subtests/11browser прошли локально (после environment repair) и exact-SHA в GitHub. Railway title, Core/wrapper/version.json/reload/secondary handoff проверены. Технический release completed, source-quality acceptance failed на свежем owner run4dfb8cc5: витрина49851.54ILS exVAT, глубины2155/1125вместо458, coating173.598302m². [verified] Binder доверяет physical-axis label модели, измеряет union контуров; claims пересоздаются между initial/correction, первая construction_assumption защищается как подтверждённый размер. Boundary probes подтвердили cross-pass ownership gap и front horizontal span→depth. Следующий предложенный ремонт: физическая ось/владелец до измерения, привязки всего цикла и пересмотр только оценок; без hardcode458, без остановки расчёта. В этой аналитической итерации runtime/БД/проекты не менялись. Подробности и суммы в релизной записи. Исторический conservation verifier не учитывал subcontract_total, диагностический контроль исправлен без runtime changes; сам verifier остаётся follow-up. Business cap64, широкий входной набор HSL/Page23 и прочие предложения полного аудита остаются отдельным незавершённым scope, их закрытие не заявляется. [Реализация и проверка](LABOR_V7_3_NODE_CONTRACT_2026_12_10.md). Свежие Furniture10декабря проверены: Furniture1source composition failed (Front C20найден, review fixed_surface безусловно удаляет физическую панель; правый bodyраспался,4вместо5physical tall fronts,6вместо4shelves). Furniture2основная геометрия/510-1010-1010shelves/8hooksсохранены,1615vs1620небольшая оценочная разница. В следующий предложенный ремонт включить сохранение physical identity/assembly при смене motion role, не принуждая неподвижную панель стать дверью. Разбор в benchmarks/furniture/OWNER_RUN_AUDIT_2026_12_09.md; owner не разрешал новую реализацию в этой аналитической итерации. Предложение следующей версии уточнено10декабря: факт/доказанная привязка/пересматриваемая оценка, evidence-based merge вместо first-wins, cycle-wide projection claims, физическая панель отдельно от motion role, адресная correction и непрерывный расчёт с допущением. Scope/приёмка описаны в LABOR_V7_3_NODE_CONTRACT_2026_12_10.md, раздел предложения. Статус proposal, runtime не менялся. Владелец повторно подтвердил универсальность без подстройки под файлы. Hook audit: текущие8получены специализированным code recovery по literal note+единственному ряду круговых native symbols, не model count; filename/hash/8константа не используются. Эвристика формы ограничена, её универсальность не принята; изменение ранее отложенного hook recovery не начиналось. Глубокий specialization audit10декабря завершён: Front уже имеетcoat_hook; дополнительные узкие ограничения найдены в native/raster shelf recovery, стеклянных коробах, группировке каркасов по3, drawer-count→bay-count и caption gates материалов/closure. Восемь групп локальных проб подтвердили указанные ветви, это не восемь новых production сбоев. Прямая перезапись source_note_dimension1010воспроизведена на fixture, последнийFurniture2свою510/1010/1010сохранил. Пользователь просит подготовить предложение, не реализацию: существующий Front/Inventory/реестр принимает presence/group/count; helpers дают evidence, не конкурирующий BOM; подтверждённое сохраняется, спорное проверяется адресно, оценки продолжают расчёт. Подробный договор/приёмка: [audit, раздел10](ESTIMATION_UNIVERSAL_CONTRACT_AUDIT_2026_12_10.md#10-повторный-аудит-labor-73-узкие-шаблоны-и-предложение-изменений). Нормативные рецепты, тонкие линии, OCR/Detection scenarios, строгиеIDsиUI сохраняются. Изменение runtime, новая схема и деплой не выполнялись, новый номер не назначен. Владелец разрешил реализацию и следующий деплой Labor7.3.1 (main54e018c1проверен вGitHub,7.3.1не найден), с приёмкойAda/Furniture1/Furniture2. Дополнительно согласованUI: закрытые Object sections раскрываются всей полосой, раскрытые закрываются только поarrow/title+небольшому отступу, безIO/rerun. Добавлен user requirement: contextual common-sense review критических размеров с учётом типа предмета/узла, не жёсткий запрет больших/малых размеров и не новый проход; явные источники сохранять, спорные привязки перепроверять, оценку продолжать. Последняя инструкция владельца: повторный анализ/краткое видение7.3.1для неполных архитектурных документов, кандидат только наreviewдоdeploy. Свежие25changed-stage calls завершились, геометрия/состав трёх файлов не приняты; budget31/32сучётом6invalidreservations, новых вызовов не выполнять. Последняяvalidatorrevision118passed/1failed, старыйfull2430gateеёнепокрывает; UI3suitespassed,Processingenvironmentfailure. Предложенный договор preliminaryestimate, строгая technicalidentity и tolerant sourceinterpretation, физическое presence отдельно отmotion, word-free dimension lines/проекции, адресный review сомнительного, общий Inventory→Parts/materials без независимых перезаписей. Детали/остаточные дефекты/верификация в7.3.1release record; полныйтекст правил вValidatorReview. Runtimeproduction54e018c1не менялся. Владелец согласовал сборку 7.3.1 и единую выдачу ID. Локальный пересчёт всех трёх файлов прошёл на сохранённых ответах, unit gate 2432 + 6. Сохранены две глубины 458 Ada и полки 510/1010/1010 × 178 Furniture2, убран ложный третий корпус Furniture1. Свежие прогоны 7.3.1 завершены, ID прошли. Проверены привязка трёх секций Ada и три отдельные полки Furniture2 до материалов. Furniture1 перепроверен по PDF, пять широких фасадов размечены на открывание. Открытая полка Ada и три зеркала дошли до материалов. Для двух зеркал большой витрины габариты оценены по масштабу, толщина стекла требует подтверждения. Отдельные полосы Furniture1 остаются открытым вопросом. Малый интерфейсный фикс раскрытия отдельно прошёл Calculation. См. запись кандидата 7.3.1.

[verified] Labor 7.3.1 опубликован 10 декабря, 3.17.4.43 остаётся active P1 до свежей приёмки. SHA `5d60a575`. [GitHub UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/48561360914/job/149208330163) прошёл. [Railway](https://railway.com/project/c285a53b-498c-40d3-9805-91880443ec0d/service/75eec217-756a-4ee0-bd3e-0c6d53554778?id=7c966434-0fbe-4465-9519-d22a27e6254a&environmentId=c24e8b5b-69a2-44f4-b71e-e5075145a4cb) показывает Active и полное название релиза. Публичная страница после перезагрузки отдаёт совпадающие Core, wrapper и version.json. Свежие прогоны Ada, Furniture 1 и Furniture 2 выполняет владелец.

[verified] Свежая приёмка Labor 7.3.1, 10 декабря, 3.17.4.43, active P1. Furniture 2 не дошёл до расчёта. Два тайм-аута Mistral до заголовков ответа (12,019 и 14,015 с) пришлись на тот же запрос, который успешно отработал за 2,714 с на 7.3. File Review открыл временный Wardrobe без сохранённого превью и имени из документа. Parts Check завершился при загрузке опубликованного Detection evidence, до запросов модели. Предлагаем проверить доступность расчёта прямо на границе File Review и дать адресный повтор OCR при неполных страницах. На тех же PDF время от Continue до сохранённой цены сократилось у Furniture 1 с 199,771 до 186,416 с, у Ada с 329,765 до 317,236 с. В Furniture 1 Front Role Review на свежем ответе вернул пять дверей и габариты столешницы не дошли до Parts. Ada сохранила открытые полки и отдельные размеры трёх зеркал; толщина стекла неизвестна, смета остаётся предварительной. Сравнение этапов: `/Users/qb/Documents/ChatGPT/Costerly/outputs/labor-v7.3.1-owner-audit-20261210/timings.json`. Код и продовые данные в рамках аудита не менялись.

**P2, pending, terminal status после ошибки Estimation:** отдельно проследить видимый Pending от worker/callback через persistence/cache до UI и показывать фактическое завершение ошибкой. В инциденте Ada оба object failed, rfq_estimates pending; связь именно этой строки с видимым состоянием ещё не установлена. Текущий разрешённый фикс геометрии этот отдельный outcome не закрывает. Перед изменением нужны локализация owning state и проверка live terminal/retry; DB и UI-статусы сейчас не меняются.


**P1, pending, аудит 6 декабря 2026 выполнен, правки предложены.** Владелец поставил цель получить пригодную смету для 15–20 страниц примерно за 5 минут, в приоритете устойчивость и сохранение существенных деталей. [verified] Сохранённые прогоны Labor 6.8: Furniture 1 дважды, Parts Check 148,48 / 141,71 с и $0,317133 / $0,315126; Furniture 2, 115,95 с и $0,303708. Island Map 45,18–66,31 с, основной и корректирующий manufacturing binding вместе 23,59–36,57 с. В сбойном Furniture 2 до ошибки локального края Geometry Parts Check потратил 67,09 с и $0,180828. Источники: строки agent_usage_events и архивы Furniture 1 run_379063756a064c369f710822d2577372, run_188e5c16c5d048d1a8a69052b089e598, Furniture 2 run_aa1da7641c4d4bda9715dde3b1d0ba9c, край run_78ba4e4a732d4785829e295679717a0f.

[verified] Офлайн-повтор трёх успешных прогонов на коде 6.8, 21 комбинация с сохранёнными ответами и блокированной сетью, результаты в /private/tmp/costerly-review-impact-results. Отключение correction сохранило роли, количества и размеры Parts в трёх случаях, при этом на втором Furniture 1 остались два вопроса аудита. Без Front Components в Furniture 2 ушли внутренние полки, перегородка и строки крючков. Без Front Role Review на втором Furniture 1 число строк Parts выросло с 55 до 61, изменилась конструкция. Без полного аудита страницы этот же прогон потерял длину и ширину столешницы. Пропуск единственной роли вида в Island Map останавливает весь Parts Check. При допуске на 1–2 px по сохранённому второму Furniture 1 предложено расширять только внешние рамки рендера и таблицы без изменения core и новых пересечений. Локально прежний Discovery guard принял обе; живой корректирующий вызов занял 5,66 с. Полный Detection с новыми рамками этим контролем не проверен.

Предложенный порядок. Сначала разделить локальную ошибку измерения, сбой дополнительной проверки и нарушение identity. Сохранить известные предметы и факты. Затем адресно запрашивать корректировку только экономически важных незакрытых полей и принимать добавления с сохранением подтверждённых данных. Передавать подтверждённые виды и источники из Detection, сузить Island Map, направлять аудит на незакрытые страницы, использовать ограниченный параллелизм и общий бюджет документа. Замерять путь до сохранённой и доступной сметы отдельно от цены вызовов. Перед приёмкой сравнить один длинный документ, защищённые Ada и Page 23, оба Furniture и Lev. Рантайм и production не менялись. Платных прогонов не было.

**Labor V7.0 Experimental, P1 pending owner acceptance, опубликован от 6.8 `a6b0912a`.** Экспериментальная сборка `labor-v7.0-b20261206194052-experimental`. Detection восстанавливает наружную рамку рендера или таблицы до 2 пикселей без переноса контура и без новых пересечений. Geometry использует допуск исходного кадра, сохраняет основные измерения при отказе дополнительного замера. Estimation получает типы видов из сохранённых данных Detection, переиспользует однозначный тип при пропуске в ответе и фиксирует неустановленный вид в Parts Check. Независимая проверка листов стартует раньше в существующем пуле из трёх работников. Повторная привязка получает проблемные объекты и их источники, если их можно однозначно выделить. Интерфейс, правила материалов, работ и ценообразования сохранены.

[verified] Три повтора на сохранённых ответах 6.8 сохранили по одному объекту и состав Parts из 55, 55 и 26 записей, включая количества, размеры, группу материала и тип монтажа. На входе, где раньше остановилась Geometry, воспроизведены габариты 1615 × 200 × 2300 мм. При искусственном пропуске ключевого вида или отказе проверки компонентов Furniture 2 доходит до Parts Check с открытыми пунктами и частичным составом. На одном повторе текст Island Map уменьшился с 38 888 до 35 527 байт при прежнем наборе изображений и запросов. Сетевая задержка, стоимость и цель 15–20 страниц за 5 минут остаются открытыми до живого замера. Платные прогоны отложены до приёмки владельцем.

[verified] 6 декабря в 22:00 Israel живой Furniture 2 (`run_9c0d518da06d4455bf8bcea5d410f1d2`) собрал два предмета: OCR дал обе авторские подписи, пиксельные контуры совпали (321 × 479 и 322 × 479), но широкие рамки включали подписи и сорвали существующую привязку по вертикали. V7 для единственной пары использует подтверждённые рамки физического рисунка, со старой рамкой для записей без валидного core. Сохранённые ответы 22:00 дают 2 → 1, контроль 20:04 даёт 1 → 1, оба с двумя видами и явной связью по двум OCR-фактам. Повтор выполнен без новых запросов к модели. Публичное приложение на момент проверки отдаёт 6.8.

[verified] История 16 прогонов Furniture 2 показывает расширенные наружные рамки уже 3 декабря и 6 декабря в 13:47. В 13:47 верх обеих внешних рамок был y=540, обе подписи проходили старый порог с запасом 3–4 пикселя. В 22:00 верх был y=534, обе подписи вышли за порог примерно на 2,4 пикселя. Семь записей имеют идентичный хэш запроса Discovery, шесть из них собрали один предмет. Инструкция включать связанные подписи и размерные выноски в наружную рамку действует с 23 октября. Внутренняя причина выбора конкретной координаты провайдером неизвестна. Исправление V7 привязывает подписи к физическому контуру и сохраняет рамку доказательств.

[verified] Публикация 06.12.2026 22:30 Israel явно утверждена владельцем. Публикатор подтвердил активный ruleset без bypass и доверенный [UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47695478009/job/146229257075) для `b086f61dd44037ae0b527359c85f1e3b7f9d2477` и обновил `main` с `a6b0912a`. В публичном браузере после rollout `version.json`, метка wrapper и фактический Core совпали на `labor-v7.0-b20261206194052-experimental`; приложение показало экран входа. Живой Furniture 2 остаётся проверкой владельца, платные запросы отсутствуют.

**Labor V7, P1 pending, устойчивость четвертого owner-run без OCR.** 6 декабря Israel: в 22:30/22:37/22:40 Furniture 2, Furniture 1, Furniture 2 сохранили по одному объекту и одному превью, Parts Check завершился. Четвёртый Furniture 1 в 22:43 `run_90d5347f187e4675aed04fb19266115e`: Mistral read timeout 45,570 с, резервный визуальный Detection связал план с фасадом, но вынес интерьерный рендер как второй объект. Naming завершился, Document Identity подставил Reception counter, Desk из имён объектов. Сохранённые рамки в локальном кадре 1985 × 1404 корректно дают две картинки. [verified] Без OCR-метаданных оба превью пропускаются с `preview_page_unavailable`; подстановка сверенных локальных размеров в офлайн-эксперименте восстановила оба кропа. Производственное исправление предложено: превью по проверенным локальным кадрам без OCR, терминальный статус превью совместим с журналом, отдельно сверить пригодность native PDF для Document Identity и исключение комнатного рендера из коммерческих позиций при резервной группировке. Платные прогоны и production-изменения не выполнялись.

[verified] Исследование причин 6 декабря по прежним чатам Labor V5/V6, Git и 217 сохранённым событиям OCR. До 28 ноября включительно 0/150 таймаутов, 29 ноября – 5 декабря 1/38, 6 декабря 4/29. Все пять `ReadTimeout` принадлежат одному SHA Furniture 1 (5/26, Furniture 2 0/18, все остальные документы 0/191). Время начала окон для сверки у провайдера, UTC: 05.12 15:44:38; 06.12 07:16:44, 13:05:58, 16:58:45, 20:43:53. Между сбоями тот же Furniture 1 проходил, одна ближайшая успешная попытка спустя 17,8 с после таймаута прошла за 2,9 с. В запросе один PNG 200 dpi, успешный размер 1 375 477 байт. Локально тело запроса повторяется байт в байт. Более крупная одиночная страница 2 844 752 байт успешно распознана; 17 документов от 15 страниц успешно распознаны по отдельным страницам. Путь OCR, 45-секундный read timeout, рендер и версии HTTP-зависимостей совпадают между проверенными релизами. Истории статуса Mistral OCR и Railway не сообщают общий инцидент в эти окна. По журналу отсутствует разрез DNS/TLS/загрузка/первый байт/тело ответа и идентификатор провайдера; принадлежность задержки Mistral или сетевому пути не установлена. Успешный 22:40 Furniture 2: 10,781 с весь OCR-блок, 0,517 с окно вызовов провайдера.

[verified] Максимумы по всему сохранённому RFQ OCR-журналу (14.10–06.12.2026): 632 прогона, из них 622 успешных. Максимум окна запросов к Mistral 72,509 с (весь OCR 75,809 с), 11 страниц Hasolelim Floor 07, 20.10, `run_82677d4061bf403d9deeb67a2763f13c`. Из 63 успешных прогонов на 15–20 страниц максимум окна 35,329 с (весь OCR 37,299 с), Floor 06, 15 страниц, 28.10, `run_1a4fe830daef47d7985c44b1d08f6fa1`. Максимум всего OCR-блока в этой группе 51,614 с, из которых окно запросов 20,862 с, Floor 06, 10.11, `run_d198befc2048465aa07979c7aaffd605`. У 39-страничного PDF зафиксировано 45,264 с окна (46,712 с весь OCR). В успешном одностраничном прогоне максимум окна 15,147 с. Многостраничное окно включает отдельные запросы по страницам и не измеряет длительность одного HTTP-запроса. Из десяти неуспехов пять таймаутов OCR 4.1 и пять HTTP 400 на OCR 4.0. Таймауты не входят в успешные максимумы.

Предложение по диагностике и устойчивости: фиксировать HTTP-фазы и итог/идентификатор запроса при наличии, хранить SHA и размер отправленной страницы при сбое, сверить пять UTC-окон с Mistral. Независимо сохранять успешные OCR-страницы, локальные координаты и нативный PDF-текст при таймауте. В двухстраничном локальном тесте одна страница распозналась, но текущая обработка потеряла весь пакет при таймауте второй. Этапы Preview/Document Identity/Estimation должны получать сохранившиеся данные и явный частичный статус. Диагностика не меняла runtime и не запускала платных OCR.

**P1, pending, предложение владельца по дедлайну и двум повторам Mistral OCR.** Первая попытка по страницам: 1 → 4 с, 2 → 8 с, 3 → 11 с, с 4 страниц `2N + 4` с. Сравнение с историческим окном Mistral, которое включает локальную обвязку: выше этой шкалы 18/622 успешных прогонов, для 1 стр. 15/343, для Furniture 1 6/21 на 4 с, 3/21 на 8 с, 0/21 на 16 с. Предложение для одностраничного пилота 4/8/16 с, максимум две последовательные повторные попытки, на многостраничных только запросы без результата. Общий дедлайн отсчитывать с начала вызовов и отделять от HTTP read timeout. Захватить статус и request ID по приходу заголовков. Офлайн подтверждено: таймаут до заголовков и после HTTP 200 в текущем коде записываются одинаково. Код и production не менялись, платных прогонов не было.

[proposal] Сетка первого дедлайна с запасом по 622 успешным OCR: `max(12, 2N + 8)` секунд от запуска запросов Mistral. Исторический replay по окну провайдера выявляет 5/622 прогона над дедлайном, из них 3/343 одностраничных. Для одностраничного PDF предложены 12, 14 и 16 секунд (до 42 секунд ожидания плюс паузы), для многолистового повторы только для незавершённых страниц. Статистики по 2 страницам нет. У всех пяти настоящих таймаутов разделение до/после заголовков недоступно. Эта граница проверяема после добавления регистрации HTTP-заголовков до чтения тела ответа. Сетка дана на согласование, runtime не менялся.

**Labor 7.1, P1 pending release and owner acceptance.** Владелец утвердил дедлайны Mistral и журнал результатов повторов. Первая попытка `max(12, 2N + 8)` секунд, к каждой следующей +2 секунды, до трёх попыток при сумме дедлайнов ≤45 секунд. Для 1–2 страниц это 12/14/16, для 3–6 две попытки, с 7 одна. Повторяются только страницы с таймаутом, через свежее HTTP-соединение. Результат записывается в `agent_usage_events.raw_usage.ocr_result.ocr_delivery`: успешная попытка документа, восстановленные страницы, неудачные попытки, времена TCP/TLS, отправки, HTTP-заголовков, первого фрагмента и полного ответа. Нижележащий HTTP-запрос отменяется по общему дедлайну попытки. OCR-данные, кадры и ключи в новый диагностический след не копируются. При исчерпании попыток сохраняется существующий визуальный fallback, работа по частичному OCR остаётся отдельной. Новые платные прогоны не разрешались.

**Labor 7.1.1, P1, локальная проверка источников Estimation.** Владелец
утвердил точечную проверку исправления на базе production 7.1 `76bf6cee`.
В Furniture 2 `run_42db2ffa8f2b4b98aaca04d33433b160` модель вернула SF-ID
для всех 15 требований, а валидатор принимал OCR-ID. В смете на ₪1 781,93
пропали подтверждённая глубина 200 мм, акрил и ручки. Перед проверкой цитат
и источников отделки Island Map использует сохранённую карту алиасов
и реестр OCR текущего предмета. Неизвестные ссылки, чужие источники и
неподтверждённые цитаты по-прежнему проходят прежнюю проверку. Приёмка:
воспроизведение сохранённого сбоя и стабильных прогонов с закрытой сетью.
Публикация 7.1.1 по отдельному сигналу владельца.

**Labor 7.1.2, P1, подтверждение связей между видами.** В Furniture 1
`run_2fd68daac3274aec941e2614c888dcac` Detection оставил фасад и план двумя
предметами. Оба вида имели совпадающую горизонтальную ширину 602/607 px и
признак общей конструкции. Совпадение ширины сохранялось в аудите, а решение
учитывало только полные контуры. В 7.1.2 измеренная ширина участвует в решении
при однозначной паре фасада и плана на одном листе с отдельным признаком
общей конструкции. Результат измерения сохраняется рядом с доказательством
объединения. Приёмка: replay сохранённого отказа, соседних успешных прогонов
и защита от объединения по одной ширине, при неоднозначности или конфликте.

[verified] Опубликовано 07.12.2026. Коммит
`a0a6d1f3c8906b09d64f0b5a5efcb3dcea343c7f` прошёл [UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47794933112/job/146549588667)
и продвинут через защиту main. Railway вернул Success для core.costerly.ai.
В 15:09 Israel браузер подтвердил одинаковый build
`labor-v7.1.2-b20261207095521-width-evidence` на Core и публичном wrapper.
Живая приёмка расчёта ожидается. База отката `1ad078f921e6a2a316b2793eddc0110e90c9bb51`.

[verified] Живая проверка Detection 07.12.2026 до 15:28 Israel. Из 20
завершённых прогонов Furniture 1 собрался в один предмет в 12 из 15, Furniture 2
в 5 из 5. Все OCR завершились с первой попытки, все превью созданы.
Офлайн-проверка сохранённых решений показала, что ширина была решающей
в `run_98eb3c6f18804e4780584b99f0bdce0f`. В трёх разбиениях Furniture 1
(`run_49a531db37ac41a9b240ba376a1f9fa9`, `run_da2b5eb6006e43068ebb5566fdb372e5`,
`run_78fa05eb38f54a53b7da7ec7af9e9595`) ширины совпали, но Membership
отклонил структурные факты из-за отсутствующих `SF00202` / `SF00203`.
`SF00202` есть как пример в промпте. [likely] Модель повторяет пример.
Статус pending P1. Предложение: убрать конкретный пример ID, проверять
принадлежность ссылок паре и отдельно использовать независимо подтверждённые
геометрические признаки. Приёмка: три сохранённых отказа, контроль одинаковых
независимых предметов, Ada и Page 23.
[verified] В локальной проверке исходных трёх отказов сохранение только
наблюдения о конструкции с точными ссылками на два кадра вместе с замером
ширины восстановило объединение 3/3. Одна ширина, одно это наблюдение и
явный конфликт остались без объединения. Неизвестная OCR-ссылка не подтверждает
печатную подпись. Это проверка механизма на сохранённых ответах. Реализация
контракта и проверка защищённых многостраничных маршрутов ожидаются.
В трёх запусках ID для проверки связи были в диагностике графа, а File Review
имел обычные отдельные предметы. Текущий флаг review_required предназначен
для количества. Причины отбрасывания оставлять на уровне поля/связи в аудите.
[verified] Для этих трёх Furniture 1 OCR сохранил обе подписи видов
(SF00001, SF00002) и спецификацию (SF00004–SF00014). Discovery получил их текстом.
Membership потерял исходные подписи из текстового контекста по фильтру
центра bbox: они лежат над рамками видов. Отдельный блок спецификации
сокращён до описания контекста, а на листе он доступен на изображении.
Словарь сохраняет значения терминов без привязки подписей к видам. У проверенного
Furniture 2 обе подписи попали в Membership как OCR-факты внутри рамок.
Следующая точка проверки: передача исходных подписей и спецификации между этапами.
[verified] Словесные надписи внутри фасада и плана Furniture 1 отсутствуют
уже в исходном ответе Mistral. Провайдер вернул оба технических вида как
области изображения без текстовых аннотаций. Сохранённый Markdown совпадает
с исходным. В оригинальном PDF все пять извлекаемых текстовых фрагментов
находятся в нижнем штампе. Причина внутренней сегментации Mistral неизвестна.
[verified] По Furniture 2 сверены 35 сохранённых OCR-ответов того же PDF
с 03.12 по 07.12. Во всех Mistral сохраняет заголовки видов и спецификацию,
а надписи внутри видов остаются в областях изображения. В сохранённых
ответах Estimation по 25 прогонам цитаты из чертежа появились отдельно:
«внутренняя полка» в 25, надпись о крючках в 23, «дверь» в 22. В проверенном
Parts Check 7.1.1 часть этих цитат сохраняется в диагностике без привязки.
[verified] Furniture 2 на 7.1.2: обе подписи попали в локальные OCR-пакеты
двух видов в 2/5, а компилятор после Membership связал их со своими видами
во всех 5 прогонах по OCR-координатам и паре «снаружи/внутри». В 4/5
модель Membership саму пару не предложила. Это правило не покрывает
пару «фасад/план» Furniture 1. Спецификация существует отдельно от
технических видов; следующий шаг обсуждения — передавать исходные строки
как контекст с явной областью применения.

**Labor 7.1.3, P1 pending owner acceptance, OCR внутри технических видов и привязка аннотаций.**
Согласовано владельцем 7 декабря. Дополнительный OCR получает выбранный кроп
технического вида и возвращает слова и числовые отметки с исходными единицами.
Координаты переходят из области OCR в координаты листа. Дочитывание ограничено
12 секундами, 24 кропами на документ, без повторов. При частичном ответе
используются готовые кропы. Основной OCR страницы сохраняется. Аннотации
привязываются к итоговым предметам после Membership. Общее примечание может
иметь несколько владельцев, необоснованные связи сохраняются с причиной
в аудите. Связанные строки и локальные чтения поступают в Estimation с
исходными цитатами. Промпты Membership используют только реально переданные ID.
Откат исходников к 7.1.2 `a0a6d1f3c8906b09d64f0b5a5efcb3dcea343c7f`.
[verified] Offline: 20 сохранённых ответов Furniture 1/2, платных вызовов 0.
Границы объектов совпали с историей, в том числе три старых разделения
Furniture 1. Проверена запись спецификаций в Estimation. Живая полнота нового
OCR и последовательность Membership с новым промптом требуют новых ответов.

[verified] Опубликовано 7 декабря. Точный коммит
`3e22c45a3549ba9e6aa0b69454c9406c6e12e642` прошёл
[UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47887494734/job/146877758259)
и развернулся в Railway. Публичные Core, мета-тег и runtime Cloudflare,
а также `version.json` вернули `labor-v7.1.3-b20261207180453-drawing-text`.
Время публичной сверки 20:25:50 по Израилю. Платные прогоны не запускались.

**P2, pending, раздельная сумма Detection и Estimation при возврате в File Review.** Тарифы и журнал первых четырёх V7 подтверждены: TC1 0,005811 / 0,008111 / 0,005734 / 0,002653 USD, Naming 0,000897 / 0,001036 / 0,000761 / 0,001103 USD, Estimation 0,235686 / 0,230619 / 0,304287 USD по трём завершённым. Расчёт по журналу совпадает с настройками тарифов; таймаут OCR без полученного usage записан с нулём, списание провайдера не проверено. [verified] Воспроизведение загрузчика File Review с теми же строками показывает, что после Estimation сохранённый TC2 включает также его запросы (первый прогон 0,006708 → 0,242394 USD). Сохранить отдельные значения по этапам, статус исправления pending.

**P1, pending, предложение по Membership без обязательной подписи.** Владелец просит рассмотреть более мягкий порог для повторяющихся проекций. Живые Furniture 2 в 20:04 и 22:00 имеют одинаковые PDF, OCR-факты, изображение и хэш запроса Discovery. Изменение только верхней границы наружных рамок меняет результат привязки подписей в 6.8 в обе стороны. Это отдельный подтверждённый дефект, исправление в кандидате V7. Для общего порога предложено принимать уникальное пиксельное совпадение двух видов на одном листе вместе с одним независимым подтверждением, например взаимодополняющими ролями видов или общей характерной геометрией. Сохранить разделение одинаковых самостоятельных объектов при противоположных признаках. Проверить случай без подписей, две одинаковые самостоятельные позиции, Page 23 и Ada. Изменение порога отдельно ожидает решения владельца.

**Labor 7.1.4, Detection: единые ссылки и OCR целого листа, P1 pending owner acceptance.**
Запрос владельца 7 декабря. Аудит: сохранённые Detection 7.1–7.1.3,
история 35 исходных OCR-ответов Furniture 2, расследования Labor 6.4–6.10,
контракт Ada/Page 23 и эксперимент Estimation Floor 06 (Labor 7.2–7.3.1).
Владелец подтвердил 7.1.4, канонические поля и bbox annotation в основном OCR. Пороги и действующая сетка тайм-аутов сохранены.

- [verified] В 7.1.3 Furniture 1 ведомость сохранилась в 6/6; предмет один в
  5/6; OCR фасада вернул чтения в 2/6. В четырёх запросах фасада лимит 12 с
  исчерпан до HTTP-заголовков. Основной OCR 6/6 завершился с первой попытки.
  Повторов дополнительного OCR в 7.1.3 нет. По одинаковому хэшу запроса фасада
  наблюдались таймаут и ответы за 0,57/0,43 с.
- [verified] Сбой `run_cfd9cf754e904e17b67aef5b100252b9`:
  роль видов правильная, ширина 602/608 px, модель предложила ту же пару.
  Переставленный префикс ссылки и несовместимая комбинация типа доказательства
  и strength убрали обе строки. Локальный контрфактический повтор: одной
  обратимой канонизации известных ссылок достаточно при том же наблюдении и
  измеренной ширине. Чужой ID, одна ширина и конфликт независимых объектов
  остались без объединения.
- [verified] Основной OCR сохраняет сырой ответ, но штатный путь может потерять
  собранные успешные страницы при отказе одной страницы. Локальный OCR сохраняет
  частичные успехи, но не сырой ответ каждого кропа. Дедупликация и ограниченная
  выборка для Membership не дают полной квитанции по каждой строке; у одного
  `no_new_readings` несколько причин. Текстовые зоны над рамкой и поздние
  строки из-за лимита на вид могут отсутствовать в запросе. При передаче
  Estimation используются свои ссылки на OCR и фильтр владения. Не переносить
  неопределённое примечание в цену другого предмета.
- [proposed] Разделить тип проекции, класс содержания и роль для Membership.
  Один словарь канонических ролей и стабильный реестр ссылок на документ,
  страницы, виды, кропы, строки текста и поля handoff. Модель указывает
  типизированные ID и наблюдения. Код формирует ссылки и силу зрительного
  доказательства. Нормализация разрешает только однозначные формы известного
  ID; ошибки строки локальны. Измерения и конфликты фиксируются независимо.
- [proposed] Писать исходный ответ OCR каждого запроса в закрытое хранилище
  сведений RFQ. Для каждой прочитанной строки записывать страницу, bbox,
  исходный результат, дубликат, владельца или причину, показ модели, ссылку
  Estimation и решение о применении. Для каждого нечитабельного или
  пропущенного участка писать состояние и причину. Сохранять успешные страницы
  и кропы, даже если соседняя попытка не удалась. Отдельно измерять очередь,
  отправку, заголовки, тело, нормализацию, ожидание перед Membership и расход.
  Не увеличивать глобальный лимит по шести наблюдениям; сравнить один ранний
  повтор только проблемного кропа с исходным дедлайном при том же общем бюджете.
- Приёмка без сети: сохранённые 7.1.2/7.1.3, Furniture 1/2, одинаковые
  самостоятельные предметы, Ada, Page 23 и длинный Floor 06. У каждой
  полученной записи есть точный источник и объяснимый статус до Estimation;
  отказ одной страницы, обрезанный ответ и лимит входа не удаляют успешные
  результаты. Проверить дубликаты, границы рамок и ограничения пакетирования.
  Новые экспериментальные запросы и публикация требуют отдельного согласования.

[verified] Кандидат 7.1.4 добавляет `bbox_annotation_format` в рабочий
запрос OCR страницы, сохраняет обычные блоки и сырой ответ, передаёт внутренние
и внешние чтения через единый реестр. Отдельные OCR-запросы по видам убраны.
Для частичного основного OCR сохраняются исходные номера успешных страниц.
Discovery получает закрытый набор типов. Membership получает выданные кодом
ID и для небольших выборок закрытый набор ссылок. Runtime восстанавливает
канонический формат только для известных ID и сам назначает силу визуального
свидетельства. [verified] Офлайн повтор 26 сохранённых Furniture 1/2:
25 прежних результатов сохранены, сбой `cfd9cf75` исправлен 2→1.
Контроль Estimation сохранил внутреннюю надпись и внешний заголовок.
Три старых результата 7.1.2 с отсутствующим исходным SF остались раздельными.
Живая полнота OCR с аннотациями страницы и время ответа ожидают проверки.

[verified] 7 декабря опубликован коммит
`12f1d2d4e635d580f998649f3262be5db1aad6e9` после
[UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47898966629/job/146911578115).
Локально прошли 2215 Python-тестов и 6 subtests, архивный Page 23 сохранил
3 предмета, контроль Ada прошёл. Railway подтвердил успех. В 21:16:14
Israel Core, wrapper и `version.json` вернули
`labor-v7.1.4-b20261207190545-page-ocr-registry`. Точка отката
`3e22c45a3549ba9e6aa0b69454c9406c6e12e642`. Живых запросов не было.

[verified] Живая приёмка до 21:26 Israel: 6 запусков Furniture 1, все дошли
до File Review, каждый сохранил один предмет. Валидатор не отклонил
ни одного доказательства. Во всех OCR вернул одинаковые 81 аннотированные
записи (фасад 67, вид сверху 12, рендер 2) и обычный текст спецификации.
Надписи «ящик» прочитаны четыре раза; полная выноска о месте под холодильник
не восстановилась. Успешные первые HTTP-запросы 1,05–1,20 с в 5/6.
В первом запросе 12 с до заголовков, вторая попытка ответила за 10,47 с,
тоже сохранив все 81 записи. Медиана Time to File Review 38,4 с против
44,0 с в шести сохранённых 7.1.3. В данной серии продолжения в Estimation нет.
[verified] P1, Labor7.2.5 published / fresh acceptance pending: устранена перезапись строкового режимаOCR объектом профиля
страницы при сборке OCR PDF. Из-за этого проверка строкового профиля в
`plain_ocr_routing_package` не отделяет добавленные аннотации от сигналов
маршрутизации. В шести Furniture 1 маршрут остался `assembly_set`.
9декабря владелец разрешил исправление роутера и публикацию Labor7.2.5. Узкий outcome3.17.4.43: режим `ocr_profile` отделён от `page_profile`, thresholds/models/IDs/sourceevidence неизменны. Три свежихAda показали причинность21→90routingfacts, profile-onlycontrol3/3 возвращает защитнуюSonnetветку. ПолнаяPDFassembly/routerматрица10/10 сохраняет все факты; Page23fullsaved-response replay сохраняет3предмета. FreshAda2 и новаяphysicalHSLприёмкаpending. Остановленнаягеометрия/крючки в релиз не входят. [verified] Опубликован54d31bea черезexact-SHAgate48347161547/job148462798338 иprotectedpublisher; Railway5b8135absuccess/ActiveсвернымLabor7.2.5title/SHA. ActualCore/wrappermeta/runtime/version.jsonсовпали, reload/automatic-tab-handoffpassedнаSigninsurface. Isolated2342Python+6subtests/135focused/10routercontrols/localNavigationpassed. FreshAdaприёмканепройдена: дваowner-run18:28/18:30дали3вместо2приправильномprofile/21facts/Sonnet/4полныхстраницах. Одинаковыйview-002общеговидаприлавкапропущенMembershipответом, coverageпроверяеттолькообъявленныегруппы, кодматериализуетпропускотдельнымVanityunit. СвязьнеотклоняласьпоID, еёневернуламодель. Валидныйcompilercontrol3→2последобавленияоднойисторическипринятойсвязи002↔003сохранилвсе8Views. P1active/partial, уточнениевладельца: связибезнайденногодоказательстванетребовать. Модельявнорассматривалаview-002вsame-sheetпаресview-001, нофактнужногосравнения002↔003unknown. Отсутствиевположительныхhypothesesнедоказываетнепросмотренныйвид. Исторический-linkcontrolподтверждаетвозможностьcompilerпринятьсвязь,неошибочностьконсервативногоsingleton. Предложениеменятьконтракт/обязательное распределениеотозванокакпреждевременное. Следующийдиагностическийscope: actualcross-pageзадание/покрытие ипричинаотсутствиясвязи, безhardcode2/Ada; runtimeнеизменён. [verified] Владелец уточнил: P1содержитдвеизометрииразныхизделий. НайденосуществующеепереключениевсегоMembershipиз-заоднойметкиisometric_technical,а вторуюмодельназвалаdetail; встаромуспешномпрогонеобеметкинебылиattachment-only. Также7.1.3переписалprompt,поэтомупричинность3vs2неизолирована. Offlinecapturerequestпроверен:6476/5808/12/532040совпали. ТриboundedMembershipcontrolsподготовлены; auto-reviewотклонилповторнуюпередачуPDF/OCRвAnthropic, отдельное разрешение pending. ПравилаMembershipнеизменены. ПроверенфактическийDiscoveryконтракт: enum36типовзакрыт, нопо большинствунеткритериеввыбора; detailдопустимформально. Изометрия/3D/назначениечертежасмешанывсписке, аisometric_technicalвлияетнаглобальныйMembership. Историческаяпричинадвухpromptзадокументирована;правильностьsemanticвыбораи причинностьрегрессии пока не доказаны. Владелецзапросилпроектсокращения36типовсобъяснениемсценариев. Предложениеагента:6основныхкатегорийсотдельнымисохраняемымипроекцией/направлением/областьювида;потребителиконтуров/OCR/preview/packageadmissionпроверены. 9декабря владелец разрешил изолированный эксперимент с6основнымитипами, уточнилarchitectural_planкакпланпомещения/электрики/освещения иdetailкаккрупноеуточнениечасти. Detection8.4.30Experimentalподготовленна54d31beaвотдельнойветке,defaultproductionнеизменён.91focusedchecksиofflineAdarequestboundarypassed(8cropbytesсохранены),freshmodelacceptancepending. Повторbaselineотменёнповопросувладельца:используемдвасохранённыхпрогона3vs2,запланировантолькоодинкандидатнасохранённомOCR. ВладелецзатемпрямопопросилодинAdaтест,networkreviewразрешил. Freshкандидат8.4.30непрошёл:1вместо2,все8Viewsесть;самSonnetвернулоднугруппус4ошибочнымимежпредметнымисвязями. Левуюизометриювновьописаликакelevation/detail,правыйP4планкакsection/detail. IDошибок/повторов0.92.938s/USD0.142841. Кандидатнепринят,production54d31beaнеизменён,новыхпрогоновнет. Владелецзатемразрешилsingle-factoroldMembershiptest:выполнен1SonnetcallнасохранённыхDiscovery/same-sheet. Толькоsystemизменён(3956старыйprompt),контекст6015/12images531940/schema/modelсовпалипохэшам. Тестнепройден:4same-pageгруппы01/02,03/04,05/06,07/08вместо2;ихвернулаcама модель,отказоввалидации0.49.524s/USD0.080559. Возвратодноготекстанедостаточен;следующийдиагностическийшагсравнитьисторическиеописанияViewsиOCRownership,неначинатьновыйпрогонбеззадания. По уточнениювладельцапроверенсамновыйконтракт:primary8/8technical_drawingверен,нопризнакипреобразованыобратновlegacyK;scope/sourceformatотдельновMembershipнепередаются. Полнаяинтеграция6типовещёнепроверена,прежнююформулировкуширокогопровала6типовнужносузить. Обаошибочныхописанияпроекцийбылиивуспешном3Dec. ДополнительноSF29/30overlaps_viewsтеряютмаркернеоднозначностивlocalSRC. Владелецразрешилfulltypedhandoffконтроль:выполнен1Sonnetcallс5полямикаждогоиз8Views,только8Kстрокзаменены;старыйprompt/schema/images/OCR/D/SRC/same-sheetнеизменны. Контекст6015→6882. Результатснова4same-pageгруппы,какlegacycontrol;53.339s/USD0.085779,ID/semanticотказов0. Передачаполейсама по себе не исправиласбой. Кандидатнепринят,prod54d31beaнеизменён. Владелецзатемостановилподход6типовдлятекущеговыпуска иразрешилвозвратк54d31bea/3Adaпредметам. НоваяработаDetection9.1:сохранить36типов,OCR/схемы/ID/Membership,добавитьцельныеинструкциивыборатипов. Веткаcodex/detection-v9-1-type-guidanceотproduction54d31bea,эксперимент6типоввневетки.133checks passed,1старыйMembertextassertпадаетиначистойбазе. Offlinefullpipelineконтрольсохранил3группы;толькоDiscovery.systemизменён,всеостальныезапросыпобайтноравны. Автопроверкасначалатормознулановуюпередачу;владелецявноответил«РазрешаюодинпрогонDetection9.1»,онзавершён:точные2группыпо4Views(001/004/006/008и002/003/005/007),все8источниковесть,ID/semanticотказовиповторов0.60.241s/USD0.133575(база47.612–53.299s/USD0.132853). Владелецсначалапопросилдеплой,затемзаменилследующеедействиенаещёвнутреннийповтор;деплойотложен. Повторпрошёл:2/2точныефизическиегруппы;все3providerrequesthashисходногоиповторногопрогоновсовпали,rawDiscovery/Memberответыравны. Повтор64.212s/USD0.133575,ID/semanticотказовиповторов0. Кандидатлокально3b5e7e65. Это2freshmodeltrialнаодномsavedOCR,неприёмкановогоOCR/HSL/Furniture;релизныйgateипубликацияещёнепроводились. ЛевыйP1ещёописанкакelevation/detailприgenerictechnical_drawing;группировкепомехинет. Кандидат9.1готов,публикациинет,production54d31beaсохранён. [Протокол9.1](DETECTION_V9_1_TYPE_GUIDANCE_2026_12_09.md). [Эксперимент](DETECTION_V8_4_30_ISLAND_TYPES_EXPERIMENT_2026_12_09.md). [Аудитдвухпрогонов](ADA_LABOR_7_2_5_OWNER_RUN_AUDIT_2026_12_09.md). UIproductacceptanceнеподменятьofflineпроверкой. Доказательства в [протоколе Labor7.2.5](LABOR_V7_2_5_RELEASE_2026_12_09.md), [диагноз](ADA_DETECTION_ROUTE_REGRESSION_2026_12_09.md). Current owner-authorized action: publish Detection9.1 after mandatory local/full exact-SHA GitHub gates; build detection-v9.1-b20261209193727-island-types. Public runtime and real-file acceptance pending. Verified publication: Detection9.1 cf549469, exact-SHA GitHub2395/6/11 success, local same checks covered, protected publisher and actual Railway/Core/wrapper/reload/tab handoff passed. Owner now reports2fresh Ada runs with2objects; requested P1 timing comparison active. Broad HSL/Furniture acceptance remains pending; see9.1record/release receipts. Six-run timing diagnosis completed:12HTTP200first-attempt page requests,0missing/retries; one Ada OCR58.305s versus other1.058–4.525s. Source changes confirmed annotated bbox extraction7.1.4and deadline20to60s7.2.3;9.1did not change OCR. P1pending proposal: isolate annotated versus plain OCR on identical page/client, independently test concurrency if needed; no paid test authorization or implementation claimed. Receipt timing-audit/six-runs.json. Owner requested full checkpoint9December after the six-run diagnosis. Current status supersedes earlier pending publication wording:9.1published/exactAda partition2of2verified; causal Mistral A/B pending proposal, broad HSL/Furniture acceptance pending, paused geometry remains paused. Checkpoint/handoff: DETECTION_V9_1_PRODUCTION_CHECKPOINT_2026_12_09.md and DETECTION_V9_1_FULL_CHAT_HANDOFF_2026_12_09.md; runtime and records tags are separate.

**P1 pending, Detection при частичном OCR.** [verified] В production 7.1.4
HSL, 7 декабря 21:35–21:38 Israel, trace run
`29b43501-6f5f-4574-8153-2a1d8ddb19d9`. Исходный PDF 15 страниц,
OCR-пакет 8 страниц. После основного Membership и запуска сопоставления
рендеров Registry оборвался с `generator raised StopIteration` до File Review.
Локально та же ошибка воспроизведена при допроверке вида на странице без OCR:
`improve_local_crops` вызывает `next` без значения по умолчанию, ошибку
преобразует `ThreadPoolExecutor.map`. Причина остановки этого прогона [likely],
поскольку production-телеметрия сохранила класс ошибки, но не стек. Причины
пропуска семи страниц [unknown], сырой OCR-аудит не сохранился. Приёмка
предлагаемого общего исправления: сохранить исходный кроп при отсутствии
OCR для страницы, продолжить Registry и проверять покрытие OCR по листам.

**Labor 7.1.5, P1 pending owner acceptance, доставка OCR по страницам.** Владелец утвердил
постраничные таймеры с момента отправки, журнал до Detection и продолжение
при неполном OCR. До четырёх параллельных HTTP-запросов, 12 секунд на первую
попытку и 14 секунд на один повтор при таймауте или временной ошибке. Журнал
`server.ocr_delivery` записывается в серверный лог и отправляется через
существующий канал `app_runtime_events` до вызова Detection. Событие содержит
номера листов и фазы транспорта. Успешные страницы сохраняют номера оригинала.
Перепроверка листа без OCR использует готовый кроп. Исходное число страниц
сохраняется для прогресса и Detection.

[verified] Офлайн проверены 15/15 сохранённых ответов HSL и инъекция отказа
семи листов с восстановлением одной другой страницы со второй попытки.
На частичных 8/15 исходные номера не сдвинулись, допроверка сохранила кропы
шести затронутых листов, передача сохранённого Registry дала 13 объектов
для File Review. Сохранённые ответы Furniture 1/2 прошли. Контрольные 26
ответов Registry Furniture воспроизвели принятые результаты 7.1.4.
Всё без сетевых запросов к моделям. Точка отката
`12f1d2d4e635d580f998649f3262be5db1aad6e9`.

[verified] 7 декабря опубликован `4cd48d775673a2511b3c1e02be18857bf152bea1`
с названием `Labor 7.1.5`. Локально прошли 2212 проверок Python UI, 6 subtests
и 7 браузерных сценариев Processing. Первый GitHub-прогон остановился на
состоянии Generate Proposal после Set Prices. Сценарий Objects V2 локально
прошёл на исходной версии и кандидате. Повторная проверка того же SHA
прошла целиком. [UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47909194313/job/146947684751).
Штатный publisher подтвердил обязательную защиту main. Railway сообщил
успех. В 22:26:30 Israel публичный Core, оба маркера wrapper и `version.json`
показали `labor-v7.1.5-b20261207195800-page-ocr-delivery`.
Живых запросов к моделям при выпуске не было.

[verified] Живой HSL Floor 06, 7 декабря 22:35 Israel,
`run_ebd53f4f18804d2a803ce3e96742af96`. OCR 15/15, лист 14 восстановлен второй
попыткой после таймаута до заголовков. File Review открылся, Registry дал
22 вместо 13. Первые два листа дали 0 предметов, лишние предметы только на
листах 4 (+2), 13 (+5) и 14 (+2). У всех трёх есть совпадения размеров,
но сохранённые гипотезы Membership не подтверждают связи на этих листах.
Локальная допроверка вызвана для всех трёх, две записи отклонены как
`unknown_source_fact`, принято 0 дополнительных связей. Офлайн подтверждён
дефект маршрута допроверки: `registry_view:V7-*` проверяется после
канонизации концов связи, но до восстановления самих ссылок; основной
Membership переводит эти ссылки. Сырые строки допроверки не сохранены.
Влияние исправления ссылок на итог 13 [unknown], приёмка HSL pending.

[verified] Сверка рамок с оригиналом HSL и с сохранённым прогоном 13 объектов:
из 60 фрагментов 53 вошли в предметы, 6 оставлены контекстом, один рендер
листа 13 без привязки. На листе 3 семь технических рамок собраны в предмет,
четыре изображения вверху слева отсутствуют в Discovery нового прогона.
На листах 8–11 часть планов оставлена общим контекстом. На листе 13 вариант
A и вариант B подписаны на оригинале. Для каждого варианта есть план,
фасад и разрез. Счёт один предмет на листе недостаточен для приёмки полноты.

[verified] Пять живых Furniture 1 в 22:46–22:50 Israel: каждый дал 1 объект,
File Review и превью. OCR 5/5 с первой попытки, по 81 аннотированной записи.
Выноска про холодильник вернулась с прежним искажением и дошла до Membership.
В одном прогоне семантическая ссылка отклонена по типу силы доказательства,
объединение поддержали совпадающие размеры и другое наблюдение. В этой серии
нет сохранённых смет Estimation. Диагностика без новых прогонов.

**Labor 7.1.6, чекпоинт Detection принят владельцем, P1.** Владелец
утвердил точечное исправление и публикацию после UI release gate. Локальная
допроверка восстанавливает ссылки на оба исходных вида тем же нормализатором,
который используется в основном Membership. Допуск доказательств и условия
объединения сохранены. [verified] 70 целевых тестов и 26 сохранённых Furniture.
На реальных ID листов HSL 4, 13 и 14 искусственные доказательства с короткими
ссылками воспроизвели `unknown_source_fact` до исправления и прошли после него.
Сырые ответы локальной допроверки HSL отсутствуют. Живая проверка количества предметов записана ниже. Новых вызовов моделей нет. Точка отката
`4cd48d775673a2511b3c1e02be18857bf152bea1`.

[verified] 7 декабря 2026, 23:17 Israel. Релиз `c360e51eb3dc4aba49cadc636d4af94c6ec5a6c5`
опубликован как Labor 7.1.6. Локальный Python UI contract, 2213 тестов.
[UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47919622692/job/146982965275)
прошёл на точном SHA, перед публикацией проверено обязательное правило
на `main` без обхода. [Railway](https://railway.com/project/c285a53b-498c-40d3-9805-91880443ec0d/service/75eec217-756a-4ee0-bd3e-0c6d53554778?id=c5c9edcd-b740-4587-8260-898e8df40ef4)
подтвердил деплой. В открытом приложении Core, оболочка и `version.json`
совпали на `labor-v7.1.6-b20261207210800-membership-source-ids`.

[verified] Живой HSL Floor 06 на Labor 7.1.6, 7 декабря 23:19–23:24 Israel,
`run_817f068d68554d31a634e8d571a1163c`. Тот же SHA PDF, что в прогоне на 7.1.5.
Листы 1–2 документный контекст, листы 3–15 дали по одному предмету,
59 рамок вошли в 13 предметов, 13 превью созданы. Лист 4: три предмета → один
(план и два фасада, совпали 3940 и 3240 мм). Лист 13: шесть → один
(оба варианта и фото, варианты A/B прочитаны, но выбор для сметы не проверен).
Лист 14: три → один (совпавшие размеры и конфигурация кухонного ряда,
был обычный повторный разбор видов на листе). На 7.1.6 локальная допроверка
для неразрешённых листов не вызывалась, поэтому эффект исправления её
ссылок подтверждён офлайн. Причина успеха живого прогона: принятые связи
основного Membership, обычного уточнения по листу и сборки реестра.
Два рендера на листах 4 и 9 остались вне групп. OCR 15/15 с первой попытки,
37.973 с. Цикл до сохранения 257.778 с, проверка рендеров 81.834 с.
Зафиксирован расход $0.241852 с Naming. В сохранённых данных этого прогона
смет нет. Количество и распределение предметов подтверждены, полнота
Estimation и обработка вариантов остаются открыты.

[verified] Живой HSL Floor 07 на Labor 7.1.6, 7 декабря 23:27–23:30 Israel,
`run_cf3bcbd0eee14b6e874bf04d48a2955d`. Проверен SHA оригинального PDF.
На 11 листах найдено 34 острова, 30 привязаны к 9 предметам, 4 оставлены
контекстом. Листы 1–2 без предметов, на листах 3–11 по одному. Количество
рамок в предметах по листам 3–11: 3, 7, 3, 3, 4, 1, 3, 3, 3.
Связи приняты обычным Membership и сборкой реестра, локальная допроверка
не понадобилась. OCR 9/11, листы 2 и 8 не вернули заголовки в обе попытки.
На листе 8, N70, визуально есть четыре вида кухни, а в предмете одна рамка
на весь лист и имя `Wardrobe`. На листе 11, N76B, три вида перегородки
собраны в предмет с именем `Shelf`. Количество подтверждено, детализация
видов N70 и имена остались открыты.

[verified] Причина пропуска видов N70 локализована в Discovery. Оба запроса
OCR листа 8 отправили тело и завершились ожиданием заголовков (12 и 14 с).
В Fusion на этом листе сохранились нативные тексты PDF и было 0 Candidate
Regions: их построитель перебирает только страницы ответа OCR.
В журнале Discovery уже одна группа `G-P8-ELEV-A`, bbox всей страницы и
описание кухонной столешницы с мойкой и ящиками. Геометрическая коррекция
затронула только лист 2, повторный поиск островов на листе 8 не включился:
проверка полноты не получила ни пропуска листа, ни кандидатных рамок.
Membership получил одну группу `view-021` и передал её в предмет без
объединяющих связей. Naming получил кроп всей страницы и записал
`Wardrobe` по высоким шкафам. Выбор рамки моделью при наличии OCR для
этого же листа [unknown].

**Калибровка постраничного OCR, P1, предложенный эксперимент.**
[verified] Производственный журнал 7 декабря после ввода 12/14 с: 8 документов,
46 страниц, 53 запроса, 7 первичных таймаутов, 5 восстановленных страниц,
2 отсутствующих. Все 9 таймаутов после записи тела и до заголовков; 44
ответа HTTP 200, других статусов в выборке нет. На HSL 07 11 первых запросов,
6 повторов, 9/11 страниц вернулись. Первый запрос повтора ушёл примерно
через 0.1 с после окончания первой волны, четыре в первые 0.15 с.
Успешные первые попытки доходили до 11.775 с. Тот же payload листа 11 HSL 06
занял 11.129 и 0.917 с, из них заголовок Envoy показывает 10.751 и 0.486 с
в upstream соответственно. Ожидание слота достигает 20.753 с, оно вне
индивидуального таймера. Пауза и глобальное ограничение запросов не
реализованы, пул ограничен четырьмя запросами одного документа.
[verified] 7.1.4 вернула пользовательскую bbox-аннотацию для каждой
страницы. В октябрьском контрольном цикле её отключали после таймаутов;
это исторический сигнал, а не причинный вывод о текущем сбое.
[Документация Mistral](https://docs.mistral.ai/studio/document-processing/annotations)
описывает отдельный вызов vision LLM для каждой извлечённой области после
обычного OCR. Базовый `include_blocks` даёт текст и координаты. На HSL 07
даже лист 9 с нулём извлечённых изображений ответил за 11.028 с.
Публичного OCR-инцидента в окно прогона не найдено, точное время ответа
девяти отменённых запросов [unknown].
Предложено по отдельному согласованию сравнить на тех же растрах базовый и
аннотированный профиль с одинаковыми моделью, параллелизмом 1 и горизонтом
25–30 с без автоматических повторов. Сравнить сырые и дошедшие тексты/цифры,
время до заголовков, долю ответов после 12 с и полноту. При сохранении
аннотаций проверить отдельно увеличение первой попытки до 20 с для
многостраничного сценария и ограниченный повтор с рассредоточением.
Первичную очередь сохранять. Независимо проверить обнаружение островов
при отсутствии OCR на листе. Запросов к моделям и правок runtime не было.

**Labor 7.3.2, предложение P1 по запросу владельца 10 декабря.** [verified] В выборке компании 080 за 5–10 декабря 46 из 49 основных OCR прошли. Два тайм-аута до 7.3.1 и Furniture 2 после него. Одинаковый запрос Furniture 2 пять раз ответил за 0,525–5,900 с, затем дважды истёк до заголовков. Та же первая страница Ada в 11 запросах ответила за 0,682–57,442 с. В 7.1.4 аннотация добавлена на каждую страницу. На HSL06 была измерена длительность запроса с аннотацией, но влияние на Furniture 2 ещё неизвестно. При полном сбое Mistral обработчик отменяет уже запущенные локальные извлечения. Координаты предпросмотра тоже зависят от пакета OCR. Срез сохранён в `/Users/qb/Documents/ChatGPT/Costerly/outputs/labor-v7.3.2-ocr-research-20261210/summary.json`.

Предложение. Рендер определяет координаты страниц, успешные native/RapidOCR наблюдения переживают тайм-аут. У обычного текста и детальной аннотации разные требования к полноте. На отсутствующей странице сначала проверить источники внутри запуска, затем измерить основной и базовый API-профили. Сохранять исходный OCR, язык, координаты и принадлежность. Общий лимит и выбор адресного повтора проверять на 429 с Retry-After, 5xx, паузе до заголовков и неполном 200. File Review разрешает Continue после проверки наличия данных для расчёта, если хватает собственных источников. Иначе показывает недостающие листы и адресный повтор в том же запуске. Изменения Estimation ограничены доказанной ролью физических фронтов, привязкой размеров сквозных/ступенчатых поверхностей и сохранением принятой геометрии зеркал. Независимый Google Cloud Vision проверить первым как резерв, Azure Read как второй облачный кандидат, локальный OCR как контроль. Приёмка по Furniture 1/2, Ada и HSL 06/07, сбоевому сценарию, полноте критических размеров, p50/p95 и стоимости. Статус pending после согласования реализации.

**Labor 7.3.2, 3.17.4.43, active P1.** Владелец поручил начать работу без экспериментов Google. Прототип OCR оставляет данные PDF и рамки рендера при полном отказе Mistral. На тайм-ауте повторяет только отсутствующий лист базовым профилем Mistral. File Review проверяет наличие пакета видов для нового расчёта. [verified] Локальный контроль на трёх исходных PDF с имитацией тайм-аутов сохранил пять текстовых фактов в каждом Furniture, создал превью Furniture 2 и сохранил четыре рамки Ada. Текстовых фактов Ada без Mistral в контроле нет. Модели RapidOCR в локальном окружении недоступны, его координатный контракт проверен подменой читателя. Пройдены 2440 Python-проверок и 6 subtests. Браузерная навигация и обновление версии прошли. Сценарий отложенного имени один раз прочитал пустое поле, в повторе Objects V2 прошёл. Свежая приёмка OCR и сборки мебели остаётся открытой.

В работе Labor 7.3.2 по указанию владельца: различать плоскую стеклянную полку и пространственный короб; короб из четырёх стенок, пяти деталей или полностью замкнутый из шести по конструкции. Наблюдения остекления и полок сохраняют свои идентификаторы, зеркала сохраняют собственные размеры и подложки, количество стеклянных панелей относится к материалу, количество коробов к сборке. Отдельный прогон нового Google OCR отложен.

Предложение к продолжению Labor 7.3.2. Оставлять физический фронт в деталях, связывать подвижность и фурнитуру с собственным источником. У столешниц с несколькими участками проверять спорную ось адресно и переносить подтверждённые участки в материалы. Подтверждённые проекции полок и зеркал защищать от замены, отдельно проверять спорные размеры. Ручной повтор ровно отсутствующих листов после исчерпания автоматического бюджета остаётся открытым.

**Labor 7.3.3, горизонтальные контуры, 3.17.4.43, P1, pending свежая приёмка.** Локальный кандидат измеряет площадь сохранённого многоугольника. Смежные участки с разной глубиной объединяются при подтверждённой связи с корпусами и видом сверху. В сохранённом продовом Furniture 1 одна столешница сохранила 460 и 360 мм, длину 3010 мм и контур 1,272 м² вместо 1,833 м². По уточнению владельца готовый мебельный щит оценивается по площади детали со ставкой за м². Цену за целый щит пересчитывать по площади каталожного формата. Для сохранённого Furniture 1 получились 1,632 м² и ₪1 313,88 без НДС по сохранённому каталогу. Lev2 сохранил обе площади и вырез. Состав, размеры и ID деталей в сохранённых контрольных Furniture 1, Furniture 2 и Ada совпали. Опубликован коммит `b7d18a6a`. Свежий Furniture 1 сохранил два корпуса и фасады, но модель привязала полку и левый участок столешницы к пересекающимся рамкам, после чего проверка отклонила обе детали. Живой расчёт мебельного щита остаётся не подтверждён. Свежий Ada выявил нестабильный масштаб полок и фасадов.

**Labor 7.3.4, равные пролёты и цоколь, 3.17.4.43, P1, pending приёмка владельца.** Запасное правило делит подтверждённую ширину отсека на число видимых равных пролётов, сохраняя прямые размеры деталей. Один новый запрос Front для Ada с локальной проверкой остального сохранённого цикла дал четыре полки по 594 мм и четыре по 915 мм вместе с соответствующими фасадами и длинными стеклянными стенками. У трёх фасадов прилавка сохранён размер 1026 мм с чертежа. Высота 154 мм требует отдельной привязки уровней бокового вида. Front сохраняет цоколь по нижнему контуру и видимым боковым участкам, с допустимым небольшим выступом и подтверждёнными разрывами. Два найденных комплекта вошли в Parts с открытой длиной и высотой. Материалы с известными размерами рассчитаны независимо. Контроль Furniture 1 сохранил 460/360 мм и закупку щита по площади, контроль Furniture 2 сохранил 18 строк, размеры и количества. Открыто отдельно: длина и высота обоих цоколей, привязка выноски подсветки крышки, живая проверка контура Furniture 1.

[verified] Локальная проверка сбойного Furniture 1 `run_02bc24d103c74ba7a1c650614f60d619` на сохранённых ответах. Разные уровни полки и столешницы подтверждены выносным размером 600 мм и кромками на фасаде. До исправления обе детали отклонялись из-за общей рамки. После исправления сохранены одна ступенчатая столешница 1,272 м², отдельная полка 0,380 м² и её подсветка 1900 мм. На PDF видны обе поверхности. Закупка дубового щита 40 мм по площади дала 1,651979 м² на ₪1 329,98 без НДС. В сохранённых контрольных Furniture 1 и Furniture 2 состав, размеры и ID совпали. Упрощённый контур подходит для предварительной сметы. Открыта свежая проверка распознавания. У Ada остаются длина и высота обоих цоколей, высота трёх фасадов прямой тумбы (154 вместо 182–183 мм) и принадлежность выносок подсветки крышки угловой витрины. Локальная проверка без коммита и деплоя.

[verified] Длина и высота цоколей Ada рассчитаны локально. Правило владельца для предварительной сметы: при отсутствии высоты использовать 100 мм. Явный размер имеет приоритет. Если длина не задана, измерять видимые участки по контуру с учётом разрывов. Стороны у стены и скрытые возвраты не достраивать. Прилавок получил один участок 3037×100 мм. Угловая витрина получила участки 4057×100 и 2124×100 мм. Все три вошли в закупку, остальной состав Ada и обоих Furniture совпал с предыдущими локальными контролями. У Furniture 1 цоколь по общему правилу изменился с 99 до 100 мм, цена дубового щита не изменилась. Открыты отдельные 20-мм полосы примыкания и подтверждение породы щита в Furniture 1, высота фасадов прямой тумбы и выноски подсветки крышки витрины в Ada. Свежие распознавание и деплой ещё не проверялись. 2457 локальных проверок и 6 subtests прошли.

**Labor 7.3.4, приёмка Ada, P1 pending.** [verified] Продовый `run_f3841cca1efc412da76a526604831458` вернул два предмета и 112 уникальных строк деталей, дошёл до двух смет. Прямая тумба сохранила цоколь 3037×100 мм, включая закупку. Угловая витрина сохранила полки, стекло и фасады по равным пролётам. Все три наблюдения её цоколя в Front Components использовали принадлежащие ей view ID, но имели координату 1060 или 1080 за пределами шкалы 0–1000. Binding сохранил наблюдения без рамки, Inventory оставил их без владельца, и Parts не запустил измерение цоколя. Точный локальный повтор совпал с продовыми ID, количеством и размерами. Независимый существующий измеритель на тех же исходных кромках вернул 4057×100 и 2124×100 мм. Предложенная правка: сохранять семантическое наблюдение за известным видом при испорченной рамке и измерять цоколь только по соответствующим нижним кромкам чертежа. Высота трёх фасадов тумбы и принадлежность двух выносок подсветки крышки витрины по-прежнему открыты.

**Labor 7.3.4, приёмка Furniture 1, P1 pending.** [verified] Продовый `run_f13fb143d160417c94bc899fc299f218` закупил дубовый щит 40 мм на 1,551883 м²: 1,14 м² столешницы и 0,411883 м² полки при подтверждённом размере 1900×200 мм. На точном локальном повторе обе попытки модели дали одну поверхность с длиной 1900 и глубинами 460/360 мм. Детерминированный расчёт нативного плана восстановил обе зоны и получил 3010 мм и 1,271979 м². Проверка совместимости отклонила готовый план, сравнив общую длину 3010 с левым участком 1900. В закупку прошла оценка 1900×600 мм. Для полки использована площадь прямоугольного модельного контура, который при калибровке дал примерно 2025×203 мм при подтверждённых 1900×200 мм. R200 остался в требовании, отдельная упаковка рассчитана. Крепление полки не выделено в закупке из-за классификации `casework`. Четыре лицевые полосы по 20 мм не привязаны к существующим деталям и не выделены отдельно. Порода дуб остаётся каталожным допущением. Остальные количества и размеры совпали с локальным контролем. Изменений расчётного кода в этой проверке нет.

**Labor 7.3.5, 3.17.4.43, P1, принято для Furniture 1.** [Чекпоинт](LABOR_V7_3_5_PRODUCTION_CHECKPOINT_2026_12_10.md). Проверка различает размер участка и общий размер детали. Она сравнивает независимый общий замер с цепочкой участков и сохраняет геометрию, которую уже подтверждают связанный план и размерные линии. Площадь полки согласуется с подтверждёнными габаритами, а опора на корпус подтверждается геометрией перед исключением монтажного комплекта. Цоколь сохраняется за принадлежащим предмету видом при ошибочной рамке. Высоты фасадов восстанавливаются по отметкам с общей базой и привязкой к боковой проекции. Для подсветки физический носитель отделяет трассы одинаковой цветовой температуры. Лента, профиль и блок питания проходят через существующую комплектацию. [verified] На сохранённых сбоях проверены обе закупки и монтажный комплект Furniture 1, два цокольных участка, высота трёх фасадов и дополнительные трассы подсветки Ada. В Furniture 2 совпали все 18 строк деталей и восемь закупочных строк. Доборы остаются низким приоритетом. Инструкции модели и число этапов не расширялись.


**Labor 7.3.5, приёмка Ada, P1 частично подтверждена.** [verified] В продовом `run_52fc1f477a644e0b8b23c1caa93e94cb` четыре страницы OCR прошли с первой попытки, получились два предмета и две сметы на ₪26 210,37 без НДС. В закупку вошли цоколь 3037×100 мм у прямой тумбы, два отрезка 4057×100 и 2124×100 мм у угловой витрины, две дополнительные трассы подсветки крышек и по монтажному комплекту на открытую полку каждого предмета. Три фасада тумбы 1026×154×18 мм. Все 116 идентификаторов деталей уникальны в своих предметах. Стеклянные короба, зеркала и выдвижные полки совпали с контролем. [verified] Угловой витрине корректирующий проход добавил столешницу по полосе бокового вида. План и заявленная глубина не сохранились, [применена предварительная глубина 600 мм](../tools/estimation_document_components.py), и закупка оценила 1,2 м² в ₪240. Отдельная наружная заглушка 1188×180 мм осталась с `ownership_pending`: Front прочитал совмещённую выноску, её мебельная часть не привязалась к детали. Цоколь 18 мм попал в закупку как сосновая фанера при исходном указании берёзовой. Для дальнейшей проверки разделять принадлежность физической детали, её роль и надёжность размеров. Свежая приёмка Furniture остаётся открытой.


**Labor 7.3.5, приёмка Furniture 1, P1.** [verified] Продовый `run_e58d221bd26f4cf1af11ce492495669b` прошёл согласованные проверки столешницы, полки и крепежа. Столешница 3010 мм с участками 1900×460 и 1110×360 мм дала 1,2736 м². Полка 1900×200×40 мм дала 0,38 м², радиус R200 сохранён в требованиях. Щит 40 мм закупается по 1,6536 м² за ₪1331,29, дуб выбран по каталогу. В закупке один монтажный комплект на ₪80 и комплект подсветки. Все 55 строк деталей совпали с контрольным прогоном по ролям и количествам, две строки отличаются на 1 мм. Четыре 20-мм полосы примыкания не выделены отдельно и остаются низким приоритетом. Себестоимость ₪7946,24 без НДС. File Review 30,2 с, Estimation до сохранения сметы 208,3 с. Свежего Furniture 2 в проверенном окне пока нет.

**Повторяемость Furniture, pending P1, сверка 11 декабря.** Первый Furniture 1 принят по своему результату. Два следующих production-расчёта побайтно того же PDF расходятся с эталоном: в `run_94a7ec4a6cd84420891228457032ad13` одна поверхность столешницы 1900×600 мм вместо двух участков, в `run_830fb8a1310940fc8e073a9a23c7a099` один корпус вместо двух. Свежий Furniture 2 `run_331c2948d4b34c038b441a172fab3936` даёт один крючок вместо восьми при прежних 18 строках. Локализация и предложение следующего контроля в [исследовании](</Users/qb/Documents/ChatGPT/Costerly/research/DETECTION_CALCULATION_ROUTING_2026_12_11.md>). Выпуск исправления требует отдельного решения.

[verified] Сверка Front 6.7/7.1.10/7.3.1 для Labor 7.3.2 подтвердила неизменность базовых инструкций, разницу между распознаванием и сохранением неподвижной панели и точное место отклонения поверхностей Furniture 1. Старый источник восьми крючков восстановлен по ведомости. [Причины и результаты контроля](ESTIMATION_UNIVERSAL_CONTRACT_AUDIT_2026_12_10.md#11-сверка-front-на-labor-67-7110-и-731).

Проверка кандидата `labor-v7.3.2-b20261210171611-glazing`. Свежий OCR вернул Ada 4/4 за 2,819 с, Furniture 1 1/1 за 3,294 с и Furniture 2 1/1 за 1,087 с. В отдельном свежем Estimation на сохранённом Detection Ada 273,034 с, Furniture 1 129,528 с и Furniture 2 114,242 с. У Ada 8 коробов × 4 панели, 8 сборочных единиц, 2 открытые полки, 3 зеркала и 8 выдвижных полок. Геометрическое свидетельство торца прямое для семи мест и подтверждается повтором конструкции для восьмого. У Furniture 2 сохранены 3 полки 510/1010/1010 мм, 3 двери и 8 крючков. У Furniture 1 четыре ящика, четыре внутренние полки, открытая полка 1900×200×40 и два участка столешницы 1900×460 и 1110×360 после проверки исходных позиций размеров на сохранённых ответах. Повторная проверка PDF привязала пять отдельных захватов к пяти широким фасадам, включая ранее спорный C20, независимо от общей диагонали. На чертеже отдельно показаны узкие закрывающие полосы. Front требует собственное свидетельство открывания, сохраняет подтверждённую неподвижную деталь и при реальном конфликте учитывает её материал с неразрешённой подвижностью. Свежая проверка Front и повторная сборка по всем трём файлам сохранили принятый состав. Контроль `outputs/labor-v7.3.2-motion-final-20261210-172947`. Проверено соответствие ID деталей, материалов и сборки без потерянных ссылок. Сметы частичные, толщины зеркал оценочные. Публикация не запускалась.

Артефакты проверки в папках `outputs/labor-v7.3.2-ocr-20261210-171229`, `outputs/labor-v7.3.2-fresh-20261210-171611` и `outputs/labor-v7.3.2-rebind-20261210-172133` рабочего пространства владельца.

**Независимый резерв OCR, deferred P1 по просьбе владельца.** Вернуться к Google Cloud Vision после настройки доступа и разрешения на проверку. Критерии прежние: полнота выносок, размеры в правильной системе координат, иврит и кириллица, задержка и стоимость на Ada, обоих Furniture и обоих HSL.

Владелец закрепил 7.1.6 перед изменением тайм-аута. [Протокол](LABOR_V7_1_6_PRODUCTION_CHECKPOINT_2026_12_07.md)
связывает всю проверку с точным runtime и архивом. Приёмка количества
предметов завершена. Полнота N70, обработка вариантов A/B в смете и замечания
к Naming остаются открыты.

**Labor 7.1.7, чекпоинт Detection принят владельцем.**
Владелец утвердил 20 секунд на первую попытку многостраничного документа.
Для одной страницы первая попытка 12 секунд, один повтор 14 секунд.
Модель, аннотации, параллелизм и логика Detection сохранены.
Критерии живых прогонов владельца на L-файлах: покрытие OCR по страницам,
число повторов, время до заголовков и длительность OCR. Точка отката
[Labor 7.1.6](LABOR_V7_1_6_PRODUCTION_CHECKPOINT_2026_12_07.md),
`c360e51eb3dc4aba49cadc636d4af94c6ec5a6c5`.

[verified] 8 декабря 2026 в 00:12 Israel в открытом приложении Core,
оболочка и `version.json` совпали на
`labor-v7.1.7-b20261207215400-multipage-ocr-timeout`. Опубликован SHA
`26d2cb34924ad0dacc3beb19968ab4c1c29d9e0f`.
[Повторный UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47929921562/job/147019463154)
полностью прошёл на том же SHA после истечения времени первого раннера
на установке Chromium и начале навигационных проверок. Штатный publisher
подтвердил обязательную защиту main.
[Railway](https://railway.com/project/c285a53b-498c-40d3-9805-91880443ec0d/service/75eec217-756a-4ee0-bd3e-0c6d53554778?id=0dea960e-fb3e-42ba-8983-748d7285d58a&environmentId=c24e8b5b-69a2-44f4-b71e-e5075145a4cb)
подтвердил успех. Локально 2213 тестов с OpenCV. В тесте с
имитацией ответа на 15-й секунде многостраничный OCR завершился с первой
попытки, одностраничный перешёл на повтор. Новых платных запросов нет.

[verified] 8 декабря, живые HSL на Labor 7.1.7. Floor 06
`run_a9613e5e9ec74af99ccdf875b3f380e4`: 13 предметов, 60 рамок Registry,
54 привязаны, OCR 15/15 за 29,295 с, 0 тайм-аутов и повторов. Ручной счёт
65 предметных изображений, включая рендеры: лист 3, четыре рендера пропущены,
A–A и B–B в общей рамке. Лист 7, два из восьми отдельных разрезов пропущены.
Лист 4, рендер оставлен контекстом, листы 8–9, верхний разрез и план
соответственно оставлены контекстом. Лист 13, фото выделено без привязки.
На листах 4 и 15 названия расходятся с чертежом.

Floor 07 `run_7ad445a983aa4fd09a94003f24fa7c0a`: 9 предметов, 38 рамок Registry,
33 привязаны, OCR 11/11 за 41,384 с, 0 тайм-аутов и повторов. Ручной счёт
32 предметных изображения. На листе 4 шесть исходных видов покрыты и отдельно
привязана размерная цепочка, ещё одна рамка контекста частично дублирует
нижний правый вид. На листе 11 все три вида перегородки привязаны, Naming
вывело `N76B Kitchen`. На листе 8 тот же HTTP payload, что в обеих
оборванных попытках 7.1.6, успешно ответил за 17,152 с. Получилось четыре
отдельных вида в одном `N70 Kitchen` вместо одной рамки на весь лист.
Количество предметов пользователь подтвердил. Остаточные пропуски и Naming
открыты. Новых платных вызовов при анализе не было.

Владелец принял этот результат как базу Detection. [Чекпоинт](LABOR_V7_1_7_PRODUCTION_CHECKPOINT_2026_12_08.md)
фиксирует архив, исходники, рамки, версию и точку отката. Остаточные
замечания по видам и Naming сохранены выше. Следующее направление,
корректировка Estimation. Объём следующей итерации ожидает согласования.
Исходные группы Detection доступны в архиве для проверки стыка,
сметы в этих двух прогонах отсутствуют.


### Labor V5.16, системные требования Estimation

**3.17.4.24, pending P1, реализация опубликована, owner-приёмка pending:** широкий версионный ивритский manufacturing reference, варианты/сокращения/контекст/неоднозначность; неизвестные термины не отбрасывать. Источник: прямой запрос владельца. Не обещать исчерпывающий словарь языка.

**3.17.4.25, pending P1, реализация опубликована, owner-приёмка pending, depends .24:** передача полного OCR и source-bound требований в Understanding и Parts без keyword allowlist. Материал/покрытие/декор/количество/операция/исключение различаются, каждое требование имеет область действия и disposition.

**3.17.4.26, pending P1, реализация опубликована, owner-приёмка pending:** Geometry: общие классы размерной нотации, засечки и стрелки, независимость от толщины пера; единицы/координаты/источник сохраняются, недоказанные размеры не становятся source facts.

**3.17.4.27, pending P1, реализация опубликована, owner-приёмка pending, depends .25/.26:** Composer/Parts Check применяет доказанные требования к соответствующим узлам/ролям, сохраняет конфликты и отдельно маркирует версионные construction assumptions. Не менять коммерческую identity Detection, ручные данные или immutable issued snapshots.

Fresh9декабря,3.17.4.25/.27, pending P1: вruncc69266 sourcePDF10cm относитсякгипсокартонузашкафами, ноUnderstanding назначаетэтоdimension fixed_open_shelf; R20sourceполкираспространёнтакженастолешницу; shelf_mounting=casework конфликтуетсFloating shelf mounting kit. Проверитьобластьдействия/креплениеприследующейприёмке, неувеличиватьчислодеталейиз3unreconciledfindings:4drawers/5doors ужеприсутствуют. Этоуточнениеисходныхscopeoutcomes, неновыйразрешённыйбатч. [Доказательства](LABOR_V7_2_1_FRESH_RUN_ANALYSIS_2026_12_09.md).

Fresh7.2.2,9декабря, те же3.17.4.25-.27, pending P1: run_c88af81f9b2e43a5bddc5cc9cca28c15 сохранил8948.68ILS exVAT, но полныйbenchmark не пройден. Дерево/покрытие восстановлены, зато C20 пересмотрен вfixed_surface без точнойsource-цитаты. Из1240/1080 получились1240/360/360, общий front-to-plan route пуст, все3depth=NULL,20inventoryissues. One-factor saved-response replay сC20=door возвращает2блока/450/350mm/4issues, это доказательство зависимости, неproductfix. ПоPDF «סגירה 2 ס״מ» относитсяк20mmдоборукрая, нецентральному360mmфасадусручкой; наличиефиксированногодоборанеподтверждаетрольC20. Дажеистинныйfixedфасадне долженломатьнезависимуюгеометриюкорпуса. ВMaterialDemand genericlinear-run fallback подставляетширину1240mm вместоNULLдлиныdrawer_slide, затемfallback4×200=800ILS вместо4×72=288. Разделитьrole/movement иenclosure, сохранитьscopeddepths, запретитьwrong-axisдляslides, проверитьсквознойматериальный/Laborрезультат. Пазошибочнопопалвобестолешницы. [Источник, replay иполнаяраскладка](LABOR_V7_2_2_OWNER_RUN_COST_AUDIT_2026_12_09.md).

**Уточнение владельца 9 декабря, тот же Geometry/Composer outcome, pending P1:** следующий фикс строить вокруг критически важных размеров (critical dimensions), не вокруг подстройки movable/fixed под Furniture. Роль фасада определяет фурнитуру/операции, но не должна определять доступность внешней геометрии корпуса. Критические примеры владельца: внешние габариты и глубина, толщина столешницы. После обсуждения владелец прямо ОТКЛОНИЛ остановку зависимой ветки при отсутствии разрешённого критического размера. Прежний критерий блокировки отозван. Критичность означает приоритет проверки и более тщательное обоснование, затем расчёт должен продолжаться с лучшим обоснованным сметным допущением, если прямой размер восстановить не удалось. Сохраняются контекстные/вычисленные размеры и адресный пересчёт. Предлагаемый порядок, детали реализации ещё не согласованы: существующий реестр нормализованных источников -> размерные цепи и связанные виды -> адресная допроверка -> конструктивная оценка по контексту, совместимому материалу/узлу и версионным нормам. Подтверждённые и оценочные размеры различать существующим основанием вывода; не переписывать исходную неизвестность как прямой source fact. Не подменять оси, например длину направляющей шириной корпуса1240mm. Проверить продолжение предварительной сметы при отсутствующей глубине/толщине, физическую совместимость допущений, сохранение независимых результатов и адресный пересчёт после уточнения. Новые UI-плашки, параллельный реестр, глобальный повтор OCR/Estimation и перенос догадок в следующий цикл не запрошены. Реализация геометрического механизма/новая версия пока не выполнены.

**Предложение алгоритма относительно текущего runtime, 9 декабря, тот же outcome:** сохранить OCR/Detection/реестр и этапы первичного состава/геометрии. Сейчас run_geometry_parts формирует черновые Parts до resolve/compile_components, после чего часть costing-допущений появляется отдельно в Material Demand. Сохранить полезную черновую структуру для контекста, но перед завершением Parts согласованно разрешать критические размеры узлов: уже известные факты -> вывод из цепей/видов -> существующая адресная допроверка -> конструктивное допущение и продолжение. Приоритет задаётся влиянием на состав/материал/работы, не уверенностью, заявленной моделью. Корректные поздние геометрические допущения перенести к этому решению, исключить подмену осей; размеры финальных Parts и потребностей должны согласовываться. Одна принятая геометрия на конкретный узел, происхождение значения сохраняется в действующем реестре/Parts-аудите. Пересобирать только затронутые черновые детали, затем существующие Parts Check -> Material Demand -> закупка/Labor/Coating/Overhead. Обоснованные оценки не становятся подтверждёнными надписями. Существующее сохранение ручных значений и price-only reuse геометрии/Labor защищены. Это описание предлагаемого механизма для обсуждения, не утверждение о реализованном изменении или полном исправлении source inventory.

Продолжение 3.17.4.27, кандидат Labor 6.7. На сохранённом Furniture (run_4f3f8d887540485a8f702f08fa6586d9) перепроверка дублировала полку и сбрасывала привязку дубового щита, паза и LED. Приёмка: перепроверка сохраняет ранее привязанные физические детали, поверхности, крепление и известные размеры. Корректное уточнение недостающего размера принимается. Публикация только после GitHub и сигнала владельца. Отдельный P1 pending по запросу владельца 6 декабря, File Review → Calculation без OCR. [verified] Тот же SHA PDF на 6.6 (`run_6d45d0dd4a014dac94e73004482f5aad`) и 6.9 (`run_51011ff493fe45ab82fe17fbd2f1ee11`) получил Mistral read timeout. Для 6.9 окно ожидания 18:58:45.798–18:59:31.704 по Израилю, HTTPX timeout 45 с, второго запроса на этом пути нет. Тот же PDF сегодня успешно прошёл OCR за 2,192 и 6,160 с на 6.8. Историческая выборка Costerly по уникальному run_id с Mistral OCR: 6–28 ноября 0/150, 29 ноября–5 декабря 1/38, 6 декабря 3/20. Все 4 таймаута у одного и того же байтового Furniture 1 (4/23); остальные документы 0/185. После Continue 3/3 упали на `load_detection`, у четвёртого Parts Check не запускался. Первый случай 5 декабря на Labor V5.22, также 6.6 и 6.9. В пределах 15 минут от каждого таймаута этот же PDF успешно проходил OCR хотя бы один раз, после последнего — в 19:11:45. Растр Furniture 1 при 200 dpi — 1 375 477 байт, медиана других 25 успешно обработанных одностраничных документов — 260 481 байт. Публичный статус Mistral не показывает инцидент OCR 6 декабря. Вес 1,38 МБ относится к PNG страницы, исходный PDF — 295 265 байт. За тот же период 17 записанных 15-страничных прогонов прошли Mistral OCR (до 19,88 МБ растров суммарно; отдельные запросы по страницам). Ни один из этих 17 не запускал Estimation. [unknown] Размер как причина таймаута не подтверждён; клиентский след не определяет, задержался ли запрос внутри Mistral или на сетевом пути. В 6.9 после таймаута ~46 с сохранены предмет и два вида из визуальной ветки, но нет записи `rfq_detection_visual_registry`, нужной Parts Check. Continue допущен, Parts Check упал на `load_detection`, расход его модели $0. Preview опирается на страницы OCR: воспроизведён пропуск `preview_page_unavailable`. Статус `partial`, который пишет Preview, не допускается фактическим ограничением `agent_usage_events`, терминальной записи нет. Исходный PDF сверён по SHA, сохранённый визуальный кадр 1985×1404 и bbox дают корректное превью локально. Предложение владельцу: после фиксации объектов обе ветки Detection публикуют один пакет уже принятых видов (ID, принадлежность, роль, страница, bbox, фактический кадр и источник координат), привязанный к исходному PDF. Preview использует тот же кадр без OCR и фиксирует допустимый терминальный статус. Estimation использует общий пакет и штатное извлечение из оригинала, допускает пустой список OCR-фактов, при этом реальная запись о таймауте сохраняется для существующего ocr_event_id. Факты из OCR, видимые размеры и допущения не смешиваются. Прежний механизм готовности Continue проверяет наличие пригодного пакета, без нового чтения на клик. На многостраничных документах сохранять доступные свидетельства успешных страниц, локализовать неполноту по затронутым объектам. Приёмка на сохранённых сбойных данных и успешном контрольном Furniture, без нового платного прогона до отдельного разрешения. Откат 6.9 эту цепочку не исправляет.

**Geometry, P1 deferred, Labor 6.10 опубликована и затем заменена откатом на 6.8.** Владелец запросил устойчивый переход от разметки Detection к Geometry при небольшом сдвиге рамки. Исходный дефект воспроизведён на живом Furniture 2 в 19:20. [verified] Один SHA PDF в успешном `run_aa1da7641c4d4bda9715dde3b1d0ba9c` (16:08, ₪2 782,82) и сбойном `run_78ba4e4a732d4785829e295679717a0f` (19:20). В обоих OCR и Detection завершились. Левый край фасадного вида в сохранённом Detection x=310 и x=320 соответственно. Native extraction пропускает контуры до 2 px за растровой рамкой. В 19:20 восстановление кромки корпуса, введённое в 6.5 (`4dd4535e`), приняло родной контур C01 с x=−0,068 px; строгий `span` оборвал Block Geometry. В 16:08 тот же шаг выбрал положительный x и завершил Parts Check. В контрольном повторе только левый край вида 320→310 при тех же сохранённых ответах прошли Geometry, размеры 1615×200×2300 мм. В Labor 6.10 допуск в 2 пикселя исходного кадра пересчитывается для конкретного кропа; тот же допуск используется для извлечения CAD и валидации размеров. Фактически неподтверждённый дополнительный размер остаётся открытым локально. Успешный сохранённый прогон проходит весь Parts Check. Сбойный, включая исходную границу 320 и сдвиги 318–322, проходит Block Geometry и даёт 1615×200×2300 мм. Ответов последующих стадий исходного сбойного прогона нет. 122 целевых теста прошли, включая обе оси, предел и выход за допустимую границу. Новых платных запросов не было. Сдвиги остальных трёх сторон фасадной рамки на ±2 px дали те же размеры. В отдельном локальном контроле со сбойной рамкой и двумя недостающими сохранёнными ответами из успешного прогона Parts Check завершился с одним предметом и 18 деталями. [verified] Коммит 0e1c5dec788388d579977708a347254ac6db6f93 прошёл UI release gate (run 47680343558, job 146181639152) и опубликован штатным издателем с обязательным правилом main без обхода. Полный локальный UI gate на чистом кандидатном SHA прошёл за 760,436 с. Публичный браузерный тест 19:46 проверил совпадение Core в Railway и wrapper на labor-v6.10-b20261206173804-release. Новый живой расчёт не запускался.

Уточнение владельца4декабря, .25-.27, P1: физическая полка восстановлена вV5.18, её LED/паз/R20и вся комплектация остаются pending (свежий разбор выше). Исторический исходный сбойV5.17: верхняя настенная полка должна входить в полный предмет либо быть отдельным предметом, никогда не исчезать из расчёта. Последний run_7174eca9f61e49958b3e61306a5c5181 (V5.17): Detection передал оба вида и полку, Understanding прочитал butcher/200mm/R20/паз, но binder получил один native C01 одновременно у shelf/worktop, отклонил обе сущности; неверный OCR ref для глубины и bare190/111 без привязки единиц оставили размеры unresolved. В53Parts нет fixed_open_shelf; total6044.80ILS partial, worktop без цены. Точный offline replay воспроизвёл5rejections. Предложение: source-feature→physical component→Parts/Demand с разрешением принадлежности/размеров до цены, сохранить строгие проверки и1locked commercial object; это не изменение Detection grouping. Полнота текущего результата не принята. [Разбор](LABOR_V5_17_OWNER_RUN_AUDIT_2026_12_04.md).

**3.17.4.28, pending P1, реализация опубликована, owner-приёмка pending, depends .27:** Material Demand и закупочные группы: exact part allocation имеет приоритет перед общей requirement, нет пересечения физических потребностей/повторных строк одного смысла; реальные различные форматы/слои/Front Panels сохраняются. C/I/A, целые листы и распределение стоимости по площади сохраняются.

Свежий контроль в V5.17 подтвердил отдельную неполноту source-component интерпретации: Main worktop material (cb-material-008),30mm, quantity/family unresolved;53детали/6material lines. Код Estimation в V5.17 не менялся. Это наблюдение к существующей полноте .25-.27, не разрешение расширять текущий Detection scope.

Протокол реализации и ограничений: [Labor V5.16](LABOR_V5_16_IMPLEMENTATION_2026_12_04.md). Повторная приёмка качества владельцем pending, это тестовый выпуск. furniture_2_corr остаётся известным upstream/Section-only blocker3.17.4.20; законченная калькуляция всех source операций и expert-проверка терминологии пока не установлены.

Техническая публикация verified: runtime cb2bd4508dc77d577ccbe25831399388cdadf5cc,1884Python/11browser/4clean exact-SHA shards, official artifact и actual Core/wrapper delivery прошли. Новая full owner-приёмка не объявлена. [Протокол](LABOR_V5_16_IMPLEMENTATION_2026_12_04.md).

Открыто в .25-.27: source exclusions остаются на adjudication, finish/decor/groove/lighting не все преобразованы в законченные cost recipes, одна из свежих интерпретаций оставляет встроенную подсветку unresolved; качество BOM без ручного эталона unknown. В .26: отдельный OCR scale outlier исключён из consensus, глобальная карантинизация direct-anchor ещё не подтверждена. В .24: экспертная проверка458понятий/1070вариантов и пополнение на реальных документах pending. Это не новые разрешённые блоки работ. Known furniture_2 blocker остаётся в .20.

Проверка: многодокументные source replays и свежие распознавания, Hebrew/English equivalence, scope/exclusion/unknown/contract-limit boundaries, прошлые принятые controls, весь обязательный exact-SHA UI gate. Публиковать только при прохождении релевантных проверок. Technical rollback: remote tag `labor-v5.15-before-v5.16` -> `ec988a08`; это не новая owner-приёмка качества расчёта. Посторонние dirty notes защищены.

### Полнота Estimation, дубли материалов и иврит, последний цикл V5.15

**3.17.4.23, диагностика completed P1; системная реализация утверждена ниже в V5.16.** Запрос владельца: полностью проанализировать последний цикл, повторы материалов в новых/старых сметах и обработку контекста на иврите. Remote main ec988a08 / branch47bc461c и local/remote records проверены, .22 последний distinct objective, .23 свободен, тот же block. [Отчёт](ESTIMATION_V5_15_LATEST_CYCLE_AUDIT_2026_12_03.md). Последний company080 run_6d2f4190f2d14173bed23777e14cd9ec, furniture_corr.pdf:2blocks/37part rows, все length/width null;33нефурнитурные строки без размеров. Координатный OCR передал5+2числа, но Geometry нашёл0arrowtips/0spans/0bindings: source dimension endpoints имеют косые архитектурные засечки, текущий parser требует V-стрелки. Площадей нет, оценены только направляющие320ILS плюс расходники/частичный Labor/Overhead, net891.38/total1051.83, partial=true. Offline saved-response replay воспроизвёл2/37 с production source-audit hash; request fingerprints3/5, не byte-exact model replay.

[verified] Иврит OCR/immutable input сохраняет акриловую отделку, butcher столешницу/полку, по2полки, тип ручки, интерьерный декор פשתן и паз/светильник. Основной text context отфильтровывает их до material_notes={}, поздний full-page component pass не превращает их в требования/детали; полки/ручки/свет не учтены. Есть отдельная ошибка refrigerator→air-conditioner в prose; другие passes читают холодильник верно. Не объявлять иврит нечитаемым или считать MFC17 явно заданным материалом. Проверка одной страницы не доказывает качество всех ивритских документов.

[verified] В новом цикле unpriced requirements выводятся4одинаковыми MFC/LDSP17строками, без агрегации и с одинаковым generated scope ID. В старом Lev2 exact part→CNC stock теряется из-за broad requirement-ID fallback:2нефасадные scope накладываются27demands, показано36.171034m² вместо19.810964m². Purchases8и total2366.76сохраняются, двойное денежное списание не установлено. Третья одноимённая строка имеет другой формат2800×2070, нельзя склеивать по подписи с2400×1220. Ключевые projection/rebinding функции одинаковы11/14/15, V5.15 line fix не причина. Реализация должна сначала исправлять связь part→basket/disjoint demand, затем агрегацию, сохраняя Front Panels, форматы, ручные правки и финансовые итоги.

Выявленные разрывы (dimension binding, потеря контекста, material identity/дубли) остаются критериями проверки системной перестройки. После уточнения владельца отдельный план из трёх локальных исправлений не предлагается; следующий scope определяется общим архитектурным контрактом для MVP с ивритом как основным языком. Новая версия/отдельные repair work numbers пока не назначены. Runtime/production/AI/deploy не менялись. Геометрический fix3.17.4.21 остаётся verified; владелец сообщил, что полный расчёт V5.15 не соответствует ожиданию, отдельной full owner acceptance нет.

### Labor V5.15: полный V5.14 плюс допуск тонких CAD линий

**3.17.4.22, технически опубликовано; owner-приёмка pending P1.** Remote main d7feb209 / branch 3080fb6c и local/remote notes проверены, последний distinct objective .21, .22 свободен, тот же block. Прямой запрос: восстановить весь runtime V5.14 (включая V5.12/V5.13) и добавить исправление фильтра толщины из3.17.4.21. Прежний запрет возврата V5.12–V5.14 снят этой командой. Версия и promoted/Railway subject должны называться Labor V5.15. Геометрия furniture_corr локально восстановлена: фасад2→27, план0→2, source hashes совпадают, Lev2 control все69контуров/IDs/полигонов/привязок неизменны. Извлечение furniture_corr10.189s, furniture_2_corr1.436s, control0.261s, без сетевых/AI вызовов.15новых PDF регрессий в полном gate, targeted42passed, full local Python1805passed. Дальнейшие bbox/planner/cost изменения не входят. Fresh clean exact-SHA remote1805Python/11browser/4shards, official artifact/hashes/CRC/reaggregation, protected publisher и actual Core/wrapper/version/reload/handoff прошли2026-12-03T20:29:23.442Z. Railway ACTIVE/success, имя Labor V5.15 подтверждено. Runtime ec988a086791438f9cc1be7786c39ab7e31aec4b. Владелец выполнил новый полный прогон: результат неполный и дублирует материалы; качество не принято, diagnosis3.17.4.23. Технический deploy/геометрия остаются проверенными. Production/catalog/issued данные не переписывать. Full checkpointV5.4 и посторонние dirty notes сохраняются. [Протокол](LABOR_V5_15_IMPLEMENTATION_2026_12_03.md).

### Устойчивость Estimation: инцидент Wooden Heart на V5.14

Диагностика **3.17.4.20 завершена**, код/production/деплой не менялись. Проверены remote maind7feb209/branch3080fb6c, .19 последний distinct objective, .20 свободен, block тот же. [Отчёт с воспроизведением](ESTIMATION_V5_14_WOODEN_HEART_INCIDENT_2026_12_03.md). Три фактических отказа компании080 на buildV5.14: missing object-002 understanding, Section-only object без допустимого elevation, Supabase503 на записи cost line. Первые два воспроизведены наV5.11, все6fingerprint совпали;10failure-path файлов одинаковы11/14. Владелец сообщил, чтоV5.11 считает; DB подтверждает Lev2 с тем же хэшем дошёл до review_required, это частичная обратная связь, не новый полный checkpoint. Причина, специфичная именно для измененийV5.14, не установлена.

Ниже **предложения агента, реализация не утверждена, отдельные номера до разрешения не назначать**. Открытые предложения имеют pending P1; отложенная зависимость явно отмечена:

- Неполный ответ Island Map, deferred P1 до проверки правильной object identity: владелец уточнил, что furniture должен быть одним предметом, Detection выделил два (Wardrobe / Wardrobe interior). Не форсировать второй ответ модели для потенциально ложного предмета. Сначала проверить правильность группировки и handoff; прежнее предложение ремонта недостающего object-002 пересматривается. Разбор относится к той же диагностике3.17.4.20, реализация не разрешена.
- Объект только с Section: согласовать корректный маршрут либо управляемое Needs Review вместо технического Failed. Не подменять Section фасадом и не сливать объекты для обхода проверки. Сообщение empty elevations должно различаться с duplicate IDs.
- Supabase503 при идемпотентной записи итогов: ограниченное восстановление на этапе persistence с повторным использованием готового Parts Check, без повторного AI. Сохранить возможность продолжить расчёт и проверить fault injection с неоднозначным результатом записи.

Уточнение владельца сохранено: ожидается один предмет в furniture. Это отдельный pending P1 исход корректной Detection identity, не утверждённая переделка алгоритма и пока без нового номера. После получения обоих оригиналов визуально подтверждено: furniture_2_corr это один шкаф с наружным и внутренним видом, оба PDF совпали с production по SHA256; разделение Wardrobe/Wardrobe interior ошибочно. Подтверждён механизм остановки цикла на неверной2objectpartition; успешность исправленной1objectpartition пока не проверена. Механика двух падений доказана, причинный приоритет пересмотрен в пользу проверки исходного разбиения. Выбор именноV5.11 как базы исправления не был обоснован сравнением кода, это был production на момент диагностики после отката. Не смешивать с отложенной оценкой качества/площадей Adda или с отдельной задачей импорта прайсов3.17.4.18. Исторический отзывV5.12–V5.14 снят отдельной прямой командой владельца: весь состав возвращён вV5.15,3.17.4.22.

Сопоставление видов, кандидат Labor 6.8, pending P1. В живом Furniture 1 на 6.7 (run_90a906e3aa734f30a4014e5d0e360cb5) сохранены фасад и план, но ответ Membership пуст. Свободный тип plan исключил сравнение с elevation. Кандидат нормализует роли перед сравнением и сохраняет исходные метки в аудите. На тех же изображениях сравниваются 603 и 607 px. Сохранённый пустой ответ Membership по-прежнему даёт два объекта. Отдельный pending P1: привязать доказательство общей конструкции к паре до фиксации объектов без объединения только по ширине. Сохранить правила Ada и Page 23, отдельный тип фоторендера и техническое значение чертежа.

### Нулевой расчёт furniture_corr на V5.11, Wooden Heart

**3.17.4.21, диагностика completed P1; локальное исправление допуска геометрии verified locally P1.** Владелец разрешил найти причину фильтра толщины, исправить её и проверить восстановление геометрии. Сначала только эта граница, без изменений последующих стадий и без деплоя.  Номер проверен по remote main d7feb209 / branch 3080fb6c и local/remote notes, последний distinct objective .20, .21 свободен, тот же block. [Отчёт](ESTIMATION_V5_11_ZERO_WOODEN_HEART_2026_12_03.md). Последний run_49d6a0c5881e4a0680a480a7f6be8216: один предмет, OCR/vision читает иврит и размеры; Parts Check gaps_found, 0 blocks/parts, demand 0. Фильтр native stroke width >= .65 оставляет 8 из 2623 отрезков фасада и 0 из 761 плана. Контрольный offline threshold .24 восстанавливает 27/2 контуров вместо 2/0, это диагностика, не утверждённый новый порог. Дополнительно front bbox XYWH/LTRB неоднозначен, все 11 model observations с null candidate_id остаются unbound в native-only planner. Исправление только представления bbox даёт valid boxes, но всё ещё 0 blocks/parts. Пустая деталировка сохраняется как numeric 0 при partial=true. Baseline replay воспроизвёл пустой результат, source-audit hash совпал, request fingerprints 3/4 совпали, причина front fingerprint difference unknown. Шесть implicated source files одинаковы V5.11/V5.14; тот же furniture_corr на V5.14 тоже имел total0, прежняя оценка по review_required в .20 скорректирована. В диагностической итерации runtime/AI/production/deploy не менялись; затем утверждён только geometry fix и его выпускV5.15, full checkpoint V5.4 не переименован.

Допуск тонких CAD линий исправлен и опубликован вV5.15 по прямой команде владельца, геометрия27/2 подтверждена. Остальные предложения (координаты/route без native ID, uncomputed против zero-cost) deferred до результата нового полного прогона, не разрешены к реализации этим выпуском. Не добавлять неутверждённые UI уведомления. Приёмка ремонта: точный источник, корректные blocks/parts и размеры, полноценный свежий расчёт после разрешения, регрессии принятых источников. Не считать threshold-only эксперимент или coordinate-only replay готовым решением. Отдельная ошибочная2objectidentity furniture_2_corr и прежние exceptions/503 остаются своими исходами в .20, не смешивать с качеством Adda и импортом прайсов.

### Откат к Labor V5.11,3.17.4.19, опубликован, owner-приёмка pending P1

Прямой запрос владельца3декабря2026: откатить опубликованнуюV5.14 кV5.11. Проверены remote main62613905/branchcd81be16, последний distinct objective.18, .19 свободен, тот же3.17.4block. Цель: точный runtime/test/tool source5fec2628beb70379077d0810d5b407143b762eee, кроме3согласованных build/version меток с новым timestamp для browser update. При этом историческом откате кодV5.12–V5.14 был отозван; история commit/протоколов, данные компаний и issued snapshots остаются. Ни SQL rollback, ни data rewrite, ни force push не нужны. Единственный принятый full checkpointV5.4 не переименовывается. Публикация только после clean exact-SHA1765/11/4shards, verified official artifact и protected publisher; actual Core/wrapper/version/reload/handoff обязательны. [Протокол](LABOR_V5_11_ROLLBACK_2026_12_03.md).

### Текущий принятый checkpoint: Labor V5.4

[verified] Runtime `789a54db2d095c3800e3bf8f46285738c3afa3eb`, build `labor-v5.4-b20261201225647-saved-result-approval`. 2 декабря владелец принял текущий этап V5.4 и запросил полный checkpoint: быстрый Approve, нормальные переходы, работающий Saving spinner, отсутствие лишних/повторяющихся подсказок в Project/Partner/Client. Это owner-приёмка его обычного рабочего прогона, а не отдельная ручная квитанция на каждый автоматизированный сценарий. [Checkpoint V5.4](LABOR_V5_4_PRODUCTION_CHECKPOINT_2026_12_02.md).

Технические проверки: local и clean exact-SHA GitHub1703 Python/11 browser suites; фактические Core/meta/executed wrapper/version.json совпадают, reload/second-tab/handoff проверены. Три Approve, оба порядка и повторные Back покрыты автоматическими проверками. Не выдумываем отдельную owner-проверку каждого из них, всех языковых примеров поиска или принудительного timeout. Исходная редкая потеря ready имеет unknown root cause; forced recovery проверен технически. Диагностика при подготовкеV5.9: CI увидел готовый Projects и app-ready без transition id, пока wrapper ждал id и оставался Loading; механизм ACK mismatch подтверждён, причина потери id unknown. Локально полный сценарий проходит; код переходов/лимиты не меняются, наблюдение в протоколеV5.9. Принятые расчёты, ручные значения и frozen PDF/Summary сохранены. Завершённая V5.4 перенесена в Done Log, подробный диагноз и прежние критерии остаются в [протоколе](LABOR_V5_4_IMPLEMENTATION_2026_12_02.md). Runtime при checkpoint не изменяется.

### Пунктуация и индикаторы ожидания

**pending owner acceptance, P2, продолжение3.17.4.6, Labor V5.10 технически опубликована.** [verified] Общие CSS-only1→2→3точки, локальные catalog/prices, Opening Object, action-specific Opening Last Estimate реализованы; Approving и Saving-spinner сохранены, Calculating убран. Local1759/11, clean exact-SHA GitHub1759/11 и фактическая доставка Core/wrapper/reload/handoff прошли. Предыдущие тексты остаются в [инвентаризацииV5.9](WAITING_COPY_AND_PROJECTS_REVIEW_2026_12_03.md). Более широкая прежняя задача убрать одиночные точки в системных предложениях, включая universal timeout, остаётся pending и в этот релиз не включена. URL/числа/юридические/пользовательские строки глобально не менялись.

**Утверждено владельцем3декабря:** одинаковая анимация1→2→3точки на заглушках и локальных Loading catalog / Updating N prices; исключение Approving: Object Name сохраняется. Loading Object Detail остаётся с тем же названием и общим суффиксом. Навигация к предмету: Opening Object…. Только кнопка Last Estimate: Opening Last Estimate…; остальные File Review маршруты сохраняются. Calculating нигде не показывать, кнопка использует Saving с существующим spinner, без изменения preview/persistence семантики. Размеры/шрифты/сетки/центрирование сохраняются. Терминальные ошибки не являются состояниями ожидания.

**История runtime: откат к Labor V5.11, затем заменён V5.15 по прямой команде владельца.** Runtime `d7feb209afdd10b7c6fbb403ab2d21a36c80d3ce`, точная исходная база `5fec2628beb70379077d0810d5b407143b762eee`, build `labor-v5.11-b20261203164806-rollback-from-v5.14`. Весь product/test/tool sourceV5.11, исключение только3build метки для browser update. Local1765Python и3navigation/version suites passed, исходныйV5.11verified baseline1765/11 повторно проверен, fresh clean exact-SHA1765/11/4shards, official hashes/CRC/reaggregation, protected publisher, Railway и actual public Core/wrapper/version/reload/handoff passed2026-12-03T16:58:48.992Z. Данные компаний, issued версии и историяV5.12–V5.14 сохранены, SQL/business writes0. Fresh owner acceptance pending; full checkpointV5.4 не переименован. [Протокол отката](LABOR_V5_11_ROLLBACK_2026_12_03.md).

**История технического релиза Labor V5.14, отозван при откате:** runtime `62613905e1eabfd7ab6275ec281ff07daa14b4da`, build `labor-v5.14-b20261203161414-price-source-review-safety`, proper promoted/Railway subject Labor V5.14. Local1790Python/11browser и clean exact-SHA GitHub1790/11/4shards passed. Official hashes/CRC/reaggregation, protected publisher, Railway и actual public Core/wrapper/version.json/reload/handoff passed2026-12-03T16:27:14.008Z.3.17.4.18: существующий Needs Review принимает строку с недоказанной ценой/пересчётом без отказа корректных строк. Запрет нулевых активных цен, non-candidate rules, услуги/ручное исправление сохранены. Fresh authenticated owner acceptance pending. [Протокол V5.14](LABOR_V5_14_IMPLEMENTATION_2026_12_03.md).

**Предыдущий технический релиз Labor V5.13:** runtime `f1eb6d4a1b431c1722e4fc2f6e83b9e7c222fa52`, build `labor-v5.13-b20261203154829-naming-project-brand-contacts`, promoted/Railway subject Labor V5.13. Local1784Python/11browser и clean exact-SHA GitHub1784/11/4shards прошли. Official hashes/CRC/reaggregation, protected publisher, Railway и actual public Core/wrapper/version.json/reload/handoff passed2026-12-03T16:00:02.324Z. Исправлены поздний Naming в Project, общий логотип All Projects и PDF contacts. Production writes0, SQL не требуется. Fresh authenticated owner acceptance pending; принятый полный checkpointV5.4 сохраняется. [Протокол V5.13](LABOR_V5_13_IMPLEMENTATION_2026_12_03.md).

**Предыдущий технический релиз Labor V5.12:** runtime `29e42e3983ee183f3820a54c9afc0e580f2bf6ab`, build `labor-v5.12-b20261203143419-consistent-estimates-contacts`, правильный promoted/Railway subject Labor V5.12. Exact-SHA1775Python/11browser/4clean shards, official hashes/CRC/reaggregation, protected publisher и actual public Core/wrapper/version.json/reload/handoff прошли3декабря15:01:56UTC. Поля Maps/Waze уже существовали, production writes0. Fresh authenticated owner acceptance pending; принятый полный checkpointV5.4 сохраняется. [Протокол V5.12](LABOR_V5_12_IMPLEMENTATION_2026_12_03.md).

**Project, P1 pending owner acceptance, Labor 6.9 опубликован.** Второй Furniture 1 (`run_188e5c16c5d048d1a8a69052b089e598`) после процентов показывает `Pending` в себестоимости и на кнопке. [verified] Итог `review_required`, ₪7 732,47 сохранён. Офлайн на коде релиза: если Project открылся с ожидающим Naming, завершение Estimation подставляет стартовые строки, помечает их свежими и останавливает обновление. Контроль без ожидающего Naming один раз читает итог и показывает ₪7 732 и `Review`. Владелец видел название предмета. [verified] Naming успешно сменил `Object 01` на `Office counter` (аудит записи и контрольное чтение, 15:55:02.894), до зарегистрированного перехода в Project в 15:55:06.607. В контрольном воспроизведении одно и то же название `Office counter` уже есть в стартовой строке, Naming завершён к моменту показа результата. Только сохранённый при открытии флаг меняет `Pending`/`Review`. [verified] Production REST: после открытия Project в 15:55:06.607 запрос результата Naming `5c7a84e3-7a3b-415b-a2bf-c52211c6dbaf` завершился в 15:55:06.840, до окончания первого рендера в 15:55:07.506. После двух успешных PATCH `rfq_object_estimates` в 15:57:48 и сохранения плана в 15:57:51 ни одного GET строки предмета по этому estimate ID до 16:01, включая возврат в Project в 15:58:23. Было чтение шапки и маршрута. Контрольный первый Furniture 1 в той же сессии читал `rfq_object_estimates` после завершения. [likely] Рабочий путь совпал с воспроизведённой веткой возврата стартовой строки. Входное значение флага в Streamlit не журналируется напрямую. Приёмка предлагаемой точечной правки: после завершения Estimation показать сохранённую цену и доступный Review при обоих порядках завершения Naming и Estimation, сохранить быстрый Continue и не запускать Estimation повторно. История по запросу владельца: ветка появилась в V5.13 (`f1eb6d4a`) и была восстановлена в V5.15 (`ec988a08`). В Furniture 1 на 6.2 (`run_e25654b62c0c46aea446e3955cd87fa2`) после PATCH в 09:37:30 также нет GET строки предмета, видимый результат неизвестен. Утренний прогон в 10:45 и предыдущий Furniture 1 на 6.8 прочитали финальную строку. Проверка сохранённого Furniture 1: оба порядка Naming и Estimation показывают ₪7 732 и Review, одно финальное чтение, без сети и нового прогона. Локально прошли 2171 тест Python и 11 браузерных наборов, включая восстановление после сбоя чтения и передачу цены до Naming. Runtime `21f5c1d9983d5e54ac9e0e235057e8a6919f0a12`, [точный GitHub UI gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47674787794/job/146163983315), активный Core и wrapper `labor-v6.9-b20261206164330-release`, публичные reload и handoff проверены.

### Labor V5.13: опубликовано, owner-приёмка pending P1

**3.17.4.17, pending owner acceptance P1: поздний Naming восстановлен вV5.15 по прямой команде владельца; новый exact-SHA gate прошёл.** Реализация и local/remote/browser проверены, опубликованоV5.13.  Перед назначением проверены remote main29e42e39/branchd5a42aed и записи, последний distinct objective3.17.4.16, .17 свободен, тот же block. [verified] Deferred Naming использовал source-only conditional UPDATE, в отличие от manual rename RPC с синхронизацией working estimates. Project может сохранить seed/cache Object1/2, а его refresh привязан к Estimation, не к pending Naming. Требование: быстрый Continue остаётся быстрым, завершившийся Naming догоняет Project и связанные рабочие кэши, names-only, без Parts Check/повторного расчёта/нового модельного вызова. Использовать существующий scoped guarded canonical RPC и existing1.5s fragment только до terminal Naming/Estimation/detail readiness. Собственный pending Future не вызывает DB read на каждом tick. Preserve manual rename/CAS, ввод/фокус цены, другие run/company, failure/navigation cancellation и issued snapshots.

**Продолжение3.17.4.16, pending owner acceptance P2: PDF/Contacts восстановлены вV5.15 по прямой команде владельца; новый exact-SHA gate прошёл:** Реализовано, local/remote и визуальный PDF passed.  владелец подтвердил сохранение Maps/Waze и все ссылки PDF. Теперь сделать5значков монохромными, меньше, одинаковыми по видимым габаритам, опустить и увеличить отступ от сайта. По-прежнему одна строка только заполненных ссылок, сайт hyperlink, телефон не hyperlink. Телефон в КП с теми же пробелами, что Contacts, через общий formatter. Старые issued PDF не менять.

**Продолжение3.17.4.6, pending owner acceptance P2: логотип All Projects восстановлен вV5.15 по прямой команде владельца; новый exact-SHA gate прошёл:** Реализовано, общая ось/логотип1440/390 и все navigation viewports passed.  добавить mark рядом с All Projects по тому же общему workflow header/brand-axis правилу, что Project/Object/File Review. Сохранить текущую иерархию, колонки, раскрытия и22px, без нового макета. Владелец принял Company Profile Title Case и Title Case имён File Review; это частичная owner-приёмка V5.12, не full checkpoint.

**Продолжение3.17.4.14, owner acceptance обычного shared/целых листов, 3декабря:** shared работает, распределение целых листов работает; уточнение владельца сохраняется: числовое значение при положительном назначенном числе листов, lowercase shared только вместо системного0. Новая алгоритмическая переделка не утверждалась и не нужна без свидетельства другого поведения. Existing checks уже различают0/1/2/manual.

**Качество расчёта Adda, deferred по прямому указанию владельца, priority P1 при возобновлении, номер не назначен:** в другой компании увидел3.6m² и странное соотношение фасадов/корпуса, причина unknown. Не менять геометрию, количества, нормы, цену компании без сотрудников или расчётную модель в текущем пакете. Триггер возобновления: отдельная команда владельца с конкретным прогоном/частями.

### Первые буквы названий при сохранении

**pending, P2, прямой запрос владельца2декабря; только следующий деплой, номер отдельной задачи пока не назначен.** Автоматически делать первую букву имени проекта и аналогичных именованных полей Project/Partner/Client заглавной при сохранении, если введена строчная. Остальную часть имени сохранять, это не Title Case каждого слова. Не менять ID, привязки, company/parent scope, правила сопоставления существующих записей, отмену/Escape или поведение во время ввода. Без массового переименования старых записей. Точная реализация и работа с существующей общей сущностью проверяются перед внесением, в checkpoint только сохранено требование.

### Следующий фундаментальный блок: редактор сметы, листовые материалы и Additional works

[verified] Исторический технический релиз **Labor V5.9**, runtime `ecd2e770f148496ef9f47f4f06efc835b15bb5dd`. Clean GitHub1750/11/4shards и official artifact проверены; local1750 и3navigation/version suites прошли, полный local1750/11 и restored1750 сохранены в checkpoint. SQL display rename применён1строкой. Actual Core/wrapper/version.json/reload/handoff passed2026-12-03T10:58:40.832Z. Свежая owner-приёмка pending. [ПротоколV5.9](LABOR_V5_9_RELEASE_2026_12_03.md). Следующий финальный promoted commit обязательно начинается с Labor V<версия>; текущее техническое имя деплоя владелец оставил как есть.

**История Labor V5.8, замечания продолжены вV5.9, продолжение3.17.4.11/12.** Принятым полным checkpoint остаётся V5.4. Согласованный пакет опубликован, без дополнительных изменений Approve/переходов или новой архитектуры хранения.

- **Add Material после Save, P1:** [verified] replacement editor удалял все `.object-detail-sheet-editor`, включая открытые формы добавления. Trigger оставался hidden. Удаление ограничено собственными replacement-формами с `data-sheet-editor-for`. Browser Save с открытой формой теперь сохраняет её; Cancel возвращает кнопку; Add→Done→Save→повторное добавление проверены.
- **Approve speed, cancelled дляV5.8:** владелец повторно проверил текущую production и подтвердил очень быстрый Approve, затем прямо снял задачу. Backend/три пути Approve не менять. Предыдущий вывод о12секундах видимой заглушки отозван: серверные интервалы не доказывают время отображения. Save около9секунд при одном изменении остаётся наблюдением владельца, причина unknown; отдельную оптимизацию в этот пакет не включать.
- **Контекст ожидания:** Adding Material… для добавления материала, Adding Work… для реального сохранения добавленных часов; Changing material… для замены. Локальный Done работы не задерживать искусственно; dirty Approving: Object Name сохраняется.
- **Add Work:** Additional Work видна при каждом открытии формы, даже при существующей сохранённой строке. Часы/Cancel/Done смежно с прежними12px, desktop одной строкой; на узкой ширине подпись сверху, поля и кнопки вместе. Числовой редактор/48px данные/оси сохранены.
- **Селекторы:** Group/Family являются только закрытыми placeholders, скрыты/disabled в раскрытом списке. Фокус тихий фиолетовый как у input. Family короче; размеры по вариантам, остальные сетки не меняются. На финальном совместимом Company Catalog варианте кружок C (в native option символ Ⓒ), без ложного C на смешанном семействе.
- **Имена/порядок:** точная подпись MFC / LDSP. Sheet Materials: MDF/HDF → Plywood → MFC / LDSP → Chipboard → Hardboard → OSB → Special plywood → Lightweight panel → Sandwich panel → Gypsum board. Veneer & Laminates: Wood veneer первым, затем HPL/CPL → Compact laminate → Edge banding → Decorative film → Vinyl film. Solid Wood: только generic Oak, Pine, Teak в новом меню; старый каталог/сохранённые записи не удаляются. Glass & Mirrors: Glass, отдельный Extra-clear glass, Mirror. Формулировка Low-iron Glass заменена по последнему уточнению владельца; точный вариант имеет свою каталожную цену. Metal сохраняется, подробный разбор отложен владельцем.
- **Hardware & Components:** Hinges, Drawer Slides, Door Tracks, Gas Lifts и короткие остальные существующие категории. [verified] прежний подбор исключал hardware с `retail_package`, запрашивая `material_only`. Для новых явных покупок доступен точный SKU, а не смешение моделей по слишком общему family pricing key. Валидированный выбор drawer runner сохраняет sold nominal length, обычный geometry/depth fallback не меняется. Газлифт и дверные tracks+rollers найдены в Company Catalog.

[verified] Адресный контроль:150 Python tests, browser Add/Save/повторное открытие и9групп/53семейства,42 Company choices. Read-only actual ADA replay всех993 предлагаемых вариантов прошёл, Parts/geometry не меняются, расходы и закупочные единицы согласованы. Это не production timing и не owner-приёмка. Full local и clean exact-SHA GitHub1737 Python/11browser suites прошли; official artifact SHA256/CRC/4shards/reaggregation проверены. Runtime `6e96c21caec63ddfb70f8939276fa293d9ef103a`, фактические Core/meta/executed wrapper/version.json/reload/handoff совпали 2026-12-03T09:47:54.126Z. Fresh owner acceptance pending. [Протокол V5.8](LABOR_V5_8_IMPLEMENTATION_2026_12_03.md).

**Owner review3декабря11:53–11:56, Labor V5.9 опубликовано, pending owner acceptance P1, продолжение3.17.4.11/12.** Последующая live-проверка владельца: Add Work работает корректно, MFC / LDSP выглядит корректно. Это приёмка обычного пути Add Work и предварительное подтверждение подписи, не отдельная owner-квитанция на все технические сценарии. Остальной пакет остаётся pending owner acceptance. До следующего выпуска разобрать следующие замечания, затем полный checkpoint и обсуждение истории версий.

- **Done и persistence:** владелец требует, чтобы Done Add Work завершал настоящее сохранение с Adding Work, без отдельного Save Changes. [verified] в проверенной владельцемV5.8 Work Done менял только draft/DOM, Material Done был preview=true. В опубликованнойV5.9 оба Done выполняют изолированное сохранение. Прежний технический gate проверял этот старый draft lifecycle и не доказывает новый критерий. Владелец подтвердил: сохранять только добавление, остальные unsaved edits остаются для Save. [verified] локально прошли72 адресных теста и browser Done/Save/reopen/Approve: оба Done пишут только добавление, сохраняются соседние dirty hours и dirty override самой Additional Work. Full local1750/11 и clean GitHub1750/11 прошли; владелец разрешил публикацию этого кандидата как Labor V5.9; Approve speed по-прежнему снят.
- **Общее имя семейства:** MFC / LDSP требуется в названиях материалов во всех каталогах/Company Catalog и смете, не только в Add menu. Общий formatter и Front/Add labels подготовлены локально. Display-only SQL исправлен на реальную reference_material_families и применён вV5.9:1строка, identity unchanged. Canonical code, aliases, SKU/цены и старые frozen issued документы сохранены.
- **One-sided:** [verified] screenshot route pa_qXyYCGst7, company610, run_a56873e1d7d943118b1d320d96d85492, object-002 содержит ручную закупку10м² LDSP8mm. Catalog pricing identity сейчас только family+thickness,6вариантов8mm отличаются grade/one/two-sided только в имени, поэтому выбор не показывает различие. Resolver выбрал P2 one-sided. Не убирать реальное свойство из имени и не менять молча цену; согласовать явный вариант/нормальную исходную спецификацию.
- **Карандаш:** [verified] только sheet_scope с привязкой к деталям имеет pencil, purchase_scope не имеет. У LDSP8 ручное additional-material без деталей; Plywood12 на screenshot добавлен владельцем. Исходный Gypsum12.5(cb-material-012) тоже purchase-only и без pencil: условие уже, чем запрос «все исходные sheet строки». Владелец подтвердил, что у вручную добавленных позиций карандаша быть не должно. Это не дефект, оставить как есть. Исходный Gypsum отмечен отдельно, без автоматического расширения wood-sheet маршрутов; при известной детали её маршрут по-прежнему перестраивается.
- **Checkpoint, completed local preservation:** полный локальный checkpoint исходников/records/evidence подготовлен до следующего фундаментального блока, квитанции в [протоколе](LABOR_V5_8_LOCAL_CHECKPOINT_2026_12_03.md); V5.8 содержит перечисленные открытые замечания и не должна объявляться безусловно принятой. Сохранить точные runtime/records/evidence и отделить технический архив от исправления/owner acceptance.

**История версий, pending owner acceptance P1, 3.17.4.13, Labor V5.11, прямо утверждено владельцем3декабря.** Это продолжение существующего блока3.17.4, новый major/block не вводится. Перед назначением сверены GitHub origin/main/origin/codex/labor-v3-pdf и records, последний назначенный distinct task3.17.4.12; .13 ранее не использовался. Принята точная структура All Projects→Partner(включая Unknown)→Project→File(даже единственный)→Versions→Subversions. Убрать только Calculation, сохранить нынешнее оформление, колонки Client/Calculation/Total/PDF, PDF/XLS и таблицы сохранённых предметов. Подпись Grouped by Partner, кнопка Open File Review у каждой версии/подверсии, стрелка только при дочерних подверсиях,22px. Не переносить макет эскиза целиком и не скрывать единственный файл.

Происхождение подверсии устанавливает только действие Open File Review из All Projects: V4 или V4.1→следующая свободная V4.n, безV4.1.1. Новая загрузка и полный цикл того же файла→следующая основная версия. Save Changes сохраняет рабочий draft; выпуск через Generate Proposal фиксирует новую выданную версию. Открытие создаёт отдельные RFQ/estimate, старые снимки/источники/PDF/XLS не меняются. Состав включённых предметов и количества берутся из выбранного frozen calculation, ignored определяется по сохранённому составу. Новые issued snapshots также сохраняют полный File Review; для старых ignored-имена/вторичная Detection-мета берутся из сохранённого источника, их точная историческая редакция ранее не фиксировалась.

**Owner failure3декабря14:43, active P1, repair Labor V5.11:** Open File Review V1 не открылся. [verified] RPC успешно создал отдельный draft, затем настоящий loader упал: restored usage не содержит rfq_processing_cycle, timings=None, V5.10 делал распаковку None. Точный read-only replay owner-draft воспроизвёл TypeError. Узкий fix нормализует optional timings только в restored branch. Native browser test теперь использует реальный loader вместо полной подмены; added Python ordinary/restored cases. После fix actual-data replay2objects/source passed, production writes0. Loader-only full local1761/11 и clean remote1761/11 прошли. Объединённый пакет дополнен area-cost repair3.17.4.14 и опубликован: finalPython1765, local11browser coverage + targeted final cancellation, clean exact-SHA GitHub1765/11, artifact4shards/hashes/CRC/reaggregation и реальная Core/wrapper/reload/handoff доставка прошли. Fresh authenticated owner acceptance pending. Номер3.17.4.13 сохраняется. [Протокол V5.11](LABOR_V5_11_IMPLEMENTATION_2026_12_03.md).

**Распределение листовых затрат, pending owner acceptance P1, 3.17.4.14, Labor V5.11, утверждено владельцем3декабря:** общую стоимость закупленной фанеры/листов распределять по площади между предметами и внутри предмета между фасадами/корпусом/другими потребителями. Прямо подтверждён выбор оставить фактическую дозакупку целых листов в Purchase Quantity: она может быть0, Total с положительной потребностью получает свою долю. Сохранить manual overrides, реальные закупки, geometry/Labor, исключение/восстановление и immutable issued snapshots; не вводить дробную закупку/новую подпись/лишние сообщения. Назначение .14 проверено по текущим remote main/branch и records, .13 был последним, блок3.17.4 не меняется. [verified] Actual Adda35lines replay: body54.51/front290.60 у Corner Display Cabinet, оба положительны, общий итог3листа/801ILS сохранён; production writes0. Технически опубликовано: runtime `5fec2628beb70379077d0810d5b407143b762eee`; finalPython1765, local11browser coverage и focused final cancellation, clean exact-SHA GitHub1765/11, official artifact/4shards/CRC/reaggregation и actual public Core/wrapper/reload/handoff прошли. Дополнительно исправлены публикация изменившейся доли соседнего предмета и восстановление подтверждённого0при Escape. Fresh owner acceptance pending, первое authenticated live-open время не измерено. Пользователь возобновил публикацию объединённого релиза, прежний hold снят. [Протокол V5.11](LABOR_V5_11_IMPLEMENTATION_2026_12_03.md).

### Labor V5.12: опубликовано 3 декабря, pending owner acceptance P1

Продолжение3.17.4.13: владелец подтвердил открытие прошлых File Review и отдельный файл при разном содержимом. Одинаковые байты в одном проекте сохраняют одну историю/нумерацию, имя каждой загрузки показывается у версии. Ранее предложенное разделение по имени отозвано владельцем. Issued snapshots/PDF/XLS/привязки не переписываются. Простой показ имени не должен создавать edit или новый Parts Check.

Продолжение3.17.4.14: целые листы внутри предмета распределяются между активными потребляющими scope, стремясь убрать нули. Сначала по одному, при дефиците приоритет Front Panels, остаток по площади. Общая физическая закупка не увеличивается; ручные quantities сохраняются. Стоимость отдельно делится по площади. Только системный0листов показывается как `shared`, строго со строчной; числовой baseline, редактирование и Escape сохраняются. Manual0не маскируется. Это явное уточнение прежней политики: дробная закупка не вводится.

3.17.4.15, pending owner acceptance P1, технически опубликовано, единые суммы UI/КП: последний назначенный task3.17.4.14 проверен по remote main/branch и records, .15 свободен, block не меняется. V5 snapshot61361.75/PDF61362 против UI61361: browser считал из округлённых visible prices9503/32098 вместо точных9503.47/32097.71. Использовать точный числовой basis; focus/blur/Escape не пишут округлённые цены. Display округление одинаковое, underlying cents/выданная история сохраняются.

Продолжение3.17.4.6, pending owner acceptance P1, технически опубликовано: единая canonical object-name сущность с общим display-правилом каждого слова с заглавной. File Review/Project/Object/All Projects/новые КП/Summary используют его, CAS/ручное переименование и frozen source сохраняются. Company Profile с заглавных букв, аналогичные page headings единообразны. Upload: после owner screenshot16:24 добавить небольшой scroll clearance над фиксированным Privacy Policy, без сдвига подвала; проверка1440×674 и прежних viewport/переходов.

Регрессия владельца4декабря, продолжение3.17.4.6, исправлена вLabor V5.18, pending owner acceptance P1: ручное Base cabinet→Kitchen cabinet в File Review не дошло до Project. В actual V5.17 run_7174eca9f61e49958b3e61306a5c5181 canonical row/estimate/input остались Base cabinet, успешного name-write audit нет. Offline current Continue при новом widget value и старом prepared plan воспроизводит запуск старого имени; если name callback успел сохраниться, перенос корректен. Точный браузерный порядок callback/CAS unknown, не считать установленным по одной реплике. V5.18 проверено в real browser fixture: немедленный Continue сохраняет имя наProject и при возврате File Review; late Naming сохраняет активную цену/focus. Owner pilot-account повтор pending. Требование: Enter/blur/немедленный Continue сохраняют последнее ручное имя в единую рабочую сущность и launch snapshot до immutable input, deferred Naming не затирает его; сохранить быстрый переход/CAS/issued history, проверить live authenticated flow. [Разбор](LABOR_V5_17_OWNER_RUN_AUDIT_2026_12_04.md).

3.17.4.16, pending owner acceptance P1, технически опубликовано: прямо добавлено владельцем в этот же релиз. Contacts Google Maps/Waze, owner save/reopen/member readonly и server/client URL checks. Новое КП: сайт hyperlink, под ним одна строка только заполненных ссылок, Instagram icon, Facebook icon, LinkedIn icon, Waze icon, Google Maps icon. Отсутствующие не показывать, телефон оставить обычным текстом. Последнее решение отменяет две строки/полные названия соцсетей. Freeze links вместе с профилем; старые документы не переписываются. Nullable migrationcompanies.google_maps_url/waze_url, без правок существующих значений/ролей. .16 следующий distinct objective после .15, тот же block.

Владелец прямо разрешил обновить прежние literal test expectations для нового поведения после auto-review отказа: assertions/защиты/gate сохраняются, дополняются conservation, CAS/no-write, точными суммами, native UI и link annotations. Финальный promoted/Railway subject начинается Labor V5.12. [verified] Local1775Python, reused local11browser coverage с focused retry, final clean exact-SHA remote1775/11/4shards и actual public delivery прошли; детали и material limits в протоколе. Прежний принятый полный checkpointV5.4 не заменяется техническими проверками.

**Agent observation, deferred P2, trigger повтор в CI/owner:** один CI96039fb7 Objects check не отозвал PDF-link сразу после edit production time. Причина unknown, pricing код/исходный assertion не менялись, финальный5fec2628 проходит тот же контроль. Сохранить наблюдение, не заявлять причинное исправление и не открывать отдельную реализацию без нового свидетельства.

[verified] Labor V5.10 опубликована, runtime `dd1909f170c63a3f7c2a69e2a54ae3c53e5d1a99`. Полный local1759Python/11browser и clean exact-SHA GitHub1759/11 прошли;4shards/hashes/CRC/reaggregation проверены. AddaV1/V4 transaction-local real-data replay подтверждает цены/overrides/состав, последовательныеVn.1→Vn.2→Vn.3, fresh upload→V5, retry/tenant isolation и настоящий Project loader под изменёнными текущими ставками. Hash-verified Parts Check и immutable input IDs перепривязаны. Миграция применена: обе function bodies совпадают с проверенным SQL, restore только service_role, все9выданных записей неизменны. Railway и фактические Core/meta/executed wrapper/version.json, reload/second-tab/handoff прошли. Свежая authenticated owner-проверка редактирования/выпуска подверсии pending; доступного авторизованного браузера не было. Предыдущий принятый полный checkpointV5.4 сохранён. [Протокол и квитанции](LABOR_V5_10_IMPLEMENTATION_2026_12_03.md).

[verified] Предыдущий технический релиз **Labor V5.7**, runtime `4e6c28cfc43f9efe441dccd926e545005da34017`,
опубликован3декабря2026 через protected publisher. Девять групп и общий числовой
редактор, однострочный Add Work реализованы. Local exact-SHA1734/11 и clean
GitHub1734/11 прошли; artifact/4 shard hashes/CRC/reaggregation проверены,
Railway success. Public Core/meta/executed wrapper/version.json, reload и handoff
прошли2026-12-02T22:50:09.976Z. Fresh owner acceptance pending, checkpointV5.4
сохранён. [Протокол V5.7](LABOR_V5_7_IMPLEMENTATION_2026_12_03.md).

**Owner review3декабря, pending owner acceptance P1, Labor V5.7 опубликовано, продолжение3.17.4.11/12. Владелец утвердил9групп и явно разрешил деплой.** По трём скриншотам от2декабря22:42-22:43 владелец отклонил оформление новых composers: input в Add Material/Add Work имеют синюю внутреннюю рамку и не совпадают с существующими Material/Labor по размеру/шрифту/фокусу. Прямое требование: использовать тот же вид существующих числовых input, без второго набора визуальных правил; юнит внутри, скрывается при фокусе. В Add Work убрать видимую надпись Additional Work из формы; оставить часы и сразу Cancel/Done одной строкой с прежними12px. Это изменение формы, имя уже добавленной итоговой строки Labor не переименовывать без запроса. Сохранить оси,48px, остальные строки, расчёты и принятые пути Save/Approve. [verified] Код composers содержит собственные96px/16px/radius6 правила без принятого focus style; Work рассчитывает отступ от итоговых часов summary вместо столбца HOURS, что вместе с flex-wrap переносит кнопки. Скриншоты подтверждают визуальную регрессию; технический gateV5.6 не означал owner-приёмку макета.

**Утверждённая3декабря группировка Add Material дляV5.7:** первый select Group, затем Family/тип внутри группы, затем только необходимые параметры и количество.9групп: Sheet Materials(10семейств), Veneer & Laminates(6), Solid Wood(1), Glass & Mirrors(2), Metal(4), Plastics(3), Stone & Solid Surface(6), Finishes & Consumables(4), Hardware & Components(1). Все37 текущих доступных семейств распределены ровно один раз, без потерь/дубликатов. Это навигация выбора, не замена существующих категорий строк сметы/ценовых идентичностей/схемы хранения. Единственный однозначный вариант пропускать без лишнего select; недоступные варианты не выдумывать. Ширина select по самому длинному варианту своего текущего уровня, последовательные Cancel/Done и одинаковые12px. Пример Sheet Materials → Plywood →18mm →2.5m² →Cancel/Done; Work:2.5h →Cancel/Done. Владелец утвердил структуру и публикацию; следующая версия Labor V5.7. V5.7 опубликована: exact-SHA local1734/11 и clean GitHub1734/11 прошли, официальный artifact проверен, реальный Core/wrapper/version.json совпадает, reload/handoff прошли. Свежая owner-приёмка остаётся pending, это не новый полный checkpoint. Работа3.17.4.11/12 сохраняет номера, новый блок/задача не создаются.

[verified] V5.6 runtime `3a5f233419ad3fe9e3dc2f194da78f16e3693586` опубликован
через protected publisher после local1734/11 и clean exact-SHA GitHub1734/11.
Официальный artifact/4 shard hashes/CRC/reaggregation проверены. Реальный каталог,
read-only ADA полный SC и37семейств/488вариантов проверены; Core/meta/executed
wrapper/version.json, reload/secondary-tab/handoff совпали17:45:55UTC.
Это техническая доставка, не fresh owner/model acceptance. Принятый checkpointV5.4
сохранён. [Протокол V5.6](LABOR_V5_6_IMPLEMENTATION_2026_12_02.md).

**pending owner acceptance, P1, Labor V5.6, технически опубликовано2декабря2026.** Владелец принял светлый эскиз с последовательными полями/Cancel/Done, юнитом скрываемым при фокусе и явно разрешил реализацию/публикацию. Высоту новой строки Additional Work оставил как на эскизе. GitHub и local records сверены: последний task3.17.4.10. Add Material получает3.17.4.11, Add Work3.17.4.12, тот же block3.17.4; причинная починка Done/Approve/dashboard продолжает3.17.4.10. Материалы и часы участвуют в полной смете, Overhead/VAT/Project/PDF/Summary через существующие расчётные механизмы. Готовые результаты и принятый checkpointV5.4 защищены, V5.5 с известным Done дефектом не объявлять checkpoint. Состав и проверки следующего пакета ниже; старые ограничения неактивных Add кнопок заменены этим прямым разрешением.


**История V5.5, работа3.17.4.10, superseded by V5.6.** Владелец2декабря явно разрешил реализацию по эскизу и минимальные точечные изменения. GitHub TODO/current branch и локальные записи сверены: последний отдельный исход3.17.4.9, назначений3.17.4.10 нет; это следующий task в существующем Estimation/Labor block3.17.4, без новой схемы major/block. Принятый V5.4 checkpoint защищён. Это редактор сметы, не редактор состава предмета/CAD.

1. **Тип/толщина основных листовых материалов, pending owner acceptance P1, implemented и технически проверено.** Детали, их L/W и физическое количество уже известны. Через карандаш открывать компактный редактор типа и толщины, без постоянного множества селекторов. Допустимые типы/толщины ограничить назначением деталей и совместимыми каталожными вариантами (не предлагать тонкий оргалит как произвольную замену корпусной ЛДСП). При смене типа выбрать доступную толщину, ближайшую к последнему выбранному значению предыдущего материала. Технические маршруты, зависимые работы/покрытие/закупки пересчитываются для известных деталей; владелец НЕ требовал сохранять часы при смене технологии. Прежняя трактовка агента о такой заморозке ошибочна и заменена этим уточнением. При одинаковом расстоянии между толщинами конкретное правило пока предложение, не owner-решение.
2. **Ручное количество, pending owner acceptance P1, implemented и технически проверено.** Пользователь свободно увеличивает/уменьшает потребность или закупочное количество по своему усмотрению. Закупки остаются кратны своим реальным unit/package. Работы от такой закупочной правки не меняются; не выводить новую геометрию/число деталей из изменённой площади или запасов.
3. **Обратимое исключение закупки, pending owner acceptance P1, implemented и технически проверено.** Крестик делает строку серой и зачёркнутой, строка остаётся видимой. Материал исключён из закупочных итогов/новых экспортов, начисленные работы остаются. Восстановление возвращает прежние значения/правки. Итоговое решение владельца отменяет промежуточный выбор каскадного исключения работ. Исключение/добавление физических деталей и изменение состава предмета явно отменены для этого блока.
4. **Добавить материал, pending owner acceptance P1, работа3.17.4.11, Labor V5.6.** Уточнение владельца: показывать светлый эскиз сразу с двумя открытыми формами, без необходимости нажимать кнопки для просмотра. Следующее уточнение: форма Add Material не привязана к колонкам таблицы; селекторы под самый длинный вариант, затем количество и сразу Cancel/Done, между всеми блоками одинаковые12px. В Add Work часы можно оставить под HOURS, действия сразу после input с тем же отступом. Как в существующих input, юнит скрывается при фокусе и возвращается при выходе. Подписи кнопок Add Material и Add Work, все слова с заглавной буквы. Владелец2декабря после V5.5 попросил функционал после согласования эскиза: такая же компактная форма, семейство → только необходимые зависимые признаки/толщина → Required material. Юнит автоматически внутри input количества, отдельные unit/price/purchase поля в форме не выводить. Cancel/Escape отменяют; Done вставляет обычную строку в её существующую материальную категорию, где становятся видны цена/закупка/итог. Предлагать существующие совместимые варианты каталога компании/референса, закупки кратны действующим unit/package с общей stock экономикой. Это отдельная закупка, физические детали/связанные работы не придумывать, Labor автоматически не добавлять. Старое предложение напоминания про работы не активировать отдельным новым уведомлением без согласования. Владелец утвердил эскиз и реализацию/публикацию, код опубликован вV5.6,1734 Python/11 browser suites и публичная доставка проверены, свежая owner-приёмка pending.
5. **Additional works, pending owner acceptance P1, работа3.17.4.12, Labor V5.6.** Владелец2декабря задал максимально простой путь: Add work в Labor открывает компактную форму с фиксированным Additional Work и количеством часов (h внутри input), Cancel/Done. На Done появляется строка Labor; считать по действующим ставкам/payroll/taxes, без автоматического маршрута по материалу и без дополнительного поля имени. Это не existing Additional Assembly с нормами LED/зеркал/коробов и не категория материалов. Внедрение в одном следующем пакете с Add Material и исправлением Done, после приёмки эскиза; владелец утвердил пакет, код опубликован вV5.6,1734 Python/11 browser suites и публичная доставка проверены, свежая owner-приёмка pending.
6. **Применение и фронты, pending owner acceptance P1, implemented и технически проверено.** Front panels всегда отдельная категория/позиция с независимым редактированием и отдельной потребностью, даже при совпадении LDSP17mm с корпусом. Отображать только при реально имеющихся front part roles. Остальные применения одного материала объединять: в новой подстроке перечислить назначения и ОБЩЕЕ число деталей, например `carcass, shelves · 12 pc`, без числа деталей для каждого блока/назначения. Только новая подстрока пишется со строчной буквы. Названия/оформление самих материалов и существующих заголовков не переводить в нижний регистр; прошлое расширение этого уточнения агентом отменено. Владелец утвердил48px и сохранение вертикального центрирования. Новая подстрока курсивом. Карандаш и крестик маленькие сразу ПОСЛЕ кружочка C/I/A. Ось кружочка, существующая вложенность, ширины колонок, оформление названий, остальные экраны/верстка не меняются без отдельного подтверждения. Отдельный прежний Front Panels picker убрать из интерфейса, сохранив его действующий расчётный механизм/привязку part_ids. Раздельное редактирование корпуса/фронтов не должно приводить к двойной закупке общего stock или потере стабильной аллокации. Additional works находятся только в Labor, никогда в материалах.

**История уточненияV5.5 от2декабря (Add/Done продолжены вV5.6):** владелец принял компактный эскиз и явно попросил накатывать как **Labor V5.5**, это последнее указание вместо промежуточного предложения5.6. Внешнее название деплоя начинается с версии продукта, внутренний work number остаётся3.17.4.10. Front panels первым блоком; серые цифры в исключённых строках, SVG-крестик/стрелка восстановления на центральной оси; крестик у всех материалов, только закупка, локальный черновик без перекрытия/запроса. Выбор типа/толщины локален до Done, Cancel/Escape отменяют; без видимых Material/Thickness, компактные селекторы с отступом стрелки и раздельные Cancel/Done. Подгрузка только спиннером у карандаша. Матрица совместимости в каталоге БД, варианты подготавливаются заранее и кэшируются по компании, свежая цена проверяется на Done. Approve по эталону принятой V5.4: готовые/сохранённые данные подтверждаются быстро, несохранённые проходят Save под единой прежней заглушкой Approving. Project показывает каждое слово имени предмета с заглавной буквы, сохраняемые имена/ID не переименовывать. В техническом dashboard R1/R2 не обрезать. Add Material/Work остаются неактивными. [Состав и проверка уточнения](LABOR_V5_5_DESIGN_REFINEMENT_2026_12_02.md). Это разрешение реализации/публикации, не свежая owner-приёмка готовой версии.

**История дефекта Done V5.5, технически исправлен вV5.6, работа3.17.4.10.** Owner подтвердил редактор/Cancel/cross/серые цифры, Approve/Project ещё не проверял. После Done без нажатия Save видны новые цена/толщина, затем красное Retry save. Telemetry16:00:07UTC: KeyError на этапе pricing. Read-only replay actual ADA8/8 воспроизводит потерю sheet scope при переходе на новую stock selection до обновления привязок; изолирующий вариант с canonical scopes8/8 проходит. Причинное исправление опубликовано вV5.6 (stable scope rebinding), actual ADA8/8 и clean exact-SHA1734/11 прошли; свежую owner-приёмку всех Done/Approve сценариев не заявлять. Сохранить все purchase-only controls, устранить причинную потерю идентичности и неверную привязку ошибки Done к Save, не менять согласованные Save/Approve и момент persistence молча. [Подробная диагностика](LABOR_V5_5_DESIGN_REFINEMENT_2026_12_02.md#owner-review-and-confirmed-done-defect-2-december-1800). Последующий owner-прогон: Approve из ошибочного черновика показывает Approving и возвращает в Object без подтверждения, Retry save снова красный; выйти удалось через Back to Project → Leave Without Saving. В том же следующем согласованном пакете исправить этот путь, восстановить название предмета в Approving. Новое прямое уточнение dashboard: строго одна строка, длинная строка растёт влево с сохранённым правым краем, без wrap; Total lap сократить до Total. Это заменяет прежний wrap-вариант, а не добавляет второй dashboard.

**Уточнение V5.5 опубликовано2декабря:** runtime `e026bc42617c79bc8473ba505fddd1496770313e`, build `labor-v5.5-b20261202145240-compact-material-editor`. Local1725 Python/11 browser suites passed; clean exact-SHA GitHub1725/11 passed, официальный artifact SHA256/CRC/4 shards проверен. Public Core/meta/executed wrapper/version.json, reload/second-tab/handoff passed 2026-12-02T15:57:23.838Z. Компактный редактор, pending spinner, inline cross/all-material restore и принятые три пути Approve проверены автоматизированно. **Свежая owner-приёмка pending**, checkpoint V5.4 сохранён. [Подробная проверка уточнения](LABOR_V5_5_DESIGN_REFINEMENT_2026_12_02.md).

**Первоначальная реализация V5.5, опубликована2декабря:** release `a2ad7b0a21d665f5c13696eb28114fab1d2023de`, build `labor-v5.5-b20261202095622-sheet-material-editor`. Clean exact-SHA GitHub1719 Python/11 browser suites, официальный artifact SHA256/CRC/4 shards проверены. Локально11 browser suites/750s, финальный backend1719 Python и corrected Approve/recovery passed. Public Core/meta/executed wrapper/version.json совпадают, reload и second-tab/handoff прошли. Frozen actual ADA сохраняет геометрию/фронты и восстанавливает закупку без платных/сетевых вызовов. **Свежая owner-приёмка V5.5 pending**, принятым checkpoint остаётся V5.4. Исправлена гонка самого теста Reload, production timeout/Approve не переписывались. [Состав и проверка](LABOR_V5_5_IMPLEMENTATION_2026_12_02.md). Пунктуация/капитализация выше сохранены pending, в узкий текущий material editor не включены.

**Сохранённые ограничения:** пока листовые материалы; переход на массив не включать молча, это отдельный ранее обсуждавшийся сценарий, а не принятая часть текущего состава. Не добавлять редактор деталей/автоматическое придумывание работ. Принятые ручные значения, company/parent access, жизненный цикл draft→Save→Approve V5.4, готовые соседние карточки и immutable issued PDF/Summary защищены. Быстрые последовательные изменения должны показывать последний выбор, без применения устаревшего preview. Ни сохранение требований, ни кликабельный эскиз не доказывают реализацию/промышленную корректность.

**Эскизы, design proposal, готовы2декабря:** [два локальных варианта](/Users/qb/.codex/visualizations/2026/12/01/01a23121-4a48-73f3-a627-e9eb93ab9bf2/sheet-material-editor.html), редактор под строкой и компактное окно по карандашу. В эскизе предложена высота58px для названия и новой подстроки; это не изменение Excel row heights или runtime CSS. Front panels отдельны даже при LDSP17mm с корпусом; дополнительные работы только в Labor; lowercase только usage-подстрока. Проверены клики/ближайшая толщина/независимость фронтов, Cancel/Escape, закупочная кратность без изменения часов, исключение/восстановление, дополнительный материал без Labor с напоминанием, ручные часы и320px без горизонтального overflow. Визуально просмотрены desktop/mobile. Receipt: `.artifact-work/material-editor-design-20261202/verification.json` в shared Documents workspace. Исправлено локальное использование native submit, запрещённого sandbox iframe; production не затрагивался. Примерные материалы/цены/часы служат только проверке интерфейса, это не реальные catalog quotes или новый Labor benchmark. Этот кликабельный эскиз остаётся design evidence; после него владелец явно разрешил V5.5 с уточнениями выше. Функциональные Add Material/Work из эскиза не включать в V5.5.

### Быстрые последовательные правки метаданных File Review

**pending, P2, предложение по результатам диагностики, без нового work number и вне утверждённого V5.4.** [verified] При выборе Tverskaya и немедленном новом переименовании, до подтверждения первого, React может временно вернуть старое имя. При искусственной задержке сохранения150ms второй Enter иногда не подтверждает последнее видимое значение. Тот же сценарий воспроизведён на неизменённых metadata-файлах V5.3, это не регрессия подавления Chrome autofill в V5.4. Обычные независимые подтверждённые правки, пустой blur/Escape и scoped matching проверяются в текущем gate. Предложенный отдельный исход: сохранять последний ввод при перекрывающихся native ACK без лишних full rerun/блокировки другого поля. Не запускать новый цикл исправления молча. Evidence: локальные metadata setter/event traces и сравнение с3453122b; материалы в outputs/labor-v5.4-target-browser/metadata_trace.mjs и .artifact-work/labor-v5.4/metadata-baseline-console.txt. Это не объявлено исправленным.

### Labor V5.3: завершить текущий материальный пакет

**История V5.3, superseded by V5.4: технический релиз сохранён; отклонённый live Approve/Save исправлен и опубликован в V5.4. Текущий рабочий цикл принят в V5.4, границы описаны выше.** Владелец прямо разрешил реализацию и деплой текущего пакета. [verified] Runtime `6aaea79355fb708f32078e909c0eaea74449842d`, build `labor-v5.3-b20261201195025-catalog-glass-solid-aliases` опубликован штатным protected publisher. Local1684/11 passed709.388s; clean exact-SHA remote1684/11 passed403.03s, workflow46730913323, gate142946592811, official artifact15534421267. Digest/CRC/четыре clean shards независимо проверены. Реальные Core/meta/executed wrapper/version.json совпали, blocked tab без Core/reload/handoff прошли 2026-12-01T20:05:47.067Z. Owner-приёмка отделена от автоматических проверок. Новый major/block и checkpoint не создавались.

- Цены стекла/зеркал, существующая3.17.4.6: совместимая действующая C/I-цена по типу/толщине и фактической площади/количеству, как полная закупочная цена готовой обработанной детали с работами поставщика. Убрать старые fixed allowances и повторные надбавки обработки. A не использовать только для этих закупок; остальные Assumption и действующие нормы остаются. Отсутствующая совместимая цена требует уточнения, не0/A.
- Строгие алиасы массива, продолжение3.17.4.9: закончить выявленные ложные отрицания («дубовая доска», «дуб в массиве») и обход evidence gate через слишком широкий family alias. Явное указание с источником/привязкой к детали обязательно; обычная древесная текстура и название породы не являются доказательством массива. Расчёт производства/покрытия из V5.2 повторно не строить. Чисто визуальный классификатор не включён; свежая owner-приёмка на реальном файле остаётся deferred.
- Защищаемый Additional Assembly: нынешние группы LED и60min,60min/короб, текущие зеркала/прочие детали, ручные overrides. ADA-контроль: LED5ч+короба8ч+зеркала3ч=16ч. Отдельная электрика отменена.

Выполненные критерии технической проверки: текстовые positive/negative aliases; frozen ADA с C/I без A для стекла/зеркал и прежними16ч Assembly; once-only QTY/стоимость/ручные edits; новая frozen PDF/Summary пара и неизменность выданных версий; полный local и clean exact-SHA GitHub UI gate; фактические Core/wrapper build checks. [verified] Кандидат реализует каталожные закупки и строгие aliases. Read-only replay реального ADA: зеркала C350.00/420.07 ₪, стекло I1098.14 ₪, Assembly прежние16ч. Изменение рабочих снимков/issued документов не выполнялось. Полный local/clean remote gate и публичная доставка подтверждены выше. Свежая owner-приёмка остаётся открытой. Следующий функциональный блок, ускорение и расширение интерфейса в пакет не добавлены.


[verified] Последний полностью принятый checkpoint: **Labor V4.11**, runtimed1c82ec0, принят владельцем как
текущая точка этапа: Lev1 прошёл, логотипы проверены, заглушки/Review/Back проверены,
«глобально всё хорошо». Полный checkpoint готов: runtime/records восстановлены
побайтово, receipts сохранены. Подробный отдельный PDF/unsupported-browser ручной результат не заявлен,
старые явно deferred проверки сохраняются. [Checkpoint](LABOR_V4_11_PRODUCTION_CHECKPOINT_2026_12_01.md),
[подробный конспект для нового чата](LABOR_V4_11_FULL_CHAT_HANDOFF_2026_12_01.md).

[verified] Предыдущий runtime **Labor V5.3**. Прежняя сверка wrapper V5.2 закрыта V5.3

**completed technical delivery,1декабря2026, работа3.17.4.9.** В V5.2 Core был обновлён, а metadata wrapper оставалась V5.1. Штатная публикация V5.3 обновила оба слоя: фактические Core/meta/executed wrapper/version.json совпадают, reload/handoff проверены. Вход Cloudflare и изменение настроек не потребовались. Причина прежнего отставания не установлена. Этот технический хвост убран из активной очереди; owner-приёмка массива остаётся deferred до подходящего файла. [Текущий протокол](LABOR_V5_3_IMPLEMENTATION_2026_12_01.md#published-result).


[verified] Предыдущий checkpoint **Labor V5.1**, runtime `cfb76cd2`, техническая доставка
завершена 1 декабря 2026. Clean exact-SHA1548/11 и Core/wrapper/version parity,
reload/second-tab/handoff прошли. 1 декабря владелец прямо принял Summary:
«summary окей» и запросил checkpoint. На момент V5.1 подсказки Partner/Project и Approving не были проверены; текущий цикл принят владельцем в V5.4, расширенные языковые примеры не объявлены owner-проверенными.
[Checkpoint V5.1 с границами приёмки](LABOR_V5_1_PRODUCTION_CHECKPOINT_2026_12_01.md),
[протокол релиза](LABOR_V5_1_IMPLEMENTATION_2026_12_01.md).

### Продолжение Labor V5: два блока по решению владельца

**История принятого плана V5, P1: первый блок реализован; Summary принят в V5.1, текущий цикл Approve/переходов/native popup принят в V5.4.** Сначала
Summary и подсказки Partner/Project, затем производственные расширения.
Макет и формат Summary принят владельцем 1 декабря 2026: «Утверждаем этот
макет и этот формат». Релиз Labor V5.1 опубликован и технически проверен. Summary принят владельцем; текущий рабочий цикл принят в V5.4. Отдельная ручная проверка всех языковых примеров не заявлена.
Два блока ниже являются очередностью продукта, не новой схемой
major.block.task. Существующие номера сохранены; autocomplete получил следующий свободный номер 3.17.4.8 после сверки GitHub и проектных записей, без перехода в другой нумерованный блок.

**Первый блок: completed technical delivery; owner acceptance Summary и обычного цикла зафиксирована в V5.1/V5.4. Исторические требования, не новая очередь реализации.**

1. Summary, работа 3.16.5: компактный Excel-образец принят владельцем;
   выдача реализована одновременно с Generated Proposal. Уточнение владельца 1 декабря: один лист,
   без отдельной сводки предметов и без заголовка Project Summary. Слева логотип
   Costerly; точное уточнение по скриншоту 1 декабря: название проекта в C2
   чёрным, версия в D2, дата в E2, одна горизонталь с логотипом.
   По последнему уточнению ровно четыре фиксированных типа высоты строк:
   логотип (строка 2) 1.20 cm, разделители (1/3 и между разделами) 0.50 cm,
   заголовки 0.80 cm, позиции/итоги/обычный текст 0.65 cm. Никакого изменения
   высоты по содержимому или autofit. Все текстовые блоки слева (включая B/C,
   supplier в H, material id и C2), числовые колонки и их заголовки по центру.
   Отдельное прямое исключение: unit и его значения тоже по центру (D4:D11
   в текущем примере). Вертикальное центрирование сохранить.
   Дата только цифрами: dd/mm/yyyy (LibreOffice локально показывает 01.12.2026),
   без названия месяца. Отдельные заголовки Materials/Labour убрать.
   Заголовки со строчной буквы, исключения MATERIAL, LABOR и аббревиатура QTY.
   Первая таблица: MATERIAL, used in object, unit, QTY, unit ₪, total ₪,
   supplier, material id. Количество только итоговое по проекту, без Qty/item
   и Items. Вторая таблица: LABOR вместо Work, hours, taxes 25%, total ₪.
   Денежные значения в шекелях без сотых; количества и часы с двумя знаками.
   Пока это формат отображения, точные расчётные значения/цены не изменены. Владелец разрешил оставить
   Hours в прежней правой позиции (в макете F), перенос в C не обязателен.
   Итоги total materials, total labor и total materials + labor сохранить.
   [verified] Runtime labor_pay_metrics уже сохраняет pay/taxes/total с 25%
   employer load. При экспорте брать сохранённые поля, не начислять 25% повторно.
   В демонстрационном макете налоги выделены внутри прежнего total, без изменения
   общего итога; это не восстановление отсутствующей реальной payroll-детализации.
   Сохранить все материалы/работы проекта, включая project-level work при наличии.
2. Реализованная связка версий: PDF и XLSX относятся к одному сохранённому version_id
   и снимку расчёта. После изменения материалов/работ новая генерация создаёт
   пару V(n+1); ранее выданную пару не переписывать. Просто скачать ещё раз,
   не меняя расчёт, не должно создавать новую версию. Число Vn здесь является
   версией КП, не версией приложения Labor V5.
   Имена по прямому уточнению владельца: <Name>_V<n>.pdf и
   <Name>_V<n>_Summary.xlsx, например ADA_V3.pdf и ADA_V3_Summary.xlsx.
   Не добавлять Project, Partner или отдельный счётчик версии Summary в имя.
   Сохранить правила безопасного имени. Версия макета не меняет версию КП.
   Пара готова после сохранения обоих файлов; при сбое повторять недостающий
   формат той же версии, без дублирования версии и ложного сообщения об успехе.
3. Агрегация: не сливать разные спецификации/толщины/единицы/валюты/поставщиков,
   различать физическую потребность и закупку листами/упаковками, применять
   количество предметов один раз. Учитывать ручные правки, не складывать
   родительские итоги с их дочерними строками. Показывать именно стоимость
   материалов/работ; M+L не называть полной себестоимостью с Overhead/Management.
4. Partner/Project, работа 3.17.4.8: подсказки с первой буквы, прямое уточнение
   владельца 1 декабря: кириллица/латиница, транслитерация, неверная раскладка,
   один ошибочный символ с третьего символа запроса. T, TV, TVD сохраняют
   Tverskaya/Тверская; второй ошибочный символ (TVDX) исключает вариант.
   Смысловые синонимы/переводы произвольных названий остаются pending, P2:
   согласованные примеры проверяют транслитерацию, не качество ML-семантики.
   Выбор существующей записи явный, company/parent scoped, без автообъединения.
   Исторически Focus очищал Project/Partner/Client. 12 декабря владелец заменил это поведение для Detection 10.1. Клик ставит курсор в выбранное место и сохраняет видимый текст. Пустой blur или Escape возвращает последнее значение, клик без изменений ничего не сохраняет. Правка pending P1, проверить также ручной ввод, выбор подсказки и ручное значение после позднего автоматического ответа. Для 10.3 владелец уточнил исключение. При фокусе пустым становится только техническое Unknown, пустой выход или Escape восстанавливает прежнее значение. У обычного имени сохраняются редактирование в точке клика и замена целиком.
   Локальная выдача без сервера/LLM/таймера на каждое нажатие; ручной ввод остаётся.
5. Сохранённый Approving Title Case включён в V5.1, работа 3.17.4.6.
   Приёмка блока: сверка деталей и сводок, change -> новая согласованная пара,
   неизменность старой пары, повторная загрузка, ошибка/повтор генерации одного
   формата; поиск существующих записей без дублей/утечки между компаниями и без
   ухудшения принятой реакции интерфейса. Сохранить полный exact-SHA release gate.

Принятый Excel-макет, редакция 5 (completed: layout/format only):
[ADA V3 Summary](/Users/qb/Documents/ChatGPT/Costerly/outputs/01a23121-4a48-73f3-a627-e9eb93ab9bf2/summary-layout-r5/ADA_V3_Summary.xlsx).
Редакция 4 заменена уточнением фиксированных высот и центрирования unit.
[verified] Прежнее group.objects.size > 2 задавало отдельную увеличенную высоту;
это правило удалено. Один общий контракт высот по четырём типам, запись через
points = cm * 72 / 2.54. Все 23 строки имеют customHeight=1 в exported XLSX;
проверены четыре значения и unit D4:D11. После открытия/повторного сохранения
LibreOffice все позиции сохраняют одинаковую высоту, максимальное отличие
из-за округления LibreOffice 0.025 pt (0.001 cm). Формулы/суммы/форматы сохранены,
render и export/reimport прошли. 1 декабря владелец прямо принял этот макет и
формат. Microsoft Excel не открывался. Production-генерация, реальные данные и связка версий реализованы в V5.1; реальная PDF/Summary пара проверена в V5.3. Это описание макета сохраняется как история, не повторная задача реализации.
[Приёмка макета](DONE_LOG.md#summary-принят-макет-и-формат-для-labor-v51).

Известное следствие принятого display-only округления: в примере taxes строки
отображаются 150+100+228+52=530 ₪, точная сумма 529.20 отображается как 529 ₪.
Это было раскрыто до приёмки макета, исходная точность сохраняется. Не заявлять
совпадение суммы округлённых строк с округлённым точным итогом. Иное правило
округления расчётных/экспортных сумм не утверждено; исходный расчёт молча не менять.
Default print-layout в контрольном PDF по-прежнему 2 горизонтальные страницы,
печать на одном A4 не заявлена и не настроена.

### Labor V5.1: границы и приёмка

**История V5.1, superseded by V5.4: technical delivery completed; Summary и текущий обычный цикл приняты владельцем. Расширенные owner-сценарии по отдельности unknown.**
Основа: принятый V4.11 checkpoint. Утверждённый состав первого блока:
- Summary из реального сохранённого расчёта в принятом макете, рядом со
  скачиванием Proposal. Одна версия/снимок для PDF и XLSX; новые данные требуют
  новой согласованной пары, предыдущие документы immutable.
- Partner/Project autocomplete с первой буквы, нормализацией названий/адресов,
  кириллицей/латиницей, транслитерацией, неверной раскладкой и одной опечаткой.
  Произвольные смысловые синонимы/переводы остаются отдельным pending-результатом.
- Сохранённая правка Approving Title Case, без изменения persisted имени/approval.
Порядок: интеграция Summary, затем подсказки, затем общий кандидат V5.1 с точечной
правкой Approving. Сохранить расчёты, ручные изменения, QTY/Save/Approve, принятую
навигацию/одну рабочую вкладку и отзывчивость. Проверить aggregation/дубли/единицы,
реальную пару документов, новые версии/неизменность старых и failure/retry без
дублирования версий, company/parent isolation подсказок. Полный exact-SHA gate и фактический Core/wrapper проверены. Отдельный живой
owner-прогон обычного Approve/переходов/native popup принят в V5.4. Summary принят отдельно, все языковые примеры поиска вручную не подтверждены.
Второй производственный блок и ADD DETAILS/SEARCH AGAIN в V5.1 не включены.

**Второй функциональный блок: pending owner acceptance V5.2/V5.3, P1/P2. Массив/покрытие и каталожное стекло/зеркала реализованы. Свежая приёмка массива отложена владельцем до подходящего файла. Approve/Back ускорены и приняты в V5.4; остальные предложенные ускорения этим не объявлены выполненными.**
1 декабря 2026 после checkpoint V5.1 владелец прямо разрешил переход ко второму
блоку, затем выбрал глубокое исследование массива/склейки как текущую задачу.
Прежняя очередь агента с Additional Assembly первым не является обязательной.
Владелец уточнил: продукт универсальный, исходный материал сухая покупная доска;
расчёт не привязывать к одному цеху. В исследование включены израильские цены
дуба и других пород, единицы покупки и граница доски против готового щита.
Действующий Part Coating принят как база. После обсуждения производства
владелец явно расширил scope: производство массива И его покрытие лаком/маслом
одним batch deploy, с учётом шпаклёвки и стадий подготовки. Затем запросил
сравнение с действующими рецептами MDF перед выбором дополнительных настроек.
Ранее исключённое покрытие открыто только как расширение для массива;
согласованные рецепты MDF/шпона/фанеры сохраняются.
Далее в согласованной области сохраняются Additional Assembly, готовые
зеркала/стекло и отдельное измеряемое ускорение переходов. Отдельная электрика позднее отменена владельцем, проводка входит в LED-работы.
1 декабря владелец прямо разрешил реализацию и деплой V5.2: массив, его покрытие, закупка в м³ и отложенная правка Summary. Прочие направления остаются pending.
Расчётный контракт: операция, исходные факты, единица, физическое количество,
подготовка партии, минуты на единицу, маршрут/исполнитель и источник нормы.
Существующие60min Additional Assembly, ручные overrides и действующий расчёт
ставки/налогов сохранять до утверждения конкретной замены.
Утверждённый релиз: Labor V5.2, работа 3.17.4.9 (следующий свободный номер после 3.17.4.8, GitHub и локальные записи сверены). В него включить разрешённую
правку ширины/шрифта Summary3.16.5. Это второй функциональный блок плана V5,
новая схема major.block.task не создаётся. Существующие ссылки работ сохранить;
новые рабочие номера назначать только по authoritative records при выборе
конкретной реализации. Ни один новый numbered block здесь не назначен.


**Уточнённый владельцем пакет реализован в Labor V5.3:** стекло/зеркала C/I как готовые обработанные детали и строгие алиасы массива. Assumption в остальных расчётах остаётся; нынешние группы и60min Additional Assembly сохранены. Свежая owner-приёмка открыта. Ускорение отдельно измерять; ADD DETAILS/SEARCH AGAIN deferred.

- Additional Assembly: сохранить60min на текущую LED-группу, один стеклянный короб и зеркало. В проверенном ADA LED5ч, короба8ч, зеркала3ч, всего16ч. Общие работы по проводке входят в LED; отдельные часы электрики не добавлять.
- Массив: изготовление/склейка и расширение Part Coating для лакового/масляного
  покрытия массива одним batch deploy. Сохранять границу двух стадий. Исследование,
  партийные примеры и плановый запас производства подготовлены. Анализ покрытия
  рекомендует общую базу со шпоном, отдельное уточнение дополнительной шпаклёвки;
  Core V5.2 внедрён, оба полных gate прошли. Живая owner-приёмка отложена до подходящего источника; строгие алиасы технически проверены и опубликованы в V5.3; живой источник для owner-приёмки по-прежнему требуется.
- Каталожные цены зеркал и стекла: владелец вернул в план ранее deferred задачу.
  Контракт и реализация V5.3 завершены; остаётся свежая owner-проверка C/I, совместимости, QTY и сохранения без двойного supplier work.
- Ускорение переходов: отдельный измеряемый подэтап. Сначала свежие замеры event/
  write/read/render/visible completion, затем правка подтверждённой причины;
  не возвращать постоянный auth heartbeat и не добавлять слепой polling.

**Отложено владельцем:** ADD DETAILS и SEARCH AGAIN, оба после первых двух
блоков и только по отдельному выбору. Их требования сохранены ниже.

**Точечная диагностика, P2:** Packing Ada B02/B07/closure-A05 и preview crop
сохраняются как pending, текущие дефекты не доказаны. Прежние ручные проверки V4
не становятся активной разработкой; общий accepted checkpoint не отменён.
Остальные deferred-задачи не реактивированы. Проверки, live delivery и приёмка
владельца остаются разными результатами.

## Приёмка MVP безопасности

### Один email в нескольких компаниях

**All Projects 7.7, active, P1, 3.17.4.45.** База All Projects V6 (7.6). Один контактный email может участвовать в нескольких компаниях, в том числе как владелец. Каждое приглашение регистрирует отдельный аккаунт с отдельным паролем. Существующая форма регистрации ведёт сразу к подтверждению по почте. Вход в дополнительный аккаунт требует кода компании из Company Profile или письма восстановления. Для основного аккаунта код необязателен. Восстановление по одному email отправляет отдельное письмо для каждой компании с её названием, кодом и ссылкой для её пароля. [verified] Выпуск на проде. Точный коммит прошёл обязательный UI release gate, обе миграции применены. Приёмка регистрации в рабочем аккаунте и доставка регистрационного письма и писем восстановления через настроенный Resend открыты. [База выпуска](RELEASE_HISTORY.md#all-projects-v6-откат-11-декабря-2026).

**Вход для пилотов в V8, active, P2, 3.17.4.45.** В Sign in остались email и пароль. Один email можно использовать в нескольких компаниях. Supabase Auth проверяет исходный аккаунт, затем дополнительные аккаунты на этом email. Для пилотов владелец использует разные пароли. Восстановление сохраняет отдельное письмо для каждой компании. [verified] Локальные проверки покрыли вход в обе компании с разными паролями и письма восстановления с названием компании. В публичной V8 Sign in показывает Email и Password. Приёмка входа в рабочие компании открыта. [Выпуск V8](RELEASE_HISTORY.md#all-projects-v8-опубликован-11-декабря-2026).

### Подтверждать почту в исходной вкладке

**V8, опубликована.** Письмо содержит шестизначный одноразовый код текущей регистрации. Код вводится в исходной вкладке при создании компании или вступлении по приглашению. [verified] Локальный браузерный сценарий с тестовой почтой прошёл регистрацию, обновление страницы, отказ для неверного кода, повторную отправку и переход в Company Profile в исходной вкладке. Сохраняется ограничение на одну рабочую вкладку. Рабочая приёмка выявила сбой, дальнейшая проверка относится к V8.1. [Выпуск V8](RELEASE_HISTORY.md#all-projects-v8-опубликован-11-декабря-2026).

**All Projects V8.1, active, P1.** [verified] 11 декабря в 16:31 первая попытка создала неподтверждённую запись Auth и остановилась до сохранения ожидающей регистрации и отправки письма. Повтор попал под минутное ограничение. Воспроизведено на коде из восьми цифр: опубликованная V8 отклоняет коды длиной 7–10 цифр перед записью контактного адреса. [unknown] Фактическая длина кода в той рабочей попытке. V8.1 принимает формат Supabase Auth и восстанавливает длину при обновлении страницы. Владелец утвердил компактную карточку с чёрными цифрами и приглушённой ссылкой «send a new code» справа от адреса. [verified] Chrome прошёл первый восьмизначный код через Supabase SDK с тестовым ответом, повторную отправку, обновление и переход в Company Profile в той же вкладке. В изолированной базе текущий SQL создаёт вторую компанию на тот же контакт только после подтверждения. Повтор завершения возвращает уже созданную компанию. [verified] Пользователь получил реальное письмо с восьмизначным кодом. Рабочая приёмка регистрации открыта.

[verified] Тестовая запись имени объекта публикует целый JSON атомарно. Первый выгруженный файл до этой правки мог читаться в момент записи. Два сбоя запуска браузерных сценариев не повторились на том же коде. Прогон `48811864191` для `9203b876` прошёл все группы, но защита `main` остановила публикацию. Для SHA зарегистрированы успешная и неуспешная проверки `UI release gate` из разных прогонов. V8.1 опубликована с нового проверенного коммита `5e8a8b29`. Публичные версии совпали. В рабочей попытке восьмизначный код принят и компания создана в 17:40:59. Переход после создания зациклился. [Выпуск V8.1](RELEASE_HISTORY.md#all-projects-v81-опубликован-11-декабря-2026).

**Переход после создания компании, completed, P1.** Исправление опубликовано в V8.2. [verified] Браузерный тест прошёл переход через штатную заглушку и сделал один вызов завершения. Владелец подтвердил рабочий проход. Телеметрия одной вкладки подтверждает готовность Company Profile и снятие заглушки после подтверждения. [Чекпоинт](ALL_PROJECTS_V8_2_PRODUCTION_CHECKPOINT_2026_12_11.md). [verified] С 17:40:59.441 до 17:41:42.056 один запуск вкладки сделал 40 повторных серверных запусков. На каждом читался прежний кеш доступа без компании, а повторной проверки членства не было. `app.py` завершает ожидающую регистрацию и вызывает `st.rerun()`, но `current_company_access()` сохраняет доступ без `company_id` для того же токена. Запись регистрации уже завершена, поэтому SQL при повторе возвращает уже созданную компанию. После ручного обновления в 17:41:42 браузер начал новую сессию и приложение перечитало членство. Изолированное воспроизведение на действующем коде подтвердило цикл. Контроль со сбросом кеша после успешного завершения прошёл с одним вызовом завершения, одним повторным запуском и актуальным членством. Критерий приёмки следующего пакета: подтверждение кода сразу переводит в Company Profile в исходной вкладке, с одной операцией завершения и без ручного обновления.

**Поле кода на первом экране подтверждения, completed, P1.** Исправление опубликовано в V8.2. Браузерный тест первого клика и полной вставки прошёл шлюз точного коммита. Владелец подтвердил рабочую регистрацию. [Чекпоинт](ALL_PROJECTS_V8_2_PRODUCTION_CHECKPOINT_2026_12_11.md). [verified] В локальном Chrome сразу после создания заявки Streamlit сохраняет класс загрузки на форме, а CSS ставит полю `pointer-events: none`. Первый клик и вставка завершились таймаутом. Удаление класса в браузерном контроле позволило сразу вставить восемь цифр с начальным нулём. После отправки пустого поля и ввода полного кода красная подсказка оставалась. Общий стиль фокуса рисует обводку всего поля, а синхронизация ячеек выделяет последнюю цифру. Приёмка пакета: на первом показе клик, клавиатура и вставка всего кода доступны сразу, полный вставленный код без обводки, подсказка о пустом или коротком поле исчезает после ввода, а неверный код и повторная отправка показывают актуальный результат.

**Письмо с кодом подтверждения, completed, P2.** Отображаемое имя отправителя `costerly.ai`, тема `your verification code`. Фирменный знак рядом с `Confirm your email`. Две короткие строки при обычной ширине: `hey there,` и `here is your verification code for … on costerly.ai`. Письмо заканчивается кодом на компактной подложке с меньшим отступом справа. [verified] Владелец принял третий тестовый макет. При `color-scheme: light only` Gmail на его iPhone по-прежнему показал тёмную тему, письмо осталось читаемым. Согласован выделяемый код без иконки копирования. V8.2 подключила утверждённый макет к отправке настоящих кодов. [verified] Скриншот владельца подтверждает доставку рабочего письма и выделение кода в Gmail. Тёмная тема на iPhone принята на пробном письме.

### Восстановить загрузку компаний в Admin

**pending, P1.** [verified] На рабочей базе список загружался через `platform_admin_company_dashboard_v3` за 9,18 с, а REST настроен на таймаут 8 с. Предыдущая функция вернула те же восемь строк за 1,14 с. Воспроизведён отказ `57014` при диагностическом лимите 5 с. [likely] Эти задержки объясняют ошибку `Admin data is temporarily unavailable` на скриншоте. Первоначальное исключение не попало в телеметрию. Приёмка пакета: список открывается в обычном Admin; показатели стоимости и права доступа сохраняются. Подготовлена `db/sql/2026_12_11_platform_admin_dashboard_timeout.sql`: снимает PostgreSQL `statement_timeout` только для RPC списка компаний. [verified] В изолированной PostgreSQL проверены повторное применение, права доступа и совпадение строк с показателями стоимости. Из 33 тестов Admin 32 прошли; тест тени Object Details падает и на исходных стилях. [verified] Миграция применена. Рабочий PostgREST вернул 8 строк за 9,38 секунды после обновления кеша схемы. Открытие списка в авторизованном Admin остаётся на приёмке.

### Три правки после All Projects V8.2

**active, P2.** Опубликовано в [Detection V10](#detection-v10-план-следующего-деплоя). Владелец согласовал три правки.

1. Текст заглушки `Confirming Email…`, заглавная E. Штатная анимация и завершение перехода по готовности экрана входят в приёмку.
2. Карточка письма располагается слева с небольшим отступом. Убедиться, что на мобильном ширина помещается. Подложка кода, тема, отправитель и читаемый макет приняты в V8.2.
3. На Sign in `forgot password?` со строчной f. Клик и состояние отправки письма восстановления работают с новой надписью.

Проверка фактического почтового клиента остаётся открытой. [Подробный конспект и точки входа](ALL_PROJECTS_V8_2_FULL_CHAT_HANDOFF_2026_12_11.md#три-правки-следующего-выпуска).

### Проверить отключение сотрудника

**deferred, P2.** Источник: владелец. Релиз Labor V3.12, работа 3.17.4.6.
Владелец отложил настройку тестовых пользователей/инкогнито.
Когда вернёмся к проверке: две открытые сессии сотрудника, удаление через
Profile/Users, автоматический выход, отсутствие доступа к компании после нового
входа; владелец и остальные сотрудники продолжают работать.
Реализация и автоматические проверки завершены; ручная приёмка остаётся отдельным
открытым результатом. [Протокол](LABOR_V3_12_SECURITY_2026_11_28.md).

### Проверить имя файла как обычный текст

**deferred, P2.** Источник: владелец. Релиз Labor V3.12, работа 3.17.4.6.
Ручную визуальную проверку владелец отложил. Выбрать корректный PDF/PNG с кавычками,
кириллицей/ивритом в имени и проверить буквальное отображение имени и превью.
Сериализация и автоматический script-canary пройдены.
[Протокол](LABOR_V3_12_SECURITY_2026_11_28.md).

## Upload -> Processing -> File Review

### File Review V4.2: приёмка компоновки

**pending, P2: отдельная ручная проверка, результат unknown.** Источник: владелец. Работа3.17.4.6.
Реализация и публикация технически завершены, дизайн утверждён.29ноября
владелец предварительно подтвердил обычный вид интерфейса и сообщил, что
видимых поломок не заметил. Это не полная приёмка всех protected-сценариев.
Оставшиеся точечные проверки на app.costerly.ai, реальная карточка: превью слева по центру двух строк,
равномерные поля и подписи, компактные QTY/Ignore и disabled ADD DETAILS,
Metadata с крупной стрелкой слева, плотный dashboard без background/(F ...s).
Проверить правку имени/количества, Ignore обратно и Continue к прежней оценке.
Автоматические1396/11 и anonymous delivery прошли; приёмка владельца ожидается.
[Технический результат и доказательства](LABOR_V4_2_FILE_REVIEW_2026_11_29.md).

Уточнение владельца: временный Project unknown тоже показывать Unknown без
изменения внутреннего sentinel. SEARCH AGAIN должен быть той же нативной
144x46 disabled-кнопкой, что ADD DETAILS: шрифт, цвет, opacity и not-allowed
cursor. Остальную принятую компоновку/28px closing gap сохранить.

### File Review: уточнения пользователя по конкретному предмету

**deferred, P2.** Источник: владелец,29 ноября2026; явно отложено 1 декабря
после двух блоков V5. Возврат по отдельному выбору владельца.
Дать возможность написать или надиктовать комментарий по выбранному предмету,
чтобы уточнить пропущенные сведения или неверно привязанные данные.
Это отдельное действие от поиска нераспознанного предмета через SEARCH AGAIN.
В опубликованномV4.2 размещена неактивная ADD DETAILS; функциональная
обработка текста/голоса остаётся будущей отдельной задачей.
До функциональной реализации согласовать обработку текста/голоса и применение
исправлений, сохраняя ручные правки и привязку к конкретному предмету.

### File Review V4.2: приёмка исправленного названия проекта после production-прогона

**pending, P2: отдельная production-проверка Adda, результат unknown.** Источник: владелец,29ноября2026,
работа3.17.4.6. [verified] Владелец сообщил Project name Формат A3 на Adda.
На просмотренных четырёх title blocks в исходномPDF видны Adda и разные виды,
Формат A3 расположен отдельно в нижнем footer. Controlled transcription
воспроизводит выбор Формат A3. По разрешению владельца получен реальныйOCR:
старый код выбирает Формат А3, исправленный локально извлекает Adda изHTML-ячейки.
Повторный replay с другими названиями и именем файла следует видимому тексту.
РеальныйOCR и локальная identity-проверка не закрывают production-приёмку.
Исключить реквизиты листа и выбирать повторяющийся предмет/title-block subject,
сохраняя приоритет явного проекта и ручных правок. Явный Project A3 разрешён.
[verified] Владелец отдельно принял итоговый LF1 Bus seat, seating; работающий
fallback по предметам не менять. Общее исправление опубликовано,1396/11 и
Core/wrapper parity прошли. На новой загрузке проверить Adda вместо реквизитов,
заглавный pending Unknown и одинаковый disabled Search/Add details.
Приёмка исправленного Adda остаётся открытой.


### Исторический Profile-ready timeout9b275069

**deferred, P2: вернуться при новом воспроизведении.** Причина старого9500ms
Navigation timeout unknown, logs/artifact15463127963 сохранены. Последующие
V4.10/V4.11 прошли тот же обязательный scenario без изменения deadline.
Это не текущий blocker и не утверждение, что причина исправлена; текущее main
ужеd1c82ec0. [История](LABOR_V4_11_FULL_CHAT_HANDOFF_2026_12_01.md).

## Проекты и коммерческие документы

### Объединение сохранённых расчётов одного проекта

**Labor V8, объединение расчётов, active P1.** В Wooden Heart у Furniture V2 и Furniture 2 V1 один проект, разные файлы и нет видимой общей версии. [verified] Локально при смене пустой истории или одного расчёта на два скрипт оставался смонтирован, галочки оставались заблокированы. В ветке `codex/labor-v8` при раскрытии пересчитывается доступность в этом проекте без запроса и перерисовки. Chrome подтвердил выбор в обоих сценариях и при полной загрузке, тест Objects V2 проверил повторный выбор после удаления объединения и запрет двух версий одного файла. Вкладка пользователя и приёмка в продакшене не проверены.

**3.17.4.44, active, P1, All Projects V1, утверждено 10 декабря 2026.** Выбор выпущенных версий внутри одного Project в All Projects создаёт общий черновик Project без запросов к моделям. Из выбранных снимков переносятся предметы, количества, производственные данные, развёртки и цены продажи за единицу. Материалы закупаются вместе по совместимой позиции, пересчитываются распределение и производные строки себестоимости. Доставка и монтаж рассчитываются один раз по общему продающему подытогу. Arch % начинается пустым. Client показывается как информационное поле и не участвует в проверке совместимости или расчёте. Объекты подтверждаются заново, Generate Proposal сохраняет отдельную неизменяемую версию того же Project. В истории видны её исходные версии.

[verified] В одном production Project найдены `furniture_corr.pdf` V1–V3 и `furniture_2_corr.pdf` V1, у них есть сохранённые расчёты, цены продажи, планы материалов и ссылки на Parts. У пары V3 и V1 пять общих закупочных позиций, включая два листовых материала. Оба исходных предмета используют `object-001`. Текущий restore работает с одной версией, а текущий выпуск и привязка оригинала предполагают один файл.

Уточнение владельца. Интерфейс выбора и удаления находится на существующем **All Projects**, Client остаётся информационной колонкой. На экране **Project** из визуальных изменений только подпись под унаследованной ценой. Кнопка называется **Combine Estimates**, каждое слово в кнопках с заглавной буквы. Счётчик выбора не показывается. На строке версии остаются прямое скачивание PDF и меню ⋯ с **Open Project**, **PDF**, **XLS** и **Delete Estimate**. **Open Project** открывает расчёт выбранной версии в Project. Деплой **All Projects V1**. Заголовок Project показывает название проекта; объединённая версия в истории подписана именами исходных файлов через «+». Можно отметить одну версию исходного файла. При выборе остальные версии этого файла серые и недоступны, после снятия галочки снова доступны. Сервер также отклоняет две версии одного исходного файла. Сервер проверяет компанию и один `project_id`, хранит исходные `version_id` и создаёт новые ID предметов с адресуемыми источниками. Перепланируется совместимая закупка из сохранённых потребностей и спецификаций. Ручные нормы сохраняются, конфликты ставок и упаковок явно показываются для выбора. Цены берутся из базовых строк сохранённой версии до Arch %, отображаются как унаследованные и остаются редактируемыми. Приёмка на сохранённой паре Furniture, с контролем повторного клика, смешения проектов, двух версий одного файла, несовместимых исторических данных, повторного открытия и неизменности исходных версий.

[verified] All Projects V1 на проде. Запись объединённой версии под тем же проектом и повторное открытие проверены с откатом. Открыта приёмка владельцем в авторизованном интерфейсе. [Публикация](RELEASE_HISTORY.md#all-projects-v1-опубликован-11-декабря-2026).

**All Projects V2, active, P1, 3.17.4.44.** Владелец подтвердил объединение на проде и указал на проблемы интерфейса V1. Использовать штатную большую кнопку, состояние Combining Estimates и существующую заглушку до готового Project. Свернуть объединённые версии в обычную группу файла с именами источников и стандартной таблицей. На уровнях партнёра, проекта, файла и версии открывать строку по всей ширине, а сворачивать по стрелке и заголовку, как в Object Detail. Сохранить независимые действия PDF, меню и выбора версий. Для удаления использовать окно Unsaved changes с текстом `This action cannot be undone`. После удаления скрывать проекты без видимых расчётов и группы без видимых проектов. 11 декабря 2026 владелец утвердил эскиз и разрешил публикацию после обязательных проверок.

[verified] Локальный браузерный сценарий Objects V2 подтвердил области открытия и закрытия у партнёра, проекта, файла и родительской версии, активацию с клавиатуры, прямой PDF и повтор Combine Estimates после отказа без второго черновика. Cancel и Escape сохраняют расчёт, подтверждение записывает скрытие одной версии. После последней версии исчезают пустой проект и группа Unknown, другие проекты остаются видимыми.

[verified] All Projects V2 на проде. Точные локальные и обязательные проверки прошли. Рабочий браузер получил одинаковую сборку Core и оболочки после перезагрузки. Владелец проверит авторизованный интерфейс сам. [Публикация](RELEASE_HISTORY.md#all-projects-v2-опубликован-11-декабря-2026).

**All Projects V3, active, P1, 3.17.4.44.** Приёмка V2 выявила два прерванных перехода с реальных расчётов Furniture. [verified] Сервер завершил детерминированное объединение в обоих случаях, но клиент через 15 секунд показывал Reload и переставал принимать готовый Project. Заглушка Combine Estimates должна завершаться по ответу сервера и сохранять выбор после отказа. Убрать с корня проекта дату расчёта, итог последней версии, ссылку PDF и заголовки. Оставить имя проекта и клиента при наличии, детали и документы оставить на версии. Все таблицы предметов используют одинаковые ширины колонок, независимо от длины описания. PDF скачивается как `Проект_V1_Предмет.pdf` из зафиксированных названий и номера сохранённой версии. Имена всех предметов соединяются через ` + ` без сокращения. В All Projects название группы объединения составляется из исходных файлов через ` + `.

[verified] V3 опубликована после обязательного шлюза. Успешный 20-секундный Combine и явный отказ проверены в браузерном тесте. Точные имена двух выпущенных исходных PDF проверены через Supabase. По подтверждению владельца удалены только два невыпущенных черновика от 01:08 и 01:09. Оба исходных расчёта и выпущенные версии сохранены. [Публикация](RELEASE_HISTORY.md#all-projects-v3-опубликован-11-декабря-2026).

[verified] 11 декабря 2026 владелец успешно объединил оба Furniture в рабочем аккаунте, подтвердил предметы, поставил Arch 10%, сохранил цены и выпустил объединённый расчёт. На скриншоте в 01:34 видна объединённая V1 с Kitchen + Shelf и Wardrobe на ₪29 052. Доставка ₪600 подтверждена владельцем. 3% от ₪19 802 дают ₪594,06, поэтому применяется минимум.

**All Projects V4, active, P2, 3.17.4.44.** Владелец утвердил правки интерфейса. Показывать `Название проекта (Клиент)`, если клиент указан. Имена файлов и названия предметов выделить тёмным полужирным текстом. Дату и время версии вывести серым в формате `11.12.26 01:34` и сдвинуть вправо перед суммой, оставив место для длинных имён файлов. Проверить обычные и объединённые версии на широком и узком экранах, с клиентом и без клиента.

[verified] V4 опубликована. Локальный браузерный сценарий подтвердил вёрстку на 1440 и 390 px. Обязательный шлюз GitHub прошёл, Core и оболочка показывают одну публичную сборку. Приёмка в рабочем аккаунте открыта. [Публикация](RELEASE_HISTORY.md#all-projects-v4-опубликован-11-декабря-2026).

#### All Projects V5, active, P1, 3.17.4.44

- **Клиент проекта.** Один необязательный клиент после названия проекта в скобках. Подставлять сохранённое имя при совпадении проекта и партнёра, оставлять его доступным для правки. Сравнивать варианты регистра и пробелов по ключу, сохранять исходное написание клиента в каталоге. Если связь отсутствует, использовать последнее имя из выпущенного КП того же проекта. Починить запись клиента при выпуске уже привязанного расчёта.
- **Версии.** Сравнивать цены по целым шекелям. При равных ценах обновлять видимую версию с тем же номером. При изменении создавать следующий целый номер. Группировать по содержимому файла, в том числе после переименования, и показывать версии на одном уровне. Сохранять ранее выданные PDF и XLS по их ссылкам. При удалении видимой версии скрывать её номер целиком, сохраняя выданные документы.
- **Объединение.** Оставлять галочку на каждой строке, в том числе у объединённых расчётов. Все галочки отключены для A, B и уже выпущенного A+B. Новый C разрешает сочетания без повторов исходных файлов внутри проекта. Проверять совместимость по сохранённым ID исходных файлов и при записи черновика.
- **Интерфейс.** Галочка, номер и имя файла на одной строке при достаточной ширине, переносить длинное имя. Стрелки на оси текста, отступы от партнёра к проекту, файлу и версиям. Рамки таблиц предметов разделяют расчёты. Использовать существующий спиннер внутри Save Prices и Save Project до ответа, включая ошибку и повторную попытку.

[verified] All Projects V5 опубликована. Владелец показал в рабочем аккаунте клиента, плоские версии и три видимые неактивные галочки A, B и A+B. [Публикация](RELEASE_HISTORY.md#all-projects-v5-опубликован-11-декабря-2026).

**История смет в All Projects 7.7, active, P1, 3.17.4.44.** Повторный прогон того же файла получает отдельную версию после Save Project. При изменении цены или параметров расчёта выдаётся новый номер. Правка названия при прежнем расчёте может оставить номер. Открытие выпущенной сметы возвращает сохранённые суммы и условия. Действия чтения не обновляют смету или черновик. Удалённые записи остаются скрытыми. В Wooden Heart сохранены исходные итоги ₪18 657,35, ₪8 937,08 и ₪29 052,47 за объединение. В истории найдены отдельные снимки с одинаковым итогом под одним номером. Для черновика старого восстановления подтверждена попытка пересчёта при открытии.

**All Projects V6, active, P2, 3.17.4.44.** Утверждён один эскиз с закрытой и открытой группами. Счётчик рядом с партнёром, правый и нижний отступы карточки равны. Последняя выпущенная версия показывает дату, полную сумму, PDF и меню ⋯ прямо в заголовке группы. При открытии сохраняются версии и галочки. Левый край таблицы совпадает с галочкой. Компактная однострочная шапка Object, Quantity, Unit price excl. VAT, Total excl. VAT. В строках названия предметов и цены, без описаний материалов. Под таблицей Delivery, Installation, Arch с процентом и суммой из сохранённого расчёта, VAT и Total incl. VAT. Arch 0% отображается и при отсутствии комиссии. Разные сохранённые имена клиентов через « / », различие в одну буквенную правку сводится к одному имени в подписи проекта. Company Office и Company Off остаются раздельными.

[verified] All Projects V6 восстановлена по запросу владельца. Проверки UI и обязательный шлюз прошли. Приёмка в рабочем аккаунте открыта. [Откат](RELEASE_HISTORY.md#all-projects-v6-откат-11-декабря-2026).

**All Projects V7, история, 3.17.4.44.** В V7 были опубликованы общие колонки даты, суммы, PDF и меню. В проекте раскрывается один файл. Выбор сохраняется при переключении, свёрнутый файл показывает галочку, рядом с Combine Estimates виден счётчик. Неактивный чекбокс бледнее и остаётся на месте. [verified] Проверены десктоп и узкий экран, A/B/A+B и независимый C, отказ объединения и повтор. [Публикация](RELEASE_HISTORY.md#all-projects-v7-опубликован-11-декабря-2026).

**pending, P2.** Проверить объединение старых версий с ручной закупкой по одному общему ключу. Исторические переопределения на весь расчёт могут использовать одинаковый `selection_key`, а таблица допускает один такой ключ на черновик. Тестовая пара Furniture не использует этот формат.

### Удаление расчёта из All Projects

**All Projects 7.7, active, P2, 3.17.4.44.** Владелец подтвердил возврат общей шапки All Projects и Company Profile, выравнивания текстовых полей влево и числовых по центру. В формах авторизации Tab и Shift+Tab пропускают глазик, клик переключает видимость пароля без обводки. В том же выпуске возвращаются фиксированные колонки даты, суммы, PDF и меню, один раскрытый файл на проект, сохранение выбора, отметки в закрытых строках, счётчик Combine Estimates и бледные неактивные галочки. Владелец подтвердил публикацию после обязательной проверки. [verified] Выпуск прошёл браузерные проверки и обязательный UI release gate. Core и оболочка показывают 7.7. Приёмка в рабочем аккаунте открыта. [Публикация](RELEASE_HISTORY.md#all-projects-77-опубликован-11-декабря-2026).

**active, P1, 3.17.4.44.** **Delete Estimate** опубликовано с подтверждением. Удаление скрывает выбранную версию из истории. Выпущенное КП и ссылки исходных данных сохраняются. В транзакции проверено, что удаление объединённой версии сохраняет обе исходные версии. Приёмка действия в авторизованном интерфейсе открыта.

### Labor V4.9: компактный PDF коммерческого предложения

**pending, P2: отдельная подробная ручная PDF-проверка не описана.** Текущий
V4.11 принят владельцем для полного checkpoint. Генератор и58 checks прошли,
отсутствие подробного отдельного receipt не является новым подтверждённым багом. Источник: владелец,30ноября2026,
продолжение работы3.17.4.6. Финальный sketch-v4 принят для интеграции.
Обычные2-3 предмета, итоги и полный EN/HE блок должны помещаться на одном A4;
при необходимом продолжении итоги/условия не разрывать. Сохранить реальные цены,
НДС, сроки/аванс, прежние шрифты/цифры,18pt terms pitch, previews и immutable PDFs.
Один opaque #FFFFFF full-page rectangle первым. Основной текст чёрный, Project
и итог bold Plex Mono600/#7E47C4, тонкие нейтрально-серые разделители, без верхней
линии после шапки. Нет DESCRIPTION и Prices in ILS, excluding VAT. Компактные
шапка/строки, Commercial Proposal: <project> одной строкой при наличии места,
версия/дата ниже. Длинные названия переносятся, не обрезаются. Цветной intact
Costerly footer, денежные U+202F/0.3em соответствуют Project/Object.
Logo автоматически из каталога компании/Profile logo_url, нормализованный и
frozen при выдаче, слева с сохранением aspect в высоте фактических контактов.
Пустая рамка принадлежит только эскизу, не runtime. Старые выданные PDF не менять.

[verified] Renderer интегрирован,58 PDF checks и полный local1522/11 gate прошли.
Runtime-candidate Adda2/3 controls дают1 A4, MuPDF/Poppler inspected. Remote1522/11 gate и actual runtime delivery прошли; fresh company proposal
generation владельцем ещё не принята. По решению «Ладно, оставляй» не
продолжаем эксперименты с воспринимаемой beige подложкой; её причина unknown.
Native fill/pixels white подтверждены, это не диагноз поведения просмотрщика.
История эскизов/исследования: [протокол](LABOR_V4_9_SINGLE_TAB_2026_11_30.md).
Контрольные файлы: output/pdf/adda-v49-format-review/. Старые issued PDFs сохранены.

### Подсказывать существующие Partner и Project при вводе

**completed implementation3.17.4.8; owner acceptance обычного цикла/native popup2декабря в V5.4.** Существующие scoped варианты, company/parent isolation, focus-clear/отмена и первая буква/транслитерация/одна ошибка проверены технически. Владелец подтвердил отсутствие лишних/повторяющихся значений в Project/Partner/Client. Полная ручная проверка всех языковых примеров неизвестна, смысловые переводы остаются отдельным pending ниже. Скриншотный чёрный Chrome popup не доказывал межкомпанейную утечку; native autocomplete подавлен, app matching и company sharing сохранены. Старая собственная SOLIDWORKS-watermark запись не удалялась. Подробный исходный диагноз в протоколах V5.3/V5.4, завершённый результат в Done Log.

### Смысловые переводы и алиасы названий Partner/Project

**pending, P2.** Запрос владельца, продолжение поиска после проверенных примеров
T/TV/TVD, кириллицы/латиницы и неверной раскладки. Произвольный перевод по смыслу
ещё не реализован и не проверен. Подготовить несколько контрольных пар запрос ->
существующая запись из каталога и выбрать узкий механизм/порог. Варианты механизма
остаются предложениями; LLM на каждое нажатие, автообъединение сущностей или
расширение company/parent scope не утверждены. Новый номер работы не назначен.

### Summary/XLS: расширить Material и закрепить шрифт

**pending owner acceptance, P1, работа3.16.5: ширины/Arial10 реализованы и технически проверены в Core Labor V5.2; новая ручная приёмка формата открыта. Это не новая очередь реализации Summary.**
Источник: прямой запрос владельца 1 декабря 2026 после «summary окей».
Не изменять выданные frozen версии checkpoint. Для новых Summary утверждена правка:
- B, MATERIAL: ширина 9; C, used in object: ширина 5.
- D:G, unit/QTY/unit cost/total материалов: ширина 2.3.
- Во всех строках позиций одна гарнитура и фиксированные10 pt. Убрать
  автоуменьшение шрифта (shrinkToFit), чтобы размер не зависел от длины названия.
- Сохранить четыре принятых фиксированных высоты строк, выравнивания, точность
  расчётов, whole-shekel display, версию/дату и связь immutable PDF/XLSX.

Размеры ширины трактуются в cm по принятому LibreOffice-макету; сохраняются
буквальные9/5/2.3 из запроса. Не подменять9 cm значением9 символов Excel.
H, supplier, и I, material id, отдельно менять не просили. У Labor общая
сетка колонок; не сжимать supplier только потому, что в H также расположен его total.
Проверка будущей правки: длинные реальные имена материалов читаются при одном
размере10 pt, unit/количества/суммы не обрезаны, высоты фиксированы. Новую
версию приложения этим уточнением не назначать. Это продолжение той же задачи,
не новая нумерация. [Приёмка Summary](DONE_LOG.md#summary-v51-принят-правка-ширины-и-шрифта-только-на-следующий-деплой).

### Уточнить отдельный XLS коммерческого предложения

**deferred, P3.** Источник: старый запрос владельца, актуальный объём неизвестен.
Уточнить, нужен ли отдельный коммерческий XLS помимо закупочного Project Summary.
Это разные результаты; нельзя закрыть один реализацией другого.

### Привязать безымянный файл к существующему проекту вручную

**deferred, P2.** Источник: владелец. Оставшийся результат работы 3.16.6.
Предусмотреть необязательную ручную привязку. Отсутствие имени/Partner уже
поддерживается. ВV4.8 владелец отдельно разрешил display-группу Unknown в истории;
это не создание Partner или source-file metadata и не ручная привязка.

## Расчёт и производство

### Labor V8. Предварительная смета по иллюстрациям и подписям

**Labor 8.1, active P1, проверка на свежем расчёте.** Владелец принял объём и разрешил публикацию. [verified] На сохранённых ответах Gruzenberg от 15 декабря, после точного воспроизведения 108 строк V8, вариант 8.1 дал 119 строк без пропусков размеров. Шкаф в одном блоке, 8 ящиков, 2 вертикальные перегородки, 8 горизонтальных участков, 3 штанги, цоколь 80 мм внутри габарита. Ниша с дверцей, 2 петлями, 2 опорами и 2 внутренними полками. Комод 1185 × 600 × 600 с 6 ящиками, перегородкой, штангой и единственным комплектом подвеса. Проверить распознавание новых документов, тип опоры, реальные размеры и назначение полок. Не все виды и связи подтверждены, остаётся статус проверки. Без изменений Detection 11.17 и без новых платных вызовов.

**Приёмка владельцем, active P1.** [verified] Labor V8 опубликован 15 декабря, [проверка выпуска](RELEASE_HISTORY.md). [verified] Повторный локальный расчёт на сохранённых ответах, без повторного распознавания, с подтверждённым владельцем подвесом комода. Шкаф в одном Block 2600 × 2700 × 600, 12 дверей высотой 2100 и 520, 36 петель, 8 ящиков, 2 подписанные штанги. Остались неполные размеры внутренних ящиков и полок, третья штанга по рисунку требует свежего Front. Ниша 400 × 700 × 150 по трём числам и двум независимо подписанным осям. Дверца, 2 петли, 2 полки по ориентиру 200 мм и 2 боковые опоры как допущения, без автоматической задней стенки. Комод 1185 × 600 × 600, глубина по норме, 6 фасадов 569 × (120, 180, 254), 1 штанга, 1 комплект. В распознавании ещё надо проверить сам признак подвеса. Все три сметы предварительные. Прежние наблюдения ниже относятся к этапам до сборки кандидата. Проверка владельцем галочек и расчёта в продакшене открыта. [verified] Свежий Gruzenberg 15 декабря 02:28, run_ac2eb2c847c34ee694cd4b2565ce4b80, 108 строк. Оценка составов частичная. [Сверка Elements](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/labor-v8/Gruzenberg-Elements-V8-20261215.html). Проверку материалов владелец отложил до разбора элементов.

**Глубина корпусной мебели, active P1.** По решению владельца при отсутствии подтверждённой глубины корпуса принимать 600 мм как допущение. [verified] В локальной Labor V8 общая норма изменена с 450 на 600 мм. На комоде получены 6 комплектов направляющих 500 мм. Правило применяется к существующим блокам, не создаёт блоки для ниши. Сохранять привязанные размеры и сохранённые сметы. Приёмка открыта.

**Корпусные изделия по растровым видам, active P1.** Согласована локальная ветка подготовки контуров Calculation перед Front вне Detection 11.17. Ветка `codex/labor-v8` от `69426723`. При отсутствии векторных контуров и линий на виде с преобладающим растровым изображением выделяем группы смежных замкнутых ячеек в исходной системе координат. Не меняем логику построения геометрии. [verified] Один локальный расчёт Gruzenberg с исходным File Review, 11 ответов, по токенам 0,652053 USD из 2 USD. На шести видах 34 кандидата вместо нуля. Front нашёл 12 дверей и 8 внутренних ящиков, проверка открывания исключила все двери. Комод дал 6 ящиков, но габарит 1200 × 760 вместо 1185 × 600. Ниша без контуров ожидаема, описание включает 150 мм, в деталях лишь полка 700 × 250 мм. Смета неполная. [Отчёт по видам и деталям](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/labor-v8/Gruzenberg-V8.html).

[verified] В исходном прогоне `run_be1e81dfb4424a8ca13fa0a59e8776d0` все три изделия без блоков, пять строк Parts, сумма себестоимости изделий без НДС 952,06 ₪ непригодна для предложения. Воспроизведены все строки и 8 из 10 запросов. Шкаф 2600 × 2700 × 600 мм, ниша 400 × 700 × 150 мм с дверкой и полками. Комод 1185 × 600 мм по фасаду, шесть ящиков и штанга. На фасаде 600 мм обозначают высоту.

**Открывание дверей, active P1.** По уточнению владельца обычные петли по умолчанию для распознанных дверей без указаний на другую механику. В V8 при неопределённом свидетельстве открывания сохраняем распознанную дверь и отмечаем допущение. Сохраняем явные указания, конфликт, общий символ и нераспознанную панель. [verified] В офлайн-проверке вернулись один корпус и 12 дверей. Совпали 9 из 11 запросов, для двух изменившихся запросов компонентов использованы прежние ответы. Без высот в деталях петли в закупку не вошли. Полный свежий результат после уточнения не проверен.

**Высокий отдельно стоящий шкаф как один Block, active P1, правило владельца.** Отдельная ветка Wardrobe в Block перед общей группировкой для одного непрерывного растрового фасада высоких дверей. Внутренний вид привязывается по подтверждённой топологии и совпадающим размерам. Не объединять отдельные группы дверей или кухню по одному лишь общему объекту. [verified] В Gruzenberg исходные plan_view и Other оставляли 8 ящиков без владельца. Подмена на Front elevation до исправления давала три корпуса. В локальной V8 один B01 с 12 дверями и 8 ящиками (3 сверху и 5 снизу), 8 пар направляющих. Комод шириной по рисунку 1185 мм остаётся в обычной ветке, один блок, 6 ящиков. Порог по ширине не вводили. Финальная локальная проверка Python 2950 пройдено. Все 11 браузерных наборов прошли в два этапа до последних правок Block и материалов, путь VIRTUAL_ENV уточнён после ошибки запуска version_refresh. Автоматическая приёмка на свежих ответах и продакшен открыты. Labor V8.1, active P1, владелец разрешил выпуск для проверки. По решению владельца при отсутствии размеров ящиков считать от проёма. Расширить существующий расчёт коробов на внутренние ящики и несколько рядов. Согласованное правило владельца для 8.1. В одном корпусе между соседними колонками ящиков учитывать одну общую вертикальную перегородку под направляющие независимо от числа рядов. Парные распашные двери могут закрывать общий проём без перегородки. Контроль шкафа, 3 секции, 2 перегородки, 8 коробов, полки по секциям. Комод, 2 колонки и одна общая перегородка.

**Общий монтажный комплект, active P1, решение владельца.** Одна позиция Wall mounting kit в Company Catalog и Israel Reference по 80 ₪ без НДС. Один комплект на каждый навесной блок (включая верхние кухонные шкафы и подвесные комоды) и на каждую навесную полку. Внутренние полки не требуют такого подвеса. В V8 сохранены идентификаторы и ключ модели прежней позиции для полок. Подтверждение подвеса запрашивается в существующей карте видов с привязкой к области. [verified] Локально проверены оба каталога и допущение при отсутствии предложения, смешанная кухня и повторные виды. С подсказкой владельца комод получил 1 комплект, второй пришёл ошибочно от полки ниши, классифицированной как настенная. В старых ответах нет нового признака подвеса. В финальном повторе совпало 8 из 11 запросов. Новый ответ модели на изменённую схему не проверен. Записи продакшена не изменены. [Резюме и сверка](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/labor-v8/Gruzenberg-V8.html). [verified] Свежий прогон не подтвердил подвес комода, единственный комплект попал на наружную полку ниши. Проверить назначение по владельцу, общий итог скрывает ошибку. V8.1, предложение. Проверить на общем виде видимый просвет до пола, отсутствие ножек, цоколя, нижнего блока и иной опоры. Связать с тем же корпусом на размерном виде. При неполном виде оставить тип монтажа открытым. Контроль, один комплект на комод, ноль на внутренние полки ниши.

**Размеры растровых видов и цоколь, active P1.** В Detection есть 2100 мм на двух видах и 520 мм на внутреннем, в Block Geometry список размеров фасада пуст. Проверить передачу в Calculation, включая размеры комода и нишу. Контроль для дверей шкафа по норме 6 × 4 + 6 × 2 = 36 петель. Владелец предложил высоту цоколя выводить из остатка либо брать стандартные 100 мм. В этом примере из 2700 мм остаётся 80 мм, видны верхняя и нижняя полосы. Предложение учитывать остаток только при однозначной привязке, не превышать габарит. Прежнюю норму 100 мм для найденного цоколя без размера не меняли. [verified] При ручной передаче размеров в отдельном опыте получено 36 петель и рассчитаны все 34 строки комода без пропуска размеров. Автоматически остаются 3600 × 760 × 600 и 1200 × 760 × 600. Ниша требует восстановления дверцы и внутренних полок, штанги и полки шкафа и штанга комода отсутствуют. [verified] В свежем прогоне все 8 внутренних ящиков без полных размеров (32 строки), две вертикальные перегородки отсутствуют. Комод имеет 6 верных фасадов, но 1135 × 555 вместо 1185 × 600. Обе попытки передали верные ширину и высоту, проверка отклонила строку с уже заданными осями. Предложение проверять физическую совместимость фасадов и габарита. V8.1, владелец подтвердил цоколь шкафа. Для напольного корпуса без явных альтернатив это допущение. Признак ножек, другого основания или подвеса исключает автоматический цоколь. Не превышать общий габарит. Предложение, разрешать уточнение масштабированных осей подписью того же корпуса отдельно по каждой оси и проверять сумму фасадов.

**Передача размеров в Calculation, active P1.** Владелец разрешил публикацию Labor V8 для личной проверки 15 декабря после контрольного прогона. Detection 11.17 сохранить. [verified] В отдельном опыте в памяти без ручного ввода чисел получены 7 отрезков на комоде, штатная проверка масштаба отклонила 009. Корпус 1185 × 600, глубина по допущению 600. Масштабирование внутреннего поля занижало размеры. В отдельной проверке привязка подписей внутри каждого фасада к двум независимым размерным линиям дала две колонки 569 × (120, 180, 254), 34 строки с размерами. Разбор подписанных осей Ш/В/Г отдельно дал 2600 × 2700 × 600 для шкафа. Перенесено в кандидат V8 в Calculation. Перед переносом проверить повороты, неоднозначные оси, другой документ, неизменность векторных чертежей и исходных ссылок. [Разметка и результаты](file:///Users/qb/Documents/ChatGPT/Costerly/outputs/labor-v8/Gruzenberg-geometry.html). [verified] Проверка словаря 3.17.4.24 и реестра показала, что dimension.width, dimension.height, dimension.depth уже существуют на иврите и английском. Реестр отдельно читает полные русские названия. Обе системы пропускают Ш260хВ270хГ60 см и W260 × H270 × D60 cm. Предложение для V8 по запросу владельца, общие идентификаторы осей в существующем словаре, варианты по языкам, разбор сокращений только в размерных записях, общая единица и отдельная привязка каждого числа к оси, источнику и изделию. Для неподписанных троек не навязывать единый порядок осей. Не менять поведение Detection 11.17.

**Ниши с дверцей, active P1, предварительная оценка.** Считать явно указанные дверь и полки. Для предварительной оценки обсуждается опора петель, рамка или монтажные планки. Из двери не следует наличие задней стенки или полного корпуса. Не утверждены количество полок, конструкция и автоматическое назначение крепежа. Сейчас высота 700 стала длиной полки, 250 взято из нормы полки, попытка назначить 150 мм толщиной отклонена. Не переносить размеры проёма на внутренние детали без привязки. Владелец предлагает для неуказанного числа полок при явном множественном числе ориентир не более 200 мм, ожидает две полки в нише высотой 700 мм. Требуется согласовать, считать ли крайние просветы. При толщине 17 мм и чистой высоте 700 мм две полки дают три равных просвета по 222 мм. Для строгого максимума 200 мм по всем просветам нужны три полки. Вариант для предварительной оценки, 200 мм как целевой просвет с ближайшим целым числом полок, минимум две при явном множественном числе, если позволяет высота. Применять только при отсутствии количества и раскладки. Число хранить как допущение. Решение не реализовано. [verified] В свежем прогоне роли обоих размеров стали carcass_side. Сборку также блокирует зеркало из окружения. Вместо дверцы с полками попала одна настенная полка 400 × 250 с комплектом. Два ориентира для количества полок расходятся, две при приблизительном шаге либо три при строгом просвете до 200 мм. V8.1, предложение. Сначала отделить предмет из подписи от окружения. Привязать явные оси по размерным линиям и подтверждённому тексту, без зависимости от роли боковины. Дверцу и внутренние полки сохранять и при неполной геометрии.

**Штанги и полки, active P1.** Владелец подтвердил необходимость учесть штанги. Проверить отдельный путь от текста и вида к детали, количеству и закупке без дублей. В IL есть Wardrobe rail, но текст о штанге остался без роли. На рисунке ориентир 3 штанги в шкафу, 1 у комода. Две поверхности полок шкафа в одной записи отклонены ограничением одной поверхности. Проверить раздельную привязку полок, не менять лимит вслепую. В словаре part.rail обозначает конструктивную стяжку, hardware.cabinet_hanger обозначает подвес шкафа. Для штанги одежды предлагается отдельное понятие и роль. Свежий прогон 15 декабря [verified] показал 3 правильные штанги внутри и ошибочные 6 по кружкам фасада. При выборе максимума в Elements попали 6. Две полки по 1200 × 250 взяты по норме, шире секций. Проверить согласование видов, перегородок и полок внутри одного Block. V8.1, предложение. Предпочесть внутренний вид и подтверждённые горизонтальные штанги, исключить подсчёт точек с наружного фасада как штанг. Владелец допускает пропуск неопределённых ручек. Владелец уточнил 30 ₪ за ручку. Это действующее допущение hardware_handle при отсутствии подходящего предложения, каталоги не менялись.

**Сборка крупного шкафа на объекте, deferred P1, обсуждение.** Владелец уточнил текущий объём, один Block. Владелец описал типовой вариант для крупного wardrobe, панели едут раздельно, шкаф собирают на месте. Кухонные модули часто едут собранными. [verified] В локальной проверке даже при заданном габарите 2600 × 2700 × 600 мм программа относит сборку корпуса к цеху и видит одну упаковку XL на 25 человеко-минут. Предложение отделить состав изделия от способа перевозки, учитывать готовые узлы и пачки деталей отдельно, не дублировать сборку между цехом и монтажом. Отсутствуют согласованные критерии выбора и нормы времени. Изменение формул не согласовано.

**Кухонная полка со стр. 2, cancelled P1.** Владелец исключил эту задачу из Labor V8. Предложение восстанавливать полку по подписи к рендеру снято. Кухня со стр. 3 остаётся на ручном Ignore. Полки внутри шкафа и ниши входят в расчёт.

### Labor 7.4 / 7.4.1: Object, настройки Profile и согласованность Project

**pending live/owner acceptance P1, Labor7.2.2 опубликована9декабря,3.17.4.11/12/.38:** владелец сообщил, что Unit Price не сохраняется при сохранении объёмов. [verified] actual runcc69266 дал3TypeError наobject_detail.save.pricing; offline actual saved snapshot воспроизводит сравнение strlabor_hours сint вreprice_overhead_materials. Исправлено чтение сохранённых часов без пересчёта неизменённых Labor/Coating/месячных аллокаций; реальный offline save→receipt→reopen наactual snapshot прошёл, значения и суммы совпадают. Fulllocal2296Python/6subtests/11browser иcleanremote gate прошли; protectedpublisher/Railway/publicCore+wrapper+version/reload/tabhandoff подтвердили7.2.2/88858bf2. Liveownerпроверка редактирования цен остаётсяpending. Проверить durable price→тотжеoffer→итоги→receipt→reopen, целые цены/ноль, сохранность геометрии/объёмов/catalog/issuedhistory и инпутов. Подписи этапов заменены на Save Prices / Save Project по скриншоту владельца; layout не менялся. [Протокол7.2.2](LABOR_V7_2_2_RELEASE_2026_12_09.md).

**pending owner/live acceptance P1, Labor7.4 опубликована8декабря2026 с прямого разрешения владельца.** Ветка `codex/labor-v7-4`, база записей `9d4f5f86`, точка отката Detection Labor7.1.7/runtime `26d2cb34924ad0dacc3beb19968ab4c1c29d9e0f`. GitHub TODO и проектные записи сверены, последний distinct number3.17.4.32. В том же блоке назначены3.17.4.33 Purchase Quantity,3.17.4.34 ставка труда,3.17.4.35 минимумыProfile,3.17.4.36 подсказкаMarkup,3.17.4.37 описание предмета,3.17.4.38 Unit Price в пределах расчёта. Существующие3.17.4.6(UI),3.17.4.32(маршрут),3.17.4.11/12(редактор/сохранение) сохранены. Использовать существующие инпуты/строки/кнопки/отступы, корректировать только указанные места. Новый UI допустим только после отдельного подтверждения. Никаких новых ставок покрытия, изменения Detection или платных прогонов. Публикация проверенного runtime75e8313d прямо разрешена и завершена; отдельная приёмка UI/Save владельцем pending.

**Labor7.4.1, partially accepted, P1, ручная проверка владельца8декабря17:56–18:04.** Технический выпуск `d06298fd`/`labor-v7.4.1-b20261208150858-save-route` прошёл gate и live version check, но пользовательская приёмка Save/Approve не пройдена. Последующее прямое разрешение владельца8декабря: эскиз принят, реализовать и опубликовать следующий выпуск **Labor7.1.10**. Название финального runtime-коммита и Railway deployment: `Labor 7.1.10: Object Save, Subcontractor and Pricing UI`. Старые7.4/7.4.1 сохраняют неизменные commit/build IDs, владелец сопоставил эти две итерации с7.1.8/7.1.9. Номера работ3.17.4.* сохраняются; нового major/block нет. Статус **pending owner/live acceptance P1**: runtime `34317d4b` опубликован после [clean exact-SHA gate2249Python/11browser/4shards](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/48121472255/job/147678334142), Railway success; Core/wrapper/version/reload/tab handoff проверены17:55UTC. Название source commit корректное. Прямой просмотр заголовка Railway требует login. Полная цена supplier и свежая ручная Save/Approve acceptance не закрыты.

**Приёмка владельцем после7.1.10,8декабря2026:** Save/Approve «вроде заработали», инпуты/отступы/arch/кнопки и статусы в целом приняты на просмотренных местах. Это не полная семантическая приёмка Subcontractor: владелец ещё не уверен в расчёте. **pending P2,3.17.4.6/.41, следующий деплой:** в File Review внутри Detected Objects текст имени предмета ещё центрирован, вернуть левое выравнивание с существующим отступом. Это уточнение к File Review, не новое глобальное правило и не повод трогать числовые поля.

**pending owner review P1,3.17.4.23/.25–.28, диагностика Estimation завершена в узком подтверждённом критерии:** проверены14последних реальных циклов6–8декабря и immutable Parts SHA256. Последние два Furniture1 потеряли размерные worktop surfaces и глубину полки. [verified] Saved-response replay воспроизвёл55Parts/блоки/audit. Корректирующая1110mmнадпись отвергается как изменение предварительных1100/1460mmпо масштабу; весь correction пакет теряется, включая46/36/20cm. Контрольный опыт только в памяти с приоритетом source_note над scaled_projection восстановил обе столешницы и полку, остальные Parts неизменны. Остались3ownership/identity issues, source_inventory_verified=false. Ранний агрегат3010×460 содержит две правильные surfaces, его первоначальная трактовка как одной заготовки отозвана. Новые цены после ручных правок не являются эталоном. **pending P1, следующий ремонт:** порядок доверия к размерам с сохранением ownership/direct-dimension guards, сквозной контроль материалов/Solid Wood/Coating и защищённых примеров. Платные прогоны/production edits/deploy не выполнялись. [Полный разбор и14циклов](ESTIMATION_LATEST_CYCLE_AUDIT_2026_12_08.md).

**pending owner review P1, та же3.17.4.23/.25–.28, гипотеза изменения handoff проверена:**6входов одного PDF,6.3/current adapter12/12accepted. Контракт прежний,20OCR blocks→14+81literal, frame3309×2339 сохранён. Хороший/плохой соседние прогоны7декабря используют старый формат и одинаковый OCR; replay обоих совпал с сохранёнными Parts/audit. [verified] Обычный geometry reader теряет1110mm, уже дошедшие в typed inventory. Простое включение fragmented-mode вернуло anchor, но ухудшило глубины корпусов (issues5→17), такой fix отвергнут. [verified] Commit6.7 `3d79463d` добавил equality guard, не различающий scaled/printed размеры; на старом сбое43→40mm, на новом1100→1110mm. Исключение только equality guard в памяти восстановило3поверхности на новом пакете, остальные physical guards сохранены. **pending P1:** узкий порядок доверия printed/scaled, затем отдельно согласование typed/coordinate anchors и защиты глубин, без отката принятого Detection. Коллизии локальных source_id найдены, их причинный вклад в ухудшение unknown. Платные вызовы/production edits/deploy0. [Сравнение и опыты](ESTIMATION_LATEST_CYCLE_AUDIT_2026_12_08.md#проверка-гипотезы-владельца-detection63--текущий-estimation).

### Labor 7.2: общий реестр фактов одного цикла

**pending owner acceptance P1,3.17.4.43, Labor7.2.2 опубликована и технически проверена; fresh9декабря подтвердил semantic46/36/20cm, полный source/financial benchmark не пройден из-за отдельных role/geometry/material-demand ошибок ниже.** GitHub main34317d4b иTODO blob634c2c20 сверены при назначении; последний distinct3.17.4.42, следующий3.17.4.43 назначен общему реестру одного цикла. Диагностика3.17.4.23/.25–.28 сохраняется как основание. Веткаcodex/labor-v7-2-cycle-facts, исходный production checkpoint34317d4b/Labor7.1.10; текущая публикация88858bf2/Labor7.2.2. Порядок владельца: сначала перенести существующее ядро с прежним поведением, убрать дубли и проверить эквивалентность, затем отдельным шагом согласованные улучшения. Новый цикл всегда имеет свой реестр, cross-run reuse deferred. Код предыдущего выпуска и несвязанные dirty records защищены.

**Требуемый результат:** общий контракт наcompany/run/source, исходные OCR-наблюдения с координатами/кадром/цитатой, нормализованные значения и смысловые параметры (например depth460mm), независимые привязки/выводы/предположения со ссылками. Уже нормализованное не извлекать заново; отсутствие найденной линии не исключает измерение из дальнейшего рабочего контекста. Расширять существующую обработку аннотаций/единиц, сохранять разумные контекстные выводы для предварительной сметы, состав изделия и адресный пересчёт. Общий запрет предположений не принят.

**Известные отказы для приёмки:**1110есть в ordinary inventory, но reader не собирает засечки из нескольких PDF paths; semantic46cm остаётся буквальнымSF00033/view001; equality guard6.7 запрещает уточнение scaled43→printed40 и1100→1110. Коллизии локальныхID ordinary/coordinate требуют общего source identity. Простое fragmented-mode ухудшило глубины корпусов (issues5→17), такой fix отвергнут. Эти результаты не отменяются новым дизайном.

**Предлагаемая реализация, уточнено владельцем:** выделить действующее ядро evidence/ID изEstimation и проверенные aliasrulesDetection в общий модуль, без второйimplementation. Основа ужеесть: code-issuedgeometrypacket/frames+sourcehash, source_ledger, owned quote binding, единицы и многоязычныеdepthprimitives. Сначалаповедениеэквивалентное выделение с прежнимиID/hash/requests/results, затем отдельно новыеsemantic/unboundclaims и repairguard. Старые входы допускают толькоthin delegates. Состав/доменныеBOMIDs/конструктивные правила/стоимость остаются Estimation, Membership остаётся Detection. Общий sourceID не уничтожает namespaces(page/view/kind). Owned scope проверкицитат сохраняется, не глобальныйmatch пофайлу. Пакетная запись на существующих границах, никакой двойнойтяжёлойгеометрии/modelcallнакаждыйфакт или фоновогоpolling.95профильных текущихtests прошли, перенос/newAPI ещё pending. [Матрица переноса](ESTIMATION_LATEST_CYCLE_AUDIT_2026_12_08.md#уточнение-переноса-использовать-действующее-ядро-estimation).

**Проверка:** offline roundtrip полного набора фактов, раздельные дубли/конфликты/aliases,1110и semantic46/36/20cm, обе столешницы/полка и защищённые глубины/состав, адресные поправки и расход model calls/time. Ошибка локального binding не отбрасывает независимые подтверждённые изменения. Fresh model-output и owner-приёмка отдельно от offline/unit tests. [Состав предложения](ESTIMATION_LATEST_CYCLE_AUDIT_2026_12_08.md#предлагаемая-следующая-версия-реестр-одного-цикла).

**Реализация7.2,9декабря:** Stage A commitfee50a35,263целевых теста и byte-identical6выходов/7запросов frozen34317→extraction. Stage B общийrun-scopedartifact/совместимыйinputv4 с optionalregistryref, typedsemantic/unboundfacts, sourceframes/provenance, scale-gatedticks1110 и адресноеcorrectionprecedence реализованы.121focused и2278fullPython/6subtests passed. Offline5сохранённых прогонов: latest Furniture1 все3поверхности correct; Furniture2 26строк/1615×2300×200 сохранён; старыйgood не ухудшен относительноfrozen replay; непроверенные толщины/ownershipissues остаются. Все11localbrowser suites и2279Python/6subtests passed. Перед публикацией дополнительно сверены DB inputv4 constraint и live storage MIME: реестр хранится как JSON в существующем private originals, конвертinputv4 сохранён без SQL. Cleanexact-SHA gate24bab0a0 passed2279Python/6subtests/11browser/4shards; protectedpublisher/Railway иpublicCore/wrapper/reload/tabhandoff passed. Реализация и публикацияverified; freshmodel/owneracceptance pending,3прочихinventoryfindings не объявлены исправленными. [Протокол](LABOR_V7_2_IMPLEMENTATION_2026_12_08.md).

**Fresh9декабря, confirmed P1 regression:** run8712d68/Furniture1 падает до modelcalls наload_cycle_facts. Реестр110observations/62measurements и1110mm сохранён, SDK/private storage/hash/proof checks passed. Livehandoff `created_inputs` не содержит `original_content_sha256`, хотя DBrow содержит; contextbuilder отклоняет вход без sourceidentity. Реальный offlinehandoff→его actualreturn→context воспроизводит `Registry input has no unique original identity`; добавление только уже известногоhash делает boundary успешным. Объектfailed, costsNULL, финансовыхстрок0, PartsCheck modelcalls0. Тестошибочно использовалfakeDBrows вместоcreated_inputs. Proposedfix: передатьcanonicalhash вreturn и покрытьactualfreshpath, строгую проверкунеослаблять. Код/production во времяанализа неизменены; ownermodelacceptance не пройдена. Семантическиеглубины46/36/20cm покаunit_unresolved из-заOCRס"ח, сохраненыдляпоследующейпроверки, небезусловнаянормализация. [Доказательства](LABOR_V7_2_IMPLEMENTATION_2026_12_08.md#fresh-owner-run9december2026-integration-failed).

**Labor7.2.1, owner-approved9декабря:** livecreated_inputs возвращаеттотжеoriginal.content_sha256, которыйзаписанвDB. Валидаторы неизменены. Обновлённыйintegrationtest потребляетactualhandoffreturn иrealPartsCheckworker безDBreload/cache, модельнаяграницаstubbed. Redbeforefix/greenafterfix подтверждены,37targeted passed. РеальныйsavedFurniture1 firstlaunchboundary прошёл110observations/62measurements/1110mm, missing/wronghash отклонены. Full local2279Python/6subtests/11browser иcleanexact-SHA remote90df4b79/4shards passed. Protectedpublisher/Railway/publicCore+wrapper+version/reload/tabhandoff verified23:41UTC. Fresh recognition/полныйbenchmark остаются отдельнойприёмкой; старыйfailedrun не перезапускался. [Протокол7.2.1](LABOR_V7_2_1_RELEASE_2026_12_09.md).

**Fresh7.2.1,9декабря, partial acceptance:** runcc69266 прошёл реальныйhash/handoff и7modelrequests за140.538s, immutablePartsdigest2a41392d проверен.55строк/4ящика/5дверей;1110mm прямоиспользованизregistry, толщины3поверхностей40mm. Полныйbenchmark не пройден: worktops1900×?×40 и1110×?×40, shelf1900×?×40. PDFвизуальноподтвердилס״מ20/46/36, OCRдалס"ח; initial+correctivepass цитируюттотжеbadOCR, добавленныйbboxнеявляетсяimageproof,3depths отклонены. PartialSC5131ILS exVAT/6055inclVAT, materialstockworktop+shelfcostsNULL, SolidWood0hpartial, Coating/packingpartial. [Разбор](LABOR_V7_2_1_FRESH_RUN_ANALYSIS_2026_12_09.md).

**Labor7.2.2,9декабря, реализация/публикация verified, freshmodel/owneracceptance pending:** действующий вывод единицы Detection применяется один раз через общий реестр. Повреждённые/пропущенные unit-токены наследуют установленную единицу; явные локальные единицы сохраняют приоритет, неоднозначная часть не уничтожает независимые факты предложения. Исходник/каноническое написание/основание преобразования сохранены. Общая нормализация кавычек/пробелов/чёрточек не ослабляет code-issuedID, source/hash/company/run/ownership или точное физическое значение. Offline7saved replies восстановили1900×460×40/1110×360×40/1900×200×40 без новыхmodelcalls. Реальный price-only save→projection→receipt→reopen на сохранённом snapshot проходит с неизменнымиLabor/Coating. Fulllocal2296Python/6subtests/11browser passed752.052s, cleanremote4shards passed366.465s; artifactdigest/CRC/reporthashes/independent aggregation verified. Protectedpublisher перевёл88858bf2 вmain, Railway8403397998success, publicCore/wrapper/meta/version/reload/0Core-before-grant/automatic-tab-handoff passed08:09UTC (10:09Иерусалим). Freshrecognition и3inventoryscopefindings не объявлены исправленными. [Протокол7.2.2](LABOR_V7_2_2_RELEASE_2026_12_09.md).

**completed, дисковый blocker,9декабря:** с прямого разрешения владельца удалены78старыхbackupкаталогов и302архивныхфайла/каталога до6декабря. Освобождено7.57GB,4свежихcheckpoint6–8декабря сохранены с неизменнымиконтрольнымифайлами. ChatGPT12.3→4.4GB, свободнооколо13.2GB. Рабочие проекты/исходники/актуальныеокружения/историячатов сохранены. Retention: откат только на последние несколько дней, при этой очистке сохранены6–9декабря. Автоматическое удаление будущих архивов не добавлялось. [Аудит](/Users/qb/Documents/ChatGPT/Costerly/notes/STORAGE_CLEANUP_2026_12_09.json).

**Уточнение proposal P1, общие ссылки и ошибки валидации:** перенести действующие канонизациискобок/short aliases/reversedregistry_view в единый resolver дляDetection/Estimation, до строгой проверки provenance/ownership. Модель выбираетcode-issuedID из разрешённых, каждыйalias однозначен и ограниченcompany/run/type. НеподдержанныйSF202/202SF не считать автоматически исправленным. Сохранять original→canonical audit, неизвестные/неоднозначные refs не угадывать. Локальный дефект не уничтожает независимые подтверждённые факты; зависимая группа принимается согласованно. Не скрывать критичную неполноту и действительные semantic/JSON/integrity failures. Current6целевых тестов прежней защитыpassed, сквозная проверка общего пути ещё pending. Проверить одинаковый результат/числоmodel calls для механических вариантов, изоляциюunknown/wrong-run и отсутствие silent discard. [Разбор требований](ESTIMATION_LATEST_CYCLE_AUDIT_2026_12_08.md#дополнение-к7111-единые-ссылки-и-валидация-без-потери-независимых-фактов).

Подтверждение9декабря, тотжеoutcome: первыйrun_29a460433733492facb9dd2d278d91a9 вернул2предметавместо1. Модельпредложилаmerge, но6refsвида`V7-001 SF00086` нераспознаныобщимresolver:2semanticfacts отклоненыunknown_source_fact. ВсеSFcode-issued,существуютипринадлежатуказанномуView. Boundedone-factorcompilerreplayпослеточнойпроверкивладельца:acceptedfacts0→2,proofcomponents2→1,0modelcalls/productionwrites. ВторойrunсbareSFrefs объединилсянормально. Запросвладельцанастрогиеинструкциисохранён; условныйschemaenumужесуществует, поэтомуневыдаватьещёодинpromptзаисправлениебезпроверкифактическогоконтрактаответа. Нужныпроверкаemission/resolutionисохранениенеизвестных/чужихrefsкакреальныхошибок. [Доказательства](LABOR_V7_2_2_OWNER_RUN_COST_AUDIT_2026_12_09.md#separate-detection-id-failure).

**Прямое требование владельца9декабря, тот же3.17.4.43/reference outcome, pending P1:** убрать свободное формирование моделью технических имён/ссылок во всех соответствующих контрактах. Код выдаёт идентификаторы и допустимые варианты выбора, модель выбирает существующие; display-name не является ключом соединения данных. Общие инструкции и проверки должны действовать на всех затронутых границах Detection/Estimation, не только для одногоSF00086. Проверить существующие условныеenum и фактическую модельную границу, большие списки и splitMembership, прежде чем обещать полное покрытие. Механические варианты уже выданных ссылок разрешаются существующим общимresolver только при однозначной identity и ownership; неизвестные/чужие ссылки не угадываются. Не добавлять ещё один локальныйprompt-патч как единственное исправление. Реализация следующего фикса пока pending.

[verified] Уточнение причины и приёмки9декабря: actual visibility receipt первогоrun содержит102text_shownSF-ID на1странице. Код добавляетenum дляsource_fact_ids только при`len(fixed_view_ids)+len(shown_fact_ids)<=96 and not split_membership`, поэтому здесьограничениянебыло; базоваясхемадопускаетпроизвольныестроки. strip_schema_for_claude enumнеснимает. Условиевведенов12f1d2d4/Labor7.1.4. Модельсоставиластрокуиздвухвыданныхметок, во входеViewи[SF]показанырядом. ВладелецуказалнамасштабHSL15страниц: неувеличиватьпроизвольныйпорог, необрезатьисточники, неотключатьID-контрактнаbig/splitпутях. Приёмкафикса: inspectреальноотправляемыхсхемнавсехзатронутыхграницах, одноcтраничный102-sourceиsaved15-pageHSL, сохранениевсехфактов/межстраничнойidentity/числазапросов/времени. Semanticвыборневерного,носуществующегоIDпроверяетсяотдельноотошибкиформата; абсолютнаякорректностьмоделинеобещана. [Разбор](LABOR_V7_2_2_OWNER_RUN_COST_AUDIT_2026_12_09.md#separate-detection-id-failure).

**3.17.4.43, active P1, подготовка следующего деплоя,9декабря:** по прямому разрешению удалены порог96 и исключениеsplitMembership дляsourceenum. При повторной сборке batch_request новые поляview_ids/source_fact_ids теперь наследуют ограничения родителя; отсутствие выданного меню не включает свободный текст. Bare View proof связывается тем же общимresolve_reference после прежнего alias restore, без новой реализации реестра/нормализации. В обязательныйgate добавлен новый интеграционный тест. 87профильных passed, включая95/96/102/1000ID,1/15-страничныеbatch-схемы,split иотказчужих/составныхссылок. Exploratory277passed/3legacyfailure воспроизведенынаHEAD,продуктрадинихнеменялся. ПолныйреальныйHSL/публикационныйgateещёpending; productionнеизменён. Приёмкавсегоreferenceoutcomeещёоткрыта: вложенныеEstimation dimension_notes.source_ref / plan_source.view_id / physical_source.candidate_ids имеютdownstreamguards,ноихограничениемодельноговыборанадозавершитьвсуществующемscopedконтракте. Владелецпопросилsummaryименноэтойзадачи; создание новой сущности, сборкасхемызапросаиповторноеизобретениеIDразделеныв[summary](LABOR_REFERENCE_ID_CONTRACT_SUMMARY_2026_12_09.md). Criticaldimensions остаётсяотдельнымсогласуемыммеханизмом, кэтимправкамнепримешан.

**3.17.4.43, Labor 7.2.3, active P1, прямое разрешение владельца 9 декабря:** реализовать ID-contract и критическую геометрию, затем проверить Furniture/HSL и опубликовать. Недостающие размеры обоснованно оценивать, расчёт не останавливать. Без повторного реестра, cross-run reuse, ослабления source/hash/company/run/ownership и документ-специфической подмены fixed/door. Разрешение на перестройку получено, прежняя пометка «детали ещё не согласованы» относится к обсуждению до этого разрешения. Текущая реализация и отдельные уровни приёмки отслеживаются в [release record](LABOR_V7_2_3_RELEASE_2026_12_09.md). Production остаётся 7.2.2 до успешного gate и проверки публикации. HSL-проверка пока не принята: свежий штатный OCR дал13/15 и9/11 из-за повторных тайм-аутов20/14с; текущий Detection на полном принятом OCR дал13/10 вместо13/9. В неопубликованном ID-фиксе найдена несогласованность LOCAL_RULE с закрытым меню registry_view-ссылок, причинность оставшегося split ещё не доказана. Владелец попросил сначала объяснить различия тогда/сейчас. Затем владелец поставил глубокое исследование Mistral в текущий приоритет, ID-фикс остаётся обязательным. Исследование9декабря выполнено:2контрольных запроса точных байтов HSL06p3 дали40.94с с аннотациями против4.21с без; обычных блоков19в обоих, аннотации добавили316записей. Режим20/14с и production не менялись. Сравнение старых SJC production и новых MRS local было неэквивалентным; просмотр68продовых OCR-записей не подтверждает новую глобальную деградацию. Точный источник вариативности не установлен. Адресная базовая OCR-ветка восстановления и изменение дедлайнов пока proposals, требуется отдельная приёмка HSL/латентности. Подробности и ссылки добавлены в release record. Подробные факты, контроль и неопределённость внесены в release record, публикация не выполнялась.
Проверка9декабря из настоящего Railway: исходный macOS-растр1.687с, но фактический Linux-растр HSL06p3 подтвердил34.811с при диагностическом лимите60с, тот же hashчтоу свежего server timeout. Условие владельца >20с выполнено: multipage first60с, single12/retry14/max4workers сохранены. Furniture1предмет, freshParts55строк/0missingpanelaxes, depth450/350мм. ПервыйserverHSL06дал15вместо13сOCRmissing3/14; HSL07missing2/7затемупалнавыложенномменюrenderID. Менюrender/technical разделено по действующим ролям,0rendersудаляетлишнееполе, validatorнеослаблен;48focusedpassed. Свежая повторная приёмка обоих HSL и новый exact-SHA gate pending. Владелец явно разрешил временный приватный Supabaseмаршрут длякодаирезультатов. Production7.2.2не менялся.
Повторный OCR60с прошёлполностью: HSL06 15/15(15requests), HSL07 11/11(11requests),безretry. Финальная scopedприёмка частичная: Furniture1object/55Parts/0missingpanelaxes, depths450/350; HSL06 14vs13(page3standaloneV7-003), HSL07 10vs9(page9standaloneV7-025). HSL07продолженна4исходныхответах+3новыхrecoverycalls; optional-renderадаптацияосновногоипакетногопотребителейисправлена, failures[],unknown/compositeIDrejectнет. 69focused и2335mandatoryPython+6subtests passed. HSLParts/Calculationприёмкаunknownиз-заневернойupstreampartition;productstopне добавлен. Публикацияwithheld,production7.2.2. Следующее предлагаемое направление: адресно исследоватьсвязьоставшихсясекцийсосвоимиизделиями,нефорсироватьmergeради13/9. CI26989853failedobjects_v2production-timeproposalrevocation,причинаunknown;тесты/gateнеослаблены,финальныйSHAдолженполучитьновыйgate.



### Повторное использование фактов между циклами

**deferred P2, предложение владельца, без назначенного work number.** После отдельного решения вернуться к использованию OCR/нормализованных/семантических фактов прошлого прогона того же файла. Пока преждевременно из-за риска закрепления ошибки. В текущую версию не включать, даже если файл неизменён. Будущий пересмотр: нужны независимая проверка исправлений/конфликтов, ключи company+file hash+совместимые версии/зависимости и сохранение issued history. Триггер: отдельное разрешение владельца после проверки реестра одного цикла.

**Object: сохранение и согласованность расчёта.**
- **pending P1,3.17.4.11/.12/.39, Save/Approve:** актуальный повтор с видео и критерии в существующем пункте Save Changes ниже. Приоритет перед косметикой. Сначала установить точную фазу отказа и почему Approve с правками остаётся на Object; старый исправленный Decimal×float не считать причиной нового случая без evidence.
- **pending P1,3.17.4.32, Subcontractor:** после Done выбранный маршрут виден, но итог услуги пустой, в заголовке Labor показано0. На скриншоте18:02:06 частичные строки содержат1263/456/477ILS; это не доказывает полноту итоговой цены. Проверить расчёт услуги, попадание итога в Labor и исключение только включённых Visible Panels/листовых материалов, без двойного начисления и потери остальных материалов. Владелец просит посмотреть логи на следующем этапе. [verified] В сохранённом `sheet_procurement` amount2196.07, partial=true/layout_partial=true. Полная цена неизвестна из-за неполной геометрии, сумма частичных строк не считается полным итогом. Исправление7.1.10: неизвестный supplier total показывать `—`, не0; смешанные Visible Panels удалять из Materials по source_requirement_ids, если включены в пакет, сохраняя LED/Hardware. Estimation остаётся отдельным следующим этапом.

**Object: представление и инпуты, pending P2, существующие3.17.4.6/.32/.40/.41.**
- Caret в пустом Part Coating по высоте принят владельцем, но под ним остался placeholder «—», получается крест. Во время активного редактирования пустого поля убрать прочерк, сохранить обводку, focus ring, размеры и оси. Это продолжение общего редактора, без новых компонентов.
- Во время редактирования денежного поля скрывать знак₪, после завершения ввода возвращать обычное денежное оформление. Применить согласованно к существующим денежным инпутам; целые цены и прежние правила валидации сохраняются.
- Part Coating не показывать при отсутствии покрытия. Отдельно установить, означает ли текущая пустая строка отсутствие покрытия или неизвестный расчёт подтверждённой операции; наличие/отсутствие не выводить только из нулевых часов. Ручные10h владельца должны оставаться обычным редактируемым трудом.
- Иерархия: In-house/Subcontractor сместить к текстовой оси Panel Saw and Manual Work. Rent/Arnona и аналогичные дочерние строки Overhead выровнять по тексту Facility/родительской группы, не по её стрелке. Сам Overhead не удалять: фраза «убрали» сопровождала сворачивание при проверке.
- Block Assembly: сначала владелец попросил выровнять колонку Block и B01/B02 по слову Block в заголовке, затем допустил оставить текущую позицию, после чего вернулся к общему правилу текстовой иерархии. Предварительное толкование для summary: общая текстовая ось; последующее принятие эскиза и разрешение реализации сохраняет общее правило текстовой оси;7.1.10 выравнивает таблицу по тексту Block Assembly. Содержимое/верхняя таблица сохраняются.
- У Subcontractor убрать видимую операционную раскладку Stock and cutting / Drilling / Edge banding и лишнее раскрытие. Саму строку суммы оформить на правильном уровне иерархии, через существующие строки/инпуты. Скрытие детализации не удаляет расчётные данные.
- Pending-текст при выборе внешнего маршрута заменить с Changing route на формулировку переключения к подрядчику. Рекомендованный английский текст по смыслу комментария: `Switching to Subcontractor…`, с заглавными Switching/Subcontractor. Это wording-предложение агента к запросу владельца «switching subcontractor».
- Кнопка модального ухода: `Leave Without Saving`, каждое слово с заглавной буквы по контексту Save Prices, остальное оформление сохраняется.

**Project: подписи и оформление, pending P2,3.17.4.6/.35/.36/.42.**
- Для процентной рекомендации сохранять `suggested …%` (существующий смысл SC+markup). Для сработавшего минимума писать `min 600` / `min 1000`, без suggested. Не менять формулы минимумов/процентов.
- Последнее уточнение владельца: надпись `arch %`, со строчнойa. Предыдущее пожелание немного уменьшить её размер сохраняется до следующего уточнения размера; Optional отодвинуть от инпута на тот же вертикальный отступ, что у соседних подсказок. Владелец уточняет текущий шрифт левых заголовков перед выбором. Числовой размер не задан; использовать существующие размеры/отступы, не придумывать новое оформление. По следующему запросу владельца показан [эскиз строки Project](</Users/qb/.codex/visualizations/2026/12/08/01a2547a-46ef-7e52-9971-1d960510d435/project-arch-sketch.html>): arch %18px/400 против текущих22px/400, левые названия22px/800, Optional gap5px как соседняя подсказка. Использованы структура/стили текущего компонента. Размер18px является предложением агента, приёмка pending. Приложение не менялось.
- `Save prices` → `Save Prices`. Pending основной кнопки: `Saving Project…` вместо общего Saving. Сохранить принятые Save project→Download Proposal, issuance/error/retry и историю.

**Подтверждено владельцем, частичная приёмка.** Add Work10h добавляется, общие часы26.1h считаются правильно по его наблюдению. Approve без новых правок сработал. Save Prices и последующий Save Project завершились, появилась Download Proposal, внешний вид кнопки принят. Это не подтверждает Save Changes с dirty edits или сохранность всех видов правок.

**deferred P2,3.17.4.42, кнопки скачивания:** владелец сначала предложил убрать левую повторную Download Proposal и переместить Download Summary, затем прямо отменил изменение словами «пока вообще оставь, не надо». Оставить обе зоны как есть, не реализовывать перестановку без нового указания.

**pending P1,3.17.4.9/Elements, следующий отдельный разбор:** цикл Estimation и потерянные Solid Wood/Elements/размеры сохраняются в очереди. Новый запрос только на review/summary, не запускать платный цикл и не менять Detection/Estimation. Рекомендация агента: сначала восстановить Save/Approve и согласованность Subcontractor, затем диагностировать цикл, чтобы новые результаты можно было достоверно сохранять и проверять.

**Evidence:**7скриншотов17:56:32/17:57:20/17:58:13/18:00:02/18:00:46/18:02:06/18:03:42; [исходная запись39.52s](</Users/qb/Desktop/Запись экрана 2026-12-08 в 18.03.53.mov>), Object `/o/p-67IBSRIybK`. Видео просмотрено по кадрам00–38s, включая цену500 до Save и110 после reopen. Read-only снимок нового инцидента прочитан; отказ до записи воспроизведён и локализован в validation смешанной sheet scope. Фактический route token `/o/p-67IBSRlybK` (строчная l). [История технического выпуска7.4.1](LABOR_V7_4_1_PRODUCTION_CHECKPOINT_2026_12_08.md) сохраняется, её успешные tests не заменяют текущую ручную приёмку.

**Новые уточнения8декабря, номера сверены с тем же GitHub TODO blob9f1431d6 и текущим блоком:**
- **pending owner/live acceptance P1,3.17.4.39, адресное сохранение:** владелец просит максимально сократить Save и пересчёт. Не перепроверять неизменённые значения, считать только изменённое и его реальные зависимости (закупки, работы, маршруты, итоги). Переиспользовать принятые данные и кэш с правильной областью/инвалидацией. Доказать сокращение вызовов и отсутствие пересчёта несвязанных объектов, отдельно измерить live responsiveness. Не ослаблять ownership, stale-write и pending/error protection.
- **pending owner/live acceptance P1,3.17.4.40, целые денежные значения:** последнее прямое уточнение владельца, Unit Price и все цены/денежные поля отображать и вводить целыми, без копеек. Метры/площадь/объём/часы показывать с десятыми. Сохранять внутреннюю точность формул и распределения стоимости, включая неизменённый рецепт субконтрактора покрытия. Не округлять сохранённые каталоги или issued-данные фоновым изменением.
- **pending owner/live acceptance P1,3.17.4.41, общие оси инпутов:** владелец отдельно распространил правило на весь проект: каждое значение по центру своего инпута по горизонтали и вертикали, включая Profile, Project, Object и вход. Последнее уточнение владельца для7.4.1: File Review Project Name/Partner/Client слева, прежние16px отступы. h/m/m² рядом, не сдвигают числовую ось. Переиспользовать общие стили, не создавать новые компоненты/обработчики. Номер следующий после локальной.40, GitHub TODO blob9f1431d6 повторно сверён, тот же блок. Проверка реальной геометрии браузером и пользовательская приёмка обязательны.

**[verified] Публикация и техническая проверка завершены8декабря:** runtime `75e8313dea6a941eef23e1944eb0817963de5f35`, clean2242Python/6subtests/11browser/4shards и [итоговый UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/48042393015/job/147398334606). Protected publisher проверил действующий main ruleset без bypass; Railway success. В реальном Chrome совпали Core, meta/исполняемая оболочка и version.json, прошли reload,0Core запросов неактивной второй вкладки и автоматический handoff. [Чекпоинт и границы приёмки](LABOR_V7_4_PRODUCTION_CHECKPOINT_2026_12_08.md). Техническая публикация не закрывает owner/live acceptance ниже. Фактическая задержка Save на Wooden Heart unknown; пропавшие Elements и исторический Retry Save остаются deferred.

**Object: расчёт, данные и сохранение.**

Уточнения владельца8декабря: полный Summary из28пунктов представлен, эскизы рассмотрены, после уточнений реализация прямо разрешена владельцем. Получены скриншоты09.26.15/09.26.28/09.26.42,09.38.21/09.38.25/09.38.28/09.38.34 и09.41.34/09.41.42/09.41.54/09.42.03/09.42.07, включая Object, Materials, Labor, Part Coating, Block Assembly, Hardware Fitting, Preparation and Packing и Overhead. Материалов достаточно для согласованных изменений; runtime Labor7.4 опубликован после согласования эскиза и технических проверок; пользовательская приёмка ещё pending.

- **pending P1, Purchase Quantity:** в последнем расчёте Wooden Heart, Furniture1, изменение required linear meters пересчитывает сумму, но оставляет Purchase Quantity=2 даже после ввода10m. Найти нарушенную границу edit→recalculation→render/persistence; количество закупки должно согласованно следовать требованию, продажной единице/формату и правилам округления/совместной закупки. Проверить сохранение и повторное открытие.
- **pending P1, Save Changes/Approve,3.17.4.11/.12/.39, приёмка7.4.1 не пройдена:** новый повтор8декабря18:03–18:04 на Object `/o/p-67IBSRIybK`. [verified] На видео00–08s меняются Required Material/Unit Price/Purchase Quantity, в8s видны2.0m²,500ILS,1лист; Save возвращает Retry Save, Approve с правками не возвращает Project. После Leave Without Saving и reopen в32s снова1.2m²/110ILS/1лист, цена500 не сохранена. Это подтверждает отказ именно этих edits, не доказывает потерю всех изолированно сохранённых действий. [verified] Read-only replay нового случая обнаружил validation failure `This material row has no editable requirement`: общий physical requirement разделён на purpose scopes, у смешанного scope requirement_ids пуст. Цена отдельно проходит.7.1.10 отделяет ownership только редактируемой группы существующим механизмом material patch, без Parts/catalog rebuild и без изменения остальных деталей. Технические regressions, изолированный replay и публикация7.1.10 прошли; пользовательская live Save/Approve acceptance pending. Ранее воспроизведённый и исправленный Decimal×float125.0 был post-write receipt failure, новый отказ нужно локализовать отдельно. Критерий: Save подтверждает принятую запись и корректный dirty state; отказ сохраняет actionable draft и понятную ошибку; Approve с edits проходит Save/confirmation и возвращает Project только после успеха. Approve без edits по проверке владельца работает.
- **pending P1 после публикации7.4.1, Elements и размеры, следующий этап прямо назван владельцем8декабря:** владелец сообщает о потере элементов и размеров в Part Production и предполагает связь с циклом Estimation. Причина unknown. Предыдущая отсрочка снята для следующего этапа после7.4.1; сначала разбор сохранённого цикла, платный повтор отдельно. Тогда проверить сохранённые Parts/Elements и данные для отрисовки, отделить потерю расчётных данных от скрытия в UI. Наличие строк или общей суммы не подтверждает полноту деталей. Перенос строки Elements в текущем UI-scope сохраняется.

**Profile и Project: настройки и отображение.**

- **pending P1, ставка труда:** после сохранения в Profile125ILS/h вместо50 новый расчёт использовал прежнюю стоимость Labor. Проследить сохранение профиля, вход новой сметы, вычисление часов×ставка и отображение; изменения настроек должны доходить до нового расчёта. [verified] В owning code были фиксированные50ILS/h. Решение владельца: Σ(ставка×часы)/Σчасы активных production-сотрудников. Для monthly_salary брать200ч и оклад/200, для почасовых брать monthly_hours из Profile. Employer25% начисляется отдельно. Для Woodhard, по данным владельца, один сотрудник125ILS/h. Передача ставки и формула проверены локально;8декабря владелец подтвердил125 в новой смете и корректную стоимость Part Coating. Несколько сотрудников вручную ещё не проверены.
- **pending P1, минимумы Delivery/Installation:** после Save Pricing Cost повторное открытие Profile показывает0ILS в обоих полях, хотя Project, по наблюдению владельца, применяет минимум и показывает Suggested minimum600. Сопоставить server values, editor state и вычисление Project; восстановить достоверное отображение сохранённых минимумов без подмены нулём. Отдельно проверить обе ветки процент/минимум.
- **pending P2, подпись на Project во время Estimating:** до завершения показано старое Suggested self cost+30%, после появления себестоимости+80%, соответствующие текущей настройке. Использовать текущую применимую настройку согласованно и во время расчёта, и после; до получения себестоимости не показывать вымышленную сумму.
- **pending P2, курсив под именем предмета на Project:** выводить важные фактически подтверждённые особенности: Visible Panels, подсветку при наличии и всё существенное из solid wood. Примеры владельца: столешница40mm, полка с подсветкой. Сохранить толщину и принадлежность, когда они известны; не выводить неподтверждённые характеристики.

**Цена позиции в пределах одного расчёта.**

- **pending P1, editable Unit Price для любой позиции:** ручная цена применяется к этому расчёту, не меняет Company Catalog или Israel Reference. Для нескольких предметов одного цикла изменение точно той же позиции распространяется на остальные предметы этого цикла. Показывать рамку фирменного фиолетового цвета у отредактированной цены, в том числе при открытии другого предмета. Уточнение8декабря заменяет первоначальную жёлтую рамку. Сопоставление по устойчивой идентичности позиции, не только по названию. Проверить цену/суммы/сохранение/повторное открытие и отсутствие изменений каталога или другого расчёта. Это явное продуктовое требование владельца; конкретный механизм выбрать после проверки существующего редактора/override scope.

**Labor и Object: упрощение представления, pending P2.**

Ревью первого эскиза владельцем8декабря: макет частично не соответствует запросу. Не создавать новое оформление там, где уже есть подходящий принятый элемент: копировать существующие строки, редакторы, кнопки и форматирование единиц. Part Coating должен повторять расположение элементов Solid Wood, а не отдельную придуманную сетку. Часы внутри input оформлять как существующиеm/m², на той же линии с числом; текущий макет с приподнятойh отклонён. Владелец запросил отдельный статус пунктов2(Purchase Quantity),3(ставка труда),4(минимумыProfile),5(Project suggestion во времяEstimating),7(Unit Price в расчёте) и9(Retry Save) исходного28-пунктногоSummary. Эти outcomes сохранены выше, runtime-реализация ещё не начата. Причины конкретных сбоев2–5/9 пока не доказаны. Эскиз не является их исправлением или проверкой.

- Sheet Processing всегда показывает один выбранный маршрут In-house или Subcontractor. Уточнение по скриншоту09.26.42: выбор оставить внутри раскрытого Sheet Processing, как сейчас; высоту строки, расположение Cancel/Done, шрифт и оформление кнопок привести к редактору Materials. Не переносить этот редактор самовольно в заголовок. Действия/сохранение маршрута и отсутствие двойных начислений сохраняются. Это уточнение существующей3.17.4.32, отдельный дубликат задачи не создавать.
- Elements вынести на тот же уровень, что Sheet Processing; прежнее толкование как верхнего уровня всего Labor не является подтверждённым требованием. Остальное содержимое Elements оставить, диагностика пропавших данных отложена. Front и Block перенести именно в заголовок Labor, чтобы кнопки были видны при раскрытом Labor. Там же показывать Subcontractor и его сумму, только если есть подрядчик. Отдельную сумму In-house в заголовке не показывать, по окончательному уточнению владельца.
- Panel Saw and Manual Work разместить на уровне/линии Sheet Processing согласно видео. Показывать только часы с единицейh; убрать Operation Minutes, вложенную детализацию и стрелку раскрытия. Solid Wood также только часы, без вложения/стрелки.
- Part Coating для Wooden Heart: только Subcontractor, поскольку, по словам владельца, в Machinery у этой компании нет покрасочной камеры. Это условие компании, не глобальный запрет In-house для остальных. Показывать количествоm², ставку заm² и сумму, убрать прежнюю подробную раскладку. **Последнее решение владельца8декабря: действующую логику расчёта подрядного покрытия сохранить.** Обсуждение новых ставок150/250ILS/m² и промежуточное «150плюсНДС» отменены, новые defaults не вводить. Записи цен/расчётного runtime не менялись. Для эскиза брать текущий скриншот: Wood lacquer6.52m²,956.35ILS безНДС, отображаемая эффективная ставка около146.68ILS/m². Прежний предложенный итог828.82ILS снят. Эффективная ставка не заменяет существующий нелинейный рецепт фиксированным нормативом.

[verified] Сверка runtime7.1.7: `use_cases/part_coating.py` использует рецепт, а не фиксированные150/250ILS/m². Подрядная allowance считается из `coating_hours×100 + material_cost + area×10`, доНДС; материал lacquer22/enamel16/oil22ILS/m², нормы40/45/35min/m², у lacquer/enamel batch30m²/setup4h. При масле default route=`hand_application` даже без камеры, если явно не выбран Subcontractor; это нужно сопоставить с требованием владельца о полном внешнем покрытии Wooden Heart. Текущие live-настройки компании/переопределения конкретного расчёта пока не сверены. Это сравнение owning code, не утверждение о сохранённой цене конкретной сметы.

Эскиз для обсуждения создан: `/Users/qb/.codex/visualizations/2026/12/08/01a2547a-46ef-7e52-9971-1d960510d435/labor-74-object.html`. Данные Elements иллюстрируют размещение, не восстановление потерянных деталей. Для Hardware Fitting в первом эскизе оставлена строка часов без операционного списка, для Block Assembly сохранена таблица первого уровня. Packing также показан строкой часов; это трактовка последнего общего требования убрать операционные подробности, требует визуальной приёмки. Удаление стрелки сохраняет выделенный под неё отступ. Пример покрытия сохраняет956.35ILS за6.52m², остальные числа служат макету, не новой смете. Статические проверки HTML/уникальностиID/JSsyntax и diff-check прошли. Проверка отображения/интеракций не выполнена: локальный Chromium отсутствует, системный Chrome не запустился в sandbox, CUA запретилfileURL по политике. Browser обход не выполнялся. Приёмка макета владельцем pending; приложение и его формулы не менялись.
- Block Assembly: последнее уточнение по скриншотам09.41.42/09.41.54 заменяет прежнее «только часы»: сохранить верхнюю таблицу Block / Active Min / Planned Min / Labor Pay / Taxes and Social / Total и итог, убрать дальнейшие B01/B02/B03 Assembly Details. Hardware Fitting и остальные операционные подробности упростить согласно комментариям; при первом эскизе явно показать трактовку Hardware Fitting, поскольку фраза «то же самое» не устанавливает отдельную вложенность. Additional Assembly и Trial Installation не показывают прежнюю операционную раскладку. При убранном раскрытии удалять только стрелку, не сдвигать текст или его отступ. Изменение относится к представлению; расчётные драйверы и сохранённые факты не удалять.
- Preparation and Packaging: убрать вложенную детализацию Trial Installation. Метки In-house/Subcontractor перенести на соответствующий верхний уровень; точные места сверить с видео.
- Высота строк/вертикальные отступы Labor как в Materials. Отступ содержимого раскрытых Materials/Labor от заголовка привести к образцу Overhead; владелец сначала отозвал замечание, затем явно подтвердил его.
- Для Overhead и аналогичных групп с единственной строкой убрать избыточную стрелку/вложение, оставить текст на родительской строке. Пример Management Administration. Для содержательной детализации с несколькими строками раскрытие сохранить. Это уточнение3.17.4.6 о стрелках и вложениях; остальные оси/редакторы защищены прежним контрактом.
- Заголовки колонок Materials (Required Material, Purchase Unit и остальные существующие поля) показывать один раз над данными, когда Materials открыт и раскрыта хотя бы одна вложенная группа. Не повторять у каждой группы; сохранять общий заголовок, пока раскрытые данные видимы. Аналогично один общий заголовок Labor. Точное расположение и поведение при прокрутке уточнить по видео, не добавлять произвольный sticky-механизм.

**Порядок и приёмка:** сначала Summary комментариев по тексту и полученным скриншотам, затем эскиз и его уточнение; реализация после определения конкретного вида интерфейса. Рекомендованный порядок ремонта: P1 сохранения/расчёта/передачи настроек на имеющихся данных, затем согласованный UI. Проверять значимые сценарии edit→save→reopen и несколько предметов одного цикла отдельно от визуального сравнения. Перед runtime-изменениями прочитать UI_GUIDELINES и tests/ui/README, защитить существующие dirty edits/Save/Approve, цены/закупки/КП, принятую Detection7.1.7. Локальные тесты, live UI и содержательная приёмка владельца являются отдельными свидетельствами. На этапе UI цикл Estimation был отложен; после частичной приёмки7.1.10 владелец разрешил диагностику и запросил предложение реестра одного цикла. Реализация следующей версии пока ожидает согласования структуры; прежние эксперименты сохранены.

### Project: закрытый Dashboard и поясняющие подписи

**pending, P2: отдельная ручная проверка Dashboard, результат unknown.** Источник: владелец30ноября2026, работа3.17.4.6.
Технические метрики Project по умолчанию скрыты; существующая стрелка открывает
их локально и удерживает выбор при перерисовке. Нижние пояснения (project-level
cost, suggested, предварительный срок и прочие) italic, без изменения текста.

### Object Details: новая десктопная шапка

Уточнение владельца30ноября дляV4.5: дизайн шапки нравится; увеличить только
Excl. VAT/VAT до18px/400 и Total до26px/700, сохранить40px и прежние оси.

**pending, P2: отдельная ручная проверка, результат unknown, работа3.17.4.6.** Источник:
владелец 29-30 ноября 2026 во время подготовки полного checkpoint. Хочет изменить
компоновку Object/название/QTY/превью и сократить разрозненное пустое пространство.
Ориентироваться на десктоп; мобильная переработка сейчас не запрошена.
Владелец выбрал «Превью слева» как основу. Новое требование 30 ноября:
перенести Self Cost (SC), итог с разбивкой Excl. VAT/VAT/Total и существующие
Back to Project / Save changes / APPROVE из нижней части карточки в шапку.
Уточнение владельца: три равные кнопки растягиваются на всю ширину контента.
Владелец выбрал «Кнопки под плашкой»: отдельный ряд между шапкой и Materials.
Уточнение 30 ноября: название предмета и QTY без фиолетового акцента,
Self Cost над Total обычным регистром (без капслока), согласовать размеры/вертикальное выравнивание; название
заглавными буквами вошло в утверждённый макет. Внутренний отступ плашки минимальный,
16 px (допустимы 18 px). Локальные эскизы: `object-header-quiet.html`,
`object-header-long-names.html`. Последний показывает естественный перенос
названий на две/три строки. По новому запросу подписи Excl. VAT/VAT/Total на
одной линии; предлагаемые размеры сумм уменьшены до 16 px, Total до 24 px,
цифры выровнены по базовой линии. Название остаётся 24 px, Self Cost 16 px.
Владелец одобрил вид на две/три строки и просит больше не уменьшать текущие
размеры цифр. Каждый заголовок прижат к правому краю соответствующего значения. Владелец
счёл вариант 340 px недостаточно плотным, а интервал 18 px слишком плотным.
Замеры между суммами на одном desktop-примере: до последнего сдвига 57.5/39.8 px,
после 18/18 px. Владелец 30 ноября утвердил 40 px между колонками и обычное
начертание 400 для Excl. VAT/VAT, Total сохраняет 700. В макете V4.4 кегли были 16/24 px; уточнение V4.5 выше заменяет их на18/26 px.
Остальная компоновка и выравнивание сохранены. Миллионные суммы владельцу
для эскиза не нужны. После промежуточного примера 100 000 он выбрал итог 900 999,
чтобы VAT и Excl. VAT тоже были шестизначными (формат XXX XXX). Текущий пример
`object-header-900999.html`: Excl. VAT 763 558, VAT 137 441, Total 900 999
(округление до целых, условные числа для вёрстки), мягкий зелёный APPROVED по
палитре сохранённого Save changes. Это тестовый диапазон, не лимит расчёта.
Макет и реализация/публикация утверждены владельцем 30 ноября. Labor V4.4,
существующая работа 3.17.4.6 (сверено с GitHub), без нового блока. Первоначальные эскизы
входят в private checkpoint records, новое предложение находится вне запечатанного
checkpoint. Базовый runtime 24f7f019 сохранён. В V4.4 сохранить
quantity/save/approval, навигацию, crop и принятые отступы/группы, затем обычный
полный gate и отдельная публикация. Они завершены для runtime78fe2fbe:1489/11
local/clean exact-SHA и actual Core/wrapper delivery. В V4.5 runtime `de9b03b7` суммы18/26 px опубликованы, полный local и clean
exact-SHA gates1489/11 и actual delivery подтверждены. Открыта свежая приёмка
владельца, включая длинное имя, суммы и quantity/save/approval.


### Object Details: единая ось вложенного содержимого

V4.6,30ноября: владелец подтвердил Packing/Trial Installation как эталон,
но отклонил оставшиеся разные CNC/Elements/Assembly шаблоны. Исправление всех
вторичных вложений и осей опубликовано в той же работе:1505/11 local/clean
exact-SHA и actual delivery подтверждены. Не считать принятым владельцем по
автоматическому gate. Содержание и защищённые сценарии сохраняются.

Уточнение владельца30ноября дляV4.5: на оси родительской стрелки начинается
сам кружок C/I/A; название после него, вся строка смещается вправо. Вторичные
Labor-списки с точками (Trial installation/Packing и аналогичные) показывать
едиными вложенными строками в стиле Materials, с правильным отступом.
РеализацияV4.4 этих уточнённых критериев не выполняла; исправление
разрешено вV4.5. Сохранить исходные тексты, row keys, суммы и редакторы.

**pending, P2: отдельная ручная проверка, результат unknown, работа3.17.4.6.** Источник: комментарии
30 ноября 2026 и скриншоты 09.21.24/09.22.58,11.37.56. Front panels и Common parts
начинаются на оси стрелки ближайшего родительского раздела. Для Materials
уточнение V4.5 заменяет прежнюю ось названия: на оси начинается кружок C/I/A,
название следует за ним; значки сохраняют смысл. Селектор Front panels вмещает самый
длинный реальный вариант (включая source), с запасом на стрелку и внутренние
отступы; универсальное определение ширины, без подгонки под конкретный файл.
Common parts: заголовок Element и имена деталей начинаются от оси его стрелки,
таблица не вываливается влево на полную ширину карточки. Сохранить числовые оси,
редактирование, выбор материалов и суммы.
Стрелку раскрытия показывать только при наличии реального дочернего содержимого.
File preparation без деталей, а также любые аналогичные листья без детей,
показывать без стрелки; не кодировать исключение только по названию операции.
Публикация V4.6 `1d0834a6`,1505/11 local/clean exact-SHA и actual delivery
завершены. Открыта свежая production-приёмка кружков, вторичных Labor-строк,
осей, selector и листьев.

### Object Details: мягкий APPROVED и состояние Save

**pending, P2: отдельная ручная проверка, результат unknown, работа3.17.4.6.** Источник: владелец
30 ноября 2026. После подтверждённого сохранения approval использовать для APPROVED
светлый фон/зелёные рамку и текст, как у сохранённого Save changes, вместо
насыщенного зелёного фона. После принятия предмета снять зелёное подтверждение
с Save changes и оставить его на APPROVED. Не подменять server acceptance
кликом: сохранить текущие pending/error/retry, редактирование, quantity и approval.
До V4.4 проверка CSS показывала: основные Save во вкладках Profile используют
Space Grotesk 19 px / 700 (`styles/company_profile.py`, общие правила Save),
Object Approve использует IBM Plex Mono 16 px / 700 (`styles/object_detail.py`).
Владелец утвердил IBM Plex Mono для внутренних кнопок Profile. В V4.5 верхняя
навигация явно исключена и возвращена к общему Sans. Сохраняются текущие
размеры по роли (основные Profile19px, Object16px), жирность, значки и поведение.
Шрифты и сохранение проверяются прежними Profile browser-наборами. Светлый
APPROVED и очистка Saved проверяются прежним Calculation browser-набором.
Техническая публикация V4.5 `de9b03b7` и1489/11 gates завершены; свежая приёмка владельцем
APPROVED/Save и всех вкладок Profile остаётся открытой.


### Единые роли основных действий и граница навигации Profile

**pending, P2: отдельная ручная проверка, результат unknown, работа3.17.4.6.** Источник:
владелец30ноября2026, скриншоты11:37/11:41. В панелях File Review/Project/Object
одинаковый IBM Plex Mono16px. CONTINUE TO PROJECT/GENERATE PROPOSAL/APPROVE:
сиреневый, caps,700. Back to Upload/File Review/Project, Save Changes, Set Prices:
обычный регистр,400; Changes с заглавной. Сохранить статусы/pending/error/locks,
Saved/APPROVED и уже выпущенный Download Proposal. Во внутренних кнопках Profile
оставить Mono с размерами по роли, верхней навигации вернуть общий Sans, как
на остальных страницах. Реальные label styles на трёх экранах и в
Profile проверены во всех прежних browser-сценариях. V4.5 `de9b03b7` опубликована:
1489/11 local/clean exact-SHA gates и actual Core/wrapper delivery подтверждены.
Открыта свежая production-приёмка владельцем.

### Materials V4.3: приёмка исправленной группировки

**pending, P2: отдельная ручная проверка Materials, результат unknown.** Источник: владелец29ноября2026,
работа3.17.4.6. Исправление опубликовано, runtime24f7f019;1489/11 local/clean
GitHub, реальный Core/wrapper delivery проверены. На сохранённом Booth seat
все15 строк в группах, Furniture leg400ILS внутри Hardware688ILS, общий
Materials5335.48ILS сохранён. Все59 активных семейств покрыты независимо отC/I/A.

Проверить на этом Booth seat: Furniture leg в Hardware; одинаковые с Labor
названия/суммы/шрифт/caps/42px/стрелки/отступы; раскрытие, редактирование, Save
и сохранённые суммы при возврате. Other materials появляется только для реально
нетипизированных старых данных, плоского хвоста нет. Price Resolver остаётся
явно отложенным. Полная пользовательская приёмка не выводится из тестов.
[Доказательства](LABOR_V4_3_MATERIAL_GROUPS_2026_11_29.md#published-acceptance-correction).

### Каталожные цены для готовых зеркал и стекла

**pending owner acceptance, P1: каталожные закупки реализованы, опубликованы и технически проверены в Labor V5.3.** Существующая ссылка Estimation/Labor3.17.4.6 сохранена; новый номер работы не назначен. Владелец прямо подтвердил: Assumption остаётся в системе, A исключаем именно из закупки стекла/зеркал. Применять совместимые действующие каталожные цены по типу и толщине как цену готовой нарезанной/обработанной детали вместе с работами поставщика. Свою склейку коробов, монтаж зеркал и LED сохранять в Additional Assembly; повторно к закупке старые надбавки резки/полировки/handling не добавлять. Не подменять неизвестную цену нулём/A или несовместимым типом; при отсутствии источника цена требует уточнения.

[verified] Живой Israel Reference:108 стеклянных и24 зеркальных позиции. Примеры4mm: clear float180ILS/m², tempered317.33, silver mirror300;5mm mirror330. Это действующие модельные I-цены, исходный price_scope=material_only; выбранная владельцем полная цена готовой детали является правилом сметной модели, не доказательством включённых услуг в исходном прайсе. Исходную provenance не переписывать задним числом. В CI компании610 есть4mm clear195,6mm tempered365,4mm mirror250ILS/m², все material_only. Точный выбор C/I должен сохранять совместимость и действующие правила Resolver. Готовый supplier-specific offer найден только для5mm зеркала (Agan Barzel); он не доказывает цену4mm.

[verified] До V5.3 код обходил эти каталожные ставки: стандартное4mm стекло использует200ILS/m²+12ILS/п.м.+8ILS/деталь; обычное4mm зеркало без совпадающего supplier offer использует325ILS/m² с authority=assumption. В V5.3 эти формулы заменены совместимыми C/I ставками, ADA replay подтверждает новый результат. Это была отдельная ветка формул, а не потерянные каталожные цены. Покрытия/нормы22/16/22 и остальные A-fallbacks этим решением не меняются. Сохранить размеры/толщину, физические количества один раз, VAT, ручные edits и неизменность issued версий. [Контракт, ADA и каталожные receipts](GLASS_AND_MIRRORS_IL_SUPPLIER_COSTING_2026_11_17.md#owner-contract-update-1-december2026).

### Additional Assembly: сохранить час и нынешнюю единицу LED

**pending owner acceptance, P2: регрессия V5.3 проверена, контракт60min/текущие группы и ADA16ч сохранены.** Источник: прямое решение владельца1декабря2026. LED оставить по нынешним группам, в ADA5ч, альтернативу11ч по каждой выдвижной полке владелец отклонил. Для стеклянного короба60min включают подготовку, зачистку, раскладку, склейку и уборку. Часы зеркал/остальных деталей оставить по текущему механизму, без дополнительного разбиения LED/коробов на отдельные операции.

[verified] use_cases/additional_assembly.py уже применяет60min к glass_box_lid/mirror_glass/led_strip_run, dedup по role/owner/instance_ref, сохраняя scope_quantity. В saved ADA от1декабря (`run_90f81b08fbdb410d96ffefad53df8709`, company610):3 LED-зоны у зеркал и2 LED-группы по4 выдвижные полки дают5ч. Длины четырёх участков уже суммируются в одной led_strip_run с quantity1.8 коробов дают8ч,3 зеркала3ч. Additional Assembly16ч, сохранённые объекты2ч+14ч, ручных overrides в этом контроле нет. Это saved evidence/replay, не новая live owner-приёмка.

Отдельная электрика отменена, её работы входят в LED-час; существующие закупочные строки ленты/профиля/блоков питания сохранять. [Отмена самостоятельного блока](DONE_LOG.md#отменено-владельцем). Смену числа монтажных единиц, удвоение длины ленты при подсчёте труда или новый норматив не добавлять. Работа поставщика в цене готовой детали и наша сборка остаются разными составляющими. Аудио25ноября перечисляет операции, но не назначает им отдельные минуты; действующее решение60min не требует их изобретать. [Источник](LABOR_SOLID_WOOD_COATING_AUDIO_2026_11_25.md#3-связанные-темы-которые-также-нужно-сохранить).

### Проверить оставшиеся габариты Packing на Ada

**pending, P2.** Источник: сохранённый пользовательский прогон 25 ноября.
Для B02/B07/closure-A05 сначала разобрать свидетельство
`outputs/ada-labor-v2.15-owner-run-20261125/comparison-summary.json`.
Текущая неисправность V3.12 не подтверждена. Не выдумывать габариты или новые
нормы времени. [Свидетельство](LABOR_V2_15_OCR_ROLE_THRESHOLD_2026_11_25.md).

### Массив: изготовление и расширение покрытия одним пакетом

**deferred owner/live acceptance, P2; реализация Core Labor V5.2 и local/remote1653/11 проверены, работа3.17.4.9.** Владелец сообщил1декабря, что нет подходящего реального файла с явно заданным массивом, и перенёс эту приёмку. Триггер: любой реальный чертёж/ТЗ с однозначно указанной деталью из массива, не обязательно дубовая столешница2×1м. Текстовая правка распознавания ниже реализована и проверена в V5.3, реального файла для этих offline-контролей не требовалось. Вход Cloudflare не требуется для проверки функций.
Производство из сухой доски, готовый щит/готовая деталь/узкая доска, закупка м³, отдельные лак/масло и включённая обычная подготовка. Ориентир одной/двух столешниц 4.35/8.02 чел.-ч. Дополнительный тяжёлый ремонт без подтверждённых норм остаётся review/manual, не произвольной надбавкой. Новых Profile-настроек без подтверждённых норм не добавлять.
[Контракт, ограничения и текущая проверка](LABOR_V5_2_IMPLEMENTATION_2026_12_01.md).

**pending owner/live acceptance, P2, уточнение3.17.4.9: строгий допуск массива реализован и технически проверен в Labor V5.3.** Источник: владелец,1декабря2026. Массив включать только при явном указании материала в ТЗ/чертеже, связанном с конкретной деталью, либо отдельно доказанном однозначном визуальном признаке конструкции. Древесный рисунок/цвет/порода сами по себе не доказывают массив; для неподписанной древесной поверхности сохранять принятую основу из шпонированного MDF, не менять defaults остальных материалов/кухни.
[verified] До V5.3 чтение кода и живых алиасов выявило пробелы: «дубовая доска»/«дуб в массиве» не проходят строгий распознаватель; fallback общих family_aliases способен принять generic furniture panel за массив без этой проверки. Нужен один одинаковый evidence gate для Understanding, material_note и alias/material_hint веток; расширить однозначные формулировки и русские формы слова «массив», сохранить отрицания/шпон/имитации и refs/точную цитату. Исправлено и опубликовано в V5.3, подтверждено positive/negative controls и полными gate. Это та же работа, без нового номера.
Предложение агента: «натуральный/настоящий дуб» не считать достаточным признаком массива, поскольку шпон тоже натуральная древесина. Текущий visual-маршрут допускает solid только с literal source note; отдельный уверенный visual-only механизм ещё не реализован, правила его допуска требуют конкретных признаков, не confidence/текстуры. Каталожные алиасы закупки не сужать глобально без проверки их других потребителей. [Факты и предложение](LABOR_V5_2_IMPLEMENTATION_2026_12_01.md#solid-recognition-owner-clarification-and-current-gaps).

Источник: обсуждение/аудио владельца;1декабря2026 владелец выбрал массив текущей
задачей и запросил глубокое исследование, затем добавил цены дуба и других пород
в Израиле. Продукт универсальный для разных производств, не модель одного цеха.
Исходный сценарий, покупная сухая доска, без собственной сушки брёвен и
длительного хранения. Первоначально Part Coating оставлен действующим.
Последующим прямым указанием владелец включил новое покрытие массива
лаком/маслом и подготовку к нему в единый пакет с изготовлением массива.
Затем запросил анализ применимости существующих настроек MDF. Это явное
новое расширение scope, прежние ограничения касаются существующих рецептов,
не запрещают добавление массива.

**Актуальное решение владельца:** увеличить время текущего примера на
перерывы/рабочий темп/небольшие задержки, партия из двух столешниц около8чел.-ч.
Для этого выбран единый коэффициент1,25 к базовому человеческому труду
производства: одна4,35ч, две одной партией8,02ч. Все человеческие операции,
общие настройки, подготовки закладок и помощь получают запас один раз.
Покрытие/подготовка к нему и прочие действующие разделы не пересчитываются;
материал, физические драйверы, пассивная выдержка, ставки/начисления не меняются.
Ниже3,48/6,42ч являются исторической базой ДО запаса. Новое правило и расчёт
сохранены [в исследовании](LABOR_SOLID_WOOD_METRICS_RESEARCH_2026_12_01.md#плановый-запас-времени-по-решению-владельца).
Это плановое решение, не измеренный отраслевой норматив. Базовые ставкиV0,
детализация проходов и разделение общих/переменных затрат ещё не подтверждены.


**Текущий анализ покрытия:** [сравнение с MDF и конспектом](LABOR_SOLID_WOOD_METRICS_RESEARCH_2026_12_01.md#покрытие-массива-и-сравнение-с-mdf).
Конспект относит прозрачный массив к логике шпона, не MDF Raw под эмаль.
Рекомендация агента: переиспользовать базовые деревянные рецепты40мин/м²
для лака и35для масла, геометрию и механизм партии; дополнительную шпаклёвку/
повторный шлиф учитывать отдельно от обычной подготовки.40/35 уже полный цикл,
добавлять к ним весь шлиф/грунт/нанесение повторно нельзя. Число нанесений/
межслойные операции масла зависят от выбранной системы, не копируются из лака.
Дополнительные минуты и материал шпаклёвки конспект не задаёт. Требуется
согласовать их допуск и границу существующих расходников, базовую декомпозицию
при необходимости. Сравнение подтверждено owning code, аудио и техлистами
ADLER/Osmo/Rubio, перенос40/35 на массив принят к реализации последующим разрешением V5.2. Новые Profile-поля
не выбраны, производственный запас1,25 не переносится на покрытие автоматически.
При вводе покрытия массива две стадии остаются раздельными, один deployment
пакет не означает одну общую производственную/малярную партию.
Исторические ограничения и расчёты ниже сохраняют доказательства прежних шагов.



[Исследование1декабря](LABOR_SOLID_WOOD_METRICS_RESEARCH_2026_12_01.md): метрики
выхода по площади/толщине, закупочный м³, реальные проходы/закладки и активные
человеко-часы; готовый щит против изготовления из доски; отдельная выдержка.
Арифметика примера аудио и семи розничных пересчётов проверена. Публичные
израильские цены сохранены с исходной единицей, НДС и размером. Пересчитанные
₪/м³ готовых досок не являются оптовой котировкой нестроганой доски50мм.
Норма часов на м², единый выход материала и такая оптовая цена остаются unknown.
Следующий предложенный результат для согласования: одна столешница из доски,
две в одной партии и такая же деталь из покупного щита. Действующие ручные
корректировки, Part Coating, CNC и включённые услуги/расходы не начислять дважды.
Само исследование не утверждает базовые V0-нормы или runtime-изменения; позднейшее решение о запасе времени зафиксировано выше.

По прямому запросу владельца подготовлен
[числовой пример и сверка с аудио](LABOR_SOLID_WOOD_METRICS_RESEARCH_2026_12_01.md#пример-одной-дубовой-столешницы-по-запросу-владельца).
Геометрия условных11 заготовок2200×110×50мм и0,1331м³ проверена;3,5ч остаются
неподтверждённым кандидатом V0 с допущениями, приёмки нормы нет.
**Уточнённая владельцем граница:** только изготовление щита до передачи
в Part Coating. Покрытие И подготовка к покрытию остаются целиком в действующем
Part Coating. В производстве раскрой, подготовка досок/соединений, склейка,
калибровка геометрии/толщины, чистовой размер, кромки по спецификации и контроль.
Отсутствие малярной подготовки не является пропуском производства. Проверить
производственный маршрут/проходы, геометрию кромок и активный труд, без повторного
начисления V0 wood_sanding, входящего в подготовку покрытия.16ч аудио являются
ориентиром полного цикла с отделкой/командой, не целевыми часами производства.
Условная прежняя сверка с6,2613ч покрытия сохранена как история в исследовании,
не как состав текущего блока. Этот исторический аудит не назначал новых коэффициентов; позднейшее решение о запасе указано выше.

После прямого запроса владельца пересчитан [пример до передачи в покрытие](LABOR_SOLID_WOOD_METRICS_RESEARCH_2026_12_01.md#пересчёт-изготовления-до-передачи-в-покрытие):
прямые кромки208,595чел.-мин, около3,5ч; при отдельно заданном простом профиле
по6м периметра V0 добавляет20,9мин, всего около3,8ч. Материал0,1331м³ при
принятых11 заготовках. Арифметика проверена, времена остаются предварительными
V0/допущениями, не принятыми нормами. Подготовка к покрытию и покрытие не входят.

По следующему запросу владельца подготовлен [пример двух щитов и правило партии](LABOR_SOLID_WOOD_METRICS_RESEARCH_2026_12_01.md#две-столешницы-в-одной-партии-и-правило-масштабирования):
0,2662м³;385,19чел.-мин = 6,42ч вместо417,19мин для двух отдельных запусков.
Экономия32мин на четырёх общих станочных настройках, две закладки склейки
сохраняют настройку на каждую. Отбор/контроль20мин и калибровка25мин на щит
пока без разделения общей/переменной части и без дополнительной экономии.
Общее предложенное правило: настройки сессии + подготовки установок/закладок +
работы по физическим драйверам + активный труд помощников. Арифметика проверена;
базовые численные нормы, разделение составных оценок и runtime-реализация не утверждены; плановый запас указан выше.



[verified] Подробный источник сохранён:
[обе аудиозаписи25ноября](LABOR_SOLID_WOOD_COATING_AUDIO_2026_11_25.md#2-массив).
Сценарий сухой доски вм³, столешница2×1м×40мм из доски50мм. В разговоре варианты
закупки0.125/0.15м³, единый отход не выбран; чистовой объём0.08м³. Контрольные
16ч включают изготовление И отделку, повторное начисление покрытия запрещено.
Сутки в прессе являются выдержкой, не24ч активного труда. Открыто: закупочная
база, нормы собственно изготовления, масштабирование и партия для иных деталей.
Разбиение16ч полного цикла не является условием повторного обсуждения покрытия.
Не считать все исходные вопросы аудио актуально открытыми: более поздние
[решения покрытия](LABOR_COATING_RATES_AND_BATCH_RESEARCH_2026_11_25.md)
40/45/35чел.-мин/м², Q30/F4для лака/эмали, масло линейно, ЛКМ22/16/22₪/м²,
расходники10₪/м² и100₪/ч+существующие25% уже есть в use_cases/part_coating.py.
Операционные нормы массива открыты; расширение эффектов покрытия не выбрано.


### Уточнить границы изолированных превью предметов

**pending, P2.** Источник: наблюдения Ada. Сначала определить объём по сохранённым
случаям, где закреплённый box включает соседний вид. Не менять Naming и расчётные
доказательства, чтобы скрыть ограничение исходного листа.

## Источники цен и следующие продуктовые возможности

### Диагностика отказа фото прайса: ready без нормализованной цены

**3.17.4.18, pending owner acceptance P1: runtime-исправление импортаV5.14 восстановлено вV5.15 по прямой команде владельца; новый exact-SHA gate прошёл.** Номер проверен по remote mainf1eb6d4a/branchce86afa5 и записям, последний distinct objective3.17.4.17, .18 свободен, тот же block. Предыдущая итерация была только диагностической, текущая команда разрешает реализацию и публикацию.  Источник: владелец, скриншот16:41:15, IMAGE2026-10-05 19_04_58.jpg. Предыдущий запрет деплоя снят явной командой владельца наV5.14. [verified] Сообщение означает status=ready при normalized_price=0. agents/schemas/price_source_schema.py:guard_price_source_row_activation не проверяет положительную цену, затем validate_price_source_result отклоняет весь ответ. Локальный synthetic replay воспроизвёл ту же ошибку, существующий targeted test прошёл1/1. В batch каждый файл обрабатывается отдельно, ранее успешные файлы не откатываются; отказ на этой стадии предшествует записи каталожных цен данного файла. [unknown] Конкретная строка и причина нуля в реальном OCR/ответе агента не установлены, screenshot недостаточен. История проверена: запрет ready при normalized_price<=0 появился21сентября2026 (56a9aee4e), в последних релизах не менялся; причина появления такого ответа именно сейчас unknown. Дополнительная подтверждённая граница: существующий discard_price_source_non_candidates вызывается после run_price_source_agent, поэтому до него ошибка не доходит. Утверждённое решение: согласовать readiness до строгой валидации через существующие arithmetic/activation guards. Достоверные raw_price+conversion_factor пересчитываются детерминированно, без вывода цены из суммы строки; положительная исходная цена с недоказанной нормализацией идёт в существующий Review с причиной. Строка без положительной исходной цены не активируется и затем отбрасывается существующим non-candidate фильтром с сохранением счётчика и исходного файла. Остальные корректные строки файла продолжают импорт; UI показывает итоговые числа и понятную причину Review. Строгий валидатор остаётся последним предохранителем. Не добавлять широкие повторы AI или перехват всех schema errors. Проверить positive/zero/missing-price/conversion и mixed-file, unchanged prior files. Факт OCR/model причины именно этого фото ещё не доказан, отдельная проверка исходного результата требуется. Первоначальная диагностическая итерация не меняла приложение/цены и ничего не публиковала. В утверждённом продолженииV5.14 исправление опубликовано через обязательный gate, данные каталога не переписывались.

### Подключить настоящий Missing Objects / Search Again

**deferred, P2: явно отложено владельцем 1 декабря 2026.** Возврат только
по отдельному выбору после первых двух блоков V5.
[verified] `screens/file_review.py`, `_render_missing_object_search` выводит
статическую заглушку. Требуется согласованный рабочий сценарий второго поиска.

### Вручную проверить legacy XLS и Cancel извлечения

**deferred, P2.** Источник: владелец. Работа 3.17.2.12.
Одна загрузка старого XLS и реальная отмена во время извлечения на проде.
Парсер/отмена реализованы, MIME старого XLS присутствует. Не строить их заново
из-за отсутствия ручной приёмки.

### Обрабатывать скан PDF с несколькими счетами

**deferred, P2.** Источник: владелец. Работа 3.16.7.
Отдельный маршрут для нескольких invoice внутри скана. Обычный Price Sources
уже принят владельцем 9 октября; старые zero-ready-row записи его не переоткрывают.
[Существующий контракт](PRICE_LISTS_REBUILD_3_16_7.md).

### Версионируемая Construction Scenario Library и Staff Admin

**blocked, P1.** Источник: согласованное направление, работа 3.17.2.8.
Перед реализацией нужен контракт данных/Estimation: сценарии, материал, труд,
доказательства, редактор и аудит версий. Не придумывать SKU/цены/маршруты и не
пересчитывать старые результаты. [Архитектурный контекст](CNC_LASER_COSTING.md).

### Отдельный пилотный каталог Aluminium/PVC/glazing и Resolver

**deferred, P1.** Источник: владелец.
Основа: документы пилотных поставщиков и реальные расчёты. Отдельный результат,
не расширение семейств обычного мебельного металла по умолчанию.

## Производительность и интерфейс: отложено

### Дальнейшее ускорение переходов, reload и APPROVE

**pending, P2: прочее ускорение вне текущего исправления.** Приемлемая скорость V3.10/V3.11 больше не является доказательством текущего Approve. Владелец1декабря сообщил live регрессию; Approve/Back и их замеры повышены до P1 и включены в единственный план V5.4 выше. Здесь сохраняются только прочие отдельно выбираемые переходы/reload/Admin, без дублирования активного исхода. Admin имеет наименьший приоритет. Без постоянного heartbeat/слепого polling. [Замеры и ограничения](LABOR_V3_3_PERFORMANCE_AUDIT.md).

### Редкий таймаут Last Estimate после деплоя

**deferred, P2.** Источник: владелец. Условие возврата: новый воспроизводимый
случай с таймингами. Сохранённый 15-секундный сбой не считать устранённым или
поводом для слепого повторного запроса.

### Редкая надпись Loading/Updating в левом верхнем углу

**deferred, P3.** Источник: владелец. Точная поверхность unknown.
Вернуться при новом скриншоте/URL или другом воспроизводимом свидетельстве.

### Отдельные задержки Profile ready

**deferred, P2.** Источник: диагностические записи. Сохранить свидетеля разрыва
между server-ready и видимым завершением. До нового воспроизведения не менять
координацию готовности. Не смешивать с Last Estimate и неизвестной подложкой.

### Свести все правила UI в rule -> scenario -> gate

**deferred, P2.** Источник: рабочие правила владельца.
Триггер: владелец объявляет завершение этапа построения интерфейса. Текущий
обязательный release gate действует уже сейчас и не ослабляется.

### Повторная проверка навигации и сбор отчётов GitHub

[verified, P2 pending] Detection 15.4 ed5fcc3 reproduced the amount
font observation on candidate job 164175685419. All three were 16 px.
Local UI and same-commit retry 164178413570 passed without changing
the expected 18/18/26 px. Candidate gate 53021424954 and staging gate
53023265279 passed. Root cause of the intermittent observation remains
open. No change to styles, test or workflow.

[verified, P2 pending] Detection 14.10 run 52613241123. Calculation
job 162808732867 observed 16 px for all three amounts. The unchanged
local group and job 162812180640 passed. The gate downloaded failed
artifact 18183192965 instead of the successful same-name artifact
18182939614. Reproduced the stale report problem. Verify attempt
selection and the original intermittent font failure independently.
Clean candidate run 52615552247 and staging 52616828040 passed.

**P2, pending, related CI observation, 28 Dec 2026.** In [job 161670222650](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/52277738311/job/161670222650), the price button was initially disabled after a controlled save failure at objects_v2.mjs:539. Navigation passed unchanged on its next attempt. Objects V2 passed twice locally. Cause unknown. Inspect button readiness after a failed save if this recurs. No UI or contract changes approved.

**pending, P2, наблюдения по 11.17, изменения не согласованы.** [verified] На `c6627461` после переименования и Save Prices при активном этапе 3 кнопка Save Project ещё была недоступна (`objects_v2.mjs:775`). Два повтора навигации прошли без изменения кода. Причина первого сбоя неизвестна. Проверить согласованность момента подтверждения цен и готовности кнопки.
**pending, P2, предложение агента.** Проверить выбор отчёта актуальной попытки при повторе отдельных задач. [Повтор](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/49388502288/job/152014458856) загрузил успешный отчёт 16807244243, но [сборщик](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/49388502288/job/152017824074) получил предыдущий 16807992168. [Отдельный полный запуск](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/49392117292/job/152023513578) прошёл, однако GitHub отклонил продвижение SHA с двумя разными результатами обязательной проверки (GH013). Защита main сохраняется.

### Revoked session in auth_resume

**P2 pending, diagnosis only.** First observed in 13.4.3. GitHub job
162513140797 on 14.9 saw one data-auth-user marker alongside the
sign-in button after revocation at auth_resume.mjs:63. Test output
showed only the login text. The unchanged local test and GitHub job
162517546812 passed. In a local observation the marker disappeared
4 ms before the button mounted. Cause unknown. On recurrence, retain
a trace of marker visibility and session rejection in the failed run.
Preserve the assertion. No change to auth or the gate is approved.

### Устойчивость initial name assertion в CI

**pending, P2, предложение агента, не утверждённое изменение UI.** В Labor7.2.6 первая CI Navigation упала в checkLateProjectNaming на немедленном inputValue после Last Estimate: пусто вместо Object1. Сохранённые screenshot/state уже показывают правильное имя; clean local полный gate и один неизменённый CI retry прошли. [likely] Assertion/render race, product root cause ещё не доказана. Outcome предложения: синхронизировать проверку с существующим завершением перехода, сохранив строгую проверку имени, фокуса, цены и one terminal read; без произвольных sleep, ослабления deadlines или mask real UI latency. Повторять текущий релиз ради этого не требуется. Исходная ошибка и hash artifact сохранены в [протоколе7.2.6](LABOR_V7_2_6_BLOCK_SOURCES_2026_12_09.md).

### UI release gate reliability

[P2, agent observation, deferred until recurrence] Detection 16.3, 9178291.
[Profile job 164688725401](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/53182302105/job/164688725401)
timed out at profile_save.mjs:197 waiting for Saved after Add Worker.
Local Profile and the failed-job retry in run 53182302105 passed with
unchanged timeouts. Capture the write, rerun and visible acknowledgement
on recurrence. The cause is unknown. Keep this distinct from Profile ready.

[P2, agent observation, deferred until recurrence] On Detection 15.0,
GitHub job 163667351848 timed out waiting for a new tab after Ctrl-click
on APPROVE. The fixture journal showed zero approval writes. The same
test passed twice locally and on a GitHub retry with the same commit,
assertions and timeout. If repeated, capture the tab event and target
readiness before changing the test or interaction. Cause unknown.

### Разобрать отдельную legacy Workers Builds интеграцию

[Verified, deferred] Detection 16.4, 288a9e0. Legacy Workers failure IDs
164979945237, 164983806692. Pages QA and Railway QA served the tested commit.
See the [release receipt](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-4/release.json).

[Verified, deferred] Detection 16.3, 9178291. Legacy Workers failure IDs
164692941988, 164688628874. QA Pages 164693461904 and Railway QA 9010244283 succeeded.
No changes to Workers or remote enforcement. See the [route samples](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-3/release.json).

[verified, deferred] Detection 15.4 ed5fcc3. Legacy Workers candidate
check 164175431600 failed. Pages QA 164182262969, Railway QA
8991748441, public revision, health and sign-in succeeded.

[verified] Detection 15.0 at 4ff68003. Legacy Workers checks
163642005554 and 163673801986 failed. Cloudflare Pages QA 163674945931
and Railway QA deployment 8973151823 succeeded. Investigation remains deferred.

[verified] Detection 14.13 at 809014ae. Legacy Workers checks 163291188018 and 163296282066 failed. Pages QA and Railway QA succeeded. Investigation remains deferred.

[verified] Detection 14.12. Legacy Workers failed on 236d7888 in 163201062461 and 163205382092. Pages QA and Railway QA succeeded. Investigation remains deferred.

[verified] Detection 14.11. Legacy Workers failure on cd80afad in 162884493375, 162888130138. Pages QA and Railway QA succeeded. The existing investigation remains deferred.

[verified] Detection 14.10 check 162821025762 failed on 165cf7d7.
Cloudflare Pages and Railway QA deployed the verified release.

**deferred, P2.** Причина unknown, отдельная интеграция вне утверждённого scope.
[Verified, Detection 14.9] Workers checks 162513263965 and 162521830525
failed. GitHub linked build 59330ad1-b3ec-4eff-9523-12b1e42d8218 with no
annotations. Pages QA 162523085891 and Railway QA 8931779024 succeeded.
[Verified, Detection 14.1] Workers Builds check 161726353654 failed on
45766b6. GitHub reported zero annotations and a link to build
6cb72909-6da8-455e-947e-ca50e002b192. The separate Cloudflare Pages check
161726475986 passed. The staging push repeated the legacy failure in
161732328534. The Pages QA check and actual deployment succeeded.
Legacy integration remains deferred.
[Verified, Detection 14] Workers Builds: costerly-app check 161676627829 failed on 11d90d8. No GitHub annotations, just a provider link. Cloudflare Pages QA, Railway QA, both release gates and the staging route succeeded. Keep separate from the QA delivery. Cause unknown.
V5.18 check145011185914 completed/failure; output снова только external build link. UI gate и фактическая доставка V5.18 проверены отдельно; underlying cause unknown.
V5.17 candidate check144926852817 completed/failure; output только ссылается на внешний build. UI gate1932/11, Pages, Railway и actual Core/wrapper parity verified. Причина unknown, отложенная интеграция не исправлялась.
V4.11: latest check142548329875 completed/failure (build133793b9-e2d0-4671-9460-a3a6e3b1bf64).
Pages142545913918 и обязательный UI gate142544847305 success. Production09:46:35UTC:
Core/meta/executed wrapper/versionV4.11, блокировка/reload/handoff проверены отдельно.
Ошибка не объявлена исправленной и не подменяет успешную фактическую доставку.
Чтение финального статуса один раз прервалось сетевым timeout, короткий повтор
подтвердил terminal failure. Инфраструктура не менялась, новый деплой не запускался.

V4.9:142471893321 completed/failure; Pages142470174595/UI gate success, actual
Core/executed wrapper confirmed. Это прежняя deferred интеграция, не новый scope.

V4.7: check142030277262 completed/failure; V4.8:142069818264 failure. Pages и UI gate success, actual
Core/wrapper V4.7 подтверждены отдельно. Причина legacy Workers unknown,
отложенная починка не входила в откат интерфейса.

V4.6: check141839926827 completed/failure, output содержит только ссылку на
Cloudflare build15a61cb0-7800-432c-abd5-739e6ebee0cf, annotations0. UI gate и
Pages success, actual Core/wrapperV4.6 подтверждены отдельно. Причина unknown,
отложенная починка не входила в согласованную CI-оптимизацию.

V4.5: Отдельный legacy Workers check141798854321 имеет статус completed/failure; прежняя отложенная интеграция не объявлена исправленной. Actual Core/wrapper V4.5 подтверждены независимо.

V4.4: наблюдаемый Workers check141744497480 failure, output даёт только ссылку
на Cloudflare builda937458b-d9fd-448b-9c73-25f085e642d5, annotations0. UI gate
141742591978 и Pages success; actual Core/wrapper V4.4 подтверждены. Причина
Workers не установлена, отдельная починка остаётся deferred и не начиналась.

V4.3: Workers check141403347824 failure, output содержит только ссылку на build,
annotations0; причина из GitHub не доступна. Pages141402033869 и UI gate
141401964770 success. После push main отдельный Workers build может получить
новый статус; фактическая доставка4.3 подтверждена независимо. Починка не начата.

**deferred, P2.** Источник: технический хвост.
Успешные Core/Railway/Pages не доказывают исправление Workers Builds.
[verified] Detection 13.2.2 staging, 26 Dec. The existing separate Workers
check failed on e25437d (160556125377) and its parent (160522359088).
GitHub supplied a build link and no diagnostic annotations. The cause is
unknown. QA Pages, Railway QA and both release checks passed. Still deferred.
[verified] Detection 14.2 staging `bafa817`, 28 Dec 2026. Separate
Workers check 161815222204 failed, build d74dfb19-c568-44a5-a138-a7fd10d07fa8.
No diagnostic text or annotations. Same symptom as 14.1. Both Pages
checks, Railway QA and both required gates passed. Repair remains deferred.
[verified] On Detection 13.3 `cc01d79`, the separate costerly-app
Workers checks 160587284865 and 160591719577 also failed without
annotations. QA Pages, Railway QA and both release gates succeeded.
Cause unknown. Independent Workers investigation remains deferred.
[verified] Detection 13.3.1 `18d2e63`, checks 160620081449 and 160625249039
failed without annotations. QA Pages, Railway QA, both gates and public
staging revision checks passed. The separate Workers issue remains deferred.
[verified] Detection 13.4 `19d1f33`, 26 Dec. Workers Builds checks
160739674733 and 160744878124 failed with zero annotations. Cause
unknown. QA Pages, Railway QA, both release gates and the live staging
revision checks passed independently. Workers repair remains deferred.
[verified] Detection 13.4.3, 7077c84, 27 Dec. Separate Workers check
161051817929 failed with zero annotations. Pages, Railway QA, both
gates and public staging route passed. Workers repair stays deferred.
[verified] Detection 13.4.2, 07e10d7, 26 Dec. Separate legacy Workers
checks 160850808916 and 160853339579 failed with zero annotations.
Both Pages checks, Railway QA, live routes and GitHub gates passed.
Cause remains unknown. Investigation remains deferred.
[verified] При сверке 29 ноября 09:14UTC check141285530480 для638ab00e завершён
failure, Pages и UI gate success. Для кандидата V4.1 dbaf688e также
Workers check141311856141 failure при успешных Pages/UI gate; подробная причина
по GitHub output недоступна, новую починку не начинали. Причина Workers не исследовалась; статус
остаётся deferred, новая починка не начата.

УточнениеV4.2: независимый Workers check141363471924 снова failure,
Pages141362759394 success. Это прежняя отложенная задача.
V4.2: Workers check141337440292 снова failure, Cloudflare Pages141336763272
success, Core/Railway deployment8144699269 success; фактические Core/wrapper4.2
совпадают. GitHub output даёт ссылку на Cloudflare build, без причины ошибки.
Отдельная починка не начата, существующий deferred-статус сохраняется.

### Унифицировать старые Profile feedback/error состояния

**deferred, P3.** Источник: старый запрос. Новый объём не согласован.
Сохранить принятую геометрию и APPROVED; не добавлять незапрошенные уведомления.

### Уточнить представление AI Confidence

**deferred, P3.** Источник: старый запрос. Требует отдельного решения интерфейса.

## Исторические результаты: статус нужно сверить перед планированием

Это не список подтверждённых текущих дефектов и не разрешение на аудит всего
репозитория. Сначала сверять конкретный исход/приёмку с новым запросом или
доступным свидетельством. Исходные номера и доказательства сохранены
[в журнале до разделения](LEGACY_WORK_JOURNAL_2026_11_29.md#source-todo).

| Отдельный результат | Статус | Приоритет | Что не подтверждено |
|---|---|---|---|
| Повторяемость Detection/Parts, Ada/Floor06, принадлежность и размеры | unknown | P2 | Какие старые случаи остаются открыты после поздних релизов |
| Покрытие stock-thickness/цен/каталогов | unknown | P2 | Остаточный объём, не уже внедрённые foundation этапы |
| Старые Resolver/CNC/Laser foundation хвосты | unknown | P2 | Приёмка отдельных результатов, а не наличие всего механизма |
| Ручная приёмка загрузки логотипа PNG/PDF | unknown | P2 | Отдельный старый пользовательский сценарий |
| Старые worker -> Pricing Cost/Profile переходы | unknown | P2 | Ручная приёмка конкретных старых свидетелей; нового сбоя нет |
| Локальный белый ADA-мокап | unknown | P3 | Приёмка отдельного локального артефакта; генератор КП принят позднее |

Неутверждённые предложения агента и отменённые варианты сохранены как история,
не превращены в требования. Постоянный auth heartbeat отменён владельцем.
Выполненные задачи и отменённые варианты не занимают активную очередь.


## Локализация и пилоты

### Израильская версия интерфейса для следующих пилотов

**deferred, P2, предложение владельца3декабря2026, без номера работы.** Владелец считает, что для следующих израильских пилотов, вероятно, понадобится израильская версия продукта. Это отдельная будущая локализация, не разрешение сейчас менять язык/RTL всего приложения вV5.8. Текущая утверждённая подпись MFC / LDSP остаётся в английском интерфейсе. Триггер: явная подготовка следующего израильского пилота и согласование языка, терминологии и объёма локализации. Новый блок/внедрение начать только после подтверждения.
