# Labor 7.3.1. Проверка валидатора

[verified] Текущий кандидат прошёл локальные проверки кода и повторную обработку трёх сохранённых ответов. Геометрия Ada остаётся частично оценочной, решение о публикации открыто. Снимок ниже показывает состояние при первоначальном ревью.

- Код формирует один набор node_ref для запроса, схемы и проверки ответа. В коррекции используется тот же формат и набор узлов в пределах запроса. Источник размера сверяется со своим объектом, исходным числом и единицей.
- В промпте у размерной линии один выдаваемый source_ref. Поддержка старых написаний остаётся в чтении сохранённых данных. Неверная ссылка на узел в ответе изолируется от корректных строк.
- Графическая размерная линия может подтвердить размер по концам на границах узла. При равносильном конфликте проекций ось передаётся на уточнение или оценку.
- Рабочий текст формируют [сборка запроса](../tools/estimation_document_components.py) и [инструкции по критическим осям](../tools/estimation_casework_geometry.py). Полный снимок кода и промптов предназначен для человека. Его содержимое не загружается в модель.

На трёх сохранённых запросах инструкции занимали 20,8–25,6 тыс. символов. Новая сборка создаёт 7,7–13,3 тыс. символов инструкций. Больше всего убрала повторная схема ответа в тексте. Исходные свидетельства и изображения по этим проходам остались в запросе. Предыдущая телеметрия провайдера показала 30,6–78,3 тыс. входных токенов за проход с контекстом и изображениями. Новый объём токенов и время провайдера ещё не измерялись.

## Снимок правил при первоначальном ревью

### Договор предварительной оценки

Предлагаемый договор7.3.1: предварительная экономическая оценка по неполному архитектурному замыслу. Front сохраняет физические узлы/панели/фурнитуру, отделяя подвижность и annotations. Геометрия связывает обычные числовые размерные линии, выносные, границы и linked views, без обязательных слов осей. Техническая целостность ID/source/company/run/hash/единиц/арифметики остаётся строгой; интерпретация документа и конструкционные оценки допускают неопределённость. Подтверждённый источник не равен подтверждённой привязке. Оценки пересматриваются, доказанные поля меняются только при проверенном противоречии. Корректор адресно разрешает важные для стоимости конфликты; расчёт продолжается с явным допущением. Helpers дают observations/candidates через общий Inventory/реестр, не независимые переписиParts. Нормы материалов/труда общие, отсутствуют filename/ожидаемые counts/геометрия конкретного benchmark в runtime. Приёмка сравнивает физический состав/габариты/площади/материалы/труд и эквивалентные представления источника, не только JSON/пустые поля/старую цену.

### Полный system prompt прежнего кандидата

Текст реконструирован из сохранённого candidate request: неизменённые части сохранены, блокCRITICAL GEOMETRY заменён текущей функциейinstructions. Dynamic source/view/ID menus передаются отдельным JSON schema/context, численные ID не являются содержательными инструкциями.

