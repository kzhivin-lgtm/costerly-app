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

[verified] Furniture1/2 прогнаны до/после на одинаковых сохранённых ответах при заблокированной сети. Для обеих исходных цепочек все4выходных файла совпали по SHA256: parts.json, parts-check.json, block-geometry.json, manufacturing-source-components-bound.json. Все7ответов каждой цепочки потреблены. Original cf549469 modules подставлены только в baseline process, рабочие файлы не откатывались. Полный local/exact-SHA GitHub gate, protected publisher и публичная версия пока проверяются. Свежий model/owner acceptance отдельный. Приватные evidence: outputs/labor-v7.2.6-block-sources-20261209/.

## Релиз

Статус: подготовка, ещё не опубликован. Название runtime commit и Railway: Labor 7.2.6: Align Labelled and Geometric Block Sources.
Build: labor-v7.2.6-b20261209212334-block-sources.
