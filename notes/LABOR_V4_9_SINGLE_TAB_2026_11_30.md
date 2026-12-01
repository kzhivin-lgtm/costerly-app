# Labor V4.9: тексты и одна рабочая вкладка

Статус: implementation/verification active, runtime commit/deploy pending.
Работы3.17.4.6 (тексты),3.17.4.7 (вкладки, следующая свободная ссылка текущей
legacy цепочки после сверки GitHub main/записей; major/block не меняются).
База: runtime5808ae1a (V4.8), branch records eedf1ee4. Последний полностью
принятый checkpointV3.11, partialV3.12/V4.3 защищены. Нового checkpoint нет.

## Разрешение и границы

Владелец принял Processing/Approve copy, добавил Signing out и запросил сначала
согласовать UI/поведение вкладок. Изолированные эксперименты обнаружили takeover
при reload у bare queue и ограничение reservation1500ms при guard2300ms.
Агент ошибочно заменил согласованный автозапуск ручным Continue here. Владелец
отверг эту замену и уточнил UI. Текущая граница: локально проверить автоматическую
передачу после close и сохранение рабочей вкладки при reload, без кнопок. Не
commit/deploy до согласования полного результата. Номер4.10 исправлен владельцем
на4.9, релиз4.10 не назначен и не опубликован. Reconnect и другие backlog задачи
не входят в scope.

## Одобренный результат

- Processing: Reading your file... / Detecting objects for the estimate.
- Approve cover: Approving: <реальное текущее название>, безопасный textContent,
  перенос длинного имени. Результат/ACK/failure/retry не меняются.
- Sign out cover: Signing out... до готового Login, без изменения auth операции.
- Второй публичный app документ: существующая иконка, costerly.ai is already open
  in another tab, затем Please continue working in original tab :) . Одинаковые
  шрифт и размер обеих строк. Смайлик только в конце второй строки. Без кнопок.
- До права на работу Core iframe/auth/model/session не запускаются. Закрытие
  рабочей вкладки автоматически запускает одну ожидающую, остальные ждут.
- Reload рабочей вкладки сохраняет её право, reload ожидающей его не отбирает.
  Background/offline не равны закрытию. Драфты между вкладками не передаются.
- Scope origin/browser profile, не аккаунт и не другие устройства. Выбор
  технического механизма ещё не прошёл критерий целиком и не опубликован.

## Публичные входы

Review/Back href теперь public wrapper, normal clicks сохраняют existing native
bridge. Approve href read-only: modified click/copy не выполняет approval GET;
обычный click сохраняет запись+ACK. Meta/Ctrl/middle не запускают submit/discard
callbacks исходного Object. Legacy non-embedded Core сначала hop в wrapper до
init/auth. Streamlit context.url не включает query, поэтому исходный маршрут
берётся из query_params до очистки; unsafe mutation поля не копируются.
Embedded Core route hops используют строго origin/source-проверенное сообщение
существующей оболочке; direct Core hop использует проверенный public app origin.
Новые public href подготовлены для будущего gate до Core. Сам guard снят из draft. Legacy direct Core может показать
короткий собственный bootstrap до hop, это не устранение bootstrap Streamlit.
Открытые старые wrapper builds мигрируют существующим version recovery; новый
lock не объявляется ретроактивной защитой уже запущенной старой оболочки.

## Защищённые сценарии и проверка

V4.8/V4.6 layout, материальные суммы/драфты/Save/APPROVE, frozenPDF, auth/доступ
компании/refresh/recovery, busy/versions/legacy navigation, numeric cancellation,
mobile/zoom и явные failure/retry остаются обязательными. Никаких DB/schema/model
изменений. Full local+clean exactSHA remote gate, тот же trusted strict/no-bypass,
те же11 browser suites плюс новые assertions в Screen recovery и unit URL checks.
Unit, synthetic browser, actual public delivery и fresh owner acceptance различны.

Trigger/scope/cost ещё требуют выбора работающего механизма. В app draft нет
нового lock/timer/polling/worker: отвергнутый ручной guard снят. Любое добавление
должно определить trigger, cancellation и стоимость одновременных ожидающих.
Core legacy hop только known Core host до auth; обычный embedded путь сохраняется.

Публиковать только штатным publisher после точного успешного SHA gate. Перед
каждым commit стандартный validated local backup, исходный legacy journal не
стейджить/не переписывать. Source/doc receipts хранить в labor-v4.9-verification.


## Исторические проверки отклонённого ручного эксперимента

