# Adda Front: сохранённые запросы и оверлеи, 5 декабря 2026

[verified] Исторический разбор до разрешённого исправления, приёмка сохранности ящиков не проходит: первый предмет даёт 2 вместо 3, угловой 5 вместо 6. Это диагностическая работа в рамках 3.17.4.25-.28; исправление Front не реализовано. Код/каталоги/production/deployment в ходе этого разбора не менялись, новых model calls нет.

## Что подтверждено

Сравнены фактические provider_request из сохранённых V5.16 adda-checked, V5.19 adda-final-final-fresh-v519 и кандидата V5.21 adda-fresh-01. Для каждого из двух labelled Front вызовов словари запросов полностью равны, включая system, model/parameters, текст с нейтральными leader candidates и оба изображения. Canonical JSON SHA256:

- Угловой view-001: 1ae79c6881f9699ac697220fa5b8c246747c4582a14418d73b12c507398b84f7 во всех трёх случаях. Ящики: 6 / 6 / 5. C104 сменил drawer на pull_out_shelf в ответе модели.
- Первый view-002: ecb19e0bebdface8d4564bfdb19396dd3a5ac9ce3c1eb09efd10f19528ecc090 во всех трёх случаях. Ящики: 3 / 2 / 2. Старые C33/C36/C32 заменены C24/C27; новый оверлей показывает узкие верхние участки вместо полных больших фасадов.

[verified] Изменение входа этих вызовов новыми инструкциями столешниц/полок исключено данным сравнением. Нельзя приписывать различие результата только номеру версии. На одинаковом сохранённом входе получены разные ответы провайдера. [unknown] Почему сервис выдал разные ответы, скрытое состояние модели и точная историческая причина перехода не установлены.

[verified] read_labelled в tools/probe_estimation_v8_3.py вызывает EXPLICIT_FRONT напрямую с двумя изображениями и neutral_leader_candidates. Understanding и horizontal source binding не добавляются в его request. bind_island_faces / bind_visual_roles в tools/probe_estimation_v7_4_visual_front.py проверяют схему, известный contour ID, повтор и допустимую рамку, но не доказывают соответствие роли указанной подписи/стрелке и полноту физических фасадов. Поэтому неверная роль известного контура проходит дальше; Parts сохраняет полученные 2/5 drawer_front и соответствующие короба.

Это подтверждённая граница дефекта, не утверждение, что все старые Front результаты были правильными или что достаточно вернуть старый ответ. Оверлей и подсчёт не являются новой реализацией исправления. Рекомендация для отдельного согласования: точечная проверка физической роли/полного фасада и полноты source leader targets в существующем Front, без смены общего цикла. Приёмка нужна по геометрии и ролям, не только числу.

## Evidence

Source PDF: /Users/qb/Desktop/SAMPLES/Adda/Adda_2.pdf, SHA256 09dc963c8b7c9aa341085ae4dbc1bbd31be606ad9f94c95136ecdc646183d4b3.

Запросы/ответы/сравнение: /Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.21/front-request-comparison.json. Оверлеи: /Users/qb/Documents/ChatGPT/Costerly/output/pdf/adda-front-v5.21-review/Adda-Front-Both-Objects.pdf и manifest.json. Использован существующий product renderer; диагностический кадр расширен до всего owned view, добавлены native C IDs. Цвета показывают фактические текущие роли, не исправленный эталон. PNG проверены визуально.

Кандидат V5.21 остаётся локальным и незакоммиченным. Последний обязательный unit gate: 2063 passed, 6 subtests. Browser/exact-SHA remote gates не выполнены, публикация не разрешена текущим качеством распознавания.

## Дополнение: выноски режут физические контуры, проверено 5 декабря

[verified] Предыдущая диагностика только по разным ответам Front была неполной. Владелец предложил проверить пересечение фасадов выносками и прежний порог толщины. Нулевой baseline-проход по исходному PDF полностью воспроизвёл сохранённые current candidates обоих видов, затем выполнены две независимые подстановки сегментов с теми же crop/snap .75/min area500: прежний width>=.65 и исключение только уже распознанных arrow shafts/heads из графа деталей. Model calls0, код продукта не менялся.