```text
Bind manufacturing source notes to supplied physical component observations.
Each object_id is ONE physical commercial object with linked views. Identity is locked.
When critical_geometry_nodes are supplied, inspect their missing body axes too and
return critical_dimensions by selecting the exact issued node_ref tokens. Do not rebuild a node name from object and block strings. For each missing node,
locate that SAME physical assembly in the owned orthographic views. Supply
projection_bindings with its exact issued view_id and contour_ids. Select only
contours enclosing this one node, not another bay, a whole-object footprint or
an annotation. With no suitable native contours, bbox_px may locate the same
physical assembly; otherwise bbox_px is null and code uses the selected contours.
Set horizontal_axis to width or depth of THIS node; a return can show its width
in a Side view. A Top view's other axis is the other physical plan axis. Never
use the same physical longitudinal axis in two views as both width and depth.
Code computes dimensions from the normalized source spans and image calibration.
The cross-view assignment remains a recorded construction estimate. Retain
source-proven dimension_notes where available. Omit an unresolved dimension. Never estimate a source fact or substitute a slab for a body.
Every bbox_px is [left, top, right, bottom] in PIXELS of the exact named image in
image_frames, with origin at its top left. Right cannot exceed the frame width;
bottom cannot exceed the frame height. Do not return percentages or 0-1000 values.
Each surface MUST locate its own physical_source {view_id,bbox_px}, a tight box
around the physical material in the full clean view, not its caption or detail crop.
These physical regions own the material quantity. observation_ids are supporting
source context and can be shared ONLY when distinct primary physical regions prove
distinct components. A shared plan footprint is not two separately owned surfaces.
For an upper floating shelf and lower worktop prefer their different HEIGHTS in
an elevation as primary regions; use their Top view as supporting context.
Do not identify background gypsum construction or a text block as a worktop.
Group only observations of the SAME physical worktop, visible shelf or lighting run.
A worktop may have several non-overlapping surfaces with DIFFERENT lengths/depths.
Keep those surfaces inside ONE worktop component, with separate dimension_notes.
Do not create a new component merely because its depth changes. Each observation ID
may support multiple components but MUST NOT create a repeated physical material
region. A whole-component front observation can support its multiple surfaces.
Observed horizontal-feature roles are provisional: use the image and notes to distinguish
the upper floating shelf from the lower worktop. Never reuse the same physical observation
for both. Keep the floating upper shelf separate from the lower worktop.
Native plan footprints are candidates, not material facts. A carcass footprint
may be smaller than its worktop: prefer explicit outer-panel dimensions in the
corresponding elevation notes over an underlying cabinet footprint assumption. They may support a worktop
only when explicit source notes or visible worktop observations establish that worktop.
Use a distinct native footprint for each surface of a stepped/compound worktop.
Before reading dimensions, locate where each slab sits in the elevation.
The worktop seats on top of the lower units. A separate board above those
units with open space below is a different component. Coplanar worktop
sections of different depths still use the worktop's own elevation height.
Keep native IDs only if their contour is physically inside the reported
panel region. Do not group parallel strips at different elevations as one
thickness edge.
Where a linked Top view shows the surface, return plan_source with that view_id
and its own closed polygon in that full view's pixels. Trace the actual panel
edges, including a rounded boundary if drawn. Read dashed hidden edges for a
stacked shelf when they establish its separate footprint. The two footprints
may overlap on the plan because their elevations differ. Keep the primary
physical_source on the elevation when useful. Use null plan_source when the
plan does not establish those edges or for a lighting run. Never report the
entire cabinet footprint as a shelf outline.
Read ALL linked views. Do not count alternative views twice or invent hidden parts.
Cabinet interior shelf-count notes do not identify the visible floating shelf.
For dimension_notes quote existing source_text with its source_ref, or copy a literal
annotation VISIBLE in a supplied image. For image transcription use source_ref
image:<frame_id> and bbox_px tightly around the TEXT in that exact frame, with its printed number
and unit. number/unit may retain the printed pair or be its exact unit conversion,
for example quote46cm can be number46/unitcm or number460/unitmm. The physical
value must exactly agree with the quoted measurement. Never invent OCR references.
An already normalized printed dimension may use source_ref dimension:<source_id>
from normalized_dimension_anchors, its exact label, printed number and established unit.
Records marked binding=unbound retain normalized source values even when no PDF dimension
line was found. Use their exact measurement: ID when the source actually measures your
owned surface. Their presence alone does not prove ownership. Radius/diameter are not depth.
A bare printed number transcribed from an image may use the common unit ONLY when
at least two supplied normalized anchors in that SAME view establish that unit.
Keep the exact bare quote and its text crop; never infer units from another view.
Otherwise bare numbers without units must be left for calibrated geometric measurement.
length is the long axis, width is physical depth, thickness is stock thickness.
Do not confuse radius, depth and thickness. Use null bbox_px for existing refs.
Check short vertical dimensions at the two faces of each horizontal panel. For a
bare thickness numeral use the exact caption crop and the native IDs of the panel
edge in physical_source.candidate_ids. Select those IDs from elevation_panel_candidates.
The caption may sit alongside the object in a dimension chain. Inspect any enlarged
dimension tracks for small printed captions. Use the exact detail frame ID and its own
pixel coordinates when citing its caption. Compare the tick ends to the actual upper
and lower faces of the panel in the full view. Before returning
a shelf or worktop, look for its own thickness at both faces, around the panel
and in its leader callouts, even if length and depth are already complete.
Never select the
gap between stacked parts, an outline of the entire cabinet, or a reference line.
Use an empty candidate_ids list when no native edge matches the physical surface.
Different depth notes belong to separate surfaces. Never resolve them by averaging.
No prices, new objects, default dimensions, unsupported seams or invented materials.
Return every supported physical component without a document-wide component-count cutoff.
Use at most 16 surfaces per component,
6 notes and 8 observations per surface, matching:
{"type": "object", "properties": {"components": {"type": "array", "items": {"anyOf": [{"type": "object", "properties": {"object_id": {"type": "string"}, "role": {"type": "string", "enum": ["worktop"]}, "surfaces": {"type": "array", "minItems": 1, "maxItems": 16, "items": {"type": "object", "properties": {"observation_ids": {"type": "array", "minItems": 1, "maxItems": 8, "items": {"type": "string"}}, "physical_source": {"type": "object", "properties": {"view_id": {"type": "string"}, "bbox_px": {"type": "array", "items": {"type": "number", "minimum": 0}, "minItems": 4, "maxItems": 4}, "candidate_ids": {"type": "array", "maxItems": 8, "items": {"type": "string"}}}, "required": ["view_id", "bbox_px", "candidate_ids"], "additionalProperties": false}, "plan_source": {"anyOf": [{"type": "object", "properties": {"view_id": {"type": "string"}, "polygon_px": {"type": "array", "minItems": 3, "maxItems": 32, "items": {"type": "array", "minItems": 2, "maxItems": 2, "items": {"type": "number", "minimum": 0}}}}, "required": ["view_id", "polygon_px"], "additionalProperties": false}, {"type": "null"}]}, "dimension_notes": {"type": "array", "maxItems": 6, "items": {"type": "object", "properties": {"axis": {"type": "string", "enum": ["length", "width", "thickness"]}, "source_ref": {"type": "string"}, "quote": {"type": "string", "maxLength": 1000}, "bbox_px": {"anyOf": [{"type": "array", "items": {"type": "number", "minimum": 0}, "minItems": 4, "maxItems": 4}, {"type": "null"}]}, "number": {"type": "number", "exclusiveMinimum": 0}, "unit": {"type": "string", "enum": ["mm", "cm", "m"]}}, "required": ["axis", "source_ref", "quote", "bbox_px", "number", "unit"], "additionalProperties": false}}}, "required": ["observation_ids", "physical_source", "plan_source", "dimension_notes"], "additionalProperties": false}}}, "required": ["object_id", "role", "surfaces"], "additionalProperties": false}, {"type": "object", "properties": {"object_id": {"type": "string"}, "role": {"type": "string", "enum": ["fixed_open_shelf", "led_strip_run"]}, "surfaces": {"type": "array", "minItems": 1, "maxItems": 1, "items": {"type": "object", "properties": {"observation_ids": {"type": "array", "minItems": 1, "maxItems": 8, "items": {"type": "string"}}, "physical_source": {"type": "object", "properties": {"view_id": {"type": "string"}, "bbox_px": {"type": "array", "items": {"type": "number", "minimum": 0}, "minItems": 4, "maxItems": 4}, "candidate_ids": {"type": "array", "maxItems": 8, "items": {"type": "string"}}}, "required": ["view_id", "bbox_px", "candidate_ids"], "additionalProperties": false}, "plan_source": {"anyOf": [{"type": "object", "properties": {"view_id": {"type": "string"}, "polygon_px": {"type": "array", "minItems": 3, "maxItems": 32, "items": {"type": "array", "minItems": 2, "maxItems": 2, "items": {"type": "number", "minimum": 0}}}}, "required": ["view_id", "polygon_px"], "additionalProperties": false}, {"type": "null"}]}, "dimension_notes": {"type": "array", "maxItems": 6, "items": {"type": "object", "properties": {"axis": {"type": "string", "enum": ["length", "width", "thickness"]}, "source_ref": {"type": "string"}, "quote": {"type": "string", "maxLength": 1000}, "bbox_px": {"anyOf": [{"type": "array", "items": {"type": "number", "minimum": 0}, "minItems": 4, "maxItems": 4}, {"type": "null"}]}, "number": {"type": "number", "exclusiveMinimum": 0}, "unit": {"type": "string", "enum": ["mm", "cm", "m"]}}, "required": ["axis", "source_ref", "quote", "bbox_px", "number", "unit"], "additionalProperties": false}}}, "required": ["observation_ids", "physical_source", "plan_source", "dimension_notes"], "additionalProperties": false}}, "shelf_mounting": {"type": "string", "enum": ["wall", "casework", "unknown"]}}, "required": ["object_id", "role", "surfaces", "shelf_mounting"], "additionalProperties": false}]}}}, "required": ["components"], "additionalProperties": false}
THICKNESS SEARCH FOR EACH SHELF AND EACH WORKTOP SURFACE
After identifying the physical panel, actively scan the short dimension lines
around its two faces, both ends, and any leader or detail callout that points to
that panel. Search near the panel and at the margin where its extension lines
end, even when length and depth are already known. Prioritize the plausible
numbers 10, 20, 30, 40 and 50 in millimetres, and 1, 2, 3, 4 and 5 where the
view uses centimetres, including bare numerals in dimension chains.
These are search cues. Verify the exact printed number, units and owner, and
retain other supported thicknesses. A nearby radius, gap, shelf count, or
carcass dimension does not establish the panel thickness.

CONDITIONAL BLOCK: WORKTOP / COUNTERTOP
Apply only when the supplied Understanding, Front, inventory or source notes
identify a worktop/working horizontal surface. A kitchen name is not proof of a
particular worktop, substrate or appliance. Search the following features; do
not add a feature merely because it is common.
1. Establish each physical worktop and its distinct surfaces. Separate an
independent panel, a continuous compound surface, a material change and a proven
joint. A depth change alone is not a seam. Different views are not extra parts.
2. Examine Top/plan for the true outside outline, overhangs, L/U/stepped or curved
segments, radii, openings and holes. Do not replace a complex shape with its
bounding rectangle. Use Front/Side/section/details/axonometric to identify the
same physical surface. Perspective alone does not establish metric area. Keep
unknown shape unknown when the plan and other explicit evidence are inadequate.
3. Projected outlines can overlap shelves, wall cabinets or other parts at
DIFFERENT HEIGHTS. Their overlapping Top projections do not make them one part
or duplicate material. Use elevations, heights, labels and line styles together.
Dashed/hidden lines are supporting cues, not automatic shelf or worktop labels.
Use distinct elevation regions to establish vertically stacked physical owners;
the shared Top view can support their shape without owning both quantities.
4. Bind dimensions to this worktop, not the carcass underneath. Look for its own
lengths, depths, offsets, overhangs and interfaces in ANY linked view. Explicit
worktop notes override a smaller cabinet footprint. Do not confuse length,
depth, radius, installed height and thickness.
5. Read source-specific material/type/species/finish: timber panel, butcher
block, faced substrate, natural stone, quartz composite, ceramic, metal, etc.
Distinguish core, facing, underlayer, laminated layers and thickened edge.
A shared material clause does not merge physical parts. Room name, colour and
wood appearance do not establish the substrate or an exact wood species.
6. Search specifically for thickness in dimension lines, sections, edge details
and notes, including graphical dimensions without the word thickness. Preserve
the printed number, unit and evidence before exact millimetre normalization.
Use the shared shelf-and-worktop thickness search. Separate metal skin/slab
thickness from total build-up or an apparent thickened edge. A stock default
cannot serve as a measured dimension.
7. Check for sinks, hobs/cooktops, integrated extractors, taps, dispensers,
power modules, cable entries, ventilation and other SHOWN built-ins/openings.
Bind each to its surface, purpose, count and known opening geometry. Appliance
outside size is not the installation cut-out. Retain specified top/under/flush
mounting or an integrated bowl; recess/rabbet and through-opening differ.
Use source or supplied appliance specifications, not guessed installation sizes.
Count one physical opening once across views. Keep the existing worktop_cutouts
contract for observed openings; do not confuse door edges, seams or markings
with openings and do not request a purchase-area deduction.
8. Retain specified edge profiles, chamfers, radii, polishing, exposed cut-out
edges, laminations, edge strips, upstands/backsplashes, vertical returns and
supports. Distinguish extra material parts from machining of the same part.
Keep proven joints; do not invent seams along cabinet divisions. Preserve
specified fixings, reinforcement, sealing and interface/clearance requirements;
do not impose one manufacturer's clearances on all materials.
9. Preserve grain/pattern direction, face finish and exposed-edge treatment.
A ready finished panel does not automatically need coating. Timber alone does
not prove lacquer. Separate making a cut-out, fitting a supplied appliance and
supplying the appliance; source scope decides whether equipment is purchased.
10. Keep outside outline, internal openings, net finished area and machining
requirements distinct. Purchased blank/stock is not the same as net area.
Do not automatically subtract sink/hob holes from material purchasing, nor add
the removed piece as a positive part. Existing procurement/costing owns buying.
11. Carry physical identity, count, views, surfaces, material, thickness,
openings, attachments and operations with source references. Keep confirmed,
assumed, conflicting and unknown properties distinct. Missing information is
not confirmed absence. Unknown dimensions cannot erase an identified worktop.
Never silently discard an accepted part downstream. Recognize composition and
ownership first, then resolve geometry/dimensions, then cost it.

CONDITIONAL BLOCK: WALL / OPEN / BETWEEN-CABINET SHELVES
Apply only when Understanding, Front, inventory or source notes identify shelves.
A shelf can float, cantilever, rest on adjacent blocks or be fixed/clamped
BETWEEN cabinets. A separate wall fixing is not required for shelf identity.
1. Identify each shelf and its functional role: wall/open/between-block,
internal, fixed, adjustable or pull-out only when supported. Do not mistake
carcass top/bottom, a worktop, front or decoration for a shelf merely because
it is horizontal. Preserve the existing distinction between internal
cabinet_shelf and exterior fixed_open_shelf.
2. Count every physical shelf, including two, three, four or more vertically
stacked identical or different shelves. Use Front/Side/section, heights and
explicit counts. One Top outline may represent SEVERAL shelves at different
heights. A common shape template is not quantity one; repeated views are not
extra copies. Do not invent unseen shelves. An explicit two-per-cabinet clause
belongs to the applicable cabinet bays, not each door, and must not duplicate
already represented shelves.
3. Inspect Top/plan for each shelf's own outline, varying depth, radii, curves,
column/cable/other cut-outs. Corroborate identity in other linked views. Never
replace it with the whole cabinet/worktop bounding box. With no adequate plan,
retain proven information from other views and leave the missing shape unknown.
4. Shelves above one another or a worktop, or between cabinets, can share or
overlap Top projections. Different heights/physical roles retain different
identities even with identical plan outlines. Dashed/hidden/occluded lines are
supporting evidence together with labels, elevations and location, never the
only test. Distinct elevation owners can share plan context without duplicate
material quantity. Do not discard a proven shelf because its Top outline overlaps.
5. Read each shelf's material/species/facing/finish/build-up and thickness.
Inherit a common specification only within its proven scope, not from a nearby
worktop or matching appearance. Separate solid sheet, hollow/composite shelf
and thickened front edge. Preserve source units then normalize; do not apply
wood-worktop thickness ranges to glass or metal shelves.
6. Retain shown supports, brackets, concealed pins, side fixings, runners,
rebates and between-block bearings/clamping, plus wall/column interfaces.
Being supported by cabinets does not merge the shelf into them. Do not invent
fixing type/count or structural capacity from a silhouette. Keep explicitly
stated loads and support requirements as requirements. Distinguish an independent
wall-hung shelf from a shelf borne by casework so the estimating recipe can
assign one mounting kit per physical wall-hung shelf.
7. Specifically search for recessed/surface lighting, linear LED strips/modules,
spot lights or illuminated profiles. Inspect source text, symbols, groove lines,
profile details, wiring and linked views. Common lighting is a SEARCH cue, not
permission to add lights to every shelf. Separate render glow from a specified
lighting requirement and bind each light run to the correct shelf and side.
8. Where lighting is confirmed, check separately for strip/fixture, channel,
diffuser, end caps, connectors, wiring, driver, switch/sensor/dimmer. Retain
specified run lengths/counts, voltage, power, colour temperature and other
characteristics. Do not assume a complete kit, full-shelf light length, or one
driver per shelf. Multiple shelves can share power/control if specified.
Unknown components remain unknown; never buy a kit plus its contents twice.
9. Preserve the specified lighting groove/rebate, cable channel/exit holes,
access and fixings on their physical carrier. Recessed and surface mounting
differ; LED presence alone does not prove a routed groove. Light, channel and
machining groove are distinct linked requirements, not one generic light item.
Count every physical run/operation once across views.
10. Retain specified edge/face finish, radii, chamfers, slots, holes, pattern
orientation and wall/column/cabinet interfaces. Preserve specified glass/metal
properties or processing, without adding them by default. Contact with a column
or neighboring cabinet does not turn the shelf into that construction.
11. Transfer every confirmed shelf with identity, role, count, spatial/height
relationships, views, shape, material, thickness, supports, lighting and
operations, all source-linked. Keep confirmed counts when dimensions are
unknown. Multiple physical shelves must never vanish because the compiler
expects one surface. Keep uncertainties separate from the confirmed parts.
Recognize composition and ownership first, then geometry/dimensions, then cost.

CRITICAL GEOMETRY: PHYSICAL MEANING AND COMMON SENSE
For each node, consider what the commercial object IS and what this particular
node does: chair, storage cabinet, kitchen run, counter, display, shelf, etc.
A whole multi-section kitchen run is not one cabinet or one panel. Judge the
node's width/depth/height in that physical context, not by its role name alone.
Unusually deep/shallow bodies, very tall/short furniture, and implausibly long
or short runs require another look at the SAME source and all linked views.
Examples are review cues, NOT limits: depth around1.5m, height around4m, or
body depth5-10cm can be legitimate for a different object. A50cm kitchen run
may be a single section rather than the complete kitchen. Do not force a
source-proven exceptional design to normal furniture sizes.
Check first: did a longitudinal span, total run, radius, opening, adjacent
module or room dimension get assigned to this node's depth? Does a contour
union include another bay? Are the horizontal axes the same physical axis
seen twice? Check node-local regions, printed dimension endpoints and notes.
Use the already established normalized units. Never reinterpret units simply
because a size is surprising. Preserve literals and retain conflicting evidence.
Use exact issued source and node references. If no unique source assignment is
possible, leave the axis unbound; code continues with a recorded preliminary
estimate. Do not invent a printed dimension or erase independent known parts.
Ordinary architectural drawings usually label a dimension line only with a
number. Words such as length, width, depth or height are NOT required. Read the
dimension line and its extension endpoints, identify the physical edges they
measure, and reconcile those edges between the object's views. A projection's
name alone does not define this particular node's axes: a return can expose
its width in another view. Trace the same physical span, never assign one
longitudinal dimension to both width and depth. Use normal dimension chains
and geometry relationships; preserve the source numbers and established units.
An exceptional size is reviewed against source evidence, not forbidden by type.
If a node/axis link remains ambiguous, retain the observation and continue with
a labelled estimate instead of throwing away a correctly read numeral.
Review only the requested missing/suspect axes. Known context is supplied to
check consistency, not for freely replacing every valid dimension.

OUTPUT ADAPTER FOR THIS EXISTING STAGE:
Return only the supplied component schema. One fixed_open_shelf component is ONE
physical shelf, with exactly one surface. For stacked shelves return separate
components with distinct elevation regions; a common Top view is supporting context.
A worktop can retain several distinct surfaces, at most 16.
Use linked-view context IDs to read ALL owned views, never as material quantity.
Page-review observations are provisional. Reject/reinterpret a mislabeled shelf
or worktop using the images; a whole shelving unit is not one shelf plane.
Open shelves may be PARTS WITHIN A CARCASS, not independent wall-hung products.
When the drawing proves a shelf is inside its cabinet, use casework even when a
dimension is missing. A shelf inside its cabinet is never wall-mounted stock.
Set shelf_mounting to wall for independent wall-hung or floating shelves, to
casework if the shelf bears on adjacent furniture, or unknown if unresolved.
An independent horizontal board along a wall with open air beneath it is
wall-mounted if no furniture is carrying it. Abutting a column or wall at
one end does not establish support from casework.
For a non-shelf component in the same schema branch, use unknown.
An open shelf inside a carcass does not prove a wall fixing.
Existing carcass_top/carcass_bottom parts are context: do not invent an additional
worktop or shelf for the same visible panel unless a distinct extra part is shown
or explicitly specified. Do not modify those existing carcass/front parts.
Do not infer a whole-view rectangle to be a panel. Keep source requirements and
existing worktop_outline/worktop_cutouts intact for their established consumers.
Do not create prices, labor, appliances for supply, or unrelated carcass/front edits.
For dimension_notes, source_ref is an exact OCR ledger reference containing the
verbatim quote, a supplied dimension anchor ID, or image:<frame_id> for a note
read from the pixels. Observation IDs are not dimension sources. If an OCR block
does not contain the quoted depth/thickness text, use image:<frame_id> and locate
that printed text in bbox_px; do not cite a nearby OCR block or panel box.

```

