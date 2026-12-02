# Labor V5.4: полный production checkpoint,2декабря2026

[verified] Текущий этап принят владельцем. Runtime не менялся при сохранении checkpoint.

## Идентификаторы и точное восстановление

- Runtime `789a54db2d095c3800e3bf8f46285738c3afa3eb`
- Build `labor-v5.4-b20261201225647-saved-result-approval`
- Runtime tag `estimation-labor-v5.4-production-checkpoint-2026-12-02`
- Records tag `estimation-labor-v5.4-checkpoint-records-2026-12-02`, указывает на отдельный notes-only commit этой записи
- Пакет `/Users/qb/Documents/ChatGPT/Costerly/backups/estimation-labor-v5.4-production-checkpoint-2026-12-02`
- Исходник `source/runtime.zip`: 950 файлов, 5407341 bytes, SHA256 `dcb23872fbb9a888debf3c798ded1066c5b04984f525c515b04d8577fc2795c4`
- `source/records.zip` содержит точные notes текущего checkpoint; runtime и records различаются намеренно
- `checkpoint.bundle` содержит историю и оба tag, без зависимости от удалённого origin
- `checkpoint.json` содержит окончательный records SHA, инвентари и receipts; `MANIFEST.sha256` проверяет весь пакет

Проверка целостности:
```sh
python3 "/Users/qb/Documents/ChatGPT/Costerly/backups/estimation-labor-v5.4-production-checkpoint-2026-12-02/verify_checkpoint.py"
```
Независимое восстановление в НОВЫЙ несуществующий каталог:
```sh
python3 "/Users/qb/Documents/ChatGPT/Costerly/backups/estimation-labor-v5.4-production-checkpoint-2026-12-02/verify_checkpoint.py" --restore /private/tmp/costerly-v54-restored
```
Для повторного Python gate нужен установленный locked environment из requirements и Node, включённый в PATH. Можно указать `--unit --python /absolute/path/to/venv/bin/python`. Установленные зависимости, секреты, сессии авторизации и production DB в пакет не входят. Это exact source/evidence checkpoint, не снапшот живой базы и не разрешение на откат данных/деплой.

## Что принято и чем проверено

### Labor V5.4: принят рабочий цикл и запрошен полный checkpoint

**completed: owner acceptance текущего этапа2декабря2026, продолжение3.17.4.6 и3.17.4.8.** Владелец подтвердил быстрый Approve, нормальные переходы без прежнего ложного Estimating в его прогоне, Saving со спиннером и отсутствие лишних/повторяющихся значений в Project/Partner/Client. «Всё достаточно хорошо работает», «делаем полный checkpoint». Это закрывает текущую live-приёмку обычного цикла. Не приписываем владельцу отдельные три Approve, оба порядка, десять Back, forced timeout или все языковые примеры, они покрыты техническими тестами либо остаются unknown как owner-проверка.

[verified] Runtime `789a54db2d095c3800e3bf8f46285738c3afa3eb`, build `labor-v5.4-b20261201225647-saved-result-approval`; local и clean exact-SHA1703/11 passed, фактическая Core/wrapper parity и handoff подтверждены. Полный checkpoint сохраняет точные Git/ZIP исходники, evidence, контрольные входы, прежний V5.1 с V4.11, отдельные чужие notes-правки. Независимо восстановленный runtime прошёл1703 Python checks и network-blocked Materials4/Detection3 replays. [Checkpoint V5.4](LABOR_V5_4_PRODUCTION_CHECKPOINT_2026_12_02.md).

Пунктуация UI и заглавная первая буква названий записаны только на следующий деплой в TODO; функциональный код и production сейчас не менялись. Отдельная ранее существовавшая metadata ACK race не закрыта. Исходная редкая потеря ready не объявлена диагностированной.



Независимый restore: Git HEAD, состав Git/ZIP и каждый байт runtime совпали; 1703 Python checks passed за 20.418s. Frozen Materials:4 контроля с заблокированной сетью, исходные Parts Check неизменны. Frozen Detection:3 сохранённых provider response, discovery/membership/same_sheet вызываются по разу, один Lev1 object. Платных вызовов нет. Окончательная проверка records ZIP/tag проводится после notes-only commit, receipts входят в `verification`.

Исходный exact-SHA gate:1703 Python и11 browser suites; local781.154s, clean GitHub450.125s/4shards, run46764966841, gate143067982106, artifact15549888418, SHA256 `2ec080c99572cf55817b88ce41f0cc694f417c6bced1335779719bc45aaca5f3`. Полный gate не запускается заново ради notes-only checkpoint; его immutable evidence сохранён. Предыдущий r8 функционально прошёл, optional screenshot завершился timeout; неизменённый полный r9 прошёл без ослабления проверок. Причина самого screenshot timeout неизвестна.

Текущая публичная проверка `2026-12-02T06:47:44.100Z`: HTTP200, Core/meta/executed wrapper/version.json одного build, reload/second-tab/handoff passed, до grant у второй вкладки0 запросов Core. Обычный Python HTTP получил403, Chrome-проверка прошла; это не объявлено сбоем приложения. Main повторно сверяется перед окончательным запечатыванием, не обновляется.

## Доменная база V5.1-V5.4 и защищённые инварианты

