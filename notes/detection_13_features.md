# Detection feature catalog · 15.3

Local Membership delivery candidate. The installed staging release remains 03e02b6. Candidate revisions cover shared implementation and test dependencies. They do not establish live acceptance.

The [block map](detection_13_blocks.json) owns block numbers, revisions, dependencies and fingerprints. Membership input preparation includes 6.1 through 6.5 and 6.7. Keep all repeated context with its original sheet. See the [release history](RELEASE_HISTORY.md) for the decision on 6.6.

**Execution order**

Preparation → primary OCR and reconciliation → Discovery → Island Verification → Python IDs → Island Classification → final inventory → OCR rereading → Island Inventory → Island Images → Island OCR & Dimensions → Page Context → Document Context → Input Volume & Request Planning. Block 7 uses 6.3. Prepare the full Q/X queue, comparison features and block 8 contract before 6.7 measures the request. Python uses the four criteria to settle proven comparisons. One Membership request handles open comparisons, ordered decisions on every SOLO and SOURCE, including notes. Select evidence after routing. Python checks the original inventory and every item-specific use before Registry.

Block numbers identify responsibility. For example, 3.9 runs after 4.6. The code first assigns IDs in 3.8, then 3.9 refines the types and 3.8 finishes the handoff.

## How to maintain this catalog

- Keep this file as the single current feature list. Use the Detection version for the document and the exact manifest revision for every heading. Preserve the revision of unchanged blocks.
- When changing a feature, edit its bullet in the same change as the behavior. Give each new behavior its own bullet. Remove a retired behavior from this list and record its retirement in release history. Do not list experiments or proposed behavior as active.
- When a revision changes for implementation reasons only, update its heading and leave the behavioral wording intact. Never bump a product revision just to edit prose.
- Before publishing, compare the headings and revisions with the manifest and read the bullets against the code, prompts and schemas. This editorial review complements Detection Gate. The gate verifies its technical manifest and does not certify prose.
- Git retains earlier editions and their line-level changes. The first edition documents the already published build. Publish the Russian owner snapshot from the same revision. See the [backlog](TODO.md) for unresolved issues.

## 1. Preparation

### 1.1 Intake · 1.35-rc.91758e82e475

- Assign a server run ID. Record the uploaded file name, content hash, page count and Detection version.
- Start preparation, report progress and record stage timings, provider attempts, usage, costs and errors. Claude request archives have their own delivery status.
- Save the full Registry audit in private content-addressed storage for both validated and rejected responses. Bind it to the company and server run ID. Require a durable ledger receipt before publishing File Review. Reuse the same receipt ID for retries and check for a lost acknowledgement.
- Keep File Review projections in the receipt. Verify the private archive identity, size, digest and RFQ scope on full reads. Continue reading older inline audits.

[rfq_processing.py](../use_cases/rfq_processing.py)

### 1.2 Original · 1.0

- Save the original bytes in private storage in parallel with processing.
- Retry a failed write once at the same content path. Record success or failure separately from OCR.

[rfq_processing.py](../use_cases/rfq_processing.py)

### 1.3 Render · 1.8

- Render multi-page PDFs with up to two independent PyMuPDF processes. Render a single page inline. Record elapsed and thread CPU time for rasterization and PNG encoding per page.
- Sample CPU limits, throttling and host runnable counts at page boundaries where available. Report simultaneous Render and RapidOCR wall time once across parallel workers.
- Read frame dimensions from the original PyMuPDF raster. For an encoded-only renderer, read dimensions from the image header.
- Render PDF pages at 200 DPI. Preserve page numbers, displayed rotation, raster sizes and rendering timings.
- Stream ready pages into OCR. For an uploaded image, apply EXIF orientation and use its own dimensions.

[ocr_rendering.py](../agents/ocr_rendering.py)

### 1.4 PDF text · 1.5

- Use all text positions in the PDF paint order to stop a search for dimension ticks at intervening text.
- Locate printed numbers from individual PDF glyphs and their writing direction. Retain the original spans and preserve the raster path when glyphs are unavailable.
- Extract native PDF text spans, their positions and writing direction independently of OCR.
- Keep native text from each delivered sheet independently of the final worker acknowledgement.
- Record the text layer status per sheet. A scan can continue with no native text.

[pdf_page_inspection.py](../agents/pdf_page_inspection.py) · [detection_pdf_marks.py](../agents/detection_pdf_marks.py)

### 1.5 PDF graphics · 1.7

- Forward compact path geometry for 7.1 separately from private OCR marks. Reuse the drawing callback. Retain compound paths and eligible single lines.
- Send each complete PDF page with its text, images, lines, profile and private OCR marks over the local pipe. Assemble by physical page number in memory.
- Allow 45 seconds without a new complete page and 90 seconds total across both attempts. Retry unfinished pages once within that budget, processing the interrupted sheet last. Expose missing pages and both worker outcomes.
- Collect filled paths and their drawing order in the existing vector pass. Fall back to the full paint log if the order is unavailable or ambiguous.
- Read short strokes, ticks and line endpoints into a temporary page index for OCR. Keep these extra primitives out of the Discovery input.
- Inspect placed images, page structure, vector paths and graphic groups. Retain page coordinates for image placements.
- Extract horizontal and vertical line segments for geometric checks. The working line list contains a subset of all PDF primitives.
- Above 8,000,000 bytes of decompressed page commands, count paths incrementally and still attempt detailed extraction. Record any fallback to an approximate count.