[verified] extract_islands после V5.15 подаёт все black strokes в planar_faces, а тот делает вершину в каждом пересечении. Выноски распознаются отдельно и позже, поэтому не исключаются из границ физических деталей. В Adda view-001:110сегментов0.24 и472сегмента0.84;84сегмента распознанных выносок имеют0.24. View-002:34/182, из них24выноски0.24. Старый порог случайно исключал выноски, одновременно исключая прочую тонкую геометрию.

[verified] На первом предмете нижний левый фасад разрезан на4областиC28/C29/C33/C39; после удаления только распознанных выносок это1цельный contour (локальный новыйC25). Средний и правый большие фасады также восстанавливаются цельными, площади около47130/47138/47188px². Левое зеркало углового предмета разбито на6областейC17/C20/C21/C22/C23/C56, после той же подстановки становится1цельным contour33914.9px². Прежний width filter тоже устраняет эти разрезы, но не является предлагаемым исправлением: на2видах он удаляет26/10других тонких сегментов, сохранённых направленным экспериментом.

[verified] Левый drawer-callout tip406.728,734.090 в текущих контурах имеет contact_hitsC17/C20/C22 и ambiguous_boundary. При исключении выносок связь становится однозначной. Это не доказывает автоматически правильную роль/полный фасад: наконечники в этом чертеже направлены к верхним участкам, а текущая модель может выбрать узкую часть. Для правого зеркала в угловом предмете текущий C16 расположен левее видимой подписи «Зеркало», поэтому одного восстановления замкнутого контура недостаточно, остаётся проверка семантической привязки подписи.

[verified] arrow_clusters распознаёт лишь thin black strokes<.4, прямой shaft>=25px и две arms3..25px с общей точкой. Выноски без наконечника, с кружком/точкой или с составным ломаным ходом эта функция в общем случае не описывает. Толщина уже сохраняется в extraction, но её одного недостаточно для роли.

Предлагаемая корректировка, ещё не реализована: в существующем extractor определить аннотационные связи до построения физических faces, сохранить их отдельно как source evidence и исключать из panel graph только подтверждённые annotation strokes. Толщина/цвет/тип/пунктир/источник path остаются признаками, общий admission cutoff не возвращать. Различать object boundaries, annotation leaders, dimensions и opening marks; для выноски хранить текст/source span, polyline, terminal type(arrow/dot/circle/plain), endpoint, target и неопределённость. Пересечение не означает привязку, целевой конец и подпись проверяются вместе. Не сливать соседние детали без доказательства и не делать каждую диагональ аннотацией. Direct mirror labels привязывать к реальному носителю текста. Это заменяет предложение ограничиться проверкой результата после Front, а не добавляет параллельный цикл.

Приёмка будущего исправления: исходные3/6ящиков и оба корректных зеркала на Adda, цельные физические контуры, сохранение thin geometry furniture и защищённых Lev2/других controls. Этот offline эксперимент доказывает топологический разрыв, но не новую recognition/BOM/ценовую приёмку. Runtime patch и деплой не выполнены.

Evidence: /Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.21/leader-topology-audit/receipt.json, diagnose_leader_topology.py, first-left-drawer-comparison.png, corner-left-mirror-comparison.png. Первый технический запуск сравнения отклонён из-за tuple/list разницы между in-memory и persisted JSON; после канонического JSON-преобразования baseline точно совпал, критерий не ослаблен. Нативный text extraction не содержит русские надписи как слова; визуальная сверка подписей выполнена по исходному render, автоматическая word-box привязка не заявляется.

## Разрешённая реализация и свежая проверка, 5 декабря