Screen recovery targeted passed с реальным Streamlit: single-tab/Core/auth gate,
late guard2300ms без takeover, ordinary reload/offline, Cmd/Ctrl Review/Approve,
legacy top-level/embedded Core hop до auth, одновременные Continue, явная смена
владельца после close, Back/history без возобновления старого Core, unsupported
lock failclosed. Сохраняются password light/dark, Sign out, failure/retry и
старые доступы/role checks. Новый unit URL contract10 checks passed.

Диагностика Back: page show persisted=false, однако Chrome восстанавливал
parser-created iframe из session history до JS,74 Core requests. pagehide remove
сам по себе причину не устранил. Корневая правка: iframe находится в инертном
HTML template; clone/src/вставка происходят только после grant. Короткий повтор
подтвердил0 Core requests при blocked Back, полный targeted тоже прошёл.
Source context.url исключает query; legacy destination теперь читает
query_params до main очистки. Это проверено настоящим Core hop и unit.
Ошибки harness (single-page owned context, opener-less native tab event,
слишком узкое ожидание только token route) исправлены по фактическим данным,
без снятия old assertions. Cmd route сравнивается с точным исходным public href.
Evidence: targeted-fresh/screen-recovery.json, history-diagnostic.json,
second-tab screenshots. Полный local/remote/delivery всё ещё pending.

Первый полный unit run1515 passed/1 failed: cycle readiness test считал старые
relative href вместо активных Review ссылок. Сохранены прежние0/1/2 ready checks
и все timing/TC assertions; HTML parser дополнительно проверяет public HTTPS,
Object destination и target_top. Это явная смена href scope, не снятие readiness.


## Коррекция владельца: ручной вариант отклонён

Владелец уточнил после макета: costerly.ai lowercase, heading без смайлика,
Please continue working in original tab :) тем же шрифтом и размером. Затем
подтвердил, что согласовывался автоматический старт второй после close первой,
при reload первая сохраняется. Агент ошибочно заменил это кнопкой Continue here.
Все вышеописанные manual scope/receipts теперь относятся к отклонённому локальному
эксперименту, не к согласованному релизу. Guard/manual harness сняты из app draft
с сохранением evidence в rejected-manual; остальные одобренные тексты/route work
остаются uncommitted. Auto механизм проверять локально. Коммитов/деплояV4.9 нет.


## Локальная проверка после коррекции владельца

Вопрос: сохранить автоматический close handoff и reload владельца без таймаута,
который может отдать управление живой, но медленно загружающейся вкладке.
Изолированный pageswap-прототип: пять reload сохранили владельца, после обычного
close следующая стала рабочей автоматически за39ms в одном локальном измерении,
после её close третья тоже запустилась. Reload с guard2300ms сохранил владельца.
Но close replacement document до окончания bootstrap оставил старый reload
reserve и вторую вкладку на заглушке. Проверка провалена; вариант не интегрирован.
Отдельная проверка закрытия до любого inline-script воспроизвела ту же границу.

Проверка ServiceWorker Client API не является принятым архитектурным изменением.
В отдельном localhost browser context, без product source, prototype прошёл
обычные быстрые reload/close и close во время HTML/первого script, но не прошёл
reload с первым script2300ms. Chrome fetch events не содержали replacesClientId,
поэтому proposed mapping старого document client к новому не сработал. Быстрые
reload-прохождения не доказывают сохранение владельца при задержке. Worker lifetime,
restart/persistence, другие browsers и интеграция не проверены. В app нет worker.

Evidence в labor-v4.9-planning: auto-identity-navigation-probe.json (named-window
lookup создал новую about:blank, не нашёл чужую noopener вкладку),
pageswap-auto-reload-results.json, worker-auto-reload-feasibility.json. Оба новых
прототипа частичные. Полный критерий3.17.4.7 остаётся непроверенным/незавершённым.
ProductionV4.8, V4.9 commit/deploy отсутствуют.


## Дополнение владельца: PDF Adda, локальная правкаV4.9

Владелец прислал Downloads/Adda_V1.pdf:2 A4 страницы, на первой2 предмета и
Delivery/Installation, на второй только итоги/EN+HE условия. Затем прямо запросил
убрать Prices in ILS, excluding VAT, чуть поджать шапку для обычных3 предметов,
оставлять итоги/все условия вместе и гарантировать непрозрачную белую бумагу.
Требование продолжает существующий PDF-результат3.17.4.6. Никакой публикации до
согласования автоматических вкладок и полного релизного gate.

