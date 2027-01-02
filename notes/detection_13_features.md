# Detection feature catalog · 16.5

Isolated staging release over Detection 16.3. The feature list describes the contract. Production approval and physical acceptance are separate.

The [block map](detection_13_blocks.json) owns block numbers, revisions, dependencies and fingerprints. Membership input preparation includes 6.1 through 6.5 and 6.7. Keep all repeated context with its original sheet. See the [release history](RELEASE_HISTORY.md) for the decision on 6.6.

**Execution order**

Preparation → primary OCR and reconciliation → Discovery → Island Verification → Python IDs → Island Classification → final inventory → OCR rereading → Island Inventory → Island Images → Island OCR & Dimensions → Page Context → Document Context → Input Volume & Request Planning. Block 7 uses 6.3. Prepare the full Q/X queue, comparison features and block 8 contract before 6.7 measures the request. Haiku receives the full Q/X order with a compact document-wide view packet. Python binds measured uses to confirmed groups. A second Haiku task handles remaining targets only. Python validates both answers and keeps the explicit partition and scoped uses at 8.8. Block 9 checks all sources and groups, requests one optional resolution and passes its validated result to Registry.

Block numbers identify responsibility. For example, 3.9 runs after 4.6. The code first assigns IDs in 3.8, then 3.9 refines the types and 3.8 finishes the handoff.

## How to maintain this catalog

- Keep this file as the single current feature list. Use the Detection version for the document and the exact manifest revision for every heading. Preserve the revision of unchanged blocks.
- When changing a feature, edit its bullet in the same change as the behavior. Give each new behavior its own bullet. Remove a retired behavior from this list and record its retirement in release history. Do not list experiments or proposed behavior as active.
- When a revision changes for implementation reasons only, update its heading and leave the behavioral wording intact. Never bump a product revision just to edit prose.
- Before publishing, compare the headings and revisions with the manifest and read the bullets against the code, prompts and schemas. This editorial review complements Detection Gate. The gate verifies its technical manifest and does not certify prose.
- Git retains earlier editions and their line-level changes. The first edition documents the already published build. Publish the Russian owner snapshot from the same revision. See the [backlog](TODO.md) for unresolved issues.

## 1. Preparation

### 1.1 Intake · 1.42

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

### 2.1 Dispatch · 1.12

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

### 2.9 Coverage and transfer · 1.14

- Queue one independent primary diagnostics event with frame and worker times, source readiness, RapidOCR queue and timeout reasons per sheet. Preserve one final document archive.
- Record the geometry decisions and local read reuse per sheet. Release the temporary page index after rereading.
- Record the five source states on each page, comparison status, unresolved readings and storage outcome. A source can be absent or inapplicable. OCR completion requires successful storage.
- Archive the full OCR package as gzip in private storage. Store the reference and checksum, support verified reads and older inline records.
- Reuse primary facts for explicit units, Discovery and pairing. Rebuild after recovered coordinates or late selection. Preserve reserved IDs, append new paired rows and reconcile all reread decisions.
- Deliver merged evidence to Discovery. Preserve identity sources, including header and footer data, for the separate Document Identity stage.

[detection_coverage.py](../agents/detection_coverage.py) · [ocr_archive.py](../use_cases/ocr_archive.py)

## 3. Discovery and Island Classification

### 3.1 Discovery entry · 1.31

- Use a single Haiku route for Discovery, Island Verification and Island Classification. Preserve the verified inventory for reuse within the run.
- Keep document grouping, order quantities and construction analysis outside Discovery.

[detection_agent.py](../agents/detection_agent.py)

### 3.2 Page inputs · 1.6

- Send a full image of each supplied sheet, its number and size, merged readings with positions (`ev`), graphic and text candidates (`cr`) and quality cues. IDs are local to that page.
- Merge unique PDF and Mistral region pairs when the overlap covers at least 95% of the larger box. A contained image with a thin border can qualify after checking its printed content. Retain both sources.
- Use candidate regions as search hints. Python uses PDF line segments for geometric checks and keeps the full segment array out of the model request.

[island_inventory.py](../agents/island_inventory.py)

### 3.3 Request planning · 1.21

