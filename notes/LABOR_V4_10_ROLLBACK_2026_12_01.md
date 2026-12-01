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
