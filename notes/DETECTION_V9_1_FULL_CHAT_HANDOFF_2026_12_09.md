# Detection 9.1. Полный handoff для продолжения, 9 декабря 2026

## Начать отсюда

Текущий production: cf549469eecb70ff3066e300028744c42ca8cfe4, Detection 9.1: Clarify Existing Island Type Selection. Build detection-v9.1-b20261209193727-island-types. Владелец запросил полный чекпоинт после анализа шести прогонов, а не новый фикс или платный эксперимент. Главный [протокол checkpoint](DETECTION_V9_1_PRODUCTION_CHECKPOINT_2026_12_09.md) фиксирует результаты, восстановление и границы приёмки. Номер работы остаётся 3.17.4.43, версии Detection/Labor/Estimation не смешивать.

Рабочая ветка codex/detection-v9-1-type-guidance, checkout /Users/qb/.codex/worktrees/detection-v9-1-type-guidance/costerly-app. После сохранения документов HEAD может быть records commit; это не production runtime. Опираться на checkpoint.json и runtime tag. Авторитетный backlog только notes/TODO.md.

## Почему появилась 9.1

Раньше Ada собиралась в две группы. После OCR-перестройки и изменений Detection появились нарушения маршрута и классификации. Labor7.2.5 исправил перезапись строкового OCR profile объектом page profile, вернул нужную Sonnet-ветку, но Ada стабильно давала три предмета. Одна изометрия называлась isometric_technical, другая detail. Из-за существующего selector выбирался другой Membership prompt; при отсутствии возвращённой cross-page связи отдельный вид становился singleton.

Нельзя утверждать, что модель не смотрела вид: same-sheet comparison его рассматривал, фактическое нужное cross-page сравнение не было доказано. Владелец отдельно отверг требование обязательно прикреплять вид без доказанного соответствия. Историческая связь в compiler control доказала работу компилятора, а не разрешила hardcode связи/Ada/количества2.

Эксперимент Detection8.4.30 заменил36типов шестью семействами, но корректной группировки не дал. Старый Membership prompt на сохранённом новом Discovery также не восстановил требуемый результат. Владелец остановил этот путь и потребовал узкое улучшение прежней типологии. Эксперименты сохранены как неуспешные, не база для продолжения.

## Что реализовано в 9.1

Единый agents/prompts/detection_view_type_guidance.md описывает36существующих значений и приоритеты выбора. agents/prompt_loader.py добавляет его к proposal, legacy Discovery и source-degraded Inventory. Мелкое изображение целого изделия не становится detail; разрез требует признака сечения, видимые полки не доказывают разрез. Конструктивная изометрия использует существующий technical_3d_line_drawing, supported projection предпочтительнее общей detail/interior/exterior. OCR-соседство не определяет принадлежность изделия.

Enum, schema, ID normalization, строгие source/company/hash guards, Membership prompts/compiler, OCR, timeout и геометрия в 9.1 не изменялись. Выбранный существующим selector Membership branch может меняться вслед за более точной классификацией. Передача frozen Discovery через оба checkout дала побайтово одинаковые Membership requests; отличался только Discovery.system. Два живых внутренних и два owner production Ada дали точные две семьи из всех8Views.

## Реальный путь Mistral и текущий вопрос

use_cases/rfq_processing.py::_run_optional_ocr вызывает agents/ocr_rendering.py с bounded_delivery=True и annotate_page_images=True. PDF рендерится постранично; готовые страницы сразу отправляются отдельными POST. Одновременно идёт локальный coordinate OCR и native PDF inspection. agents/mistral_ocr_delivery.py создаёт client/semaphore на один файл, максимум4запроса одновременно. Общего ограничителя на весь API-аккаунт нет.

Запрос просит обычные OCR blocks, header/footer/table и bbox_annotation_format со списком literal_items: текст, категория, координаты. Это тяжелее старого profile=evidence, где такой постраничной разметки не было. Количество запросов на Ada не увеличилось:4. Ответы собираются, медленная страница задерживает общий этап. Первый deadline12sдля одного листа/60sдля нескольких, один повтор неуспешных страниц14s. Deadline не является фиксированной задержкой. Затем результаты нормализуются, объединяются с native/local данными и передаются Claude Discovery/Membership.

В шести новых прогонах12HTTP200, нет retry, 429 или missingpages. Пять OCR1.058–4.525s; второй Ada58.305s. Его запросы совпадают с быстрым Ada; очередь/отправка быстрые, задержка до responseheaders у страниц1/4. Временные интервалы шести циклов не пересекались; утверждать перегрузку нашими повторами нельзя. Полностью исключить влияние аннотированного запроса, транспорта или внешней очереди нельзя. В старом коде уже было замечание о тайм-аутах custom per-item annotations на HSL.

Предложение агента, не одобренный запуск: одинаковая страница и client, plain OCR против annotations при постоянной concurrency, затем отдельный1vs4control или старый/newclient при необходимости. Не менять несколько факторов сразу, не ослаблять source/ID validation и не подменять факты допущениями ради прохода. В этом анализе не было новых OCR/model calls.

## Estimation, ID, геометрия и предыдущие решения

В Labor7.2 общий cycle-facts registry вынес code-issued IDs и нормализацию из дублирующих реализаций.7.2.1 сохранил original_content_sha256 на первом реальном handoff.7.2.2 касался единиц и purchase prices;7.2.3 включал ID/geometry и measured OCR deadline.7.2.4 разделил namespaces основного и координатного инвентарей. Не пытаться заново создавать свободные модельные ID или возвращать лимит на количество issuedreferences.

Владелец потребовал определять единицу один раз по совокупности контекста, сохранять исходные и нормализованные значения, учитывать OCR-ошибки/описки без отбрасывания предложения. Недостающие критические размеры обоснованно оценивать, не останавливая предварительную смету. Не привязывать общие решения к подвижности конкретного фасада/одному PDF. Гипсокартонные указания относить к внешнему пространству, не мебели. Канонические детали Furniture1/2 сохранены отдельно от наблюдаемых смет, допущения помечены.

Владелец остановил работу над перезаписью подтверждённых размеров этапом восстановления и крючками. Checkout /private/tmp/costerly-labor-v71-source-refs содержит незавершённые изменения. Они сохраняются как side state, не опубликованы вместе с9.1 и не разрешены к возобновлению запросом checkpoint. Подробности и остальные продуктовые задачи читать в существующем ToDo, не создавать второй backlog.

## Проверка, принятие и продолжение

Exact runtime gate:2395Python/6subtests/11browser, trusted GitHub Actions. Local same tests covered, initial environment errors resolved without assertion changes. Public Core/wrapper/version/reload/tab handoff verified. Separate legacy Workers check failed before and now; причинаunknown. Old stale prompt assertion воспроизводится на базе, официальный gate исторически не включает его. Fresh HSL grouping on9.1и полные Furniture parts/costs не проверены. Новый owner timing review не является blanket acceptance всех расчётов.

Нельзя запускать модели, публиковать новый релиз, откатывать production или возобновлять остановленные ветки только из-за наличия этого handoff. Следующий рекомендуемый шаг: согласованный изолированный Mistral A/B, потому что текущие traces локализовали ожидание, но ещё не установили причину. Перед любыми следующими изменениями проверить main, свой checkout и текущие разрешения.
