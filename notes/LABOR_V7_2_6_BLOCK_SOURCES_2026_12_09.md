# Labor 7.2.6: Align Labelled and Geometric Block Sources

Работа3.17.4.43. Владелец разрешил ремонт общего блока Estimation для совместного использования геометрии и выносок, затем попросил правильный номер деплоя. Номер следует за опубликованным Labor7.2.5; Detection9.1 сохраняется как версия классификации, старая отдельная серия Estimation9.x не перенумеровывается.

## Исходная точка и причина

Защищённая исходная точка runtime cf549469, records17f8b33d, immutable [checkpoint](DETECTION_V9_1_PRODUCTION_CHECKPOINT_2026_12_09.md). Native-labelled planner создаёт кодом appearances=viewID→contourIDs, orthographic planner создаёт список viewID/bbox. Оба используют семантические роли и геометрию, это не переключатель «подписи или геометрия». В Labor7.2.3 общий finalize_surface_dimensions стал ожидать только список и искать корпус даже для полностью измеренной внешней полки. Сохранённая Ada-входная цепочка воспроизводит TypeError на этом обходе. Детали и границы доказательства: [инцидент](ADA_ESTIMATION_PENDING_INCIDENT_2026_12_09.md).

## Изменение и защищённое поведение

Переиспользован существующий normalizer appearances из use_cases/estimation_object_inventory.py как source_appearances. Геометрический reader source_appearance_boxes получает native bbox по точным выданным contourIDs того же object-owned view, либо читает существующий orthographic bbox. Producers и их представления не заменяются, геометрические поля не добавляются в исходные inventory source_refs. Неизвестные/чужие view/contour ссылки отклоняются, IDs/единицы/цитаты не пересоздаются. Внутренняя полка использует тот же reader списка видов.

Общий finalizer ищет owning cabinet только для столешницы с недостающей плановой осью. Уже подтверждённые размеры и их provenance не переписываются. Из единственного геометрически совпавшего корпуса берётся прежняя ширина/глубина с прежним20mm overhang; отсутствующий/неоднозначный корпус использует явную construction_assumption, не останавливая предварительный расчёт. Полки не пытаются заимствовать глубину постороннего корпуса. Существующие ограничения источника/company/run/hash/ownership и correction/recovery поведение сохранены.

Новые запросы, таймеры, polling, фоновые процессы и model prompts не добавлялись. Производители native/orthographic, Detection9.1, OCR, финансовые движки, интерфейс и навигация сохранены. Отдельная проблема terminal Pending записана в TODO и не объявляется исправленной. Приостановленная прежняя перестройка recovery/крючков не возобновляется.

## Проверка до публикации

[verified] 103 профильных теста прошли. Новые случаи используют настоящий labelled_bank_blocks producer, binder и Parts compiler: dict/list geometry, native shelf с подтверждёнными размерами, missing/ambiguous owner, повтор наблюдений одного owner, foreign view/contour rejection, неизменность входов.

[verified] Сохранённая цепочка Ada run2542d6c1 потребила все14 прежних ответов и завершила PartsCheck для2предметов вместо TypeError. Получено24/68строк Parts; оба отчёта gaps_found/source reviewed_with_open_findings. Точность состава этим не принята. Сеть заблокирована, новых provider calls и production writes0. Ранее exact-request replay не совпал по renderer fingerprints; реконструкция сохраняет каждое несовпадение и не выдаётся за точный production replay.

[verified] Furniture1/2 прогнаны до/после на одинаковых сохранённых ответах при заблокированной сети. Для обеих исходных цепочек все4выходных файла совпали по SHA256: parts.json, parts-check.json, block-geometry.json, manufacturing-source-components-bound.json. Все7ответов каждой цепочки потреблены. Original cf549469 modules подставлены только в baseline process, рабочие файлы не откатывались. Полный local/exact-SHA GitHub gate, protected publisher и публичная версия проверены ниже. Свежий model/owner acceptance отдельный. Приватные evidence: outputs/labor-v7.2.6-block-sources-20261209/.