[detection_vectors.py](../agents/detection_vectors.py)

## 2. OCR and evidence

### 2.1 Dispatch · 1.11

- Dispatch each available page to Mistral, Google Vision and RapidOCR with overlapping execution. Native PDF inspection can run alongside them.
- Track each provider and sheet independently. Retain usable results when another provider fails.

[ocr_rendering.py](../agents/ocr_rendering.py)

### 2.2 Mistral · 1.6

- Request page text, headers, footers, HTML tables, graphic regions and block confidence. Ask for literal text and local pixel boxes inside extracted images, including an option for an unknown box.
- Keep the annotation schema on delivery retries. Record missing, empty, malformed and populated annotations separately. Validate the positions of individual labels.
- Screen generated counting sequences from working text. Preserve the raw text for review. Mistral assigns no island types.

[ocr_contract.py](../agents/ocr_contract.py)

### 2.3 Vision · 1.2

- Read words, numbers, polygon vertices and confidence. Keep source word references on composed lines.
- When the encoded request exceeds 10,000,000 bytes, split the raster into overlapping tiles, translate positions back to the sheet and reconcile duplicates at seams. Log partial failures.

[google_vision_ocr.py](../agents/google_vision_ocr.py)

### 2.4 RapidOCR · 1.6

- On server startup, preload both local engines in their existing worker threads using synthetic digits when enabled and installed. Serve requests without waiting for startup to finish. A failed warmup leaves normal loading available.
- Record queue, input preparation, engine reuse, startup warmup and per-page inference separately.
- Record per-attempt CPU counters, collection wait and signed last completion relative to collection start. Negative means already finished. Missing or timed-out results leave the last completion unknown.
- Run RapidOCR locally. Preserve raw readings, confidence and polygons. Only located measurement candidates enter its working numeric channel.
- Use two workers. Allow a second attempt on an exception, with 45 seconds of active time per page and up to 90 seconds of additional collection time. Track missing pages separately.

[detection_coordinate_ocr.py](../agents/detection_coordinate_ocr.py) · [serve.py](../tools/serve.py)

### 2.5 Line assembly · 1.5

- Preserve a standalone punctuation mark and a separate alphabetic word in one source paragraph as distinct tokens even when their boxes overlap.
- Keep adjacent dimensions separate when PDF runs and marked intervals support a unique partition of the same digits. Preserve the original observation and leave ambiguous strings intact.
- Join words and numeric fragments by position, spacing and direction. Retain membership of the assembled string so the same printed occurrence cannot vote twice.
- Compare case and spacing variants, digit grouping, decimals, mixed fractions, unit aliases and spacing around hyphens in codes. Preserve meaningful signs, radius, diameter, approximation and tolerances.

[detection_page_fusion.py](../agents/detection_page_fusion.py)

### 2.6 Page pixels · 1.4

- Use page pixels with an upper-left origin. Transform PDF, image, provider, tile, crop and model coordinates to and from their own frames. Track raw geometry.
- Allow 3% of the local extent per axis, bounded to 1–6 px, for specific rounding and edge repairs. Keep strict checks on valid area, page bounds and measured coverage.
- Recover positions from matching observations when unambiguous. Locate table cells from a compatible PDF grid or corroborating text positions where available.

[detection_coordinates.py](../agents/detection_coordinates.py)

### 2.7 Working bounds · 1.1

- When padding picks up a neighboring number, trim the affected side only if the measured glyph outlines allow it. Preserve all of the target ink. Keep the padded box when uncertain.
- Fit confirmed numeric marks to visible strokes. If they touch the search edge, try a larger search window once.
- Pad the measured or fallback box once by 10% of glyph height, at least 1 px. Flag clipping at a real page edge.

[detection_working_box.py](../agents/detection_working_box.py) · [detection_dimensions.py](../agents/detection_dimensions.py)

### 2.8 Reconciliation · 1.9

- Use the same token boundary in clustering and conflict selection. Preserve signs, digits, codes, competing material words and observations from different sources.
- Keep overlapping occurrences distinct when successive measured intervals identify them separately.
- Confirm a rotated PDF number locally only when visible glyphs match a unique interval at a scale also supported by independent readings.
- Reconcile complete technical codes at the same position across sources, requiring a visible dash. Keep unrelated neighboring digits.
- Reuse identical local reads on the same page, crop and rotation.
- Match observations at the same printed position. Separate a word from its containing line and distinguish identical values printed in different places.
- Choose a supported working value, suppress rejected readings downstream and retain their provenance. Record disagreements separately.
- For ambiguous orientations, inspect the affected crop locally using direction cues, including difficult 06/60 and 09/90 pairs.

[detection_selection.py](../agents/detection_selection.py) · [detection_dimensions.py](../agents/detection_dimensions.py)

### 2.9 Coverage and transfer · 1.13

