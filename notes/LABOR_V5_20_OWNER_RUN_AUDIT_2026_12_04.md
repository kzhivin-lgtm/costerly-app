# Labor V5.20: пользовательский прогон, 4 декабря 2026

[verified] Цикл завершён, полная корректность сметы не достигнута. Сохранение уже выбранной стоимости материалов исправилось, но закупка противоречит раскрою, а неопределённая полка ошибочно меняет маршрут обработки всего предмета. Диагностическая итерация в существующих3.17.4.25-.28; runtime, данные сметы, каталоги, настройки и deployment не менялись. Новых model calls нет.

Company080 Wooden Heart; `furniture_corr.pdf`; run `run_a4bb67b2608a4ba4a70dc2b42043e0e4`; estimate `run_a4bb67b2608a4ba4a70dc2b42043e0e4_estimate_20261204191833`;21:18–21:20Israel. Build `labor-v5.20-b20261204185000-material-conservation`. Source SHA256 `14114e33885e8b378d0a95a46d3ec92d172f74fb5d3454c2c24c58922afac07e`. Parts Check55parts, SHA256 `7d1ce51fdf65b9a85b91f492ad51e68eab8f03dd2c255b8aeb23af64dc31e089`, storage download hash verified. Status review_required, partial=true. Себестоимость3039.68ILS exVAT,3586.82ILS gross.

Evidence: `/Users/qb/Documents/ChatGPT/Costerly/.artifact-work/labor-v5.20-owner-audit`. GET records/provider responses, original immutable input/Parts, source_component_audit, financial-audit.json and sheet-route-causal-replay.json preserved. Original source image from the matching source hash was visually checked again.

## 1. Проведение известной стоимости материалов работает

[verified] Plan purchases1985.00ILS equal allocated costs. All known saved summary rows including coating/formulas sum2152.91ILS, matching materials_batch. Materials2152.91 + Labor560.39 + Overhead326.38 =3039.68ILS. Automatic acrylic-faced Assumption plywood is one two-sheet400ILS purchase: body1.216m²/163.26ILS and front1.76334m²/236.74ILS, each assigned one whole sheet. Company laminated plywood2sheets/220ILS. These purchases agree with their layouts. No former front0-cost loss. This confirms the repaired join/allocation path, not complete physical procurement.

## 2. Неопределённая полка отключает обработку остальных панелей

[verified] Saved layout has46placed blanks and a computed panel-saw/drill workload, but one issue, `object-001:cb-material-011: No selected sheet stock`. `calculate_sheet_processing` allows panel_saw only when the entire result issues list is empty. It therefore returns in_house_route=None despite company Panel Saw and Edge Bander both in_house. `_load_object_sheet` interprets this as automatic selected_route=subcontractor. `sheet_pay_metrics` retains only24minutes file preparation,0.4h/25ILS.

[verified] One-factor replay removed only that unrelated shelf issue in memory. Same46blanks, same machinery/rates and351.1760416667minutes saw+drill: route becomes in_house/panel_saw, sheet Labor7.2037014297h/450.24ILS. Known Labor difference425.24ILS before Overhead. This is a route/completeness coupling defect, not a missing CNC or machine setting change. Actual GET confirms Panel Saw/Edge Bander in_house and CNC not_in_house, settings unchanged since4October.

[verified] Saved sheet_processing_choice=None and sheet_procurement=None. Full material costing applies subcontractor procurement only for an explicitly saved subcontractor choice, while the Labor loader has already inferred subcontractor. Thus neither internal processing Labor nor an external service purchase is fully included. This inconsistency is older code exposed by the new partial recognition, not proof that the V5.20 allocation-ID change removed placements.

## 3. Закупка и раскрой расходятся

[verified] Israel Reference5mm HPL plywood: Material Engine purchase1sheet/150.62ILS; saved layout and Panel Saw calculation require2sheets. Second sheet is absent from the purchased material cost. Current `_place_sheet_parts` uses area+waste unless optional sizing metadata is present; no such sizing metadata on this saved5mm candidate. The downstream layout is not reconciled back into procurement. Company17mm2→2 and Assumption17mm2→2 agree. The new conservation tests assert that a planned purchase survives allocation/export, but did not assert procurement quantity equals the applicable physical layout.

## 4. Геометрия полки и столешницы неверна до Resolver

[verified] Original source elevation shows two worktop surfaces1900×460 and1110×360mm, and shelf1900×200mm,4cm thickness annotations. Current source-component response/correction binds one worktop1900×350mm and leaves fixed_open_shelf quantity/dimensions unresolved. Shelf material and coating rows remain None; its groove/profile manufacturing is incomplete. Source model initially assigned overlapping Top observations to shelf and worktop. Correction still failed to establish the shelf owner. Several front findings include invalid bbox coordinate1010, producing invalid_source_target_coordinates/unassigned evidence instead of usable bindings. Hebrew worktop depth46/36and shelf20cm text was read, but not correctly bound to the physical surfaces.

[verified] C21 remains a fifth hinged door despite printed fixed-panel label, producing9handles and10hinges instead of8/8. Front and role-review provider responses repeat the door classification. Handle fallback30ILS works; quantity is wrong. Source-derived display names remain raw Hebrew fragments. External coating Labor quote remains unknown.

## Acceptance gap and next decision

[verified] Pre-release2033Python/11browser and36deterministic financial replays remain valid evidence of the checks performed. Acceptance was incomplete: those checks proved a selected purchase reaches Object/Project/export and unchanged hours for manual purchase/reopen, but did not enforce selected purchase versus layout, or prohibit automatic route changes caused by unrelated incomplete geometry. This fresh result must not be accepted as a complete quote.

Proposed correction, not implemented here: keep manufacturing route separate from completeness and consistently use one selected route for materials/services/Labor; reconcile required physical stock quantity with the applicable existing layout; repair existing source-to-surface binding/correction so all distinct surfaces keep their dimensions. Add these whole-cycle invariants forCompany/Israel/Assumption and partial recognition. Do not replace the pipeline, invent dimensions, silently price unknown quotes, or add a furniture-specific rule. TechnicalV5.19 is not an accepted complete estimate checkpoint and shares the route/stock-code defect, so no automatic rollback is justified by this diagnosis.