## Релиз

Статус: опубликован9декабря2026, техническая проверка выполнена; свежая owner-приёмка Ada pending. Название runtime commit и Railway: Labor 7.2.6: Align Labelled and Geometric Block Sources.
Build: labor-v7.2.6-b20261209212334-block-sources.


## Проверенная публикация и ограничения

[verified] Runtime b72bea1b3ee9f4f36ec7dbd4102eaf3c685c48be опубликован через tools/promote_ui_release.py --publish. Publisher проверил активное strict main/no-bypass правило и trusted exact-SHA [UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/48408753718/job/148695246950). Полный local gate на clean SHA:2404Python/6subtests/11browser,791.722s. GitHub тоже2404/6/11, все4shards; официальныйartifact16336789904, SHA2561de59bb1e870bec8622f57bfdd7ab1efd9997e481cb2eda6fc2447e967c762ee, ZIP CRC/4report hashes/independent reaggregation совпали. Consolidated wall1495.750s включает разрыв между первоначальными успешными shards и повтором, sum of accepted shard execution795.818s; это не время Estimation.

Первая Navigation попытка148678345822: установка Chromium671s, Navigation129.200s passed, Objects V2 failed на немедленном inputValue в checkLateProjectNaming, actual empty/expected Object1. Скриншот после assertion и saved object-names.json уже содержат Object1, тот же clean-SHA local сценарий прошёл. [likely] Гонка assertion с отрисовкой, root repair не объявляется выполненным. Сохранён оригинальный failedartifact16336833274/hashfd708fc4b947094ab516a0969723a7046b93ea3147265b55e1179953ffcc69f9. Отмена через Git credential API и retry через connector были403; права не расширялись. Обычный подписанный GitHub UI выполнил один Re-run failed jobs, attempt2. Неизменённая Navigation148692695330 и gate148695246950 прошли. Assertions, сроки и workflow не редактировались. Тестовая нестабильность записана отдельным предложением в TODO. Необязательный legacy Workers check снова failed, причина остаётся unknown; Pages и обязательный gate success.

[verified] Railway b979a7f4-bf8e-4558-93f7-0a9a52d88366: ACTIVE/Deployment successful, правильное название Labor7.2.6: Align Labelled and Geometric Block Sources, observed GitHub link указывает точно наb72bea1b. Public Core DOM, wrapper meta/inline, browser version.json и reload совпали с labor-v7.2.6-b20261209212334-block-sources. Secondary tab до grant:0buttons/0Coreframes. После закрытия primary без reload появился Sign in и matching Core; дополнительно проверен wrapper is-ready и положительнаяopacity во время fade. Проверка выполнялась на unauthenticated app pages, без изменения проектов или оплаченных model calls.

Приватные receipts: outputs/labor-v7.2.6-block-sources-20261209/release/, включая original failure, успешный official ZIP, public-verification.json и publisher log. Immutable Detection9.1 checkpoint не изменялся. Свежий Ada Continue→Estimation, качество source inventory/стоимости и отдельный terminal Pending outcome остаются открытыми. Реализация общего reader и техническая публикация завершены, весь3.17.4.43 не закрывается автоматически.


## Свежая owner-проверка10декабря

[verified] Новый run774de079 завершил PartsCheck и оба финансовых результата. Техническое исправление подтверждено live; source-quality acceptance не пройдена. Правильные2предмета и8видов, но79/92строк с отсутствующими размерами, обе новые полки с неверной геометрией, неполные материалы и отделка. Точная source/Parts/стоимость/тайминг сверка и изолированное подтверждение пропуска native critical nodes: [аудит](ADA_LABOR_7_2_6_OWNER_RUN_AUDIT_2026_12_10.md). Фикс не объявляется общим исправлением качества геометрии. Следующая итерация пока предложение, runtime не менялся в анализе.
