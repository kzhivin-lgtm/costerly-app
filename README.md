# Costerly

Текущий production: **Labor V4.6**,30ноября2026,
runtime `1d0834a6794e19adf7cbecc9ee059305cc7cb0e7`. Все вторичные Object Details
используют единые строки Packing/Trial Installation: общий шрифт, разделители,
ось родительской стрелки, без рамок/плашек/точек. Project Dashboard по умолчанию
закрыт, нижние поясняющие подписи italic. Прежние роли кнопок, суммы18/26px,
редакторы, расчёты, сохранение и approval защищены полным gate.
1505 Python/11 browser suites прошли local и clean exact-SHA GitHub;
три browser-группы и Python работают параллельно. Весь workflow4m23s вместо
V4.5 job10m28s, execution interval3m49s, без сокращения состава проверок.
Artifact, active strict/no-bypass и фактическая доставка Core/wrapper подтверждены.
Свежая приёмка владельцем открыта. Отдельный legacy Workers check завершён failure,
его отложенная починка не входила в этот релиз.
[История и границы](notes/RELEASE_HISTORY.md).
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
