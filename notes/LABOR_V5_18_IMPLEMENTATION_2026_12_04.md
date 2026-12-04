# Labor V5.18,4декабря2026

Статус: тестовый выпуск технически опубликован, owner-приёмка pending. Полный принятый продуктовый checkpoint:Labor V5.4. Технический rollback:Labor V5.17,bcc586418e3c5e7886dfca9a069c9f7d72ade992, tag`labor-v5.17-before-v5.18`. Предыдущий owner-run audit сохранён в [отчёте](LABOR_V5_17_OWNER_RUN_AUDIT_2026_12_04.md).

## Состав и номера

-3.17.4.6: быстрый ручной rename File Review→Project и `Project: Название`. Снимок плана принимает последнее native значение до навигации, без IO на Continue. Fresh estimation сохраняет его до immutable input. Saved estimate отправляет name-only batch в существующий RFQ executor. Completion читается существующим scoped fragment, прекращается после terminal. CAS повтор того же принятого имени идемпотентен. Late Naming не заменяет pending manual draft. Tenant/run проверяются, деньги и issued history не переписываются.

-.25-.27: физическая полка и составные столешницы остаются внутри одного Detection-locked commercial object. Native contour/context и физическая поверхность больше не являются одной сущностью. Каждая поверхность получает проверенную собственную область в принадлежащем объекту виде, contextual observations могут использоваться совместно без повторного материала. Сохраняются source quotes, размерные якоря, coordinate frame и проверки принадлежности.

-Один corrective-проход только при отвергнутой привязке, недостающей обязательной роли или неизвестных размерах. Валидные независимо измеренные компоненты защищены. Уточнение рамки не добавляет старую неопределённую поверхность повторно. Ошибка отдельного компонента не уничтожает валидных соседей. Неопределённая распознанная полка остаётся физической review-required позицией, без выдуманной геометрии и стоимости. Bare image number принимает общую единицу только при минимум2независимых согласованных якорях этого же вида/объекта.

-3.17.4.30: unstated Israeli panel fallback=Plywood17mm, готовая двухсторонняя ламинация. Новый существующий editor variant`laminated_plywood` сохраняет прежние6вариантов, включая явно сырую фанеру под лак/масло. Готовая поверхность не получает дополнительные покрытия/часы покраски. Кромление сохраняется по provisional PVC-норме. Явные source stock/thickness, manual choices, veneer и backing5mm не заменяются.

-Company/Israel candidates для laminate должны иметь доказанную поверхность. Сырые и ламинированные требования одной толщины разделены существующим purchase_variant механизмом, без смены глобального thickness Pricing Key. Общий renderer даёт`Laminated plywood 17 mm two-sided`.

-Точная транзакционная миграция`db/sql/2026_12_04_labor_v5_18_laminated_plywood_default.sql`:SKU93990486/offer36e23c6e,110ILS/лист2440×1220,exVAT. Переиспользуется laminated17reference c29f41cb и default2f9d724a. Diamond остаётся в raw/provenance, декор не участвует в ключе/подборе/цене ассортиментной позиции. Ошибочный candidate-brand снимается; производителя не выдумывать. Узкое правило1*/2* в существующей нормализации новых прайсов предотвращает повторную потерю surface-факта; количество/размеры не считаются сторонами, конфликт сгалуй использует Needs Review. Raw supplier descriptions, offer price, raw17reference и все issued project_versions сохраняются. Scoped raw17default260c4939-3a3d-5c45-a205-324e2c03b3b3 с applicability surface=raw удерживает прежний default для явно выбранной сырой фанеры; к unspecified stock он не применяется.

## Проверка и границы

[verified] Последний owner-run7174eca9... replay: полка1900×200мм, worktop surfaces1900×460 и1110×360мм. Свежий полный Parts Check на furniture_corr.pdf:53part rows, отдельная полка с теми же длиной/глубиной, source-component audit bound, одна correction. Thickness30mm является construction stock assumption, не доказательством напечатанной толщины. Source-specified butcher сохранён для полки и обеих поверхностей, без подмены на plywood fallback.

[verified] Свежие furniture_corr,Lev2,Adda завершают Parts Check. Final controls replay сохраняет свежие Lev2/Adda Parts reports целиком. Для furniture final-code live source-component pass использует неизменённые свежие upstream ответы, возвращает53part rows, полку1900×200 и обе поверхности worktop; binding bound, corrective calls0. Число1900mm вместо190cm принимается только при точном равенстве физического значения исходной цитате/якорю. Геометрию и единицы без доказательства runtime не выдумывает. Первая invalid-binding попытка и промежуточные failedreplay сохранены в evidence, не являются checkpoints. Запросы распознавания unchanged, corrective request уточнён, поэтому общий final-code replay не объявляется полным byte-exact replay всех API-запросов. Отдельный final-code live component pass подтверждён receipt fresh-components-receipt.json. Ранее один свежий corrective оставался partial из-за46cm/460mm, исправлена точная проверка единиц; старый partial receipt не используется как успешная проверка.