- Plan batches by page workload, estimated context and reply size, image count and encoded bytes. A page remains whole. The planning targets of 20 regions and 800 readings split batches without deleting evidence.
- Process up to two independent batches concurrently. Keep valid pages and retry a missing, ambiguous or invalid page individually. Incomplete delivery after retry is an error.
- On a valid sheet with uncovered outlines, try a local repair before a standalone layout retry. A complete repair skips that request. Preserve the initial reply, source evidence and decision in `layout_checks`. Do not change delivery retries.

[island_recovery.py](../agents/island_recovery.py) · [island_discovery.py](../agents/island_discovery.py)

### 3.4 Discovery prompt · 1.10

- Find each distinct depiction or self-contained information block, even without labels or a graphic candidate. Include small projections and the entire sheet identification panel.
- Return two boundaries and a provisional type. Give a reason for each candidate excluded as empty or lacking independent content.
- Keep unrelated views separate and continuous drawings together. Shared headings can stand alone. The model does not assign ownership links, permanent IDs or descriptions.

[detection_discovery.md](../agents/prompts/detection_discovery.md)

### 3.5 Island geometry · 1.15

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

### 3.7 Discovery contract · 1.16

- Bind one response to each requested `pN`. Store the page number and the `islands` and `excluded` lists. Each island requires `t`, `core_bbox` and `bbox`. Only `mods` is optional on the island.
- An exclusion has `region_id` and `why`. Discovery returns sheets only. Normalize measurements in 7.2. Keep the prompt and schema under version control.

[island_discovery.json](../agents/schemas/island_discovery.json)

### 3.8 Island IDs and handoff · 1.12

- After verification Python orders the islands on each page and assigns permanent run IDs such as `sheet-3-view-2`. Only Python binds them to model replies.
- Include readings whose center lies in the outer box. Track partial intersections separately, retain shared evidence and index intersecting graphics and line segments.
- Keep page and group heading scope when supported. Pass the final Type, Role and modifiers to Membership with the issued ID. Remove an obsolete detail parent when clearing a modifier.

[island_inventory.py](../agents/island_inventory.py)

### 3.9 Island classification · 1.16

- After rereading, reclassify a text-dominant island inside a confirmed stamp only with corroborating fields and grid lines and no counterevidence for a projection. Preserve its ID and update the Role.

- Classify all numbered targets on full oriented sheets in the fewest batches that fit. Use sheet pixels for core, bounds and margin_text. Keep local crops for Python only.
- Use the provisional Type as a hint. Distinguish a location index (floor_plan), an architectural installation context (architectural_plan) and an item projection (top_view) by what the drawing depicts. Area and sheet order alone do not identify a location index.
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

### 4.1 Validation · 1.20

- Skip the second OpenCV line search only when every drawing has separated long PDF strokes on both axes. Keep OpenCV for scans, mixed drawings, unknown types and overview gaps. Always inspect raster content.
- Record per-page timing for layout, attempted recovery, local repeat selection, inspection, preparation of review inputs and final validation. These intervals exclude model calls.
- Validate page identity, schema, candidate references and rectangles. Recheck coverage against the raster, OCR, graphic regions and page outlines. Separate fully covered, partial, outside and unlocated readings.
- Only a page from a multipage batch with uncovered outlines and no previous retry is eligible for layout recovery. Each gap needs a unique, unoccupied graphic region. Excluded, embedded, marginal, text-only and dimension-only candidates cannot qualify.
- If local recovery cannot cover the entire sheet safely, request one standalone Discovery. Accept supported improvements while preserving existing views and local labels.

[island_layout.py](../agents/island_layout.py) · [island_checks.py](../agents/island_checks.py) · [island_vector_edges.py](../agents/island_vector_edges.py)

### 4.2 Visual conflicts · 1.13

- Use one `clipped` zone for an incomplete measured projection with insufficient connecting strokes and its enclosed framed labels.
- Route six visual conflict reasons. `missing` is an unrepresented area, `merged` combines independent views, `split` fragments a single view, `duplicate` repeats a view, `clipped` loses an edge and `association` questions the placement of an annotation.
- Consolidate compatible same-page duplicates. Near duplicates require at least 95% IoU on both boxes and matching evidence. Exact matching product projections with the same evidence may differ in provisional type.
- Resolve supported edge adjustments locally and group related signals into verification zones. No separate type-only verification is triggered.

[island_checks.py](../agents/island_checks.py)