[verified] По прямому разрешению владельца общий механизм исправлен в существующем native extractor, без имени/хеша/ожидаемого числа деталей в условиях. Source annotations определяются до planar_faces. В исходном endpoint graph замкнутые циклы защищены; подтверждённые shaft/head segments выводятся из panel graph, но остаются с provenance, толщиной, полилинией, типом окончания и text anchor в source evidence. Толщина не фильтр допуска. Стрелки проверяются по геометрии открытого окончания; plain/dot/circle требуют локального текстового якоря, неопределённые линии не стираются. Полилинии поддержаны. Dimension/annotation evidence не удалено из исходника; Detection и Geometry source-dimension reader не менялись.

Labelled Front теперь использует существующие TYPED_FRONT/bind_front_roles: модель читает смысл каждого A ID, deterministic binder привязывает только его собственные tip targets. В labelled route применён уже существующий independent direct-label review по90native panel tiles на запрос, без неограниченных retries. Подготовка native PDF остаётся на caller thread, запросы2видов параллельны в прежнем пуле3. Зеркало допускает как прямую надпись внутри, так и явную внешнюю выноску; один target с двумя доказательствами не удваивается. Нет UI timer/callback/polling/worker или нового этапа вне Front. Дополнительный bounded label-transcription pass в labelled route имеет ограниченную стоимость и сохраняет отдельный audit.

Проверки:2074Python,6subtests; в новом наборе11случаев, включая одинаковые и противоположные веса(.01/.24/.84/1.68), закрытые тонкие границы, crossing, polyline, plain/dot/circle, external mirror и дедупликацию. Старые hairline/page-scale проверки сохранены.

Свежий Adda leaders-01:3/6drawers, но первый внешний Mirror не дошёл из-за прежнего TIP_BOUND_ROLES, допускавшего лишь внутреннюю надпись. После общего исправления leaders-02 повторно использовал все идентичные provider requests и сделал только1новый native-locator запрос. Итог Parts: первый3drawers+1mirror_glass, угловой6drawers+2mirror_glass. Оба зеркала углового расположены на собственных надписях. Первый набор не объявлен принятым, сохранён как evidence найденного общего разрыва.

Fresh controls: furniture2carcasses/4drawers/4internal shelves/2worktop surfaces/1open shelf/light fixture; Lev2 9carcasses/17doors/5drawers/3open shelf parts within B02. Количества по ВСЕМ Parts roles в furniture и Lev2 точно равны предыдущим локальным кандидатам. Это проверка состава, не доказательство полной физической или стоимостной правильности старых результатов.

Открыто: в угловом Adda Front теперь8pull_out_shelf, Parts4, четыре source targets не получили часть в Parts. Прежний локальный кандидат имел6→3, поэтому это ранее существовавший класс ownership gap, не новая потеря ящиков. В текущем scope не исправлен. У furniture свежий horizontal binder сохранил полку, но отверг ошибочно локализованную quote глубины20cm: width=None вместо предыдущих200mm; full dimension acceptance не пройдена. Старые C21 extra door/40mm/coating/cost issues также не объявлены исправленными.

Уточнение прошлого утверждения о больших нижних фасадах Adda: прежний правильный count3 сам по себе не доказывал правильную область. Текущий source binder не расширяет наконечник на произвольную соседнюю нижнюю панель; выбранные3native bands соответствуют собственным terminal targets подписи. Физическая трактовка показывается владельцу на оверлее до деплоя.

Artifacts: /Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.21/leader-recognition-acceptance.json; fresh folders adda-leaders-01/02, furniture-leaders-01, lev2-leaders-01; tests leader-final-unit-gate. Front PDF/PNG: /Users/qb/Documents/ChatGPT/Costerly/output/pdf/labor-v5.21-leaders-review/. Product renderer reused, review framing includes full owned source view to keep captions visible. Geometry provenance retained.

Статус: local candidate; requested drawer/mirror checks pass, complete product/dimension/quote acceptance pending. Никакого push/deploy. По прямому требованию владельца сначала показать оверлеи. Candidate не объявлен новым принятым checkpoint.