Исходный визуальный макет: Desktop/SAMPLES/ADA-WHITE-VECTOR.pdf. Поздние
согласованные English-only heading, version/date и6 строк условий изV3.3 сохраняются.
Визуальное/нативное сравнение: исходный title IBM Plex Mono Medium22.5pt,
текущий Regular21.5pt; имя12.75->12.3pt и итог21->20pt. Превью-рамки в раннем
макете есть, в текущем renderer нет. Восстановление этих ранних деталей в
текущую локальную правку не включено; последние прямые инструкции владельца
касаются белой бумаги, удаления VAT-note и компактности. Иной logo является содержимым frozen input;
по полученному файлу нельзя доказать, что Profile logo подменён генератором.
Финансовые различия образца/нового файла не переписывались: Delivery1900->4293,
Installation4500->6440, Total58214->63327. Все значения новой Adda сохранены.

Контроль с теми же извлечёнными input/assets воспроизвёл2 страницы до правки.
Confirmed cause: перед итогами y534.6+215pt > bottom708pt, поэтому ensure переносил
целый блок. Source renderer не менялся вV4.8; это не доказательство свежей
регрессии последнего деплоя. Новая правка: top logo48->36, видимая высота71 и
левый край51 сохранены; уплотнены header whitespace и строки, удалена VAT-note,
общие размеры текста и18pt term pitch неизменны. Два предмета нового Adda,
три обычных и короткие optional Partner/Client помещаются на один A4.
При длинных данных/крайне широком logo многостраничность разрешена; итоговый блок
не разрывается. Ранние issued PDFs/DB/Profile не менялись.

Белая бумага уже присутствовала в исходном PDF как full-page RGB white drawing.
Новый renderer явно задаёт fill_opacity=1/overlay=False, без дублирования белых
слоёв и без full-page bitmap. Отрисовка/краевые пиксели RGB255/255/255 и native
text проверены. Причина perceived-grey в просмотрщике unknown, не закрыта.

Первый профильный run51pass/1fail: старый four-row fixture перестал создавать
вторую страницу после уплотнения. Добавлены реальные6 строк term conditions в
тот же fixture, все assertions отсутствия пустой таблицы сохранены. Новый compact
fixture сначала использовал сверхширокий Costerly wordmark: это включает ранее
согласованный перенос контактов под logo, не обычную шапку. Fixture уточнён до
обычного3:1 logo, отдельные широкие aspect/no-overlap проверки сохранены.
Итог57 PDF checks passed. ПолныйV4.9 gate/actual public generation не проверены.

Evidence: output/pdf/adda-v49-format-review/, исходные PDF не перезаписаны.
Before/after controls содержат частную локальную реконструкцию из присланного
PDF, не полный production snapshot и не новая выданная версия проекта.
Третий предмет является явно синтетическим control, не новым найденным предметом.


## Следующий эскиз PDF: область нормализованного Profile logo

Владелец отверг perceived paper grey в локальном образце, это не закрытый пункт,
несмотря на white-fill/PNG pixel checks. Попросил уменьшить logo до области,
совпадающей по высоте с контактами от Herzl100 до последней строки website,
показать его прямоугольник, убрать DESCRIPTION, сохранить version/date.
Уточнил: logo не рисовать, автоматически вставлять нормализованный из Profile.

Отдельный sketch-v2/draw_sketch.py наследует renderer только для review PDF,
не меняет runtime. Рамка x51..286, y39.561..98.687, высота59.126pt совпадает с
контактами. Внутри рамки artwork отсутствует по последнему уточнению. В будущей
интеграции источник тот же frozen normalized Profile logo, aspect-preserving
contain в области, без обрезки, растяжения и ручного изображения. Очень широкая
artwork вписывается по ширине, оставаясь внутри высоты области.
Эскиз трактует заголовок Commercial Proposal: Adda на одной строке; версия и
дата ниже, DESCRIPTION отсутствует. Это видимый reversible sketch, не новая
молчаливая публикация. One A4, native text, прежние суммы и все6 условий.
White opaque fill присутствует, восприятие фона владельцем остаётся открытым.
Артефакты: output/pdf/adda-v49-format-review/sketch-v2/, PNG/PDF/header crop/
verification JSON. Commit/deploy отсутствуют, app source этой итерацией не менялся.


## Эскиз PDFv3: чёрный текст, белая бумага, два акцента

