# Costerly

Текущий production: **Labor V4.9**,1декабря2026, runtime `fab9fc1a9db87a1a13eaacd09181acd2285b94d1`.
Согласованные тексты Processing/Approve/Signing out, одна рабочая вкладка с
автоматической передачей по очереди либо статичной заглушкой/manual refresh,
public workflow links и компактный белый PDF с логотипом компании из Profile.
Local1522 Python/11 browser suites и clean exact-SHA remote1522/11 прошли;
обязательный active strict/no-bypass gate и фактическая Core/wrapper версия
`labor-v4.9-b20261130214824-pdf-tabs-detection-v8.4.29` подтверждены. Public reload/handoff
проверены в отдельном анонимном browser context без бизнес-записей.
Свежая приёмка владельца не завершена:1декабря показан сбой Detection validation
на File Review, причина пока unknown. Код Detection в4.9 не менялся.
[Протокол](notes/LABOR_V4_9_SINGLE_TAB_2026_11_30.md).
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