### 4.3 Conditional verification · 1.19

- Keep independent OCR tables out of label growth. Route mixed drawings and missing or merged table areas through the existing contextual zone check.
- Emit local validation times before Classification. Retain them in the comparison manifest even if the later Membership stage fails.
- Call Haiku only for remaining zones. Send the full page once per batch and sheet, with local crops and evidence. Reserve input headroom and run at most two batches concurrently. Issue at most 12 verification zones per request, preserving every zone in order. A 26-key verification grammar was rejected by the provider even without images. Repeat the full page when its remaining zones continue in the next batch. Apply the same planning to the bounded second attempt.
- Record residual evidence after each accepted no_mistake, including uncovered zones, unassigned candidates and outlines still sharing a core across a gutter. This audit cannot change the verdict or trigger another request.
- Preserve accepted decisions. Request a second attempt only for missing or rejected answers.

[island_discovery.py](../agents/island_discovery.py)

### 4.4 Verification prompt · 1.13

- Review only the supplied area. Use the wider page context, visible gaps, geometry and annotation positions. Distinguish a standalone note from a drawing.
- Require a visual reason for leaving the area unchanged or proposing a correction. Product grouping and OCR value disputes stay outside this call.

[detection_island_verification.md](../agents/prompts/detection_island_verification.md)

### 4.5 Verification contract · 1.12

- Require one response per zone with `action` and `why`. `no_mistake` leaves the scope unchanged. `correction` returns the corrected local inventory in `patch`.
- Require an explanation for a removed or absorbed view. Return boxes in the displayed page frame and use the supplied local positions to identify existing islands.

[island_verification.json](../agents/schemas/island_verification.json)

### 4.6 Local correction · 1.22

- Extend a blocked BBox edge along a single continuous PDF rail with three distinct scale-consistent dimensions. Ignore a blocker only when printed on top of a numeral. Respect other cores and open layout gaps.
- Before a layout retry, the missing-view recovery step only adds islands. Discard the full proposal if any gap remains, a chain is reused across views, or a frame, duplicate or boundary check fails. Run ordinary Verification on the resulting sheet. Leave a recovered view as `unknown` for Classification and let Python assign IDs.
- Validate patches against their original scope and neighbors. Accept supported local additions, splits, combinations and boundary changes. Recompute evidence and coverage.
- Keep the previous valid geometry when a correction fails. Log rejections and pages still requiring review. An invalid final rectangle blocks delivery.
- After Classification, synchronize any cleared `detail` with the verified sheet without reopening geometry or issuing another ID.

[island_checks.py](../agents/island_checks.py)

## 5. OCR rereading

### 5.1 Reread reasons · 1.15

- Include disputed plan captions in the existing mark reread. Retain the original observation and its position.
- Select disputes about dimensions, orientation, technical identifiers and material information. Use field names, specifications, parameters, leaders and nearby text in the same island as context.
- Reread damaged numeric identifiers and conflicting captions next to technical codes, including vertical and mixed-script labels. Preserve original candidates. Exclude numeric-only votes from the measurement reader when resolving an item code.
- Consider suspicious counting sequences, regular repetitions, visible unreadable marks and Mistral labels that could not be located.

[ocr_reread.py](../agents/ocr_reread.py)

### 5.2 Reread exclusions · 1.5

- Suppress resolved or equivalent forms, derivative fragments, redundant windows and ordinary text differences outside an identifier context. Keep significant numeric distinctions.
- Skip administrative readings inside `title_block` or `legend` when there is no drawing sharing that location.

[ocr_conflicts.py](../agents/ocr_conflicts.py)

### 5.3 Reread execution · 1.12

- If the sheet scale gives no match, check a local scale only for adjacent printed values. Require distinct painted end marks, ticks, extension lines, an intact rail, matching ratios and the same digits from another OCR source at that location. Keep the original text and page scale.
- Before sending a disputed crop, use the extra PDF strokes and marked intervals to test dimension sequences. Leave unsupported or ambiguous cases on the usual reread path.
- Bypass numeric chain resolution for item marks. Check dimension-chain lines, endpoints and neighboring values locally. Reuse the original observations before requesting a crop.
- Read unresolved crops with Google and Mistral. For a crop needed only to locate Mistral text, use Google alone. Reuse identical crops per provider, with up to four crop pairs in flight.
- Project crop readings back to the page. Record provider times and storage receipts. There is no Claude OCR reread.

