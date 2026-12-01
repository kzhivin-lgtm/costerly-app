# Costerly: подробный конспект для нового чата,1декабря2026

Это актуальная точка продолжения после Labor V4.11. Единственный backlog:
[TODO](TODO.md). Версии/доказательства: [RELEASE_HISTORY](RELEASE_HISTORY.md),
[DONE_LOG](DONE_LOG.md), [протоколV4.11](LABOR_V4_11_RESTORE_AND_TERMINOLOGY_2026_12_01.md).
Этот конспект не создаёт второй backlog и не разрешает начинать отложенную работу.

## 1. Состояние при переезде и прямое указание владельца

Production runtime: `d1c82ec09e40f4967d2e72c4d573e110c23d1ed0`.
Build: `labor-v4.11-b20261201092737-pdf-tabs-isometric-alignment`.
Рабочий checkout: `/Users/qb/.codex/worktrees/labor-v3-pdf/costerly-progress`,
ветка `codex/labor-v3-pdf`, GitHub `kzhivin-lgtm/costerly-app`.
`/Users/qb/Documents/ChatGPT/Costerly` хранит материалы/outputs/backups,
это не основной Git checkout. Основной старый checkout с существующими секретами
доступен по историческому пути, ключи в чат/вывод не печатать.

Владелец сообщил: Lev1 прошёл, логотипы проверил; заглушки появляются;
Review -> Back to Project проверил, «вроде всё хорошо», «глобально всё хорошо».
Затем прямо запросил полный checkpoint и подробный конспект, особенно несделанного.
Это owner acceptance текущего этапа и основание для checkpoint. Не выводить
отсюда отдельный подробный результат нового PDF, тест Firefox/Safari или ранее
отложенные проверки employee logout/filename. Открытые вопросы не исчезают.

**Единственная новая правка для следующего деплоя:** каждое слово названия в
переходе подтверждения должно начинаться с заглавной буквы:
`Approving: Booth Seat`, а не `Approving: Booth seat`.
Изменять только отображаемую transition-строку, не название предмета в БД,
не его сохранённые данные, цены или approval. В checkpoint эта правка не внесена
в runtime. Отдельный деплой ради неё владелец сейчас не просил.

Работы UI/PDF3.17.4.6 и вкладки3.17.4.7 остаются в существующем блоке.
Labor V4.11, Detection prompt8.4.29, номера работ и версии КП V1/V2 различаются.
Новый major/block и номер следующего деплоя не назначены этим переездом.

## 2. Что произошло с релизами

- V4.4/V4.5: утверждённая шапка Object, превью слева, нейтральное имя/QTY,
  Self Cost справа, разбивка Excl.VAT/VAT/Total, основные действия под карточкой.
  Финальные размеры18px/400 и26px/700, desktop40px, прежние оси. Ранние эскизы
  с32px или кнопками внутри карточки являются историей, не действующим контрактом.
- V4.6: одинаковое вложенное представление деталей в Material/Labor, закрытый
  по умолчанию Project Dashboard, italic пояснения. Коммит `1d0834a6`.
  Сначала push не проходил из-за отсутствия workflow scope у classic PAT.
  Владелец поставил repo/workflow, авторизация затем работала. Не просить токен.
- Появились сообщения о kickout/чёрном Streamlit/loading/Preparing Overhead
  при Review/Back. Владелец обнаружил несколько вкладок и воспроизвёл проблему
  при Cmd+клик. Это объясняет выход из оболочки в отдельную Core-сессию, но
  не доказывает, что все прежние симптомы имели единственную причину.
- По указанию владельца выпущена V4.7 как откат к поведениюV4.5. Номера всегда
  идут вперёд, описание явно говорит, что это откат.
- V4.8 `5808ae1a69fb79fa438955388eb70d074234189d`: вернули согласованныйV4.6 UI,
  Processing icon/title, objects вместо items, убрали серые skeleton-плашки Object,
  разделили Unknown Partner в истории, зафиксировали белый password-eye.
  Владелец предварительно принял Project/Partners. Агент опубликовал раньше
  согласования нескольких вкладок, владелец справедливо возразил. Повторять нельзя.