Владелец принял область logo, потребовал default left align для любой формы
(с сохранением пропорций), отверг бежевые фон/текст/линии. Чёрный#000000 везде,
кроме сиреневых Adda и итоговой суммы. Один полностью белый прямоугольник
под всей страницей, все элементы поверх него. Приёмка белого в viewer ещё не дана.

Отдельный sketch-v3/draw_sketch.py создаёт новый A4 со сплошным непрозрачным RGB
white rectangle как drawing seqno0. Остальной native текст только black или
#7E47C4; единственные видимые lilac text spans Adda и ₪63 327. Rule/frame/footer
artwork black. Исходный brand SVG не переписан: sketch перекрашивает его копию
в памяти. Logo не рисуется: review frame, источник будущей вставки прежний frozen
normalized Profile. Проверены left x51 и сохранение aspect для square/3:1/6:1.
Пустая область по-прежнему равна высоте правого контакта59.126pt.

Нативные проверки: один A4, прежние суммы/условия/шрифты, DESCRIPTION/VAT-note
отсутствуют, ровно один full-page fill и он WHITE/opacity1/seqno0. В PDF нет
бежевых vector/text цветов; исходные технические preview images не переделывались.
MuPDF и Poppler visually inspected, Poppler exit0/stderr empty. Первое сравнение
accent spans учло автоматически выделенный PDF whitespace, проверка уточнена до
видимых непустых spans; дополнительные цветные символы не игнорируются.

Артефакты output/pdf/adda-v49-format-review/sketch-v3/: native PDF, opaque PNG,
header crop, exact geometry/palette JSON и воспроизводимый script. Только review
артефакт, app source/production не менялись, commit/deploy не выполнялись.


## Эскиз PDFv4: жирный Adda, узкие тысячи и вторичные линии

Владелец требует Adda жирным тем же сиреневым, что итог, сравнить ширину пробела
между группами тысяч с production; разделители сделать второстепенными серыми,
не привлекающими внимание; убрать самый верхний после logo/контактов. Нижний
Costerly logo вернуть к исходным цветам. Это supersedes v3 black footer/rules.

Независимо прочитан текущий GitHub main: version.json labor-v4.8..., Project
objects_pricing.py blob be8f353678da31282aa1dc158397afe7b89572fd и Object
object_detail_view.py c0731556c824c8f2f6c14514c1782be005e5e589 используют U+202F.
PDF proposal_document.py blob13d611dce7c7fa514aa10ce5460775194e5fea79 money заменяет
comma на обычный space, а clean конвертирует U+202F/NBSP в обычный. Это различие
production UI/PDF, не новая регрессия spacing от sketch.

Local headless browser с существующим Plex400 TTF и UI font stack при20px:
обычный пробел12px, U+202F6px. Результат money-spacing-browser.json. Это локальный
font control по production source, не измерение authenticated live owner DOM.
Шрифты PDF не имеют native U+202F glyph. Изолированный native PDF probe проверил
сужение невидимого space при прежних цифрах и ActualText U+202F:20pt ->6pt,
copy/select возвращает узкий nonbreakable character. В sketch-v4 это0.3em против
старых0.6em, включая width/alignment и все9 money separators, не обычный текст.
Новых видимых шрифтов, изменения сумм/округления нет. В production ещё не внесено.

V4 sketch: Adda boldmono600 как итог, одинаковый#7E47C4; основная типографика
black, rule neutralRGB.84/width.4pt. Top rule отсутствует. Нижний SVG используется
полностью неизменённым, с brand purple+dark wordmark, без monochrome transform.
Logo placeholder/profile/left alignment и общий A4/данные сохраняются. Native
white full-page fill один, opaque/seqno0. Owner white perception не подтверждена,
после повторных неуспешных white-layer действий дальнейший диагноз требует знать
путь отображения. Async вопрос PNG/PDF/both задан, ответ pending.

Verification: one A4, все исходные суммы/6 terms, Adda и итог Semibold/одинаковый
цвет; narrow char readback и measured widths3.6/6pt, верхней rule нет. MuPDF и
Poppler inspected, Poppler exit0/stderr empty. Артефакты sketch-v4/ и spacing JSON.
App source этой итерацией не менялся. Без commit/deploy, общийV4.9 ещё не готов.


## Владелец оставляет текущий PDF и просит резюме релиза

