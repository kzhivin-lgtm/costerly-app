# Costerly

Текущий production: **Labor V4.5**,30ноября2026,
runtime `de9b03b7aae35a525fd3dfe261711841d1fc5533`. В основных панелях File Review/Project/Object единый IBM Plex
Mono16px: главные действия сиреневые,700/caps; Back/Save Changes/Set Prices,
400/обычный регистр. Верхняя навигация Profile возвращена к общему виду,
внутренние кнопки Profile остаются Mono. Кружки Materials начинаются на оси
родителя, вторичные строки Labor без точек используют типографику материалов.
Суммы Object18px/400 и Total26px/700, прежние40px/оси сохранены.
1489 Python/11 browser suites прошли local и clean exact-SHA GitHub gate;
artifact, remote enforcement и фактическая доставка Core/wrapper подтверждены.
Свежая приёмка владельцем открыта. [История и границы](notes/RELEASE_HISTORY.md).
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
