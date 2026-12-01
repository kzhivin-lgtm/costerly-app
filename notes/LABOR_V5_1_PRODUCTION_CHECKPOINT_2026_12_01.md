# Labor V5.1: production preservation checkpoint,1декабря2026

Прямой запрос владельца после «summary окей»: сделать checkpoint. Summary принят.
Подсказки Partner/Project и Approving ещё не проверены владельцем. Его ожидание,
что ошибок не будет, не является результатом проверки. Это checkpoint сохранения
со строго указанной частичной owner-приёмкой, не полная приёмка всех функций.
Работы3.16.5/3.17.4.8/3.17.4.6, нового блока или runtime-релиза нет.

Runtime: `cfb76cd2de99e1dea1c32db40691b5d94abb829e`.
Build: `labor-v5.1-b20261201121941-summary-project-suggestions`.
Runtime tag: `estimation-labor-v5.1-production-checkpoint-2026-12-01`.
Records tag: `estimation-labor-v5.1-checkpoint-records-2026-12-01`. Итоговый SHA records и результаты финальной сверки:
`checkpoint.json` и `verification/` в пакете.

Пакет:
`/Users/qb/Documents/ChatGPT/Costerly/backups/estimation-labor-v5.1-production-checkpoint-2026-12-01`.

[verified] Независимое восстановление runtime: 938 файлов,
каждый исходный байт совпал с ZIP/Git bundle. 5327511 bytes,
CRC/inventory проверены. Все1548 Python checks прошли30.953s,4 frozen material
controls и3 полных Detection response replay прошли с запрещённой сетью и без
новых provider calls. После добавления окончательных records выполняется ещё
одна сверка обоих исходных архивов и manifest. Финальный receipt в пакете.

Сохранены полный local11 suites752.290s, final1548 Python, clean exact-SHA
1548/11 remote231.342s execution, workflow46646421278/gate142641488036,
artifact15487843935 и независимая проверка digest/CRC/four clean shards.
Actual Core/meta/executed wrapper/version и reload/second-tab/handoff проверены
2026-12-01T12:36:10.590Z. Сохранение checkpoint не означает повтор этих живых
сценариев или новой пользовательской проверки, их receipts сохранены.

**Следующий деплой, не текущее содержимое:** B/MATERIAL9, C/used in object5,
D:G/unit-QTY-money2.3, позиции10 pt и одна гарнитура без shrinkToFit. Ширины
трактуются в cm по LibreOffice-макету. Сохранить четыре фиксированные высоты.
Текущий XLSX-шаблон и runtime не менялись. Точное открытое требование находится
в [единственном TODO](TODO.md#summaryxls-расширить-material-и-закрепить-шрифт).
Непроверенные подсказки/Approving и смысловой перевод не объявлены завершёнными.

Состав: exact runtime/records ZIP+inventories, Git bundle и tags, manifest/verifier,
принятые XLSX-макеты и текущие доказательства тестов/публикации/хранилища,
доступные вложения. Прежний immutable V4.11 package целиком, включая более ранние
checkpoints и offline controls. Параллельные незакоммиченные TODO/DONE/LEGACY
изменения сохранены отдельно как patch+working copy, не смешаны с exact source.
Credentials, installed dependencies и live DB dump исключены. Использован прежний
validated backup helper с неизменными exclusions/default и установленной для
этого product tree разовой границей5.1MiB. Старые пакеты не перезаписаны.

Восстановление только в НОВЫЙ пустой путь:

```sh
python /checkpoint/verify_checkpoint.py --restore /new/empty/path --output /outside/restore.json
python /checkpoint/replay_checkpoint.py --source /new/empty/path
python /checkpoint/replay_detection_checkpoint.py --source /new/empty/path --output /outside/detection
```

Для1548 Python добавить `--unit --python /locked/environment/bin/python`.
Locked зависимости восстановить по сохранённому `uv.lock`. Production rollback
только новым forward release через trusted exact-SHA gate/publisher. Сохранить
ACL/nonnegative CHECK, immutable issued history и предыдущий полностью принятый
[checkpoint V4.11](LABOR_V4_11_PRODUCTION_CHECKPOINT_2026_12_01.md).
