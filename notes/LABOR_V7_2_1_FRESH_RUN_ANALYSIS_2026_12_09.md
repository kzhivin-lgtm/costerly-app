# Labor7.2.1: fresh Furniture1 acceptance analysis,9December2026

Outcome: technical first-launch repair passes on the real run; full Estimation
benchmark is not met. Analysis only, no code changes, new model calls or
production writes. Work3.17.4.43 acceptance, existing3.17.4.25-.27 scope issues.

## Source and successful stages

Run run_223c7f7c771041a68a0bad396cc69266, Company080, furniture_corr.pdf,
SHA14114e33885e8b378d0a95a46d3ec92d172f74fb5d3454c2c24c58922afac07e.
Actual cost snapshot buildlabor-v7.2.1-b20261208232417-handoff-source-hash.
Parts Check23:48:39.884772–23:51:00.422422UTC8December (02:48–02:51local9December),
140.538s. Seven provider requests succeeded,0validation exceptions/retries,
request costUSD0.450348. One bounded corrective call was used, not a transport
retry. Hash/handoff blocker is absent. No failed runtime events for this run.

Immutable report digest2a41392dca3b59879620242c7633fb9f376af62abeab2ce314732cc29b370752,
360004bytes, downloaded and SHA256 verified.55Parts rows (not55physical pieces),
4drawer fronts and5door fronts. Main rate125ILS/h is applied. Two cabinet envelopes
1240x760x450 and1080x760x350. This does not prove complete source inventory.

Registry revision1 has110observations/66measurements/0issues. Published revision2
has112observations/68measurements/110applications/0registry issues. Unresolved
unit claims remain recorded;0registry issues does not mean every claim is known.
The1110mm measurement is explicitly consumed by a source-component dimension
using its code-issued measurement ID. All3source surfaces have thickness40mm.

## Benchmark comparison in source component bindings

| Surface | Requiredmm | Actualmm |
| --- | --- | --- |
| Left worktop |1900x460x40|1900xunknownx40|
| Right worktop |1110x360x40|1110xunknownx40|
| Open shelf |1900x200x40|1900xunknownx40|

Both worktop lengths survive in source_component_binding. The compiled shared
worktop aggregate has unresolved length/width because the two-surface outline
cannot be completed without depths. This is not a second loss of1110 in the
registry. The shelf also lacks width. Material plan statusneeds_review, object
statusreview_required, Parts statusgaps_found/source_inventory_verifiedfalse.

## Confirmed earliest dimensional blocker

Original PDF was rendered with Poppler (whole page150dpi, caption crops400dpi).
Its captions explicitly read20/46/36ס״מ. OCR has20/46/36ס"ח. The registry retains
these semantic depth claims asunit_unresolved, not exact measured facts.

The initial manufacturing-source-components reply supplies those bad literal
quotes with unitcm. _note_dimensions rejects them as
printed_number_or_explicit_unit_missing. The existing correction addsbbox_px but
still citesocr:...:l0008/l0013/l0015 and keeps the bad quotes. An OCR ref does not
become an image transcription merely by adding a box, so the same3failures remain.
Thickness4cm is successfully read from image crops and accepted as40mm; the
physical correction guard no longer discards independent valid dimensions.

Source PDF:/Users/qb/Desktop/SAMPLES/Lev/furniture_corr.pdf. Render evidence:
/private/tmp/labor721-fresh-audit-20261209/{source-page.png,shelf-caption.png,
worktop-caption.png}. Detection grouping need not be reworked to repair this
observed unit-verification failure. Do not globally aliasס"ח tocm or weaken proof.

Owner clarification9December, verified against this same run: Detection already
selectedcm with reasonnonstandard_100_to_600_value using the existing
infer_detection_v5_bare_dimension_unit mechanism. The declared OCR profile is
unknown, but the effective unit iscm in both the handed-off registry and final
Parts report. text_measurements does not consume that context; _note_dimensions
requires an explicit literal unit again, except for its narrower bare-image
consensus path. The earliest confirmed gap is failure to reuse the resolved unit
for semantic dimensions. Re-reading all3captions is not the first repair needed.

## Financial consequence, partial values

Exact stored known-cost subtotal: materials2032.45ILS + labor2513.12ILS +
overhead585.45ILS =5131.02ILS exVAT,923.58VAT,6054.60total. Display-rounded:
5131exVAT/6055inclVAT. These are partial costs, not a validated full benchmark.
Two unresolved material requirements cb-material-010/011 are the worktop stock
and butcher-block shelf; their costs areNULL, not0priced stock. Solid Wood has
0computed hours andpartial=true with2geometry issues. Coating has unknown hours,
partial=true; packing lacks both loose units. Known labor16.084h is partial, so
related overhead also does not include missing labor. No complete corrected cost
can be inferred by comparing totals from old company profiles/catalog versions.

## Secondary semantic/scope findings

The PDF explicitly assigns10cm to the gypsum structure behind the cabinetry;
Understanding incorrectly includes it as a fixed_open_shelf dimension requirement.
The actual shelf caption is20cm. R20 is stated for the shelf's rounded right end,
but the generated requirement includes bothfixed_open_shelf/shared_worktop.
The source-component shelf_mounting iscasework while the material plan purchases
aFloating shelf mounting kit. Keep these as scope/interpretation repair findings,
not automatically validated changes to physical inventory.

Remaining inventory issues total5:2dimension gaps plus3unreconciled source
findings (drawer bank ownership and2hinged-door identity findings). Existing4drawers
and5doors are already represented. Those flags do not prove3missing additional
components and must not trigger duplicate parts by themselves.

## Owner clarification and next narrow batch, implementation pending

The earlier proposal to re-read3unit captions first is withdrawn. Reuse the
existing document-unit inference, determine the scoped unit once within the
current cycle, and make the shared registry authoritative for normalization.
Detection, Estimation and Calculation consume the same normalized value and its
unit basis, without repeating unit interpretation downstream. Missing or damaged
unit lettering can inherit an already resolved unit when source/property/scope
support it. Reliable explicit local units and actual conflicts are resolved at
extraction and recorded, not silently overwritten by a global default.

Owner requirement: tolerate punctuation, whitespace, quote/dash variants and
context-resolvable OCR/typing errors before semantic validation. Preserve raw
text, the canonical reading and the reason/source of normalization. A local
unresolved token must not discard the whole block or independent supported facts.
Reuse established alias/ID normalization rather than building a second mechanism.
This does not authorize fuzzy hashes/ownership IDs, invented numeric corrections,
blanket aliases or removal of provenance/source integrity checks. Genuine
ambiguity remains local; only unresolved ambiguity justifies the existing bounded
corrective pass. No extra model call is needed just to rediscover this run'scm.

Acceptance must distinguish malformed lettering with a resolved unit from an
unknown/conflicting unit, preserve explicitmm and dimension roles, and cover
punctuation/alias variants without changing numerical/source identity. Verify the
actual handoff and affected surface projection, not only parser examples.

After accepted depths, recompute affected surfaces/materials/SolidWood/Coating/
packing/totals, preserving independently verified doors/drawers/blocks/manual
values. Recheck10cm/R20/mounting scopes before claiming full source acceptance.
No blanket unit alias, hardcoded Furniture dimensions, new UI, catalog edits or
subcontract coating formula change is proposed. Fresh model acceptance remains
required for the proposed repair; archived responses alone cannot prove it.

Evidence:/private/tmp/labor721-fresh-audit-20261209/{cycle.json,parts-report.json,
outcome.json,analysis-summary.json}. Previous hash regression and release gates
remain independently verified; the current failed criterion is physical/financial
completeness, not process completion.