## Полная дополнительная инструкция corrective pass

```text
Single corrective pass. Reinspect the original linked images. Resolve physical ownership before dimensions. Locate a tight physical_source region for every source-observed component. Use distinct elevation heights for stacked features. Observation IDs are supporting context, not physical surface identities; sharing one cannot duplicate its material area. Use the actual OCR paragraph containing each quote, or an image transcription with its text crop. For a bare thickness number, use its normalized anchor or the literal caption, the established view unit and the native edge IDs. Apply the same thickness search to shelves and worktops. Return only changed or missing evidence for the validation issues. Omit unchanged components except to append a missing thickness note with its candidate_ids. If doing so, copy each protected surface's original physical_source.view_id, bbox_px and existing length and depth notes exactly. Return the same component schema, no new commercial objects, invented references, dimensions or prices. For critical_geometry_nodes inspect all linked views for the requested missing body dimensions. Return critical_dimensions only using issued node_ref and source_ref choices. Copy a source measurement, never an estimated value. Do not use a worktop depth as cabinet depth, or cabinet width as depth. Omit dimensions that cannot be uniquely bound to that body. The caller will continue with a recorded construction estimate.
```

## Фактические Python-проверки кандидата

Это исходники текущего checkout, а не обещание, что они прошли приёмку. В частности, endpoint tolerances и mapping fallbacks ещё требуют проверки на реальныхsource controls.