«Ладно, оставляй» относится к текущему sketch-v4. Владелец уточнил, что company
logo берётся из каталога компании. Это существующие companies.logo_url и
load_company_logo_bytes, не новая параллельная logo-система. Нормализация прежняя,
geometry/left containment новая; artwork и данные замораживаются при выдаче PDF,
старые выданные файлы не меняются после смены Profile. Рамка только в sketch.
Текущий дизайн оставляем для интеграции, дополнительных белых слоёв/расследования
viewer сейчас не добавляем. Причина perceived beige unknown, не объявлять её
починенной. White-fill/source verification сохраняется отдельно от owner decision.

Пользователь запросил общий состав следующей4.9 вместе с PDF, а не немедленный
push/deploy. Scope:3 текста, одна рабочая вкладка с auto-close handoff и reload
retention, public wrapper routes/modified links, принятая PDF-перестройка. Нового
reconnect/DB/model/price scope нет. Tabs весь критерий ещё не проходят, final PDF
пока artifact и требует переноса в app, полный релизный gate ещё не завершён.


## Владелец запускает4.9 и уточняет окончательную совместимость/FIFO

Прямое разрешение: «Okay, делаем четыре девять, поехали». Окончательное уточнение
после противоречивого ответа старой формы: одна рабочая вкладка во всех browsers.
Где доступны reload signals, после close автоматически следующая по порядку
открытия; где нет, остальные остаются статичной заглушкой, без кнопок. Ручной
browser refresh/new entry после release может стать рабочим. Вариант unrestricted
multi-tab в unsupported browsers не выбран. Prototype unsupported locks fail closed
через существующий truthful error, а common Firefox/older Safari с Web Locks
получают static mode. Capability detection проверяет и activation, без UA sniff.

Новый supported-path локальный опыт нашёл раннюю причину прежнего orphan: pagehide
не всегда вызывается при close незагруженного документа. Ранний inline gate
получает native working right до внешнего/main bootstrap; beforeunload чистит
metadata пока real lock ещё удерживается, pageswap резервирует настоящий reload,
pagehide отменяет запросы и освобождает роли. Close во время guard2300ms проходит.
Нет увеличенного lease, heartbeat/polling, worker или DB/server изменений.

Для строгого FIFO каждый automatic документ регистрирует order под коротким
native mutex и держит presence lock. Working grant проверяет live presence через
native query; младший ждёт native release старшего. На reload order сохраняется,
копирование sessionStorage при обычном new-tab navigate не наследует authority.
Ожидание release отменяется pagehide; beforeunload без actual leave не отдаёт
удерживаемый real working lock. Есть единственный pending/retryRequested latch,
чтобы не потерять release/storage notification во время завершения native request.
Стоимость: регистрация только при initial/full navigation, одно presence на
документ, один working grant, event-driven release waiting. Обычные in-app клики
не ждут этого и не создают запросов/таймеров. Blocked не запускает Core/auth.
Inert template исключает раннее history iframe restore, BFCache возвращается
через reload+gate с truthful Loading cover.

Targeted native Streamlit receipts: automatic-targeted-1 passed100.752s,
automatic-and-static-targeted78.200s, fifo-and-static-targeted102.155s. Это distinct
source iterations, не full gate. Новые final cases включают failed outer reload,
closing a waiter and restoring order. Отдельный source-exact failed network probe
current-gate-failed-reload.json: beforeunload, no pageswap reservation; next becomes
active, closing error tab не отнимает его. Source hash receipt full-final-1 сохранён.

Final PDF source интегрирован,58 профильных checks pass. Company logo pipeline
не заменён, immutable snapshots и старые files защищены. Новые runtime-candidate
Adda2/3 controls one A4, Poppler exit0/empty stderr, MuPDF inspected. Нормальные
денежные символы/цифры не сужаются: только пробел0.3em с native ActualText U+202F.
Длинный project heading переносится без clipping, цветной bold title сохраняется.
Approving test сравнивает source textContent имени, не CSS uppercase innerText.

Build labor-v4.9-b20261130214824-pdf-tabs-detection-v8.4.29 синхронизирован Core/
wrapper/meta/version. Полный local full-final-1 выполняется; не объявлен пройденным.
Коммитов/push/main promotion этой реализации ещё нет. Старый legacy journal user
hash и непредметные изменения сохраняются, node_modules не стейджится.


## Final local gate passed, candidate not yet published

Full-final-1:1522 Python checks (30 existing warnings), all11 original browser
suites,757.951s, exit0. Source hashes confirmed unchanged through execution;
only README contract prose changed during the run. Afterwards a stale new-test
comment was corrected, Python AST identical, with no behavior/assertion change.
local-source-verification.json records that distinction. User legacy journal
SHA256898f188bd8c504686512893337b63d07450e3d13ea10ad34db1b022ee7b8de44 unchanged.
Screen recovery112.443s includes real FIFO/reload/failed-network/static/manual
refresh controls. Browser layout390 and1280 inspected; no Core/auth before grant.
All runtime sources will remain unchanged for exact-SHA remote verification.