- V4.9 `fab9fc1a9db87a1a13eaacd09181acd2285b94d1`: согласованные тексты, защита
  нескольких вкладок/публичные ссылки и новый PDF. Полный local/remote1522/11
  и фактическая доставка прошли. Records commit `9b275069...` позже получил
  Navigation9500ms timeout при Profile-ready, код runtime был идентичен.
  Причина unknown, logs сохранены, timeout не ослаблялся, main им не заменяли.
- 1декабря Lev_1.pdf стал падать: `V7.11 presentation render decision is invalid`.
  Владелец связывал это сV4.9, потребовал откат. Выпущена V4.10
  `65d9ea4b98a0aadcb1502bca6a91509b23e9f896`, точное поведениеV4.8, кроме меток.
  User повторил тот же файл и получил ту же ошибку. Откат был выполнен корректно,
  но проблему Detection не исправил.
- V4.11 возвращает **всёV4.9**, добавляет канонизацию изометрии и выравнивает
  Processing/File Review/Profile/Object. Свежий Lev1 теперь прошёл у владельца.

## 3. Detection: подтверждённая причина, исправление и предел доказательства

Сохранены два неудачных usage IDs `1c076a65-b669-4d3c-a3f9-838effc59992`,
`13c846eb-6d8c-4cb9-9a80-3e1bafd2897a` и successful baseline
`1cb9a5eb-664c-436b-bc37-6a45fa329a9d`,30ноября18:23:30UTC.
В baseline два вида `isometric_technical`, в новых ответах те же два вида
`isometric_3d`. Шесть IDs, координаты/crops и iso1->front4/iso3->front4 совпадали.
Валидатор/attachment policy признавали только canonical spelling. Обе версии
4.8/4.9 без браузера принимали baseline и отвергали новые ответы.

`isometric_technical` появился в коде18ноября `eb56dd4c...`, стал attachment-only
политикой19ноября `e0b20646...`. `isometric_3d` не является старым термином
репозитория, поиск Git-history agents его не нашёл. В этой диагностике он впервые
подтверждён в новых ответах модели. Причина изменения spelling моделью unknown.
Не утверждать, что доказано обновление weights, сбой Anthropic/OCR или влияние
вкладок. Схема representation_kind оставалась свободной строкой.

Были проверки параметров/requests: prompts, models, context lengths, tokens,
PNG bytes и OCR candidate/crop audits совпадали. Полного failed OCR package в
ledger не было. Offline first-request4.8/4.9 при cold/warm/concurrent запуске
был одинаковым на контролируемом входе. Один прямой live Discovery из старого
кода4.8 без браузера также вернул isometric_3d. Статус-провайдеры были operational,
что не доказывает неизменность ответов. Нельзя подменять эти факты тезисом
«просто случайность» или спорить с десятками прежних успешных прогонов владельца.

Изначальный draft добавлял alias в общий attachment set, затем был снят перед
откатом. В4.11 принят более узкий контракт: exact `isometric_3d` -> canonical
`isometric_technical` один раз на Discovery ingress до Membership и остальных
потребителей. Исходные spelling/ID/page сохраняются в audit, вход не мутируется.
Неизвестные виды/неверные IDs/цели проходят прежние строгие проверки. Изометрия
не становится presentation_render и не создаёт отдельный предмет/мост между двумя
техническими предметами. Модели, prompts/OCR, финансовые расчёты и call count
не менялись. Код: `agents/schemas/detection_visual_map_schema.py`,
`agents/anthropic_adapter.py`. Negative controls и обе формы входят в Python gate.

Полный offline run_detection_agent с запрещённой socket-сетью воспроизвёл baseline
и оба failed response sets: по одному предмету, те же6 unique View IDs,0 unassigned,
ровно3 provider stubs Discovery/Membership/Same-sheet. OCR взят из сохранённого
успешного package, не объявляется целиком идентичным failed OCR. После публикации
владелец отдельно сообщил, что новый Lev1 прошёл. Это новый production witness.

