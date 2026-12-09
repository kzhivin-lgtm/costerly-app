# Detection 9.1. Полный чекпоинт от 9 декабря 2026

[verified] Опубликованный код и обязательный release gate подтверждены. В двух свежих production-прогонах Ada сохранены правильные две группы по четыре вида. Это технический чекпоинт с ограниченной предметной приёмкой: новый HSL, полный состав Furniture и причины задержек Mistral не объявлены проверенными.

## Зафиксированная версия

| Запись | Значение |
| --- | --- |
| Работа | 3.17.4.43, прежний номер сохранён |
| Версия | Detection 9.1, отдельно от Labor и Estimation |
| Production runtime | `cf549469eecb70ff3066e300028744c42ca8cfe4` |
| Build Core и wrapper | `detection-v9.1-b20261209193727-island-types` |
| Название Railway | Detection 9.1: Clarify Existing Island Type Selection |
| Railway deployment | `cd5de023-3c16-4b09-b94e-a23616397b2f`, Active / successful |
| Runtime tag | `detection-v9.1-production-checkpoint-2026-12-09` |
| Documents tag | `detection-v9.1-checkpoint-records-2026-12-09` |
| Предыдущий runtime | `54d31bea79564e5cdc16be406cca69f72d68b8e5`, Labor 7.2.5 |
| Rollback tag | `labor-v7.2.5-pre-detection-v9.1-rollback-2026-12-09` |
| Архив | `/Users/qb/Documents/ChatGPT/Costerly/backups/detection-v9.1-production-checkpoint-2026-12-09` |

Runtime и documents commit разделены: снимок документов не означает новый деплой. Точные SHA документов и дополнительных веток указаны в checkpoint.json. Git bundle автономен и не зависит от временных worktree или external object alternates.

## Проверки релиза

[Exact-SHA UI release gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/48388631119/job/148610716600): 2395 Python-проверок, 6 subtests, все 11 браузерных наборов. Publisher проверил действующее strict/no-bypass правило main. Локально тот же состав покрыт на том же SHA после исправления окружения: установленный Chrome вместо отсутствующего Playwright Chromium и корректный VIRTUAL_ENV для подпроцесса. Тесты и runtime для этого не менялись.

Фактические Core DOM, wrapper meta/inline build, браузерный version.json, reload и automatic secondary-tab handoff прошли. Вторая вкладка была без кнопок и Core-frame; после закрытия первой активировалась без ручного refresh. Подписанный пользовательский цикл агентом после деплоя не выполнялся.

Legacy Workers Builds завершился failure, как на предыдущем runtime. Его причина неизвестна и не исправлена; Cloudflare Pages и обязательный UI gate прошли. В отдельном legacy prompt test есть устаревшая фраза: ошибка воспроизводится на неизменённой базе и кандидате, официальный обязательный набор этот тест исторически не включает.

## Продуктовые результаты и скорость

Два внутренних Ada-прогона на одном сохранённом OCR: 60.241 и 64.212 секунды Detection, точные две группы. Два свежих production-прогона дали тот же правильный состав: `002/003/005/007` и `001/004/006/008`. Все восемь видов и четыре страницы сохранены. Левая изометрия в Discovery ещё может называться общим technical_drawing; идеальная классификация не заявлена.

| Свежий прогон | Run ID | OCR, с | Серверный цикл, с |
| --- | --- | ---: | ---: |
| Ada 1 | run_75bb51c7f64e47e1b10116c647715e58 | 4.525 | 67.000 |
| Ada 2 | run_fe52f0cff27f43d5a5bca1b0ea689d2f | 58.305 | 118.165 |
| Furniture 1, первый | run_a6eb1d69d08744ee9858fdc4f42a04c6 | 1.668 | 25.971 |
| Furniture 1, второй | run_287f18abf6554f1082387837e92f71f3 | 3.475 | 35.567 |
| Furniture 2, первый | run_e6659dff18704208a21da95bb2e33fd0 | 2.119 | 18.188 |
| Furniture 2, второй | run_c2a35ba85efc4e6ebd3407bc4f1e9b6f | 1.058 | 18.805 |

12 запросов Mistral, все HTTP200 с первой попытки, без потери страниц. Максимум четыре одновременно, очередь до 8 ms, отправка до 86 ms. Шесть зарегистрированных OCR-циклов не пересекались. В медленном Ada страницы 1 и 4 ждали 57.448 и 35.771 секунды после быстрой отправки; хэши запросов совпадают с быстрым Ada. Это локализует задержку, но не отделяет provider/gateway scheduling от влияния нашего задания или транспорта.

[verified] Исторически мы изменили HTTP-обвязку в Labor 7.1 и добавили bbox-аннотации целых страниц в 7.1.4. В 7.2.3 увеличили многостраничный deadline с 20 до 60 секунд. Detection 9.1 не меняет этот путь. Предложение A/B plain OCR против annotations при одинаковой параллельности остаётся предложением, живой тест не разрешён и не выполнен.

## Состав полного сохранения

Архив сохраняет runtime и records source ZIP, автономный Git bundle и теги, все отслеживаемые документы репозитория, корневые проектные документы, существующие канонические Furniture-бенчмарки, пять исходных PDF (Ada, два Furniture, два HSL), сырые шесть прогонов, внутренние Ada trials и остановленные эксперименты, предыдущий HSL benchmark и release receipts. Незакоммиченные отличия других рабочих веток сохраняются отдельно как base SHA + patch + дополнительные документы; они не подмешиваются в production runtime. Секреты, зависимости, кэши и старые архивы рекурсивно не копируются.

MANIFEST.sha256 контролирует точный состав и байты; verify_checkpoint.py восстанавливает runtime в новый каталог и сверяет исходники с Git. verify_saved_results.py офлайн сверяет исходные PDF, шесть прогонов, покрытие страниц, отсутствие повторов и точные Ada-группы. Завершение упаковки подтверждается отдельным checkpoint-verification.json, проверка не делает model calls и production writes.

## Продолжение

Основной [handoff](DETECTION_V9_1_FULL_CHAT_HANDOFF_2026_12_09.md), актуальный [ToDo](TODO.md), [подробный релиз и диагностика](DETECTION_V9_1_TYPE_GUIDANCE_2026_12_09.md). Полная новая приёмка HSL/Furniture, Mistral A/B и остановленная геометрия остаются открытыми. Production rollback выполняется только после отдельного разрешения владельца, через штатный exact-SHA gate и publisher. Наличие checkpoint не разрешает откат или новые платные прогоны.
