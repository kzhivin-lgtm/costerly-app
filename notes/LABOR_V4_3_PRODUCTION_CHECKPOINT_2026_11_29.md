# Labor V4.3: полный production preservation checkpoint

Запрошен владельцем29ноября2026: «Делай полный чекпоинт со всеми, со всеми записями».
Работа3.17.4.6. Это полное сохранение технического состояния с partial owner
acceptance. Свежая приёмка Materials и отложенные filename/logout не закрываются.
Последний полностью принятыйV3.11 и частичныйV3.12 сохранены целиком в пакете.

Runtime:`24f7f0197311cd607664579ed814522d8d4c9159`.
Build:`labor-v4.3-b20261129163911-catalog-groups-labor-style-detection-v8.4.29`.
Runtime tag:`estimation-labor-v4.3-production-checkpoint-2026-11-29`.
Records tag:`estimation-labor-v4.3-checkpoint-records-2026-11-29`.
Точные final records SHA, remote refs и завершение находятся в checkpoint.json
и verification/remote-refs.json. Main/runtime не передеплоены ради checkpoint.

Архив:
/Users/qb/Documents/ChatGPT/Costerly/backups/estimation-labor-v4.3-production-checkpoint-2026-11-29/

[verified]915 точных runtime файлов, source ZIP5206683bytes, неизменённый5MiB
backup guard/exclusions. SHA256:`cec617e10aa2d0e99db80f2987a931032435b772c15b9e48bdf21e6618cdd6e5`.
Независимый clone из bundle совпал с каждым байтом исходников,1489 Python checks
прошли25.494s,4 frozen material controls прошли с запрещённой сетью.
Сохранены full local1489/11 gate649.589s и clean exact-SHA remote1489/11 gate
608.461s, run46286519462/job141420280140, artifact15321115287, digest/CRC проверены.
Полный browser gate не запускался повторно только ради сохранения.

В пакете все доступные записи V4.1/V4.2/V4.3: source/records ZIP и inventories,
bundle, все notes, private конспекты предыдущего/текущего чатов, эскизы включая
неутверждённую desktop-шапку, gates/failed diagnostics, scoped input snapshots,
доступные user attachments, security/SQL/PDF evidence и оба старых checkpoints.
71 локальная строка LEGACY journal сохранена отдельно с working copy и patch,
в exact source не добавлена. Credentials/dependencies/live DB dump исключены.
Три ранних screenshot originals отсутствуют на исходных путях, список в
verification/attachment-copy.json; сохранившиеся эскизы/embedded images включены.

Восстановление только в НОВЫЙ пустой путь:

```sh
python /checkpoint/verify_checkpoint.py --restore /new/empty/path --output /outside/checkpoint/restore.json
python /checkpoint/replay_checkpoint.py --source /new/empty/path
```

Для1489 Python добавить --unit --python /locked/environment/bin/python.
Финальный verifier сравнивает оба tagged source snapshots, manifest и bundle.
Rollback только новым stamped forward revert через trusted exact-SHA gate и
publisher, сохраняя ACL/nonnegative CHECK и issued file/proposal/PDF history.
Actual main/ruleset27499066/trusted gate повторно прочитаны при сохранении;
Core/wrapper live receipt и свежие version.json/health200 совпадают.
Legacy Workers failure141424730855 остаётся deferred, Pages/UI gate успешны.
[Актуальная очередь](TODO.md), [release](RELEASE_HISTORY.md).