- Queue one independent primary diagnostics event with frame and worker times, source readiness, RapidOCR queue and timeout reasons per sheet. Preserve one final document archive.
- Record the geometry decisions and local read reuse per sheet. Release the temporary page index after rereading.
- Record the five source states on each page, comparison status, unresolved readings and storage outcome. A source can be absent or inapplicable. OCR completion requires successful storage.
- Archive the full OCR package as gzip in private storage. Store the reference and checksum, support verified reads and older inline records.
- Reuse primary facts for explicit units, Discovery and pairing. Rebuild after recovered coordinates or late selection. Preserve reserved IDs, append new paired rows and reconcile all reread decisions.
- Deliver merged evidence to Discovery. Preserve identity sources, including header and footer data, for the separate Document Identity stage.

[detection_coverage.py](../agents/detection_coverage.py) · [ocr_archive.py](../use_cases/ocr_archive.py)

## 3. Discovery and Island Classification

### 3.1 Discovery entry · 1.25-rc.ccd3c9bcddd9

- Use a single Haiku route for Discovery, Island Verification and Island Classification. Preserve the verified inventory for reuse within the run.
- Keep document grouping, order quantities and construction analysis outside Discovery.

[detection_agent.py](../agents/detection_agent.py)

### 3.2 Page inputs · 1.6

- Send a full image of each supplied sheet, its number and size, merged readings with positions (`ev`), graphic and text candidates (`cr`) and quality cues. IDs are local to that page.
- Merge unique PDF and Mistral region pairs when the overlap covers at least 95% of the larger box. A contained image with a thin border can qualify after checking its printed content. Retain both sources.
- Use candidate regions as search hints. Python uses PDF line segments for geometric checks and keeps the full segment array out of the model request.

[island_inventory.py](../agents/island_inventory.py)

### 3.3 Request planning · 1.20

- Plan batches by page workload, estimated context and reply size, image count and encoded bytes. A page remains whole. The planning targets of 20 regions and 800 readings split batches without deleting evidence.
- Process up to two independent batches concurrently. Keep valid pages and retry a missing, ambiguous or invalid page individually. Incomplete delivery after retry is an error.
- On a valid sheet with uncovered outlines, try a local repair before a standalone layout retry. A complete repair skips that request. Preserve the initial reply, source evidence and decision in `layout_checks`. Do not change delivery retries.

[island_recovery.py](../agents/island_recovery.py) · [island_discovery.py](../agents/island_discovery.py)

### 3.4 Discovery prompt · 1.9

- Find each distinct depiction or self-contained information block, even without labels or a graphic candidate. Include small projections and the entire sheet identification panel.
- Return two boundaries and a provisional type. Give a reason for each candidate excluded as empty or lacking independent content.
- Keep unrelated views separate and continuous drawings together. Shared headings can stand alone. The model does not assign ownership links, permanent IDs or descriptions.

[detection_discovery.md](../agents/prompts/detection_discovery.md)

### 3.5 Island geometry · 1.14

- Index endpoints once per sheet for label checks. Recover a clipped projection only with a unique measured region, parallel edges, connecting lines and labels outside the fragment. Preserve adjacent cores and layout gaps.
- `core_bbox` encloses the complete depiction or information block. `bbox` additionally includes its titles, notes, symbols, dimensions, leaders and extension lines.
- Refine boundaries against pixels and PDF lines. Grow across supported gaps of up to 40 px at 200 DPI, with separate caption and dimension checks. Protect nearby views.
- For a missing view, build the core from overlapping PDF paths or a unique set of aligned parallel strokes covering the gap. Require a separate dimension chain whose intervals, numbers, total and drawn scale agree. A suspect or ambiguous reading cannot confirm a span.
- Enclose the supporting dimensions and graphic region without extending into a neighboring core. Preserve independent framed instructions as `text_notes`.
- Permit overlapping cores and outer boxes. Preserve the page frame and enclose the core in the final outer box.

[island_envelopes.py](../agents/island_envelopes.py)

### 3.6 Type and role · 1.14

- Map one of 23 types to a role in Python. `detail` and `reference` are optional modifiers. They keep the underlying type and make a product view supporting evidence.
- Derive the final role after the whole-view check. Preserve an explicit detail or reference even when its underlying Type is a projection.
- Product View can represent a product. Supporting Evidence supplements a view. Document Context can apply to more than one view. Unknown islands remain in the inventory.
- **Product View** · `front_elevation`, `rear_elevation`, `side_elevation`, `top_view`, `bottom_view`, `technical_3d`, `assembly_view`, `exploded_view`
- **Supporting Evidence** · `section`, `diagram`, `render`, `photograph`, `material_sample`, `text_notes`, `specification_table`, `unknown`
- **Document Context** · `architectural_plan`, `floor_plan`, `heading`, `legend`, `title_block`, `cover`, `sheet_index`

[island_inventory.py](../agents/island_inventory.py)

### 3.7 Discovery contract · 1.11-rc.7d42a49f71c1

- Bind one response to each requested `pN`. Store the page number and the `islands` and `excluded` lists. Each island requires `t`, `core_bbox` and `bbox`. Only `mods` is optional on the island.
- An exclusion has `region_id` and `why`. Discovery returns sheets only. Normalize measurements in 7.2. Keep the prompt and schema under version control.

[island_discovery.json](../agents/schemas/island_discovery.json)

### 3.8 Island IDs and handoff · 1.11