### tools/estimation_document_components.py

SHA256`43adfaa36e816cbf094c77e23f8c664c87bd376a9cb168e53451aea593ab9fe4`.

#### _note_dimensions

```python
def _note_dimensions(notes, oid, ids, observed, ledger, anchors, *, native_edge=None, views=None, detail_frames=None,
                     physical=None, unavailable_edges=frozenset()):
    if not isinstance(notes,list) or len(notes)>MAX_NOTES:
        raise ValueError("Source dimension note limit exceeded")
    sizes,rejected={},[]
    for note in notes:
        if not isinstance(note,dict):
            rejected.append({"reason":"invalid_dimension_note","supplied":note});continue
        axis,ref,quote,value,unit=(note.get(k) for k in ("axis","source_ref","quote","number","unit"))
        valid=(axis in {"length","width","thickness","height","depth"} and isinstance(ref,str)
               and isinstance(quote,str) and 0<len(quote)<=MAX_QUOTE
               and type(value) in (int,float) and isfinite(value) and value>0
               and unit in {"mm","cm","m"})
        frame_id=ref.removeprefix("image:") if valid and ref.startswith("image:") else None
        detail=(detail_frames or {}).get(frame_id)
        vid=detail["view_id"] if detail else frame_id
        source_views={row["source"]["view_id"] for row in observed.values() if row["object_id"]==oid}
        box=_normalized_source_box(note, detail or (views or {}).get(vid)) if vid in source_views else None
        image=bool(valid and box)
        existing=(valid and ref in ledger[oid] and quote in ledger[oid][ref])
        from use_cases.cycle_facts.references import resolve_measurement_reference
        from use_cases.cycle_facts.units import same_measurement_text
        anchor = resolve_measurement_reference(ref, quote, value*LENGTH_FACTORS[unit], oid, anchors) if valid else None
        if anchor and anchor.get("property", "unknown") not in {"unknown", axis, "depth" if axis == "width" else axis}:
            rejected.append({"reason":"dimension_property_does_not_measure_axis","supplied":deepcopy(note)});continue
        bound_anchor=(anchor and anchor["object_id"]==oid and anchor["view_id"] in source_views
                      and same_measurement_text(quote,anchor["label"]) and value*LENGTH_FACTORS[unit]==anchor["value_mm"])
        if bound_anchor and axis=="width" and physical and anchor.get("property","unknown")=="unknown":
            # A real number in another projection is not yet this surface's depth.
            own_view=(views or {}).get(physical.get("view_id"),{})
            region=_normalized_source_box(physical,own_view) if own_view else None
            plan_axis = ("x" if region and region[2]-region[0]<region[3]-region[1] else "y")
            span = region[0::2] if region and plan_axis=="x" else region[1::2] if region else []
            proven = (anchor.get("view_id")==physical.get("view_id") and own_view.get("projection")=="Top view"
                      and anchor.get("axis")==plan_axis and len(anchor.get("bounds",()))==2
                      and all(abs(a-b)<=max(5,.03*(span[1]-span[0])) for a,b in zip(anchor["bounds"],span)))
            if not proven:
                rejected.append({"reason":"surface_depth_owner_or_physical_axis_unproven","supplied":deepcopy(note)});continue
        if not (image or existing or bound_anchor):
            rejected.append({"reason":"unbound_component_dimension_note","supplied":deepcopy(note)});continue
        text=re.sub(r"(?<=\d)(?=[א-תa-z])"," ",normalize_hebrew(quote))
        units={"mm":r"(?<!\w)(?:mm|ממ)(?!\w)","cm":r"(?<!\w)(?:cm|סמ)(?!\w)","m":r"(?<!\w)(?:m|metres?|meters?|מטר|מטרים)(?!\w)"}
        numbers=[float(n.replace(',','.')) for n in re.findall(r"\d+(?:[.,]\d+)?",quote)]
        unit_anchors=[a for a in anchors.values() if a.get("object_id")==oid and a.get("view_id")==vid
                      and a.get("unit_basis") in {"mm","cm","m"} and a.get("binding") != "unbound" and a.get("value_mm",0)>0]
        calibrated_unit=(image and len({a["source_id"] for a in unit_anchors})>=2
                         and {a["unit_basis"] for a in unit_anchors}=={unit})
        factors=LENGTH_FACTORS
        printed_units=[u for u,pattern in units.items() if re.search(pattern,text)]
        # The model may provide either the printed pair (46, cm) or its exact
        # normalization (460, mm). Both must prove the SAME physical length
        # from the quote. A bare number still requires same-view unit evidence.
        source_pairs=[]
        for source_unit,pattern in units.items():
            source_pairs.extend((float(m.group(1).replace(',', '.')),source_unit)
                for m in re.finditer(r"(?<![\d.])(\d+(?:[.,]\d+)?)\s*"+pattern,text))
        bare_number=bool(re.fullmatch(r"\s*\d+(?:[.,]\d+)?\s*",quote))
        if not source_pairs and not printed_units and image and bare_number and len({a["source_id"] for a in unit_anchors})>=2 and len({a["unit_basis"] for a in unit_anchors})==1:
            source_pairs=[(n,unit_anchors[0]["unit_basis"]) for n in numbers]
        physical_mm=value*factors[unit]
        proofs=[(n,u) for n,u in source_pairs if abs(n*factors[u]-physical_mm)<.01]
        if not bound_anchor and not proofs:
            rejected.append({"reason":"printed_number_or_explicit_unit_missing","supplied":deepcopy(note)});continue
        explicit_unit=bool(printed_units)
        calibrated_unit=bool(image and not printed_units and proofs)
        normalized_quote=(proofs[0] if proofs and proofs[0]!=(value,unit) else None)
        edge_proof = None
        if image and axis == "thickness" and not re.search(r"עובי|thick|толщ", quote, re.I):
            plain_measurement = bare_number or any(
                re.fullmatch(r"\d+(?:[.,]\d+)?\s*" + pattern, text) for pattern in units.values())
            if plain_measurement and physical and physical["view_id"] == vid:
                edges = [native_edge] if native_edge else []
                edges.extend(_edges_beside_caption(physical, views[vid], box, detail_frames or {}))
                for edge in edges:
                    if _edge_ids(edge) & unavailable_edges:
                        continue
                    top, bottom = edge["edge_y"]
                    gap = max(top - box[3], box[1] - bottom, 0)
                    if gap <= max(bottom - top, box[3] - box[1]):
                        edge_proof = _edge_thickness_proof(edge, views[vid], unit_anchors, physical_mm)
                    if edge_proof:
                        break
            if not edge_proof:
                rejected.append({"reason": "thickness_label_missing_or_edge_unverified", "supplied": deepcopy(note)})
                continue
        if bound_anchor and axis == "thickness":
            if native_edge and native_edge["view_id"] == anchor["view_id"] and anchor.get("axis") == "y":
                span = anchor["bounds"]
                edge_span = native_edge["edge_y"]
                tolerance = 2000 / views[native_edge["view_id"]]["height"]
                if all(abs(a - b) <= tolerance for a, b in zip(span, edge_span)):
                    edge_proof = _edge_thickness_proof(native_edge, views[native_edge["view_id"]],
                        [a for a in anchors.values() if a["view_id"] == native_edge["view_id"]], physical_mm)
            if not edge_proof:
                rejected.append({"reason": "thickness_anchor_does_not_measure_the_owned_edge", "supplied": deepcopy(note)})
                continue
        mm=value*LENGTH_FACTORS[unit]
        if axis in sizes and abs(sizes[axis]["mm"]-mm)>.01:
            raise ValueError("Different dimensions require distinct physical surfaces")
        if image:
            ref="image-literal:"+vid+":"+sha256(json.dumps([box,quote],ensure_ascii=False).encode()).hexdigest()[:20]
        sizes[axis]={"mm":mm,"basis":"source_note_dimension","refs":[ref],"source_quote":quote,
                     **({"literal_source":{"view_id":vid,"bbox_crop_1000":box,"recognition":"model_image_transcription",
                        **({"frame_id":frame_id,"bbox_px":note["bbox_px"]} if "bbox_px" in note else {})}} if image else {}),
                     **({"unit_basis":"source_view_dimension_consensus","unit_source_refs":[a["source_id"] for a in unit_anchors]}
                        if calibrated_unit and not explicit_unit else {}),
                     **({"normalized_dimension_anchor":deepcopy(anchor)} if bound_anchor else {}),
                     **({"native_edge_thickness_proof": edge_proof} if edge_proof else {}),
                     **({"printed_measurement":{"number":normalized_quote[0],"unit":normalized_quote[1]},
                         "normalization":"exact_source_unit_conversion"} if normalized_quote else {})}
    return sizes,rejected
```

