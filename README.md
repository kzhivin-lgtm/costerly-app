# Costerly

Текущий production: **Labor V4.8**,30ноября2026, runtime `5808ae1a69fb79fa438955388eb70d074234189d`.
Возвращён approved UI V4.6, добавлены общий Processing heading/objects,
скрытие Object lazy placeholders, отдельная Unknown группа в Partners и
светлый native Password toggle. Local1506 Python/11 browser suites passed;
clean exact-SHA remote1506/11, artifact, active strict/no-bypass и фактические
Core/wrapper build `labor-v4.8-b20261130175102-interface-detection-v8.4.29` подтверждены.
Свежий прогон владельца pending. Несколько вкладок: только обсуждение,
реализация lock/router/reconnect не входит вV4.8.
[Протокол](notes/LABOR_V4_8_INTERFACE_2026_11_30.md).
КандидатV4.9: согласованные тексты, защита вкладок/FIFO и PDF из Profile.
Полный local1522/11 passed, clean remote gate и доставка ещё ожидаются.
[Текущая работа](notes/LABOR_V4_9_SINGLE_TAB_2026_11_30.md).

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
