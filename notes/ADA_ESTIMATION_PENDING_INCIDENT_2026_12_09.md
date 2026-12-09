# Ada после Continue to Estimation: TypeError и оставшийся Pending

[verified] Критерий завершения Estimation не выполнен. Run `run_2542d6c1fefc4647ac01d3b5ef1b5499`, estimate `run_2542d6c1fefc4647ac01d3b5ef1b5499_estimate_20261209202104`, production Detection9.1/cf549469. После запуска22:21поИерусалиму Parts Check завершился TypeError22:24:48; оба объекта failed22:24:52–54, progress_label=parts_check_technical_failure. Родительская rfq_estimates осталась pending. Пользователь видел около70процентов, затем Pending. Точная UI-строка и её текущий кэш непосредственно не наблюдались.

## Подтверждённый путь

Detection/OCR завершены; оба immutable Estimation inputs имеют правильный original_content_sha25609dc963c8b7c9aa341085ae4dbc1bbd31be606ad9f94c95136ecdc646183d4b3и один согласованный cycle_facts_ref. Реестр скачан GET, SHA проверен.14provider responsesсend_turn сохранены, валидационные ошибки в request receipts не записаны. Последние стадии manufacturing-source-components и manufacturing-source-components-correction завершены. PartsCheckusage сохраняет failure_stage=run_parts_check,error_type=TypeError,request_cost_usd=0.928443, без текста исходного исключения.

Railway Deploy Logs подтвердили событие parts_check.run_parts_check/typeerror и предупреждение. use_cases/estimation_parts_check_runtime.py перехватывает исключение, сохраняет только тип и удаляет временный output; верхний worker получает лишь RuntimeError отсутствующего Parts Check report. Поэтому точного production traceback в доступных логах нет.

## Проверенный дефект кода и границы воспроизведения

Два strict offline replay отклонены: fingerprints island-map/front/crop-related requests отличаются от production. Изменение basename PDF не устранило отличие. Они признаны inconclusive и не доказывают exact reproduction. После этого выполнен отдельный saved-response diagnostic control: те же14сохранённых ответов, те же source PDF/inputs/registry, request mismatches сохранены явно, сеть запрещена. Он дошёл до compile_components и упал в tools/estimation_document_components.py:1335, finalize_surface_dimensions: `TypeError: string indices must be integers, not 'str'`.

[verified] analyze.objects[oid].planner.blocks[*].appearances является native словарём `{view_id: [contour_ids]}`. Новый helper перебирает его как список записей с полямиview_id/bbox, поэтому получает строковый ключ вместо записи. Дополнительный изолированный контроль с fixed_open_shelf и уже заполненными length/width/thickness воспроизводит тот же TypeError до любых измерений. Поиск owning-worktop proxy выполняется даже для полки и до проверки, что ось вообще отсутствует. Соседняя _inside_cabinet_shelf уже различает list/dict.

[verified] Строка внесена2515418e, Labor7.2.3: Align Issued References and Complete Critical Geometry,12:17UTC9декабря. Detection9.1её не менял. [likely] Это причина production TypeError на данном Ada: совпадают stage, тип, порядок14ответов и входной контракт. Точная production строка не объявляется доказанной побайтовым replay.

## Pending и предлагаемый ремонт

[verified] Worker помечает оба предмета failed, однако общий estimate shell остаётся pending. В UI project cost placeholders также остаются pending при незавершённых объектах. Renderer объектной строки умеет Failed, поэтому конкретный источник видимого пользователю Pending требует проверки terminal/cache path в live UI или соответствующем fixture.

Рекомендуемый узкий scope, реализация ещё не выполнялась: использовать существующий native appearance/contour contract при поиске owning geometry; выполнять proxy search только когда он нужен, сохранять подтверждённые размеры и нормализованные IDs; обрабатывать terminal failure общим estimate и UI без возврата к pending. При необходимости сохранить безопасную диагностическую привязку к точному месту ошибки. Проверить на сохранённых Ada данных и meaningful regression для реального словарного формата, full release gate и live failure→terminal behavior. Повтор модели/production retry и деплой не разрешены этим анализом. Сохранённый checkpoint9.1неизменён.

Evidence: `/Users/qb/Documents/ChatGPT/Costerly/outputs/detection-v9.1-ada-estimation-incident-20261209/`, diagnosis.json, isolated-contract-proof.json, saved-response-control-result.json, исходные request responses. Провайдерных вызовов и production writes в диагностике0. Диагностика продолжает существующий work3.17.4.43; новый release number не назначен.