#### component_provider_schema

```python
def component_provider_schema(raw_schema):
    """Share identical grammar nodes without dropping a single issued choice.

    Repeating the source menu in both slab branches and critical notes can exceed
    the provider's compiled grammar limit even for a one-page document. Local
    $defs retain the exact same JSON Schema contract and strict inventories.
    """
    from agents.anthropic_adapter import strip_schema_for_claude
    result = strip_schema_for_claude(raw_schema)
    branches = result["properties"]["components"]["items"]["anyOf"]
    surface = branches[0]["properties"]["surfaces"]["items"]
    if any(branch["properties"]["surfaces"]["items"] != surface for branch in branches[1:]):
        raise ValueError("Component surface contracts must agree before sharing their grammar")
    note = surface["properties"]["dimension_notes"]["items"]["properties"]
    menu = note["source_ref"]
    note["source_ref"] = {"$ref": "#/$defs/issued_source_ref"}
    result["$defs"] = {"issued_source_ref": menu, "source_surface": surface}
    for branch in branches:
        branch["properties"]["surfaces"]["items"] = {"$ref": "#/$defs/source_surface"}
    if "critical_dimensions" in result["properties"]:
        result["properties"]["critical_dimensions"]["items"]["properties"]["dimension_notes"]["items"]["properties"]["source_ref"] = {
            "$ref": "#/$defs/issued_source_ref"}
    return result
```

#### bind_critical_dimensions

