# Costerly

Текущий production: **Labor V4.10, откат кV4.8**,1декабря2026, runtime `65d9ea4b98a0aadcb1502bca6a91509b23e9f896`.
Код/тесты/tools совпадают с провереннойV4.8 (5808ae1a), кроме трёх build-меток.
Local1506 Python passed; clean exact-SHA1506/11 gate passed221.763s execution,
262s весь workflow. Normal publisher и actual Core/meta/executed wrapper/version
`labor-v4.10-b20261201084647-rollback-v4.8-detection-v8.4.29` подтверждены.
V4.9 tab/PDF/copy changes withdrawn, история сохранена для отдельного решения.

В работе по прямому решению владельца: **Labor V4.11**, возврат всегоV4.9,
канонизация изометрии и выравнивание Processing/File Review/Profile/Object.
[Состав и доказательства](notes/LABOR_V4_11_RESTORE_AND_TERMINOLOGY_2026_12_01.md).
Свежий RFQ-прогон владельца после отката ещё не подтверждён.
[Протокол](notes/LABOR_V4_10_ROLLBACK_2026_12_01.md).
Последний принятый полный checkpoint: **Labor V3.11**,
[точный архив и восстановление](notes/LABOR_V3_11_PRODUCTION_CHECKPOINT_2026_11_28.md).
Сохранён [полный checkpoint V4.3 с частичной приёмкой](notes/LABOR_V4_3_PRODUCTION_CHECKPOINT_2026_11_29.md),
включая все доступные записи и оба предыдущихV3.11/V3.12 checkpoints.
Preservation и пользовательская приёмка учитываются отдельно: Materials,
filename/logout остаются с исходными границами в TODO.

## Журналы работы

| Документ | Что в нём хранится |
|---|---|
| [ToDo](notes/TODO.md) | Только незавершённые результаты, приоритеты, зависимости, ближайший план |
| [Done Log](notes/DONE_LOG.md) | Выполненные результаты, версия, проверка и границы приёмки |
| [Release History](notes/RELEASE_HISTORY.md) | Что и когда вышло в каждой версии, SHA и подробные протоколы |
| [Work Rules](notes/WORK_RULES.md#task-lifecycle-and-records) | Правило перехода задачи из обсуждения в ToDo и затем в Done |
| [Current handoff](notes/ESTIMATION_LABOR_NEXT_CHAT_HANDOFF_2026_11_14.md) | Текущий контекст, protected behavior и точка продолжения |
| [Project Map](notes/PROJECT_MAP.md) | Где находится код и архитектурные контракты |

Задача может попасть сразу в Done, если выполнена в ходе обсуждения. Техническое
завершение не закрывает отдельную невыполненную приёмку. Нет второй очереди
задач в release notes или handoff. Старые журналы сохранены
[с исходными номерами и SHA256](notes/LEGACY_WORK_JOURNAL_2026_11_29.md).

[UI behavior contract](notes/UI_GUIDELINES.md) и [UI verification](tests/ui/README.md)
остаются обязательными. Runtime changes проходят exact-SHA release gate и штатный
publisher; документационная реорганизация не меняет приложение или номер версии.