Latest asynchronous owner form also explicitly confirms static mode: first tab
works, others keep placeholders; after closing first, manual browser refresh.
No new compatibility choice remains. Next: validated standard backup, candidate
commit/push, exact-SHA trusted gate, normal publisher, actual Core/wrapper checks.
Production remainsV4.8; no owner production acceptance or new checkpoint claimed.


## Archive size decision pending, before candidate commit

Standard guard rejected5264458bytes against unchanged5242880bytes. Additional
lossless compression probe on36 largest text entries saved428bytes, insufficient.
Affected TODO was reconciled to current criteria instead of retaining obsolete
sketch statuses, with full history in this protocol. Review archive5262975bytes,
926entries, SHA25677d56580cc416bf898d5d02d43f9749c8bd852f9135d5dd2f452f68eac5f4af3:
CRC and every included file byte verified, unchanged standard exclusions. The
only failed criterion is size,20095bytes over the existing5MiB guard. Owner asked
for a release-specific5.1MiB allowance through async question. Until answered,
no guard change, commit, candidate push or publication. Source tests remain passed.


## Owner approval,1December2026

Explicit answer: «Да, для4.9 разрешить до5,1МиБ». This permits the release4.9
backup ceiling5347737bytes, with the same standard archive builder, full contents,
exclusions, CRC and byte checks. The release wrapper supplies this one-off value;
tools/create_backup.py retains its ordinary5MiB default for other work. This also
covers the4.9 delivery-record commit. No product/runtime change is involved.
Resume validated backup, commit, exact-SHA gate and normal promotion.


## Published exact-SHA release,1December2026

Runtimefab9fc1a9db87a1a13eaacd09181acd2285b94d1, build
labor-v4.9-b20261130214824-pdf-tabs-detection-v8.4.29. Archive5263663bytes,926files,
CRC/all bytes/unchanged exclusions verified under explicit release-specific5.1MiB
approval. All30 staged files match commit; unrelated legacy journal remains unstaged.
Full local1522/11:757.951s. Clean exact-SHA remote1522/11, four shards strictly
recomputed,233.838s execution/268s workflow46596549826, gate142468922667.
Artifact15461587906 SHA256df7371a7aa06c58b8af2ef021442a635870341b099762a4962b792da3b551883.
Normal publisher verified trustedApp15368/active strict no-bypass27499066 and
promoted exactSHA. Post-promotion main/enforcement reconfirmed. Public actual
Chrome anonymous07:22UTC: Core/meta/executed wrapper/version.json one matching
build, frame ready, second tab no Core requests, working reload preserved, close
starts next tab. No authentication/model call/business write in this public probe.
Pages142470174595 success; legacy Workers142471893321 failure remains deferred.
Receipts: remote-candidate/official-gate-verification.json, public/public-delivery.json,
remote-enforcement.json, candidate-backup-verification.json and source hashes.

Owner fresh screenshot09:25 shows RFQ Detection visual-registry validation failure.
Delivery is technically verified, owner cycle acceptance is not. Detection source
was not changed by4.9. Error has multiple validator branches; cause unknown until
its actual payload is inspected. Auto-review rejected reading existing main-checkout
Supabase credentials/raw production diagnostics without explicit consent. User
question sent, no bypass or repeated read pending that consent. New incident is
recorded in authoritative TODO, no Detection repair/deploy or accepted checkpoint
claimed by these release records.


## Owner stops4.9 and requests actualV4.8 rollback,1December2026

Explicit instruction supersedes the proposed4.10: roll production back to4.8,
then investigate later. Product and test files are restored byte-identically from
5808ae1a, including original1506/11 contract. Remove only4.9-only runtime/tests;
retain current docs/history and unrelated owner legacy journal. No forced main
push. Gate, standard backup and normal publisher remain required. Unpublished
alias draft saved at detection-render-decision-2026-12-01/unpublished-alias-fix.patch.
No further model call or diagnosis work during rollback. Earlier one live
Discovery call from isolated4.8 produced isometric_3d as well; raw evidence stays
local. This does not substitute for the owner's whole production cycle.

Owner final naming correction: deploy as LaborV4.10, description rollback toV4.8.
This supersedes the literal4.8 deployment label, not the restored product code.