- Summary: единый frozen version_id/снимок с PDF, `<Name>_V<n>.pdf` и `<Name>_V<n>_Summary.xlsx`. Старые пары immutable; повтор скачивания не создаёт новую версию. Один лист, компактный логотип/имя/версия/цифровая дата. Четыре фиксированные высоты1.20/0.50/0.80/0.65cm, Arial10 для позиций и ширины9/5/2.3 внедрены вV5.2. Material/Labor, фактические суммы/часы и25% сохранённой employer load без повторного начисления. M+L не равна полной себестоимости с overhead.
- Partner/Project: только существующие scoped записи, явный выбор, первая буква, транслитерация/раскладка и одна ошибка. Focus-clear, пустой blur/Escape возвращают предыдущее. Смысловые переводы не реализованы. Company sharing не заменён per-user-only schema.
- Массив V5.2/V5.3: универсальные размеры/количество, не привязка к столешнице2×1m; явное доказательство массива с source/ref привязкой к детали, порода/текстура не означают массив. Сухая покупная доска, закупка м³ и пакетные производственные нормы. Принятый пример двух столешниц с допусками около8часов относится к согласованным нормам, не к фиксированному размеру любой детали. Подготовка к покрытию не дублируется в производстве; отдельные solid lacquer/oil сценарии и настройки сохраняются. Точные коэффициенты/диапазоны в сохранённых исходниках и протоколе V5.2. Свежий настоящий solid-файл отложен владельцем до наличия файла.
- Стекло/зеркала V5.3: совместимая активная C затем I цена по типу/толщине считается утверждённой полной закупкой готовой обработанной детали. Без старых allowances/повторных наценок обработки и без A только для этих закупок. Остальные Assumption остаются. Нет совместимой цены, нужен quote, не0/A.
- Additional Assembly: текущие группыLED по60мин, по60мин на склейку короба, текущие зеркала/прочие детали; ADA5чLED+8чкороба+3чзеркала=16ч. Отдельная электрика отменена, входит вLED. Ручные overrides сохраняются.
- Approve V5.4: initial/Save уже завершают расчёт; unchanged и saved Approve подтверждают текущий результат через focused ownership/revision read и условную запись approval. Dirty Approve сначала один scoped Save. Без approval-order перераспределения, повторного costing или прогрева соседей. Реальная зависимая правка может сбросить только затронутый расчёт. Warm Back использует готовые снимки, read-only background ничего не сохраняет. Actual estimation polling и15s timeout сохранены.
- Общая цена закупки не зависит от порядка подтверждений; per-stock receipts сохраняют legacy/manual overrides. Действующие UI/auth/tab/issued-document гарантии защищены полным gate.

## Почему обновлён один frozen oracle

Старый Materials replay V5.1 прошёл Lev1/Lev2/FreshLev2, но ожидаемо отличался в трёх ценах Adda: glass1672.88→1098.14; mirror455→350; mirror546.09→420.07. Все прочие поля закупок и unresolved requirements совпали. V5.1 oracle сохранён в `controls/materials/2/expected-v5.1.json`, прежний пакет скопирован без изменения. Новый oracle меняет только эти три утверждённые цены, сверенные с независимым выданным V4 snapshot `evidence/owner-run-v5.3/document-audit.json`, а не автоматически с текущим результатом. Подробный diff в `verification/material-v5.1-comparison.json`. LED/Assembly не менялись.

## Открыто и только на следующий деплой

Единственная очередь: `notes/TODO.md`. Новую версию и work number не угадываем. Пунктуация системных сообщений без конечной одиночной точки; Loading/Updating с многоточием, Approving исключён. Первую букву названий Project/Partner/Client делать заглавной при сохранении, остальной текст/ID/scope сохранить. Никакой реализации/публикации этого сейчас. Уточнение «Убери» не требует удалять универсальный timeout или кнопку. Метрики шрифта/геометрии не менялись.

Отдельно остаётся pre-existing P2 metadata ACK race при быстрых последовательных именованиях, не регрессияV5.4 и не закрыта этим checkpoint. Root cause исходного редкого lost-ready неизвестен, forced recovery проверен технически. Реальный массив deferred до подходящего файла; произвольные смысловые переводы, ADD DETAILS/SEARCH AGAIN и остальные старые deferred требования не активируются. Приёмка текущего этапа не закрывает весь исторический backlog.

## Сохранность и продолжение

Полный предыдущий V5.1 вместе с принятым V4.11 находится в `previous-checkpoints`. Чужие uncommitted TODO/DONE/LEGACY изменения сохранены отдельно в `uncommitted` и не включены в checkpoint commit. Runtime ZIP из Git archive чистого точного SHA, не из dirty worktree. Source helper и его штатные exclusions/default не менялись; после измеренного размера5,407,341bytes применён только к этому full checkpoint operational bound5.2MiB с проверкой inventory/каждого байта. Никаких runtime edits, migrations, destructive recovery, paid provider calls или deploy при checkpoint.

Окончательный records SHA, успешный notes-only gate, проверенные remote peeled tags, byte-identical восстановление records и окончательная integrity receipt находятся в `checkpoint.json`/`verification`. Следующий шаг: при следующем разрешённом деплое выполнить две небольшие сохранённые UI правки, сохраняя принятый цикл V5.4. Сейчас продолжение реализации не разрешено.