## 4. Вкладки и маршрутизация: финальное решение MVP

Одна рабочая вкладка. Во всех последующих только заглушка:

`costerly.ai is already open in another tab`

`Please continue working in original tab :)`

Бренд маленькими буквами, смайлик только в конце второй строки. Тот же шрифт
и размер, что Loading, без кнопки Continue here/Try again и без нового сценария
ручного takeover. Ранние предложения таких кнопок отвергнуты владельцем.

При поддержке Web Locks + pageswap activation (проверено Chrome):
рабочий reload сохраняет владельца; следующие вкладки ждут; после закрытия
исходной следующая живая по порядку открытия автоматически активируется.
Закрытые ожидающие пропускаются, reload ожидающей сохраняет очередь и не крадёт
право. Она загружает актуальное сохранённое состояние своего маршрута, не
несохранённый draft другой вкладки.

Без pageswap-сигнала первая работает, другие статически показывают заглушку.
После закрытия первой нужен ручной browser refresh/new entry. Старый form-ответ
«обычная работа без защиты» был переопределён последним прямым решением владельца.
При отсутствии самих Web Locks текущий guard fail-closed, truthful error, без Core.
Нет heartbeat, polling, TTL, service worker или нового серверного session store.

Inline gate идёт до зависимостей. Core iframe в inert template до выдачи права,
иначе BFCache может загрузить его до JS-защиты. Native working/presence locks,
короткий order mutex, notifications release, opaque localStorage/sessionStorage
metadata. Не хранить бизнес-данные/auth в lock record. beforeunload/pagehide,
BFCache и successful reload проверены существующим Screen recovery suite.
V4.11 дополнительно умеет отбросить legacy reservation без protocol2 после
gate-less отката4.10, иначе первый вход мог навсегда попасть в заглушку.

Review/Back/Approve href ведут через app.costerly.ai. Обычные клики используют
прежние bridges. Cmd/Ctrl/middle/copy Approve только открывает read-only маршрут,
GET не подтверждает предмет. Legacy top-level core.costerly.ai перенаправляется
в wrapper до auth. Короткий route_token является opaque ID маршрута, не GitHub
токеном и не заменой авторизации. Не выводить из короткого URL наличие доступа.

Глубокую многовкладочную независимую редактуру/конфликты записей НЕ строили.
Это сознательно ограниченный MVP, не обещать одновременно несколько рабочих сессий.
Проверки автоматические и анонимные production проверили reload/handoff;
владелец подтвердил заглушки и обычный Review/Back. Отдельного подробного ручного
Chrome FIFO3tabs/Firefox/Safari свидетельства нет, не создавать его задним числом.

## 5. UI и PDF: что уже должно сохраняться

Processing: `Reading your file...`, `Detecting objects for the estimate`.
Approve: `Approving: <current object name>` (Title Case пока только следующий деплой).
Sign out: `Signing out...`. Стабильный один transition-state без stacked spinners.
Сдвиг4.11 двигает весь mark/title group, а не меняет gap или размер логотипа.
Processing/File Review/Object:0.1818348em (SVG artworkx19.4823/120, mark1.12em).
Company profile:6.818805px при прежнем42px. Project уже имел crop/left-fit, его не трогали.

Gray native lazy skeletons Object скрыты, служебные bridge не удалены. Unknown
Partner отдельная display-группа, не создание сущности/изменение saved ownership.
Password eye показывает/скрывает пароль, не переключает тему; его светлый фон
закреплён во всех состояниях, включая системную тёмную тему.

PDF: `use_cases/proposal_document.py`. Один native opaque #FFFFFF full-page A4
rectangle первым, поверх native текст/vector. Compact2/3 обычных предмета, итоги
и все EN/HE terms на одном листе. Если нужен новый лист, итоги+все terms вместе,
строки не обрезаются. Нет DESCRIPTION и лишней строки Prices in ILS/excluding VAT.
Commercial Proposal: project одной строкой при наличии места, версия/дата ниже.
Лого автоматически из company catalog/Profile logo_url, нормализованное, snapshot
frozen при выдаче, aspect сохранён, слева, высота от первой до последней contact
строки. Никакого нарисованного заменителя или runtime рамки. Основной текст чёрный,
project name и total bold Plex Mono600/#7E47C4, тонкие neutral-grey линии,
верхнюю линию после шапки убрали, цветной original Costerly footer сохранён.
Деньги используют native U+202F/0.3em, реальные суммы/налоги неизменны.
Выданные раньше PDF immutable, изменение генератора их не переписывает.

