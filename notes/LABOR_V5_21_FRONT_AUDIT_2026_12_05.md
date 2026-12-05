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

## Почему8полок становятся4, диагностировано после запроса владельца

[verified] На сохранённых provider responses и native geometry без новых model calls восстановлены исходный plan из actual native-locator request, ground_native_shell_proposal, resolve_locator_contours и complete_native_assemblies. Итоговые members всех5блоков побайтово равны сохранённому результату. Выноски и Front сохраняют все8типизированных source IDs; потеря начинается при назначении block owner.

Actual Locator context передаёт только block seeds(ящики/зеркала/backing) и исходные изображения; списка8типизированных pull_out_shelf с требованием disposition нет. Model proposal: C77/C83 заявлены в B01, C47 заявлен в B02, C63 вообще не заявлен. Центральные C34/C37/C64/C66 заявлены вB02. Поздняя проверка исходных facade seeds ниже уточняет, что даже принятые4полки привязаны к неверному корпусу; первоначальная оценка B01 как левого была ошибкой чтения ID, а не фактом.

resolve_locator_contours в tools/probe_estimation_v8_native_blocks.py использует геометрическое правило horizontal strip: area/width<=.12*width. Это отношение эффективной высоты к ширине контура, НЕ PDF stroke width. C47/C77/C83 имеютratio.1092/.1096/.1047, объявляются тонкими caps и требуют контакта с ИСХОДНЫМИ seed faces не менее60%своей длины(85.78/85.45/91.44px). Контакт0, поэтому все3пропускаются. Эта ветка применяется к уже типизированным operating parts, хотя предназначена для свободных фиксированных полос. Последующее cap closure ищет только верх тела; эти полки не восстанавливаются. Центральные4имеютratio.1887-.1956, не входят в cap branch, принимаются по одиночной model claim даже с тем же контактом0. C63 не получает владельца, потому что не заявлен и не восстанавливается другим правилом.

add_source_casework_parts в use_cases/estimation_display_parts.py берёт из Front только faces, чьи C IDs находятся в block.appearances. Поэтому на выходе4Parts, все центральные; левыеC47/C63/C77/C83 не попадают в материальные детали. Общей инварианты «каждый признанный physical Front target имеет ровно одного Part owner или явный unresolved disposition» здесь нет. Planner сохраняет исходныеunresolvedfindings, но это не создаёт отсутствующие Parts и не обеспечивает полноту сметы.

Подтверждённая причина: нарушен контракт передачи типизированных экземпляров Front→Block owner→Parts. Включает неполный контекст Locator и cap heuristic, переопределяющий уже установленную роль. Это не повторная Detection, не округление и не потеря стоимости после создания детали.

Предлагаемое следующее исправление, ещё не разрешено и не реализовано этим диагностическим запросом: передавать явный registry типизированных Front instances в owner assignment, не применять free-cap classification к доказанным operating parts, требовать owner/unresolved disposition для каждого экземпляра; Parts сохраняет identity и не принимает отсутствие owner за отсутствие детали. Не фиксировать владельца по имени файла, C ID или ожидаемому числу8. Полная Part/stock/quote проверка после этого нужна отдельно.

Evidence: /Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.21/shelf-ownership-boundary.json. Владелец отменил оверлей четырёх полок, новый оверлей не создавался. Runtime и deployment не менялись.

## Проверенный путь исправления handoff, 5 декабря

[verified] По запросу «Найди, как это исправить» выполнен контролируемый offline Parts replay без изменения product code/model calls. Уточнена геометрия исходных locked facade seeds: B01 это центральная пара ящиков(x607..762), B02 правая угловая пара(x772..996), B03 левая пара(x166..461). Locator ошибочно относил центральные4pull-outs к B02, то есть проблема не только count8→4, но и неверная identity владельца. Это исправляет первоначальное ошибочное словесное чтение B01 как левого корпуса в предыдущем разделе.

В отдельном prototype, не runtime, для каждого уже распознанного pull_out_shelf найдена уникальная совместимая projected frontage band по исходным drawer/door/lift seeds того же вида, а не по разросшемуся model hull. Не используются названия/хеш PDF, заданные C IDs или ожидаемое число. Все4центральные цели принадлежатB01, все4левыеB03. Проверка дублирующего owner-band создаёт неоднозначность, алгоритм не имеет права выбирать «первого» владельца. Этот x-span probe лишь доказывает путь ремонта; production требует совместимость плоскости/геометрии корпуса, при отсутствии уникальности сохраняет unresolved.

Скорректированные только memberships переданы в существующие compile_geometry_parts/add_source_casework_parts с теми же source/geometry/catalog assumptions. Parts создал8полок вместо4, ни одна иная роль кроме соответствующих shelf slides не изменила количество; первый предмет полностью совпал. Новое распознавание или свежая правильность всех размеров этим не заявляется.

