# Done Log: выполненные результаты

Актуальный журнал результатов, сгруппированный по продуктовым областям.
Дата, версия и доказательства указываются у результата. Подробный состав каждого
релиза находится в [журнале версий](RELEASE_HISTORY.md), незавершённые проверки
в [ToDo](TODO.md). Исходный полный журнал сохранён
[без потери записей](LEGACY_WORK_JOURNAL_2026_11_29.md#source-done).

Запись здесь закрывает описанный результат, а не автоматически весь релиз.
Техническая проверка и пользовательская приёмка различаются. Неизвестный исход
старой задачи не считается выполнением. Старые номера работ сохранены, новая
нумерация для миграции не вводится.

## Detection 14.13 · 30 December 2026 · accepted staging checkpoint through block 7

The owner closed 7.10 and block 7. The integrated selector and queue matched all 18 frozen handoffs and 88 synthetic scenarios. Includes 7.4 in 7.3 and 7.9 in 7.8. Preserve 7.5 and 7.7. Two Floor 06 runs and TV Unit verified the [accepted boundary](DETECTION_V14_13_STAGING_CHECKPOINT_2026_12_30.md) on QA. The [benchmark](DETECTION_BENCHMARK.md) separates candidate transport from open Membership work.

## Detection 14.12 · 30 December 2026 · comparison trial

[verified] The final offline 6.3 and 7.1 experiment meets the comparison criterion. The integrated 7.6 comparator retained the 36 useful perturbed comparisons missing at baseline. All 873 size controls passed with and without vectors. Supplemental sources do not start or merge an item. The full staging cycle remains a separate acceptance step. See the [benchmark](DETECTION_BENCHMARK.md).

## Detection 7.5 · 30 December 2026 · closed unchanged

[Owner decision] Keep Geometric Similarity as deployed in 14.11. The proposed follow-up on precision and repeated positions is withdrawn. Continue with 7.6 Projection Compatibility.

[verified] Replayed 1,051 comparisons across eight inputs, checked 20 synthetic cases and reproduced the results independently of Python hash order. Raw 7.3 weights reduced first-place ties but lost precision distinctions. See the [benchmark](DETECTION_BENCHMARK.md). No runtime change or deployment.

[Historical diagnostic] Comparing the legacy view pool to the accepted 7.1 and 7.2 inputs, 16 of 36 earlier dimension chain matches became ambiguous. Twelve had multiple views supplying a chain and four had multiple views supplying the total. All constituent lengths remained bound. This predates the 7.3 adapter. See chain-audit.json. No pair quality verdict.

## Detection 14.11 · 30 December 2026 · staging comparison

[verified] Both fresh documents and a second Floor 06 run were frozen and compared with 14.10. The merged fingerprint preserved all 183 distinct document controls. Replay of the same new inputs through both versions matched all 3,449 links. Floor 06 recovered 83/85 matches in 201.5 s. Type and elapsed time remain variable. See the [benchmark](DETECTION_BENCHMARK.md). The owner treats 7.3 with 7.4 as closed.

[verified] The follow-up investigation covered 11 completed OCR stages, 20 local pipeline trials and four local page-order passes. A third 14.11 Floor 06 attempt failed after OCR. Reproduced the 7.2 KeyError on both versions and verified an isolated candidate against eight saved inputs. The incident remains active in [TODO](TODO.md). No deployment or new release.

## Detection 14.11 · 29 December 2026 · isolated staging

[verified] Integrated the approved four simplifications and merged fingerprint through 7.4. Retired the unused 1.5 line reader identified on 27 December along with the superseded census, independent dimension graph, unit branch and unused context helpers. Replayed five saved inputs with unchanged measurements and calibrated scores. See the [benchmark](DETECTION_BENCHMARK.md). Both gates passed and the [QA release](RELEASE_HISTORY.md) was verified at cd80afad. Fresh results are recorded above.

## Detection 14.10 · 29 December 2026 · 7.1 through 7.3 accepted on staging

[verified] The owner accepted Dimension Selection, Dimension Normalization and the unified Dimensional Fingerprint on QA after Floor 06 a1d50e5b and TV Unit f709ab2e. Both fresh datasets were frozen and replayed for 7.4. The [dimension handoff](detection_14_dimensions.md) also passed on three previous inputs. Both gates and the [QA deployment](RELEASE_HISTORY.md) passed at 165cf7d7. See the [benchmark](DETECTION_BENCHMARK.md) for the separate live evaluation.

## Принято владельцем

### Detection 14.9, 29 December 2026

The owner accepted the [staging checkpoint](DETECTION_V14_9_STAGING_CHECKPOINT_2026_12_29.md) at `d47f3fcc` through Membership Input. All 179 issued island IDs across two Floor 06 runs reached the primary inventory with their final Type, Role and crop. Keep grouping evaluation separate. Block 7 starts in a new conversation.

### Detection 14.3, 28 December 2026

The owner accepted the [staging checkpoint](DETECTION_V14_3_STAGING_CHECKPOINT_2026_12_28.md) at `2919ef9` through OCR rereading. Membership design resumes from this baseline.

### Detection 12.5 для Calculation, 17 декабря 2026

Владелец выбрал 920c95be как базу на staging. [Сравнение 12.4, 12.5 и 12.6](DETECTION_V12_5_STAGING_CHECKPOINT_2026_12_17.md). Ветка эксперимента 12.6 сохранена, направление закрыто. Точность на квартире частичная. Прод не менялся.

### All Projects V8.2, принят проход регистрации

[verified] 11 декабря 2026. Владелец подтвердил рабочее создание компании и показал полученное письмо. В рабочей телеметрии один trace содержит запуск штатной заглушки, готовность Company Profile и снятие слоя. Полный исходник, свидетельства релиза и возврат сохранены. Следующие три правки остаются в TODO. [Чекпоинт](ALL_PROJECTS_V8_2_PRODUCTION_CHECKPOINT_2026_12_11.md).

### Labor 7.3.5, принят Furniture 1

[verified] 10 декабря 2026, работа 3.17.4.43. Владелец принял предварительную смету. Столешница с двумя глубинами, навесная полка и крепёж сохранились до закупки. Известные отклонения и границы проверки Ada и Furniture 2 зафиксированы. [Чекпоинт](LABOR_V7_3_5_PRODUCTION_CHECKPOINT_2026_12_10.md).

### Labor 7.1.7, принят базовый результат Detection на HSL

[verified] 8 декабря 2026. Оба живых HSL дали правильные 13 и 9 предметов.
26/26 страниц получили OCR без тайм-аутов и повторов. Лист 8 седьмого
этажа собран из четырёх видов в один N70. Сохранены оба исходника и
журналы, 22 превью, оверлеи и постраничная сверка. Замечания по полноте
видов и названиям записаны отдельно. [Чекпоинт](LABOR_V7_1_7_PRODUCTION_CHECKPOINT_2026_12_08.md).

### Labor 7.1.6, приёмка количества предметов HSL

[verified] 7 декабря 2026, production `c360e51e`. На HSL 06 получилось
13 предметов, на HSL 07 получилось 9. Владелец принял этот результат как
текущий чекпоинт Detection. Сохранены исходные PDF, журналы, подтверждённые
группы и оверлеи. Полнота видов листа 8 седьмого этажа, отдельные названия
и сметы остаются за пределами этой приёмки. [Протокол](LABOR_V7_1_6_PRODUCTION_CHECKPOINT_2026_12_07.md).

### Labor V5.4: принят рабочий цикл и запрошен полный checkpoint

**completed: owner acceptance текущего этапа2декабря2026, продолжение3.17.4.6 и3.17.4.8.** Владелец подтвердил быстрый Approve, нормальные переходы без прежнего ложного Estimating в его прогоне, Saving со спиннером и отсутствие лишних/повторяющихся значений в Project/Partner/Client. «Всё достаточно хорошо работает», «делаем полный checkpoint». Это закрывает текущую live-приёмку обычного цикла. Не приписываем владельцу отдельные три Approve, оба порядка, десять Back, forced timeout или все языковые примеры, они покрыты техническими тестами либо остаются unknown как owner-проверка.

[verified] Runtime `789a54db2d095c3800e3bf8f46285738c3afa3eb`, build `labor-v5.4-b20261201225647-saved-result-approval`; local и clean exact-SHA1703/11 passed, фактическая Core/wrapper parity и handoff подтверждены. Полный checkpoint сохраняет точные Git/ZIP исходники, evidence, контрольные входы, прежний V5.1 с V4.11, отдельные чужие notes-правки. Независимо восстановленный runtime прошёл1703 Python checks и network-blocked Materials4/Detection3 replays. [Checkpoint V5.4](LABOR_V5_4_PRODUCTION_CHECKPOINT_2026_12_02.md).

Пунктуация UI и заглавная первая буква названий записаны только на следующий деплой в TODO; функциональный код и production сейчас не менялись. Отдельная ранее существовавшая metadata ACK race не закрыта. Исходная редкая потеря ready не объявлена диагностированной.

### Summary V5.1 принят, правка ширины и шрифта только на следующий деплой

**completed: owner acceptance Summary,1декабря2026, работа3.16.5.** Владелец:
«summary окей». Единственная следующая правка: ширина MATERIAL/B9, used in
object/C5, unit/QTY/денежных D:G2.3; строки позиций10 pt, единый стабильный
шрифт. Внесение прямо отложено до следующего деплоя. Текущий шаблон/runtime
не изменён. Точные требования и проверка правки остаются в единственном TODO.

**Граница:** подсказки Partner/Project3.17.4.8 и Approving3.17.4.6 владелец пока
не проверил. «Не думаю, что там будут ошибки» не подтверждает живую приёмку.
По прямому запросу сохраняется checkpoint V5.1 с этими границами и сохранённым
полностью принятым V4.11 внутри. [Checkpoint](LABOR_V5_1_PRODUCTION_CHECKPOINT_2026_12_01.md).

### Summary: принят макет и формат для Labor V5.1

**completed: layout/format owner acceptance, 1 декабря 2026, работа 3.16.5.**
Владелец: «Утверждаем этот макет и этот формат». Принята редакция макета 5:
[ADA V3 Summary](/Users/qb/Documents/ChatGPT/Costerly/outputs/01a23121-4a48-73f3-a627-e9eb93ab9bf2/summary-layout-r5/ADA_V3_Summary.xlsx).
Один лист, C2/D2/E2, цифровая дата, согласованные заголовки/выравнивание и шекели,
четыре фиксированные высоты строк 1.20/0.50/0.80/0.65 cm, unit по центру.
Проверены 23 фиксированные строки и roundtrip LibreOffice; данные примерные.
Принятие относится к макету/формату, включая сохранение точности при отображении
целых сумм, не к production-экспорту или изменению ценовой/налоговой политики.
Реальные данные, агрегация, связанная выдача версий PDF/XLSX, UI скачивания и
интеграционная приёмка остаются в единственном TODO. Владелец назвал следующий
релиз Labor V5.1 и запросил показать его состав. Runtime не менялся, публикации нет.

### Labor V4.11: принят текущий этап, запрошен полный checkpoint

**completed: owner acceptance текущей версии,1декабря2026.** Свежий Lev1 и
логотипы подтверждены ранее. Теперь владелец проверил заглушки и Review -> Back
to Project, «по этим я всё проверил», «глобально всё хорошо», запросил полный
checkpoint и подробный конспект. Это не снимает явно deferred security/filename
проверки и не выдумывает подробный ручной PDF/unsupported-browser receipt.
Комментарий Approving Title Case сохранён вTODO только для следующего деплоя.
[Checkpoint](LABOR_V4_11_PRODUCTION_CHECKPOINT_2026_12_01.md),
[handoff](LABOR_V4_11_FULL_CHAT_HANDOFF_2026_12_01.md).


### Labor V4.11: свежий Lev_1.pdf и проверка логотипов

**completed: reported fresh-file acceptance,1декабря2026.** Владелец: «Лев один
прошел», также сообщил, что проверил логотипы. Исходный Detection отказ на этом
свежем прогоне не повторился. Полный checkpoint, PDF, все navigation/auth/tab
сценарии этим сообщением не приняты, оставшиеся пункты сохранены вTODO.


### Восстановление после offline: текущий визуальный переход

**completed: приёмка владельцем текущего вида восстановления,30ноября2026.**
Владелец сообщил Upload -> Loading -> Upload после возврата сети, затем явно
уточнил, что оформление достаточно аккуратное и его устраивает. Он просил
объяснить необходимость процесса, не заказывал его изменение. Предложение
агента убрать промежуточный Upload отменено, reconnect/auth/runtime не менялись.
[verified] Код делает один guarded outer reload; ближайший trace17:05:14-17:05:20
Израиль: connection_resume, поздний старый Upload, reload, browser_session_restored,
готовый Upload через5.630s, одна версияV4.6. Принадлежность trace вкладке владельца
unknown. Приёмка относится только к виду этого перехода, не ко всейV4.6 или
полному checkpoint. Номер3.17.4.6 сохранён, новый результат реализации не объявлен.

### File Review V4.2: LF1 fallback по предметам

**completed: итоговое имя принято владельцем.**29ноября2026, работа3.17.4.6.
Свежий LF1 без явного проекта получил Bus seat, seating. Владелец подтвердил,
что это правильно, и запретил менять работающий fallback. Отдельный дефект
Adda/Формат A3 и pending Unknown не отменяют эту принятую часть.


### Processing V4.1: утверждённое оформление и плавный прогресс

**completed: реализация, публикация и приёмка обычного цикла владельцем.** 29 ноября 2026,
работа 3.17.4.6, runtime `dbaf688e`. Только Processing: новый текст, mm:ss после
подзаголовка тем же18px шрифтом, без Elapsed/RFQ/F, сиреневая полоса на нейтральном
треке. На существующем200ms таймере сглажены реальные stage receipts и подход
к границе ожидающего этапа. Изолированный before/after убрал жёсткую остановку
8.8s в контрольном длинном этапе и мгновенный скачок при receipt. Это synthetic
свидетельство механизма, не SLA или приёмка production-плавности.
Чистые local/exact-SHA remote:1266 Python/11 browser suites, обязательный gate
и Core/wrapper delivery успешны. Владелец29 ноября сообщил, что Processing хорошо отработал и новый дизайн
нравится; переход в File Review подтверждён его скриншотом. Принят обычный цикл,
это не все возможные provider timings. Estimating, Detection/SQL и остальные browser handlers побайтно сохранены.
[Релиз и проверки](LABOR_V4_1_PROCESSING_2026_11_29.md).


### Числовые поля Project, Object и Profile

**completed.** 28 ноября 2026, Labor V3.11, работа 3.17.4.6.
Escape или выход из пустого поля восстанавливает значение на момент фокуса,
включая ранее несохранённое редактирование. Явный 0 остаётся значением.
Владелец прошёл цикл и несколько hard reload, результат принял. Текущий APPROVED
сохранён по решению владельца. Чистый exact-SHA CI: 1247 Python и 10 browser
suites; полный локальный runtime-equivalent прогон успешен.
[Релиз](LABOR_V3_11_NUMERIC_CANCEL_2026_11_28.md).

### Быстрый возврат без изменений и видимые проценты

**completed.** 28 ноября 2026, Labor V3.10/V3.11, работа 3.17.4.6.
Back без правок использует валидный кэш; запись/изменение сохраняет корректную
инвалидацию. Улучшены восстановление страницы и подготовка возврата APPROVE;
проценты сиреневые и жирные. Владелец подтвердил более быстрый Back и приемлемую
скорость цикла. Ускорение полного APPROVE не доказано: сохранённый n=1 замер
10.213s, поэтому отдельного обещания ускорения нет. Дальнейшая работа отложена.
[Релиз и ограничения](LABOR_V3_10_TRANSITIONS_2026_11_28.md).

### Восстановление непустого Project

**completed.** 28 ноября 2026, Labor V3.8, работа 3.17.4.6.
Исправлен подтверждённый пустой Project при New Estimate -> Last Estimate ->
File Review -> Project. Владелец принял цикл, включая 5-6s Estimating -> Review.
[Причина и исправление](LABOR_V3_8_PROJECT_RENDER_2026_11_28.md),
[принятый checkpoint](LABOR_V3_8_PRODUCTION_CHECKPOINT_2026_11_28.md).

### Последовательный прогресс расчёта Project

**completed.** 28 ноября 2026, Labor V3.4/V3.5, работа 3.17.4.6.
Старый рубеж 70% перенесён к 90%, добавлены реальные этапы, сглажены длительные
остановки; 100% только после готовности расчёта. Владелец подтвердил заметно
плавный прогресс и запросил полный checkpoint.
[Принятие и сохранение](LABOR_V3_5_PRODUCTION_CHECKPOINT_2026_11_28.md).

### КП и основа истории проектов/файлов/версий

**completed.** 27-28 ноября 2026, Labor V3/V3.1/V3.2/V3.3, работа 3.17.4.6.
PDF из данных компании и расчёта; первый Generate создаёт и скачивает,
повторный Download скачивает сохранённый PDF. Белая страница, согласованный
макет, необязательные Project/Partner/Client, без соцсетей. Изменение данных
сбрасывает подтверждение цен и доступ к генерации. Новая генерация получает V1,
V2 и далее, дата/метаданные сохраняются, дата не входит в имя файла.
All Projects использует Partner -> Project -> исходный файл -> предметы/расчёты
-> КП. Изменённый исходный файл создаёт отдельный файл/расчёт внутри проекта.
Владелец подтвердил работу механизма. Финальная трёхстрочная формулировка EN/HE
и оговорка Installation сохранены. Подсказки существующих названий остаются
отдельной задачей ToDo.
[Реализация и публикации](LABOR_V3_PDF_2026_11_27.md),
[принятый checkpoint до уточнения строк](LABOR_V3_3_PRODUCTION_CHECKPOINT_2026_11_27.md).

### Принятые полные checkpoints

**completed.** Последний принятый полный checkpoint: Labor V3.11, 28 ноября.
Runtime `a4052c00`, records `0fab9396`, отдельные remote tags, 894 исходных файла,
независимое восстановление, 1247 Python checks и 4 frozen network-blocked controls.
Ранние принятые checkpoints V3.8, V3.5, V3.3 и базовый V1.3.3 сохранены.
[Точное восстановление и rollback V3.11](LABOR_V3_11_PRODUCTION_CHECKPOINT_2026_11_28.md).
V3.12 не объявляется полностью принятым checkpoint до закрытия его приёмки.

### Неотрицательная цена продажи

**completed.** Реализация Labor V3.12 опубликована 29 ноября 2026,
работа 3.17.4.6. Приёмка владельца 29 ноября: минус удаляется сразу,
положительное значение и явный 0 принимаются. Отрицательные/nonfinite значения
также запрещены серверной/DB валидацией, технические проверки успешны.
[Свидетельство приёмки](LABOR_V3_12_SECURITY_2026_11_28.md).

## Технически выполнено, границы приёмки указаны отдельно

### Labor 10.3 и Detection 11.19, проверка на архиве, 21 декабря 2026

[verified] На шести сохранённых чтениях шкафа прежние 32/32/33/32/32/32
строки сохранились. В отдельном повторе последнего входа вернулись 8 строк.
Сохранены 19 строк Furniture 2, 87 ADA и 79/4/36 Gruzenberg. Кухня прошла
нормализацию, осталась неполной. На воспроизведении отказов ТВ-зоны в
same_sheet 28 и 36 пар распределились по 5 и 6 группам. Две синтетические
схемы приняты реальным Claude. [Границы проверки](LABOR_10_3_ACCEPTANCE.md).
Приёмка расчётов открыта в [ToDo](TODO.md).

### Labor 10.2.3, локальная сверка Parts, 21 декабря 2026

[verified] Переход к Parts и распределение по закупке проверены на четырёх
архивных ответах шкафа и двух ответах раннего кандидата. Восстановлены
дочерние привязки, отдельный учёт полей и механизмов и перенос подписанной
отделки. На итоговом повторе 193 строки распределены, во всех шести случаях
остались открытые свидетельства. 225 строк трёх контрольных файлов и 38 строк
дополнительных ответов Furniture 2 не изменились. [Отчёт и границы проверки](LABOR_10_2_3_RESULTS.md).
По отдельному разрешению владельца 10.2.3 с Detection 11.18 опубликована на
staging, коммит d743219, Railway QA и Cloudflare Pages подтверждены. Проверен
экран входа. Приёмка реального расчёта открыта в [ToDo](TODO.md).

### Labor 10.2.1 и Detection 11.18, 21 декабря 2026

[verified] Локальная проверка перед совместным выпуском на staging. База
ab470c5, обработка единиц из 5331e40. Для Discovery и Membership сохранён
маршрут 11.17. Согласованные подписи нескольких листов объединяются по секции
и оси с исходными ссылками. Сборка и проверка используют один источник размеров.
Подписанный размер не требует второго численного подтверждения. Количество
выдвижных полок с однозначным владельцем сверяется с деталями и направляющими.
Front остаётся отдельным. Ошибку локальной записи видно в аудите.

[verified] Шкаф 34b28d0d0788, сохранённые ответы без новых запросов.
На run_693cad9734 получено 30 строк Parts вместо нуля. Ширина основной
секции 1000 мм, габарит изделия 1360 мм. Две выдвижные полки, четыре
направляющие, шесть боковых полок. Предварительная себестоимость по снимку
каталога ₪8695,80. На двух ответах для run_8442f11fc3 прежние 30 и 31 строка,
₪8684,62 и ₪8707,09. Во всех трёх случаях хватило Understanding и Front.
Проверены расчёт и представление цены без записи в БД. По отдельности
нейтральные названия, пропуск связей измерений и дефект локальных записей
сохранили 30 строк. Имитация тайм-аута Front оставила 12 строк частичного
расчёта. 3590 тестов прошли локально. Приёмка на свежем распознавании открыта.

[verified] Для Furniture 2, угловой витрины ADA и трёх предметов Gruzenberg
воспроизведение сохранило все строки Parts и пробелы версии 10.2 (19, 87,
79 + 4 + 36). Для последних двух файлов отдельного ответа Front в архиве нет.
ADA 09dc963c8b7c, [контроль 7.3.5](LABOR_V7_3_5_PRODUCTION_CHECKPOINT_2026_12_10.md)
и воспроизведение 8.11 используют одни исходные ответы run_52fc1f477a.
Из двух предметов в новом формате доступна только угловая витрина.
Сохранены 6 ящиков, 8 выдвижных полок, 16 направляющих полок, 2 зеркала,
32 стенки витрин. Против 7.3.5 и 8.11 одна основа зеркала вместо двух,
3 участка LED (10,196 м) вместо 6 (16,161 м). В старой смете есть лишняя
столешница 2000 × 600 мм, в новой учтена фасадная заглушка. Состав 7.3.5
не утверждался как целиком правильный. Новая версия не подгоняется под него.

### Labor 10.2, переход от Understanding к Parts, 21 декабря 2026

[verified] На базе staging fefbada сохранены отдельный Front, существующая сборка
и расчёт материалов. Группы измерений раскрываются по исходным ID. Отсутствующее
назначение остаётся открытым. Сверка деталей учитывает и компоненты с отложенным
решением. Для повторного запроса нужен конкретный конфликт или пробел, который
можно уточнить по исходным видам. Изменения ответа не должны терять уже связанные
элементы. Для старых расчётов сохранена версия 10.1.

[verified] Два комплекта свежих ответов для шкафа на одних сохранённых видах,
второй с уточнённым промптом, стоили вместе $0.284883. После локального
воспроизведения обоих ответов с правками сборки получены четыре двери,
две ручки, шесть боковых полок, две выдвижные полки с направляющими и штанга.
Расчёт по снимку каталога дошёл до цены с частичным покрытием. Показ цены
в пользовательском сеансе и точность всей сметы требуют отдельной приёмки.

### Labor7.2.6, общий Estimation reader геометрии и выносок

[verified] 3.17.4.43, runtimeb72bea1b. Существующий inventory appearance reader переиспользован в общем slab finalizer и внутренней полке, native/list geometry согласованы без новых ID или замены producers. Сохранённый Ada проходит оба предмета, Furniture1/2 outputs byte-identical до/после. Local/exact-SHA GitHub2404Python/6subtests/11browser, protected publisher, active Railway с правильным Labor7.2.6 title и публичная parity/reload/tab handoff проверены. Первая CI Navigation failure и неизменённый успешный retry сохранены. Свежая оценка Ada/полнота состава и Pending terminal остаются за границами этого результата. [Протокол](LABOR_V7_2_6_BLOCK_SOURCES_2026_12_09.md).


### Detection 9.1, публикация и анализ шести owner-прогонов

[verified] 9 декабря 2026, работа3.17.4.43. Runtimecf549469 опубликован через точный trusted UI gate2395Python/6subtests/11browser и защищённый publisher. Railway, фактические Core/wrapper/version/reload/tab handoff подтверждены. Существующие36типов сохранены, добавлены единые инструкции выбора. Два внутренних и два production Ada дали точные2группы из8Views.

Отдельно выполнен read-only timing audit двух Ada и по двух Furniture1/2:12HTTP200,0повторов/потерянных страниц; один Ada OCR58.305s, остальные1.058–4.525s. Исторические изменения задания/HTTP-обвязки и timeout задокументированы; точная причина задержки не изолирована. Глобальная продуктовая приёмка, новый HSL, полный состав/цены Furniture и предложенный платный Mistral A/B не закрыты. [Полный checkpoint](DETECTION_V9_1_PRODUCTION_CHECKPOINT_2026_12_09.md), [handoff](DETECTION_V9_1_FULL_CHAT_HANDOFF_2026_12_09.md).


### Labor V5.18: имя, физические компоненты и ламинированная фанера,4декабря2026

3.17.4.6/.25-.27/.30. Быстрое ручное имя, Project:, исходная полка/составная столешница с доказанными размерами и эквивалентными единицами, готовая двухсторонняя фанера17mm по110ILS/лист без лишнего покрытия. Декор ассортиментный,1*/2* трактуются как стороны только внутри доказанной фанерной позиции.

Runtime `5b0c7c069d8b925ced9887a840b34f7c08a3ec3d`, build `labor-v5.18-b20261204103312-names-components-laminated-plywood`. Local1980Python/6subtests и все11browser suites passed (675.309s). Clean exact-SHA GitHub1980Python/11browser/4shards passed (287.142s). [UI gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47323714344/job/145012112019). Official artifact15836466557, SHA256 `6ae74c9562d37a57cd7b7f202e25c2ca2cfba9f274087216d46c0e50f9407f68`, CRC/shard hashes/reaggregation verified. Strict main/no-bypass protected publisher passed. Railway ACTIVE `467409f2-ef10-402a-ba4c-45b5178c2971`, title `Labor V5.18: review names, source components and laminated plywood`. Actual Core/meta/executed wrapper/version.json/reload/secondary-tab/zero-Core-before-grant/handoff passed 2026-12-04T11:26:05.546Z. Точная каталожная миграция committed и независимо перечитана: Company080 и Israel Reference, Laminated plywood17mm two-sided,110ILS/лист2440×1220 exVAT. Исходная private offer цена/raw17reference/issued history не переписаны. Technical rollback:remote tag labor-v5.17-before-v5.18 -> bcc58641 и сохранённые каталожные before evidence; полный принятый продуктовый checkpointV5.4 сохранён. Owner acceptance тестового выпуска и полная точность Estimation pending.
[Протокол](LABOR_V5_18_IMPLEMENTATION_2026_12_04.md).


### Labor V5.17: раннее восстановление рамок Detection,4декабря2026

3.17.4.29. Общая проверка до crop/Membership, source-grounded envelope без обрезки
физического ядра, максимум одна адресная перепроверка и строгая повторная валидация.
Подтверждённый сбой и независимый свежий прогон доходят до расчёта. Валидные Adda/
Lev2 неизменны, новая API нагрузка только при ошибке. Object identity, Estimation,
UI и данные компаний сохранены. Качество полного BOM остаётся частичным.

Runtime `bcc586418e3c5e7886dfca9a069c9f7d72ade992`, build `labor-v5.17-b20261204082843-source-grounded-detection-geometry`. Final local1932Python/6subtests and all11browser suites passed (full local677.399s; final expanded unit33.011s). Clean exact-SHA GitHub1932Python/11browser/4shards passed318.495s. [UI gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47298884727/job/144927943830). Official artifact15824171773, SHA256 `b430777ab98206c8ae28b07ecc4da5ce6105add02b2f6c549831d4681f8dd96e`, CRC/shard hashes/reaggregation verified. Protected strict main/no-bypass publisher passed. Railway ACTIVE/success `0df82efa-ce09-44a7-8af8-f0fe52e6183e`, title `Labor V5.17: source-grounded Detection geometry`. Actual Core/meta/executed wrapper/version.json/reload/secondary-tab/zero-Core-before-grant/handoff passed2026-12-04T08:45:36.238Z. No SQL migration, company catalog/settings writes or historical issued-file regeneration. Technical rollback remote tag labor-v5.16-before-v5.17 retained; full accepted product checkpointV5.4 unchanged. Owner acceptance of this test release and full Estimation quality remains pending.
[Протокол](LABOR_V5_17_IMPLEMENTATION_2026_12_04.md).


### Labor V5.16: иврит, source requirements и геометрия,4декабря2026

3.17.4.24-.28. Версионный manufacturing reference458понятий/1070ивритских вариантов,
полный source OCR, bounded требования и dispositions, архитектурные засечки и
calibrated Front/Top, source components с несколькими поверхностями, полки/ручки,
точная физическая принадлежность закупок. Системные правила, без filename rules,
смены Detection identity, SQL или переписывания issued history.

Runtime `cb2bd4508dc77d577ccbe25831399388cdadf5cc`, build `labor-v5.16-b20261203233223-hebrew-source-geometry-materials`. Final local1884Python/6subtests passed; local11browser suites passed before build stamps changed. Clean exact-SHA GitHub1884Python/11browser/4shards passed485.631s. [UI gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47229395753/job/144696956828). Official artifact15786980927, SHA256 `05936d90808f78a2ef1ce4071f7f603a4be9421a803ecd27dc5883ecfcf2762c`, CRC/shard hashes/reaggregation verified. Protected strict main/no-bypass publisher passed. Railway ACTIVE/success `370e6bad-8978-460e-a846-f4cdc51d81f3`, title `Labor V5.16: Hebrew estimation and source-bound manufacturing`. Actual public Core/meta/executed wrapper/version.json/reload/secondary-tab/zero-Core-before-grant/handoff passed2026-12-03T23:52:36.031Z. No SQL migration, company price/catalog writes or historical issued-file regeneration. Fresh document tests explicitly authorized; final physical costing replay blocked network. This is an experimental owner-approved release, not full calculation-quality acceptance. Full accepted product checkpointV5.4 unchanged; technical rollback tag labor-v5.15-before-v5.16 retained.

Source quality остаётся частичной: furniture_2 identity/Section failure, Adda completeness и ряд finish/lighting/operation recipes не объявлены решёнными.
[Протокол](LABOR_V5_16_IMPLEMENTATION_2026_12_04.md).


### Labor V5.15: полный V5.14 и тонкие CAD линии,3декабря2026

3.17.4.21/22. По прямому запросу владельца возвращён полный V5.14, включая
V5.12/V5.13, и снят необоснованный порог native stroke width>=.65. Реальный
furniture_corr даёт27/2контуров вместо2/0; Lev2 control все69контуров и полный
geometry view packet неизменны.15новых PDF-регрессий входят в обязательный gate.
Свежий модельный расчёт/полная цена и отдельная Detection identity шкафа этим
результатом не объявляются исправленными.

Runtime `ec988a086791438f9cc1be7786c39ab7e31aec4b`, build `labor-v5.15-b20261203201653-restored-v5.14-thin-cad-geometry`. Local exact-SHA1805Python/3navigation-Objects-version suites passed; unchanged-source verified V5.14 local11suite baseline reused. Fresh clean exact-SHA1805Python/11browser/4shards passed301.744s. [UI gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47194906907/job/144573715249). Official artifact15769697039, SHA256 `faae2b9b09902fd7f33ad0c1d0fd32fc9dbda03dbf4477f5983fc19ecd1ee849`, CRC/report hashes/independent reaggregation passed. Protected active strict main/no-bypass publisher, Railway ACTIVE/success `c831d636-e00e-4e48-82b1-bbbf606dd3cd` with proper Labor V5.15 title, and actual public Core/meta/executed-wrapper/version.json/reload/blocked-second-tab/zero-Core-before-grant/handoff passed2026-12-03T20:29:23.442Z. No SQL/catalog/issued-data writes or new AI calls. Fresh owner full-cycle acceptance pending; full checkpointV5.4 unchanged.
[Протокол](LABOR_V5_15_IMPLEMENTATION_2026_12_03.md).


### Labor V5.4: сохранённый расчёт и стабильные Approve/Back

**completed technical delivery; owner acceptance pending,2декабря2026,3.17.4.6/3.17.4.8.** Runtime `789a54db2d095c3800e3bf8f46285738c3afa3eb`, build `labor-v5.4-b20261201225647-saved-result-approval`. Полный local gate:1703 Python/11 browser suites, 781.2s; clean exact-SHA GitHub1703/11, [UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/46764966841/job/143067982106), run46764966841. Официальный artifact перепроверен по SHA256/CRC и четырём shard receipts. Публикация через tools/promote_ui_release.py, protected main обновлён без обхода. Фактические Core, wrapper meta, executed wrapper и version.json совпадают; reload, вторая вкладка без Core и handoff прошли 2026-12-01T23:21:14.932Z. Owner-приёмка трёх Approve/Back, живой скорости и native popup в его Chrome остаётся pending. Новый accepted checkpoint не объявлен.

[Протокол](LABOR_V5_4_IMPLEMENTATION_2026_12_02.md#published-result).

### Labor V5.3: каталожные готовые детали и строгий допуск массива

**completed technical implementation/delivery; owner acceptance pending,1декабря2026, работы3.17.4.6/3.17.4.9.** [verified] Runtime `6aaea79355fb708f32078e909c0eaea74449842d`, build `labor-v5.3-b20261201195025-catalog-glass-solid-aliases` опубликован штатным protected publisher. Local1684/11 passed709.388s; clean exact-SHA remote1684/11 passed403.03s, workflow46730913323, gate142946592811, official artifact15534421267. Digest/CRC/четыре clean shards независимо проверены. Реальные Core/meta/executed wrapper/version.json совпали, blocked tab без Core/reload/handoff прошли 2026-12-01T20:05:47.067Z. Owner-приёмка отделена от автоматических проверок.

Совместимые Company/Israel закупки без A для стекла/зеркал, прочие A сохранены. Контроль ADA16ч и source-bound solid aliases прошли. Старая сверка wrapper V5.2 закрыта штатной публикацией V5.3; следующая функциональность не начиналась. [Протокол](LABOR_V5_3_IMPLEMENTATION_2026_12_01.md#published-result).

### Labor V5.1: Summary XLSX, Partner/Project и Approving

**completed: technical delivery,1December2026.** Summary3.16.5, autocomplete3.17.4.8,
display Approving3.17.4.6. Один frozen version/calculation для PDF и XLSX, имена
`<Name>_V<n>.pdf` / `<Name>_V<n>_Summary.xlsx`, утверждённый компактный макет и
четыре фиксированных высоты строк. Повтор удерживает первые байты обоих файлов,
изменения отзывают обе ссылки. Подсказки с первой буквы, транслитерация/раскладка,
одна ошибка с3 символов, явный scoped existing ID. Focus очищает любое прежнее
имя Project/Partner/Client, пустой blur/Escape восстанавливает его без пустой записи.
`Approving: Booth Seat` меняет только display, persisted имя/цены не изменены.
Runtime `cfb76cd2de99e1dea1c32db40691b5d94abb829e`, build `labor-v5.1-b20261201121941-summary-project-suggestions`. Local full gate11 suites
passed752.290s, final Python1548 passed32.71s; final compact history6 checks passed.
Clean exact-SHA remote1548/11 passed231.342s execution, workflow46646421278,
gate142641488036, official artifact15487843935. Digest/CRC/four clean shards
independently recomputed. Remote main rule27499066 active, strict/trusted app15368,
no bypass. Normal protected publisher; actual Core/meta/executed wrapper/version
parity and blocked-no-Core/reload/handoff passed `2026-12-01T12:36:10.590Z`.
Real read-only issued control exported15 material rows and4 Labor stages,
totals5874.14/2499.25 ₪. Real private XLSX upload/download/duplicate retention and
cleanup passed, no project version created. MIME addition preserved private bucket
and10 MiB limit. Catalog warm read351ms on actual shared HTTP/1.1 client; this is
a read diagnostic, not end-to-end owner latency acceptance.

**Граница, обновлено после owner-проверки:** Summary принят 1 декабря2026.
Подсказки/Approving владелец ещё не проверил; произвольный смысловой перевод
остаётся в TODO. Запрошен checkpoint V5.1 с частичной owner-приёмкой, полностью
принятый V4.11 сохраняется. Второй производственный блок не начат.
[Протокол](LABOR_V5_1_IMPLEMENTATION_2026_12_01.md).

### Labor V4.11: опубликована реализация и проверена совместимость Detection

**completed: offline repair verification,1декабря2026; production acceptance pending.**
Полный run_detection_agent с сетью, запрещённой на socket boundary, обработал
прежний успешный и оба упавших ответа Lev_1.pdf: каждый даёт один предмет,
одинаковые6 unique View IDs и0 unassigned, по3 provider stubs без новых запросов.
Нормализация exact isometric_3d -> isometric_technical на Discovery ingress,
исходные spelling/IDs/pages в audit; ограничения attachment/proof не ослаблены.
Runtime `d1c82ec09e40f4967d2e72c4d573e110c23d1ed0`, build `labor-v4.11-b20261201092737-pdf-tabs-isometric-alignment`. Local1525/11 passed564.148s; final unit1525 passed. Clean exact-SHA remote1525/11 passed256.269s execution, workflow46618604124, gate142544847305, artifact15472570171. CRC/digest/four clean shards independently checked. Protected publisher and actual public Core/meta/executed wrapper/version parity checked2026-12-01T09:46:35.189Z; blocked tab no Core, working reload and close handoff passed. Fresh Lev_1.pdf passed per owner report1December2026; company PDF and remaining V4.9 owner scenarios remain open.
[Протокол](LABOR_V4_11_RESTORE_AND_TERMINOLOGY_2026_12_01.md).

#### История закрытого Detection инцидента

Ошибка presentation render decision,1декабря09:25

**completed: свежий Lev_1.pdf успешно прошёл по сообщению владельца1декабря2026.**
Исходная ошибка не повторилась в этом прогоне. Диагностика и история: Владелец явно разрешил
read-only диагностику через существующий Supabase config. Найдены два сбоя
Lev_1.pdf09:24/09:26 и последний успешный от30ноября20:23. [verified] В новых
ответах два вида имеют isometric_3d, в прежнем isometric_technical; IDs/привязки
те же. Обе literal версии validator+policy4.8/4.9 принимают старые и отвергают
новые данные без браузера. Причина отказа подтверждена, причина изменения ответа
модели unknown. В4.9 agents/prompts/OCR/dependency lock не менялись. Параметры
Discovery, модели, prompt/context lengths, input tokens, PNG byte counts,
OCR-кандидаты и crop/coordinate audits совпадают. Новые provider request IDs
различаются, Discovery завершился end_turn. Полный OCR failed payload в usage
ledger не найден; сравнивались сохранённые кандидатные/координатные данные.
Связь с вкладками в проверенных параметрах не найдена, полностью исключённой
не объявлена. Official Anthropic/Mistral status1December: systems operational,
не доказательство неизменности model outputs.

Исторический draft добавлял alias в attachment-only set и был снят перед
откатом4.10, его52/1530 checks не являются проверкой нового кандидата.
В4.11 основной термин остаётся isometric_technical, isometric_3d является только
точным входным alias. Нормализация выполняется один раз на Discovery ingress,
до классификации/Membership и остальных потребителей, исходный spelling/ID/page
сохраняется в audit. Не меняются промпты/модели/OCR, membership/proof/target/ID
ограничения и запрет склеивания предметов через изометрию, нет дополнительных
provider calls. [verified] Полный offline pipeline старого и двух failed ответов
возвращает по одному предмету с прежними Discovery/Membership/Same-sheet вызовами,
сеть запрещена. OCR для replay взят из успешного сохранённого прогона, полный
failed OCR ledger отсутствует; свежий production RFQ не подменяется replay.
Номер отдельной работы Detection не назначен. Причина изменения spelling моделью
остаётся unknown. Исторические источники: detection-render-decision-2026-12-01/.


### Labor V4.10: откат кV4.8

**completed: technical rollback delivery,1December2026.** Runtime65d9ea4b,
product/test/tool tree5808ae1a кроме трёх синхронных меток. Local1506 и clean
remote1506/11, artifact/shards, normal publisher и actual Core/wrapper parity
проверены. История4.9 сохранена, alias-правка не включена. Владелец повторил RFQ и сообщил тот же Detection отказ; успешный технический
откат не исправил этот инцидент. ВозвратV4.9 и канонизация разрешены вV4.11. [Протокол](LABOR_V4_10_ROLLBACK_2026_12_01.md).


### Labor V4.9: техническая реализация и доставка

**completed: technical delivery,1December2026, works3.17.4.6/3.17.4.7.** Runtime
fab9fc1a. Approved texts, native single-tab FIFO/reload or static/manual-refresh
policy, public routes/read-only modified Approve and compact native company PDF.
Local1522/11 passed757.951s, clean exact-SHA remote1522/11 passed233.838s execution.
Official artifact/CRC/shards/source parity, strict gate, normal publisher and
actual Core/meta/executed wrapper/version parity verified. Anonymous public
blocked-no-Core/reload/handoff passed. Owner approved5.1MiB archive for4.9;
926files/5263663bytes, CRC/every byte verified. User journal preserved unstaged.
Owner production cycle remains open: screenshot09:25 reports Detection render
validation failure, not diagnosed or repaired by this delivery record. Detection
code was unchanged. This is not a new accepted checkpoint.
[Protocol](LABOR_V4_9_SINGLE_TAB_2026_11_30.md).

### Labor V4.8: восстановленный UI и точечные исправления

**completed: техническая реализация и доставка,30ноября2026, работа3.17.4.6.**
Runtime5808ae1a, approved UI V4.6 восстановлен. Processing shared mark/ink +objects,
Object служебные lazy placeholders скрыты без демонтажа bridges, null/unmatched
Partner projects находятся в отдельной Unknown группе без DB изменений.
Password eye сохраняет show/hide, поле/кнопка/контейнер светлые при light/dark и
hover/focus/pressed. Реальный pending bridge проверен с задержанным response.
Полные local1506/11 (703.973s) и clean exactSHA remote1506/11 (234.584s execution)
успешны, artifact/strict ruleset и actual same-build publicdelivery подтверждены.
Владелец подтвердил объём, не production acceptance. Новый checkpoint не создан.
Multi-tab механизм не реализован. [Протокол](LABOR_V4_8_INTERFACE_2026_11_30.md).


### Labor V4.7: утверждённый возврат интерфейса V4.5

**completed: технический откат, полная проверка и публикация.**30ноября2026,
работа3.17.4.6, runtime `386c825e9abe5208e5608a1afee40a907ff43ea4`. Product дерево совпадает
с прежнимV4.5 `de9b03b7`, кроме синхронной новой build-метки. Parallel CI
сохранена; local UI body1505/11 и финальные label-checks1505/3 прошли; clean exact-SHA
GitHub1505/11 прошёл,
official artifact, remote enforcement и фактическая доставка подтверждены.
Пользовательская приёмка и исправление всех симптомов этим не объявляются.
Следующий этап: владелец проверяет Lev1/Review/Back на app.costerly.ai, затем
решение оV4.6. Маршрутизация/новые вкладки, отдельный pending результат TODO.
[Протокол](LABOR_V4_6_UNIFORM_DETAILS_2026_11_30.md#published-v47-restoring-v45), [remote gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/46468371697/job/142025991133).

### Labor V4.6: единые детали и Project defaults

Последующий полный пользовательский цикл не принят:30ноября владелец запросил
возврат интерфейсаV4.5. Он опубликован под новым номеромV4.7, результат выше.

**completed: реализация, проверка и публикация; свежая приёмка владельцем отдельно.**
30ноября2026, работа3.17.4.6, runtime `1d0834a6`. Все вторичные строки Object
следуют Packing/Trial Installation:13px/42px, разделители, ближайшая ось стрелки,
без вложенных рамок/карточек/bullets. Native CNC, Elements/Common parts,
Block Assembly summary/operations и прочие вложения проверены на1280/390px.
Project Dashboard закрыт по умолчанию, существующий локальный toggle и его
состояние сохранены; нижние поясняющие подписи italic. Full local1505/11
610.698s и clean exact-SHA GitHub1505/11 успешны, official artifact digest/CRC,
active strict/no-bypass и actual Core/wrapper delivery подтверждены.
Успешные автоматические проверки не заменяют свежую авторизованную приёмку.
[Протокол](LABOR_V4_6_UNIFORM_DETAILS_2026_11_30.md#published-exact-sha-release).

### GitHub gate V4.6: параллельность без сокращения покрытия

**completed: утверждённая реализация и фактический замер.**30ноября2026,
работа3.17.4.6. Вместо последовательных11 browser suites:3 изолированных
browser jobs и независимый полный Python job, fail-fastfalse. Тот же required
UI release gate проверяет4 clean exact-SHA отчёта, полный исходный состав,
уникальность и успешность стадий, затем собирает общий официальный artifact.
Все1505 Python/11 browser suites сохранены, deadline/ruleset/publisher прежние.
Run46413432266:11:53:33-11:57:56UTC,263s (4m23s) весь workflow,229.016s
execution interval; три browser job перекрывались197s. Предыдущий V4.5
job628s, runner599.975s. Цель около4мин достигнута в этом прогоне;
строгие4:00 и постоянный SLA не заявлены. Все6 jobs success, aggregate
artifact15376102806 независимо проверен. Узкий cumulative docs-only skip сохранён.
[Измерение и доказательства](LABOR_V4_6_UNIFORM_DETAILS_2026_11_30.md#published-exact-sha-release).

### Labor V4.5: единые роли кнопок и вторичные строки

**completed: реализация, проверка и публикация; свежая production-приёмка отдельно.**
30ноября2026, работа3.17.4.6, runtime `de9b03b7`. Основные действия на File
Review/Project/Object: Mono16px, primary700/caps/lilac, secondary400/обычный
регистр, Save Changes с заглавной C. Profile header возвращён к общему виду,
внутренние кнопки Mono с прежними размерами. Source badges Materials начинают
ось родителя, названия после17+6px; вторичные Labor-строки без bullets, общая
типографика/42px/разделители/отступ. Object18px/400 и26px/700,40px и прежние оси.
1489/11 local/clean exact-SHA gates, official artifact/remote enforcement и
actual Core/wrapper delivery подтверждены. Saved/APPROVED/pending/error/retry,
редакторы и финансовые сценарии сохранены. Отдельные приёмки и deferrals не закрыты.
[Протокол](LABOR_V4_5_WORKFLOW_BUTTONS_2026_11_30.md#published-exact-sha-release).

### Object V4.4: утверждённая шапка и вложенные оси

**completed: реализация, проверка и публикация; production-приёмка отдельно.**
30ноября2026, работа3.17.4.6, runtime `78fe2fbe`. Слева исходное превью,
нейтральные название/QTY и реальные Self Cost наверху, три равные кнопки под
плашкой. Desktop40px,16px/400 и Total24px/700, перенос длинных названий.
Materials/Front panels/parts выровнены по родителю, selector вмещает реальные
варианты, листья без деталей не имеют стрелки. Мягкий APPROVED и нейтральный
Save после подтверждённого approval; IBM Plex Mono для всех кнопок Profile,
размеры/жирность по роли и сохранение прежние.1489/11 local и clean exact-SHA
GitHub gates, artifact digest/CRC, strict/no-bypass и actual Core/wrapper delivery
подтверждены. Запись не закрывает свежую приёмку владельцем и отложенные задачи.
[Протокол и границы](LABOR_V4_4_OBJECT_HEADER_2026_11_30.md#published-exact-sha-release).

### Полное сохранение V4.3 и всех доступных записей

**completed: preservation, приёмка partial.**29ноября2026, по явному запросу
владельца, работа3.17.4.6.915 runtime файлов, bundle/manifest, независимое
восстановление1489 Python/4 offline controls, retained exact-SHA1489/11 gate.
Все notes/evidence/failed attempts/эскизы и private handoffs текущего чата,
оба прежних checkpoints включены. Три недоступных ранних screenshot originals
перечислены в archive receipt, сохранившиеся эскизы включены. Локальные71 строки
и dependencies отделены от exact source. Runtime/main не меняется.
[Протокол, final refs и restore](LABOR_V4_3_PRODUCTION_CHECKPOINT_2026_11_29.md).

### Materials V4.3: исправление категоризации и оформления

**completed: техническое исправление и публикация.**29ноября2026,
работа3.17.4.6, runtime24f7f019. Все59 каталожных семейств и assumptions
независимо отC/I/A, family у неоценённых строк, условная категория для реально
нетипизированных старых данных. Furniture leg400ILS в Hardware; все15 строк
Booth seat и общий5335.48ILS сохранены. Общие с Labor CSS: названия/цифры,
uppercase,42px, отступы, стрелки. Прямое browser сравнение четырёх контекстов,
1489/11 local и clean exact-SHA, официальный артефакт, strict/no-bypass и
публичная доставка успешны. Свежая приёмка владельцем остаётся в TODO.
[Протокол](LABOR_V4_3_MATERIAL_GROUPS_2026_11_29.md#published-acceptance-correction).

### Materials V4.3: компактные группы

**completed: реализация, проверка и публикация.**29ноября2026, работа3.17.4.6,
runtime `4c55f530`. Внутри Materials один уровень native категорий, подытоги,
Front panels внутри Panels & timber; Metal только для конструкционного металла.
Пустые категории скрыты, нетипизированные старые строки сохраняются в прежней
таблице. Действующие редакторы, receipt, Save/Approve и расчётные формулы не
заменены. Подытоги используют уже вычисленные preview costs, без новых запросов,
таймеров или callbacks на раскрытие.17 строк сохранённого Adda дают тот же итог
10896.41ILS. Цены и resolver не менялись, ценовая задача явно отложена владельцем.

1413 Python/11 browser suites прошли локально и на clean exact-SHA GitHub.
Официальный артефакт, strict/no-bypass ruleset, штатная публикация и реальная
доставка Core/wrapper проверены. Desktop/mobile real-data QA офлайн успешен.
Приёмка владельца29ноября не пройдена: Furniture leg осталась вне групп,
оформление не совпало с Labor. Это исправляется в той жеV4.3, статус и критерии
в единственном TODO; старый gate не доказывает новое требование.
[Протокол](LABOR_V4_3_MATERIAL_GROUPS_2026_11_29.md#published-exact-sha-release).

### Materials: источникA на зеркалах, стекле и ЛКМ

**completed: диагностика причины, без изменения runtime или цен.**29ноября2026,
ссылка существующей работы3.17.4.6. По двум указанным владельцем Object URL
прочитаны только относящиеся к компании estimate/lines/material plan и релевантный
каталог. [verified] Активные material-only цены есть. МаркерA соответствует
прежним отдельным веткам: coating-рецепт22ILS/m², формула готового стекла,
finished-mirror allowance325ILS/m² для принятой4mm толщины. Единственное
предложение подходящего типа finished mirror имеет5mm и правильно не заменяет4mm.
Обычный материал и готовая закупка с обработкой имеют разный состав стоимости.

Offline replay воспроизвёл455.00/125.78/420.31ILS на зеркалах и1672.88ILS на40
стёклах; это тот же сохранённый контроль LaborV1.2.21 от17ноября. Лак воспроизведён
из фактических persisted areas и ставки22. Один изменённый фактор, толщина4/5mm,
подтвердил причину отказа supplier match. Сеть в replay запрещена. Production
writes/model calls0; runtime/SQL/прайсы не менялись, полный release gate не нужен.
Предложение общей каталожной композиции явно отложено владельцем в единственном TODO,
изменение утверждённых норм не начиналось. Private evidence:
`/Users/qb/Documents/ChatGPT/Costerly/outputs/material-price-investigation-20261129/diagnosis.json`.


### File Review V4.2: универсальное различение названия и реквизитов

**completed: реализация, автоматическая проверка, публикация.**29ноября2026,
работа3.17.4.6, runtime `86c06133`. Общее правило роли текста и subject/view
в OCR HTML-ячейках, без имени файла/предопределённого проекта. На реальномOCR
старый код выбирает Формат А3, исправленный Adda; изменённые названия и имя
файла следуют видимому тексту. Явный Project A3, ручные правки и принятый
LF1 fallback сохранены. Pending Project Unknown с большой буквы; обе disabled
кнопки одинаковые native144x46/cursor. 1396 Python/11 browser suites и
Core/wrapper delivery успешны. Полная свежая production-приёмка владельцем
остаётся отдельной в TODO. [Протокол](LABOR_V4_2_FILE_REVIEW_2026_11_29.md).


### File Review V4.2: утверждённая компоновка

**completed: реализация, автоматическая проверка и публикация.**29ноября2026,
работа3.17.4.6, runtime `bc021ff0`. Превью слева, компактные QTY/Ignore и
disabled ADD DETAILS, выровненные подписи/поля, Metadata, компактные метрики
Naming и Total lap без прогноза. Сохранены реальные callbacks, crop, saved
estimates, навигация, история и Processing.1351 Python/11 browser suites,
Core/wrapper parity успешны. Дизайн принят.29ноября владелец предварительно
положительно оценил обычный production-интерфейс и отсутствие замеченных
поломок. Полная приёмка отдельных protected-сценариев остаётся в TODO. [Протокол](LABOR_V4_2_FILE_REVIEW_2026_11_29.md).

### File Review V4.2: автоматическое имя проекта без служебных штампов

**completed: исследование, реализация и техническая проверка.**29ноября2026,
работа3.17.4.6. Контекстный фильтр CAD/license/copyright работает на автоматических
кандидатах, исходный OCR сохранён; Naming и Document Identity имеют prompt/output
guards. Только отсутствующий Project получает сохранённые имена предметов,
без дополнительного модельного запроса. CAS сохраняет ручное имя, Unknown для
Client/Partner остаётся отображением. Свежая production-модель/загрузка ещё
требует приёмки, задача сохранена в TODO. [Источники и проверки](LABOR_V4_2_FILE_REVIEW_2026_11_29.md).



### Исследование Processing перед небольшими корректировками

**completed: анализ, без изменений runtime.** 29 ноября 2026.
Изучены скриншот владельца, общий стиль, путь Upload -> Processing -> File Review
и принятый интерполятор Estimating. IBM Plex Mono используется и в текущем Project.
Управляемый повтор текущего JS с заданными таймингами подтвердил остановку на
жёсткой границе этапа (8.6s в одном сценарии) и скачок при новом stage floor.
Это механизм на синтетических входах, не измерение запуска владельца или частоты
дефекта в production. Предложение впоследствии реализовано в Labor V4.1 и принято владельцем;
сам этот результат относится к завершённому предварительному анализу.
Локальное свидетельство: `outputs/processing-review-20261129/progress-replay.json`
в evidence workspace `/Users/qb/Documents/ChatGPT/Costerly`.

### MVP безопасность V3.12: закрытие браузерных записей, logout и имена файлов

**completed: реализация и техническая проверка.** 29 ноября 2026,
работа 3.17.4.6, exact runtime `9919392e`.
Закрыты прямые catalog INSERT/UPDATE/DELETE для browser roles, разрешения чтения
сохранены. Удаление сотрудника вызывает одноразовый native logout его открытых
сессий в текущем процессе; постоянных проверок авторизации нет. Имя файла
сериализуется как текст. SQL применён, существующие business rows не переписаны.
Полный чистый локальный и exact-SHA remote gate: 1258 Python/10 browser suites,
4 frozen controls сохранены. Core/wrapper/version/health после rollout согласованы.
Ручная приёмка имени файла и отключения сотрудника отложена владельцем,
[две отдельные проверки остаются в ToDo](TODO.md#приёмка-mvp-безопасности).
Process-local logout не является распределённой revocation-службой.
[Релиз, SQL и проверки](LABOR_V3_12_SECURITY_2026_11_28.md).

### APPROVING, APPROVED, LDSP и навигационный пакет

**completed: реализация и gate.** 28 ноября 2026, Labor V3.6/V3.7,
работа 3.17.4.6. Восстановлены APPROVING и зелёный APPROVED для неизменённого
предмета, готовится Last Estimate/переходы, нули очищаются при фокусе,
Part Coating для LDSP скрыт. Последующие V3.8-V3.11 исправления и их приёмка
записаны выше; отдельную исчерпывающую приёмку всех первоначальных сценариев
V3.6/V3.7 не заявляем.
[Переходы](LABOR_V3_6_TRANSITIONS_2026_11_28.md),
[статусы и исправления](LABOR_V3_7_APPROVAL_2026_11_28.md).

### Изолированное ускорение Last Estimate

**completed: реализация и контролируемые проверки.** 28 ноября 2026,
Labor V3.9, работа 3.17.4.6. Независимые чтения существующего receipt выполняются
ограниченно параллельно. Controlled read witness: V3.8 timeout, V3.9 7.617s CI.
Это не гарантия скорости на проде и не исправление редкого post-deploy таймаута;
расследование последнего отложено владельцем.
[Релиз и сохранённые неудачи](LABOR_V3_9_LAST_ESTIMATE_2026_11_28.md).

### Первичный аудит безопасности

**completed.** 28 ноября 2026, после принятого checkpoint V3.11.
Проверены наиболее прямые риски анонимного/обычного авторизованного пользователя,
предложения обсуждены с владельцем; согласованное MVP исправление опубликовано
как V3.12. Подробный отчёт остаётся в частном evidence workspace. Более широкий
auth redesign/heartbeat не входит в выполненное и не разрешён к реализации.


## Отменено владельцем

### Отдельная электрика в следующем пакете Labor

**cancelled,1декабря2026.** Владелец прямо исключил самостоятельный блок электрики и разбор LED на отдельные микрооперации. Проводка/крепления входят в существующие60min на LED-группу; ADA остаётся5ч LED. Предложение отдельно считать кабели/коннекторы/параметры электрики в этом пакете удалено из actionable TODO. Существующие материалы LED (лента, профиль, блоки питания) и их расчёт не отменены. Дополнительная нумерация не назначалась.

## Более ранние результаты

Реализованные Preparation/Packing, Sheet Processing, Block Assembly, базовый
Part Coating, Management/Overhead, Profile, Machinery, material/catalog, Auth,
Price Sources и observability этапы не становятся новыми задачами из-за старых
пометок ACTIVE. Их релизные записи индексируются в
[журнале версий](RELEASE_HISTORY.md#предыдущие-линейки), исходный Done Log
сохранён [полностью](LEGACY_WORK_JOURNAL_2026_11_29.md#source-done).
Для исторических исходов с неподтверждённой текущей приёмкой статус **unknown**
сохранён в ToDo; код/старое слово completed не заменяет приёмку.

## Организация работы

### Разделены ToDo, Done Log и журнал версий

**completed.** 29 ноября 2026, запрос владельца, документация без нового релиза.
Незавершённые результаты оставлены в одной очереди, выполненные перенесены сюда,
версии вынесены в отдельный журнал. Ближайший план живёт внутри ToDo.
Старые записи сохранены побайтно с исходным commit и SHA256; 71 строка ранее
существовавших локальных дополнений сохранена без публикации. Правило жизненного
цикла закреплено в Work Rules, README/Project Map/handoff направляют в эти журналы.
Проверены побайтное сохранение пяти исходных документов, 173 ссылки/якоря
актуальных записей и точное сохранение обоих локальных дополнений. Изменения
классифицированы как documentation-only; runtime/UI contract не изменён.

### Сохранён V3.12 с частичной приёмкой и подробным конспектом чата

**completed: техническое сохранение и передача контекста.** 29 ноября 2026,
по отдельному запросу владельца, существующая работа3.17.4.6. Exact runtime
9919392e,900 файлов, независимый bundle restore,1258 Python checks/4 frozen
controls successful. Сохранены прежние полные local/remote1258/10 release receipts,
source/records/tags, applied SQL и rollout evidence, manifest/replay/rollback.
Цены приняты; имя файла и employee/two-session logout остаются deferred в ToDo.
Это checkpoint с partial owner acceptance, V3.11 не заменён как предыдущий
полностью принятый. Runtime/main не переопубликованы, версия остаётся V3.12.
[Checkpoint и восстановление](LABOR_V3_12_PRODUCTION_CHECKPOINT_2026_11_29.md).
Подробный локальный конспект содержит историю чата, причины регрессий, решения,
проверки, риски, текущую очередь и готовый стартовый prompt. Он сохранён отдельно
от публичного репозитория и включён в частные checkpoint records. Текущие задачи
по-прежнему живут только в TODO.md.


## Labor V5.19, technical publication4December2026

[verified] Runtime/main `5c011b7451ae09ebffe764293236c46ea99c7f18`, protected publisher, trusted UI release gate run47379543336:2003Python tests,6subtests, all11browser suites,4clean exact-SHA shards. Strict remote rule has no bypass. Local full Python2003 and Navigation passed on identical product source8bdfc1c8; final Calculation group (Calculation, Profile Recovery, Prices, Processing) passed all four suites. The authoritative clean remote exact-SHA gate passed all eleven browser suites. Railway ACTIVE deployment `ced4f822-9f91-4ba6-994d-b9017689aec8`, title Labor V5.19: source requirements, stock geometry and sheet routes. Public Core, wrapper meta, executed wrapper and version.json agree; reload and secondary-tab handoff passed. Official artifact and live receipts: `.artifact-work/labor-v5.19`. Legacy unrelated Workers Builds check is outside the mandatory UI gate and remains a separate deferred infrastructure issue.

Existing work3.17.4.25-.28/.31/.32: source quote ownership across adjacent OCR blocks, general physical carrier requirements including lighting, acrylic facing, contradictory90mm dimension rejection with corroborated scale, separate physical worktop purchase dimensions,30ILS handle fallback and saved In-house/Subcontractor procurement/labor reconciliation. Route failure/retry and unrelated dirty edits verified on1280/390. Existing tests, assertions and deadlines preserved.

[unknown] Full expert/owner acceptance remains pending. Graphical4cm thickness extraction is still incomplete (30mm construction assumption retained); Adda has12unresolved material requirements. Existing furniture_2_corr upstream Detection blocker3.17.4.20 remains separate. No claim of complete costing for those cases. Technical rollback: `labor-v5.18-before-v5.19` at5b0c7c069d8b925ced9887a840b34f7c08a3ec3d. Next authorized action is owner testing of a fresh run, no further implementation scope started.


## Labor V5.20, verified financial mechanism,4December2026

[verified] 3.17.4.25-.28 financial scope published: runtime/main `cc653d7698985d213c3d3eb19a1166d55d3ade98`, build `labor-v5.20-b20261204185000-material-conservation`. Explicit physical part identity survives Demand→Engine allocation→saved scope→Object/Project. Shared compatible source-proven stock is purchased once, cost is distributed with exact-cent conservation; manual settled purchase totals agree at every level. Unknown/incompatible materials are not merged.

[verified] Local2033Python/6subtests and all11browser suites (652.722s), official remote exact-SHA2033Python/11browser/4clean shards (315.099s), trusted [UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47402575903/job/145288021452). Official artifact15877774405, SHA256 `bcd17ede65812e759fe6edd5a12170b0627b29908421598b1a7f3049ccc536ec`, CRC/shard hashes/reaggregation passed. New30mandatory financial cases and36deterministic full cost/export replays across three source PDFs/two furniture recognitions and C/I/A contexts passed, including manual purchase/reopen and unchanged Labor hours. Replay performed no production writes/model/network calls; current catalogs were captured read-only.

Protected publisher verified strict main/no bypass. Railway ACTIVE `c4542cb1-df9b-40ac-99b6-aaa770e349d1`, title `Labor V5.20: conserve material costs and shared purchases`. Public Core, wrapper meta, executed wrapper and version.json agree; reload/blocked secondary tab/zero Core requests before grant/handoff passed at2026-12-04T19:08:58.102Z. Published versions/history/catalogs not rewritten. Technical rollback tag `labor-v5.19-before-v5.20`→`5c011b7451ae09ebffe764293236c46ea99c7f18`. Full accepted product checkpointV5.4 remains. Separate legacy Workers Builds failure remains deferred, actual Pages/Core delivery passed.

[unknown] Owner acceptance of a fresh estimate and full recognition/quote quality remain pending. C21fixed panel versus fifth door, graphical40mm versus construction30mm, external coating pricing and Adda unresolved requirements remain in TODO. This release verifies preservation of known financial cost and purchases, not completeness of those source interpretations. Evidence: `/Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.20`.


## Labor V5.21, verified targeted release,5December2026

[verified] Work3.17.4.25-.28 published after explicit owner approval: runtime/main `db1ec1ddb1e6212da819d87bfd114b98ed00f564`, build `labor-v5.21-b20261205131016-worktop-shelf-front-ownership`. English conditional worktop/shelf blocks, shelf handoff, enriched Hebrew reference573concepts/1473aliases, general source-annotation separation retaining thin boundaries, and existing Front→source owner→Parts correction. No PDF-specific counts, Detection regrouping, catalog or finance rewrite.

[verified] Fresh changed native-locator/horizontal requests with exact-match reuse of unchanged requests: Adda3drawers/1mirror and6drawers/2mirrors/8pull-out shelves/16rails, correct centralB01/leftB03owners; furniture2carcasses/4drawers/2worktop surfaces/shelf1900×200/light fixture; Lev2 9carcasses/17doors/5drawers/3internalB02shelves. No role-quantity regression in furniture/Lev2. Full Company/Israel/Assumption matrix3PDF×3tiers×initial/reopened/manual=27checks passed, no network or production writes. Known costs preserved and compatible purchases shared once.

[verified] Local2080Python/6subtests and all11browser suites (658.143s); clean exact-SHA remote2080Python/11browser/4shards (315.298s), trusted [UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/47513497523/job/145655353105). Official artifact15929847198, SHA256 `a728d73854300e64ce4eef366fc4ec69db9cd28727ce8292a9674c772b07ca65`, CRC/shard hashes/reaggregation passed. Protected strict main/no-bypass publisher passed. Railway ACTIVE `608c8a97-7fa6-4f16-a938-5adbc391f1a5`, title `Labor V5.21: worktops, shelves, annotation geometry and Front ownership`. Public Core/meta/executed wrapper/version.json agree, reload/blocked second tab/zero-Core-before-grant/handoff passed at2026-12-05T11:28:24.636Z. Technical rollback source remains V5.20 `cc653d7698985d213c3d3eb19a1166d55d3ade98`; unrelated local notes preserved.

[unknown] Fresh owner acceptance and full expert geometry/quote completeness remain pending. Furniture source40mm versus construction30mm, extraC21door and external coating/route questions remain deferred. Closed shelf8→4 and shelfdepthunknown issues are not actionable duplicates. Evidence: `/Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.21`.