Владелец много раз видел beige/grey подложку несмотря на white fill/pixels в
проверенных файлах. Причина восприятия не установлена, нельзя уверенно сваливать
на viewer. Последнее решение: «Ладно, оставляй», принятый sketch интегрирован.
Не возобновлять бесконечные эксперименты с белым без нового свидетельства/запроса.
58 PDF checks и native rendered controls прошли. В последнем принятии нет
отдельного подробного результата ручной генерации company PDF, это точечный
проверочный пробел, а не доказанный дефект и не запрет сохранить checkpoint.

## 6. Проверки, checkpoint и восстановление

V4.11 local1525 Python/11 suites,564.148s; финальный unit1525,18.114s.
Clean exact-SHA remote1525/11,4 shards,256.269s execution, workflow wall294s:
run46618604124, gate142544847305, artifact15472570171.
Artifact SHA256 `891cb7022d524541df6b3d1ec5b19fd2edcef529c5b19ffb170b1654e34c812d`.
CRC/digest/shards независимо проверены. Три browser groups и unit идут параллельно
на отдельных runners, ни один старый suite/assertion/deadline не удалён.
Это около4минут runtime execution, не гарантия жёстких240с полного workflow.

Actual public09:46:35UTC1декабря: Core DOM, wrapper meta, исполняемый wrapper
window-message и version.json совпали сbuild4.11. Второй tab не запросил Core,
рабочий reload и close handoff прошли. Remote strict ruleset27499066,
Actions app15368, обычный publisher, main=d1c82ec0. Нельзя прямой unchecked push main.
Legacy Workers Builds latest142548329875 failure, Pages142545913918 success;
это отдельная старая отложенная интеграция с unknown причиной, не исправлена.

Checkpoint: `/Users/qb/Documents/ChatGPT/Costerly/backups/estimation-labor-v4.11-production-checkpoint-2026-12-01/`.
Runtime tag `estimation-labor-v4.11-production-checkpoint-2026-12-01`, records tag
`estimation-labor-v4.11-checkpoint-records-2026-12-01`. Точный records SHA и terminal
проверки находятся в checkpoint.json/verification, не угадывать их по тексту.
Состав: exact runtime/records ZIP+inventories, Git bundle, manifest, verifier,
1525 restored-unit receipt,4 material frozen controls,3 Detection frozen responses,
вся доступная текущая диагностика/эскизы/attachments и предыдущийV4.3 package.
ВнутриV4.3 сохраненыV3.11/V3.12 и security/SQL/PDF материалы прежнего чата.

Restore только в НОВЫЙ пустой путь:

```sh
python /checkpoint/verify_checkpoint.py --restore /new/empty/path --output /outside/restore.json
python /checkpoint/replay_checkpoint.py --source /new/empty/path
python /checkpoint/replay_detection_checkpoint.py --source /new/empty/path --output /outside/detection-replay
```

Для полного Python добавить --unit --python /locked/environment/bin/python.
Нужно заново предоставить окружение из dependency locks, credentials не входят.
Нет live DB dump, установленного node_modules/.venv или обещания offline SaaS.
DB применённые ACL/nonnegative CHECK и issuance/history сохранять при rollback.
Rollback только новый forward release с новым номером/build через exact-SHA gate.

71 пользовательская строка `notes/LEGACY_WORK_JOURNAL_2026_11_29.md` не коммитилась,
не затёрта, сохранена отдельно patch+full working copy. Её SHA256
`898f188bd8c504686512893337b63d07450e3d13ea10ad34db1b022ee7b8de44`.
Не включать в следующий commit без отдельного указания. Records-only checkpoint
не является новым runtime deploy. Доработку Approving не внедрять во время сохранения.