```python
def bind_critical_dimensions(rows, nodes, observed, ledger, anchors, views, detail_frames, *, geometry=None, projection_claims=None):
    """Bind corrective body readings without relaxing source/value/owner checks.

    Source identity/value/axis stay strict. For several bodies, assigning a
    retained note to one issued node is a contextual construction estimate,
    not a newly proved physical source binding. Native geometry cross-checks it.
    """
    if not isinstance(rows, list):
        raise ValueError("Invalid critical dimension readings")
    accepted = {}
    from use_cases.estimation_node_contract import node_reference
    from tools.estimation_node_geometry import projection_source, projection_identity
    menu = {node_reference(oid, bid): (oid, bid) for oid, bid in nodes}
    claims = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        key = menu.get(row.get("node_ref")) if "node_ref" in row else (row.get("object_id"), row.get("block_id"))
        if key not in nodes:
            continue
        for projection in row.get("projection_bindings", []):
            try:
                vid, _, _, box = projection_source(projection, views, object_id=key[0])
            except ValueError:
                continue  # Rejected with its reason by the per-node binder below.
            claims.setdefault(projection_identity(vid, box), set()).add(key)
    claimed = dict(projection_claims or {})
    for identity, owners in claims.items():
        prior = claimed.get(identity)
        if identity in claimed and prior is not None:
            owners.add(prior)
        claimed[identity] = next(iter(owners)) if len(owners) == 1 else None
    for row in rows:
        key = (menu.get(row.get("node_ref")) if isinstance(row,dict) and "node_ref" in row else
               (row.get("object_id"),row.get("block_id")) if isinstance(row,dict) else None)
        if key not in nodes:
            raise ValueError("Critical dimension has a foreign node")
        oid, bid = key
        notes = row.get("dimension_notes")
        if not isinstance(notes, list) or any(note.get("axis") not in nodes[key]["missing_axes"] for note in notes):
            raise ValueError("Critical dimension changed a known or foreign axis")
        sizes, rejected = _note_dimensions(notes, oid, [], observed, ledger, anchors,
                                          views=views, detail_frames=detail_frames)
        if key in accepted:
            raise ValueError("Duplicate critical dimension owner")
        from use_cases.cycle_facts.registry import _PROPERTIES
        from use_cases.cycle_facts.units import normalize_measurement_text
        source_bound_axes={}
        for axis in sorted(list(sizes),key=lambda a:(a!="width",a!="height",a)):
            size=sizes[axis]
            anchor_property = size.get("normalized_dimension_anchor", {}).get("property")
            properties = {p.lastgroup for p in _PROPERTIES.finditer(normalize_measurement_text(size.get("source_quote", "")))}
            if anchor_property == axis or axis in properties:
                source_bound_axes[axis]=size["mm"]
                continue
            from tools.estimation_node_geometry import source_axis_binding
            proof=(source_axis_binding(size,axis,row.get("projection_bindings",[]),
                {**nodes[key],"source_bound_axes":source_bound_axes},views,
                geometry["objects"][oid]["printed_dimensions"],object_id=oid) if geometry is not None else None)
            if proof:
                size["axis_binding"]=proof
                source_bound_axes[axis]=size["mm"]
            else:
                rejected.append({"reason":"critical_dimension_owner_axis_unresolved","axis":axis,"dimension":sizes.pop(axis),
                    "detail":"Source value retained; dimension endpoints do not yet prove this node's physical axis."})
        if geometry is not None:
            from tools.estimation_node_geometry import bind_node_projections
            projected, issues = bind_node_projections(row.get("projection_bindings", []), {**nodes[key],"source_bound_axes":source_bound_axes}, views,
                geometry["objects"][oid]["printed_dimensions"], object_id=oid, block_id=bid, claimed=claimed)
            rejected.extend(issues)
            for axis, size in projected.items():
                if axis not in sizes:
                    sizes[axis] = size
                elif abs(sizes[axis]["mm"]-size["mm"]) > max(5,.03*size["mm"]):
                    rejected.append({"reason":"source_note_conflicts_with_node_projection", "axis":axis})
        for axis, size in sizes.items():
            size["owner"] = {"object_id": oid, "block_id": bid, "axis": axis}
            if nodes[key]["object_casework_count"] != 1:
                size.update(basis="construction_assumption", policy="critical_geometry_v1",
                    reason="Existing normalized source dimension assigned to this node from linked-view context; physical assignment is preliminary.")
        accepted[key] = {"object_id": oid, "block_id": bid, "dimensions": sizes, "rejected": rejected}
        if projection_claims is not None:
            for size in sizes.values():
                if binding := size.get("projection_binding"):
                    identity = projection_identity(binding["view_id"], binding["bbox_px"])
                    projection_claims[identity] = key
    return list(accepted.values())
```

### tools/estimation_node_geometry.py

SHA256`a05391c9a5e346010ebbdc2d41e44ff7f2d5b598df3485347f7c9688f2008929`.

#### projection_source

```python
def projection_source(row, views, *, object_id):
    """Validate source ownership and return its native region, without measuring."""
    vid = row.get("view_id") if isinstance(row, dict) else None
    view = views.get(vid, {})
    if not view or view.get("object_id", object_id) != object_id:
        raise ValueError("Node projection belongs to a foreign view")
    ids = row.get("contour_ids") or []
    if not isinstance(ids, list) or len(ids) != len(set(ids)) or any(not isinstance(cid, str) for cid in ids):
        raise ValueError("Invalid node contour references")
    box = row.get("bbox_px")
    supplied_box = box
    valid_box = (isinstance(box, list) and len(box) == 4
                 and all(type(x) in (int, float) and isfinite(x) for x in box)
                 and 0 <= box[0] < box[2] <= view["width"] and 0 <= box[1] < box[3] <= view["height"])
    if supplied_box is not None and not valid_box:
        raise ValueError("Invalid node projection region")
    if ids:
        native = source_appearance_boxes({"appearances": {vid: ids}}, views, object_id=object_id)
        box = native[0]["bbox"]
        if valid_box:
            overlap=max(0,min(box[2],supplied_box[2])-max(box[0],supplied_box[0])) * max(0,min(box[3],supplied_box[3])-max(box[1],supplied_box[1]))
            area=(box[2]-box[0])*(box[3]-box[1])
            if overlap < .8*area:
                raise ValueError("Node contours exceed the supplied physical region")
    elif not (isinstance(box, list) and len(box) == 4
              and all(type(x) in (int, float) and isfinite(x) for x in box)
              and 0 <= box[0] < box[2] <= view["width"] and 0 <= box[1] < box[3] <= view["height"]):
        raise ValueError("Node projection region unresolved")
    return vid, view, ids, box
```

#### physical_axis_mapping

```python
def physical_axis_mapping(row,node,view,box,ids,printed,*,accepted=None):
    """Resolve local physical axes from agreeing spans, not a view-name ban."""
    known={axis:value.get("value_mm") for axis,value in node.get("measurements",{}).items()
           if value.get("value_mm") and value.get("method") not in {"unresolved","construction_assumption"}}
    known.update({axis:value["mm"] for axis,value in (accepted or {}).items() if value.get("mm")})
    known.update(node.get("source_bound_axes",{}))
    projection=view.get("projection")
    if projection=="Top view":
        values={axis:_measured_span(view,box,axis,ids,printed) for axis in ("x","y")}
        for physical in ("width","depth"):
            if not known.get(physical):continue
            matches=[axis for axis,mm in values.items() if mm and abs(mm-known[physical])<=max(10,.08*known[physical])]
            if len(matches)==1:
                axis=matches[0];other="y" if axis=="x" else "x"
                return {axis:physical,other:"depth" if physical=="width" else "width"}
            if len(matches)==2 and abs(values["x"]-values["y"])<=max(5,.03*values["x"]):
                return {"x":"width","y":"depth"}  # Equal plan axes commute.
        return {}
    result={"y":"height"}
    value=_measured_span(view,box,"x",ids,printed)
    supported=[axis for axis in ("width","depth") if known.get(axis) and value
               and abs(value-known[axis])<=max(10,.08*known[axis])]
    if len(supported)==1:result["x"]=supported[0]
    elif projection in {"Front elevation","Rear view"}:result["x"]="width"
    elif projection in {"Side view","Section"} and node.get("object_casework_count",1)==1:
        result["x"]="depth"
    # An unresolved local horizontal correspondence does not erase known height.
    return result
```