[ocr_comparison.py](../agents/ocr_comparison.py) · [ocr_dimension_chain.py](../agents/ocr_dimension_chain.py)

### 5.4 Reread results · 1.11

- Keep coincident source observations in the audit. Rejecting one reading by PDF intervals must preserve a confirmed reading with the same value and position.
- Compare local observations and record `confirmed`, `disputed` or `unlocated`. Keep the basis of each decision and the rejected variants for diagnostics.
- Pass supported measurements onward, exclude rejected alternatives and keep unresolved cases visible in the audit. A successful request alone does not confirm a value.

[ocr_reread.py](../agents/ocr_reread.py)

## 6. Membership Input Preparation

### 6.1 Island Inventory · 1.21

- Keep the 3.8 ID for every island in Python. Membership 16.5 uses its reversible page.view alias on image labels, OCR references, source and owner links, pair endpoints and replies. Retained Registry views keep their original IDs even when the sequence has gaps.
- Check every ID, page, Type, Role, modifier and both source boxes against the verified inventory after OCR rereading. Reject missing or duplicated islands and inconsistent handoffs before requesting Membership.
- Pass the complete inventory once to Membership for assembly and ownership. Keep `unknown`, `detail`, `reference` and heading scope. Include `detail_parent` only for a detail with an established, different island ID in the same inventory.
- Keep BBox and CoreBBox in source pixels in Python. Supply BBox in the overview frame when available and give its dimensions. Keep full island labels within the page edges.
- Keep Product View, Supporting Evidence and Document Context distinct. Only Product View can start a technical group. A non-reference render or photograph remains Supporting Evidence even when selected for attachment review.
- Give 6.2 and 6.3 the complete inventory. Keep technical grouping eligibility separate from image delivery and OCR coverage.

[membership_inventory.py](../agents/membership_inventory.py) · [detection_shared_sources.py](../agents/detection_shared_sources.py) · [handoff checks](../tests/test_membership_inventory.py)

### 6.2 Island Images · 1.20

- Crop the entire BBox for each issued ID, across all three roles. Keep overlapping content in each crop. Leave CoreBBox and page coordinates intact. Do not add margins, draw labels over pixels or enlarge small crops.
- Reuse the full oriented OCR page at the inventory dimensions. Keep references to its compressed bytes through reread cleanup. If unavailable, convert the BBox to the oriented review raster and round outward. Record which raster and pixel window were used.
- Decode each source page once per inventory and reuse the images during Membership recompilation. Use Fixed 1536 with Lanczos for the long edge of larger crops.
- Validate every crop against the original inventory. Bind each original crop to its alias and role in the complete local packet. Send selected previews for each task. Keep full-resolution sources for the evidence package and local tests. Retain the original Type in the inventory. Keep the selection of island crops independent of page overview selection.

[membership_images.py](../agents/membership_images.py) · [image checks](../tests/test_membership_images.py)

### 6.3 Island OCR & Dimensions · 1.19

- Reuse unambiguous spatial OCR links for supplemental comparisons without promoting supporting sources.
- After a stamp correction, refresh all groups on the affected sheets only. Keep source and annotation order and reuse printed item marks.

- Retain each selected 5.4 source ID, literal, page and location in Python. Retain uncertain readings. Suppress exact dimension aliases and structured administrative fields in the request only. Keep every selected reading in the local record. Pass normalized dimensions separately. Never truncate selected text by length. Rejected OCR alternatives stay out.
- Include each reading in the scope of every same-page BBox containing its center and at least half its area. Shared scopes remain ambiguous. Keep other readings at page level and flag unlocated text as context only. No object assignment follows from containment.
- Separate candidate dimensions, labels and marks, material and technical information, and other text. Treat schedules and specification tables with manufacturing instructions as useful notes.
- Share a literal only for an exact match on page, scope, category, position and text. Keep each source ID and its position in Python. Keep the ordered arrays by page, scope and category in the local packet. Preserve repeated values at distinct locations.
- Reference issued island IDs in pair observations. For documentary relationships, require the relevant local mark or wording and scope.
- Report ordered dimension chains as values with scope and axis only when their selected members can be located uniquely. Show the literal and pixel region for captions and unambiguous leader hints. Leave ambiguous hints out without dropping the underlying readings.

