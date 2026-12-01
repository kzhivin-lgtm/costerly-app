# Labor V4.10: откат к поведению V4.8

Источник: прямое решение владельца1декабря2026. Версия выпуска4.10,
описание «Откат к4.8». База5808ae1a69fb79fa438955388eb70d074234189d.
Build labor-v4.10-b20261201084647-rollback-v4.8-detection-v8.4.29. Сохранить историю4.9 для последующего отдельного возвращения.

Весь runtime/test/tool tree восстанавливается к4.8, кроме трёх синхронных
build/version меток нового выпуска. Новая метка нужна также для принятого
автоматического обнаружения обновления. Непубликованная alias-правка изометрии
не включается, сохранена отдельным patch в локальных evidence. Старые1506
Python checks и11 UI suites4.8 восстановлены по прямому решению, вместе с самим
продуктом, CI workflow/правила/сроки не ослабляются. Local unit exact4.8 passed
15.569s. Accepted local UI4.8 evidence reused for identical runtime; обязательный
clean exact-SHA gate1506/11 всё равно выполняется на новом rollback commit.

User legacy journal SHA256898f188bd8c504686512893337b63d07450e3d13ea10ad34db1b022ee7b8de44
не меняется и не стейджится. Before-commit archive использует уже разрешённый
5.1MiB ceiling текущего release incident; default guard/exclusions не меняются.
Пока candidate, не опубликован. После gate использовать только normal publisher,
затем проверить actual executed wrapper/Core build. Fresh owner RFQ acceptance
отдельна; сам откат не объявляется доказанным устранением ошибки Detection.

## Verified publication

Published65d9ea4b98a0aadcb1502bca6a91509b23e9f896. Exact-SHA run46610613940, gate142516828492,
artifact15469281107 SHA2563be0a1901c87a9c24da0171d4c05b6c9d65d5a3893d492e069183b603fc6c486.
All1506 Python/11 browser suites passed,4 clean shards,221.763s execution/262s
whole workflow. Old local UI4.8 receipts reused for byte-identical code, not
represented as a newly run full local UI matrix. Candidate backup5253280bytes,
923files/CRC/every byte verified. Protected publisher promoted exactSHA, main
fast-forwarded. Actual public browser09:05UTC Core/meta/executed wrapper/version
matchlabor-v4.10-b20261201084647-rollback-v4.8-detection-v8.4.29, ready, noV4.9 native tab gate. No model call or business write during
rollback verification. User legacy journal remains unchanged/unstaged. Owner's
fresh RFQ run is still separate. No accepted checkpoint or Detection success
claimed. Later records are saved locally, not another runtime redeployment.