#### source_axis_binding

```python
def source_axis_binding(size,axis,rows,node,views,printed,*,object_id):
    """A bare normalized numeral can prove an axis through its dimension span.

    Source-ID/value/unit verification has already run. Here the source line's
    extension endpoints must agree with this node's owned appearance. Ordinary
    drawings do not have to print words such as width/depth beside the numeral.
    """
    anchor=size.get("normalized_dimension_anchor",{})
    vid=anchor.get("view_id");view=views.get(vid,{})
    source_axis=anchor.get("axis");bounds=anchor.get("bounds")
    if (not view or view.get("object_id",object_id)!=object_id or source_axis not in {"x","y"}
            or not isinstance(bounds,(list,tuple)) or len(bounds)!=2):return None
    for row in rows:
        if row.get("view_id")!=vid:continue
        try:_,_,ids,box=projection_source(row,views,object_id=object_id)
        except ValueError:continue
        mapping=physical_axis_mapping(row,node,view,box,ids,printed)
        # A sideways return may expose its longitudinal width in a Side view.
        if (source_axis=="x" and axis=="width" and view.get("projection") in {"Side view","Section"}
                and row.get("horizontal_axis")=="width"):
            mapping={**mapping,"x":"width"}
        if mapping.get(source_axis)!=axis:continue
        extent=view["width" if source_axis=="x" else "height"]
        lo,hi=sorted(float(v)*extent/1000 for v in bounds)
        ends=box[0::2] if source_axis=="x" else box[1::2]
        line_span=hi-lo;region_span=ends[1]-ends[0]
        tolerance=max(4,.15*max(line_span,region_span))
        if line_span<=0 or region_span<=0 or max(abs(lo-ends[0]),abs(hi-ends[1]))>tolerance:continue
        return {"method":"normalized_dimension_line_on_owned_region","view_id":vid,
                "physical_axis":axis,"drawing_axis":source_axis,"line_endpoints_px":[lo,hi],
                "region_endpoints_px":list(ends),"contour_ids":ids,
                "reason":"Retained dimension endpoints match the owned physical span; no axis word is required."}
    return None
```

#### bind_node_projections

```python
def bind_node_projections(rows, node, views, printed, *, object_id, block_id, claimed):
    from tools.estimation_block_geometry import span, bind_dimension

    if not isinstance(rows, list):
        raise ValueError("Invalid node projection bindings")
    accepted, rejected = {}, []
    order={"Front elevation":0,"Rear view":0,"Top view":1,"Side view":2,"Section":2}
    for row in sorted(rows,key=lambda r:order.get(views.get(r.get("view_id"),{}).get("projection"),3)):
        try:
            vid, view, ids, box = projection_source(row, views, object_id=object_id)
        except ValueError as exc:
            rejected.append({"reason": "invalid_node_projection", "detail": str(exc)})
            continue
        if view.get("projection") not in ORTHOGRAPHIC:
            rejected.append({"reason": "node_projection_is_not_orthographic", "view_id": vid})
            continue
        horizontal = row.get("horizontal_axis")
        if horizontal not in {"width", "depth"}:
            raise ValueError("Invalid physical horizontal axis")
        identity = projection_identity(vid, box)
        if identity in claimed and claimed[identity] != (object_id, block_id):
            rejected.append({"reason": "node_projection_has_multiple_owners", "view_id": vid})
            continue
        claimed[identity] = object_id,block_id
        mapping = physical_axis_mapping(row, node, view, box, ids, printed,
                                        accepted=accepted)
        if not mapping:
            rejected.append({"reason":"physical_axis_correspondence_unresolved","view_id":vid})
            continue
        calibration = corroborated_scale(view,printed)
        for axis, physical in mapping.items():
            if physical not in node["missing_axes"]:
                continue
            ends = box[0::2] if axis=="x" else box[1::2]
            try:
                boundary = span(view,axis,ends,"owned node edge","opposite owned node edge",ids)
                measurement = bind_dimension(boundary,printed)
            except ValueError as exc:
                rejected.append({"reason":"node_projection_boundary_unresolved", "axis":physical,"detail":str(exc)}); continue
            value = measurement.get("value_mm")
            if not value and calibration:
                scale, anchor = calibration
                value = round((ends[1]-ends[0])*scale/5)*5
                measurement = {**boundary,"value_mm":value,"method":"scaled_projection","sources":[anchor]}
            if not value or value<=0:
                rejected.append({"reason":"node_projection_scale_unresolved","axis":physical,"view_id":vid}); continue
            if physical in accepted and abs(accepted[physical]["mm"]-value)>max(5,.03*value):
                rejected.append({"reason":"conflicting_node_projections","axis":physical}); continue
            refs = [source.get("source_id") for source in measurement.get("sources",()) if source.get("source_id")]
            accepted[physical] = {"mm":value,"basis":"construction_assumption","refs":refs,
                "policy":"critical_geometry_v1","owner":{"object_id":object_id,"block_id":block_id,"axis":physical},
                "reason":"Measured source extent of the selected same-node orthographic counterpart; cross-view assignment is preliminary.",
                "projection_measurement":deepcopy(measurement),"projection_binding":{"view_id":vid,"contour_ids":ids,
                    "bbox_px":list(box),"horizontal_axis":horizontal}}
    return accepted,rejected
```

### use_cases/cycle_facts/registry.py

SHA256`1263155e75dead06cc7949719125a9df221e3b87d9ffca01e4f80746e9668bf1`.

#### validate_scope

```python
def validate_scope(snapshot, *, company_id, run_id, source_sha256):
    if snapshot.get('contract_version') != VERSION:
        raise ValueError('Unsupported cycle facts contract')
    if any(snapshot.get(k) != value for k, value in dict(company_id=str(company_id), run_id=run_id,
                                                      source_sha256=source_sha256).items()):
        raise ValueError('Cycle facts belong to another company, run or original')
    ids = [r['id'] for r in snapshot.get('measurements', ())]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate cycle measurement identity')
    return snapshot
```

#### dimension_strength

```python
def dimension_strength(value):
    """Evidence quality, not presence of an arbitrary proof dictionary."""
    basis = value.get('basis', value.get('method'))
    refs = value.get('refs') or [s.get('source_id') for s in value.get('sources', ()) if s.get('source_id')]
    if not value.get('mm', value.get('value_mm')):
        return 0
    if basis in {'source_note_dimension', 'printed_dimension', 'ocr_material_note', 'source'} and refs:
        return 3
    if basis in {'scaled_projection', 'construction_assumption'}:
        proof=value.get('dimension_proof',{})
        literal=value if value.get('source_quote') else proof
        if refs and literal.get('source_quote') and (literal.get('axis_binding') or literal.get('normalized_dimension_anchor') or literal.get('literal_source')):
            return 2  # Value is sourced; physical ownership may still be contextual.
        return 1 if any(v.get('projection_binding') or v.get('projection_measurement') for v in (value,proof)) else 0
    return 2 if refs else 0
```

#### select_dimension