[membership_ocr.py](../agents/membership_ocr.py) · [drawing text](../agents/detection_view_text.py) · [handoff checks](../tests/test_membership_ocr.py)

### 6.4 Page Context · 1.19

- Index candidate plans with page and island IDs, labels, boxes, possible leader endpoints and comments. Preserve orientation and distinguish a leader endpoint from a label location.
- For staged Membership include one full-page overview for each sheet with islands, including sheets without a Product View. Keep the selective policy on the original control path.
- Render the oriented page at up to 1024 pixels on the long side. Overlay each eligible island and its BBox once. For Membership 16.5 draw the same short label used in the inventory and crop caption. Preserve the original Python ID on the audit record. Send each overview before the crops on that page. Allow open comparisons, projection calls and ownership checks. Keep the global inventory.
- Express inventory BBoxes in the actual overview frame when available. Retain source pixel coordinates and page dimensions for sheets without an overview. Preserve the original boxes in Python.

[Page rendering](../agents/anthropic_adapter.py) · [Eligibility](../agents/membership_inventory.py) · [Coordinate transforms](../agents/detection_coordinates.py) · [Checks](../tests/test_membership_images.py)

### 6.5 Document Context · 1.18

- Match codes to documentary references across sheets. Keep leading zeroes, suffixes and repeated occurrences. Do not infer quantity or a new product from the index.
- Index every sheet in source order, including sheets with no island or Product View. Preserve island IDs, Type and Role counts and the presence of a 6.4 overview. Reference covers, indexes, plans, schedules and other context by existing IDs. A sheet without a Product View keeps all its islands in the context index with their original Roles.
- Decode native PDF PageLabels. Compare a sheet mark with complete OCR literals in the same sheet's title_block. Preserve unmatched labels internally and all matches when multiple stamp boxes overlap.
- Compare title_block and legend separately across pages. Count repeated and page-specific OCR literals. When vector references exist, compare horizontal and vertical stroke profiles within each BBox. Report the median of the best similarity per other sheet. No threshold removes a candidate, joins products or changes an island.
- Extract corroborated title fields, distinct printed item marks and sheet names without conflating codes. Retain conflicting or mixed evidence. Pass the sheet marks into grouping and into the separate assignment packet. Include detached headings with horizontal position.
- Retain selected PDF Info, XMP, layer and bookmark counts and provenance in the OCR evidence for future consumers. Keep raw publication metadata and credentials out of the model input. The registry audit carries structure and provenance without the PDF Info or XMP fields.
- Check embedded [C2PA](https://spec.c2pa.org/specifications/specifications/2.5/specs/ContentCredentials.html) credentials offline on original PDF, JPEG and PNG files and on intact JPEG streams in a PDF. Check each resource once and retain its page references. Mark pixel planes without their original container as unavailable. An asset's claim never labels its parent PDF.
- Record `generated_by_model` only for a trusted active manifest declaring `c2pa.created` with IPTC `trainedAlgorithmicMedia`. Keep explicit model-assisted edits or composites separate. Record declared software and signer evidence when present. An application name, image style, missing signature or failed validation leaves generation unknown. This records a signed assertion, with no attribution by visual style.
- Use the bundled [C2PA signer trust list](https://github.com/c2pa-org/conformance-public/tree/main/trust-list) under the block fingerprint. Update the snapshot through review and rerun trusted, untrusted and modified examples. Remote manifests and online revocation lookups are disabled.

[Document Context](../agents/membership_context.py) · [Provenance](../agents/document_provenance.py) · [Context tests](../tests/test_membership_context.py) · [Signed test assets](../tests/test_document_provenance.py)

### 6.7 Input Volume & Request Planning · 1.18

- Keep directed uses inside each item. Check item anchors, source scope and regions using the issued worklist and crop frames.
- Keep the full verified catalog local. Check original crop, overview and worklist bindings, then check each subset against its prepared messages and literal schema. Discovery batches do not partition the comparison.
- Finalize the Membership prompt, image sequence, Document Context and response schema before deciding on a count. Check the direct Haiku 5.5 limits of 600 images and 128 MB including the SDK stream flag. Reject a known overflow before the external count or generation. Preserve all evidence.
- Report the local input estimate as 0.45 times UTF-8 envelope bytes excluding Base64, rounded up, plus one token per rounded 28 × 28 pixel patch. Reuse the crop and overview dimensions. A local estimate alone cannot reject a request.
- For routing use the full non-image byte count plus patches and the response reserve. Below 80% of the 1M context window, stay local. At or above 80% or with missing dimensions, count the prepared input through the provider. Reject a known token overflow including the output reserve. If the count is unavailable record it as unknown and leave final enforcement to the API.
- Budget each model response separately. Add 156 tokens per technical target or 320 per residual source to 1,024, with a 4,096 floor and 32,000 cap. Skip an empty ownership worklist.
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

### 7.3 Dimensional Fingerprint · 1.14

- Include former 7.4 Dimension Weight & Rarity. Count each confirmed document position once, including dimensions outside technical views. Reuse the same table for cross-sheet ranking and calibrated comparisons.
- Issue stable dimension tokens from source IDs. Use a local suffix inside each fingerprint row. Qualify occurrences by the island alias across rows. Only additional island witnesses can appear in response refs. Keep physical repeats separate and alternatives linked. Include empty eligible views.
- Reuse the same observations during Membership and Registry compilation. Reproject from page coordinates and attach available pixel cues.
- Share the retained page sources by reference within this request. Keep the command bytes out of the Fingerprint sent to the model.

### 7.5 Geometric Similarity · 1.2

- Compute the existing scores and features before Membership and reuse them on the same evidence. Keep weights, distance, similarity cutoffs and precision. A score and its source matches count once.

### 7.6 Projection Compatibility · 1.12

- Test all three orientations. Require distinct reference glyphs and compatible dimensions to confirm a comparison.
- Compare eligible views first. A supplementary source can help compare drawings but cannot create or join an item. Keep equal competitors unresolved.
- Use independent directions for tentative comparisons. Without vectors rely on printed evidence and retain candidates only.

### 7.7 Visual Similarity · 1.11

- Preserve the same-scale outline and horizontal span checks. Retain unique visual support for sparse dimensions. A pixel match alone cannot establish ownership.

### 7.8 Candidate Pairs · 1.1

- Includes former 7.9. Visit all unordered pairs within a sheet. Separate technical comparisons, render checks and supporting or document references.
- Across sheets use indexed, independent dimensions. Require joint occurrence for rare combinations. Prefer nearer sheets when purely numeric alternatives compete. On adjacent sheets accept a single supported overlap with compatible measured geometry or a unique corroborating view.
- Keep explicit item captions. Optionally match an unambiguous repeated item field on two sheets to localized elevation references. Preserve geometric nominations on unmarked sheets.

### 7.10 Candidate Pair Queue · 1.11

- Merge reasons by unordered pair. Keep deterministic Q and X IDs, authored references and third-view IDs. An explicit projection can have zero geometric similarity. Pass the issued Q/X pairs with their comparison features to block 8. No ownership decisions.

[Dimension handoff](detection_14_dimensions.md) · [Selection](../agents/dimension_selection.py) · [Normalization](../agents/dimension_normalization.py) · [Fingerprint](../agents/dimension_fingerprint.py)

## 8. Membership

### 8.1 Membership Prompt · 1.11

- Show the location index to both tasks under Documentary Relations. Require local corroboration. Do not count a repeated observation as independent evidence.
- Select the two tasks with COSTERLY_DETECTION_VERSION=16.5. An explicit A/C comparison still selects the 16.0 control. The isolated QA server selects 16.5. Keep the control out of normal QA requests.
- Treat a plain separator as a layout clue. Supply option headings, corresponding projections, paired section calls and possible locating drawings separately. Require the model to account for the full list after context-only sheets.
- Verify the complete local packet first. Include the full short-ID inventory, ordered Q/X comparisons, focused OCR, original units, normalized dimensions, marks, plans, headings, measured D/M/G/S observations and every island preview in the technical packet. Check the separate ownership packet against the remaining targets.
- For every source, send text, damaged identifiers and leading-zero codes with page centers where available in incoming order after whitespace normalization. Preserve short labels and whole instructions. Include unassigned page text and explicit option headings across the entire sheet regardless of length. Keep each distinct combination of position and text in position order, including short labels contained in longer ones. Ordinary page text does not establish alternatives. For eligible Ownership crops without normalized dimensions, include all distinct digit-only readings in their original units. Check capacity on the resulting request.
- Preserve the complete inventory and the original positional evidence independently of preview reductions. Only raw evidence can establish measurements. A model rationale can be inaccurate.

### 8.2 Membership JSON Schema · 1.11

- The first literal response contains orders, support_only and uncertain. Require every issued sheet key (S followed by its page number) under orders. Each row has mark, caption, source, views, regions, criteria, basis, witnesses and options. Use an empty array for a non-product sheet or an already covered continuation. Python derives a unique order_key and a technical group from each row. Each portion includes view and region. The second response contains assignments and uncertain. Restrict assignments to unresolved source IDs and established item IDs. Omit region on a whole source. Exclusions allow only source, kind and basis. Evidence portions require an integer box. Instructions can also cite an exact text fragment.
- Preserve literal keys during transport. Verify strings, uniqueness, headings, IDs, options, bounds, owner directions and full accounting in Python. Isolate conflicts with known IDs before compilation. Stop on invalid envelopes, unusable technical structure, broken source identity or failed internal reconciliation. An empty or truncated provider response remains fatal.

### 8.3 Document Structure & Assembly Set · 1.11

- Apply D (Documentary Relations) across all sheets before grouping, in the same first call. Record the printed identifier, local function and source for each position. Respect distinct order marks on one drawing and the same set across sheets. Bind exact text matches to original fact IDs for audit. A room label or sheet number alone does not prove identity.
- Group by the ordered assembly. Check named sets located on multiple coordinated drawings with independent pointers and shared overall spans. Separate a locating plan from its portions. Never infer identity by sheet number or shared material alone.
- Compare drawings that locate the same subset and share its different overall spans even when the page contains additional candidates. Reserve the locators and unambiguously identified cuts as references.
- Keep a singleton or an explicit question. Preserve the raw question when two already separate views have contradictory marks and no documented, dimensional, geometric or structural corroboration in their issued cross-sheet comparison.

- For coordinated drawings, a registered mark also qualifies when its printed token is present in the title block without an English field label. Keep independent references and matching spans mandatory.

- Keep a provisional local recipient for an entire disputed technical set only when the title, an independent schedule and multiple registered spans agree. Reject competing marks, heading layouts, dividers or incomplete measurements. Keep the item question and withhold identity proofs.

### 8.4 Technical View Grouping · 1.11

- Treat Type, Role and modifiers as hints. Preserve the original labels in the inventory. Inspect every island, even outside the queue. A physical projection may be promoted, while a pure reference cannot independently establish a product.
- Use independent routing, original PDF paths, registered geometry and technical sets. Keep disagreement records and question conflicting measured links. Keep distinct alternatives within one product where supported by the headings and partitioned views.
- Check paired native marks, a unique adjacent caption and two registered spans before accepting a direct complementary link. Hold an incompatible option claim for review.
- Recover separate single-option proposals as one set only for an exact headed layout with one corroborated mark and a common visual reference. Retain any explicit question.
- Compile confirmed sets directly into the Registry partition. Keep direct same_item proofs separate. A set needs no fabricated bridge between alternative executions. A missing answer cannot establish a negative relation.

### 8.5 Supporting Evidence Assignment · 1.11

- Reuse the plan, section, repeated legend, local instruction, schedule, native joint and photographic feature checks at source resolution. Preserve full provenance. Resolve measured uses only against established groups.
- Attach coordinated plans and linked cuts locally only with one confirmed recipient. Preserve named local schedules. Exclude repeated legends inside a title block only after checking their text, membership in the parent, local marks and pointers.
- Submit all remaining targets, including off-queue details and images, with their local views, marks and established uses. Keep partial illustrations and repeated details when they support the product. Never use the assignment pass to regroup items.

- When the local recipient is missing or disputed, require a directed pointer or an explicit target mark before sending its sources to another sheet.

### 8.6 Shared Source Ownership · 1.11

- Preserve the original claims before resolving geometry or changing a role. A recipient may own several disjoint regions of one source. Preserve unresolved claims without expanding ownership to the full image.
- Accept multiple owners of a reference, including separate source regions. Resolve crop thousandths to page coordinates and exact text fragments to original facts. Use disjoint technical regions for separate products on a common drawing. Project each validated claim to an independent Registry key and retain the original source and page coordinates. A whole-island observation cannot prove a local link. Hold conflicting claims for review.
- Verify each published reference against the original technical partition. Exclude administrative context from item assignments and preserve document context.

### 8.7 Annotation Assignment · 1.11

- Retain explicit item, shared, page and document scope on target notes. An example cited for a finish does not become the recipient. Keep independent notes and measured schedule references. Separate recipient assignments for text embedded in an already assigned technical view remain a follow-up.
- Keep confirmed uses while recording any uncertainty about further recipients or portions.

### 8.8 Membership Output · 1.11

- Carry each valid region into the handoff with its own coordinates. Count a source once per owner. Keep separate regions in the same item.
- Preserve original labels and full source IDs, final items, direct pair decisions, options, witnesses, shared sources, status, review questions, coverage, both original responses and model receipts. Log the Python comparison scope separately from direct pair proofs.
- Check coverage before Registry. Represent omitted sources as explicit questions. Keep original answers unchanged. A source can have one accepted portion and another disputed portion. A disputed item stays provisional. Suppress direct identity edges within an unresolved partition.
- Expose review_required with reason, scope (island or item), affected_ids, item_ids, pair_ids, question and alternatives. Bind object_ids using technical views. Keep complete false with open questions. Keep the quantity flag independent. Keep the 8.8 snapshot immutable. Only 9.2 may request a resolution. Preserve the full measurement and coordinate ledger outside the model response. Grade only against an independent physical key.

[Model contracts](../agents/membership16/recipes.py) · [Assembly](../agents/membership16/staged.py) · [Structure](../agents/membership16/structure.py) · [Review](../agents/membership16/review.py) · [Checks](../agents/membership16/output.py) · [Registry](../agents/membership16/handoff.py) · [Tests](../tests/test_detection161.py) · [Results](DETECTION_BENCHMARK.md)


## 9. Membership Verification

### 9.1 Coverage & Conflict Detection · 1.2

- Reconcile the order roster against group keys, source membership, independently indexed marks and local stamp evidence, including on already covered sheets. Keep unrepresented positions and invalid region assignments open. A keep decision cannot supply a missing product or repair a region.
- Compare all items and source statuses with the measured relationships, paired sections and original title-block geometry. Check for missing recipients of coordinated plans. Hold confirmed portions outside whole-source edits. Retain a separate 8.8 snapshot for grading and audit.
- A question about a product boundary can coexist with a usable product. Coverage and physical correctness are distinct.

- Recheck the same option proof if the common illustration first appears in Ownership. Require two or more complete single-option claims, a matching headed layout, one corroborated product mark and a shared whole image without a contested use. Collapse duplicate uses, remap all owners and retain the product question until resolved. A shared photo alone never licenses a merge.

### 9.2 Targeted Resolution · 1.2

- Skip the call when there are no actionable disputes. Otherwise send the affected crops, local views, sheet context, measured references and reversible IDs once. Request only the applicable fields among sources, group_decisions and portions. For an issued conflict over one shared technical view with distinct D-supported position marks, request a question_id and parts containing each order_key and its region. Use an empty parts array for unresolved boundaries. Use visual_evidence for depicted material and written scopes for instructions.
- Apply the same full source text rule as 8.1 to the disputed sources and the local views. A text presence check must not imply a length budget.
- Preserve the provider receipt separately. Reject unissued rows, duplicates and invalid owners. No recursive resolution or paid SDK retries on this call.

### 9.3 Final Membership · 1.2

- Recompile assignments, options, source uses and pair scope in one draft. Require additional physical proof for a change of technical boundaries. Restore shared technical views only for a complete set of issued owners with in-bounds, non-overlapping regions. Project each use separately to the Registry. Only a directly corroborated complementary pair can retire a product ID. Remap every use and recheck all references. Leave unsupported splits or joins open.
- Keep an invalid or missing answer local. On transport or draft failure retain the valid baseline and scoped questions. Publish the final result as membership_output for the Registry, note bindings and File Review. Retain the initial output at membership_verification.input_8_8.

[Verification](../agents/membership16/verification.py) · [Controls](../tests/test_detection163.py)
