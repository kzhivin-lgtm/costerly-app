# Ada: три свежих объединения вместо двух предметов

[verified] Критерий владельца не выполнен: все три свежих Detection для Adda_2.pdf сохранили один предмет вместо двух. Подтверждена причинная цепочка ошибочного маршрута, не потеря страниц. Runtime в этой диагностике не менялся, новых provider calls и production writes нет. Ранее остановленные локальные изменения Estimation сохранены, к этому выводу не относятся.

## Сопоставление с тем же исходником

PDF SHA256 во всех четырёх сравниваемых запусках: `09dc963c8b7c9aa341085ae4dbc1bbd31be606ad9f94c95136ecdc646183d4b3`.

| Прогон | Иерусалим | OCR,с | Detection,с | Страницы | Сохранённые предметы |
| --- | --- | ---: | ---: | ---: | ---: |
| run_bc2504bae62b49c0b061ed7e4604c609 |9декабря17:19:09|15.442|27.856|4/4|1|
| run_8963d50319cb40d78ce0d792c29ee74a |9декабря17:20:22|4.793|33.585|4/4|1|
| run_22cbd731fba2412a9cefc16f25239be6 |9декабря17:21:19|4.457|27.296|4/4|1|
| run_efa19b09a78c40a195baf541bd38b23d |3декабря17:21:08|3.287|46.643|4/4|2|

В свежих трёх все4OCR HTTPстраницы succeeded с первой попытки; retries/timeouts отсутствуют, failed usage events отсутствуют, semantic rejected=[] и dimension_inventory_error=null. Discovery сохраняет8/8/9видов. Старый успешный результат: Sideboard и Corner display cabinet, по4вида в каждой независимой группе.

## Самое раннее подтверждённое различие

В старом OCR `profile` является строкой `evidence`. В свежих трёх это словарь описания последней PDFстраницы: page_number4, representation=mixed, native metrics и т.д.

Owning source `agents/ocr_rendering.py::run_mistral_document_evidence_ocr`:

1. Строка471 задаёт `profile = OCR_PROFILE_ANNOTATED_PAGE ...`.
2. Строка758 использует то же имя в `for profile in native_inspection.get("page_profiles")`.
3. Строка776 сохраняет уже перезаписанный словарь как `result["profile"]`.

Git diff/blame показывает регрессию в `12f1d2d4e635d580f998649f3262be5db1aad6e9`, Labor7.1.4 от7декабря: новый строковый режим и возврат `"profile": profile` пересеклись со старым именем переменной цикла. Ранее возврат использовал неизменяемую константу. В authoritative TODO это уже было отмечено P1pending, но влияние на Ada тогда не было подтверждено.

`agents/detection_view_text.py::plain_ocr_routing_package` отделяет новые image annotations от прежних сигналов выбора маршрута только при `profile == "annotated_page_evidence"`. Словарь этому условию не соответствует. Полный OCR с аннотациями должен оставаться доступным следующим стадиям; нормализация требуется только для входа маршрутизатора, не удаление прочитанных фактов.

У старого/ожидаемого routing-входа21source facts. Новые69аннотированных literal_items дают90. Число native graphic anchors везде210. Действующая `_ada_scope_scout_bypass_reason` сохраняет защитный Adaмаршрут при `210 > facts_count * 4`: для21условие верно, для90ложно. Никаких ошибок ID или потери страниц для этой смены не требуется.

## Дальнейшая цепочка

1. Защита `v6_29_sparse_native_graphics_preserve_ada` не срабатывает.
2. Запускается короткий Scope Scout на Haiku. Во всех трёх он ошибочно трактует два изделия как одну связанную мебельную композицию, `single_assembly_candidate`.
3. Маршрут становится `assembly_set`, вместо прежнего `ada_sparse_multi_object` с Sonnet Membership.
4. Внутренняя группировка не восстанавливает правильные две семьи видов, остаются8промежуточных объектов.
5. `_compile_confirmed_assembly_set_registry` с `assembly_set_candidate` принудительно собирает все8в один document-wide object. Аудит содержит `applied=true`, `reason=confirmed_scope_compiled_to_one_document_assembly`, все4страницы и8/9видов сохранены.

В отдельных свежих Membershipответах одинаковые слова «зеркало», «открытая полка», «ящики» приняты как доказательство единства двух разных изделий. Это дополнительный слабый вывод на неверной ветке. Важно: простое отключение последнего компилятора даст промежуточное разбиение примерно на8, а не доказанные2предмета. Earliest supported repair является восстановлением правильного routing-входа, не принудительным числом2 и не исключением по имени PDF.

## Контроль одного фактора

На каждом из трёх сохранённых полных OCRпакетов изменено только поле `profile` в памяти, со словаря на предназначенную строку. Вызваны реальные `plain_ocr_routing_package`, `build_detection_page_evidence_inventory`, `assess_detection_source_capability`, `classify_detection_document`, `_ada_scope_scout_bypass_reason`.

