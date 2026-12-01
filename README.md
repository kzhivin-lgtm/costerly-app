# Costerly

Текущий production: **Labor V4.11**,1декабря2026, runtime `d1c82ec09e40f4967d2e72c4d573e110c23d1ed0`.
Возвращён весь составV4.9 (PDF, вкладки, публичные ссылки и тексты), исправлена
терминология изометрии, выровнены Processing/File Review/Profile/Object.
Local и clean exact-SHA remote1525 Python/11 browser suites прошли.
Normal protected publisher и actual Core/meta/executed wrapper/version
`labor-v4.11-b20261201092737-pdf-tabs-isometric-alignment` подтверждены. Frozen Detection3/3 passed;
свежий Lev_1.pdf прошёл по сообщению владельца, логотипы проверены.
Приёмка нового company PDF и остальных сценариевV4.9 остаётся открытой.
[Состав и доказательства](notes/LABOR_V4_11_RESTORE_AND_TERMINOLOGY_2026_12_01.md).
Владелец принял текущий этапV4.11 и запросил полный checkpoint1декабря2026.
[Полный checkpoint V4.11](notes/LABOR_V4_11_PRODUCTION_CHECKPOINT_2026_12_01.md),
[подробный handoff для нового чата](notes/LABOR_V4_11_FULL_CHAT_HANDOFF_2026_12_01.md).
ПредыдущийV4.3 сохранён внутри пакета целиком, включаяV3.11/V3.12. Старые явно
отложенные проверки не закрываются автоматически при сохранении.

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
