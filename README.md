# Costerly

Текущий production: **Labor V4.3**,29ноября2026,
runtime `4c55f530d2499b2c20e773a75570843504d1ceaf`. Materials в Object Details разделены на компактные
раскрываемые группы с подытогами; Metal появляется только при конструкционном
металле. Цены и формулы не изменены. Полный local gate и clean exact-SHA GitHub
gate:1413 Python/11 browser suites, Core/wrapper delivery подтверждён.
Свежая пользовательская приёмка группировки остаётся открытой.
[История и границы](notes/RELEASE_HISTORY.md).
Последний принятый полный checkpoint: **Labor V3.11**,
[точный архив и восстановление](notes/LABOR_V3_11_PRODUCTION_CHECKPOINT_2026_11_28.md).
Сохранён [checkpoint V3.12 с частичной приёмкой](notes/LABOR_V3_12_PRODUCTION_CHECKPOINT_2026_11_29.md).
V3.12 технически проверен; владелец принял ввод цены, ручные имя файла/logout
отложены. Публикация и пользовательская приёмка учитываются отдельно.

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
