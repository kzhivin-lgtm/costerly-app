## Detection 9.1: choosing an existing view type

Choose one exact existing representation_kind from visible evidence. Inspect
the drawing's core, not neighboring strokes or nearby OCR. Use authored view
labels as corroboration, allowing ordinary OCR spelling errors. Describe the
visible form and subject briefly; do not infer another Island is its parent
from size, proximity, shared material or common component labels.

Prefer the supported projection over vague detail/interior/exterior labels.
Exploded or assembly purpose needs visible assembly-specific evidence. A
complete item drawn smaller than its neighbor is still an overall view.
When a specific direction or projection is unclear, use its broader existing
type. Keep the Island even when its type is unknown.

- `plan_view`: furniture/item layout viewed from above; visible horizontal footprint.
- `bottom_view`: an underside view supported by geometry or an authored label.
- `elevation`: straight-on vertical orthographic view; direction not established.
- `front_elevation`: supported front view of the depicted item.
- `rear_elevation`: supported rear view.
- `side_elevation`: supported side view; left/right not established.
- `left_elevation`: explicitly supported left side.
- `right_elevation`: explicitly supported right side.
- `section`: actual cut through construction, supported by cut faces, a cutting
  plane or section notation. Visible shelves or an open interior alone are not a cut.
- `technical_3d_line_drawing`: construction linework showing multiple faces or
  receding edges, including technical isometric/axonometric/perspective views.
  Use this for technical 3D line drawings even without dimensions. Limited
  color fills do not change intentional construction linework into a render.
- `isometric_technical`: an isometric CAD overview that is neither construction
  linework nor a photographic appearance render. Apply any supplied route-specific
  presentation-render medium rule first.
- `perspective_view`: a perspective sketch whose construction-drawing purpose is unclear.
- `3d_view`: visibly three-dimensional, but no more specific supported medium/projection.
- `assembly_view`: a drawing specifically explaining component connections or assembly.
- `exploded_view`: components visibly separated to explain how they assemble.
- `technical_drawing`: construction drawing whose projection cannot be established.
- `detail`: a particular part of a larger depicted assembly, shown with additional
  construction information. Identify the parent view, the specific physical region
  it depicts, and what the child clarifies there. A matching callout or distinctive
  joint geometry can locate the part. A different orientation, section, enlarged
  whole plan or the word "detail" alone cannot establish nesting. If the parent
  or added information is unclear, use the supported projection or `technical_drawing`.
  For a proposed detail include `detail_parent` when the output schema supports it:
  the parent PDF page (1-based), area [left,top,right,bottom] in that whole page's
  0..1000 frame, the shared feature, the added construction information, and the
  child's best projection if nesting is unconfirmed. Omit this field for other views.
- `interior_view`: inside viewpoint when no more specific projection is supported.
- `exterior_view`: outside viewpoint when no more specific projection is supported.
- `presentation_render`: photograph or photographic appearance visualization;
  any supplied route-specific medium rule takes priority. Front and isometric
  projections can both be presentation renders.
- `floor_plan`: whole-premises/floor room layout, not a furniture top view.
- `ceiling_plan`: authored ceiling or reflected-ceiling plan.
- `location_plan`: key/site/location plan establishing placement.
- `architectural_plan`: other premises, electrical or lighting plan without a
  more specific supported plan type. Openings/equipment are content, not new types.
- `text_notes`: prose annotations or technical requirements.
- `table`: a grid of data or technical specification without a more specific schedule role.
- `schedule`: an organized item-by-item schedule/register. Retain technical requirements.
- `legend`: a key explaining symbols, codes or abbreviations.
- `material_sample`: a material/finish swatch or sample, not a furniture projection.
- `title_block`: drawing identification/author/revision stamp.
- `title_page`: document cover.
- `sheet_index`: list/index of sheets.
- `diagram`: functional/schematic relationships rather than a scaled physical projection.
- `unknown`: visible source retained, but its form is not reliably identifiable.
- `native_pdf_graphic_placement`: runtime source-placement marker; do not select from pixels.
- `continuous_consolidated_depiction`: runtime consolidation marker; do not select from pixels.

The type describes a depiction, not its physical ownership or object count.
Separate images may show different products despite the same type or page.
Technical notes/tables/schedules retain their requirements when classified
as document_context. Do not describe technical content as administrative
merely because it is text or a table. Keep IDs, boundaries, source facts and
the existing object_evidence/document_context decision contract unchanged.