## 7. Несделанное: самое важное для следующего чата

Список ниже объясняет решения, приоритеты и границы. Точный актуальный статус
держать вTODO, не заводить параллельную очередь.

### Ближайший явно запрошенный UI-хвост

Title Case всех слов в Approving label, только со следующим разрешённым деплоем.
Пример Booth Seat. Проверить точную visible строку, сохранить специальные символы,
сокращения/числа и отсутствие изменения persisted name/approval. Пока не реализовано.
Новая версия приложения сейчас не публиковалась ради этого замечания.

### Запрошено ранее, функционально не сделано

1. **Partner/Project autocomplete, P1.** Подсказки по префиксу/словам/адресам в
   границах компании и выбранного родителя. Выбор связывает существующийID,
   создание сущности остаётся явным, автослияния нет. Иерархия уже реализована,
   не пересоздавать её. Задача не была выбрана для немедленной разработки.
2. **ADD DETAILS по конкретному предмету, P2.** Комментарий текстом/голосом для
   недостающих/неверно привязанных сведений. Пока только disabled-кнопка.
   Нужны правила применения исправлений, сохранение ручных правок и ownership.
   Это не SEARCH AGAIN и не поиск новых предметов.
3. **Настоящий Missing Objects / SEARCH AGAIN, P2.** ВFile Review остаётся
   presentation placeholder/disabled control. Detection после нажатия не реализован.
4. **Project Summary/XLS, P1 blocked,3.16.5.** Закупочный список ВСЕХ материалов
   И работ проекта. Сначала согласовать агрегирование/дубли/единицы/поставщиков
   и столбцы. Не подменять отдельным коммерческим XLS, тот отдельный deferredP3.
5. **Ручная привязка безымянного файла к существующему Project, deferredP2,3.16.6.**
   Unknown display-группа этого результата не закрывает.
6. **Additional Assembly automation, P1 blocked.** LED/профили/проводка/стекло/
   зеркало сверх Block Assembly, нужны нормы/ставки и отсутствие двойного учёта
   supplier work. Ручные часы уже есть, не выдавать их за автоматизацию.
7. **Массив/склейка/coating, P2 blocked.** Базовый Part Coating уже работает,
   расширению нужны утверждённый контракт и ставки. Количество кабеля/коннекторов
   и электрика отдельно deferred, не то же самое, что время Additional Assembly.
8. **Packing Ada B02/B07/closure-A05, P2 pending.** Сначала сохранённые свидетельства
   outputs/ada-labor-v2.15-owner-run-20261125/comparison-summary.json, текущая
   неисправность не доказана. Не придумывать размеры/нормы.
9. **Изолированные preview boxes, P2 pending.** Есть наблюдения Ada о соседнем виде
   внутри crop. Сначала определить конкретный остаток, не менять Naming/доказательства
   расчёта ради маскировки визуального ограничения.

### Явно отложено или требует отдельного согласования

- **Цены готовых зеркал/стекла/ЛКМ и Resolver, P1 deferred владельцем29ноября.**
  МаркерA не доказал потерю цены вV4.2. Лак22ILS/m², стекло по прежней готовой
  формуле, зеркала4mm по принятому допущению ready detail, compatible offer был5mm.
  Предложение агента: сначала совместимая ready-detail цена, иначе C/I base плюс
  обработка отдельным источником. Это изменение политики НЕ утверждено.
  Сохранить толщину/единицы/VAT/минимумы/physical quantities/once-only allocation.
- Aluminium/PVC/glazing pilot/catalog/Resolver отдельный deferredP1 результат,
  не автоматическое расширение обычного мебельного металла.
- Construction Scenario Library/Staff Admin, P1 blocked,3.17.2.8: нужен контракт
  сценариев/материалов/труда/доказательств/редактора/аудита. Не придумыватьSKU/цены.
