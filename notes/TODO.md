# ToDo: незавершённые задачи

Единственный актуальный бэклог. Обновлён5декабря2026.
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

### Labor V5.16, системные требования Estimation

**3.17.4.24, pending P1, реализация опубликована, owner-приёмка pending:** широкий версионный ивритский manufacturing reference, варианты/сокращения/контекст/неоднозначность; неизвестные термины не отбрасывать. Источник: прямой запрос владельца. Не обещать исчерпывающий словарь языка.

**3.17.4.25, pending P1, реализация опубликована, owner-приёмка pending, depends .24:** передача полного OCR и source-bound требований в Understanding и Parts без keyword allowlist. Материал/покрытие/декор/количество/операция/исключение различаются, каждое требование имеет область действия и disposition.

**3.17.4.26, pending P1, реализация опубликована, owner-приёмка pending:** Geometry: общие классы размерной нотации, засечки и стрелки, независимость от толщины пера; единицы/координаты/источник сохраняются, недоказанные размеры не становятся source facts.

**3.17.4.27, pending P1, реализация опубликована, owner-приёмка pending, depends .25/.26:** Composer/Parts Check применяет доказанные требования к соответствующим узлам/ролям, сохраняет конфликты и отдельно маркирует версионные construction assumptions. Не менять коммерческую identity Detection, ручные данные или immutable issued snapshots.

Продолжение 3.17.4.27, кандидат Labor 6.7. На сохранённом Furniture (run_4f3f8d887540485a8f702f08fa6586d9) перепроверка дублировала полку и сбрасывала привязку дубового щита, паза и LED. Приёмка: перепроверка сохраняет ранее привязанные физические детали, поверхности, крепление и известные размеры. Корректное уточнение недостающего размера принимается. Публикация только после GitHub и сигнала владельца. Отложено по решению владельца: обработка перехода File Review → Calculation без полного Detection evidence после таймаута OCR, отдельный сбой 6.6 (run_6d45d0dd4a014dac94e73004482f5aad).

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
   Focus очищает любое прежнее значение в Project/Partner/Client. Пустой blur
   или Escape восстанавливает его, без сохранения пустого имени/Unknown взамен.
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

### Разобрать отдельную legacy Workers Builds интеграцию

**deferred, P2.** Причина unknown, отдельная интеграция вне утверждённого scope.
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