- After verification Python orders the islands on each page and assigns permanent run IDs such as `sheet-3-view-2`. Only Python binds them to model replies.
- Include readings whose center lies in the outer box. Track partial intersections separately, retain shared evidence and index intersecting graphics and line segments.
- Keep page and group heading scope when supported. Pass the final Type, Role and modifiers to Membership with the issued ID. Remove an obsolete detail parent when clearing a modifier.

[island_inventory.py](../agents/island_inventory.py)

### 3.9 Island classification · 1.14

- After rereading, reclassify a text-dominant island inside a confirmed stamp only with corroborating fields and grid lines and no counterevidence for a projection. Preserve its ID and update the Role.

- Classify the verified crops in one request when they fit. Print a Python-assigned number on each crop. Send short local `margin_text` cues within the outer box when justified.
- Keep the provisional Type in Python. Classification compares visible faces and dimensions on the same sheet. Each crop has its own scale. A room plan requires spatial context. A marked item on an overall layout does not make it a local plan.
- Require evidence that the product itself is cut, including for horizontal sections. Otherwise continue through the projection axes. A narrow profile alone does not establish an end view.
- Read `[number, type]` pairs. Apply unique valid rows and preserve provisional types for missing, duplicate or invalid numbers. Protect a provisional `title_block` from a competing type when at least two distinct field labels lie fully inside its BBox. Keep an audit of retained IDs.
- On valid rows use [local evidence](../agents/island_classification_evidence.py) for measured projections, cut captions and corroborated side views. A direct local cut can override even two matching predictions.
- Compare flat projections, sections and plans with measured projections and local titles on the same sheet, including when both Type decisions agree. For a titled horizontal view require the largest measured width to match an aligned face. Preserve an unlabelled cut without positive evidence for another projection.
- Clear a lone `detail` only for a demonstrably complete projection. Use a plan title with an aligned overall width, a named face measured on two axes with a corroborated extent, or three projections with matching width, height and depth. Log the reason and retain the flag when uncertain.
- Keep the two-axis test for a flat projection labelled `render`. With one axis require a complete exterior dimension with both endpoints, four straight sides and a through divider. Reject perspective and isolated picture borders.
- When a horizontal projection is disputed, check for its measured width on an aligned face and its depth on the corresponding end. Reuse existing PDF strokes, OCR and crop pixels. Record each corrected ID and reason without another model call.
- Update the type and recompute the role without moving the boxes or changing IDs.

[detection_13_island_classification.md](detection_13_island_classification.md) · [detection_island_classification.md](../agents/prompts/detection_island_classification.md) · [island_classification.json](../agents/schemas/island_classification.json)

## 4. Island Verification

### 4.1 Validation · 1.19

- Skip the second OpenCV line search only when every drawing has separated long PDF strokes on both axes. Keep OpenCV for scans, mixed drawings, unknown types and overview gaps. Always inspect raster content.
- Record per-page timing for layout, attempted recovery, local repeat selection, inspection, preparation of review inputs and final validation. These intervals exclude model calls.
- Validate page identity, schema, candidate references and rectangles. Recheck coverage against the raster, OCR, graphic regions and page outlines. Separate fully covered, partial, outside and unlocated readings.
- Only a page from a multipage batch with uncovered outlines and no previous retry is eligible for layout recovery. Each gap needs a unique, unoccupied graphic region. Excluded, embedded, marginal, text-only and dimension-only candidates cannot qualify.
- If local recovery cannot cover the entire sheet safely, request one standalone Discovery. Accept supported improvements while preserving existing views and local labels.

[island_layout.py](../agents/island_layout.py) · [island_checks.py](../agents/island_checks.py) · [island_vector_edges.py](../agents/island_vector_edges.py)

### 4.2 Visual conflicts · 1.12

- Use one `clipped` zone for an incomplete measured projection with insufficient connecting strokes and its enclosed framed labels.
- Route six visual conflict reasons. `missing` is an unrepresented area, `merged` combines independent views, `split` fragments a single view, `duplicate` repeats a view, `clipped` loses an edge and `association` questions the placement of an annotation.
- Consolidate compatible same-page duplicates. Near duplicates require at least 95% IoU on both boxes and matching evidence. Exact matching product projections with the same evidence may differ in provisional type.
- Resolve supported edge adjustments locally and group related signals into verification zones. No separate type-only verification is triggered.

[island_checks.py](../agents/island_checks.py)

### 4.3 Conditional verification · 1.17

- Emit local validation times before Classification. Retain them in the comparison manifest even if the later Membership stage fails.
- Call Haiku only for remaining zones. Send the full page once per batch and sheet, with local crops and evidence. Reserve input headroom and run at most two batches concurrently.
- Record residual evidence after each accepted no_mistake, including uncovered zones, unassigned candidates and outlines still sharing a core across a gutter. This audit cannot change the verdict or trigger another request.
- Preserve accepted decisions. Request a second attempt only for missing or rejected answers.

[island_discovery.py](../agents/island_discovery.py)

### 4.4 Verification prompt · 1.12

- Review only the supplied area. Use the wider page context, visible gaps, geometry and annotation positions. Distinguish a standalone note from a drawing.
- Require a visual reason for leaving the area unchanged or proposing a correction. Product grouping and OCR value disputes stay outside this call.

[detection_island_verification.md](../agents/prompts/detection_island_verification.md)

### 4.5 Verification contract · 1.12

