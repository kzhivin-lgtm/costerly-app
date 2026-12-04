# Labor V5.19: последний пользовательский прогон, 4 декабря 2026

[verified] Выполнение завершено, критерий корректной полной сметы не выполнен. Диагностическая итерация в рамках 3.17.4.25-.28, без изменения runtime, каталогов, настроек компании, сметы или deployment. Новых model calls нет.

Источник: furniture_corr.pdf, SHA256 14114e33885e8b378d0a95a46d3ec92d172f74fb5d3454c2c24c58922afac07e. Company080 Wooden Heart. Run run_3786d5bf5f4e425cba68c414bf0e66a1, estimate run_3786d5bf5f4e425cba68c414bf0e66a1_estimate_20261204172314, object-001. Обработка 19:23-19:26 Asia/Jerusalem. Сохранённый build labor-v5.19-b20261204150000-source-application-sheet-route. Parts Check 55 строк, hash 7efe8bd356da21b705ada4a4c4175a20fd59ed054cdecaf4046ecb2eacaf51ca. Получен и проверен по SHA256. Один immutable input, один page artifact. source_inventory_verified=false, coverage reviewed_with_open_findings. Себестоимость 4131.99ILS без VAT, 4875.75ILS с VAT, partial=true, review_required.

Все GET receipts, оригинальные provider responses, hash-проверенный Parts Check и причинный replay: `/Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.19-owner-audit`. Исходный чертёж визуально проверен по source-page.png предыдущего аудита, source PDF SHA256 тот же. Новейшая смета выбрана по timestamp rfq_estimates; глобальный created_at в rfq_runs содержит также текст unknown и не используется как доказательство последнего запуска. Первые два lookup артефактов были неверны: таблица связывается через input_id, а не run_id/company_id. Это диагностические GET400, не сбои пользовательского цикла; затем применена подтверждённая схема.

## 1. Фасад теряет площадь и стоимость

[verified] Material Plan cb-material-003 содержит acrylic_faced plywood17mm, девять физических фасадных деталей общей площадью1.76334m², закупка1условный лист,200ILS. Но saved full-cost summary_materials содержит0m²/0ILS при Purchase Quantity1. Это влияет и на общую себестоимость, не только на UI.

Причина подтверждена одним фактором: `_allocation_ids` снимает суффикс `:assumption`, а `_scope_allocation` сравнивает полный demand_id с part IDs без суффикса. Группа деталей создаётся, но при распределении стоимости соответствующих allocations не находится. `sheet_rows` присваивает нулевую площадь и нулевую долю; `_full_cost_summary` считает сумму этих строк authoritative.

Чистый локальный replay исходных plan/lines воспроизводит0m²/0ILS. Замена только проверки join в памяти, без правки кода, даёт1.76334m²/200ILS; сумма материалов2351.41→2563.41 (разница212 с5%consumables и1%packaging). Сохранён front-allocation-causal-replay.json и повторяемый replay_front_allocation.py. Это подтверждение причины, не исправленная рыночная смета:200ILS остаются allowance, остальные дефекты не устранены.

## 2. Неподвижная панель стала дверью

[verified] На чертеже правая панель подписана `פנל קבוע`, fixed panel. Исходный Front response классифицирует C21 как hinged_door по X-штриховке; отдельный front-role-review повторяет это без исправления. В текущем результате5door_front,10hinges,9handles, fixed_panel отсутствует. В предыдущем результате4door_front,8hinges,8handles и1fixed_panel. Новая ручка и две петли добавлены из ошибочной роли.

Текст неподвижной панели отсутствует в сохранённых OCR pages. Основная ивритская спецификация прочитана (11source requirements), поэтому вывод «система совсем не читает иврит» отвергнут. [unknown] По сохранённым ответам нельзя доказать, потерялся ли вертикальный label при подготовке конкретного crop или был неправильно прочитан image model. Подтверждён самый ранний ошибочный semantic result и не сработавшая проверка роли, а не новое разделение объекта Detection.

