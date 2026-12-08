# Labor 7.4.1, 8 декабря 2026

[verified] Labor7.4.1 опубликована с прямого разрешения владельца. Техническая
публикация и проверки завершены, приёмка владельцем новой версии pending.
Runtime в main: `d06298fd30e6d6136917d1f44024968ef63fd093`. Точка возврата:
Labor7.4/runtime75e8313dea6a941eef23e1944eb0817963de5f35.

## Изменения

1. Исправлен ложный Retry Save после принятой записи. На сохранённом объекте
   локально воспроизведён Decimal×float125.0 при построении receipt Part Coating.
   Общий labor_pay_metrics нормализует числовую ставку, не меняя формулу.
2. При первом открытии Sheet Processing выбран сохранённый маршрут. Done
   использует существующую заглушку Changing route до ответа. Panel Saw удаляется
   при Subcontractor и возвращается при In-house, исключая старые часы из preview.
   Подтверждены одинаковые оси Sheet Processing/Panel Saw/Elements.
3. Visible panels подписывает конкретную выбранную позицию, включая ручную
   норму площади без индивидуальных part_id. Принадлежность объекту сохранена.
4. Solid Wood требует собственных частей/операций или ручного override;
   неизвестная геометрия собственных позиций остаётся отдельным состоянием.
5. В File Review Project Name, Partner, Client выровнены влево с прежними16px.
6. Пустой числовой инпут имеет корректную строку caret. Проверены сохранённый
   ноль, reopen и0/88/0 для часов/Unit Price на1280/390px. Border, focus ring,
   radius и размеры совпадают, прежние padding и правила количества сохранены.
7. Project: Save prices → Save project → Download Proposal. Save project
   доступна после подтверждённых актуальных цен и выпускает предложение по
   нажатию. Сохранены ошибка/retry, immutable history и первый download.

Рецепт подрядного покрытия, модели, Detection/Estimation и каталоги не менялись.
Работы:3.17.4.6/.11/.12/.32/.37/.39/.41, новая3.17.4.42.

## Публикация и проверка

| Проверка | Результат |
|---|---|
| Exact-SHA gate | [Полный Python,11 browser suites,4shards, success](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/48089973863/job/147568128858) |
| Защита main | Штатный `tools/promote_ui_release.py SHA --publish` проверил trusted gate и действующее remote-правило, затем fast-forward75e8313d→d06298fd |
| Railway | [success,cb6f6ef9-0ce8-449f-ad1f-b97fcb3a20c1](https://railway.com/project/c285a53b-498c-40d3-9805-91880443ec0d/service/75eec217-756a-4ee0-bd3e-0c6d53554778?id=cb6f6ef9-0ce8-449f-ad1f-b97fcb3a20c1&environmentId=c24e8b5b-69a2-44f4-b71e-e5075145a4cb) |
| Core / wrapper meta / executed wrapper / version.json | `labor-v7.4.1-b20261208150858-save-route`, совпали |
| Live Chrome | 2026-12-08T15:23:54.719Z,17:23 в Израиле. Reload, buttonless blocked tab с0Core requests, automatic handoff прошли |

[verified] Live browser probe выполнялся без входа в компанию, изменения её
данных и новых платных прогонов. Подтверждение публикации не является приёмкой
повторного Save реальной сметы владельца.

## Сохранённая история технической проверки

- Первый clean candidatef2269995:2246Python/6subtests/11browser/4shards,
  gate48057153156, итоговый job147449381878, success.
- Полный локальный Python2246/6 и Navigation132.123s прошли. В первом local
  Calculation был timeout12s ожидания preview ACK после chooseFront; журнал
  содержал сформированный receipt, причина потери/задержки ACK не установлена.
  Не менялись таймауты или assertions. Полный Calculation и группа Recovery,
  Prices, Processing прошли повтор299.797s, включая новый отдельный zero-case.
- Отдельный Save/route desktop/mobile43.734s прошёл, включая удаление старого
  Panel Saw и равенство часов сохранённому full cost.
- Финальный общий zero/88/zero тест10.334s прошёл. До него тест размеров
  отклонил эксперимент с общей32px строкой для bare:46px вместо34px.
  Исправлено с учётом существующего padding, до публикации. Отдельная попытка
  проверять0/пустой Purchase Quantity не соответствовала demand constraints;
  бизнес-правило сохранено, ошибочный новый тест исключён, прежние quantity
  и cancellation assertions остаются. Изолированный Unit Price probe без
  Streamlit box-sizing не используется как доказательство дефекта.
- Последнийd06298fd прошёл собственный полный exact-SHA gate и live version check, ссылки выше. Финальный локальный zero-case10.234s прошёл.

## Открыто

Приёмка владельцем7.4.1 и реальная скорость Save на его смете pending.
Сумма Sheet Processing Subcontractor в показанной неполной смете была unknown
при фактически сохранённом выборе. Новая UI не выдумывает недостающую стоимость.
Цикл Estimation, пропавшая геометрия/массив/Elements, следующие после7.4.1.
Несколько сотрудников в Profile и pending SC+80 вручную ещё не приняты.

Дополнение последней проверки:203dde59 на Linux выявил35px у пустого поля
против34px заполненного. Строгое сравнение не ослаблено;d06298fd задаёт
существующую32px высоту внутреннего инпута явно, с прежними отступами и20/32px
высотой строки для bare/required. Локальная Navigation/ObjectsV2/VersionRefresh группа173.771s прошла.