| Вариант | routing source facts | native anchors | Защита Ada |
| --- | ---: | ---: | --- |
|Фактический словарьprofile|90|210|не срабатывает|
|Только исправленная строкаprofile|21|210|срабатывает|

Результат одинаковый3/3. Старый пакет на том же текущем коде даёт21/210 и ту же защиту. Это подтверждение причинности переключения маршрута, не новый модельный результат с двумя предметами. Fresh Membership и полное end-to-end получение2после будущего исправления пока unknown.

Доказательства: `/private/tmp/labor724-ada-detection-audit/evidence.json`, `recent.json`, `diagnose_routing.py`, `routing-profile-control.json`. Все запросы к Supabase были GET по company080; провайдерные ответы повторно не запрашивались.

## Следующий рекомендуемый узкий шаг

Исправить конфликт имён режима OCR и page profile в существующей сборке. Добавить интеграционный контроль настоящей PDFсборки с непустыми page_profiles, чтобы строковый режим дошёл до маршрутизатора, routingфакты не включили добавленные image annotations, а полный evidence для Detection сохранил все90фактов. Проверить Ada, Furniture и HSL на отсутствие непредусмотренной смены маршрута, затем отдельно подтвердить2предмета на fresh Ada. Порог24/4, схема ID, правила объединения и модели этим диагнозом не предлагаются к произвольной перекалибровке. Публикация и реализация пока не выполнялись.

## Последующее разрешение и локальное исправление роутера

[verified] Владелец прямо разрешил исправить роутер и проверить все существующие сценарии, отдельно указав Page23. Узкое исправление выполнено локально. Режим OCR хранится в `ocr_profile`, описание страницы в `page_profile`; во все reader requests и итоговый PDFпакет передаётся строковый режим. Изменений порогов, моделей, контрактов ID, правил физического объединения или обработки полного evidence нет. Более ранние остановленные изменения геометрии остаются отдельными локальными правками и в этот outcome не включены. Новый номер релиза/деплой не назначался.

Новый regression test проходит через настоящую PDFсборку с HTTPMockTransport, несколькими страницами и непустыми native page_profiles. До исправления два варианта падают на словаре вместо строки, два без профилей проходят. После исправления все4проходят, включая обычный/annotated режим, полное сохранение literal_items и защиту Page23маршрута после отделения routing evidence. Reader/native inspection являются контролируемыми границами, внешние запросы не отправляются.

### Матрица маршрутов

Реальная OCRсборка повторена с сохранёнными reader/native/coordinate результатами, без повторного распознавания или рендера источников. Входные байты рендера в этой проверке являются stub, это не новый source-grounded OCR. Во всех10случаях полные факты и все image annotations сохранены, правильная строка режима дошла до фактического классификатора.

| Контроль | Проверенный результат |
| --- | --- |
|3свежих проблемныхAda|21routingfact вместо90, возвращена v6_29защита, SonnetMembership, без ScopeScout|
|Старый успешныйAda|Тот же21fact и защищённый маршрут|
|Page23, сохранённый OCR|Отдельный page23_native_graphic_pack, Haiku|
|Page23 +24добавленных контрольныхannotations|Полные24сохранены; routingостаётся14facts и page23_native_graphic_pack|
|HSL06,15страниц|ordinary_object_set, Haiku, категория прежняя|
|HSL07,11страниц|ordinary_object_set, Haiku, категория прежняя|
|Furniture1|ПредварительныйAda-risk маршрут и отсутствие bypass прежние; последующий ScopeScout не запрашивался заново|
|Furniture2|ordinary_object_set, Haiku, категория прежняя|

Отдельно полный product-entrypoint replay Page23 с сохранённым provider response сохранил3предмета, точное содержимое detected_objects и run metadata совпало с защищённым эталоном. Внешняя модель не вызывалась. Результат в `page23-full-replay.json`.

Focused135tests прошли (OCR/renderer, classifier, registry evidence, source capability, view text). Они покрывают ordinary, Ada, Page23, source-degraded visual, assembly-set scope scout и explicit-model override. Mandatory Python2365passed+6subtests за35.24с. После усиления Page23assertion те же4PDFintegrationcases прошли отдельно. Diffcheck прошёл.

Доказательства: `/private/tmp/labor724-ada-detection-audit/router-matrix.json`, `router-focused-tests.log`, `page23-full-replay.json`; `/private/tmp/labor724-router-verification/gate-report.json` и `unit.log`. Свежие модельные2Ada и физическая полнота HSL не подтверждены этой маршрутизацией. Browser/UI и production rollout не выполнялись. Требуется свежий Adaконтроль после публикации, старые immutable OCRпакеты не переписывать.