## 3. Закупка butcher и названия

[verified] Две столешницы1900×460 и1110×360 и полка1900×200 сохранены отдельными физическими поверхностями. Но material_pricing_key_incomplete даёт каждому свой A-кандидат2440×1220 по200ILS, три независимых закупки, всего600ILS. Shared allowance guard допускает только no_company_or_israel_candidate с полным selection_key; этот путь не проходит. Реальная порода/цена не определены, поэтому600ILS не подтверждённая цена древесины. Слияние только названий также не докажет взаимозаменяемость или правильный supplier format.

У всех трёх строк raw Hebrew source text вместо canonical material name. У светильника название тоже стало фрагментом предложения о пазе. `_assumption_candidate` берёт display_name из source_name, куда попала цитата evidence. Это разные роли identity и source citation, не три новых материала и не отдельный материал «паз».

## 4. Что исправилось и что остаётся частичным

[verified] Полка есть,1900×200mm. Свет теперь представлен одним light_fixture allowance200ILS, без доказанной длины LED, профиля, мощности и драйвера. В Solid Wood появились groove/profile, три физические поверхности,2.805375h. Ручка30ILS/шт,9шт270ILS, цена fallback соответствует решению, количество неверно из-за C21. C20теперь360mm вместо90mm. Неправильный Oak20mm/1000mm больше не выбран.

[verified] Толщина дерева остаётся30mm construction assumption, исходная графическая4cm не извлечена, это известное ограничение до V5.19. Coating route not_in_house, hours=null; внешняя работа не оценена.18.0038h/1125.25ILS labor и655.33ILS overhead арифметически складываются с2351.41ILS projected materials в4131.99ILS. Внутренняя арифметика верна, исходные состав/площадь/цены частичны. В предыдущем прогоне6217.55ILS, снижение в основном включает handles1600→270 и дерево1550→600 (теперь allowance), поэтому меньшая сумма не доказывает улучшение сметы.

## Рекомендуемое продолжение, ещё не выполнено

P1 в существующих .25-.28: сначала восстановить одинаковую physical identity в stock allocation и проверить одинаковые Material Plan/Object/Project суммы. Затем закрыть source-labelled fixed/moving role, сохраняя обе проекции и оригинальные labels. После этого проверить compatible grouping неразрешённого stock и canonical названия, сохраняя unknown quote/specification. Не перестраивать pipeline и не делать filename-specific rule. Новая публикация в этой диагностической итерации не выполняется; техническая V5.19 остаётся опубликованной, качество полного owner-result не принято.

## Уточнение ответственности по фактическому diff V5.18 → V5.19

[verified] Сверены5b0c7c06и5c011b74. `_scope_allocation` и зависимость `_full_cost_summary` от проекции material rows существовали доV5.19; последний релиз не создавал эту архитектурную зависимость и не менял формат fallback demand IDs. Причинно значимое изменение V5.19: source acrylic finish теперь меняет material specification на acrylic_faced и сохраняет source choice. Компания не имеет подходящей acrylic позиции, поэтому новые данные переходят с Company пути на Assumption, где старый несогласованный suffix join теряет стоимость. Ошибка реализации/публикации: расширен producer Material Demand без проверки сквозной совместимости и сохранения площади/стоимости на этой новой ветке. Называть это новым переписанным identity algorithm неточно.

[verified] Для worktops V5.19 передаёт отдельные physical surface part IDs и размеры в существующую sheet purchase ветку вместо area-only demand. Полнота recipe/stock fit улучшена, но совместная закупка при material_pricing_key_incomplete не обеспечена. Изолированные fresh Material Engine результаты и полный технический UI gate не проверили инвариант Material Plan allocation total = projected total для реального сочетания source acrylic + Assumption, и не доказали корректность общей закупки неразрешённого timber. Эти пропуски проверки относятся к выпущенной реализации. C21неподвижная панель ошибочно классифицирована в свежем model response, изменение роли не является изменением `_scope_allocation` или доказательством переписанного Detection.
