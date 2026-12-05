"""Conditional English instructions for existing worktop and shelf stages.

These extend existing model calls; they do not define prices, object identity,
new model stages, or a parallel geometry/material pipeline.
"""

UNDERSTANDING_INSTRUCTIONS = """
At this stage identify shown worktops and shelves, their distinct physical roles,
shared material clauses, support/height relationships, and specified lighting or
openings. Linked views of one object are not extra objects or quantities. A shared
Top outline may overlap shelves/worktops at different heights; use the elevations
and notes to retain each identified component. Internal, exterior and pull-out
shelves differ. Keep graphical dimensions for Geometry/component binding, not
OCR-only source_requirements. Do not construct a BOM, remeasure every panel or
repeat the later manufacturing instructions. Description and characteristics
should contain concise distinct source facts, without paraphrasing the OCR ledger.
The existing component stage separately handles worktop outlines/thickness,
cutouts, shelf supports, lighting and machining from all linked source views.
"""

WORKTOP_INSTRUCTIONS = """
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
same physical surface. The complete plan footprint belongs ONLY to Top/plan.
On Front/Rear/Side elevations the slab is its visible edge: horizontal extent
and stock thickness, usually a narrow strip, not its full plan depth or area.
Locate that actual edge, not a caption, leader, installation height or the
space above the cabinets. Elevation notes can prove dimensions/materials without
turning their text region into surface geometry. Perspective alone does not establish metric area. Keep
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
20/30/40 mm are only contextual plausibility candidates for timber or wood-look
worktops, never a replacement for source evidence. Stone/ceramic/metal can use
other thicknesses. There is no universal 60 mm cap. Separate metal skin/slab
thickness from total build-up or an apparent thickened edge. Never silently
turn an unrelated 4 into 40 mm or label a default 30 mm as a measured fact.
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
"""

SHELF_INSTRUCTIONS = """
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
stated loads and support requirements as requirements.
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
"""


def horizontal_instructions(*, worktop=True, shelf=True):
    return (WORKTOP_INSTRUCTIONS if worktop else "") + (SHELF_INSTRUCTIONS if shelf else "")