```python
def select_dimension(before, after):
    """Keep proved values; refine an estimate only with stronger evidence.

    Equal-strength disagreement is a conflict for the existing corrective pass,
    never a silent last-writer replacement. Source observations stay untouched.
    """
    if not before or not before.get('mm'):
        return after, None
    if not after or not after.get('mm'):
        return before, None
    if abs(before['mm'] - after['mm']) <= 0.001:
        return (after if dimension_strength(after) > dimension_strength(before) else before), None
    if dimension_strength(after) > dimension_strength(before):
        return after, {'reason':'estimate_refined_by_stronger_evidence', 'before':before, 'after':after}
    return before, {'reason':'dimension_evidence_conflict', 'before':before, 'after':after}
```

#### can_refine_dimension

```python
def can_refine_dimension(before, after):
    if before.get('mm') == after.get('mm'):
        return True
    return (before.get('basis') in {'scaled_projection', 'construction_assumption'}
            and after.get('basis') in {'source_note_dimension', 'printed_dimension', 'ocr_material_note'}
            and bool(after.get('refs')) and bool(after.get('mm')))
```

### tools/estimation_casework_geometry.py

SHA256`b9a35c113cefbd8c43d01217b51e01e478d3f48a0d20e31001cc485a81dd699f`.

#### critical_geometry_review_reasons

```python
def critical_geometry_review_reasons(measurements):
    """Broad attention cues for casework, not acceptance ranges or clamps."""
    reasons = {}
    for axis, low, high in (("depth",120,1400),("height",250,3800),("width",200,6000)):
        value = measurements.get(axis, {}).get("value_mm")
        if value and (value < low or value > high):
            reasons[axis] = "Unusual casework proportion: verify object/node meaning, physical axis and source ownership; explicit exceptions are allowed."
    return reasons
```

#### critical_geometry_requests

```python
def critical_geometry_requests(analyze, geometry):
    """Code selects the nodes/axes whose absence propagates into the cut list."""
    from use_cases.estimation_node_contract import CASEWORK_BASES, critical_axes

    result = []
    for oid, obj in analyze["objects"].items():
        readings = {b["block_id"]: b for b in geometry["objects"][oid]["blocks"]}
        for block in obj["planner"]["blocks"]:
            if not critical_axes(block):
                continue
            measurements = readings[block["id"]]["measurements"]
            review = critical_geometry_review_reasons(measurements)
            missing = [axis for axis in critical_axes(block)
                       if not measurements.get(axis, {}).get("value_mm") or (
                           measurements[axis].get("policy") == CRITICAL_GEOMETRY_POLICY
                           and measurements[axis].get("method") == "construction_assumption"
                           and measurements[axis].get("dimension_proof", {}).get("basis") in {None,"construction_assumption","scaled_projection"})
                       or axis in review]
            if missing:
                from use_cases.estimation_node_contract import node_reference
                result.append({"object_id": oid, "block_id": block["id"], "node_ref":node_reference(oid,block["id"]), "missing_axes": missing,
                               "appearances": block["appearances"], "basis": block["basis"],
                               "object_casework_count": sum(b["basis"] in CASEWORK_BASES | {"shared_drawer_frame"}
                                                            for b in obj["planner"]["blocks"]),
                               "measurements": deepcopy(measurements), "review_reasons": review,
                               "object_context": {key:value for key,value in analyze.get("understanding", {}).get(oid, {}).items()
                                                  if key in {"name","description"}}})
    return result
```

#### finalize_critical_geometry

```python
def finalize_critical_geometry(analyze, geometry, *, resolved=()):
    """Finalize one node envelope before final Parts, continuing with honest estimates.

    Source/orthographic geometry is authoritative. Corrective readings are accepted
    by the existing source-note binder. Remaining holes use the owning worktop
    proxy, a compatible same-node context or these versioned preliminary norms.
    No estimate is written into the normalized source inventory.
    """
    from use_cases.estimation_node_contract import CASEWORK_BASES, critical_axes

    known_nodes = {(oid, b["id"]) for oid, obj in analyze["objects"].items() for b in obj["planner"]["blocks"]}
    resolved_by_node = {(r["object_id"], r["block_id"]): r["dimensions"] for r in resolved}
    if not resolved_by_node.keys() <= known_nodes:
        raise ValueError("Critical geometry belongs to a foreign node")
    changed = []
    for oid, obj in analyze["objects"].items():
        readings = {b["block_id"]: b for b in geometry["objects"][oid]["blocks"]}
        for block in obj["planner"]["blocks"]:
            if not critical_axes(block):
                continue
            bid = block["id"]
            sizes = readings[bid]["measurements"]
            for axis in critical_axes(block):
                prior = sizes.get(axis, {"value_mm": None, "method": "unresolved"})
                accepted = resolved_by_node.get((oid, bid), {}).get(axis)
                if prior.get("value_mm"):
                    if not (accepted and prior.get("policy") == CRITICAL_GEOMETRY_POLICY
                            and prior.get("method") == "construction_assumption"):
                        continue
                    from use_cases.cycle_facts.registry import select_dimension
                    from use_cases.estimation_cb_geometry_parts import geometry_dimension
                    selected, conflict = select_dimension(geometry_dimension(prior), accepted)
                    if selected is not accepted:
                        continue
                    if (any(source.get("scale_assumption") for source in prior.get("sources", ()))
                            and abs(accepted["mm"] - prior["value_mm"]) > max(20, .15 * prior["value_mm"])):
                        continue  # A source caption does not overrule a conflicting owned footprint.
                if accepted and accepted.get("mm"):
                    sizes[axis] = {**deepcopy(accepted.get("projection_measurement", {})),
                                   "value_mm": accepted["mm"], "method": accepted["basis"],
                                   "sources": [{"source_id": ref} for ref in accepted.get("refs", ())],
                                   "dimension_proof": deepcopy(accepted),
                                   **{key: accepted[key] for key in ("reason", "policy", "owner") if key in accepted}}
                else:
                    source = sizes.get("depth_proxy", {}) if axis == "depth" else {}
                    proxy = source.get("value_mm")
                    if proxy and proxy > 40:
                        value = min(600, proxy - 20)
                        reason = "Owning worktop footprint less 20 mm clearance, capped at 600 mm."
                        refs = deepcopy(source.get("sources", []))
                    else:
                        bays = max(1, len(block.get("positions", ())))
                        value = (_PRELIMINARY_CASEWORK_MM["width_per_bay"] * bays if axis == "width" else
                                 _PRELIMINARY_CASEWORK_MM["tall_height" if block["basis"] in {"tall_stack_candidate", "mirror_upright"}
                                                          else "height"] if axis == "height" else
                                 _PRELIMINARY_CASEWORK_MM["depth"])
                        reason = (f"Preliminary cabinet {axis} norm" +
                                  (f", {bays} visible bays at 600 mm" if axis == "width" else "") +
                                  ". No uniquely bound source dimension after linked-view review.")
                        refs = []
                    sizes[axis] = {"value_mm": value, "method": "construction_assumption", "sources": refs,
                                   "reason": reason, "policy": CRITICAL_GEOMETRY_POLICY,
                                   "owner": {"object_id": oid, "block_id": bid, "axis": axis},
                                   "unresolved_source": deepcopy(prior)}
                if (oid, bid) not in changed:
                    changed.append((oid, bid))
    return changed
```

## Границы этого snapshot

Он показывает геометрический source/ID/value/axis/merge validator, а не весь OCR/Discovery/Front/material engine. Их production contracts не превращаются в новые требования к архитектурному документу. Остаточные Furniture nested-feature и internal-shelf propagation дефекты сохранены вrelease record, не скрыты этим snapshot. Новый vision/proposal ещё не является принятымworking checkpoint.
