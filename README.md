# Costerly

Текущий production: **Labor V4.7, интерфейс V4.5**,30ноября2026,
runtime `386c825e9abe5208e5608a1afee40a907ff43ea4`. По явному решению владельца интерфейс
возвращён к `de9b03b7`: все product bytes совпадают с V4.5 кроме новой синхронной
метки сборки. Параллельная CI сохранена. Полный UI прошёл local1505/11 до
переименования; финальные метки дополнительно1505/3 local и полный clean
exact-SHA GitHub1505/11 gate; artifact, strict/no-bypass и
фактическая доставка одинакового Core/wrapper build подтверждены.
Следующий шаг: свежий прогон Lev1 владельцем на app.costerly.ai. V4.6 повторно
не накатывать до его результата и решения. Отдельная проработка маршрутизации
и новых вкладок записана в TODO. Откат не объявляется исправлением Cmd/Core пути.
[Протокол](notes/LABOR_V4_6_UNIFORM_DETAILS_2026_11_30.md#published-v47-restoring-v45).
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
