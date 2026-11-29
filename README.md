# Costerly

Текущий production: **Labor V4.2**, уточнение29ноября2026,
runtime `86c061339557befac724c870e80edd2b166749bd`. Утверждённый File Review, общее распознавание названия
по роли текста/ячейкам/разным видам, заглавный Unknown и одинаковые disabled
Search again/Add details. Технические проверки1396/11 и Core/wrapper parity
успешны. LF1 fallback принят владельцем; production-приёмка исправленного Adda
и оставшихся UI-сценариев открыта. [История и границы](notes/RELEASE_HISTORY.md).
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