- Require one response per zone with `action` and `why`. `no_mistake` leaves the scope unchanged. `correction` returns the corrected local inventory in `patch`.
- Require an explanation for a removed or absorbed view. Return boxes in the displayed page frame and use the supplied local positions to identify existing islands.

[island_verification.json](../agents/schemas/island_verification.json)

### 4.6 Local correction · 1.21

- Extend a blocked BBox edge along a single continuous PDF rail with three distinct scale-consistent dimensions. Ignore a blocker only when printed on top of a numeral. Respect other cores and open layout gaps.
- Before a layout retry, the missing-view recovery step only adds islands. Discard the full proposal if any gap remains, a chain is reused across views, or a frame, duplicate or boundary check fails. Run ordinary Verification on the resulting sheet. Leave a recovered view as `unknown` for Classification and let Python assign IDs.
- Validate patches against their original scope and neighbors. Accept supported local additions, splits, combinations and boundary changes. Recompute evidence and coverage.
- Keep the previous valid geometry when a correction fails. Log rejections and pages still requiring review. An invalid final rectangle blocks delivery.
- After Classification, synchronize any cleared `detail` with the verified sheet without reopening geometry or issuing another ID.

[island_checks.py](../agents/island_checks.py)

## 5. OCR rereading

### 5.1 Reread reasons · 1.13

- Select disputes about dimensions, orientation, technical identifiers and material information. Use field names, specifications, parameters, leaders and nearby text in the same island as context.
- Consider suspicious counting sequences, regular repetitions, visible unreadable marks and Mistral labels that could not be located.

[ocr_reread.py](../agents/ocr_reread.py)

### 5.2 Reread exclusions · 1.3

- Suppress resolved or equivalent forms, derivative fragments, redundant windows and ordinary text differences. Keep significant numeric distinctions.
- Skip administrative readings inside `title_block` or `legend` when there is no drawing sharing that location.

[ocr_conflicts.py](../agents/ocr_conflicts.py)

### 5.3 Reread execution · 1.11

- If the sheet scale gives no match, check a local scale only for adjacent printed values. Require distinct painted end marks, ticks, extension lines, an intact rail, matching ratios and the same digits from another OCR source at that location. Keep the original text and page scale.
- Before sending a disputed crop, use the extra PDF strokes and marked intervals to test dimension sequences. Leave unsupported or ambiguous cases on the usual reread path.
- Check dimension-chain lines, endpoints and neighboring values locally. Reuse the original observations before requesting a crop.
- Read unresolved crops with Google and Mistral. For a crop needed only to locate Mistral text, use Google alone. Reuse identical crops per provider, with up to four crop pairs in flight.
- Project crop readings back to the page. Record provider times and storage receipts. There is no Claude OCR reread.

[ocr_comparison.py](../agents/ocr_comparison.py) · [ocr_dimension_chain.py](../agents/ocr_dimension_chain.py)

### 5.4 Reread results · 1.9

- Keep coincident source observations in the audit. Rejecting one reading by PDF intervals must preserve a confirmed reading with the same value and position.
- Compare local observations and record `confirmed`, `disputed` or `unlocated`. Keep the basis of each decision and the rejected variants for diagnostics.
- Pass supported measurements onward, exclude rejected alternatives and keep unresolved cases visible in the audit. A successful request alone does not confirm a value.

[ocr_reread.py](../agents/ocr_reread.py)

## 6. Membership Input Preparation

### 6.1 Island Inventory · 1.15-rc.0b732053df82

- Reuse the ID issued in 3.8 for every island. Keep it on image labels, OCR references, source and owner links, pair endpoints and replies. Retained Registry views keep their original IDs even when the sequence has gaps.
- Check every ID, page, Type, Role, modifier and both source boxes against the verified inventory after OCR rereading. Reject missing or duplicated islands and inconsistent handoffs before requesting Membership.
- Pass the complete inventory once to Membership for assembly and ownership. Keep `unknown`, `detail`, `reference` and heading scope. Include `detail_parent` only for a detail with an established, different island ID in the same inventory.
- Keep BBox and CoreBBox in source pixels in Python. Supply BBox in the overview frame when available and give its dimensions. Keep full island labels within the page edges.
- Keep Product View, Supporting Evidence and Document Context distinct. Only Product View can start a technical group. A non-reference render or photograph remains Supporting Evidence even when selected for attachment review.
- Give 6.2 and 6.3 the complete inventory. Keep technical grouping eligibility separate from image delivery and OCR coverage.

[membership_inventory.py](../agents/membership_inventory.py) · [detection_shared_sources.py](../agents/detection_shared_sources.py) · [handoff checks](../tests/test_membership_inventory.py)

### 6.2 Island Images · 1.14-rc.0edefc9e205f

- Crop the entire BBox for each issued ID, across all three roles. Keep overlapping content in each crop. Leave CoreBBox and page coordinates intact. Do not add margins, draw labels over pixels or enlarge small crops.
- Reuse the full oriented OCR page at the inventory dimensions. Keep references to its compressed bytes through reread cleanup. If unavailable, convert the BBox to the oriented review raster and round outward. Record which raster and pixel window were used.
- Decode each source page once per inventory and reuse the images during Membership recompilation. Use Fixed 1536 with Lanczos for the long edge of larger crops.
- Validate every crop against the original inventory. Send it once unless the island is FIXED with an overview and no open dependency. In joint Membership use the issued Role for every caption, including renders and photographs eligible for comparisons. Retain the original Type in the inventory. Keep the selection of island crops independent of page overview selection.