- Scan PDF с несколькими invoices, deferredP2,3.16.7. Обычный Price Sources уже есть.
- Legacy XLS и Cancel extraction manual check, deferredP2,3.17.2.12.
- Ручная filename-проверка кавычек/кириллицы/иврита и employee disable/logout при
  двух сессиях, deferredP2. ACL/CHECK и автоматические проверки есть, отдельной
  ручной приёмки нет. Нельзя закрыть её общим «всё хорошо» интерфейса.
- Никакого постоянного auth heartbeat: отменён владельцем. Текущий employee logout
  process-local one-shot; production replica topology и distributed revocation
  не подтверждены. Не начинать redesign auth в UI-правке.
- Три ступени reconnect (тихий reconnect -> restart embedded app -> full reload)
  обсуждались, но НЕ внедрены. Принят аккуратный текущий outer reload; прежний
  наблюдавшийся5.6s не является SLA. Не объявлять новую recovery architecture.
- Дальнейшее ускорение переходов/reload/APPROVE deferred: текущая скорость была
  приемлема владельцу, Admin наименьший приоритет. Не начинать по собственной инициативе.
- Rare Last Estimate after deploy, Profile-ready delay, надпись Loading/Updating
  слева сверху: конкретный свежий свидетель/URL/тайминги являются триггером.
  Не считать устранёнными и не слать слепые повторные запросы.
- 9b275069 Navigation timeout: последующие4.10/4.11 тот же обязательный scenario
  прошли. Корневая причина старого отказа unknown; сохранить evidence, вернуться
  при повторении, не держать старый main=fab9 как текущее состояние.
- Legacy Workers Builds снова failure, Pages/gate/actual delivery успешны.
  Отдельная deferred инфраструктура; не отключать интеграцию/правила молча.
- Полная таблица UI rule -> scenario -> gate deferred до завершения этапа построения
  интерфейса. Текущий mandatory gate продолжает действовать.
- Старые Profile feedback/errors, AI Confidence и остатки старых Resolver/CNC/
  Detection benchmarks требуют сверки конкретного запроса, это не активный общий аудит.

### Точечные ручные пробелы, не автоматически новые баги

В прошлых TODO были отдельные приёмки Adda вместо ФорматA3, Materials families,
numeric editing/Ignore/Save/Approve и итогов; общий успешный текущий прогон не
является детальным логом каждого значения. LF1 Bus seat,seating fallback уже
принят отдельно, не ломать. Статусы ручных отдельных свидетелей уточнять при
соответствующем новом запросе, не превращать исторические unknown в утверждение,
что текущий релиз сломан или что нужен новый полный аудит.

## 8. Как работать дальше

Владелец крайне недоволен медленной работой, бесконечными проверками одного и того
же и повторными вопросами, доступными из кода. Нужны короткие содержательные
обновления и автономное выполнение одобренного. Не публиковать до согласования
scope/UI, как ошибочно случилось с4.8. Не выбирать молча consequential fork.
Тесты, live browser delivery и приёмка owner/modeloutput являются разными фактами.
Каждый отчёт начинать конкретной оценкой результата, material labels verified/
likely/hypothesis/unknown. Не писать em dash. Сохранять единственныйTODO.

Работа начинается с этого handoff/TODO, текущего git status, relevant owning code
и обязательных AGENTS/UI_GUIDELINES/tests/ui/README. Не перечитывать весь архив.
Не делать новую worktree без необходимости. Не использовать чужие unrelated edits.
Проверки сохранять, deadline не поднимать ради зелёного результата. При failure
читать exact job logs/artifact, не просить владельца присылать email.

Runtime publish: `tools/promote_ui_release.py SHA --publish` после trusted exact-SHA
UI release gate. Обычный push candidate branch, не force main. Стоящий в системе
classic PAT был обновлён repo/workflow. Не печатать credentials и не просить их в чат.
Temporary auth/monitor scripts не являются обязательной частью продукта; при
переезде опираться на normal Git identity и checked-in tools.

Рекомендованный следующий шаг: когда владелец разрешит следующий набор изменений,
включить маленькую уже запрошенную правку Approving Title Case. Из более крупных
продуктовых задач рекомендовать Partner/Project autocomplete, чтобы уменьшить
дубли. Рекомендация не является разрешением начать её автоматически.