[verified] Согласованная catalog migration дважды проверена в реальной DB-транзакции с rollback. Canonical loader и Material Engine выбирают110ILS из Company Catalog080 и из Israel Reference при отсутствии private offer. Неподходящая поверхность исключается, protected offer/raw reference/issued history hashes совпали. Dry run не менял production data.

[verified] Локальный полный канонический cost на read-only сохранённых company settings,без сети/persist:materials4475.16,labor1046.03,net6130.41,total7233.88. partial=true, это не полностью принятый эталон сметы. Calculation и свежая модельная вариативность оцениваются отдельно от починки утраты полки.

[verified] `furniture_2_corr.pdf` на старом Detection packetrun241006... остаётся известным blocker3.17.4.20. Ошибка`unique elevation IDs are required` возникает также при ПУСТОМ наборе фасадов у одного старого commercial object, не обязательно при дубликатахID. Такой же сбой есть в evidenceV5.16. Три соответствующих planner/pipeline файла идентичны V5.17, новый source-component binder до сбоя не вызывается. Файл не объявлен проходящим control и grouping не подменён вручную.

[verified] Свежий Adda содержит11unresolved material requirements, в том числе mirror quotes. Completion Parts Check не означает полный priced BOM. Ни это, ни качество всех source requirements/R20/единиц/сложных объектов не объявляется принятым владельцем.

[Исследование Twin17 и правило интерпретации](MATERIAL_TWIN_17_RESEARCH_2026_12_04.md). Scope защищает существующие rounding/shared allocation/Labor/pricing/history/auth/navigation. Remote exact-SHA UI gate, официальный artifact, Railway title/Core/wrapper и живой public probe обязательны перед delivery.

## Evidence

Handoff root:`/Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.18`.
Ключевые файлы:owner-replay-v4-receipt.json,fresh-matrix-receipt.json,
final-replay-receipt.json,fresh-final-correction-receipt.json,catalog-dry-run.json,
local-release/gate-report.json. Публикационный receipt добавляется после delivery.

[verified] Source→taxonomy→Company Catalog normalized key совпал с ключом миграции. 472целевые проверки прошли. Прямой fast Continue браузерный тест подтвердил Project имя. Диагностический trace при reopen доказал: canonical/Python имя сохранено, но native widget без session persistence передавал default пустую строку без setValue. Добавлено штатное persist_state=session для Object name, без новых таймеров/запросов. Изолированные неизменённые browser сценарии fast Continue→Project→File Review и late Naming с активной ценой/focus прошли. После сценариев тестовый сервер потребовал forced cleanup, поэтому отдельный probe process не объявлен полным gate. Полный11suite gate после правки обязателен.

## Проверенная публикация

[verified] Runtime `5b0c7c069d8b925ced9887a840b34f7c08a3ec3d`, build `labor-v5.18-b20261204103312-names-components-laminated-plywood`. Local1980Python/6subtests и все11browser suites passed (675.309s). Clean exact-SHA GitHub1980Python/11browser/4shards passed (287.142s). [UI gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47323714344/job/145012112019). Official artifact15836466557, SHA256 `6ae74c9562d37a57cd7b7f202e25c2ca2cfba9f274087216d46c0e50f9407f68`, CRC/shard hashes/reaggregation verified. Strict main/no-bypass protected publisher passed. Railway ACTIVE `467409f2-ef10-402a-ba4c-45b5178c2971`, title `Labor V5.18: review names, source components and laminated plywood`. Actual Core/meta/executed wrapper/version.json/reload/secondary-tab/zero-Core-before-grant/handoff passed 2026-12-04T11:26:05.546Z. Точная каталожная миграция committed и независимо перечитана: Company080 и Israel Reference, Laminated plywood17mm two-sided,110ILS/лист2440×1220 exVAT. Исходная private offer цена/raw17reference/issued history не переписаны. Technical rollback:remote tag labor-v5.17-before-v5.18 -> bcc58641 и сохранённые каталожные before evidence; полный принятый продуктовый checkpointV5.4 сохранён. Owner acceptance тестового выпуска и полная точность Estimation pending.

Приёмка ограничена утверждённым scope: свежая source-component привязка сохраняет полку1900×200 и обе поверхности столешницы. furniture_2_corr остаётся upstream blocker3.17.4.20; Adda11unresolved quotes и общий partial BOM не объявлены исправленными. Настоящий браузерный UI fixture проверяет authenticated CompanyAccess path, публичная доставка проверяет реальный production runtime; owner pilot-account повторный rename остаётся pending.

Отдельная legacy Workers Builds: costerly-app проверка вновь failed; API output содержит только external build link, причина unknown. Обязательный UI gate, Pages, Railway и фактическая доставка проверены независимо. Существующий deferred item не закрыт.