[membership_images.py](../agents/membership_images.py) · [image checks](../tests/test_membership_images.py)

### 6.3 Island OCR & Dimensions · 1.13-rc.0a830c05e2bc

- Reuse unambiguous spatial OCR links for supplemental comparisons without promoting supporting sources.
- After a stamp correction, refresh all groups on the affected sheets only. Keep source and annotation order and reuse printed item marks.

- Retain each selected 5.4 source ID, literal, page and location in Python. Retain uncertain readings. Suppress exact dimension aliases, structured administrative fields and private readings of summarized groups in the request only. Never truncate by length. Rejected OCR alternatives stay out.
- Include each reading in the scope of every same-page BBox containing its center and at least half its area. Shared scopes remain ambiguous. Keep other readings at page level and flag unlocated text as context only. No object assignment follows from containment.
- Separate candidate dimensions, labels and marks, material and technical information, and other text. Treat schedules and specification tables with manufacturing instructions as useful notes.
- Share a literal only for an exact match on page, scope, category, position and text. Keep each source ID and its position in Python. Send ordered arrays of values to Membership once for each page, scope and category. Preserve repeated values at distinct locations.
- Reference issued island IDs in pair observations. For documentary relationships, require the relevant local mark or wording and scope.
- Report ordered dimension chains as values with scope and axis only when their selected members can be located uniquely. Show the literal and pixel region for captions and unambiguous leader hints. Leave ambiguous hints out without dropping the underlying readings.

[membership_ocr.py](../agents/membership_ocr.py) · [drawing text](../agents/detection_view_text.py) · [handoff checks](../tests/test_membership_ocr.py)

### 6.4 Page Context · 1.12-rc.b5f56c67a3cb

- Include one full-page overview for each sheet with at least one Product View or an eligible non-reference render or photograph. Preserve individual crops for sheets without an overview.
- Render the oriented page at up to 1024 pixels on the long side. Overlay the original Python island IDs and their BBoxes once. Send each overview before the crops on that page. Allow open comparisons, projection calls and ownership checks. Keep the global inventory.
- Express inventory BBoxes in the actual overview frame when available. Retain source pixel coordinates and page dimensions for sheets without an overview. Preserve the original boxes in Python.

[Page rendering](../agents/anthropic_adapter.py) · [Eligibility](../agents/membership_inventory.py) · [Coordinate transforms](../agents/detection_coordinates.py) · [Checks](../tests/test_membership_images.py)

### 6.5 Document Context · 1.11-rc.ec0077f78c88