Предлагаемая минимальная product-корректировка существующих функций, не новая параллельная registry:
1. native_locator получает уже имеющийся obj.front.faces с ролью, source IDs и геометрией для всех известных физических targets и обязан дать owner/unresolved disposition каждому, сохраняя instance identity.
2. resolve_locator_contours не применяет правила свободных fixed caps/plinth к типизированным operating parts. Claims проверяются по locked source frontage/плоскости/корпусным связям, несовместимая model claim не становится владельцем. При неоднозначности нет угадывания или удаления.
3. Existing coverage/check_parts проверяет every recognized target→exactly one owner/part OR explicit unresolved disposition, без повторного спроса модели существует ли уже распознанная деталь. Отсутствие owner не равно физическому отсутствию.
4. После внедрения: Parts quantities/identity/slides/demand conservation на Adda и controls furniture/Lev2, также multiple stacked owners/unowned/competing claims. Не ограничиваться проверкой числа8.

Evidence: /Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.21/probe_typed_owner_handoff.py и typed-owner-handoff-probe.json. Это конкретное проверенное предложение; runtime owner mechanism не изменён, deploy не выполнялся, новые overlay отменены владельцем.

## Реализация owner handoff разрешена и проверена для релиза

Владелец прямо разрешил deployment combined5.21: shelves/worktops/annotations/Front repair. Исправлено в existing native_locator, resolve_locator_contours, complete_native_assemblies и Parts Check. Known front.faces идут в запрос как typed targets; отдельные model shell claims не могут забрать или превратить их в caps/plinth. Для нового owner нужны уникальная projected frontage band, совместимый наклон source plane и две native боковые границы, охватывающие seed/target в координатах этой плоскости. Это не raw bbox подбор; неоднозначный stack остаётся ownership_conflict, отсутствие proof сохраняет ownership_pending. Locked seeds не переносятся. Every Front target имеет owner/disposition, Parts Check отдельно сохраняет исходный physical coverage до проекции item-level статусов.

[verified] Boundary fixtures сначала выявили, что удалённый изreserved typed cid оставался в старом plinth object; исправлена именно эта stale reference, пустая неподтверждённая plinth group удаляется. Новый регрессионный тест также доказывает, что готовый carcass не скрывает отсутствие recognized shelf. Итог2080Python/6subtests, все прежние проверки сохранены.

Final owner-01: Adda first3drawers+1mirror, corner6drawers+2mirrors+8shelves/16rails, central4shelvesB01/left4B03, совпадают source-front и actual Parts owner IDs. Furniture2carcasses/4drawers/2worktop surfaces/1shelf1900×200/light fixture; restored depth200because image-only quote now cites the actual view rather than an unrelated OCR block. Lev2 all role quantities equal control. Every unchanged request reused exactly, changed Locator/binding requests got fresh responses; no Detection rerun. Financial matrix3PDF×C/I/A×initial/reopened/manual:27passed, no network or production writes. Full dimensional40mm/extraC21door/coating/route acceptance not claimed.

Runtime changes are a release candidate until mandatory browser/exact-SHA gates and actual delivery pass. Owner deployment authorization supersedes the earlier preview-only stop.


## Labor V5.21, verified targeted release,5December2026

[verified] Work3.17.4.25-.28 published after explicit owner approval: runtime/main `db1ec1ddb1e6212da819d87bfd114b98ed00f564`, build `labor-v5.21-b20261205131016-worktop-shelf-front-ownership`. English conditional worktop/shelf blocks, shelf handoff, enriched Hebrew reference573concepts/1473aliases, general source-annotation separation retaining thin boundaries, and existing Front→source owner→Parts correction. No PDF-specific counts, Detection regrouping, catalog or finance rewrite.

[verified] Fresh changed native-locator/horizontal requests with exact-match reuse of unchanged requests: Adda3drawers/1mirror and6drawers/2mirrors/8pull-out shelves/16rails, correct centralB01/leftB03owners; furniture2carcasses/4drawers/2worktop surfaces/shelf1900×200/light fixture; Lev2 9carcasses/17doors/5drawers/3internalB02shelves. No role-quantity regression in furniture/Lev2. Full Company/Israel/Assumption matrix3PDF×3tiers×initial/reopened/manual=27checks passed, no network or production writes. Known costs preserved and compatible purchases shared once.

[verified] Local2080Python/6subtests and all11browser suites (658.143s); clean exact-SHA remote2080Python/11browser/4shards (315.298s), trusted [UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47513497523/job/145655353105). Official artifact15929847198, SHA256 `a728d73854300e64ce4eef366fc4ec69db9cd28727ce8292a9674c772b07ca65`, CRC/shard hashes/reaggregation passed. Protected strict main/no-bypass publisher passed. Railway ACTIVE `608c8a97-7fa6-4f16-a938-5adbc391f1a5`, title `Labor V5.21: worktops, shelves, annotation geometry and Front ownership`. Public Core/meta/executed wrapper/version.json agree, reload/blocked second tab/zero-Core-before-grant/handoff passed at2026-12-05T11:28:24.636Z. Technical rollback source remains V5.20 `cc653d7698985d213c3d3eb19a1166d55d3ade98`; unrelated local notes preserved.

[unknown] Fresh owner acceptance and full expert geometry/quote completeness remain pending. Furniture source40mm versus construction30mm, extraC21door and external coating/route questions remain deferred. Closed shelf8→4 and shelfdepthunknown issues are not actionable duplicates. Evidence: `/Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.21`.