## Уточнение владельца: общий Calculation и два способа группировки

Владелец потребовал объяснить, почему общий Calculation прошёл Furniture, но не Ada, и уточнил требование использовать совместно подписи и геометрию. Формулировка агента «по фасадам или по подписям» была неточной: это не взаимоисключающий выбор источников. Оба способа используют геометрию и интерпретированные роли/надписи. Различается способ группировки контуров для разных проекций.

[verified] Inspected production Estimation entry для всех этих файлов один: _run_estimation_job → run_parts_check → run_pipeline(version9). Специальный Detection Ada router не выбирает отдельный файл Calculation. Внутри общей геометрии source_routes выбирает источники с выносками при Axonometric/oblique evidence; обычные фасады обрабатываются orthographic_blocks.

[verified] УспешныйFurniture1run43e2c3c3: island-map Front elevation + Top view, вызовы front/front-role-review; Furniture2run31fabf49: два Front elevation, те же обычные front reviews. Код assemble_native_front_blocks в этом случае вызывает orthographic_blocks → compose_v11, где appearances создаётся списком записейview_id/bbox. Актуальный Ada2542d6c1получил Axonometric view/Detail; source_routes по наклонным контурам выбирает/уточняет сложные виды, выполнены labelled-view-001/002 и direct-label-review. labelled_bank_blocks группирует подписи ящиков вместе с геометрическим контактом/соседством контуров и строит appearances какdictview_id→contourIDs. Этот формат создаёт код, не модель. Сохранённый контроль показываетdictв обоих объектах Ada.

Новый общий finalize_surface_dimensions в7.2.3учёл только list-формат. Поэтому совпавший с его ожиданиями Furniture проходит, а native-labelled Ada при обработке внешней полки попадает в несовместимый обход. Различие не означает, что один файл не использовал подписи, а другой геометрию. Также найден предыдущий successfulAda PartsCheckefa19b09от3декабря на том же SHA PDF: он выполнен до добавления проблемного helper9декабря.

Принцип владельца: подписи и геометрию использовать совместно. Предложение агента, не выполненная архитектурная замена: сохранить подходящие разным проекциям способы группировки, но согласовать единый контракт блока перед общими стадиями геометрии/стоимости. Не создавать ещё один Ada-only patch или заставлять модель свободно выбирать JSON-форму. Compare evidence: calculation-path-comparison.json и сохранённые Furniture request responses рядом с основным incident evidence. Runtime, DB и immutable checkpoint не изменены.


## Почему проверки перестройки это пропустили

[verified] В2515418eновый finalize_surface_dimensions добавлен в общий compile_components. В том же commit тест multiple_shelves_reach_parts_as_distinct_pieces_even_without_dimensions проверял сохранность отдельных полок и fallback250mm, но передавал analyzeтолько сislands, безobjects/planner. Поэтому owner-geometry loop с ошибочным обходомappearances вообще не выполнялся. New critical-geometry fixtures используютlistappearances. Реального сочетания native-labelleddictblocks + accepted external shelf в этой проверке не было. Это недостаток test fixture/проверки общей границы, не свидетельство, что подписи не использовались.

В7.2.3live/source validation прошлаFurniture, а HSL оставался upstream partition failure; успешный полный новый Ada PartsCheck в сохранённой production-истории до текущего инцидента отсутствует (предыдущийsuccessful3декабря). В9.1были проверены Detection grouping и сохранностьMembership, это не доказывает полнуюEstimation. Автор признаёт пропуск интеграционной проверки форматов при добавлении общего обработчика. Наличие многих подписей увеличивает значимость этого пути, но не является технической причинойTypeError.

Acceptance следующего ремонта: реальные native-labelleddictиorthographiclist на входе общего этапа, геометрия/семантика обоих источников, уже подтверждённые размеры, отсутствие owner blocks и missing-axis случаи, затем полный сохранённыйAda путь и terminal UI behavior. Подмена одного синтетического ожидаемого числа не считается достаточной проверкой.


## Разрешённый ремонт общего блока

Владелец разрешил доработать Estimation так, чтобы подписи и геометрия работали совместно, затем напомнил правильное имя деплоя. Следующий номер в опубликованной серии Labor после7.2.5: Labor7.2.6. Работа3.17.4.43 сохраняется. [Протокол](LABOR_V7_2_6_BLOCK_SOURCES_2026_12_09.md). Исправляется общий reader на границе уже существующих native/orthographic producers, без замены Detection или модели изделия. Terminal Pending выделен отдельным pending outcome, его связь с rfq_estimates ещё требует трассировки.