- Index every sheet in source order, including sheets with no island or Product View. Preserve island IDs, Type and Role counts and the presence of a 6.4 overview. Reference covers, indexes, plans, schedules and other context by existing IDs. A sheet without a Product View keeps all its islands in the context index with their original Roles.
- Decode native PDF PageLabels. Compare a sheet mark with complete OCR literals in the same sheet's title_block. Preserve unmatched labels internally and all matches when multiple stamp boxes overlap.
- Compare title_block and legend separately across pages. Count repeated and page-specific OCR literals. When vector references exist, compare horizontal and vertical stroke profiles within each BBox. Report the median of the best similarity per other sheet. No threshold removes a candidate, joins products or changes an island.
- Extract corroborated title fields, distinct printed item marks and sheet names without conflating codes. Retain conflicting or mixed evidence. Append one compact index to the primary Membership request before capacity checks. Share it with source assignment and annotation decisions in the same call.
- Retain selected PDF Info, XMP, layer and bookmark counts and provenance in the OCR evidence for future consumers. Keep raw publication metadata and credentials out of the model input. The registry audit carries structure and provenance without the PDF Info or XMP fields.
- Check embedded [C2PA](https://spec.c2pa.org/specifications/specifications/2.5/specs/ContentCredentials.html) credentials offline on original PDF, JPEG and PNG files and on intact JPEG streams in a PDF. Check each resource once and retain its page references. Mark pixel planes without their original container as unavailable. An asset's claim never labels its parent PDF.
- Record `generated_by_model` only for a trusted active manifest declaring `c2pa.created` with IPTC `trainedAlgorithmicMedia`. Keep explicit model-assisted edits or composites separate. Record declared software and signer evidence when present. An application name, image style, missing signature or failed validation leaves generation unknown. This records a signed assertion, with no attribution by visual style.
- Use the bundled [C2PA signer trust list](https://github.com/c2pa-org/conformance-public/tree/main/trust-list) under the block fingerprint. Update the snapshot through review and rerun trusted, untrusted and modified examples. Remote manifests and online revocation lookups are disabled.

[Document Context](../agents/membership_context.py) · [Provenance](../agents/document_provenance.py) · [Context tests](../tests/test_membership_context.py) · [Signed test assets](../tests/test_document_provenance.py)

### 6.7 Input Volume & Request Planning · 1.12-rc.4122efb8bedc

- Keep each Ownership source link as an object with required string fields `source`, `anchor`, `mark` and `witness`. Allow an empty list. Report malformed links independently and retain valid links and annotation assignments.
- Keep all selected island crops, reference plans, page overviews and evidence in the same primary Membership request. Discovery batches do not partition the comparison. Include ownership in that answer. Check crop, overview and worklist delivery before sending.
- Finalize the Membership prompt, image sequence, Document Context and response schema before deciding on a count. Check the direct Haiku 5.5 limits of 600 images and 128 MB including the SDK stream flag. Reject a known overflow before the external count or generation. Preserve all evidence.
- Report the local input estimate as 0.45 times UTF-8 envelope bytes excluding Base64, rounded up, plus one token per rounded 28 × 28 pixel patch. Reuse the crop and overview dimensions. A local estimate alone cannot reject a request.
- For routing use the full non-image byte count plus patches and the response reserve. Below 80% of the 1M context window, stay local. At or above 80% or with missing dimensions, count the prepared input through the provider. Reject a known token overflow including the output reserve. If the count is unavailable record it as unknown and leave final enforcement to the API.
- Reserve at least the view-based allowance. Take the larger of that and 2,048 plus 96 per issued pair and 48 per source or annotation, capped at the provider output limit.
- Do not resend the complete Membership request after a malformed or truncated answer. Preserve the failure for diagnosis.
- Record the local estimate, image count, request bytes, output allowance, count route, provider count when available and timing in the request audit. Keep the canonical request hash separate from the stream body size. Before counting, check the final prompt, schema, evidence digest, page order, image bytes and captions against the source catalog. Refuse a changed request before streaming. Record ordered IDs and image digests in the private receipt, including for empty or truncated responses.

[Membership wire format](../agents/detection_membership_wire.py) · [request construction](../agents/anthropic_adapter.py) · [capacity checks](../tests/test_membership_capacity.py)


## 7. Dimensional Fingerprint & Similarity

### 7.1 Dimension Selection · 1.4

- Keep independent, linked readings in Product Views and supporting sections. Resolve overlaps by unique core ownership, preserve the page location and protect neighboring evidence.
- Retain the 1.5 command packet with the page spans and oriented projection symbols for local Membership analysis.
- Exclude reference numbers only with local graphical support. Preserve their source locations.
- Use compatible line endings, extension geometry and adaptive OCR alignment. Keep raw identifiers, captions, levels and scale fragments outside numeric matches.

- For an overlapping supporting island, change only the numeric scope after two distinct positions support both axes, separated cores, all box corners and compatible anchored spans. Preserve original OCR links.

### 7.2 Dimension Normalization · 1.2

- Use one document default for every sheet. A printed suffix affects only the corresponding value. Keep empty views out of scale voting.
- Convert to exact decimal mm with approximate readings at full value. Retain a suspected joined decimal unless two adjacent positions have independent support.

### 7.3 Dimensional Fingerprint · 1.8-rc.72775ae2aa2a

- Include former 7.4 Dimension Weight & Rarity. Count each confirmed document position once, including dimensions outside technical views. Reuse the same table for cross-sheet ranking and calibrated comparisons.
- Issue stable dimension tokens from source IDs. Shorten each occurrence ID only inside its own fingerprint row and keep full citations across rows. Keep physical repeats separate and alternatives linked. Include empty eligible views.
- Reuse the same observations during Membership and Registry compilation. Reproject from page coordinates and attach available pixel cues.
- Share the retained page sources by reference within this request. Keep the command bytes out of the Fingerprint sent to the model.

### 7.5 Geometric Similarity · 1.2

- Compute the existing scores and features before Membership and reuse them on the same evidence. Keep weights, distance, similarity cutoffs and precision. A score and its source matches count once.

### 7.6 Projection Compatibility · 1.6-rc.0d04f349835c

- Test all three orientations. Require distinct reference glyphs and compatible dimensions to confirm a comparison.
- Compare eligible views first. A supplementary source can help compare drawings but cannot create or join an item. Keep equal competitors unresolved.
- Use independent directions for tentative comparisons. Without vectors rely on printed evidence and retain candidates only.

### 7.7 Visual Similarity · 1.5-rc.da59949fcb08

- Preserve the same-scale outline and horizontal span checks. Retain unique visual support for sparse dimensions. A pixel match alone cannot establish ownership.

### 7.8 Candidate Pairs · 1.1

- Includes former 7.9. Visit all unordered pairs within a sheet. Separate technical comparisons, render checks and supporting or document references.
- Across sheets use indexed, independent dimensions. Require joint occurrence for rare combinations. Prefer nearer sheets when purely numeric alternatives compete. On adjacent sheets accept a single supported overlap with compatible measured geometry or a unique corroborating view.
- Keep explicit item captions. Optionally match an unambiguous repeated item field on two sheets to localized elevation references. Preserve geometric nominations on unmarked sheets.

### 7.10 Candidate Pair Queue · 1.5-rc.a0a31fb5466a

- Merge reasons by unordered pair. Keep deterministic Q and X IDs, authored references and third-view IDs. An explicit projection can have zero geometric similarity. Pass the issued Q/X pairs with their comparison features to block 8. No ownership decisions.

[Dimension handoff](detection_14_dimensions.md) · [Selection](../agents/dimension_selection.py) · [Normalization](../agents/dimension_normalization.py) · [Fingerprint](../agents/dimension_fingerprint.py)

## 8. Membership

### 8.1 Membership Prompt · 1.4-rc.aa165e7e9ccd

- Use one English prompt and one structured inventory. After routing, send required crops, overviews and OCR groups once. Keep FIXED anchors whenever an OPEN pair, witness, projection, owner alternative, shared reading, note or ambiguous reference needs them. Retain the full inventory, document weights and established assignments.
- Include localized observations, conflicting evidence and provisional links in the issued pair rows. Keep the complete evidence receipt in the private audit. Mark VERIFY IDENTITY, VERIFY SUPPORT and COMPARE explicitly. Inspect both endpoints before deciding, including COMPARE without a proposed answer. Emit the ordered SOLO and SOURCE worklists from the same routing used to validate the answer. Bind registered occurrence IDs to the correct endpoint and require both crops for every open comparison.

### 8.2 Membership JSON Schema · 1.4-rc.1e158621407a

- Keep one fixed-size grammar. Return each OPEN pair_id in queue order with a mandatory first observation, any other independent observations and the verdict. The pair identifies both endpoints and registered occurrences. Only additional island IDs go in witness_ids. Preserve literal field names and reject duplicate keys before parsing.
- An explicit confirm cites only the supplied proposal for that pair. An unexplained refusal of a proposed link cannot stand in for an assessment. New combined links require two independent criteria.
- Require solo and sources in issued order, including linked islands and independent notes. Every finding must support Member, Unrelated or Need Review. A single-view product is Member with separate evidence excluding other owners. A first disputed assignment requires two concrete alternatives. Use extra_questions for additional disputes about established items only.

### 8.3 Document Structure & Assembly Set · 1.4-rc.1a002da635bf

- Respect document, sheet, annotation and island scope. Keep original Roles and audit justified exceptions.
- Resolve marks and captions with their local pointers. Read printed geometry or page pixels. Use scoped references outside the queue to assign existing sources or clarify review. They never create identity edges.
- Reuse projection symbols and path commands from 7.1. Read the original page paths when the packet is absent or incomplete for a glyph.

### 8.4 Technical View Grouping · 1.4-rc.70a41e72659e

- In Python, accept independent multi-criterion or witnessed structural proof. Admit a dimensional addition once if distinct readings connect to two members of one frozen group. Send remaining comparisons to Haiku. Withhold conflicting paths without inferring a direct link.
- Register dimension occurrences across scale and orientation, compare furniture profiles and verify structural contacts. Hold repeated layouts for review and allow a single parallel expansion from established groups.
- Probe existing OCR pixels before rendering another ruler frame. Preserve a calibrated grid for bitmap-only pages, unresolved aligned labels and repeated layouts with pixel-based measurements. Compute the active visual and structural features once per view.

### 8.5 Supporting Evidence Assignment · 1.4-rc.ff9fa60cd854

- Treat directed support, including renders, separately from technical identity. Preserve supported single and shared assignments.
- For an unlinked Member, require independent outside spans or an end division registered across one projection set to attach a third view to an existing group. Never use this proof to replace an omitted answer or an explicit exclusion.
- Check a sole elevation against its measured extent, internal divisions, scope and competitors. A nearby section or detail requires registered divisions and a projection set or confirmed parent. Retain consequential ambiguity for review.

### 8.6 Shared Source Ownership · 1.4-rc.0f58b64e896a

- Use directed pair decisions for queued owners. Return only additional owners in extra_owners with one witness per owner. Pass shared sources by existing IDs and preserve independently marked depictions.
- A shared source can support multiple established groups. It cannot merge them. Preserve all directed comparisons. Consolidate repeated references to one owner and retain different owners.
- Check item-specific calls and the sources of accepted Standalone evidence against assignments. A disputed additional use leaves existing owners intact.

### 8.7 Annotation Assignment · 1.4-rc.ecd00776b2db

- Bind annotations and out-of-inventory OCR notes by scope. Append independent note IDs to sources and validate their assignments with the island assignments. Preserve administrative exclusions and undecided assignments.

### 8.8 Membership Output · 1.4-rc.ed8326704ab9

- Verify Member against accepted technical edges, valid assignments or independent evidence for one complete view. Check pair, island, assignment and evidence coverage separately. Retain answers, Review Required and gaps for verification.
- Reject omissions, duplicate decisions, invalid assignments and contradictory evidence before assembling the Registry. Keep a scoped pending decision alongside confirmed items. Count pending notes separately from islands. A checked no_direct_link leaves indirect paths intact. Only incompatible forbids a shared item. Neither verdict supplies an island status.
- Keep explicit exclusions separate from incomplete depictions. Account for every scoped use with a confirmed owner or a focused question. A provisional link supplies evidence only. Reject a second criterion based solely on renamed measurement IDs. Require a registered, cited pattern for identity from dimensions alone.

[Membership prompt](../agents/prompts/membership.md) · [Response schema](../agents/schemas/membership.json) · [Input](../agents/membership_input.py) · [Evidence selection](../agents/membership_delivery.py) · [Title fields](../agents/membership_titles.py) · [Decisions](../agents/membership_decisions.py) · [Routing](../agents/membership_routing.py) · [Island status checks](../agents/membership_evidence/status.py) · [Measured support](../agents/membership_evidence/solo.py) · [Ownership](../agents/membership_evidence/ownership.py) · [Checks](../tests/test_membership_resolution.py)
