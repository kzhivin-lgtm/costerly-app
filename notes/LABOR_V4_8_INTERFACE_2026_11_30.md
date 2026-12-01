# Labor V4.8: интерфейс

Статус: published, technical verification passed, partial owner acceptance; отдельные сценарии pending. Работа3.17.4.6, public LaborV4.8.

Владелец30ноября подтвердил Cmd+новую Core-вкладку как триггер cold black loading
и разрешил повторить весь UI V4.6 поверхV4.7. Это не acceptance всех сценариев.
V4.7 runtime386c825e: V4.5 product с parallel CI. Источник UI V4.6:1d0834a6.
Последний полностью принятый checkpointV3.11; partialV3.12/V4.3 сохранены.

## Одобренные изменения

- Все Object secondary details как Packing/Trial,13px/42px, оси родителя,
  без вложенных карточек/bullets; Project Dashboard defaultclosed, local toggle,
  italic нижние пояснения, весь approved scopeV4.6.
- Processing: общий existing icon-only mark и ink heading Reading your file,
  Identifying objects for your estimate; inline timer18px и progress неизменны.
- Убрать transient серые Object placeholders, сохранив готовность и bridges.
- Partners: отдельная Unknown display-группа для null/unmatched partner projects.
  Live readonly проверка: Lev legacy project8aa1c416 partner null; WORKROOM project
  adf9c90c корректно связан90857b26. Не переносить DB/не менять frozen history/PDF.
- Password eye сохранить. Уточнение владельца: фон поля/кнопки светлый во всех
  состояниях и системной тёмной теме. Авторизацию и persistence не менять.

## Защищённые сценарии и проверка

Не менять цены/Detection/Estimation/записи/callbacks/progress timers/auth/router.
Сохранить весь обязательный1505+ Python/11 browser gate, pending/failure/retry,
материалы/драфты/Save/APPROVE/issuedPDF, navigation/reconnect/zoom/mobile.
Добавить проверки shared Processing typography/mobile, native light/dark eye и
Unknown hierarchy/no-rerun. Для placeholders подтвердить реальный lazy DOM.
Unit/local UI/official exactSHA gate/actual production delivery/приёмка владельца
являются отдельными результатами. Публикация только через strict publisher.

## Вкладки, отдельное решение

Только дизайн, без реализации. Рассмотреть одну рабочую вкладку на browser
profile/origin с нейтральной заглушкой во второй, explicit Retry после закрытия.
Canonical app-ссылки и старые/directCore маршруты требуют согласованной политики.
Tab-lock сам по себе не cross-device security/DB concurrency protection.
Новый router/reconnect/lock или автоперехват не одобрены. TODO остаётся единственным
бэклогом, этот файл является протоколом release scope/evidence.


## Проверка и публикация

Runtime5808ae1a69fb79fa438955388eb70d074234189d, build
`labor-v4.8-b20261130175102-interface-detection-v8.4.29`.
Local полный1506/11:703.973s. Запуск до commit от базы683b176c с dirty tree;
все24 файла hashed до/после и byte-identical с runtime commit. Это не clean local
checkout; независимый официальный exactSHA gate clean,1506/11 без сокращений.
Первый local attempt:1505 passed/1 failed, старое literal HTML assertion без
нового data-partner-id. Оно обновлено под тот же native details contract;
отдельный parser и actual browser проверяют изоляцию Partner/Unknown и no-rerun.
Визуальный probe выявил тёмные края accessory container после первого button-only
CSS, контейнер исправлен до runtime candidate. Light/dark8 native состояний и
сохранение значения/show-hide проверены, screenshots отдельно сохранены.

Серые40px blocks подтверждены как настоящие Streamlit stSkeleton, в том числе
в0px custom material bridge. CSS scoped только Object/aria-hidden placeholders.
Браузерный тест держит настоящий component response, проверяет displaynone/0px
при смонтированном iframe, затем освобождает его и проходит editor/финансовые checks.
Processing shared heading сравнивается с настоящим Project header1280/390/320,
старые progress/timer/receipt/failure/repeat сценарии сохранены.

GHA46478707657, gate142062556120, artifact15405304345,
SHA25692d20602173859f9f0028605fdecca5b0aac68205a01903304ff9ed7208ccb36.
CRC/safeZIP/exactSHA/clean/4shards/полный состав/новые и старые receipts проверены.
Execution interval234.584s, весь workflow271s. Параллельная CI без изменений.
Штатный publisher проверил active strict/no-bypass ruleset27499066/trustedApp15368;
после публикации это подтверждено повторно. Main не обходился/не force-pushed.
Candidate archive5235627bytes, CRC/all24 files/journal byte match под неизменным
5242880 guard, lossless compression и прежние exclusions. Receipts в evidence.

Actual anonymous public IABtab20: Core и wrapper одинаковогоV4.8 build, iframe
is-ready, Sign in, Password input/button/accessory white. Public version.json200
и Core health200/ok. Ранний urllib probe403 разрешён обычным UA read-only probe;
готовность подтверждена настоящим browser DOM, не одним deployment status.
Pages142066493312 success; отдельный legacy Workers142069818264 failure, причина
unknown, не исправлялась в этой UI задаче. Fresh authenticated owner/model-output
acceptance pending; полного нового checkpoint нет. Runtime published по прямому
разрешению владельца, multi-tab обсуждение после готовности, без реализации.

Evidence: local-full/gate-report.json, candidate-source-hashes.json,
local-final-verification.json, official-gate-verification.json,
public-delivery.json, remote-enforcement.json, candidate-backup-verification.json
в labor-v4.8-verification каталоге текущего desktop task.


## Уточнение порядка согласования и частичная приёмка владельца

После публикации владелец уточнил, что сначала требовалось согласовать решение
нескольких вкладок и UI, затем коммитить/публиковать общий результат. Агент неверно
разделил UI и обсуждение вкладок и признал нарушение порядка. Предыдущая запись о
прямом разрешении runtime publish не отражает эту последующую явную коррекцию.
ДляV4.9 сначала явно согласовать полный scope/поведение/UI и порядок выпуска,
затем реализация, проверка, commit и публикация в согласованных границах.
КодV4.9 пока не менялся.
В свежем прогоне владелец сказал: Processing в целом неплох, измененияV4.6 на
месте, пункт с серыми плашками прошёл, Projects пока принимается. Это частичная
приёмка, остальные неупомянутые сценарии pending. Следующие тексты Processing
и Approving:<name> записаны в TODO дляV4.9. ОткатV4.8 не запрошен.
