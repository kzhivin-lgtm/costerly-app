# Detection Agent benchmark

## Membership physical reference for the five control documents

[Owner decision] See the [current position map](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/physical-reference/README.md).
Score N26, N57 and the TV Unit once each across accepted representations.
Require every applicable use of the N26 render and N57 plans. Prefer one
TV Unit with its base, accepting a separate floor shelf. Keep historical
results tied to their original keys. Live split handling remains unverified.

## Detection 16.4 isolated staging candidate

[Verified locally] Full positional text, all crops and mandatory sheet keys
address three distinct failures in 16.3. Check D (Documentary Relations)
before grouping. A single Type or Role is insufficient to remove a view.
The order list and technical views use one row per position per originating
sheet. Retire the draft with separate model-generated order and group lists.
It omitted products and produced an unusable Floor 06 result.

- A larger Island Verification request prevented evaluation of Membership on
  complete inputs. A text-only probe reproduced HTTP 400 at 26 keyed zones
  (schema too complex). The same Haiku route accepted all 12 decisions in
  the smaller probe. Keep the same per-zone schema and split the transport
  without dropping any zones. Twelve is a tested batch size, not a claimed
  provider limit.
- Keep the input delivery change. Rebuilding the four archived inputs covered
  286/286 sources including independent notes and 261/261 issued comparisons.
  No selected alphanumeric reference was omitted. This tests transport,
  not accuracy of the OCR or identity with historical requests.
- Keep the sheet checklist for staging. Model runs with retained inputs reached
  File Review data with 13 Floor 06, 9 Floor 07 and 11 Apartment cards.
  The first Apartment answer had conflicting regions for 05 and 06.
  An issued 9.2 regional check restored two distinct cards on that input.
- Retest physical boundaries, ownership and repeatability on fresh inputs.
  A matching count alone cannot establish the A+B grade. Keep changes to
  mark rereading open for comparison against the frozen OCR reference.

## Detection 16.3 joint staging trial

[Verified, four live runs] [Physical scores and publication audit](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-3/four-runs.md).
Floor 06 13/13 then 12/13, Floor 07 8/9 and Apartment 4/11 A+B.
All 45 published technical groups matched 9.3. No product boundary
changed from 8.8. Two scoped calls returned seven note repairs and
three unresolved questions. Keep the first release check below as
a single-run observation. Reproducibility and generalization failed.

[Verified, 16.3 offline language check] [Matched fields on the same nine sheets](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/ocr-nine-sheets/postprocessing/hebrew-comparison.csv).
No Hebrew letters were available in extracted native PDF text spans on these
sheets. Retained Hebrew word coverage in full drawing labels was 57/69 on
Floor 06, 35/45 on Floor 07 and 51/66 on Apartment. Excludes title blocks,
standalone identifiers, numbers and Latin letters. This checks token content
at a location, not RTL order. In the separate title-block check, the six
Latin-prefixed marks matched. All five Hebrew-prefixed marks lost the prefix
already in OCR. Google supplied the digits and a closing bracket instead.
The same excerpt logic applies to all languages. In the reconstructed 7.2
excerpt the two near-duplicate general notes consume the 165-character budget.
The door label starts at position 188 of 336. This is a reproducible selection
loss, not proof of what the model perceived in the image or why it grouped items.

[Verified, Apartment fc48ddc3] The reconstructed 16.3 technical grouping
and Ownership texts match both recorded delivery hashes. The physical
[position map](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/physical-reference/positions.csv)
distinguishes three failure modes.

- 04. The first request listed 7.1 and 7.2 by type only, without their
  crops or the sheet overview. Both were Supporting Evidence. The local
  candidate restores the pivot label in Ownership, where the product list
  is already fixed. The initial request still lacks the label.
- 05 and 06. The technical answer mentions both marks on 8.1 and creates
  one group. In 8.2 the corridor name survived while the bedroom name was
  corrupted. Selected variants SF00528, SF00530 and SF02417 contain no
  letters and are absent from both technical text builds. Removing the
  character limit alone does not reinstate them. An offline contract probe
  found that two groups claiming 8.1 cause conflicting_view in both builds.
  The active technical schema accepts only view IDs. The downstream handoff
  already supports technical regions.
- 08 and 09. The initial plan 11.4 text includes both distinct cabinet names
  and damaged marks. Grouping saw crops of the two 09 elevations B and C.
  Elevation A of 08 was classified as a supporting section 11.1. Ownership
  attached it to the 09 group. The local candidate restores an exterior A
  caption in the initial text. It still omits that crop from grouping.
  Verification issued seven note disputes and no group question.

These are delivery and response observations. Separate any provider effect
of restoring text, rereading labels and changing grouping in future tests.

[Verified, offline eligibility probe] Apartment 7.1 had front_elevation with
detail. Changing only the modifier to empty restores eligibility in the
existing predicate. Apartment 11.1 had section. Floor 07 11.3 and 11.4
had unknown. Changing only those types to front_elevation also admits them
in the predicate. This is a sensitivity test, not a proposed classification.
All four original islands had no comparison pair and no crop in the
technical task. Only Apartment page 11 had an overview among these three
pages. No model outcome was inferred from the predicate.

[Verified, RapidOCR 2.4] Both local PP-OCRv6 Tiny ONNX files matched the
hashes pinned in detection_coordinate_ocr.py. The recognizer's embedded
6,904 entries contain no Hebrew letter code points. Four mathematical
symbols resemble Hebrew letters after compatibility normalization. They do
not provide an alphabet. The decoder adds a space and a blank. Across all
four saved runs, including the Floor 06 repeat, the coordinate OCR channel
completed 54 pages and returned 5,590 readings. Of these, 3,486 contained
letters and none contained Hebrew. Apartment pages 7, 8 and 11 returned
205 readings, 123 with letters and none with Hebrew. These are counts of
outputs, not correct transcriptions. Floor 07 page 2 returned SUITE 7A at
the same position as native PDF text. Apartment page 7 returned 719 at
the location of wall cladding (Mistral SF00485). This number was absent
from that page's final OCR records and dimension inventory. compare_page
admits measurement candidates only from this channel. No OCR routing changed.

[Verified, initial offline candidate] Commit c1d6541 changed the 16.0 no-truncation
rule, ranked text by length and cut each source at 165 characters. The 16.1
pilot changed several factors together and did not validate that number.
Rebuilt Ownership input text from the saved 16.3 readings, source mappings,
dimensions, page metadata, groups and targets. Before the change, all four
text hashes matched the provider delivery receipts. Both conditional
Verification text hashes matched too. Counts below cover distinct source
lines with letter-bearing text in each Ownership request, including repeated
local technical context across runs. They are not counts of OCR errors.

| Run | Text sources | Previously cut | Ownership text characters before / after |
| --- | ---: | ---: | ---: |
| Floor 06 edb9d79a | 54 | 12 | 12,465 / 14,608 |
| Floor 06 dc57100d | 31 | 6 | 7,403 / 8,165 |
| Floor 07 9d707fb7 | 27 | 14 | 8,553 / 11,273 |
| Apartment fc48ddc3 | 38 | 26 | 9,905 / 17,400 |

The candidate preserves all 58 previously shortened lines in full. At 7.2
all 23 eligible readings (336 characters with separators) now reach the
Ownership text, including the pivot door and wall cladding. Both labels
were absent at 165 and 175. Five crops without normalized dimensions had
22 to 68 distinct printed numbers and lost values beyond 20. No sheet hit
the 12-heading cap. The earlier substring and proximity rule suppressed
distinct heading pairs. Identical pairs are still shown once. Changes in
text size do not establish token cost, latency or assembly quality. No new
provider calls or deployment.

[Verified, scope] The two archived Verification inputs contained 25 text
source lines, 12 of which had been shortened. For technical grouping the
Apartment text matched its delivery receipt. The three floor reconstructions
matched the issued targets and focused crop IDs but differed in their
full text hashes. Exclude them from exact before/after claims. For all six
matched Ownership and Verification requests, applying the serialized text
size difference to the recorded capacity checks stayed below the provider
count trigger. Token counts for the candidate remain unknown.

[Verified, full-page follow-up] The owner requested all discussed limits
removed for the next deployment. The local candidate also removed the
upper-quarter and 2 to 100 character tests. Page text is presented as
possible headings. The new regression covers a one-letter label, a long
note and a bottom-of-sheet option label. The four saved rosters retained
their option labels, target IDs and response schemas in offline reconstruction.
Adding horizontal positions for newly included page context increased
Ownership text to 14,953 / 8,270 / 11,633 / 17,610 characters respectively.
The preceding table records the earlier removal of outgoing cuts alone.
The 58-block candidate check and 1,407 offline Detection tests passed.
No provider calls or deployment.

[Verified, initial candidate] The 58-block candidate check against 9178291 passed.
The isolated Detection profile passed 1,406 tests. The standard application
profile passed 4,100 unit tests. Running the standard suite under the 16.3
override is invalid for the legacy compatibility assertions. No live UI
or physical scores were obtained for this candidate.

[Verified, supplementary] [Hebrew-only comparison and Membership excerpts](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/ocr-nine-sheets/postprocessing/apartment-hebrew.md).
Apartment p7/p8/p11 kept 12/13, 17/20 and 22/33 localized Hebrew labels
before and after selection. Nine standalone prefixed marks were evaluated
separately. See the supplement for the stamp transcription corrections,
the 7.2 text selection loss and evidence of marks acknowledged on p8.

[Verified, partial] [Nine-sheet text percentages](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/ocr-nine-sheets/postprocessing/text-fields.csv) and [item transitions](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/ocr-nine-sheets/postprocessing/text-field-items.csv).
Compared with the same frozen fields and scoring rules, localized matches
in retained facts moved from 269/318 to 265/318 for drawing text, 289/327
to 289/327 for titles, and 202/374 to 208/374 elsewhere in the left column.
Page readings agree with all 1,019 statuses. The Floor 06 repeat matches.
A mismatch can be a partial or cross-provider reading. At F9 V095 the two
correct words remain in separate providers. The strict test gives no credit.
Of 31 caption mismatches, 16 concern scale text. Apartment accounts for
15 of 17 incomplete or missing notes. Only 3/50 codes in material legend
cells matched locally, compared with 70/72 on the drawings. A field score
does not establish whether Calculation recovered its meaning.

[Verified, correction to the physical count] [N76B overlay](/Users/qb/Documents/ChatGPT/Costerly/output/pdf/detection-16-3-ocr-n76b.pdf).
On Floor 07 page 11, the rightmost 5 on the top chain is painted twice.
P8 and P89 share the same glyph and exact PDF coordinates, paint sequences
2018 and 2944. Retained SF01042 matches P8. P89 was an artificial miss.
Count 187 visible labels, 39 correct, 113 missing and 35 inside merged
readings. The two chains each have 7 correct out of 81 visible labels.
Preserve the frozen 188-record score for reproducibility. The overlay
excludes only this confirmed duplicate, leaving the other sheets unchanged.

[Verified, partial] [Postprocessing on the same 820 labels](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/ocr-nine-sheets/postprocessing/README.md).
Correct local readings rose from 543 to 657 with native PDF evidence included.
Recovered 82/244 mismatches and 33/33 misses. Lost 1/543, Apartment p7 value 90.
The retained facts and page readings agree at all reference positions.

[Verified, partial, 1 January 2027] [Nine-sheet preselection OCR reference](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/ocr-nine-sheets/README.md).
Use this reference for OCR availability before postprocessing. The preparation
audit below measures later stages. Same four saved 16.3 runs, nine sheets
counted once. At least one engine returned 543/820 localized dimension labels
and 6/7 values embedded in notes. Of the 277 label failures, 152 came from
two N76B dimension chains. Drawing text excluding dimensions reached 269/318,
title blocks 289/327 and other left-column fields 202/374. All 40 main panels
and 18/20 service areas had matching frames. Frame presence does not measure
line fidelity. Archived replay matched all per-location statuses, including the
Floor 06 repeat. No fresh recognition or change to Detection.

[Verified, partial, 1 January 2027] [Owner-requested preparation audit](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-3/preparation/audit.html) and [private evidence with method](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-3/preparation/evidence.zip).
Same four 16.3 runs, no fresh model calls. Floor 06 pages 5, 9 and 13
twice, Floor 07 pages 4, 9 and 11, Apartment pages 7, 8 and 11.
The following counts use each sheet once, taking the first Floor 06 run.
This targeted sample includes known failures. No cross-version uplift inferred.

- Keep storage and traceability. Four byte-identical restored originals.
  708 native text spans matched with their positions, 846 Mistral image
  literals matched before selection, 17 embedded image placements and
  17,635 selected line segments matched. All 5,159 filtered page readings
  survived in cycle facts, 10 originally unlocalized. Another 85 RapidOCR
  observations were added. Including the repeat, 7,555/7,555 transferred.
- Missed the goal for dense or competing readings. 609/770 digits-only PDF
  paint operations in drawing areas had separate equal-position facts.
  149 of the 161 misses were on N76B. 137/144 visually sampled labels
  matched at least one alternative. This is not complete transcription.
  The archived filter replay reproduced all 12 page results. It excluded
  27 facts on the nine sheets, including a three-source agreement on 90.
- Missed the goal for dimensions. Of 514 inventory rows, 435 had an
  independent position and number match and 30 a compatible visual label.
  30 need a duplicate or position check. 19 were false dimensions,
  all unbound. The arithmetic conversion to mm passed. No cost test.
- Missed the goal for interpretation. 38/40 primary reference rectangles
  had at least 90% coverage by one crop. 34/40 had compatible broad types.
  35/40 had any owner. The missing five were on N76B and Apartment 04.
  N33 plan 9.2 preserved the same crop digest, bounds and 100 evidence IDs,
  yet lost 53 dimensions and six incident pairs on the repeated run.
  N41B still had six views and both option headings in both runs.
  Retest the handoff and downstream grouping independently.

[Verified locally] [Saved-input comparisons](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-3/report.md).
Compare the same 8.8 groups and attachments before and after one conditional
verification. Both inputs kept their 13 products, paired section, schedule,
directed instruction and two alternatives. In the first, 19 visual uses
returned to their correct owners. The remaining fragment does not cover
the corner plan. No invented view. In the second, all uses stayed intact.
One boundary question remains per input. Check these separately from
physical coverage. The historical 8.8 responses were reused. Only 9.2 was
fresh in this comparison.

[Verified on frozen inventories] The two additional sets per input bring the
total to six. All six yielded 13 cards. The first inventory scored 12 A
and one provisional B (N33, 27/28 supporting sources). The second scored
13 A. Each kept 38/38 technical views, with no unexpected owners or extras
on the scored map. Five retained questions. In the first repeat a late
shared source in Ownership allowed 9.1 to apply the same alternative proof
to a 14-card draft. The first additional response needed the provisional
marked recipient for N33. No new upstream recognition was evaluated.
The five-document offline controls cover stable
handoff, not fresh product recognition. No production acceptance.

[Verified on staging] [edb9d79a](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-3/report.md#fresh-floor-06).
The same PDF yielded 97 islands and 115 pairs. All 13 cards reached
File Review. The scored 38 technical and 28 supporting depictions survived,
including the corner plan and the schedule. One repeated elevation counts
once. Four provisional roles differ. No change from 8.8 to 9.3 and no
verification call. Discovery held one page 5 association. Naming errors
are tracked separately. One run cannot establish repeatability.

## Detection 16.2 Floor 06 on 1 January 2027

[Verified controls](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-2/report.md) Two fresh pairs of Haiku answers on
fixed e4553e1c input yielded 13 A items, TV 38/38, SE 28/28 and one
correct note. The first ownership trial exposed a textual region for a
visual source. The final schema limits textual fragments to instructions.
Both earlier successful controls preserved every compiled field.
Replay of the staging contradiction retained the proposed groups and
reviewed the disputed source. The other archive stops after technical
groups and only verifies isolation of the disputed option set.

[Staging](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-2/staging/second-run.md) Both inventories scored 69.2% A+B.
The first had two extra cards. The second assigned three title fragments
and split the N31 views into false alternatives.

[Local block 8 candidate](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-2/staging/strong8/report.md) Both reconstructed inputs
yielded 13 cards. The first scored 76.9%, TV 37/38, SE 9/28, ERR 0, EX 0.
The second scored 100%, TV 38/38, SE 28/28, ERR 0, EX 0. First Ownership
stopped after two of 22 targets again. One item question per input.
Physical coverage and contract completion differ. This was the pre-verification local candidate. Fresh recognition and repeatability remain open.

## Detection 16.1 Floor 06 on 1 January 2027

[verified] [Report and per-call receipts](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-1/report.md).
Two paid technical calls using one byte-identical request and two paid
ownership calls using the corresponding confirmed groups. Both matched
the 13-item interpretation with 38 technical views, 28 supporting sources,
one addressed note and 22 context islands. No extras, open questions or
wrong owners. N41B keeps the two alternatives separate without any
cross-option identity edge. See [physical scoring](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-1/score.json).

[verified offline] Both pairs of locked answers passed the application and source
publication path. The four SDK requests matched their paid counterparts. All 116
comparisons, 89 sources and 28 published references were checked.
All 13 File Review payloads contained evidence page references in
each replay. This was an offline data check without a browser.
All 52 independently labelled technical relationships agreed at set
and option level. Only 21 pairs carry independent direct identity proofs.
Other comparisons have separate scope and evidence records. The new
contracts separate physical grouping from the remaining source assignments.

The floor test uses a fixed island and OCR input. Offline controls over
22 inventories of five documents confirm packet and coverage handling
with synthetic decisions. They are ungraded. For the authorized isolated QA
test, record fresh discovery and model calls in the [staging evidence](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-1/staging/).
The fixed-input run alone does not establish a product checkpoint. Do not treat phrasing of the model rationale as measurement
evidence. See [current gaps](TODO.md).

## Detection 16.0 Floor 06 A/C 1 Jan 2027

[verified offline] [11.x prompt, schema and recovery comparison](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/comparison-11/report.md).
11.17 and 11.21 have the same ordinary technical grouping instructions
and coverage fields. On five 11.17 runs of the identical PDF, 0 to 79
technical reference pairs were together after primary grouping and
81 to 84 after recovery. Two much larger 14.13 inputs still produced
only one primary hypothesis each. In revised A, pair_decisions used
97.98% of the response bytes. All 12 multi-view reference sets failed
synthetic connectivity checks with A's verdicts. The N41B options also
expose a separate representation gap. The cause of the model's negative
verdicts has not been isolated. No new calls or checkpoint.

[verified, incomplete comparison] [Revised 8.1 and short IDs, live A/C](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/overview-ids/live/report.md).
A returned HTTP 200 and end_turn with 214,230 input and 8,110 output
tokens in 58.134 s. It passed the schema and all 116 pair IDs, but
rejected every link and returned no items. One review covers four
islands. The other 85 failed 8.8 coverage. Diagnostic A+B 0/13, D 13,
TV 0/38, SE 0/28. C failed with a broken connection after 32.543 s.
No HTTP response, usage or score was available for C. One native
attempt each, no retry, no arm selection and no deployment.

### Short IDs before the live trial

[verified offline] [Short island IDs across the entire request](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/overview-ids/report.md).
Both final A/C requests use identical short IDs on all 89 crop captions
and all 47 rendered labels across 13 Floor 06 sheets. The prior images
matched 0/47. TV Unit matched 4/4 overview labels. Swapping back only
the prior ID sentence and overview JPEGs restored both pre-change hashes
for each document. No model call or deployment. Physical acceptance open.

### Previous wording-only check

[verified offline] [Revised 8.1 prompt, input instructions and results](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/prompt-revision/report.md).
The two final SDK messages match the prior array requests after reversing
only the reviewed text edits. Both schema hashes, Q/X order and endpoints,
media, raw readings, measurements and C observations are unchanged.
422 consumer controls and 21 delivery mutations passed. Offline controls
also covered TV Unit and 22 saved inventories. This is a local candidate.
No fresh generation, physical acceptance or deployment.

### Previous full array requests

[verified, full array trial] [Floor 06 results and standard model traces](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-array-live/report.md).
One owner-authorized call per arm, no retries or deployment. Both reached
end_turn and returned 116/116 distinct issued pairs. Both failed 8.8.
A used 214,069 input and 9,806 output tokens in 71.054 s. All verdicts
were no_direct_link. Each singleton used the long ID still visible in
the page overview. Exact catalog lookup on a copy left 25 source gaps.
C used 218,562 input and 8,122 output tokens in 67.141 s. Four of five
positive links were compatible. Q086 mixed N41B alternatives. C left
30 source gaps. Neither arm attached any supporting evidence.
Diagnostic A+B on 13 items was 0/13 after A's ID lookup and 1/13 in C
(N51, provisional B). No accepted output, arm choice or new checkpoint.

[verified offline] The [paired evidence](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-array-live/pair-review.html) compares nine
decisions to original crops and request fragments. A left criteria
empty for all pairs. C returned nonempty criteria on 52/52 pairs with
observations and 1/64 without. All five positive links were in the
former subset. No causal claim or separate model invocation.

### Earlier array admission control

[verified, 8.2 array] The new pair_decisions array with required pair_id
passed one minimal logged Anthropic request. HTTP 200, 5.367 s,
2,574 input and 32 output tokens. The cap stopped generation.
The exact accepted output_config matches both application SDK requests
in the offline replay. The local schema retains all ID domains.
Python rejects missing, duplicate and foreign IDs before grouping, and
restores issued order by ID for 8.8. All 116 omissions and 116 repeats
were rejected separately. The short live reply cannot establish full
coverage or item accuracy. See [array evidence](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-ac-live.md#decision-array-with-pair_id).

### Earlier keyed controls

[verified, 8.2 diagnostic] The third isolated probe retained Q001 as the
only allowed and required decision, using the previous no-ID-enum schema.
The reconstructed requests differ only in the pair_decisions key count.
Anthropic accepted one record after rejecting 116. One POST, HTTP 200,
2,575 input, 32 output, 3.397 s. The output cap stopped generation.
No 8.8 result, threshold estimate or contract change. See the
[one-key comparison](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-ac-live.md#one-required-pair-control).

[verified, missed the goal] In a second isolated 8.2 check, removing
only island_id and pair_id enumerations reduced the request from 9,907
to 8,544 bytes. The provider rejected the grammar again (HTTP 400,
0.996 s, one request, no retry or usage). All 116 keys stayed
required. Local checks rejected 116 single omissions, an extra key and
foreign IDs at eight positions. No application change or deployment.
See [comparison](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-ac-live.md#id-enum-removal-with-all-116-required-keys).

[verified blocker, 8.2] The subsequent text-only check isolated an
independent schema failure. Anthropic rejected the unchanged A/C
output_config with HTTP 400 invalid_request_error, “The compiled grammar
is too large”. One POST took 0.722 s, no retries, deployment or
usage. The normal runtime trace and private message agree on
req_011Cibejhkao2XYLBD9Cc19K. See the [probe evidence](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-ac-live.md#isolated-schema-check).
This establishes the limit for the full schema. Neither an individual
field nor the exact original rejection messages were isolated.

[verified, missed the goal] On 0b9e049, both literal Membership bodies
matched the SDK captures below. The owner approved exactly two requests
to Anthropic. A returned HTTP 400 in 17.637 s and C in 12.236 s. No
retries, deployment, usage records, model answers or 8.8 grades. No
change to the accepted 14.13 boundary or selection of an A/C winner.
[retest] The local runner bypassed the application diagnostics. Two
simulated 400 controls through the adapter now retain the nested error
and preserve the outbound bytes. The cause of the actual HTTP errors
remains unverified. See the [experiment report](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-ac-live.md).

## Detection 16.0 | Local Membership application replay | 1 Jan 2027

[verified offline] The candidate on codex/detection-16-0 uses the 15.4 application
at ed5fcc3 and the accepted 14.13 responsibilities through 7.10. Set
COSTERLY_DETECTION_VERSION=16.0. COSTERLY_MEMBERSHIP_VARIANT selects A
(default) or C. Both use one primary Haiku request at low effort.
Neither the old Python grouping nor a focused resolution pass runs.
Historical 15.x controls are still needed for saved-response comparison.

The saved e4553e1c inventory, OCR and page sources went through ordinary
Membership, the final SDK stream request, a local mock response, 8.8 and
the Registry adapter. Both arms kept 90 Q, 26 X in order, 89 islands,
42 outside the queue, 989 measurements, 89 crops and 13 overviews.
The official prompt and schema digests match the approved exports.
The entry point removed a conflicting 15.x fingerprint instruction that
invited measurement IDs in refs. This reduced each body by 50 bytes.
No other common payload change was needed. The C observation suffix
covers 52 pairs, including D 12, M 48, G 11 and S 4 with overlap.

| Local estimate | A | C |
| --- | ---: | ---: |
| SDK stream bytes | 15,937,860 | 15,945,502 |
| Estimated input tokens | 218,788 | 222,227 |
| Reserved output tokens | 22,816 | 22,816 |

[verified offline] Keep the literal delivery path. Eighteen deliberate
changes to the outgoing envelope were rejected. The synthetic N33 control
preserved two technical views, three directed renders and two unqueued
uses. All other exclusions in this fixture are deliberately artificial.
The 305 consumer checks include each single pair and source omission.
Separate Registry controls preserve split technical regions, misleading
labels, a second disputed use and shared references.

[verified offline] The small TV Unit SDK control (f9692fb4) passed in A
and C with 13 islands, 6 comparisons and 17 measurements. A synthetic
answer retained one item with three technical views, three supporting
uses and one note. Both calls were intercepted locally. The request
estimates were 18,484 and 18,672 tokens. Neither is an actual usage count.
The 22 archived rosters cover five different documents. Rebuilding the
inputs in both variants preserved 1,037 source islands, 172 independent
notes, 1,410 pairs and 10,778 measurements across those snapshots.
Each roster rejected a missing source and a missing comparison. These
are input and output checks. Repeated documents are not independent
observations of product quality.

[retest] The 15.4 failure included missing task responses and missing
directions. The 16.0 protocol rejects such replies but actual Haiku
completion, physical accuracy, cost, latency and repeatability are
unknown. No provider call, token count request or deployment.
Retain the 13/14-item physical reference below. Use one N41B set and
keep alternative designs separate. No A+B score from controls.
See [local evidence](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/application-checks.json).

## Detection 16 A/C contract | Floor 06 e4553e1c | 1 Jan 2027

[verified offline] See the [approved 8.1 and 8.2 contract, two-way audit and limits](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/report.md).
With the actual draft and short references, estimated input is 218,811
tokens for A and 222,250 for C. These estimates supersede the provisional
allowance below for these two arms. The 3,439-token difference is the
observation suffix for 52 pairs. Local SDK serialization and synthetic
output checks passed. These were draft estimates before application integration.
The owner approved the shared prompt and schema on 1 Jan 2027.
The [physical scoring reference](/Users/qb/Documents/ChatGPT/Costerly/benchmarks/detection/membership-8/detection-16-ac/floor06-physical-review.md) records the owner decision to accept 13 or 14 items depending on N26. Each other item sheet contributes one. The owner approved 1 set for N41B across the two alternative designs. Evidence grades remain provisional.

## Membership input budget | Floor 06 e4553e1c | proposed Detection 16 comparison

[verified locally] Replayed the unfiltered 7.10 queue from the saved Floor
06 inventory. ID order, endpoints, measurements, crop sizes and evidence
for all four criteria matched the saved record. Version 15.3 previously
resolved 26 pairs locally and issued 90 to Haiku. Each proposed input has
90 Q and 26 X, in order. It preserves all 99 earlier images byte for byte
and restores three crops, for 89 islands and 13 page overviews. All 989
measurements for 52 islands, OCR, page and document context, Type, Role,
bounds and the inventory are common. No routing labels, fixed groups,
ownership decisions or supplementary pair rankings are included.

| Scenario | Data estimate | Input including allowance |
| --- | ---: | ---: |
| A. Queue with ID and endpoints | 213,983 | 220,231 |
| B. A plus documentary, geometric and structural observations | 214,665 | 220,913 |
| C. B plus corresponding measurement IDs | 219,277 | 225,526 |
| D. C plus the 7.5 score field for each pair | 220,059 | 226,307 |

Use measure_membership_input on the serialized data. There are 114,575
image patches. The text worklist adds about 2,695 tokens. B has observations
for 23 pairs. C has 52, including 48 with measured correspondences. Compare
A and C first. B isolates the effect of adding dimension matches to the
other observations. D isolates score visibility against C. The worklist
itself is constant, so none of these arms tests candidate selection.

The common allowance of about 6,250 tokens uses the serialized size of
the earlier contract-low prompt and output configuration. The 16 contract
is undecided. The same estimator gave 225,998 and 219,535 on the two
archived requests with actual 225,220 and 218,618 input tokens. This
calibration does not guarantee the same error on new inputs. No generation,
provider token count, quality test or elapsed time measurement for 16.

## Short island references | Floor 06 e4553e1c

[verified offline, sizing only] The proposed "page.view" string aliases
round-tripped 89 island IDs, the endpoints and order of all 116 Q/X
pairs and 989 scoped measurement IDs. Numeric and foreign keys failed
the lookup. No OCR literal contained a previous full island ID. Replacing
the island references in the archived sizing inputs and image captions,
with the same prompt/schema size allowance, reduces A from 220,231 to
215,934 (868 references) and C from 225,526 to 219,383 (1,241 references).
Use typed mappings in the adapter. Never search free text for decimal
numbers to expand as IDs. This probe did not change the adapter or
measure billable usage, output accuracy or latency.

## Membership response sizing | Floor 06 | proposed Detection 16 comparison

[offline estimate] In the two contract-low replies for e4553e1c,
pair_decisions took 72.33% and 74.66% of compact JSON characters.
Each of the 90 returned pairs had one observation, averaging 94 and
135 characters respectively. The calls returned 13,246 and 14,816
tokens in 56.554 and 62.715 seconds. Neither passed the 8.8 gate.

Size the same 116 pair slots for both input arms. Reuse actual statement
lengths for the 90 and the positive observation average for the 26
previously local rows. Allow 13 item slots, 39 technical IDs, 28 supporting
and note IDs, three additional shared uses, 22 exclusions and three open
questions for sizing only. These are not proposed physical assignments.
The item and exception sections account for 3.7–4.6k output tokens.

| Output shape | Estimated total output | Estimated model call |
| --- | ---: | ---: |
| One full observation for each pair | 15.7–18.7k | 60–75 s |
| 139 observations across the 116 pairs | 17.3–20.7k | 65–81 s |
| Two full observations per pair | 23.7–28.9k | 85–107 s |
| Keyed verdict, criterion codes, one 48–72 character basis and refs per pair | 9.9–12.1k | 41–54 s |

139 is an illustrative workload. It uses one explanation per pair and
23 extra observations based on overlaps in the archived Python evidence.
The future model may find different evidence. A verdict map alone costs
about 1.1k tokens and does not show what was compared. In the earlier
e4553e1c incident, 85 of 90 model decisions were insufficient_evidence.
Retain a short factual basis even for a neutral finding in the proposed
compact arm. Only 8.8 coverage and repeated physical grading can establish
whether the concise version preserves useful distinctions.

Projected compact JSON length at 0.442–0.450 tokens per character,
calibrated from the two replies and 70575545. Assume 3.15 seconds per
1,000 output tokens after the first token from 70575545 and 10–16 seconds
of fixed time including residual overhead in the two historical calls.
These are scenarios and not measured Detection 16 times or bounds.

## Membership coverage before A and C | Floor 06 e4553e1c

[verified locally] The 116 unique Q/X pairs touch 47 of 89 islands.
All 39 Product View islands and eight Supporting Evidence islands occur
in the queue. The 42 remaining islands include 20 Supporting Evidence
islands (13 sections, three text notes, two material samples and two
specification tables) and 22 Document Context islands. Six documentary
relations are preserved outside Q/X in the local evidence record.
Require explicit accounting beyond the pair list without adding pairs.

Of the 116 comparisons, 88 are between product views, 24 between a
product view and a supporting source, and four between supporting images.
Q014 is a render and photograph. Q061 to Q063 compare renders. A shared
subject on images cannot merge the technical owners. The archived pair
controls label 28 compatible and 24 incompatible pairs, leaving 64
ungraded. The floor-06 provisional geometry reference explicitly excludes
Membership. Final item grading requires the physical item mapping.

[verified locally, synthetic label changes] Rebuilt the 90 same-sheet
comparisons for e4553e1c with finalize_detection_same_page_membership_queue.
The endpoints matched the archived Q set. Changing only Role from Product
View to Supporting Evidence for one island at a time removed comparisons
in 38 of 39 trials (zero to seven fewer pairs). Either Q043 endpoint
lost seven pairs including Q043. Switching only Type from front_elevation
to side_elevation on either endpoint preserved the same Q set. Changing
only Type to section for each of the eight supporting renders or photos
removed two to six comparisons per trial. The mutations were in memory.
This tests sensitivity of local selection, not actual classification
accuracy, cross-sheet selection or recovery by the model.

## Detection 15.4 | Floor 06 70575545 | pre-assembly audit

[verified, incomplete] The failed response contained 85 comparison facts.
All 15 pages match the 11.17 checkpoint PDF by SHA256. The archived key
has 13 groups and 101 unordered pairs across 54 views. The failure payload
omitted full boxes. A semantic crosswalk provisionally locates 52 views.
Composite 004 and unanswered 055 leave eight expected pairs unresolved.
Do not compare these counts as a final registry score.

Of the 101, 14 direct pair decisions were local, 33 were sent to Haiku
(17 correspondences and 16 differences), 46 mapped pairs were outside
the direct queue, and eight lacked a mapped endpoint. All 22 graded
cross-sheet comparisons reported differences. Three further positive
observations address the shared photo outside the key. Of 21 in-key
SOURCE witness pairs one repeats a positive and three overlap differences.
Those witnesses do not assign ownership. Nine of 17 positives span the
two separately labelled options on sheet 13. An isolated replay rejected
five by partition and four for lack of independent registered patterns.
Keep the historical card and the physical alternative scopes separate.

[verified, timing only] The saved 70575545 registry records 16.662 s for
Membership evidence extraction and 6.578 s for evaluation before Haiku.
Request planning took 0.243 s. The model call took 68.448 s including
10.110 s to first token and 58.338 s thereafter. These sections exclude
upstream Detection and do not measure a completed assembly.

The request included 92 crops, 13 overviews, 4,905 OCR rows and 990
measurements. The wire estimate was 115,397 visual patches and 112,077
non-image tokens (249,058 UTF-8 bytes), or 227,474 total. Provider usage
was 225,310 input and 18,517 output tokens. The response covered 85 pair
comparisons out of 104 issued pairs, with 19 handled locally. Comparison
records alone occupied 22,495 of 41,108 characters of compact reply JSON.
This share does not measure output tokens or predict time savings.

[retest] Local keyed contract with one indexed use per directed comparison.
The failed reply has 32 absent directions after shape-only conversion.
Structural control coverage is separate from model quality. Fresh inference
and full published groups remain unverified. See the integration-15.4
folder, reference101, queue104, islands92 and contract-70575545.

## Detection 15.4 | Observation contract and Python assembly

[verified offline, retest live] Compare against 15.3 staging (03e02b6)
and the four observation and ownership trials. Keep the single-request
model interface, Python graph and single directed use per owner. Across
22 intercepted SDK requests the original inventory, selected crops,
overviews, measurements, open endpoints and order match their controls.
1,410 total pairs, 1,145 open. The legacy synthetic and experiment
controls passed in groups of 40, 39, 33 and 41. These are distinct
from the new application tests.

Floor 06 e4553e1c uses 90 open comparisons, 11 SOLO and 36 SOURCE
tasks, 86 crops and 13 overviews. Six printed calls appear once each.
The stored 15.3 answers were projected to the observation schema without
repairing missing answers. The integrated assembly reproduces 116/116
pairs, 28/28 known compatible and 0/24 known incompatible joined, the
two sheet 7 links, the N33 corner and schedule, N27 instruction and
four additional source uses. 64 pairs have no independent grade.
The front counter remains a specific question alongside a retained rear
shelf use. Status coverage remains 85/89 and 88/89. Both fail 8.8.
The first candidate 71bfeb8 assumed every single-view proof had numeric
extents. The addressed projection proof instead supplies a reference.
A second control found an ownership assignment changing the original
SOLO task slot. Keep task IDs independent of dispositions. An untyped
legacy OCR row cannot supply dimension proof. Across all 22 inputs
with neutral observations, all 1,410 pairs were accounted for and
removing one answer always blocked publication, with typed and untyped
OCR fixtures. These are integrity checks, without owner quality claims.
Retest fresh responses, timing and repeatability before accepting.
See benchmarks/detection/membership-8/schema-8.2/integration-15.4/.

## Membership 8.2 | Ownership experiment 4 on e4553e1c

[verified offline, partial, retest] Four of five expected uses on both
archived replies. Three complete sources and one confirmed region of
3.3. The front counter was still unresolved in that experiment. No false
new uses or technical merges observed. Pair coverage stayed at 116/116,
28/28 compatible linked and 0/24 incompatible linked. Status counts
rose from 81 to 85 and 84 to 88 of 89. Both 8.8 attempts still fail.
All 41 checks passed. No live call, runtime change or deployment. See
benchmarks/detection/membership-8/schema-8.2/observations-8.2/ownership-4/report.md.

## Membership 8.2 | Ownership experiment 3 on e4553e1c

[verified offline, partial, retest] The corner probe linked Q054 and
settled three pending views including their plan. Five directed uses
matched the provisional drawing review in each archived reply. N33
received three renders and one schedule. N27 owns the local instruction
that cites N33 as a design example. No duplicates or observed wrong
new uses. Pair coverage stayed at 116/116 with 28/28 compatible and
0/24 incompatible linked. Both 8.8 gates still fail, 81/89 and
84/89 settled with zero pending. All 33 controls passed. Two seeds
yielded identical results. Single-document Python evidence only.
No live call or deployment. See
benchmarks/detection/membership-8/schema-8.2/observations-8.2/ownership-3/report.md.

## Membership 8.2 | Ownership experiment 2 on e4553e1c

[verified offline, partial, retest] The saved replies with and without
pair hints recovered 4 and 5 new owner uses respectively. The second
also recovered three document dispositions. No wrong new use was
observed across seven distinct uses in a provisional single-document
review. Technical edges were unchanged, 116/116 pairs accounted for,
28/28 compatible and 0/24 incompatible linked. 8.8 still failed at
73 settled, 3 pending and 13 missing versus 76, 3 and 10. Five gaps
in each depend on the disputed N33 scope. All 39 controls passed.
New provider calls and deployments were zero. See
benchmarks/detection/membership-8/schema-8.2/observations-8.2/ownership-2/report.md.

## Membership 8.2 observation schema | first offline replay of e4553e1c

[verified, partial, retest] Both saved replies on the same Floor 06
case were converted without taking verdicts or island statuses as proof.
Both provisional graphs reached 28/28 compatible (27 direct), 0/24
incompatible and 116/116 pairs. Q043 and Q050 were direct. The same
technical graph survived masking pair text. Of 64 ungraded comparisons,
22 and 28 were linked. Assigned sources rose from 10 to 12 of 36 across
the two versions, with 11 and 14 distinct uses. The three actual review
cases were unchanged. Neither passed 8.8. Settled counts were 69 and 68
of 89 with 17 and 18 missing source dispositions. Both also failed strict
task checks. All 40 synthetic checks passed. No provider call or release.
See benchmarks/detection/membership-8/schema-8.2/observations-8.2/report.md.

## Detection 15.3 · e4553e1c · Membership without pair scores and dimensional hints

[verified, partial, retest] One new approved low-effort Haiku call on
the reconstructed Floor 06 case at c244194. The HTTP envelope retained
all 99 images, OCR, Fingerprint, system prompt, schema and 90 issued
tasks. Removed numeric comparisons across all 90 rows and dimensional
projection summaries. No retries, deployment or product changes.
All four criteria appeared. Q043 and Q050 connected directly. The
provisional graph rose from 23/28 to 25/28 compatible, still 0/24
incompatible. Seven other new direct relations are ungraded. No
cross-sheet positives. The resolver and ordinary adapter both failed
8.8 at 114/116 comparisons, 59/89 statuses and zero pending. Nineteen
previously Unrelated sources lost a disposition and two previously
missing end views gained one. Source decisions remain inconsistent
with pair decisions. See benchmarks/detection/membership-8/schema-8.2/
validation-8.2/integration-15.3/observations-e4553e1c/contract-low/
no-pair-hints/report.md.

## Detection 15.3 · e4553e1c · end-to-end Membership diagnosis

[verified offline] The archived low-effort request and reply at
c244194 match their receipts. All 90 OPEN rows have both endpoint
crops and a first observation. The reply passes its own JSON Schema.
The adapter and resolver agree on 116 answered pairs, 76 of 89
statuses, zero pending, zero additional accepted links and no Registry.

The presence of matched values or registered intervals predicts
90/90 first criteria, 89/90 in earlier B with the same task rows.
Neither reply proposes a link on any of 64 pairs without registered
intervals, including all 28 render or photograph comparisons.
The latest reply gives zero second observations for eight combined
verdicts. It marks every section, render and photograph Unrelated.
This is an association on one case. Effort, order and volume are
not isolated. There is no basis for declaring 64 missing links.

Six scoped documentary pointers remain outside the owner worklist
as explicit directed facts. A matching PDF label becomes sheet_number
without heading verification on 13 stamps. Reconciliation runs zero
times because of prior errors. Changing only Q043 and Q050 verdicts to
same_item_group in memory attaches both without changing observations.
This identifies the decision boundary. All isolation cases still fail
8.8. No paid call, integration, acceptance or deployment. See
benchmarks/detection/membership-8/schema-8.2/validation-8.2/
integration-15.3/observations-e4553e1c/contract-low/diagnosis/report.md.

## Detection 15.3 · e4553e1c · offline facts and Python decisions

[verified offline] The owner requested a decision replay on the last
unchanged Haiku reply. At c244194 the raw answer reproduced 76/89.
No new call, integration or deployment. Preserve the 8.8 failure.

Of 14 positive proposals, five survived with two directions corrected.
Two were redundant, four crossed partitions and three lacked identity
proof. Q043 and Q050 attached through independent registered spans
and a single aligned existing group. Q029 gained an established owner.
All 26 prior decisions survived. The same eight additions resulted
with the model comparison text masked. The physical key moved from
23/28 to 28/28 compatible and stayed at 0/24 incompatible in the
provisional graph. Three new direct relations remain ungraded.

The gate counted 116 comparisons throughout. Python pair decisions
with the original island rows settled 83/89. Python pair and SOLO
decisions with original SOURCE rows settled 85/89 with two pending,
two invalid owners and one extra ID. With all provider decisions
removed, conservative Python evidence settled 69/89, with three
pending and 17 SOURCE gaps. Never equate a missing owner with
Unrelated. The replay and negative controls are in benchmarks/detection/
membership-8/schema-8.2/validation-8.2/integration-15.3/
observations-e4553e1c/contract-low/facts/report.md.

## Detection 15.3 · e4553e1c · integrated observation contract

[verified] Delivery passed. Live Membership failed 8.8. Keep the request
checks and reject product acceptance. This is a local candidate based on
d2a7423. No retry or deployment.

The provider received the approved B/C system text and schema with the
ordered SOLO and SOURCE lists, literal keys and low effort. The only
change in the evidence text relative to d2a7423 corrected the obsolete
measurement citation instruction. The same reconstructed reading set,
86 crops, 13 overviews, 965 values, 90 OPEN comparisons and 26 Python
decisions were used. The actual outgoing HTTP body matched the local
capture including the stream flag. The historical staging body cannot
be reconstructed byte for byte.

[verified offline] 55 blocks, 1,264 tests and three gate tests passed.
On 22 persisted inputs, controlled decisions in the new format preserved
147 item groups, 103 directed uses and all 1,410 pair records. Explicit
Member can retain a third projection with an independent registered
proof. The resolver rejected every individual omission from the 90,
11 and 36 tasks on e4553e1c, and the saved old and incomplete responses.

[verified live] A single Haiku 5.5 call used 225,220 input and 13,246 output
tokens in 56.554 seconds and finished with end_turn. The JSON schema
passed. Each of 90 pair observations named both endpoints. All 11 SOLO and
36 SOURCE IDs returned, plus a forbidden SOURCE for FIXED sheet-12-view-2.
All eight same_item_combined decisions lacked a second criterion. Four
also crossed known partitions. Three directed uses lacked valid anchors,
one identity claim conflicted with a fixed source and two group claims
were already connected. Q043 and Q050 both reported the matching 600 and
700 mm values and returned no_direct_link. The partial graph retained
the same 23/28 compatible and 0/24 incompatible connections as before.
The 64 ungraded comparisons carry no quality verdict.

The direct resolver and ordinary adapter agreed on the unchanged reply.
116/116 answered is a coverage count. Only the 26 prior Python links
survived. 76/89 statuses, no pending review, no Registry. The shared
answer grammar enforces required fields. Python separately rejects
unsupported decisions, wrong IDs, duplicate owners and missing tasks.
See benchmarks/detection/membership-8/schema-8.2/validation-8.2/
integration-15.3/observations-e4553e1c/contract-low/report.md.

## Detection 15.3 · e4553e1c · one live low-effort check on d2a7423

[verified] The outbound request matched the checked local envelope at
the HTTP boundary. Haiku 5.5 returned end_turn in 30.821 seconds with
226,445 input and 3,508 output tokens. No retry or deployment.
The schema passed with 90/90 distinct OPEN IDs. All 84 COMPARE rows
returned insufficient_evidence without observations, including Q043
and Q050. No model link survived. The saved answer failed the ordinary
8.8 adapter identically to the direct resolver. Q029 lacked an explanation,
Q066 lacked an established group and three directed uses were invalid.
115/116 pairs, 42/89 statuses, zero pending. All 11 SOLO and 36 SOURCE
dispositions were missing. Registry did not run. Keep delivery checks,
reject Membership acceptance. See live-low.json and live-low-pairs.csv
in observations-e4553e1c. No inference about other effort levels.

## Detection 15.3 · Membership delivery · local candidate

[verified] The 15.1, 15.2 and 15.3 Floor 06 staging audits recorded
10, 10 and 8 Supporting Evidence renders or photographs labeled Object View.
Comparison eligibility overrode the catalog Role in 8.1. Reconstructed
requests also restricted page context to fixed relationships and placed all
overviews before all crops. Source captures retained the original roles.
Rebuilt JPEGs differed in size. Historical full-body identity is unproven.

[verified offline] The candidate binds each caption and JPEG to the issued
catalog, groups visuals by page, admits open tasks in the overview caption
and checks the transformed envelope before counting or streaming. It keeps
receipts on empty and truncated replies. The Membership prompt file, schema,
effort, routing and decision rules are unchanged.

An isolated SDK transport verified 22 frozen inputs with rebuilt media and
three Floor 06 incident replays. Every selected image and all 1,395 OPEN
comparisons matched the plan. Python handled the other 333. On e4553e1c
the unchanged evidence text and 99 images included both sheet 7 endpoints
for Q043 and Q050 and their four measurement references per comparison.
The local gate checked 55 blocks, 1,247 offline tests and three gate tests.

[retest] Before the repair, two authorized calls tested different inputs.
B missed two island IDs. C exhausted its output budget without text.
Neither specified the low effort setting used on staging. No causal
comparison with staging or acceptance of live Membership is justified.
The owner asked to defer effort testing. No deployment.
Local evidence under benchmarks/detection/
membership-8/schema-8.2/validation-8.2/integration-15.3/observations-e4553e1c/
includes report.md, mechanics.json, verified-islands.csv and verified-pairs.csv.

## Detection 15.3 · Floor 06 e4553e1c · staging acceptance failed

[verified] The 03e02b6 archive reproduced the 8.8 failure offline.
One primary Haiku response covered all 90 requested pair IDs and 11
conditional SOLO actions. The 84 COMPARE rows returned no observations.
Five VERIFY confirmations referenced Python proofs. Q029 declined a
proposed use without evidence. Missing SOURCE decisions affected 36
islands, including five note IDs. All 36 had delivered crops. The gate
accepted 115/116 pair rows and 52/89 statuses. Registry was blocked.
The model call used 226,205 input tokens and 3,921 output tokens in
17.024 seconds. The rebuilt request differed by 752 bytes. The schema,
routing, decisions and coverage matched.

[verified, partial graph] After reviewing two oversized sheet 7 boxes
against the provisional reference, Python connected 23/28 compatible
pairs. Three confirmations on sheet 11 brought this to 26/28. None
of 24 incompatible pairs connected. 64 pairs remain ungraded. Q043 and
Q050 were missed. This does not measure final item or ownership quality.

[verified offline] 44 mutations of the saved response exposed gaps in
review accounting, identity validation, source handling and evidence
requirements. Adding 84 review questions to one artificial control
passed while its four pending islands remained unchanged. The local
identity path rejected both sheet 7 dimension-only proofs. Separately,
each of five unsupported synthetic identity assertions crossed a marked
partition and passed 8.8. These are validator tests, not model outcomes.

Verdict. Keep evidence selection for retest. Reject live Membership
acceptance. No new release or model request in the audit.
Local evidence under benchmarks/detection/
membership-8/schema-8.2/validation-8.2/integration-15.3/incident-e4553e1c/
includes membership-audit.md, pairs.csv, islands.csv and checks.json.

## Detection 15.3 · isolated staging candidate · 31 December 2026

[verified offline] Starting from 7340840, the application matched the
guarded experiment on 22 controls and incident 8f1692b5 for the selected
crop IDs, OCR arrays, measurements, projection sets, task partition and
open queue. For the controls, 1,410 comparisons, 865 final statuses,
172 pending islands, groups and distinct source uses matched the baseline.
The inputs cover repeated runs of several documents. Scripted note and
status replies test the contract and do not establish prediction quality.

[verified offline] On 8f1692b5 the rebuilt request had 84 island images,
13 overviews, 4,045 OCR positions and 917 measurements. The local routing
preserved 19 comparisons, leaving 75 OPEN pairs. The inventory held
21 FIXED, 14 CONTEXT, 12 SOLO and 40 SOURCE. The stored incomplete answer
still failed. With explicit scripted decisions the ordinary adapter
reached Registry on one primary call with 94 pairs, 84 statuses and
three pending islands. All 127 single-row omissions failed 8.8.
The earlier experiments estimated roughly 226k input tokens for this
request. Obtain measured usage, response completeness, item quality,
audit read-back and File Review from new owner runs before acceptance.

[Evidence selection](../agents/membership_delivery.py) · [Contract checks](../tests/test_membership_delivery.py)

## Membership 8.2 · required IDs after 15.2 · provider rejection

[verified] Live acceptance remains blocked. Floor 06 8f1692b5 on
7340840 stopped before File Review. 19 local decisions and 75 Haiku
verdicts covered the full queue. Zero of 66 OPEN conditional actions
arrived. Six OPEN views gained Member through comparisons. That left
60 of 87 islands without status and three missing note records. All
three were part of that inventory. The restored archive reproduced the
failure before reconciliation C.

The local live trial reused the source PDF, archived islands, evidence,
OCR and worklists. Recreated image payloads differed by 798 bytes.
The API rejected individual and grouped ID keys with HTTP 400 before
generation. Ordered letters with separate evidence passed the schema
but failed 8.8. Haiku gave all 75 comparisons insufficient_evidence
without explaining Q018 or Q050, and returned 66 conditional standalone
choices with a single reason about lettering. The adapter accepted
92/94 comparisons and 21/87 statuses. Reject this design.

The next local candidate requires the original literal IDs in the two
record fields. Island actions contain their own reasons. Proofs are
bound to exact pair IDs. The 22 controls and both stored 15.1 responses
retained their edges, owners and disposition results. Each omitted ID,
duplicate substitution, unknown ID and absent island reason was rejected
on the 8f1692b5 worklists. This establishes local behavior only.

[verified] The additional one-shot Haiku 5.5 test on 8f1692b5 used the
same messages, including the 100 images and OCR. The exact candidate
request matched the offline digest. The provider returned HTTP 400,
"Schema is too complex.", after 17.236 s. Reject the literal-pattern
candidate. No inference result, 8.8 measurement, retry or deployment.
The previous 92/94 and 21/87 figures apply only to the ordered codes.
See the private membership-8/schema-8.2/validation-8.2/required-ids/ report.

## Detection 15.2 · isolated staging candidate · 31 December 2026

[verified] Offline integration reproduced the agreed routing B, neighborhood
and projection rules and ownership C. Base ee4c2f0 failed on valid island
accounting. The new prompt and fixed schema separate the original Python
inventory from the provider's open work. The four criteria run once.
Python derives Member. When an unassigned view cannot stand alone, a
concrete exclusion is distinct from absence of sufficient evidence.
Shared marks and projections may explain a count question without joining
the addressed items.

The 22 adverse controls matched the approved groups, edges, directed
uses, final statuses and pending IDs. Python answered 265 of 1,410
comparisons, leaving 1,145 open. The combined results retained 147 groups,
15 solo placements, 103 distinct source uses, 865 settled and 172 pending
islands. All passed 8.8. Only five were fully settled. The 73 questions
include scripted refusals across reconstructed inventories. They are not
a forecast. The reference key retained 226/243 positives with 0/323
negative joins. Fifteen links await an owner and two were already missing.
Additional positive uses concentrate on repeated Floor 06 drawings.

Two archived answers projected onto the new Floor 06 worklist produced
the same result in local adapter tests. Of 108 comparisons, Python handled
23 and 85 stayed open. The request asked for 61 conditional actions across
87 original IDs. Verify the three recovered solo views on sheets 3, 10
and 14, the sheet 4 count question, 15 groups and 13 distinct source uses.
Both runs kept 85 settled and two pending IDs. TV Unit kept one object,
one attached render, six comparisons, 13 settled IDs and five uses.
Archive round trips used simulated storage and database clients.

Retest on isolated staging with fresh provider responses. Check actual
items and source coverage against drawings and accepted 14.13, full
accounting against 15.1, one primary call, live archive retrieval, File
Review and time per file. Counts above apply to the frozen inventories.
No live quality or latency claim follows from replay. Private evidence
is in membership-8/schema-8.2/validation-8.2/integration-15.2.

## Membership 8.1 and 8.2 · local candidate after 15.1 · 31 December 2026

[verified] Keep the controlled handoff for further testing. No release.
The original Floor 06 response yielded 46/87 valid statuses after all
108 comparisons. The two literal-key variants exceeded the provider
grammar budget. The intermediate fixed schema returned all 87 island
rows but yielded 81 valid statuses. Automatic review blocked the next
request. The owner then authorized three new requests.

[verified] The final conditional schema passed structural validation
on all three provider replies. All three failed 8.8 in the local
adapter. On the same reconstructed Floor 06 input, the two replies
agreed on 106/108 verdicts. Q046 and Q050 changed. Six and four VERIFY
rejections respectively had no evidence. Both assigned sources to
unestablished owners on sheet 6. Both had 86/87 valid statuses.
TV Unit had 6/6 comparisons and 13/13 statuses but duplicated its
render assignment to the same anchor. A single offline removal of the
duplicate preserved Q004 and produced one object. No model retries or
deployment. See validation-8.2/final-three.json beside the report below.

The four criteria and proposed assembly matched the frozen experiments
on 22 inventories from five PDFs, 1,410 comparisons per mode. With
explicit scripted confirmations, 241/243 labeled positives and zero
of 323 negatives were connected, or 201/243 and zero of 323 without
vector evidence. There are 844 ungraded pairs. The existing two native
misses concern sheet 3 plan pairs. Reordered decisions preserved the
result. Scripted refusals did not create links. The additional f7297302
case covered 108/108 comparisons and 87/87 islands under controlled
responses. Six directed assignments resolved to three distinct uses.
All 253 injected faults stopped. The 521 synthetic controls and 16
status scenarios reproduced the frozen outputs, including known misses.

The component, Registry and simulated audit path passed on all 23
inventories. Four full adapter replays used one scripted request each.
The negative adapter controls blocked missing actions and truncation.
The browser processing fixture is separate from live File Review.
See membership-8/schema-8.2/validation-8.2/report.md in the private
benchmark workspace for measurements and remaining acceptance checks.

## Detection 15.1 · isolated staging verification · 31 December 2026

The approved candidate combines the three local changes below on top of
4ff68003. The baseline for the performance comparison is the unoptimized
integration. For product quality also use the accepted 14.13 checkpoint.
On Floor 06 and TV Unit, check that every issued pair and island is
accounted for, compare decisions to the four local criteria and inspect
the actual groups and directed owners. Verify a single primary request,
the private archive, matching SQL receipt, File Review and elapsed time
per file. Do not infer fresh recognition quality from scripted answers.

## Detection 15.0 · Membership performance experiment · 31 December 2026

[verified locally] Keep the optimization candidate. The comparison used
the integrated local four-criterion route as its baseline. The earlier
41.54 s and 55.41 s observations included concurrent local activity.
Most of that time was page preparation. The measured share attributable
to concurrent activity is unknown. There was no deployment.

| Per-inventory median in seconds | Before | After |
| --- | ---: | ---: |
| Floor 06 with native observations (8) | 25.91 | 12.02 |
| Floor 06 with paths and triples removed (8) | 21.44 | 19.50 |
| Apartment with native observations (7) | 9.09 | 3.88 |
| HSL 07 with native observations (1) | 21.79 | 13.45 |
| TV Unit with native observations (5) | 0.55 | 0.55 |
| Adda with native observations (1) | 0.75 | 0.39 |

Timing covers fresh page observations, provisional grouping and its
four criteria. It excludes upstream recognition, the provider and storage.
On eight native Floor 06 inventories extra renders fell from 104 to 21
and PDF drawing reads from 104 to 8. The bounded cache still decodes
some OCR frames again. The HSL 07 bitmap path varied across three samples
(15.20, 18.43, 17.32 s). Retest symbol tracing before claiming a bitmap speedup.

The original raster alone lost the 20 mm ruler on sheet 4. The first
selective variant also changed evidence order in the Apartment and missed
an HSL 07 chain of 1,280 mm. Keep calibrated rasters for unresolved
aligned labels, repeated views with pixel measurements and bitmap input.
The final candidate matched all 1,410 ordered pair records, evidence,
ownership and graphs per mode across 22 inventories. All 521 controls
reproduced prior outputs. Verification used scripted responses only.
See membership-8/input-8.1/joint-membership/optimization/report.md.

## Detection 15.0 · local Membership integration · 31 December 2026

[verified locally] The candidate adds the four localized criteria and
the provisional assembly before the single 8.1 request. The 8.2 response
contract is unchanged. Every issued pair still requires a verdict.
The deployed 4ff68003 run below predates this change.

| Frozen comparison | Native | Paths and projection triples removed |
| --- | ---: | ---: |
| Pair decisions matching the experiment | 1,410/1,410 | 1,410/1,410 |
| Compatible links recovered | 241/243 | 201/243 |
| Connections among labeled incompatible pairs | 0/323 | 0/323 |
| Ungraded connected pairs | 243/844 | 226/844 |
| Target links on Floor 06 sheet 7 | 4/4 | 4/4 |

The 22 inventories cover five documents. Four native sheet 8 cases
show intermediate contact shifts up to 5.20 px when using the original
RGB raster. All pair decisions and directed owners were preserved.
The two native misses concern shared layouts on Floor 06 sheet 3.
All synthetic suites reproduced the experiments, including their
limitations. Two formerly joined copies and their positive twins
now require review. Controlled responses preserved the components
and directed ownership in both modes. Explicit insufficient answers
created no edges. A new live run is needed for model quality, page
preparation cost and storage. No deployment or paid requests.
See the private membership-8/input-8.1/joint-membership/integration/report.md.

## Detection 15.0 · audit and 8.8 local candidate · 31 December 2026

[verified] Staging run 9c5aa461 failed. The model returned 99/99
insufficient_evidence and 0/89 statuses with no pending islands. The
deployed adapter recorded errors but accepted the result. The later SQL
write failed independently. The database cancellation cause is unknown.

[verified locally] The candidate rejects incomplete Membership before
Registry assembly. Offline tests exercised 22 frozen queues, 1,049 Q and
361 X. A separate synthetic 99-pair response with 89 omitted statuses
passed the provider schema and failed 8.8. On each of the following inputs
a complete scripted answer passed, then omission of all statuses failed.
No real inference took place. Both cases used one scripted primary call.

| Saved input | Pairs | Missing statuses blocked | Full audit bytes | Private gzip bytes | SQL raw_usage receipt bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Floor 06 A | 124 | 91 | 9,756,328 | 1,199,710 | 805 |
| Floor 06 B | 155 | 97 | 10,344,057 | 1,272,133 | 809 |
| TV Unit | 6 | 13 | 216,402 | 30,524 | 796 |

The three complete scripted audits and three prior inline 14.13 audits
round-tripped with exact JSON equality. Sizes above refer to the 15.0
scripted complete responses. Storage and PostgreSQL were simulated.
The 57014/520/520/521 outage test retained a recoverable private archive
and withheld publication without an acknowledged receipt. Integrity,
isolation, duplicate IDs, scoped pending decisions and explicit exclusions
have separate regression cases. Retest real persistence before acceptance.

[verified] In the staging request 63 comparisons had matched dimensions.
The response used Dimensional Compatibility for 60 and Structural
Continuity for three. The remaining 36 rows had no matched dimensions and
received a generic absence claim. No second criterion was returned.
The two strong projection triples had three Q comparisons each. None
received supplemental observations. The subsequent local candidate
supplies those observations before the verdict. Provider use is untested.

## Detection 15.0 · offline delivery · 31 December 2026

[verified] One primary Membership request per saved input. Separate 8.6
requests were absent. The replay used real evidence, a scripted answer
and disabled network access. Each incoming OCR record maps to a compact
position. Exact aliases share positions while distinct locations survive.
The source text matched the 6.3 formatter. Image counts include overviews.

| Saved 14.13 input | Islands | Images | OCR records | Positions | Headers | Q | X | Local input estimate | Output allowance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Floor 06 A | 91 | 104 | 9,790 | 9,014 | 334 | 93 | 31 | 262,291 | 20,000 |
| Floor 06 B | 97 | 110 | 9,790 | 9,014 | 330 | 127 | 28 | 274,548 | 22,736 |
| TV Unit | 13 | 14 | 179 | 179 | 26 | 6 | 0 | 20,524 | 6,144 |

The earlier 8.2 experiment grouped only consecutive OCR entries. Floor 06 B
had 2,556 headers, a local estimate of 457,543 and actual input of 486,172.
The new estimates include the final measurement spans. Measure actual usage
and elapsed time separately for each new live job.

[verified] The 22 archived queues retained their endpoints. Scripted
responses exercised explicit insufficient evidence, missing, duplicate and
unknown pair IDs. The local Detection Gate covered 55 subblocks.
[verified] The first staging request completed with a schema-valid answer
that failed semantic coverage. See the incident above. Retest shared
plans and the TV Unit render before accepting block 8.

## Detection 14.13 · TV Unit on isolated staging · 30 December 2026

[verified] Keep block 7. The two one-page inputs have 13/13 matched
regions, the same SHA, one side/front/top candidate and no cross-sheet
search. On either fixed inventory, 14.12 and 14.13 agreed on all dimension
values, sources, frequency, candidates and pair IDs. Both approximate
350 mm labels carried full weight. No queue loss, duplicates or extra pairs.

| Measure | 14.12 2c4d54a9 | 14.13 f9692fb4 |
| --- | ---: | ---: |
| Read / document frequency controls | 21 / 21 | 21 / 21 |
| Direct island links | 20 | 21 |
| Primary fingerprint positions | 16 | 17 |
| Technical Q / separate render Q / X | 3 / 3 / 0 | 3 / 3 / 0 |
| OCR / Detection / cycle, s | 12.55 / 30.43 / 45.00 | 7.31 / 17.34 / 27.49 |
| Verification calls | 2 | 0 |
| Membership review interval, s | 12.91 | 7.78 |

The section retained 30 mm. Moving just the right outer edge from 1584
back to 1500 on the new input removed only SF00177. The fresh change
is upstream. On the same fresh input, the local median for candidate
selection and queue construction was 0.047 versus 0.072 ms. The 14.13
audit covers all 78 combinations including 42 supporting and 33 context
comparisons. This file cannot verify intersheet recall or prove acceleration.
See `benchmarks/detection/checkpoint-14.13/tv-comparison.json` in the owner workspace.

### Membership entry diagnostic, separate from acceptance

[verified] Both TV Unit responses proposed one group with the same three
technical views. The primary components were three singletons on 14.12
and one group on 14.13. Technical pair scores were identical. Both
responses cited all three views for unique_geometry. matching_topology
cited front and top in the former, side and front in the latter.

In `agents/detection_membership_v11.py`, `cited_pairs` sorts cited IDs
and joins the first to each remaining view. This determines which edge
can receive both evidence types. The initial ID mapping reproduced the
accepted facts, merge audit and components of both saved TV responses.
Permuting the three IDs only during localization and mapping back before
scoring produced one component in four of six permutations and three
components in two of six, for each response. This is a deterministic
diagnostic of the current grouping path. It does not establish how
often the issue occurs or which repair is best.

Floor 06 also illustrates why coverage alone is insufficient. The primary
technical decisions on sheet 7 declared the available technical views
standalone in both runs. The first input carried a three-view comparison.
The second included a supporting end in projection evidence, with only
the eligible plan and front forming a technical pair. Preserve this
distinction in the next evaluation. No block 8 runtime changes.

## Detection 14.13 · Floor 06 on isolated staging · 30 December 2026

[verified] Keep the overlap correction and the queue. File SHA matched
across 15 pages. Both new QA runs at 809014ae reached File Review.
Replayed both revisions on each of the three inventories and matched the
live dimension sources, projection evidence, Q endpoints and X records.
Private fixtures and audit in `benchmarks/detection/checkpoint-14.13/`.

| QA run | 14.12 61063d9c | 14.13 85b9b603 | 14.13 a24b279f |
| --- | ---: | ---: | ---: |
| Sheet 7 plan, front, end | absent | candidate | candidate, end is evidence only |
| Read / document frequency controls | 162 / 162 | 162 / 162 | 162 / 162 |
| Controls inside 6.3 island links | 162 | 161 | 161 |
| Main fingerprint controls | 157 | 153 | 154 |
| Primary fingerprint positions | 1,069 | 1,006 | 1,055 |
| Technical Q / X | 64 / 36 | 65 / 31 | 65 / 28 |
| Separate render Q | 46 | 28 | 62 |
| OCR / Detection / cycle, s | 84.1 / 190.8 / 338.5 | 34.6 / 249.0 / 343.4 | 35.9 / 228.5 / 294.6 |

The first new input supported sheet 7 on both revisions. On the second
and on the original 14.12 input, only 14.13 recovered it. 12 positions
and 23 OCR sources move from the front to the supplemental end. The three
controls 41, 31 and 55 cm remain available there. No change in value or
unit. Three technical Q references in the first run, one in the second.
The latter result is a comparison with supporting evidence, not a merge.

On the first input changing only the sheet 9 Type and Role back to the
earlier values restored three primary controls. Restoring only the left
edge on sheet 11 recovered 10 cm. On the repeat a different reading,
62 cm, lay outside the sheet 11 island. The dimension envelope retained
it. Retest upstream scope separately.

No Q loss or duplicate pairs. X reasons present on all 59 new rows.
With each fresh inventory fixed, 14.12 to 14.13 scored 66 to 37 and
70 to 36 cross-sheet pairs, retained 33 to 31 and 34 to 28, and yielded
24 to 20 and 18 to 14 provisional negatives. Remaining X are unrated.
The local median for candidate selection and assembly fell from 59 to
33 ms and 69 to 32 ms. The live stage ledger has no isolated queue
timer. Verification rose from 11.9 to 30.6 and 40.0 seconds. The interval
starting at same-sheet render matching rose from 18.5 to 35.9 and 35.9.
End-to-end acceleration and grouping accuracy remain unproven.

## Detection 14.13 · block 7 integration · 30 December 2026

[verified offline] Keep the accepted 7.1 overlap change, combined 7.8 and
7.9 selector and 7.10 B queue. Compared with the approved trials, both
hash seeds reproduced all 18 input handoffs including scores, X grounds,
references, witnesses and all non-pair request fields. 576 local and
300 cross-sheet technical pairs, 243 separate render pairs. The request
size calculation reproduced 182,188,230 bytes using the image treatment
described below. No new model request or fresh grouping evaluation.

The ten direct replays retained 1,056 controls per mode with and without
vectors. The eight archived inputs reproduced the dimension and projection
fixtures from stored OCR and original PDFs. All 88 synthetic scenes matched
the admitted candidates. Reversed duplicates preserved 55 Q and 30 X,
including 11 zero and three absent scores. Ten of the 30 synthetic X
candidates connect different labelled owners. Deliberately ambiguous
inputs test candidate retention and do not establish grouping accuracy.
Local Detection Gate verified 47 subblocks and passed 1,095 offline tests.

[verified] Release 809014ae reproduced the queue in 90 shuffled trials
with 5,595 reversed duplicates. The alternate combined dispatch preserved
819 local and 300 cross-sheet rows, 429 X reasons and 14 zero scores.
264 overlap scenarios reproduced 80 positive and 184 negative outcomes.
Verified live QA routes and reran the saved handoffs offline under the
matching QA launcher profile. Fresh model recognition still needs a run.
See [release history](RELEASE_HISTORY.md) and the private release receipts
under `benchmarks/detection/candidate-pair-queue-7.10/release/`.

## 7.10 Candidate Pair Queue, experiment one, 30 December 2026

[verified] Using the same owner-approved 7.8 candidates, both A (current
format) and B (one keyed queue) preserved all 876 technical rows and
the same IDs and scores with zero additions, omissions or duplicates.
576 Q and 300 X reached the primary technical payload. 243 additional
Q rows involving renders were excluded by the existing separate route
and confirmed against the alternate combined payload. No candidate
selection, pair scoring or Membership inference in the measured queue.

| Metric, 18 inputs | A | B |
| --- | ---: | ---: |
| X with explicit nomination reasons | 0 | 300 |
| Explicit X reasons | 0 | 429 |
| X with an explicit item and projection | 0 | 14 |
| Serialized candidate lines, bytes | 41,584 | 49,473 |
| Full local primary requests, bytes | 182,180,341 | 182,188,230 |
| Mean of per-input median queue times, ms | 0.002 | 0.103 |
| Mean of per-input median request preparation, ms | 30.48 | 30.63 |

The two zero-score Apartment 07 links survived A as bare endpoint
and score lines. B also gave the plan, elevation label and item mark on
all seven inventories. B kept source IDs locally and used the existing
7.6 and 7.7 context. For 78 X rows the experiment captured supporting
view IDs at the 7.8 decision site. The earlier return value had no ID.
84 X rows had multiple reasons. No change outside pair lines.

Ten saved inputs used their recorded encoded image sizes. Seven Apartment
inventories shared OCR, and HSL Floor 07 used its archived OCR. These
eight technical-only reconstructions used newly rendered local crops.
All 18 alternate combined requests were forced controls. Five shuffled
and reversed duplicate passes per input retained the same queue IDs.
All 88 prior synthetic inputs retained their 85 nominated pairs,
including 11 zero and 3 null X scores. Conflicting scores and marks,
missing or invalid endpoints and scope errors were rejected.

Twenty batches of 30 queue builds and ten interleaved primary request
builds per mode and input. Upstream selection, image processing and
the identical Hebrew lexicon result were outside the timed portion.
The lexicon alone took about 5.2 to 5.4 seconds on Floor 06 locally.
No provider call, application edit or deployment. Private evidence in
`benchmarks/detection/candidate-pair-queue-7.10/`, including report.md,
measurements.json and checks.json. Candidate transport only, no evidence
about model grouping quality.

## 7.8 and 7.9 Candidate Pairs, item and projection retest, 30 December 2026

[Owner decision, 30 December 2026] Closed 7.8 including former 7.9.
For the next deployment use B for the full within-sheet traversal with
separate evidence roles and U plus the joint number and projection
route (NP) for cross-sheet nominations. Preserve the zero-score authored
links. Do not add either single-signal expansion. This is offline
acceptance. Runtime integration, gate and deployment are pending.

[verified] The combined addition to U met the offline coverage criterion
for both real splits. Item 07 is represented by exactly two new X, the
plan on sheet 9 to elevations A and B on sheet 10. Both score 0 in 7.5.
The evidence is the repeated printed item field and localized references
to two distinct captions. No confirmed vector arrows on this file.
The reference and all six saved inventories agreed. These share the
same archived OCR packet and are not independent documents.

| U plus optional route | Apartment reference X | 07 direct | Negative X on HSL 07 | Prior ten X negative / unknown |
| --- | ---: | ---: | ---: | ---: |
| U | 11 | 0 | 56 | 106 / 51 |
| Numbers only, diagnostic expansion | 17 | 4 | 56 | 106 / 51 |
| Projections only, nearby sheets | 13 | 2 | 56 | 114 / 60 |
| Number and localized projections | 13 | 2 | 56 | 106 / 51 |

All four variants have 9 negative X on the Apartment reference. Combined
admission limits the new search to a single item mark on each of two
sheets. It uses existing 7.1 graphic markers or corroborated letter
references and 7.6 captions. The U route remains available on all files.
No negative or unrated X was added to U on the 18 inputs. The isolated
pair stage on the reference took 8.9 vs 13.3 ms with precomputed item
and marker indexes. No end-to-end timing claim.

All 63 previous synthetic scenes retained U decisions. Of 25 additional
scenes, five supported positives produced nine correct X, twelve negative
controls produced no new X and seven weak positive scenes remained missed.
One intentionally conflicting ownership case reused both number and
projection layout, yielding two false candidates. Reversing input order,
rotating coordinates and renaming IDs retained both real 07 links.
No Membership run, production code change or release. Evidence in
`benchmarks/detection/candidate-pairs-7.8/marks/`, including plan.md,
report.md, results.json, signals.json, tests.json and the experiment code.

## 7.8 and 7.9 Candidate Pairs, external holdout, 30 December 2026

[verified] U missed the closure criterion. Only one of two independently
identified products had a direct cross-sheet nomination. This result
led to the item and projection retest and subsequent decision above.

| Input | Views | Same-page pairs B and U | Correct direct X B and U | Negative X B / U | Stage ms B / U |
| --- | ---: | ---: | ---: | ---: | ---: |
| Apartment reference, 13 sheets | 28 | 27 | 2 of 8 | 18 / 9 | 11.7 / 9.0 |
| HSL Floor 07, 11 sheets | 33 | 51 | No positive splits | 45 / 56 | 164.3 / 180.1 |

Both methods nominated the repeated plan and the two elevations for
item 02 on sheets 4 and 5. Both missed item 07 on sheets 9 and 10.
The same two links survived in all six archived 12.5 inventories
(8 or 9 U negatives each). These share one OCR packet. On the reference,
the plan has no stable matches with either elevation on sheet 10.
Elevation C shares only 50 mm and lacks corroboration. None of the
four pairs reached 7.5 scoring. Existing printed_item_marks returns
exactly the two repeated item codes, but U only uses localized marked
captions for its text path. On HSL 07 the working sheets have distinct
items. U added 26 negative X, all with multiple stable matches, and
dropped 15. No final grouping was evaluated.

Frozen third-trial U and control B, 236d7888 plus the offline overlap
selection. SHA-matched archived OCR and native PDFs, technical boxes
only, neutral Type. Rebuilt dimensions, vectors and comparisons. All
eight inputs preserved their local pairs. Reversing inputs retained X
and scores. Timings are medians of ten warmed interleaved local runs
per file and method, excluding OCR and upstream preparation. No fresh
Discovery, runtime edit, model request or deployment. Reference,
source provenance, scripts, pair listings and diagnostic results in
`benchmarks/detection/candidate-pairs-7.8/final/`. See report.md,
reference.md, results.json and audit.json.

## 7.8 and 7.9 Candidate Pairs, third experiment, 30 December 2026

[verified] U recovered 82 of 86 single-match observations across eight
of nine distinct cases in the controlled sheet moves. The owner permits
independent nomination. B and historical Membership are not labels.
All ten inputs retained 2,081 local comparisons, 350 technical Q rows and
their scores. Frozen upstream inputs on 236d7888, no runtime changes.

| X method | Single recovery | Direct of 316 | Negative controls of 2,022 | X rows | Labeled negative X | X ms | Pair stage ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| B reference | 0 | 168 | 0 | 186 | 133 | 38.4 | 56.0 |
| T strict support | 76 | 273 | 0 | 157 | 106 | 28.5 | 46.1 |
| U two measured axes in both views | 82 | 279 | 18 | 157 | 106 | 28.5 | 46.1 |
| V unilateral printed sum allowed | 86 | 283 | 58 | 165 | 114 | 28.6 | 46.1 |

T requires consistent independent evidence from a measured chain or
a third view. U also accepts a common overall span when both views have
measured extents on both axes. V's extra four recoveries came from a
250 + 450 sum within a single view. It added eight real negatives.
For multiple matches, rebuild nominations from joint occurrences, then
prefer the adjacent sheet before 7.5 score when only numeric combinations
compete. That change recovered four direct links previously displaced.
U kept all 168 B positives, recovered 29 of 34 two-match misses and
did not recover any of the 28 zero-match misses. Only 8 of 86 remained
with vectors withheld. Moving to occupied sheets retained 82 of 86.

The same 86 development examples were reused. Six Floor 06 and four TV
Unit runs contain no labeled naturally cross-sheet positives. U removed
42 labeled negatives, added 15 and left 51 X rows unrated. The 2,022
controlled negatives include 62 rejected at position disambiguation.
On the original 51 synthetic scenes U retained 5 of 25 X positives
and reduced negatives from 13 to 2. In 12 added ambiguity tests U
selected 6 of 8 positive and 6 of 8 negative pairs. Identical geometry
can represent different items. Timings average ten warmed per-input
medians of ten interleaved trials. No claim about end-to-end performance
or Membership grouping. Owner evidence in
`benchmarks/detection/candidate-pairs-7.8/third/` includes report.md,
near3.json, checks3.json, moved3.json and synthetic3.json.

## 7.8 and 7.9 Candidate Pairs, second experiment, 30 December 2026

[verified] Owner approved B as the basis. Protected B's 350 technical Q
and 186 X rows, reasons, scores and order in ten offline runs on 236d7888.
All 2,081 within-page island combinations were checked. The new
long-distance extensions did not meet the criterion of recovering
links without increasing false nominations. No runtime integration.

B and H measured together in ten alternating repetitions per input after
warmup. Mean of input medians for X was 38.59 and 41.20 ms, respectively.
The full pair stage took 56.36 and 58.95 ms. Six Floor 06 runs accounted
for all X rows. Four TV Unit runs had one page. In 51 synthetic scenes
with 25 positive and 117 negative X pairs, B missed 20 and selected 13
negatives. H missed 8 and selected 14 negatives.

H required two isolated matches, a fully matched shorter fingerprint
with an isolated match or a distinctive two-span vector run. Independent
axes alone admitted six new known negatives in F and were dropped in H.
The frozen key marked 133 X rows negative for both B and H. A separate
post-selection review of H's 14 previously unlabeled additions found four
different-item pairs, yielding 147 negative rows and 53 unrated in H.
Sheets 4 and 9 share a frame design reference across distinct items.
No new evidence of common ownership in the two actual PDFs.

Move one endpoint of each of the 158 provisional positives onto a blank
sheet at a time. Across both directions, B and H each recovered 168 of
316 direct links at distance one. At distance 21, B recovered zero and
H recovered 38. These perturbations are dependent synthetic tests.
Real X recall remains unknown. Owner workspace evidence under
`benchmarks/detection/candidate-pairs-7.8/second/` includes report.md,
summary.json, paired.json, synthetic-cross.json and transfer-with-H.json.

## 7.8 and 7.9 Candidate Pairs, first experiment, 30 December 2026

[verified] B passed the structural equivalence check. It saved 338 of
1,270 scoring calls and 22.3% of local selection and scoring time. C and
D lost direct local candidates. No product integration or deployment.
The owner assigned all same-sheet comparisons to 7.8 and deferred
changes to Membership until its own stage.

Offline on 236d7888 with the agreed overlap treatment, six Floor 06 and
four TV Unit snapshots. In B through D, every one of 2,081 local island
combinations received a role and spatial check, including 983 with
supporting evidence and 748 with document context. Retained separate
evidence and object-creation rights. Of 593 original local Q rows, the
existing technical request routes 243 image-related pairs separately.
Q and X below count technical rows in that primary request.

| Variant | Q | X | Missed of 158 | Negative | Unrated | Input bytes, 10 runs | ms/run | Synthetic misses / negatives |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A current | 350 | 186 | 0 | 179 | 199 | 102859267 | 71.8 | 9 / 18 |
| B unified traversal | 350 | 186 | 0 | 179 | 199 | 102859267 | 55.8 | 9 / 18 |
| C selective Q and document-wide X | 289 | 348 | 11 | 217 | 273 | 102866588 | 113.4 | 4 / 7 |
| D C plus sparse-view recovery | 291 | 348 | 11 | 217 | 275 | 102866672 | 113.4 | 0 / 11 |

Provisional drawing-based labels frozen separately from selection.
All 158 positives represent 35 distinct same-sheet combinations. Each
omitted direct pair still had a two-edge path via a common elevation.
No verified cross-sheet positive in these two PDFs. The synthetic test
has 27 positives and 47 negatives in 32 scenes, including 28 negatives
from one repeated-signature case. No inference of Membership accuracy.

B preserved A's IDs, order, scores and reasons. Reversed input order
preserved candidate lists. The change from 133 to 181 negative X rows
in C and D outweighed the reduction from 46 to 36 negative Q rows.
Of 348 X rows, 287 spanned more than two sheets. Distance as a final
tie-breaker left high scoring repeated dimensions ahead of nearby views.

Mean of ten per-input medians, eight timed repetitions after warmup.
Count one local scoring pass per variant, including the downstream pass
for A. The runtime graph is unchanged. Input bytes reconstruct the 6.7
text and schema with archived encoded image lengths. No provider calls,
live model results, cost or end-to-end latency measurements. Owner
workspace artifacts in `benchmarks/detection/candidate-pairs-7.8/`
include report.md, evaluation-key.json, results.json and replay scripts.

## 7.7 Visual Similarity, disable experiment, 30 December 2026

[Owner decision, 30 December 2026] Close 7.7 with the current raster
path A unchanged. Retain the fallback. Neither expansion was adopted.

[verified] The owner's condition for lossless removal was not met.
On the ten original inputs all 593 same-page scores and 59 comparisons
agreed with and without 7.7. None of the 13 matches triggered a measured
merge in the stored audits. On top of the ten replays, remove 10%, 25% or
50% of physical dimension positions before selection using three fixed
permutations per input. Suppress all readings of a selected position and
recompute selection, frequency, chains and projection support, holding
the images, labels, queue and document unit fixed. Across all 100 paired
comparisons the 5,930 scores, 429 projection outputs, focused selections
and 2,408 deterministic same-page relation outputs with archived semantic
facts were unchanged. The primary Membership prompt loses the pixel cues.
Fresh decisions from that altered prompt were not tested.

The masks exposed 13 useful and 53 incorrect additional observations
below 25 without a strong or candidate triple. The useful observations
repeat three sheet 7 pairs. Removing one printed position at a time
across their endpoints exposed six fallback cues in five of 44 scenarios.
A lost 375 cm reading reduced 49.513 to zero. A lost 385 cm reading
reduced 40.759 to 22.093 and removed the candidate. All three useful
width matches had competing partners, so none alone could corroborate a
merge. In isolated two-view controls with no printed lengths and one
validated matching_topology fact, the measured outline or width enabled
both correct merges. Disabling 7.7 dropped both. All six negative controls
abstained in both modes. Eighteen related application tests passed.
No application changes, new model calls or deployment.
See private visual-similarity-7.7/off/report.md.

## 7.7 Visual Similarity, first offline comparison, 30 December 2026

[verified] No new confirmed axis support beyond 7.5 and 7.6 on this sample.
Replayed 236d7888 with the approved offline overlap policy, six Floor 06
and four TV Unit snapshots, 593 unchanged same-page comparisons. No
Membership calls, queue or score changes. Count one hit per pair per run.
A is the current projection-filtered raster path. B tests both axes on
eligible views without a Type requirement, correcting for known scales.
C fills missing axes from stored native PDF line segments. The decision
criterion was independent geometric evidence below the 7.5 threshold
of 25 and outside strong or candidate 7.6 triples.

| Variant | Measurable | Hits | Useful | Incorrect | Inconclusive | Mean ms per run |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 23 | 13 | 3 | 10 | 0 | 464 |
| B | 68 | 42 | 12 | 16 | 14 | 1009 |
| C | 211 | 68 | 13 | 29 | 26 | 1010 |

The positional reference was established first, then emitted axes were
checked against the drawing. Count a useful confirmation only for a
corresponding, verified physical span. Distinct printed spans inside
the tolerance, an incorrect endpoint or competing construction options
count as incorrect geometric evidence. Repeated room heights, repeated
profiles and unverified edges are inconclusive. This is a manual audit
of visual support. No object grouping errors or recall can be inferred.
All useful pairs already scored at least 40.759. Of the 3, 10 and 12
observations outside both earlier signals, none were verified. A single
Floor 06 sheet accounts for all of them. The apparent top and bottom
match in A compares 385 cm with 375 cm. C added one useful confirmation,
13 incorrect and 12 inconclusive observations over B, including seven
with a misplaced endpoint and five across alternative variants on sheet
13. TV Unit produced zero hits. Missing vectors reproduced B exactly.

On 13 positive and 11 negative synthetic scenes A, B and C found 5, 9
and 11 positives and emitted 3, 4 and 5 spurious matches respectively.
Scale correction covered the explicit synthetic scale mismatch. No real
pair with two distinct known scales had measurable spans. Local wall
time averages the per-run medians across all six orders after warmup.
It excludes reconstruction, OCR, earlier stages and model calls. All
602 crop frames were recreated from matching PDFs. JPEG lengths varied
on 270 crops, but all 46 saved outline or span measurements in the seven
snapshots with inventories agreed. Private evidence and the review key
are in benchmarks/detection/visual-similarity-7.7/. No application edits
or deployment. See the owner decision in the disable experiment above.

## 6.3 and 7.1, overlapping dimension sources on 14.12, 30 December 2026

[Owner decision, 30 December 2026] Select the guarded variant for the
next staging integration. Private reference benchmarks/detection/overlap-6.3-7.1/trial.py,
mode guard, SHA-256 0fbce973cc66437e80e9e0bd3adb7b0135bc4fc8e376251bf4a7ae473495dd87.
This is the experimental reference. The deployed 14.12 code is unchanged.

[verified] Offline only, based on 236d7888. Used the eight frozen inputs and two fresh 14.12 snapshots, six Floor 06 and four TV Unit runs. Preserved source OCR scopes, IDs, Type, Role, modifiers, outer and core boxes. Changed numerical attribution on a separate 7.1 input only. The additional view must be the sole closer alternative, outside the primary core, with two-axis evidence. Reject conflicting vector spans when available. Leave ambiguous readings alone.

Nearest core alone changed the previous ambiguous TV Unit review into a different candidate and dropped ten source observations in a no-vector Floor 06 case. The stricter geometry reproduced the useful recovery without those side effects. In each vector mode, all 1,056 controls, physical source clusters, frequencies, units and all 58 previous projection grades survived. One evidence-only candidate was added in 61063d9c, sheet 7. Its 23 end sources correspond to 12 positions with geometry or 13 without it, unchanged within each mode. No new strong grade or automatic merge. All 430 prior Type test outcomes were preserved. A further 16 page variants retained the new comparison.

The 264 directed overlap tests vary direction, input order and vector availability. All three policies recovered the 80 positives. Among 184 negatives, nearest core produced 40 spurious candidates, stricter geometry eight, and geometry including the vector conflict check zero. Those eight are variants of one conflicting dimension line. All 108 pre-existing synthetic checks passed with the last variant. Controls come from two documents, with incomplete object ground truth. No fresh recognition, application changes or deployment. Private results in benchmarks/detection/overlap-6.3-7.1/.

## Detection 14.12, fresh Floor 06 and TV Unit, 30 December 2026

[verified] Partial pass. Both 61063d9c and 2c4d54a9 reached File Review on staging at 236d7888. Replayed 14.11 (cd80afad) and 14.12 on the same fresh evidence, boxes, types and local PDFs. The latter reproduced each primary dimension source, occurrence and position key, the ledger fields, unit profile and all live projection grades. Snapshots and audit are in the private owner folder benchmarks/detection/checkpoint-14.12/. Two documents, one fresh run each. No inference about Membership quality or full-cycle latency.

- **6.3 and 7.1, retest overlaps.** All 93 and 13 island IDs and crops survived. 162/162 and 21/21 printed controls retained their physical values. The island-linked controls remained 162 and 20. TV Unit still has no island link for 30 mm even with the shelf correctly classified. Both approximate 350 mm readings retained their qualifier and matched. The 20 removed Floor 06 positions were graphical references. All other 1,904 technical source links and all 16 TV Unit links were identical between versions. Floor 06 document positions fell from 1,188 to 1,168.
- **7.2, keep.** Floor 06 used cm and TV Unit mm. Sheet 14 view 5 had 33 observations live. Replaying its 1:25 annotation with just the selected length list cleared reproduced the old KeyError and kept cm in the new resolver.
- **7.6, keep with one follow-up.** Zero comparisons with 14.11 on either input. Floor 06 now has strong comparisons on sheets 6 and 11, one tentative two-plan combination on 3, review-only on 4 and 9 and four supporting section combinations on 10, 12, 14 and 15. None of the sections can authorize a merge. The TV Unit side, front and top form one candidate. Replacing each Type and then all three with unknown retained the grades of the three useful triples as evidence only in 12/12 interventions. The sheet 3 candidate disappeared in all four interventions. It does not establish three orthogonal views.
- **Sheet 7, missed.** A front outer box contains the adjacent end classified with detail. Both versions assign all 23 OCR sources for the 12 end positions to the front. Changing only the Type to side_elevation did not help. Moving the front left edge from 1704 to 2446 using the preceding run as a diagnostic control restored those 23 sources to supporting evidence and returned a candidate without removing detail. Removing only the modifier also recovered a primary candidate, but changed eligibility. Neither intervention was deployed.

## Detection 14.12, final offline 6.3 and 7.1 trial, 30 December 2026

[verified] Tested at the 7.6 comparison boundary on eight frozen inputs from two PDFs. Recomputed Role, OCR scope and assignment for each of 215 distinct Type perturbations with native geometry and again without it. After the first trial the same view on sheet 11 still lost three comparisons. Checking alternatives with one common competing view recovered the three with vectors. Requiring a unique glyph for weak disambiguation initially increased no-vector losses to ten. Repeated numbers can represent the same printed label. Distinct caption identities may now break a tie between otherwise compatible tentative layouts without binding a specific repeated glyph or granting strong support. Equal alternatives are withheld.

In both modes the original 51 lost comparisons fell to one, down from four after the first trial. All 36 previously lost useful cases were preserved. A partial TV Unit front still loses a review-only combination when all three views become unknown. Keep the three overlapping readings in the document. All 17 original grades and the three previously recovered relationships were retained on the unperturbed inputs, along with 873 printed controls per mode. With vectors, 20 marker readings per Floor 06 were excluded using the existing path stream. Without vectors no strong grades were issued.

Of the 39 prior combinations involving a section, 22 remain tentative support only. The other 17 are withheld. No section was promoted to a strong result or passed to the merge resolver. Inspecting the eight affected sheets shows 16 retained plan, face and end or cut combinations, plus six related views including a parallel cut or another plan. Treat these as evidence for visual comparison only. This is a provisional reading of the drawings, not ground truth for object ownership. No false strong comparison was observed on labelled controls.

The integrated application reproduced the offline expected grades across 430 interventions and 108 generated cases. Of 44 new competition tests, 32 abstained and 12 selected the intended triple. These include changed order, false same-size matches, missing locations, competing proof and equal candidates. See the private owner workspace benchmarks/detection/type-independence-6.3-7.1/final/. No new recognition or paid calls. Fresh performance and end-to-end grouping remain open.

## 6.3 and 7.1, sensitivity to island Type, 30 December 2026

[verified] First owner-approved offline trial on five Floor 06 and three TV Unit snapshots. The comparison used Detection 14.11 at cd80afad with the local document-unit change, the experimental marker exclusions and the selected 7.6 comparator below. All original OCR scope fields tested were reproduced before the known stamp correction. No new recognition, model use, runtime edits or deployment.

Pooling every island lost six of the 17 prior triples, including five useful ones. It also dropped 23 source associations and changed document votes from 5,903 to 6,990. Reject this variant. Instead keep 6.1 unchanged, reuse unique 6.3 island_ids and existing 7.1 section and document-context positions. Preserve primary comparisons and test supplementary sources separately with the same comparator. Exclude supplemental metadata and numbers embedded in prose from projection comparison only. Preserve the original Type, derived Role, eligibility and document votes.

The guarded trial preserved all 17 prior grades and recovered three additional reviewed triples on sheets 6, 7 and 11. Two were strong and one tentative with vectors. All three were tentative without them. Six context plans stayed on review. Of 27 previous and 12 further section combinations, 28 were tentative and 11 on review. None was strong. Their object membership is unlabelled. In each mode 873/873 controls passed without duplicate positions. No false strong result was found on labelled cases.

Recomputed Role and OCR scope on each affected page, with document unit, source coordinates and readings fixed. Of 215 distinct interventions per mode, target losses fell from 51 to four, including 36 to three on useful triples. All 34 single Role changes preserved the target. Four losses occurred on 17 all-unknown triples. Withholding one competing section on sheet 11 recovered three observations of the same triple. The fourth was an old partial TV front with three shared readings. Six other perturbations introduced a review-only alternative. A synthetic unknown stamp produced a false tentative result in both modes before the guard. After this in-sample refinement all 40 positive and 24 negative synthetic checks passed.

Four warm repeats per input measured median incremental local cost of 56.6 ms for Floor 06 and 0.6 ms for TV Unit, excluding recognition, extraction, 7.5 scoring and downstream work. Retest competing sections before integration. Private report, assertions and traces in benchmarks/detection/type-independence-6.3-7.1/. No decision on item grouping.

## 7.6 final offline resilience trial, 30 December 2026

[Owner decision, 30 December 2026] Select the final 7.6 comparator for
the next deployment. The frozen reference is the private owner workspace
benchmarks/detection/projection-compatibility-7.6/final/neutral.py,
function robust, SHA-256 d7fd1f63da63521f1c69602da25243c16c2126ca2a5ad3b95114f3580c3b06b2.
Expected decisions are in robust.json. Check all three orientations.
Use Type only to order the hypotheses after admission. Require unique
graphical references and compatible dimensions for strong support.
Preserve tentative results with independent two-direction evidence and
keep unresolved cases separate. This decision selects comparison behavior
only. The supplementary-source diagnostic and upstream eligibility changes
remain separate proposals. Runtime integration and staging are pending.

[verified] Reproduced trial 2 against eight saved inputs from two PDFs. The 17 dimensional triples comprise 10 reviewed compatible sets, two more compatible sets previously rejected on sheet 6 for three front_elevation labels, four context observations and one partial TV Unit front. The symmetric candidate considers all three orientations and uses Type for ordering only within eligibility. Requiring support in both directions removed two extra weak context hints admitted by a single registration. This refinement is in-sample. Final results were seven strong, five tentative, four context and one partial on review. With vector paths, spans and chain data withheld from 7.1 the same 12 useful triples stayed tentative. All 873 original control observations survived. Twenty marker votes returned per Floor 06 input. These were stored OCR replays, not fresh scans.

Of 215 distinct Type perturbations repeated under three evidence conditions, none changed the new decision at fixed Role. island_inventory.role derives Role from Type and modifiers. With actual Role recomputation, 164 same-role perturbations produced zero decision changes instead of 94. The remaining 51 excluded at least one view, including 36 perturbations of useful triples. Overall 139 changes fell to 51. Four strong context errors fell to zero. A nested metadata crop caused an extra competing triple without vectors. Routing that crop to context only preserved the sheet 9 review. The script never changed the actual stamp Type or Role.

An independent add-one diagnostic inspected 98 potential supplementary sources using existing document context positions. Recovered three more reviewed relationships on sheets 6, 7 and 11, six context plans and 27 unverified section combinations. No change to actual item eligibility. In 58 prior controls the three false candidates and ten sparse positives went to review. Of 48 localized synthetic cases 16 stayed strong and 32 tentative. Eighteen further boundary tests covered axes, eligibility and labels. Six output files reproduced with a different hash seed. See the private projection-compatibility-7.6/final folder. No model calls, runtime changes, deployment or end-to-end grouping claims.

## 7.6 Projection Compatibility, second isolated trial, 30 December 2026

[verified] Same eight frozen inputs, two source PDFs and baseline B from trial 1. The private projection-compatibility-7.6/trial-2 directory holds the scripts, evidence and owner report. No live integration, OCR, calls to providers or deployment. This offline probe reads the original vector paths separately, so runtime overhead in the application remains unknown.

7.1 alone. Shape and caption evidence excluded 16 numbers, plus four further markers matching an observed triangle style. All 20 source locations were visually checked. Each Floor 06 run lost 12 false 10 mm, six 20 mm and two 30 mm votes, 1,188 to 1,168. Across five Floor 06 and three TV Unit inputs 75 of these 100 readings were in island fingerprints and 25 were only in document frequency. Island occurrences went from 5,058 to 4,983. All other voted positions preserved the same source sets and values. All 873 printed control observations matched, including 162 distinct Floor 06 and 21 TV Unit controls. TV Unit retained all dimensions. Replaying the unchanged 7.5 formula changed 634 of 1,051 scores. Eleven crossed 25 downwards, all cross-sheet. No queue quality claim.

7.6 alone. The 15 candidates and five incorrect references were unchanged by 7.1. With geometry, 14/14 checked references matched instead of 9/14, with identical results after reversing OCR order. The two substitutions occurred on sheets 9 and 11. Under either inventory the same seven triples still had two references. Comparing successive dimensional spans on both face elevations sent four room observations and two useful cases to review. After inspecting the misses, spatial registration recovered sheet 6 using common endpoints and sheet 7 using label and core alignment. This refinement is in-sample. Final counts were five strong (6 and 11), six tentative (7 and TV Unit, including one partial front), four context/review (4 and 9). No automatic merge or Membership acceptance.

All 33 previous synthetic inputs and 25 additional probes were evaluated. One false strong result fell to zero across three unrelated controls, two remained candidates and one went to review. An unlabelled false triple is identical in observable data to a valid example. All 18 clean negatives stayed out. Of ten valid inputs, four with text-only references lost strong status, three to candidate and one to review. Synthetic vector shapes cover triangles and circles. Do not infer generalization or an end-to-end error rate.

## 7.6 Projection Compatibility, isolated normalization trial, 30 December 2026

[verified] Against cd80afad, B changed only the plan test in comparison_sets to use normalize_detection_view_kind. Same eligible views, inventory, item mark filter and readings in both variants. Three earlier checkpoint inputs (including TV Unit 14.8), two 14.10 inputs and three 14.11 inputs. The first five used the approved frozen 7.4 calibration inventories. All eight fixture checks passed. The 17 noncompeting options were identical. A emitted zero hints, B emitted 15. Two remaining sheet 6 triples were labelled front_elevation three times.

[Manual assessment] Six source locations in two PDFs. Floor 06 sheets 6 (two observations), 7 (three) and 11 (three) and TV Unit 14.10 and 14.11 (two) make 10 coherent sets of views. Sheets 4 and 9 (two each) are wall layouts with context plans classified as top_view. The older TV Unit input has the lower shelf alone as the front island. These four context hints and one partial hint do not establish product identity. On TV Unit, approximately 350 mm measures a vertical gap in front and depth on the side. Neither number should be discarded.

[verified] Seven hints passed supported_triangle. Both caption references matched the manual marker locations only on sheet 6 (two observations). On sheets 9 and 11, five references to 2 used a dimension (SF00787 or SF01095) instead of the intended arrow (SF02233 or SF02524). Reversing the readings changed these five choices. All six distinct marker numbers also entered the source inventory as 10 or 20 mm. The sheet 6 OCR center of 2 lies outside its printed symbol. The original PDFs and native paths confirmed the locations independently. The saved axis-aligned segments omit the diagonal edges. Of 15 hints, seven had a bilateral dimension span on all three pairs, five had spans on two, three on none. Availability alone is insufficient.

Thirty-three synthetic observations. Ten positive and 18 negative controls behaved as expected. B admitted all three deliberately unrelated triples, one as supported. Two permutations of one additional case selected different proof IDs. No false merge rate can be inferred. Retest before integration. The private projection-compatibility-7.6 folder contains the isolated trial, synthetic controls, evidence audit, original-page comparison report and digests. No runtime edits, new OCR, model calls or deployment.

## 7.6 Projection Compatibility, current behavior, 30 December 2026

[verified] Traced the unchanged comparison_sets on the five frozen 7.4 calibration inputs and three completed 14.11 inputs, with the adapter's eligibility filter. All 17 same-sheet triples with distinct pairwise dimensional evidence survived the competition check. Fifteen had exactly one top_view, two had three front_elevation views and none had plan_view. The literal plan_view check rejected all 17. All three saved 14.11 projection_comparisons lists were also empty. These are repeated observations of two PDFs, not labelled links.

Each TV Unit run produced a triple with shared 1,000, 2,000 and 4,000 mm on front/top, 360 mm on side/top and 200 and 350 mm on side/front. The existing normalize_detection_view_kind maps top_view to plan_view and keeps architectural_plan and floor_plan separate. No alternative scoring, grouping or hint generation was run.

## 7.5 Geometric Similarity, first offline experiment, 30 December 2026

[verified] Replayed the 14.11 scorer on 848 stored calibration comparisons and 203 from completed QA runs. All eight inputs, 1,051 scores, direct features, bonuses and six accepted chain contributions matched. The direct variant added the lesser 7.3 rarity once per distinct matched value pair and one raw weight per independent printed chain total. Same eligible pairs, same 2% gate and position matching. No amplitude, precision multiplier, multiplicity factor, short-view bonus or cap. The old numerical cutoffs were not transferred to the new scale.

Both variants supported the same 729 comparisons. Among 210 anchors with at least two positive peers the top set stayed identical for 150, narrowed for 32, expanded for three and changed completely for 25. Top ties fell from 51 to 20, but ties across all 5,601 peer comparisons increased from 490 to 621. Of these, 27 newly tied comparisons placed an exact match level with a near match for the same dimension. None affected first place. Counting every independent repeated position instead of each distinct matched value pair gave 17 disjoint top sets in a sensitivity check.

On TV Unit f709ab2e, one shared 200 mm and a two-value match both scored 50, ahead of the front to top match with three distinct values at 48.697. Raw weights ordered these at 0.593, 1.383 and 2.056. On 61 provisional layout checks on Floor 06 sheets 7 and 13 both variants produced 29 aligned positions ahead, 28 ties and four behind, with no change on any check. These are repeated observations on two PDFs and do not establish pair identity. Twenty synthetic probes verified the mechanisms including loss of precision and count discrimination. A repeat with a different hash seed reproduced all result files byte for byte.

[Owner decision] Close 7.5 unchanged. Keep A and discard the proposal for another precision and repetition experiment. No new pair queue, model call or deployment. Owner workspace files are in benchmarks/detection/geometric-similarity-7.5 with report.md, results.json, synthetic.json, audit.json and a self-contained frozen comparison slice.

## Single document unit candidate and 7.5 baseline, 30 December 2026

[Owner decision] Use a single document-wide unit in the next deployment. Preserve the measured physical value of explicitly labelled dimensions. Keep server concurrency and routing unchanged. Defer Registry assembly work until Membership.

[verified] Local candidate against cd80afad. In the first trial six new tests reproduced failures on 97/3 and 80/20 splits, a competing initial hint and repeated declarations. A broader trial showed that relying on a geometric majority alone could turn cm into mm on a PDF uniformly reduced tenfold. Two explicitly conflicting controls also lost their previous unresolved status. The retained candidate requires independent size support to override the explicit profile and keeps the exact twofold boundary open when both sides have corroborating evidence. It solves the new majority controls and the scale-only failure. The original failing classification itself remains unavailable.

All 335 prior synthetic outcomes reproduced on both the deployed source and the candidate. Against their stress references, 257 were correct, 61 unresolved and 17 wrong. Twelve errors are from three series with systematically wrong geometry or scale captions. All 18 original intact controls passed. For single-sheet corruption 52/54 were correct with two abstentions. Keep the systemic error limitation separate from the newly fixed empty-view crash. All eight saved inputs retained 8,834 source associations, including 848 previously calibrated comparison results on the first five fixtures. Candidate Detection Gate confirmed 42 blocks relative to cd80afad, both manifest checks passed and 1,056 offline tests passed. No release, live rerun or new version is claimed.

[7.5 baseline, verified] Inspected 848 saved 7.4 calibrated comparisons and 203 additional QA comparisons from the three completed 14.11 files. Reconstructed all direct match values and counts. Of 1,051 observations, 453 reached 25. On 87 the short fingerprint bonus crossed 25, including 59 with exactly one direct match and no chain. TV Unit f709ab2e matched a section to both side and front elevation on 200 mm alone, moving 13.1 to 50 in each case. This is a score diagnostic, not a false merge count. Of 3,806 direct matches, 1,978 had two observed axes and 560 of these differed. Compare alternatives under controlled rotations and projection changes. Do not penalize a change of axis by default. The owner workspace contains checkpoint-14.11/next-7.5.md, normalization-checks.json and geometric-similarity-baseline.json. No similarity code changed.


## Detection 14.11, Floor 06 failure and Render / RapidOCR investigation, 30 December 2026

[verified] Two of three Floor 06 attempts on QA cd80afad completed File Review. The third attempt, 2ee2465f, verified the file digest and build, completed all 15 OCR pages, checked all three zones and returned 95/95 classification rows. At 08:35:33 UTC the membership_pipeline and detection events reported the same KeyError at [document](https://github.com/kzhivin-lgtm/costerly-app/blob/cd80afad86f248c2d7093493f3311191e011f950/agents/dimension_normalization.py#L185). Include the completed OCR stage only. Do not count a third success, zero cycle time or a third set of quality results.

### Incident in 7.2

[verified] Local scale annotations can exist on views with no selected lengths. The page map omitted empty groups while geometric voting retained their empty votes. Both 165cf7d7 and cd80afad fail on a view with only a scale. The normalization source is identical. A controlled modification to the successful e07b4f59 added a fifth view on sheet 14 and reassigned a printed 1:25 annotation to it. This reproduced the same exception, key and line. The exact failing classification and boundary remain unknown. The controlled case is not the original failed input.

[verified locally] The isolated candidate restricts unit voting to groups with selected lengths before building either list. Keep empty views and their original evidence in the output. The controlled case retained the previous 55 views, all 1,925 ledger entries, cm and the weight receipt. The added view has zero occurrences. All 23 targeted tests and 10 scenarios passed. Five baseline replays matched 5,385 links and 848 calibrated scores. Three live input replays matched another 3,449 links and weight receipts. No integration, release gate or live acceptance for this candidate. Recheck the controlled case, then test the complete flow to File Review.

### Primary OCR timings in seconds

| Run | Render | Wait for coordinate OCR | Wait for Google | OCR | Cycle |
|---|---:|---:|---:|---:|---:|
| 14.10 a1d50e5b | 9.55 | 2.16 | 8.45 | 31.40 | 254.29 |
| 14.11 406ac91a | 55.52 | 25.56 | 0.00 | 86.41 | 383.37 |
| 14.11 e07b4f59 | 19.39 | 9.80 | 0.04 | 36.45 | 201.52 |
| 14.11 2ee2465f | 8.23 | 2.56 | 12.23 | 31.73 | failed in 7.2 |

[verified] Ten completed cycles plus one completed OCR stage from 14.7 through 14.11, same SHA-256, 15 sheets, 200 dpi and 19,875,039 output PNG bytes per run. Median Render 17.95 s, coordinate collection 7.97 s and OCR 38.34 s. Read processing_seconds from server.ocr_delivery for the incomplete cycle. The other ten use the same field via rfq_processing_cycle. All 165 pages had warm cached engines, one completed attempt and no observed cgroup quota throttling. No double counting of overlapping worker times.

The first 14.11 OCR took 55.01 s longer than 14.10. Render added 45.97 s, coordinate collection added 23.40 s, other waits and fusion offset 14.36 s. The render interval includes 8.11 s before the first measured task, 45.42 s of worker span and 1.99 s after the last task. Detection of text regions on sheets 1 and 2 occupied 32.00 and 29.61 s. Recognition took 0.11 and 0.40 s. The largest detector time was on one of the first two pages in 10/11 runs. Two separate raster workers spent 12.89 and 12.97 s on sheets 13 and 14 vs 0.25 and 0.30 s on the next run. Native PDF CPU also rose. The detector and Render covary across this small sample, Pearson r 0.92 and 0.73 with the slowest run excluded. [unknown] Shared CPU contention and VM effects remain unproven. Sampled Railway QA minutes during the two completed runs peaked at 2.87 of 8 vCPU and 2.54 of 8 GB. Short peaks can be missed.

[verified locally] Twenty fresh processes with the same PDF, images and all 1,638 RapidOCR readings per trial. Median elapsed seconds for render, coordinate OCR and native inspection together were 13.68 for 2 x 2 (n=5), 17.63 for 2 x 1, 19.51 for 1 x 2, 13.18 with ONNX Runtime spinning off, 15.55 deferring RapidOCR and 14.78 deferring native inspection (n=3 each). No cloud calls. Four separate fixed PNG passes reversing pages 1/2 with 13/14 retained all output digests and did not reproduce the severe tail. Direct pixmap thumbnail generation saved only 0.143 s in summed local medians before transport. Keep the existing pipeline. Compare isolated and overlapping workloads on the same QA placement before changing defaults.

Owner workspace artifacts in benchmarks/detection/checkpoint-14.11 are render-rapidocr.html, render-rapidocr.json and 7.2-scale-only.patch. No customer text or document bytes included in the new timing files. See [Linux cgroup accounting](https://docs.kernel.org/admin-guide/cgroup-v2.html), [Railway metrics](https://docs.railway.com/observability/metrics) and [ONNX Runtime threading](https://onnxruntime.ai/docs/performance/tune-performance/threading.html).

## Detection 14.11, repeat of Floor 06 and assessment of five simplifications, 30 December 2026

[verified] Keep the implementations on the measured inputs. Retest upstream Type variation and full-cycle latency. The owner subsequently closed the combined 7.3 and 7.4 scope. Same QA revision cd80afad, matching PDF hash and completed cycle including File Review. The two 14.11 runs differ by 181.85 s.

| Floor 06 | 14.10 a1d50e5b | 14.11 406ac91a | 14.11 e07b4f59 |
|---|---:|---:|---:|
| Issued / reference matches out of 85 | 95 / 83 | 88 / 81 | 93 / 83 |
| Type on 81 common locations | 73 | 70 | 71 |
| Role on 75 unambiguous common locations | 73 | 74 | 72 |
| Read and linked controls | 162 | 162 | 162 |
| Technical fingerprint controls | 148 | 129 | 157 |
| Source links | 1,744 | 1,509 | 1,924 |
| Server cycle, s | 254.292 | 383.366 | 201.516 |
| OCR, s | 31.398 | 86.410 | 36.449 |
| Detection, s | 187.625 | 231.793 | 137.400 |

[verified] All 28 added controls between the two 14.11 runs came from six upstream changes of Type and Role. Nineteen are on views outside the provisional Type reference, 16 on pp3/8 and three on p9. The remaining nine are on accepted top views on pp10/11/15. All attached Product View controls survived in both runs. The p4 plan and p7 bottom have wrong Types in both fresh runs despite matching in 14.10.

1. Merged fingerprint and rarity. Both 14.11 runs confirmed 1,188 document positions and all 162 controls. Both code versions reproduced exactly the same current 3,449 source links on these two inputs and TV Unit 2d14c39e. Local warm prepare_dimensions on e07b4f59 took 413 vs 425 ms including 13 ms for the new count, median of five per version after warm-up with cached geometry. Pair quality remains open.
2. OCR reuse. Offline replay on those three inputs matched 19,758 rows across versions, including ID, text, kind and links. Earlier controlled local work saved about 0.15 s per Floor 06 input.
3. Sheet-local refresh. The nested correction did not fire here. Keep the triggered 6b9a0e02 offline result (1,002 vs 9,790 rows).
4. Unit question. Neither version would ask on these inputs. Under the same archived inputs the reconstructed Discovery batches, prompt, schema, images and rows matched across versions for all 19 initial and retry requests combined. This does not imply identical live requests across different runs.
5. Shared vector reader. Three paired fresh local processes per version with two concurrent render workers, in AB/BA/AB order. Median render 4.25 vs 4.23 s, native 6.28 vs 6.75 s, later geometry 4.60 vs 1.14 s. Combined wall time 10.92 vs 7.89 s. Local images, public arrays, marks and geometry matched across versions. No external OCR or models in this test.

[verified] The first slowdown vs 14.10 split into OCR +55.0 s, Detection +44.2 s, other cycle time +29.9 s. Local page inspection varied 10.8 / 56.8 / 9.9 s. Summed Discovery call durations were 28.7 / 26.5 / 26.8 s. Render took 9.6 / 55.5 / 19.4 s with 15 pages and the same total bytes. Native join time was 4.36 / 0.003 / 0.25 s. No recorded cgroup throttling in render or RapidOCR snapshots. The cause of the fluctuation is unknown. The second run had zero additional group or pair review calls vs three in both prior runs, with one recompilation vs three. Registry assembly interval 43.78 / 31.37 / 0.37 s. These timings overlap. Do not attribute the 52.8 s gain to these code changes alone. See benchmarks/detection/checkpoint-14.11/repeat.md, three-runs.json and repeat-checks.json in the owner workspace.

## Detection 14.11 on staging, 30 December 2026

[verified] Keep the merged dimension work. Retest Floor 06 timing and upstream classification. Compare a1d50e5b and f709ab2e on 165cf7d7 with 406ac91a and 2d14c39e on cd80afad. Each source hash matches its reference. Both new cycles reached File Review, and all 101 delivered islands retained IDs, boxes, Type and Role from the input to 7.1. All images and input links passed the frozen verifier. One fresh run per document does not establish repeatability.

| 14.10 → 14.11 | Floor 06 | TV Unit |
|---|---:|---:|
| Issued islands | 95 → 88 | 13 → 13 |
| Matched, one-to-one CoreBBox IoU ≥ 0.50 | 83 → 81 of 85 | 13 → 13 of 13 |
| Type on common matches | 73 → 70 of 81 | 12 → 12 of 13 |
| Role on unambiguous common matches | 73 → 74 of 75 | 12 → 12 of 12 |
| Control readings with links | 162 → 162 of 162 | 20 → 20 of 21 |
| Controls in technical fingerprints | 148 → 129 | 16 → 16 |
| Independent technical positions | 983 → 861 | 16 → 16 |
| Server cycle, s | 254.3 → 383.4 | 45.0 → 46.4 |
| Detection, s | 187.6 → 231.8 | 35.2 → 34.1 |

[verified] Floor 06 lost reference matches for p8 cut and p14 plan. Sixteen controls on pp3/8 went from front_elevation to accepted architectural_plan, six on pp11/15 from top_view to out-of-reference floor_plan. Three came back on pp7/12 when detail cleared. These transitions preceded 7.1. Both archives retained all controls attached to Product Views (111/111 and 97/97). Across both files only one page/text reading changed, a new N on p15. TV Unit retained the front and both approximate 350 mm labels. The shelf still changed from section to photograph during Classification, and 30 mm was still unlinked.

[verified] Replay of the new OCR, final island inputs and PDFs through both versions reproduced all 1,509 and 16 source associations, values, units (cm and mm), occurrence IDs and span evidence. All 162 and 21 physical controls were confirmed in the document counts (1,188 and 21 positions). All counts matched persisted 14.11, weights within 1e-12. The technical subset and document frequency inventory have different scopes. No pair accuracy conclusion.

[verified] Floor 06 cycle +129.1 s. OCR +55.0 s, including render 9.6 → 55.5 s. The Discovery ledger interval grew 30.2 → 74.5 s, overlapping page validation. Inspection across sheets took 10.8 → 56.8 s. The p8 recovery model call itself took 1.6 s. Retest timing separately from pair scores. Owner artifacts are in benchmarks/detection/checkpoint-14.11.

## Detection 14.11, integrated offline replay against 165cf7d7

[verified] Private native packets matched the 14.10 public and OCR arrays and geometric spans on the 16 unique source pages. Opening drawings again was disabled for the 7.1 check. Run-local packets travel separately from the serializable inspection result. The original page reader remains available for a missing or corrupt sheet.

Five frozen runs from the two PDFs matched the original selected OCR records, explicit unit profile, Discovery input facts, region inventory, ordered 6.3 rows and delivery, normalized dimensions, source records, corrected Type and Role. In 6b9a0e02 only sheet 9 was refreshed. The merged inventory counts context positions without assigning a view. The first integration replay caught a shadowed document unit in contextual readings. After correction the frequency table matched calibration on all five inputs. The same fixed comparisons and selected cross-sheet scores matched the second calibration exactly.

| Input | OCR rows | Occurrences | Source IDs | Confirmed document positions | Comparisons | At 100 |
|---|---:|---:|---:|---:|---:|---:|
| a1d50e5b | 9789 | 990 | 1744 | 1188 | 254 | 13 |
| f709ab2e | 179 | 16 | 16 | 21 | 6 | 0 |
| 6b9a0e02 | 9790 | 1046 | 1830 | 1188 | 309 | 13 |
| 4a7b1025 | 9790 | 1010 | 1780 | 1188 | 264 | 14 |
| bda63860 | 179 | 15 | 15 | 21 | 15 | 0 |

The 528 archived position controls across repeats remain confirmed in the matching inventory. Saturation on the comparison pool moved from 80 to 40 of 848. One unassisted match or printed total no longer reaches 25. Review bonuses still apply to short views. Keep these observations separate from actual link accuracy, live model behavior and end-to-end latency. Check fresh Floor 06 and TV Unit runs on staging. Measure a new document before generalizing.

[verified] The integrated reader passed 14 synthetic checks, covering four rotations, six families of line endings or extensions, dense and raster input, the stream limit, and one page read each for a missing or damaged packet. Local Detection Gate verified 42 subblocks, 1,047 tests and three gate wrapper tests. The separate local UI Python suite passed 4,100 tests. The [candidate and staging gates](RELEASE_HISTORY.md) passed at cd80afad. The QA shell, build, route, health and Core revision matched the release. See the live comparison above. Pair accuracy is unverified.

Separate diagnostic runs reproduced three existing timing or UI assertions in test_agent_timing and one older test_detection_v121 recovery assertion on both 14.10 and the candidate with the staging profile. The latter passes in the default profile. They are outside the release selection. No unrelated fix or gate bypass.

## Detection 14.10, one vector extraction for 1.5 and 7.1

[verified] Local experiment at 165cf7d7 with PyMuPDF 1.28.2. A used
the production isolated native reader and lazy per-sheet span reader.
B used the filtered Discovery lines and lost 1,340 of 1,381 bindings
on each Floor 6 run, including all native tick intervals. Reject B.
C forwarded path geometry from the existing callback to 7.1. D used
the same transport and retained only single lines that can be a mark
or an axial rail under existing 7.1 rules. Both preserved compound paths
and matched every span, endpoint and level. D reduced Floor 6 private
transfer from 8.57 MiB with C to 2.55 MiB.

All 47 requested pages of five inputs from two PDFs used a single
get_cdrawings call each instead of two, without fallback. The public
arrays, private OCR marks, 4,143 geometric bindings, 3,077 occurrences,
5,385 source links, 69 levels and 80 chain matches matched. 14 synthetic
controls passed, including rotated and dense sheets, raster, oversized
commands, symbols, absent and damaged packets. 29 baseline tests passed.

| Median of local samples | A | D |
|---|---:|---:|
| Floor 6, native inspection incl. worker and pipe | 9.78 s | 10.83 s |
| Floor 6, geometry lookup and interval extraction | 7.01 s | 1.78 s |
| Floor 6, sum per trial | 16.91 s | 12.60 s |
| Floor 6, peak RSS of main process | 417 MiB | 176 MiB |
| Floor 6, peak RSS of isolated reader | 184 MiB | 181 MiB |
| TV Unit, sum per trial | 250.86 ms | 260.17 ms |
| TV Unit, additional matched-launch control | 262.48 ms | 258.06 ms |

Fresh processes, three paired Floor 6 runs and eight paired TV Unit
trials. Eight further TV pairs launched both arms with the experimental
loader. The prototype adds cold startup overhead. Inspection overlaps
rendering and OCR in the app. The local sums do not measure full cycle
latency. Fixed archived OCR and islands, no live or runtime change.
[Proposal] Integrate D with the per-page fallback and a shared definition
of the single-line predicate. Verify concurrent memory and join times.
Local evidence under benchmarks/detection/pdf-vectors-1.5-7.1/
report.md, metrics.json, verification.json and controls.json.

## Detection 14.10, Discovery unit question, 3.7 and 7.2

[verified] Offline comparison against 165cf7d7 with the approved OCR C
input in both variants. The candidate omits the old bare-value test,
[H] question, response field and vote collection. Explicit markers and
7.2 resolve() remain intact. No 14.10 runtime consumer of Discovery
unit votes was found. The legacy finish_profile helper has test callers.

All five saved inputs (47 pages, two PDFs) skipped the question. All
26 initial and nine repeated requests matched across local variants.
Archived page and prompt lengths and batch scopes matched. Locally
rendered image sizes differed by 3 or 9 bytes on eight historical
receipts. Both paths used the same images and fixed responses. Replayed
302 islands with matching IDs, geometry, Type and Role. Confirmed
29,727 rows, 3,077 occurrences and 5,385 links to sources through 7.3.

The question fired on 12 of 20 synthetic scenarios. Even contradictory
stub votes left final units and sizes unchanged. In a separate synthetic
case with 402 readings, dropping 264 prompt characters and 85 schema
characters changed the planner from two batches to one. Both Discovery
implementations produced identical results under controlled responses.
Retest live island stability on an input that actually used the question.

Median of per-run medians for the primary inventory, explicit profile,
optional hint and initial planning/schema work fell from 119.89 to
83.79 ms on Floor 6 and moved from 2.47 to 2.48 ms on TV Unit. Paired
alternating orders, 16 or 50 samples per input respectively. Excludes
image preparation, OCR, live calls, 7.2 and full Detection elapsed time.
18 existing focused tests also passed on the unchanged checkout.
[Owner decision] Remove the Discovery unit branch in the next deployment.
Keep both subblocks. Integration and live verification are pending.
Owner workspace evidence in benchmarks/detection/discovery-unit-3.7/
report.md, verification.json, synthetic.json and timings.json.

## Detection 14.10, sheet-local 6.3 refresh after 7.1

[verified] Five offline inputs at 165cf7d7 with the same approved OCR C
source on both sides. Reproduced the primary inventory order and 6.3
rows. Only 6b9a0e02 triggered the existing 7.1 correction. It switched
sheet-9-view-5 from front_elevation to title_block. Both refresh paths
changed the same 352 annotation lists and 18 OCR kinds. Ordered rows,
annotations, marks and formatted OCR matched byte for byte across paths.
Totals across the five inputs were 29,727 rows, 33,116 island links,
3,497 multi-island rows, 74 annotations and 96 chains. All 3,077 dimension
occurrences and 5,385 source references verified before refresh. Earlier
lab views were checked by ID because stored map order differs from the
application projection. The two 14.10 runs also matched persisted
dimension order and normalized boxes in final frames.

Only sheet 9 required 6.3 work again. Reprocessed 1,002 instead of 9,790
rows, reusing printed item marks. The local refresh won 12/12 paired
trials after warm-up, with alternating order. Median repeat time fell
from 366.78 to 34.71 ms. Including the shared first pass, 6.3 fell
from 734.83 to 403.15 ms. No second pass on four runs. Timers exclude
OCR, model calls, 7.1 through 7.3, common validation and final text
formatting. These are local measurements on two PDFs. Five synthetic
checks included multiple and unchanged sheets, mark and leader handling,
overlaps, chains and standalone notes. No live run or runtime change.
[Owner decision] Accept the local refresh for stamp Type and Role
corrections in the next deployment. Integration is pending.
Evidence in benchmarks/detection/ocr-stamp-pages/report.md,
verification.json, controls.json and timings.json in the owner workspace.

## Detection 14.10, OCR inventory reuse, experiment 1

[verified] Offline first-pass replay at 165cf7d7. Compare A (current),
B (one shared primary inventory and one full rebuild), C (one shared
primary inventory, append new paired readings, reapply reread decisions).
Five archived inputs from two PDFs, including both 14.10 runs. Full
builds across these inputs were 23, 10 and 5. All variants matched on
source IDs, order, text, positions, unit profiles, optional hint, input
to pairing, Discovery input and 6.3. Saved Discovery readings, candidate
regions and 29,727 island OCR rows reproduced exactly. C also reproduced
the archived 7.3 views, 3,077 occurrences, 5,385 source links, ledger,
exclusions and units. Four synthetic controls passed, including refreshing
the primary inventory after a recovered box and preserving ID gaps.

| Median of per-input medians, ms | A | B | C |
|---|---:|---:|---:|
| Floor 6, OCR inventory and profile | 484.95 | 368.46 | 338.95 |
| Floor 6, measured local steps | 1125.13 | 1015.10 | 980.87 |
| TV Unit, OCR inventory and profile | 8.13 | 5.97 | 5.35 |
| TV Unit, measured local steps | 18.66 | 16.47 | 15.84 |

All six orders, after warm-up. Six trials per variant per Floor 6 run
and 18 per TV Unit run. The wider timer includes local Discovery input
and initial 6.3 assembly. Saved responses, pairing output and islands
were held fixed. Rendering, provider calls, pairing and the downstream
dimension check were outside the timer. End-to-end impact is unknown.
[Owner decision] C accepted for the next deployment. Integration and
source revision checks are pending.
Retest retries and existing paired inputs. No runtime or manifest edit.
Local evidence in benchmarks/detection/ocr-inventory-reuse/report.md,
results.json and validation.json in the owner's project workspace.

## Detection 14.10, merged 7.3 and 7.4, offline calibration 2

[verified] The owner accepted the merger. The score conversion remains
a candidate. Fit one multiplier from 1,236 direct matched contributions
in 6b9a0e02, 4a7b1025 and bda63860. The within-run median ratios of
baseline points to unit-scale points were 7.7681, 8.8382 and 12.9164.
Freeze the median 8.838187493290917 before evaluating a1d50e5b and
f709ab2e. The same two source PDFs occur in both sets. The TV control
contributed just eight direct terms. No threshold or queue count entered
the fit. Keep normalized rarity for nomination. Apply the multiplier only
when converting matching evidence including printed totals to points.

| Fixed comparison pool | 14.10 | Trial 1 with 35 | Trial 2 with 8.8382 |
|---|---:|---:|---:|
| At 100 out of 848 | 80 | 300 | 40 |
| At 100 on the two later inputs out of 260 | 28 | 95 | 13 |
| One common value, no chain, score at least 25 out of 257 | 53 | 240 | 38 |
| Same subset with batch score at least 40 | 22 | 146 | 0 |
| Same-page short views with evidence at 25 out of 69 | 69 | 69 | 69 |
| At 25 across all inputs | 339 | 609 | 356 |
| Batch score at least 40 | 226 | 515 | 186 |

[verified] 96/96 baseline scores, 528/528 control checks, 5,385
unchanged source links, 1,817 direct terms and two printed chains.
No rarity inversions out of 32,315 within-run comparisons. All 32
synthetic checks passed. The 18 mm twice vs 6300 mm 48 times case scored
18.309 vs 4.011 before any short-view bonus. Floor 06 single-value
comparisons at 25 dropped from 78 to 11 on the later input. TV Unit
stayed at three due to the short-view bonus. The ceiling improved on
both files. Use the scale as a candidate. Link accuracy is untested.
The previously identified negative symbols in 7.1 remain in the counts.

[verified] With the new scale fixed the separate 7.9 ablation omitted
152 unused same-page comparisons and preserved all 156 cross-sheet
results and 90 selections. Local helper median savings ranged from 16 to
33 ms on three Floor 06 inputs. No cycle time estimate. Two-state fact
reuse preserved unit profiles on all five inputs. On the single corrected
sheet, a local 6.3 reclassification reproduced all 9,790 rows after
processing 1,002 rows. No live request, release or production change.
Private replay and receipts are under the owner workspace at
benchmarks/detection/dimensional-fingerprint-7.4/calibration.

## Detection 14.10, 7.3 and 7.4 experiment 1, offline only

[verified] The owner approved the three-way experiment and a duplication review of blocks 1 through 14. Code 165cf7d7. Five frozen inputs, two distinct documents. A reproduced all 86 and 10 saved QA graph scores. All modes preserved 5,385 source links, the 7.3 values, owners and position identifiers. Covered 162/162 Floor 06 labels on three runs and 21/21 TV Unit labels on two. Both approximate 350s count. The unlinked 30 mm label contributes once without acquiring an owner. All 18 synthetic checks passed.

| Variant | Rarer length scored lower / 32,315 | Different weights at equal frequency / 4,931 | At score ceiling / 848 |
|---|---:|---:|---:|
| A, 14.10 view frequency and existing weights | 5,528 | 3,747 | 80 |
| B, document frequency with existing bands and list | 5,351 | 3,629 | 74 |
| C, continuous document rarity with experimental 35 multiplier | 0 | 0 | 300 |

[verified] For each document the full distribution was repeatable. Floor 06 had 1,188 unambiguous positions across 188 lengths, plus eight disputed positions. TV Unit had 21 across eight lengths. The initial residual pass differed on 50, 60 and 600 mm. Reusing local vector consistency and excluding bare digits in unsupported text contexts restored agreement. The two previous 7.1 false symbol readings are still included, one of them rare. Do not equate repeatability with ground truth. Weights changed on 13/155 common Floor 06 lengths in A and zero in B or C. On the synthetic 18 mm twice vs 6300 mm 48 times, A and B scored 8.75 vs 40, C 72.507 vs 15.884. Keep the shared frequency approach for further testing. Retest the score conversion before integration. Pair quality is unassessed.

[verified] An independent baseline ablation preserved 156 cross-sheet rows and 76 selections without 152 unused same-page comparisons. The structured render selector and the parsed-label route agreed on all five label fixtures. The separate COCR inventory overlaps 7.3 on view, value and position for 162/191 readings in the fresh runs. Review the remaining 29 and all downstream references. Three and one Registry recompilations were observed, including render review. Their time is not a savings estimate. See the private workspace under benchmarks/detection/dimensional-fingerprint-7.4 for report.md, architecture.md, frozen inputs, scripts and verification.json. No new provider calls or deployment.

## 29 December 2026, Detection 14.10 frozen regression

[verified] Owner accepted 7.1 through 7.3 on staging at 165cf7d7 after both fresh runs below. These inputs are the baseline for 7.4. Existing dimension weights remain active.

[verified] Reconstructed page evidence and source geometry from the two 14.9 Floor 06 inputs and the 14.8 TV Unit control. The integrated path reproduced 1,038 / 1,003 / 15 positions, 1,046 / 1,010 / 15 readings and 1,830 / 1,780 / 15 source links with the same owners, mm, occurrence and ambiguity IDs as the accepted experiments. Units were cm, cm and mm. All 2,479 anchored sources retained their binding. One nested stamp was corrected in the first floor input. A preliminary replay had three extra readings because it used the labels before 6.3 enrichment. The released path consumes the enriched rows. Live results are evaluated separately below.

## Detection 14.10 staging, Floor 06 (a1d50e5b)

[verified] The 15-page source hash, QA build, prompt version, completed RFQ, OCR readback and File Review event agree. All 95 islands have crops and consistent ID, Type and Role. The live run had 9,789 readings. The 14.9 runs had one extra N on page 15. The 162 position controls were read and linked.

| Floor 06 | 14.9 6b9a0e02 | 14.9 4a7b1025 | 14.10 a1d50e5b |
|---|---:|---:|---:|
| Matched regions out of 85 | 78 | 78 | 83 |
| Issued islands without a one-to-one match | 14 | 9 | 12 |
| Type correct at the same 75 locations | 65 | 63 | 67 |
| Cycle time in seconds | 243.0 | 248.7 | 254.3 |
| Detection time in seconds | 170.7 | 170.3 | 187.6 |

[verified] Same-input ablation. Run the pre-Membership and Registry paths from d47f3fcc on the new OCR and final islands. Both represented 116 of 162 control positions. Only 111 were on their linked views. 14.10 represents 148 with their own links. All 111 eligible Product View controls were preserved. 37 are carried by sections. Keep the other 14 in the evidence package. Eleven are linked to plan types, three to detail-modified top views on pages 7 and 12. All 15 sections remain Supporting Evidence. The rerun retained cm, 50 views, 983 independent positions, 990 observations, 1,744 unique source references and 1,212 vector bindings on those sources. Three separate 125 labels above page 7 A_face have two sources each, consistent adjacent PDF spans and a single documented dimension envelope. They have no 6.3 link and no conflicting owner.

Keep the integrated handoff on this case. The improvement to 83/85 is a single upstream result. Recheck repeatability, page 1 cover fragmentation, oversized page 5 open view, detail modifiers and elapsed time separately. No claim about pairs or item grouping. Local artifacts live under benchmarks/detection/checkpoint-14.10, including the verifier and the frozen input for 7.4.

## Detection 14.10 staging, TV Unit (f709ab2e) and isolation of island effects

[verified] Fresh QA, File Review reached in the recorded cycle. The 13 crops, IDs, Types and Roles match the final inventory. The 14.8 control bda63860 had 15 predictions for 13 matched regions. The 14.10 run has 13 for 13. The 179 readings agree on text and page. Both runs scored 12/13 on Type, with different errors. The front is now front_elevation, Product View before 7.1. The one-axis override did not fire. Discovery found the shelf section, then Classification returned photograph before block 7. The 30 mm reading lacks a link in both runs. Its center is outside the shelf envelope. Do not infer ownership from a class change alone.

[verified] All 21 control dimensions were read. Twenty were linked. Four belong to text_notes. There was no live 14.9 TV control. On this exact OCR and set of views, 14.9 code represented 13 control positions at both stages. 14.10 kept all 13 and added two independent approximate 350 mm lengths and one 200 mm section measurement. All 15 Product View controls are present. Exact replay matched all 16 source references and the mm unit. The private combined index and verifier cover both fresh runs.

[verified] In both fresh traces the visual groups captured before prepare_dimensions (v5_9_proposal_decision_audit) and the final island records match across all 108 IDs, pages, BBox, CoreBBox, Type and Role. The Membership handoff also preserves all IDs, Types and Roles. The only path that can revise Type and Role in 7.1 is a nested stamp correction. It never fired in either run. The optional Discovery prompt switch is unchanged. These records do not support attributing any improvement in region matching to block 7. A single run per file cannot establish repeatability or statistical correlation. Keep the dimension changes, assess upstream variation separately.

## 29 December 2026, accepted staging baseline through Membership Input

[verified] [Detection 14.9](DETECTION_V14_9_STAGING_CHECKPOINT_2026_12_29.md) on Floor 06. Both runs read all 162 dimension controls and matched 78/85 regions. On the same 73 locations across the three 14.8 and two 14.9 runs, final Type scored 56, 55, 61 and 63, 61. With modifiers, Role on the 66 single-role locations scored 65, 65, 63 and 64, 64. Keep the strict reference. The one-axis TV Unit fix has frozen evidence only.

## 28 December 2026, accepted staging baseline through OCR rereading

[verified] [Detection 14.3](DETECTION_V14_3_STAGING_CHECKPOINT_2026_12_28.md) on Floor 06 matched 82/85 regions, enclosed all 162 dimension controls and accepted 64/79 types at locations shared with 14.2. Membership requires a separate ownership benchmark.

## 17 December 2026, staging baseline for Calculation

[verified] [Detection 12.5 and the closed 12.6 experiment](DETECTION_V12_5_STAGING_CHECKPOINT_2026_12_17.md). Apartment, same PDF, three runs on 17 December. Of 29 correct pairs, 13 repeated in 12.5 and 6 in 12.6. More pairs for item 10 did not give repeatable document-wide results. Keep 12.5 as the working baseline.

## Labor 7.1.7, accepted HSL baseline, 8 December 2026

[verified] Production `26d2cb34` returned 13 objects on Floor 06 and 9
on Floor 07. All 26 pages returned OCR on the first attempt, with no
timeouts or retries. Floor 06 had 60 registered islands and 54 attached.
Floor 07 had 38 and 33 respectively. Floor 07 P08 returned HTTP 200
at 17.152 s on the same payload that timed out twice on 7.1.6, and its
four views are attached to N70 Kitchen. Per-page manual counts, the
remaining omissions on Floor 06 and the Naming discrepancies are
recorded in the [accepted baseline](LABOR_V7_1_7_PRODUCTION_CHECKPOINT_2026_12_08.md).

## Labor 7.1.6, HSL Floors 06 and 07, 7 December 2026

[verified] Production `c360e51e` gave 13 and 9 objects, one per working sheet.
Floor 06 had 66 registered islands, 59 included, OCR 15/15. The comparable
7.1.5 run had 22 objects with splits on sheets 4, 13 and 14. Floor 07 had 34
registered islands, 30 included, OCR 9/11, four recovered with a retry.
P08 is a whole-page fallback with four technical views in the drawing.
P11 has three attached views and a separate annotation. Both runs completed
without invoking the local Membership recheck. The normalization repair was
verified offline with saved HSL IDs and Furniture replay. Treat the published
partition and coverage gaps as the baseline for future comparisons.
[Checkpoint and cases](LABOR_V7_1_6_PRODUCTION_CHECKPOINT_2026_12_07.md).

## V2.6 explicit pair fields, published 2026-11-19

Runtime fce5ffae, same Detection code as validated ef7c2b5d. Restore two
required View endpoint fields per evidence row, keeping pair coverage/grouping
rules and third physical witness separate. 100 focused checks passed. Fresh
local-process provider controls: Ada 2,2,2, exact {1,4,6,8}/{2,3,5,7}; Lev1
one/all six Views; Lev2 one/all four Views. All endpoints explicit, no rejected
coverage, no recovery. These five controls do not establish a stable failure
rate or production watcher behavior. Original failed nine-run series retained.
Final V2.6 local gate: 396 checks and five browser suites; exact-SHA full CI
44505984042 passed. Protected publisher promoted fce5ffae. Railway deployment
5da4c1f5-cbb6-4b91-82c2-2312e01f64b3 succeeded; actual Core/wrapper match V2.6.
Production Sign in observed, authenticated card acceptance not checked.
Owner renumbered prior e0b20646 attachment release to V2.5, preserving its
historical V2.4 build marker and test records. Evidence in handoff workspace:
`outputs/detection-v2.4-explicit-pairs-2026-11-19/REPORT_RU.md`.

## V2.5 controls (then labelled V2.4), 2026-11-19: 8/9 correct

Owner-authorized three trials per existing control, unchanged runtime `e0b20646`,
no application writes or deployment. Lev1: 1,1,1 with all six Views. Lev2:
1,1,1 with all four Views. Ada: 2,2,8. All reference drawing bboxes match
exactly (IoU 1.0), same original PDF hashes. Ada 3 Membership proposes the
correct two groups but cites three Views in the last proof row of each group.
The existing exact-two filter drops both proofs; missing View 2/1 coverage
rejects both entire groups, then singleton fallback emits eight objects.
Offline pure compiler replay of original saved responses reproduces all three
Ada outcomes and identical rejected-group reasons. The specific filter/compiler
and compact prompt predate the latest attachment rule. That rule has no inputs
in Ada 3 because no View has the exact isometric_technical class. Same-Sheet
returns the same four different cross-object pairs as good cases; no cross-page
coverage. Lev2 trial 2 correctly excludes one extra footer region.
The requested experiment is complete, repeatability remains partial. Nine
trials do not establish a stable failure rate. Repair is proposal-only, code
remains frozen. Evidence: handoff workspace
`outputs/detection-v2.4-isometric-repeatability-2026-11-19/REPORT_RU.md`.

## Labor V2.4, original isometric class with attachment-only ownership, 2026-11-19

Candidate `e0b20646` restores latest Labor V2.4 `551577c3` and preserves the
`isometric_technical` classification. Its Membership role follows existing
render attachment: one proven ordinary technical anchor, no standalone object,
no attachment-only bridge, no extra isometric model/recovery calls. Original
Discovery, OCR and Same-Sheet authority remain unchanged.
84 focused regressions and local full gate (380 Python checks, five browser
suites) pass. One fresh Lev1 gives the exact one-object/six-View partition,
including both original isometric_technical Views attached. One fresh Ada gives
the accepted two objects with {1,4,6,8} and {2,3,5,7}. Fresh Lev2 external
transfer was automatically rejected; its unchanged saved response passes offline.
Three saved Lev1 replays use recorded valid technical/attachment witnesses with
translated IDs, not fresh replies to the new prompt. The known five-object Ada
failure is deliberately unchanged: its perspective class is different.
This verifies the bounded policy and two fresh controls, not a stable failure
rate or elimination of every Membership split. Exact-SHA full CI 44497759509
passed; protected publisher published this same runtime. Railway deployment
8e321629-e127-4d08-ac69-6408b8f5a5f1 succeeded, actual Core and wrapper match
the isometric-attachment V2.4 marker. Production authenticated card not tested.
Evidence: `outputs/object-card-v2.4-isometric-attachment-2026-11-19/REPORT.md`
in the handoff workspace.

## Estimation Labor downstream checkpoint, 2026-11-17

Labor V1.2.15 is owner-accepted at `estimation-labor-v1.2.15-2026-11-17`. The saved Parts handoffs
for Lev1, Lev2 and the two Adda objects replay through the CNC comparison.
The [downstream benchmark](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#labor-v1215-production-checkpoint) records sheet shares, part
counts and both cost totals. This evidence covers Calculation on saved
Parts and makes no new Detection accuracy or timing claim.

## Lev1 handoff to Estimation 9.17, 2026-11-13

The failed 9.16 production input preserved all six Island boxes but
omitted the V01–V04 relationship. With that saved handoff, the 9.17
control recovered the drawer case, the frame and the supported table
without restoring the edge in Detection. Fresh 9.17 Upload
`run_037c9562735b4213854d5fd44f7e611e` matched all six boxes and
restored V01–V04. The three Block envelopes matched the control.
The support handoff and purchase differences are recorded in the
[Estimation release record](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#estimation-917-front-and-supported-tabletop-recovery).

## Lev1 production repeatability, 2026-11-13

Three fresh Lev1 uploads on Estimation 9.12 through 9.14 took the Ada
single technical sheet route. OCR found six graphic regions and no
strong source object code. All six Views `P01.V1` through `P01.V6`
belong to one object with identical bounding boxes in all three runs.
The [Estimation 9.14 checkpoint](ESTIMATION_V9_PARTS_CHECK_RELEASE_2026_11_12.md#estimation-914-production-checkpoint)
records the exact runs, timings, costs and private evidence archive.

## V8.4.29, restored Ada Discovery and Membership

Adda matched 01/04/06/08 and 02/03/05/07 in four of four runs with
fresh Haiku 4.5 and Sonnet 4.6 replies on saved OCR. The eight View
boxes matched across all repeats. Lev1 retained six Views in one object.
Lev2 retained four Views in one kitchen and attached the render.
All six outputs reproduced offline. Fresh authenticated Upload remains
open. See the [checkpoint](DETECTION_V8_4_29_ADA_HAIKU45_CHECKPOINT_2026_11_13.md).

## V8.4.27, primary render ownership on the same sheet

Fixed-input Floor 06 experiments replayed the saved OCR, Discovery and
Conflict Resolver for `run_4fd8d09b885f4e92b0a3e50dff983496`. The
Conflict Resolver originally admitted the two P03 thumbnails as
technical elevations. P04 and P07 each supplied a dimensioned drawing
with a render label. The role review compared crop pixels with the
fixed inventory and changed only confirmed drawing/render role errors.
The high-resolution review corrected both P03 thumbnails, both
dimensioned drawings, and the mislabeled P04 interior render.

The whole-document Membership prompt still emitted zero positive render
decisions on the corrected roles. A focused same-sheet request on those
inputs emitted four valid attachments. Replaying the previously rejected
positive replies after registering their canonical visual sources
confirmed the missing-source failure and recovered all four edges.

The candidate now sends same-sheet render ownership to its own first
comparison using detailed crops from the source PDF. A second comparison
requires a materially tighter technical crop or a smaller set of renders
whose first reply supplied no decision or visual witness. Recompilation
reuses captured role and attachment replies. The established document-wide
render route handles renders whose sheet supplies no comparable technical crop.

The first comparison on the fixed Floor 06 inventory attached P03.V1
and V2 to the shelving elevation V9, P09.V5 to V3, and P09.V6 to V2.
The tighter technical crop resolved P13.V7 to V2, corroborated by the
paired straps beside the cushion seam. Registry published all five
links, 64 Views before exclusions and 23 objects. The first P03 reply
marked the two newly corrected thumbnails V10 and V11 unresolved
with blank witnesses. A separate request reusing all other responses
reviewed only those two renders. Both remained unresolved because the
model could not confirm the sequence of braces against the elevation.
The candidate passed 265 Detection tests. Floor 07 was replayed offline
with a simulated role-review abstention.

## Ordinary same-sheet render review candidate on V8.4.26

The V8.4.26 Floor 06 primary review sent 75 images and about 41,000
input tokens. On P03 its ordinary semantic facts saw the recurring
shelf topology between renders, including one incorrectly labeled as
a section. Its dedicated decisions omitted a positive render-to-facade
link and gave blank witnesses for its abstentions. Those replies leave
the model's reason for each abstention unknown. The archived focused
review of roughly 4,000 input tokens named a specific shared feature
and selected the technical elevation.

In candidate validation, the fresh primary reply linked an admitted
P03 render to itself (request `req_011CgxoergQwsdDuWDtq5vzf`).
The V8.4.26 validator aborts on that row. The candidate keeps the
rejected row in the audit and makes the known render eligible for
same-sheet review. The focused review compares the fixed crops and
requires a distinct visual feature with an actual technical target.
It runs after ordinary technical Membership recovery to avoid changing
which technical Views receive that recovery. Valid primary links stay
in place. An abstention or failed optional review supplies no edge.

Fresh Floor 06 `run_4fd8d09b885f4e92b0a3e50dff983496` completed
OCR, all 15 sheets, Registry, Naming, and Document Identity locally.
It retained 64 Views before render exclusion and published 25 objects.
The focused stage reviewed six sheets in 15.57 seconds, using 20,907
input tokens and 5,803 output tokens. It attached zero of the nine
pending renders. Exact request replay reproduced the same 25-object
partition on V8.4.26 and the candidate using the fresh recognition
inputs. The candidate also replayed all focused replies.

At P03 the focused reply recognized the shelves and diagonal supports
on the actual elevation V9. It kept V1 unresolved while also treating
shaded crops V10/V11 as possible competing items. Visual inspection
confirmed both are renders classified as technical details and
published together as their own object. P04.V1 and P07.V1 are
dimensioned line drawings incorrectly classified as renders, so both
were excluded. The experiment verifies the review path but misses the
attachment outcome. The evidence points to role validation before
technical Membership as the next experiment.

An exact archived Floor 07 Discovery and Membership replay gives the
same 12 groups and P11 membership on V8.4.26 and the candidate, with
zero render requests. The separate saved production compiler replay
preserves the nine-object result including all three P11 Views.
These controls use different saved recognition inputs. Fresh Floor 07
verification remains open.

## V8.4.26, single-dimension Fingerprint weight

Restore the V8.4.21 Fingerprint weight on the V8.4.25 runtime. The
V8.4.25 compiler reproduces the full saved partitions for Floor 06
(`run_b9dd81d69a1f4698b0f97385047eb534`) and Floor 07
(`run_1439f67492ed4bf9a6c7fd8b93451f54`). On the same inputs V8.4.26
preserves all 20 Floor 06 objects and their View membership. On Floor 07
it joins P11.V1 (3490 mm) to the confirmed V2/V3 group, which provides
two independent 3450 mm readings. The accepted link increases from 35
to 40 points and Floor 07 goes from 10 to 9 objects. Every other
component and all render exclusions match the saved results.

The replay used the recorded Views, dimension inventory, semantic
evidence, and anchors. Two fresh owner Uploads reached File Review on
the exact production build:

| File | Production run | Sheets covered | Views | Published objects | Unattached renders | Processing |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| HSL Floor 06 | `run_3ad259c296d74631a2cb7d0db8ad5848` | 15/15 | 62 | 17 | 9 | 152.26 s |
| HSL Floor 07 | `run_b124d3c31da341a3a80df29bc5e2eb18` | 11/11 | 33 | 9 | 0 | 92.33 s |

The fresh Floor 07 run joined all three P11 Views. The 3450/3490 mm
pair has a 35-point raw match and an effective 40-point accepted edge
under the complementary short Fingerprint rule. Floor 06 has four
objects on P03 and two on P14. The fresh 17 versus 20 counts compare
different recognition runs. The fixed-input replay preserves all 20
groups. One fresh run per floor leaves repeatability open.

On Floor 06 P03, V11/V12 show the same three horizontal shelves,
triangular supports, and dark rectangular openings as V9. The archived
Haiku 5.5 same-sheet render review attached both crops to that elevation
in `run_9c65b206c324472bb528a042f90ecf67`. An earlier focused run
`run_e1f8b4ad645f451ea4827d1d4c8b848e` turned two general-review
abstentions into links to the same elevation. V8.4.26 has no dedicated
second render review after the abstention. Its ordinary semantic facts
match V11/V12 to V1, a render classified as a technical section, while
the dedicated decisions supply no link to V9. The two older production
runs that grouped all thumbnails with the main P03 object include a
misclassified render target. See the
[full checkpoint](DETECTION_V8_4_26_PRODUCTION_CHECKPOINT_2026_11_12.md)
for the run IDs, evidence archive and rollback instructions.

## V8.4.25, native PDF worker and bare dimension unit vote

Based on the restored V8.4.17 production runtime (`23ed2d0`). Restore
the native PDF worker diagnostics and fresh interpreter from V8.4.20
and V8.4.22, plus the bare dimension unit vote from V8.4.19.

The V8.4.17 owner trial read 1,347 native spans on Floor 06 and timed
out with zero spans on Floor 07. V8.4.25 returned all 15 pages and 1,347
spans on Floor 06, and all 11 pages and 969 spans on Floor 07, twice
per file with four concurrent local inspections. Every worker exited
with code 0 and logged launch, read and result transfer. The deadline
remains 45 seconds. Replaying unit inference on the archived Floor 07
reading that included sheet number 707 switches the inferred unit
from millimeters to centimeters. Fresh production Upload grouping is
pending. The rollback tag is
`detection-v8.4.17-restored-production-2026-11-11`.

The V8.4.17 owner trial restores the production code at `b159eca`,
tagged `detection-v8.4.17-native-dimension-chains-production-2026-11-11`.
The previous production release is preserved at `0784482`, tagged
`detection-v8.4.24-render-abstention-production-2026-11-11`.
Fresh owner Upload verification is pending. See the V8.4.17 section
for the historical Floor 07 result and the geometry replay controls.

## V8.4.24, render abstention validation on the V8.4.19 baseline

The restored V8.4.19 Floor 06 production attempt at 19:57:04 UTC
confirmed all 15 Discovery pages, then failed in Membership Review
validation. Haiku 5.5 request `req_011CgwjKaUqcNFPEhNLz6Bvx`
returned an extra `no_match` row for technical elevation
`v641-b01-003` on P03. The row had no target, no evidence, and a blank
witness. V8.4.19 rejected it solely because its witness was blank.

Replaying the captured production rows against V8.4.19 reproduces the
same error. V8.4.24 records the extra abstention for audit and produces
the same nine render decisions and zero render links as the control with
the extra row removed. Positive attachment validation, technical
grouping, and provider prompts and budgets are unchanged. This replay
verifies the failed validation stage; fresh Upload grouping is separate.
The rollback tag is `detection-v8.4.19-restored-production-2026-11-11`.

## V8.4.23, supporting technical View first links

Release tag `detection-v8.4.23-supporting-view-links-production-2026-11-11`.
Production rollback is
`detection-v8.4.22-native-pdf-worker-production-2026-11-11`.
The owner rejected V8.4.23 after the first production run. The rollback
restores the exact V8.4.22 runtime from `e734f61`. The experiment and
production audit are preserved for reference.

Fresh production Floor 07 Upload `run_dec2d75b92b845bc873b65f969664514`
completed File Review and Naming with nine objects and all 11 pages
confirmed. The native PDF worker returned 969 text spans. Discovery
returned one `elevation_set` per working sheet. The previous production
run on the identical PDF returned 33 separate object Views. All 33 old
core boxes fit inside the new sheet-level cores. The cover and whole-floor
plan were discarded as document context. A P11 title-block strip was
also excluded as a candidate region. No published render or technical
View was removed at the later publication step.

The same-page review had zero final View pairs, versus 51 in the prior
run. The 28 cross-page Fingerprint relations remained supporting only.
There were no accepted merge edges. P11 stored the 3450 mm and 3490 mm
readings under one View. Production first-link verification is
inconclusive because Discovery collapsed the separate Views upstream.
The saved per-sheet comparison is `page-audit.json` beside the V8.4.23
production run audit.

Local rollback tag
`detection-v8.4.22-before-supporting-views-checkpoint-2026-11-11`
points to `985721e`. The experiment uses the existing ordinary same-page
Fingerprint graph and the native dimension spans. A technical View can
seed a two-View package when it is shallower, has lower foreground occupancy,
has one to four distinct dimension positions, and has no separately owned
non-dimension evidence. An exact printed full extent or measured chain
must agree with the primary View along the same axis and at both ticks.
Competing same-sheet owners, contradictory full extents, and blocking
proofs prevent admission. The new edge preserves the Fingerprint score.
The existing short-Fingerprint rule can attach an additional independently
supported View. Generic batch confirmation runs before this first link.

The frozen V8.4.22 production replay `run_9c7cecadb23648eaa5505209540e8819`
reproduces the published 10 groups exactly. With the experimental rule it
returns 9 groups. P11.V2/V3 join at 87.5 from independently owned 3450 mm
spans, and the existing one-position rule attaches V1 at 40. The other
sheets retain their exact View memberships. The saved V8.4.22 local Floor
07 run already has this package and retains all 12 groups. The two Floor
06 replays retain all 17 and 25 groups and their exact memberships,
respectively. These counts do not meet the Floor 06 grouping objective.
The replay classifier took under 0.2 seconds on each saved input with
rendered pages and cached native geometry.

The older V8.4.20 replay uses the current short-Fingerprint policy, which
attaches P11's plan even with the experimental first link disabled.
Its original published membership therefore differs from the replay
baseline, and it is excluded from the exact-reproduction claims.

Fresh local Upload `run_0ce12d2dd8c346e79009d78fd50f20e2` completed
Floor 07 with live Mistral and Haiku calls, 11 confirmed sheets, 969 native
text spans, 33 Views, and 9 named objects in 87.466 seconds through Detection.
All three P11 Views were in one package. This run already had an accepted
model proof, so the first-link rule did not affect its partition.

Fresh local Upload `run_4c704d2537de4270bc03107051101de6` completed
Floor 06 with 15 confirmed sheets, 1,347 native text spans, 49 Views, and
13 named objects in 179.163 seconds through Detection. Discovery used
two batches. Replays with the rule enabled and disabled reproduced the
exact published partitions and exclusions of both fresh Uploads.
The run summaries and fixed-input comparisons are in
`output/detection-supporting-view-experiment-2026-11-11/` in the project
workspace.

Native PDF fixtures cover exact and chain-derived full extents, independent
items of equal width, a competing owner, an independently labelled part,
conflicting extents, renders, two supporting-only roles, and blocked or
transitive merges. The selected regression suite passed 386 tests.
The release check passed 388 tests. Its one dependency-list assertion
also fails on the exact V8.4.22 baseline. The release retains the same
dependency and build files.

## V8.4.22, native PDF worker startup

V8.4.21 production run `run_35b253130e314e7fb9a19ace46ef8d31` reached the
45-second timeout with a child PID and no `worker_ready` mark. A controlled
threaded reproduction held a lock and blocked the forked child before its
entry point, yielding the same launch marks and empty native evidence. The
new launcher executes the same inspection in a fresh Python interpreter,
keeps the evidence pipe and progress marks, and reaps the worker on failure.
The timeout remains 45 seconds. The controlled reproduction demonstrates
the fork failure mode. The specific production lock was not observed.

The new worker read Floor 07 with the parent lock held in 2.23 seconds.
Three concurrent checks per floor returned consistent output: Floor 06
15 pages and 1,347 native text spans, Floor 07 11 pages and 969 spans.
The healthy V8.4.21 and V8.4.22 workers returned identical text blocks,
graphic regions and vector evidence on both PDFs.
All 252 selected regression tests passed.

Owner production run `run_9c7cecadb23648eaa5505209540e8819` on V8.4.22
confirmed all 11 Floor 07 pages, 969 native text spans, and 13 graphic
regions. The worker reported readiness, completed the read and transfer,
and exited with code 0 after 6.718 seconds. The OCR stage took 13.209
seconds. This is one fresh production verification of native PDF reading.

The same production run published 10 objects from 33 Views. P11 was the
only split sheet. No View was classified or excluded as a render. P11.V1
was excluded as an unattached mounting plan. V2 and V3 both retained 3450 mm
and scored 87.5, identical to the V8.4.20 production run that joined them.
V8.4.22 received a three-View hypothesis whose citations combined an OCR
fact ID and a View ID with an equals sign. The semantic compiler rejected
all four facts derived from that hypothesis as unknown source facts. With
the same dimensions and the prior verified pair evidence cited against
current sources, the offline replay joins V2/V3 and attaches V1 at 40.
The replay is stored as `p11-link-replay.json` next to the production audit.

Fresh local processing with live Mistral and Haiku calls completed Floor 07
as `run_d250b8fb7f0d4304aa624c608b6bc63e`, confirming 11 sheets and 33 Views.
The two 345 measurements and the 349 measurement reached Fingerprint.
P11.V2/V3 joined at 93.75 dimensional points, and the one-position rule
attached V1 at 40 with independent 345 measurements in both Views. The
document published 12 objects in the harness. P05 contributed four groups:
its 100-point V1/V4 edge had no accepted proof to initiate the merge. This
run verifies the PDF and P11 fixes and misses the 9–10 object target.

Fresh local Floor 06 run `run_72d682899bac46418a2f56cccdd80f63` read all
15 sheets and 1,347 native text spans. It completed with 52 Views and 25
objects. On P13 it retained seven Views and 20 of the 21 prior pair scores
exactly, and improved the remaining score. The prior run accepted six
topology and geometry facts on P13. The new run accepted none, and P13
published six objects instead of two. Floor 06 grouping remains open.

## V8.4.21, one-position Fingerprint weight

The short Fingerprint covers one to four dimension positions. A stable,
source-backed one-position match within the existing 2% tolerance receives
the strongest pair bonus. The pair bonus stays below the 40-point batch
threshold. A single large dimension can reach 40 for attachment when two
independent peer measurements support it in the same already confirmed
same-sheet package and no competing target has a matching dimension.
Both peer measurements must have distinct source facts.

Frozen V8.4.20 Floor 07 production evidence
`run_9b2068aee6dc4415a00bf6c8e009f941` attached N76B's P11.V1 plan at 40
points, up from 35. The two 345 measurements came from separate elevations.
All 9 objects remained, and only P11 membership changed. Saved full
registry replays preserved the Floor 06 partition and produced the same
P11-only improvement on Floor 07. The controls reject a competing
destination, duplicate evidence, a blocked pair and an out-of-tolerance
reading. All 438 selected regression tests passed.

The owner's fresh V8.4.21 upload was Floor 06,
`run_db80fb8ff10c4a1c8ef8a0ab01dce8ec`. It confirmed all 15 pages and
published 17 objects from 58 recognized Views. Compared with the historical
13-object target, P03 had two additional groups, and P07 and P13 had one
each. The V8.4.20 and V8.4.21 compilers reproduced the identical fresh
partition on the same frozen inputs. The only one-position bonus raised
P09.V2/V4 from 5.12 to 20.48 and did not enter commercial membership.
The strongest between-group dimensional scores on P03, P07 and P13
were 7, 32 and 35.625. PDF inspection completed all 15 pages with exit
code 0 and returned 1,347 text spans.

Floor 06 split-sheet diagnosis on the same saved run:

- P03 Discovery labeled the render block V1 as an elevation. It received no
  dimension facts or accepted joins and bypassed the render-only publication
  gate. The lower-left detail V4 reached 7 points. V8.4.12 attached that same
  detail by dominant-page context after excluding the renders. The new run
  had two standalone Views alongside the six-View package, so that rule did
  not run. V8.4.13 grouped the render area with technical drawings inside a
  single Discovery View. The earlier autonomous pixel review of the same
  PDF (`run_e1f8b4ad645f451ea4827d1d4c8b848e`) did attach two separate P03
  render Views to the shelf elevation. The proof was the same sequence of
  triangular brackets and dark rectangular openings. The V8.4.21 role
  error kept the render block out of that comparison.
- P07 V2/V7 matched 31 once for 15.625 points. V4/V7 and V5/V7 matched 60
  and 70 for 32 points each, below the 40-point batch threshold. V8.4.12
  recognized V1 as technical and attached V7 to the resulting six-View
  package through dominant-page context. V8.4.21 classified V1 as a render
  and the separate render pass returned `no_match`. V1 was excluded,
  leaving five Views in the package. The V1 crop has identical core bounds
  in the two runs. The V8.4.22 local run repeated the five-View package and
  separate V7 with healthy native PDF extraction.
- P13 V2 matched V3 and V6 at 10, 25 and 36 for 35.625 points per pair.
  Topology and geometry joined V3/V6 to each other, with no accepted
  semantic link to the other package. V8.4.13 supplied those cross-package
  links through geometry and topology and published all six Views together.

The owner's fresh Floor 07 upload `run_35b253130e314e7fb9a19ace46ef8d31`
confirmed all 11 pages and published 10 objects in 83.445 seconds. P11 was
the only split sheet. Discovery retained 11 Views versus 32 in the V8.4.20
witness. The native PDF worker reached the deadline without sending
`worker_ready`. It returned zero native text spans and graphic regions.
On P11, coordinate OCR read 345 on V2/V3 in the post-registry audit. All
three P11 Views had empty compiler dimension inventories and every pair
scored zero. The location plan V1 was excluded and V2/V3 published as
separate objects. Both 349 and 345 are present in the original PDF text
layer. The fresh run meets the count range, with P11 attachment and View
recall still open.

## V8.4.20, native PDF worker telemetry

The existing OCR usage event now records three marks under
`ocr_result.native_pdf_inspection.worker_telemetry`. Launch records worker
readiness and PDF open. Read records the current source and page, the last
completed page, text span count and worker CPU time. Transfer records send
and receipt. The parent also records the worker exit code and last phase.
The 45-second wait, V8.4.19 unit vote, and Detection logic are unchanged.

The test PDF returned all three marks through the default OCR entry point.
A forced timeout during page 2 text reading retained the completed page
and text count. A forced timeout while preparing the result retained the
transfer mark. All 436 selected regression tests passed.

Owner production run `run_9b2068aee6dc4415a00bf6c8e009f941` saved 9
objects and names from 32 Views in 97.660 seconds through the processing
cycle. Discovery recovered P11 and confirmed all 11 pages. P03 through
P11 each published one object. N57 retained all six Views and the
22 + 88 = 110 chain. N60 joined all three Views, with a 100-point V1/V3
match and accepted topology evidence. N76B retained both elevations
(P11.V2/V3, 87.5) in one object. Its location plan P11.V1 scored 35
against each elevation and was excluded as unattached. No presentation
render was excluded in this run.

Production persisted all three worker marks. The PDF opened after 0.042 s,
all 11 native pages returned 969 text spans, and the parent received the
result after 5.559 s with exit code 0. The unit was cm and Fingerprint
retained 682 occurrences. This confirms production instrumentation on
success. The historical 45-second timeout did not recur. See the run
summary under `output/detection-v8420-native-pdf-telemetry/production/`.

The production code is frozen at `e7ea4ff` under
`detection-v8.4.20-floor07-nine-object-checkpoint-2026-11-11`. The local
checkpoint manifest records the exact file hash, run, release receipt
and evidence digests.

The recorded compiler comparison explains the two remaining admission
cases. N76B P11.V1's 349-to-345 match passes 2% tolerance, but each link
scores 35 and carries the same single source measurement. The
dimension-only attachment to a confirmed package requires 40 points.
The separate short-Fingerprint rule requires two distinct exact matches.
Raising one edge to 40 in isolation demonstrated the gate.

N60 P05.V1/V3 scored 100 in both V8.4.17 and V8.4.20. The independent
dimension anchor found one exact large extent (2480 mm), without a
second exact large extent or corroborating sequence. V8.4.17 confirmed
V1/V2 in the late local review after batch expansion. That review adds
the proven pair with batch expansion disabled. Replaying the same late
proof in the primary compiler joined V3 through the 79.075-point V2/V3
edge. V8.4.20 had accepted topology evidence in the primary compiler.
Removing all P05 semantic facts reproduced the split. The replay is
stored next to the production run summary.

## V8.4.19, require agreement before inferring bare millimeters

In the absence of an explicit document unit, millimeters now require at
least two independent readings above 600 and more than 10% of the eligible
bare readings. Duplicate OCR observations of a printed label count once.
A large measurement remains available to Fingerprint under the chosen
unit. Explicit units, the halo exclusion for unit inference and the
existing centimeter fallback still apply.

Floor 07 production run `run_613ee950a7e84d23a02608323ed1349b` had one
reading over 600 among 677 candidates under the old rule: the printed
sheet number. The saved evidence replay with the new vote stays in
centimeters, raises same-sheet 100-point pairs from 2 to 20, and publishes
13 groups instead of 23. Exact request replays on Floor 06 and Floor 07
preserved the V8.4.18 partitions, 26 and 9 groups respectively. All 430
selected regression tests passed. Fresh full Floor 07 Upload
`run_b1e959a508c243e6bf935a1125c0e674` confirmed all 11 pages, retained
33 Views, chose centimeters and saved 9 object names in 114.935 seconds
through File Review. The unattached P11.V3 technical detail was excluded.
The same fresh inputs and archived replies produced the identical
nine-object partition under the previous unit inference. The real
improvement is the controlled 23-to-13 result above. In the fresh run,
the dimensioned P11.V2 elevation was classified as an unattached render
and omitted under both unit rules. Floor 07 object count alone does not
establish complete evidence retention on P11.

In the separate 17-object run `run_d0c489bd78ce44c18f0c79db004a0274`, Mistral
returned all 11 pages and the native PDF inspection hit its 45-second
deadline. Restoring native text from the matching file hash with the same
Views and membership evidence yielded 10 groups. The N76B supporting
detail was excluded after Membership in both production runs. Fingerprint
scored all its retained same-page peers and 29 or 28 cross-page peers
respectively. All cross-page scores were zero.

## V8.4.18, exclude unattached supporting technical Views

Ordinary Detection keeps supporting floor/location plans and technical details
available to Membership. A supporting singleton stays in the audit but does
not become a Registry object. Attached supporting Views remain evidence of
their product. A fabrication plan, elevation, or section may still describe
a product on its own. Dimension scores and merge admission are unchanged.

Replaying publication from V8.4.17 Floor 07 production run
`run_52135628283f4164882efb9c3be04158` retained all 32 recognized Views in
its audit and published 10 products instead of 11. Only P11.V1 (`floor_plan`)
was excluded. V2/V3 stayed together, their 35-point links to V1 remained
available to Membership, and N60 V3 stayed separate at Fingerprint 100.
The exact saved V8.4.16 Floor 07 Registry replay also excluded the same
unattached depiction classified as `technical_detail` and kept the attached
floor plan. Floor 06's complete partition was unchanged in exact replay.
Fresh Floor 07 run `run_ed22d52f660e4a4ab5da642857a7030e` completed all 11
pages and saved 13 names. Discovery classified the N76B location detail as
context, so the publication rule had no singleton to exclude in that run.
An exact replay of those same responses with the publication rule disabled
returned the identical 13-object partition. All 429 selected regression
tests passed. Artifacts are under
`output/detection-v8418-unattached-technical-views/`.

## V8.4.17 candidate, native dimension chains

Ordinary PDF Detection can compare a chain sum with a printed total in
another View on the same sheet. Each label must fit a native segment with
end ticks. Consecutive segments must share the same tick and have consistent
scale. The printed total must be on a separate span on the same axis. The
Dimension Graph records the labels and tick coordinates, caps one derived
total at 35 points, and does not reuse a fact counted by printed Fingerprint
matches. Native vector spans are cached within the current RFQ.

Floor 07 production evidence `run_296b14b143d2402bbf01eb660ec5ec39`, N57:
P04.V5's native vertical 22 and 88 share the PDF tick at (1204.5, 984.7)
points. Their sum matches the printed 110 in P04.V6. The same saved
Membership evidence reproduced the two original groups at 14 points. The
new score of 49 attached V5 to the existing group and produced one group
with all six Views. The exact V8.4.16 Registry request and reply replays
retained both archived partitions, 26 objects on Floor 06 and 10 on Floor
07. The N57 test changes a previously split case, while the Floor 07 full
replay preserves the already joined case.

Geometry processing on the archived inputs took 3.135 seconds on Floor
06 and 1.825 seconds on Floor 07. Reusing the cached spans took less than
0.02 seconds in both cases. All 424 selected tests passed. Geometry does not
request another model call.
Evidence: `output/detection-v8417-dimension-chains/`. The source PDF must
contain usable vector lines and ticks. Production is on `b159eca`.
Railway and the public wrapper passed release checks. The release receipt is
`output/detection-v8417-dimension-chains/deployment-receipt.json`.
Production Floor 07 run `run_52135628283f4164882efb9c3be04158` confirmed all
11 pages with no Discovery recovery. It published 32 Views and 11 objects.
N57 P04.V5/V6 scored 49 with the valid 22 + 88 = 110 witness, versus 14
without it. The frozen compiler kept V5 separate when the witness was
removed. P04.V1/V4 also gained 25 points from a false 28 + 4 + 70 = 102
witness. The PDF text layer joined the adjacent 10 and 2 labels into 102.
The extractor dropped the 2.28-point span between the ticks and bound the
combined text to the 10 span by its centre. Removing that witness preserved
all six Views in the same object. On N60 P05.V3/V1, 64 + 33 + 60 + 91 = 248
was found during geometry replay and was excluded from scoring because
some labels were already counted by Fingerprint. The pair remained at 100
and V3 remained separate. Production evidence is under
`output/detection-v8417-dimension-chains/production/run_52135628283f4164882efb9c3be04158/`.

## V8.4.16 candidate, ordinary Discovery page verification

The historical Floor 06 empty response and Floor 07 omitted coverage row
were reproduced at the application boundary by injecting the recorded
failure shapes. The provider replies from those production incidents were
unavailable. In a live A/B with the older production OCR that selects three
batches, the first seven pages used the full 8,192 output tokens and returned
truncated JSON with adaptive thinking. The identical request with thinking
disabled returned all seven pages with 5,515 tokens. Ordinary Discovery now
disables thinking in initial, geometry correction, and recovery calls.

The old coverage array could be valid JSON with a page absent. The provider
schema now requires a key for every supplied page and a list of Island IDs
for each key. The runtime verifies those IDs against the returned inventory.
On the same fresh Floor 07 input, an experimental boolean page map labeled
P04 through P11 empty. The required per-page ID lists returned Islands on
P04 through P11 in one call at the same 12,288-token limit (7,742 used).
The boolean map was discarded. The existing bounded recovery verifies missing
or source-contradicted pages before Membership. Unresolved coverage prevents
publication, and a previously saved partial run cannot open its object list.

Both final Upload runs used fresh OCR and completed Detection, persistence,
Document Identity, and Naming in an isolated persistence harness. Discovery
finished without coverage recovery in either run:

- Floor 06 `run_11bc6c628f1340af81bd9fdb99cc15c2`: 15/15 pages confirmed,
  62 Views, 26 objects, 26 saved names, 143.341 seconds to publication.
  Three attempts at the normal OCR concurrency hit Mistral write timeouts.
  The final harness used one OCR worker for all 15 pages. This did not change
  the application OCR settings. Grouping misses the prior 13-object witness.
- Floor 07 `run_e47488ebd61d494b888a73ea8492499d`: 11/11 pages confirmed,
  33 Views, 10 objects, 10 saved names, 84.877 seconds to publication.
  The normal OCR and single-pass Discovery completed on the final run.

The 415 selected regression tests passed. The earlier boolean experiment
on Floor 06 exposed an existing render Membership validation error and is
superseded. Production release remains pending normal-concurrency Floor 06
verification and assessment of its object partition. Evidence:
`output/detection-v8416-discovery/`.

## V8.4.15 empty Discovery response recovery

The failed Floor 06 production trace reached Discovery batch 1 of 3.
Earlier successful Floor 06 production witnesses had two batches with
text responses. The failed response's stop reason and content blocks
were unavailable, so the provider cause remains unknown.

The regression reproduced a provider response containing thinking but
no text. Discovery retained the next batch, recovered only affected
pages, and published confirmed views with the unresolved page list when
recovery also returned no text. A separate single-call case recovered
all pages. The Detection, OCR, timing, and File Review selection passed
386 tests.

Fresh Floor 06 run `run_7e7beb4abda643d489e73f643b3b5293` completed
OCR, two Discovery batches, Membership, Document Identity, and Naming
with 20 objects. The fresh response contained text. The separate
injected regression verifies the empty-response branch. The earlier
13-object production witness remains a separate grouping result.

## V8.4.14 Discovery coverage recovery

The production Floor 07 coverage omission was reproduced with an
11-page Discovery fixture in single-call and batched processing.
Membership completed when the missing page was recovered, omitted
again, or timed out. Already returned Views stayed in the result.
The archived 9-object Floor 07 partition replayed exactly. A fresh
Floor 07 check, `run_c8418bcf0fc144a585b5e004bd854d82`, completed OCR,
Discovery, Membership, and Naming with 10 objects. The extra group
was on P11. Evidence is in `output/detection-v8414-2026-11-11/`.

## V8.4.13 dimension membership

The Floor 06 production evidence replay for
`run_5a209f39b1784b889e2b4f2b97ae3e59` yielded 13 groups from 18.
P06, P10 and P13 each yielded one technical object, and the lower 60 label
joined P10.V3's evidence. The accepted 10-group Floor 07 frozen partition
remained exact. These are evidence and compiler results. See
`notes/DETECTION_V8_4_13_DIMENSION_MEMBERSHIP_2026_11_10.md` for acceptance.

Fresh Floor 07 completed with nine objects and retained the exact
partition under the final rule. The final-policy replay of the fresh
Floor 06 input had 17 objects, including one each on P06, P10, and P13.
P03, P04, and P07 remain split on that input.

On November 11 the owner's production Floor 06 Upload
`run_dce43f565ef64a47b1965bd71f97a101` published 13 objects with 30
technical Views. Four separately detected presentation Views were
excluded after `no_match`. The cycle took 105.173 seconds through save.
P03–P08 each arrived as one Discovery View. Keep the object-count
witness and the unresolved View coverage check separate.

## V8.4.12 short Fingerprint release

The release compiler promoted five saved Floor 06 pairs to dimension
support, including P06.V1/V2 (12.8 to 25.6) and P06.V2/V3 (16 to 32).
It added no supporting pair on the saved Floor 07 input. Cross-sheet
scores and the pair roster matched the baseline. This was a compiler
replay on saved evidence. Source and rollback are recorded in
`notes/DETECTION_V8_4_12_PRODUCTION_CHECKPOINT_2026_11_10.md`.

The V8.4.9 production-path release replay and private full checkpoint are
indexed by `notes/DETECTION_V8_4_9_PRODUCTION_CHECKPOINT_2026_11_10.md`.

### Production HSL Floor 06 witness

Run `run_24f9ed47537c41758129081ddda9e60a` completed with 62 Views and
52 objects, including 50 singleton objects. Haiku supplied two hypotheses
and both passed validation. The current production graph reproduced exactly
with frozen inputs. Recalculating only the unit as centimeters increased the
technical pairs scoring at least 85 from 3 to 49 and left all 52 groups
unchanged. The unit heuristic reacted to OCR noise and a sheet number.
The missing typed Membership evidence is a separate demonstrated limit.

### Haiku 5.5 Discovery batch admission

Floor 06 production run `run_e8b4f48d106942d3bde4e66e7387ccff` retained
12 Views in 7 groups after a single Discovery request used 182,933 input
tokens against a 101,703 estimate. Discovery marked P04 through P15 empty.
With the same PDF and saved production OCR, fresh Detection run
`run_b9053221388d49f0abb667aca901bc71` measured 182,933 tokens before sending
Discovery and planned batches for P01–P07, P08–P14, and P15. It retained 56
Views across all 13 technical sheets (P03–P15) in 25 groups. The first check
encountered a response without text. The repeat completed the three batches.
Floor 07 measured 129,536 tokens in its archived request and stayed
single-pass. Its fixed-input replay retained 33 Views in the accepted 10
groups. Fresh production Floor 06 Upload run
`run_6f5b804b71a945b0936ef731a11bb959` used two Discovery batches and retained
62 Views across all 13 technical sheets. It returned 32 groups, including
19 singletons. The fixed-input merge replay reproduced those exact groups.
Using centimeters with the same Views, Q, and model evidence produced 22
groups, a diagnostic result whose object boundaries require verification.

### V8.4.11 Discovery coverage and complete JSON

The Floor 06 production incident retained only a presentation render on P05
and returned empty coverage for P06 and P07 after a truncated Discovery
batch was retried. Ordinary Haiku independently reinspects pages with
missing technical coverage and conflicting source candidates before
Membership. Context already covering the source candidates stays excluded.
Recovery uses bounded groups of full pages and replaces a page only when
the validated response adds technical views. The saved incident selects
P03 through P07.

The Floor 07 incident filled the 12,288-token response and stopped inside
`classification_reason`. Its input was smaller than earlier complete runs.
In a controlled live comparison at the same 12,288-token ceiling, adaptive
thinking used the entire output budget and left invalid JSON after 61.160 s.
With thinking disabled, the same request returned valid JSON for all 11 pages
with 8,304 output tokens after 41.206 s. Single-pass ordinary Haiku
Discovery and targeted recovery explicitly disable adaptive thinking.
The first pass of multi-batch Discovery keeps its existing settings. The
original initial and retry budgets remain in place. Other stages and
routes retain their configuration.

With fresh OCR and a full upload cycle in an isolated persistence harness,
Floor 07 `run_5b7e5316ad9d403a8e09f545571b90d2` completed Discovery on the
first call with 8,124 output tokens. It retained 34 Views in 13 objects,
compared with 33 Views and 10 objects in the accepted lab benchmark.
P05 and P11 each split one additional component; Conflict Resolver admitted
an extra P07 title-block fragment. The cycle took 141.840 s before deferred
Naming, compared with 149.512 s in the lab. All 13 names persisted in the
isolated harness. The accepted 10-object partition still reproduces on
archived inputs and replies; fresh grouping remains a separate open issue.

Floor 06 `run_2c6161f20d9141dbb014af8000dce746` used fresh OCR and retained
all 13 technical sheets. P05, P06, and P07 retained 6, 3, and 7 Views and
published 1, 1, and 7 objects, respectively. The full upload cycle returned
62 Views and 23 objects, compared with 36 Views and 13 objects in the
production benchmark. It took 160.415 s before deferred Naming, compared
with 120.312 s. OCR was 23.582 s versus 12.953 s, and Detection was 136.552 s
versus 102.733 s. All 23 names persisted in the isolated harness. An
independent run on saved OCR retained all 13 technical sheets in 20 objects,
including a single P07 group. Neither fresh run of the release candidate
needed the new coverage recovery call. Regression tests exercise it on
render-only and empty technical sheets. Coverage is verified; grouping
quality on P07 and other split sheets remains open.

### V8.4.10 same-sheet view evidence

The Floor 06 production witness `run_b00f70fe709d4ed884bf5a15ff3abbbc`
contained two exact-score pairs that failed merge admission. P04.V3/V4
had a validated hypothesis citing both elevations and the common plan.
The compiler had projected its evidence only onto pairs involving the
hypothesis root. The repaired projection resolves both explicit View
citations and the owner of each cited OCR fact. In
`run_209af599b54444a39f7fef71658df622`, the same elevations were cited via
owned OCR facts, and the saved input now admits their link. P06.V1/V2
had an exact 4,970 mm total and three aligned
1,660 mm readings in both Views. The old ordered-span check discarded
consecutive equal values. The saved inputs admit both links under the
new rules. Negative controls cover uncited Views, renders, cross-sheet
pairs, mismatched geometry and repeated labels with reused source facts.

During full upload checks, a native PDF sheet identifier reached P03
through a dimension halo and changed the effective unit to millimeters.
The new inference policy reads units from the established evidence inside
the View envelope before halo expansion. Halo readings remain available
for Fingerprint. The accepted Floor 07 fixed-input partition stayed at
10 groups throughout.

The ordinary route now records an omitted render decision as an
unresolved abstention. Confirmed attachments still require a valid
positive model decision. A render-only component is excluded from the
published object list. The failure payload from the full Floor 06 check
omitted one known render; the replay produced one abstention and no edge.

Final V8.4.10 verification used the OCR captured during earlier fresh
uploads after Mistral timed out on the final fresh attempts. Live
Detection and Naming finished on both PDFs. Floor 06
`run_6bf38c6017d046ffa0c2906bbe1ddf97` retained 63 Views across all 13
technical sheets in 20 groups, joined the P04 elevations and all three
P06 Views, and saved all 20 names in the isolated verification store.
Floor 07 `run_adef5436b50646a38682dd0f75c40a1d` retained 33 Views in
11 groups and saved all 11 names. One P05 View remained separate.
On Floor 06 P04, Discovery mislabeled a render as technical and a plan
as a render. The render appeared as a singleton because the exclusion
policy sees the assigned role. Track the role defect independently.

### Haiku 5.5 dimension units and deferred Naming

The object-scale unit policy excludes renders from bare unit inference and
ignores implausible object spans. On fixed Floor 06 production evidence it
inferred centimeters, raised strong technical pairs from 3 to 45, and
produced 22 groups. Source inspection confirmed the seven joined P07 Views
describe the same assembly. With fresh model replies and the saved production
OCR, run `run_7e10798785754017bc8e00e829ddd554` retained 58 Views in 22 groups
on all 13 technical sheets and kept all seven P07 Views together. A separate
attempt retained 35 Views, missed two technical sheets, and reported a
recompile error. The accepted Floor 07 fixed-input partition stayed at 10.

Deferred Naming completed both prior locked production sets in a read-only
check. Floor 06 used 3,324 output tokens for 32 names. Floor 07 used its
bounded retry after reaching 3,072 tokens, then returned all 12 names.
The verified inputs were reconstructed from saved production records and
source imagery. No names were written during this check. Production run
`run_b00f70fe709d4ed884bf5a15ff3abbbc` used centimeters and two Discovery
batches, retained 62 Views on all 13 technical sheets, and produced 23 groups
with 11 singletons. Naming validated and wrote all 23 names in one call.

### Haiku 5.5 ordinary Membership recovery

The ordinary Upload path now uses the grouping logic from the accepted
`3a003a4` experiment. The product entry point reproduced all 10 accepted
groups and 33 Views from the fixed Floor 07 inputs. Membership and both
follow-up requests matched the archived requests byte for byte. The
Discovery comparison differed only in the company ID supplied by the
test. Adda, Lev 1, Lev 2, and both Page 23 branches matched the checkpoint.

Fresh regular runs completed with 11 groups on Floor 07
(`run_2ec20e59f8f74243b434d2ddff8a9d3c`) and 39 groups on Floor 06
(`run_d68bf1d980e046ddaab935e31d3df017`). Floor 07 had one additional
singleton on P04 compared with the accepted partition. Floor 06 technical
grouping remains open. Replay state and token counts are local to each
request. Supplementary reviews use fixed Views and same-sheet pairs.

## V8.4.9 local post-cleanup checkpoint, 2026-11-10

Fixed-input restored replay verified identical provider requests, View
geometry, membership and quantities before and after cleanup. Adda kept
two exact four-View groups. Lev 1 kept six Views in one object. Lev 2
kept four Views including its render in one kitchen. Page 23 used native
PDF anchors and returned three packages. HSL 07 ordinary Registry
reproduced the saved 30-object output. That count is a replay witness.
Visual fallback without native anchors also matched. Manifest:
`notes/evidence/detection-v8.4.9-post-cleanup-checkpoint.json`.

For the separate attachment work, the owner identified the sparse detail
at the lower left of HSL 07 P03. This is a whole-sheet context witness.
Its precise identity and assignment still require inspection. Pair this
with negative controls for an already-owned cross-sheet View and a real
independent small item on a dense sheet.

## V8.4.5 large batched assembly-set checkpoint, 2026-11-01

Status: owner-verified positive boundary witness for the narrow
`assembly_set + V6.41 batching` combination. `24-215. Кухня. СБ.pdf` had
previously completed after V8.4.4 but published 25 ordinary Membership
components because the V6.41 batch merge intentionally emitted an ordinary
scope. V8.4.5 (`4c9ff38`) runs one optional, fail-closed V6.11 scope
observation after all batches have produced a fixed Object Evidence inventory;
the established V6.26 compiler then has valid document-wide evidence without
changing Membership or Islands. The owner reran the document and confirmed one
published commercial object. No exact run ID, timing or cost was supplied for
that witness, so none is inferred. This does not accept Floor 06, Floor 07,
Page 23, Ada, or Cabineter by substitution. Full record:
`notes/DETECTION_V8_4_5_GLOBAL_BATCHED_ASSEMBLY_SCOPE_CHECKPOINT_2026_11_01.md`.

## V6.37 Ada covered-membership checkpoint, 2026-10-27

Status: protected live checkpoint for the existing Ada route only. Two Adda
runs retained eight Mistral Views and published the accepted two four-View
components, Counter `{V2,V3,V5,V7}` and L-shaped `{V1,V4,V6,V8}`. Two Lev
runs retained six Views and published one object. Adda Detection took
42.793-43.863 seconds at `$0.071588-$0.072353`; Lev took 34.833-35.796 seconds
at `$0.043409-$0.044534`. The route retains Mistral anchors, Haiku Discovery,
and one Sonnet Membership Review. Group membership requires pair-local visual
fact coverage of every View, but does not falsely require a pairwise tree among
complementary projections. Full record:
`notes/DETECTION_V6_37_ADA_COVERED_MEMBERSHIP_CHECKPOINT_2026_10_27.md`.

## V6.14 ordinary HSL cost and membership checkpoint, 2026-10-25

Status: protected live checkpoint for the ordinary HSL route, not universal
Detection acceptance. `run_e8006a40e1fe4c68846b59b44dacaf4c` selected
`ordinary_object_set` and Haiku, retained 32 object-evidence Islands in ten
proof-graph components, and completed without a V6.13 proposal retry. Its
Detection cost was `$0.151403` for 66.514 seconds, while the known Detection
plus Naming total was `$0.175261`. The page-2 floor plan was classified as
`document_context` and discarded before membership, not saved as a commercial
object. File Review names remain an independent deferred-Naming defect. Full
record: `notes/DETECTION_V6_14_ORDINARY_HSL_CHECKPOINT_2026_10_25.md`.

## V6.10 Adda combined Evidence Review checkpoint, 2026-10-25

Status: protected experimental result, not a universal acceptance. Source is
the private Adda drawing. V6.10 applies only to the bounded V6.7 Sonnet
Mistral-anchor route with two to ten object-evidence Islands. It leaves the
ordinary Haiku, Page23 and source-degraded paths unchanged.

Adda `run_c2ddd6be0c5b4add910d317382691d54` retained eight Mistral groups and
returned the expected two four-View commercial components: the L-shaped cabinet
owns P1-right, P2-right, P3-right and P4-right, while the counter owns P1-left,
P2-left, P3-left and P4-left. Combined Evidence Review used 98.857 Detection
seconds, 23,557 input tokens, 6,436 output tokens and `$0.167211`, compared
with V6.9's 143.445 seconds and `$0.237150` for the equivalent correct result.
Conditional reconciliation was not exercised because all eight selected links
were already strong. Page-1 positional View labels remain locally reversed
relative to pages 2 through 4, but membership is correct. Full audit:
`notes/DETECTION_V6_10_COMBINED_EVIDENCE_REVIEW_EXPERIMENTAL_CHECKPOINT_2026_10_25.md`.

## HSL Visual-Island recall gate, owner-defined 2026-10-21

Status: active. Source: private `Hasolelim_Carpentry_Plan_Floor_07.pdf`.
This gate measures only Visual-Island inventory and classification. It does
not approve graph links, packages, merges, quantities, or File Review objects.

Expected `object_evidence` Island counts:

| Page | Expected |
|---|---:|
| 2 | 0 |
| 3 | 3 |
| 4 | 6 or 7 |
| 5 | 3 |
| 6 | 3 |
| 7 | 4 |
| 8 | 4 |
| 9 | 3 |
| 10 | 3 |
| 11 | 2 or 3 |

Page 11 must retain two `object_evidence` Islands and one or two
`document_context` Islands. The plan may reasonably be classified either way;
the title block is context. Pages 9 and 10 must not be inflated to four object
Islands.

Page 2 is a generic floor plan and must be `document_context`, never an
object View or Dimension-graph endpoint. Page 1 remains outside this gate.

## V5.7.1 experimental checkpoint, 2026-10-23

Status: **not accepted and not deployed**. Protected base is V5.6.1
`5de4cf4`; full record is
`notes/DETECTION_V5_7_1_EXPERIMENTAL_CHECKPOINT_2026_10_23.md`.

The single-call membership-edge experiment passed one local Page 23 run at 4
Object Islands and 3 packages, and one Adda run at 9 and 2. Metal returned 42
and 14, which requires visual membership review even though the package count
is within its historical interpretation range. HSL returned 29 and 10, failing
this HSL recall gate before graph construction. Its raw Island loss is page 3,
two rather than three, and its classification loss is page 11, four raw
Islands but one Object Island. The next experiment must restore the V5.6.1
Island/classification contract before judging the membership-edge strategy.

## V4 Page 23 release gate, 2026-10-16

Status: accepted for the Page 23 temperature-zero gate on 2026-10-18. The
source is the private `page-23.pdf` drawing provided by the owner. Its V4 run
`run_cc459dc46e91445cb045614b69ca559e` incorrectly merged all products into
one object, so it cannot be used as an acceptance result.

A fresh V4 production run passes this gate only when it returns these three
commercial objects, each with quantity `1` and page `1` evidence:

- Shelving unit, the separate tall shelving assembly at left.
- Sliding door system, both leaves on their single shared track.
- TV console, the separate L-shaped console at bottom.

Every UI-only presentation preview must isolate its respective object. The
complete page may be shared as evidence and must never turn the three products
into one object. For this source, the expected metadata is `project_name`
`Beregovoy Proezd 5`, `design_partner` `ZE | WORKROOM studio`, and client
`unknown`. The generic filename `page-23.pdf` is not project evidence.

### Temperature-zero checkpoint, 2026-10-18

Commit `2593c23` explicitly sends `temperature=0.0` to the one integrated
Haiku Visual Registry request and records that setting in every usage event.
Ten fresh Page 23 runs all returned the expected three objects, quantities
`1, 1, 1`, and one TV-console object containing both complete console views.
All ten subsequent locked Detection records also contained exactly three
objects. There were no Registry validation failures. Registry duration averaged
12.639 seconds and RFQ processing-cycle duration averaged 23.705 seconds.

This accepts Page 23 only. It does not replace the Adda, Kitchen or Metal
boundary gates. Full run evidence and protected contract:
`notes/DETECTION_V4_PAGE23_TEMPERATURE_ZERO_CHECKPOINT_2026_10_18.md`.

### V4.2 diagnostic checkpoint, 2026-10-17

Code checkpoint: `1049e85`. The accepted V4 Registry path is retained, with a
narrow Haiku-to-Sonnet boundary router and persisted structured Registry audit.
This is not a release-gate pass for boundary stability.

Fresh runs after the checkpoint returned Page 23 counts `3`, `4`, `3`.
The router selected Haiku in both routed runs because OCR saw one large drawing
region on the single page. The four-object failure split the two views of the
TV console without positive evidence that they were different products. The
next boundary repair must use this persisted decision audit to address that
cause, not add a Page-23 count override.

### H1 Haiku correspondence checkpoint, 2026-10-17

Checkpoint `1a62549` adds a Haiku-only correspondence audit before Registry
locking. Four fresh persisted Page 23 runs returned three objects. The next
run failed validation because Haiku omitted a Registry object from the only
page's coverage, leaving it with no derived evidence page. This is recorded as
a transport failure, not a fifth boundary result. The H1 five-run stability
gate remains open until single-page coverage normalization and failed-response
audit persistence are added and tested.

The H1 reliability repair is now implemented and focused checks cover both
paths. It normalizes only a missing object ID on a document's sole physical
page, and saves a failed Registry audit without creating a synthetic RFQ run.
The Page 23 five-run boundary gate remains open and needs fresh production
runs after deployment.

## Current no-cache baseline

- Date: 2026-07-22
- Environment: local Streamlit, port 8501
- Detection prompt: `detection_v3_2_6_ocr_identity_reconciliation`
- OCR contract: `ocr_v2`
- Architecture: PDF visual analysis plus OCR evidence
- Anthropic prompt/document cache: disabled
- Backup: `v3.0.27_detection_v3_2_6_object_boundaries`

Application-level file and OCR result caching is disabled for benchmark runs.
Anthropic input prompt/document caching is also disabled by default. Enable it
later for production with `DETECTION_INPUT_CACHE_ENABLED=true`.

## page-23.pdf

Expected commercial objects: 3.

| Run | OCR | Detection | Total | Objects |
|---|---:|---:|---:|---:|
| 1 | 6.236 s | 12.476 s | 20.273 s | 3 |
| 2 | 5.658 s | 14.890 s | 23.799 s | 3 |
| 3 | 5.851 s | 12.465 s | 19.652 s | 3 |
| Median | 5.851 s | 12.476 s | 20.273 s | 3 |

Object boundaries and metadata are stable. All three runs return one shelving
unit, one sliding-door system, and one console; component leaves are not split.
External dimensions remain a separate known issue.

### Accepted vNext artifact checkpoint, 2026-10-04

Checkpoint: `43933e5`, tag
`checkpoint-2026-10-04-deferred-review-artifacts`. Production owner acceptance
on `run_a341ead8c4724e9d8b0b95e238b39b2f` confirmed three isolated previews,
three deferred names, and one shared-track Sliding door system with quantity
`1`. Preview production must accept normalized `0..1` model coordinates and
persist their OCR-pixel equivalent before crop creation.

This is an artifact-publication and door-quantity checkpoint, not an external
dimension acceptance. The same run still stored door leaf width `950` instead
of the `4130` track span and console width `1760` instead of the `3610` full
span. The next benchmark must score every W/H/D axis separately after an
isolated dimension pass.

## Металл (1).pdf

Expected commercial objects: 15, including distinct ЛП-1, ЛС-1, ЛС-2, and МП-1 positions.

| Run | OCR | Detection | Total |
|---|---:|---:|---:|
| 1 | 19.040 s | 30.094 s | 51.800 s |
| 2 | 9.512 s | 30.285 s | 41.998 s |
| 3 | 22.486 s | 31.878 s | 57.715 s |
| Median | 19.040 s | 30.285 s | 51.800 s |

All three runs returned the expected 15 objects and stable quantities. OCR
returned byte-identical evidence in 9.512–22.486 seconds; the wide total range
comes from provider OCR latency, while Detection remained at 30.094–31.878
seconds. External dimension axes remain a separate known issue.

## 20.10.2023_Furniture.pdf

Expected commercial objects: **27**, corrected after the product owner inspected
the object sheets on 2026-09-14. The earlier 23-object target was wrong. The
table of contents is useful package evidence, not the final authority: the
object sheets contain reused and conflicting codes.

Reference physical membership:

- `CM-1.1`, `CM-1.2`, not the parent heading `CM-1`;
- `CM-2`, `CM-3`, `CM-4`, `CM-4.1`, `CM-5`;
- two independent `CM-6` products: bathroom vanity and door/panel assembly;
- separate `CM-7.1` and `CM-7.2`, not an extra parent `CM-7`;
- `CM-8`, `CM-8.1`, `CM-9`, `CM-10`, `CM-11`, `CM-12`, `CM-13`,
  `CM-14`, `CM-15`, `CM-16`, `CM-16.1`, `CM-17`, `CM-18`, `CM-19`;
- two independent `CM-20` products: bench pillows and wooden shelf/ledge.

The `CM-11/CM-12` sheet internally mislabels its two chair bodies as `CM-10`.
The `CM-17/CM-18` sheet labels the second, quantity-four product as `CM-17`.
Resolve these against sheet titles, product bodies, dimensions, and quantities;
do not create `CM-17.1` or a dimensionless extra `CM-18`. A benchmark match
requires the correct physical products, not merely the total count or a flat
set of code strings.

The source is a 27,904,163-byte, 39-page A3 production drawing package. The
original monolithic PDF fails Anthropic document processing even through the
Files API. A 96-DPI page-image experiment produced:

| Variant | Render | OCR | Detection | Effective total | Objects |
|---|---:|---:|---:|---:|---:|
| JPEG pages + OCR | 3.872 s | 36.397 s | 42.151 s | 78.548 s | 17 |
| JPEG pages, no OCR | 3.872 s | 0 s | 75.038 s | 78.910 s | 23 |
| Integrated JPEG, no OCR, run 1 | 3.892 s | 0 s | 68.683 s | 74.170 s | 26 |
| Integrated JPEG, no OCR, run 2 | 3.722 s | 0 s | 80.991 s | 85.513 s | 26 |

`Effective total` assumes JPEG rendering runs concurrently with OCR. The
sequential sum for the OCR variant is 82.420 seconds. These are historical
experiments measured against the superseded 23-object target. Under the
corrected 27-object target, count alone cannot establish their quality.

## Historical cached-input reference

Backup `v3.0.24_detection_v3_2_2_speed_quality_baseline` used Anthropic
prompt/document caching. Its medians were 20.963 s for `page-23.pdf` and
43.976 s for `Металл (1).pdf`; these values are retained only for historical
comparison and are not the active benchmark.

The previous no-cache metadata checkpoint
`v3.0.26_detection_metadata_no_cache_baseline` had medians of 23.035 seconds
for `page-23.pdf` and 51.831 seconds for `Металл (1).pdf`, with Detection
medians of 13.891 and 36.813 seconds respectively.

## Acceptance rules

Quality has priority over speed. Compare candidates on the same files with at least three fresh runs and use the median, not one run.

- `page-23.pdf`: retain 3 correct commercial objects; investigate a median total above 25 seconds.
- `Металл (1).pdf`: retain 15 correct commercial objects; investigate a median total above 53 seconds.
- `20.10.2023_Furniture.pdf`: compare all 27 physical products and their boundaries, including the two `CM-6` and two `CM-20` products; the monolithic PDF route is not acceptable because it fails before returning JSON.
- Accept a material slowdown only when it produces a clear, reviewed quality improvement.
- Treat fallback retries and validation failures as separate diagnostics rather than normal benchmark samples.
- Never enable application-level result caching during development benchmarks.
- Keep Anthropic input caching disabled while measuring fresh-file behavior.

For quality review, compare object boundaries, short names, quantities, and every external W/H/D axis. Matching object count alone is not sufficient.

## Rejected naming experiments

V3.2.7 and V3.2.8 attempted to enforce compact bilingual names inside one
free-form `object_name`. V3.2.9 separated index, English name, and original name
in the Detection response and assembled the UI label in Python. These versions
were rejected: naming compliance remained inconsistent, page-23.pdf regressed
to four objects and quantity 2 in one run, and V3.2.9 medians increased to
28.160 s for page-23.pdf and 50.297 s for Металл (1).pdf.

The additive Supabase columns `object_index`, `object_name_en`, and
`object_name_original` may remain in the database. V3.2.6 does not read or write
them, so no destructive rollback SQL is required.

## Direct PDF + Naming Split v3.0.30 baseline

Backup: `v3.0.30_experimental_direct_pdf_naming_split_checkpoint`.
Despite the historical archive slug, this checkpoint is the accepted stable
baseline and its flow is active by default in production.

The active flow sends the original document to Mistral once, removes
user-facing naming from Detection, and applies a separate Naming Agent after
the object list is locked. The former rendered-page OCR route remains only as
an explicit rollback path.

Three accepted repeated runs of `Металл (1).pdf` produced:

| Run | OCR | Detection | Naming | Total | Objects |
|---|---:|---:|---:|---:|---:|
| 1 | 1.061 s | 30.124 s | 4.298 s | 38.216 s | 15 |
| 2 | 0.798 s | 30.913 s | 4.390 s | 38.586 s | 15 |
| 3 | 0.960 s | 29.508 s | 4.461 s | 38.308 s | 15 |
| Median | 0.960 s | 30.124 s | 4.390 s | 38.308 s | 15 |

All three OCR results contained 11 pages and 633 literal evidence items.
Commercial object boundaries stayed correct, including distinct LS-1, LS-2,
and LP-1 positions. External dimensions varied materially between identical
OCR handoffs, so dimension binding remains the next quality task.

The sub-second OCR repeats may include provider-side deduplication of the same
PDF. They must not replace the cold-user benchmark until Direct PDF is tested
on previously unseen or byte-unique documents. `page-23.pdf` also returned two
objects in one of four Direct PDF runs, so that quality variance remains an
open issue even though v3.0.30 is the active baseline.

## Restored API-compatible checkpoint — 2026-09-12

Checkpoint commit: `bb7c712`.

After restoring one-request Direct PDF OCR and the Detection + text-only Naming
split, the user-visible runs returned to approximately 23 seconds for
`page-23.pdf` and 43 seconds for `Металл (1).pdf`. The corresponding persisted
cycle timings were 19.925 seconds (OCR 0.864, Detection 12.801, Naming 4.380)
and 41.551 seconds (OCR 1.271, Detection 26.928, Naming 11.138).

This is a recovered speed checkpoint, not a new quality acceptance baseline;
object-boundary quality remains subject to the existing 3-object and 15-object
acceptance rules.

## Compact Naming input — 2026-09-12

Naming v4 keeps locked identifiers, existing labels, evidence pages, up to 300
characters of Detection context, and capped OCR snippets. It no longer repeats
dimensions, materials, or complete notes. The serialized Naming payload was
reduced by approximately 30% for `page-23.pdf` and 41% for `Металл (1).pdf`
relative to the full text-only input.

Observed Naming time fell from 4.380 to 2.934 seconds for `page-23.pdf` and
from 11.138 to 2.650 seconds for `Металл (1).pdf`. Product categories recovered
after the context hint was added, while original-language labels remain less
consistent. Detection object-count variance is evaluated separately because
Naming runs only after the object list is locked.

## Asynchronous Supabase diagnostics — 2026-09-12

The authoritative RFQ run and detected objects remain a synchronous File Review
dependency. Full OCR JSON and OCR, Detection, Naming, and cycle usage events now
leave the critical path and are inserted afterward as one background batch.

The verified `page-23.pdf` cycle completed in 18.512 seconds (OCR 0.700,
Detection 13.431, Naming 3.420); its unclassified persistence/orchestration tail
was 0.961 seconds versus 1.940 seconds in the preceding run. The verified
`Металл (1).pdf` cycle completed in 28.664 seconds (OCR 1.192, Detection 24.393,
Naming 2.536); its tail was 0.543 seconds versus 2.850 seconds. All four events
and complete OCR payloads were subsequently present in Supabase; the stored OCR
payloads were approximately 7 KB and 229 KB.

This persistence change cannot alter Detection semantics. The large-file run
returned 13 rather than the 15 acceptance objects, which remains an independent
upstream Detection variance tracked by the existing acceptance benchmark.

## Deferred Naming checkpoint — 2026-09-12

Naming v4 now starts only after the provisional Detection result is stored, so
File Review no longer waits for Naming. The screen opens with locked provisional
labels and replaces only unchanged names when the background result arrives.

The first local user-visible laps were approximately 16 seconds for
`page-23.pdf` and 29 seconds for `Металл (1).pdf`. Persisted critical-path cycles
were 13.177 seconds (OCR 0.967, Detection 11.805) and 26.649 seconds (OCR 1.160,
Detection 24.427). Background Naming took 2.526 and 9.335 seconds respectively
and is excluded from Total lap. The remaining 2–3 user-visible seconds occur in
the final Streamlit transition and File Review load.

This checkpoint improves perceived latency but does not change Detection. The
same runs returned 4 and 13 objects rather than the 3 and 15 acceptance targets,
so object-boundary stabilization remains the next prompt task.

## Semantic-category Naming V5 — 2026-09-12

Naming V5 keeps the compact text-only background route but no longer accepts an
object index or proper/model name as a complete product name. Every English
label must identify the physical product category; an explicit model name may
be retained only alongside that category. The application now joins the index
and semantic label with a space instead of a dash.

The local qualitative check produced useful category-bearing names and about
2.9 seconds of background Naming. The tested large-file Detection result held
13 objects, which is below the 15-object acceptance target and remains an
upstream Detection issue. Some source-language labels present in local OCR,
including an OM15-1 railing label, were not returned consistently; that is the
reason V5.1 adopts a single English-only MVP label instead.

V5.1 returns one 2–3 word English semantic label; explicit proper/model names
may be transliterated when useful. The application renders `index + name` with
a space, without a dash, parentheses, or source-language duplicate. The compact
text-only background route is unchanged.

## Key rollback checkpoint — Detection 3.2.6.1 — 2026-09-13

Detection 3.2.6.1 deliberately keeps the effective Claude prompt byte-identical
to the accepted 3.2.6 no-naming prompt. Its only user-facing change is the File
Review heading `Detected Objects: N`, where Python computes `N` from the object
list already loaded for rendering. This code runs after the measured processing
cycle and makes no OCR, Claude, or Supabase request.

The user-designated verification set produced:

| File | OCR | Detection | Total | Objects |
|---|---:|---:|---:|---:|
| `page-23.pdf` | 0.934 s | 13.698 s | 15.293 s | 4 |
| `Металл (1).pdf` run 1 | 1.386 s | 28.263 s | 30.293 s | 13 |
| `Металл (1).pdf` run 2 | 1.281 s | 27.526 s | 29.381 s | 13 |
| `Металл (1).pdf` run 3 | 1.917 s | 28.156 s | 31.168 s | 15 |

This is the key code and UX rollback point requested by the user. It does not
replace the earlier 3-object and 15-object quality targets: Detection output
still varies on both benchmark documents and remains the next investigation.

### Detection/UI 3.2.6.2 — persisted File Review names

The 3.2.6.2 checkpoint keeps the same effective Detection prompt and adds one
post-Detection behavior: committing an object-name input with Enter or blur
immediately updates `rfq_detected_objects.object_name`, synchronizes the local
File Review cache, and leaves the active screen unchanged. The persistence path
was verified directly in Supabase on `unknown_project_run_001`, `object-002`,
whose edited value was stored as `Sliding door panelbjhbj`.

### Detection/UI 3.2.6.3 — Page-aware processing progress

The final Detection checkpoint keeps the exact Golden runtime prompt and
provider schema:

- effective prompt SHA-256: `682b91359ae4ac72b6329e1968360a63f37e714fa115725fa151d13a0ef676c5`;
- provider schema SHA-256: `ec673df2276cf316fa059bda8f14b064e463a96a3c6f99fa077a73d68c1ba52c`.

The rejected schema and quantity-prompt experiments are not included. The UI
change is based on 35 Golden orchestration runs, whose median backend stages
were 1.386 seconds for OCR, 25.065 seconds for Detection, and 1.011 seconds for
saving. The visible range is now 8–13% for OCR, 13–96% for Detection, and
96–99% for saving. Detection uses an ease-in curve so progress starts
conservatively and accelerates when the backend phase completes.

After OCR, the authoritative OCR page count selects only the expected Detection
pacing, without changing backend work or completion:

| OCR pages | Expected Detection pacing |
|---:|---:|
| 1–2 | 14 s |
| 3–6 | 18 s |
| 7–12 | 28 s |
| 13–20 | 45 s |
| 21+ | 60 s |
| Unknown | 28 s |

Across 36 matched Golden runs, page count and Detection time had Pearson
correlation `0.853`. Production upload time remains outside orchestration
timing because the browser progress shell starts before Streamlit receives the
file. No unverified production multiplier is applied.

### v3.0.41 - Large PDF Sonnet transport and resilient Naming checkpoint

The accepted experimental route keeps the Golden effective Detection prompt
and provider schema unchanged:

- prompt SHA-256 `682b91359ae4ac72b6329e1968360a63f37e714fa115725fa151d13a0ef676c5`;
- schema SHA-256 `ec673df2276cf316fa059bda8f14b064e463a96a3c6f99fa077a73d68c1ba52c`.

PDFs whose estimated inline Base64 payload reaches 30,000,000 bytes are
rendered into ordered JPEG pages at 96 DPI and sent as one complete package to
Sonnet 4.6. The large route skips Mistral OCR, Identity Lock, and the rejected
flat index anchor. Smaller files retain the Golden Mistral OCR plus inline PDF
route and Haiku Detection. The original PDF still remains available to the
downstream workflow; Detection receives all page images together, not separate
page-wise object decisions. Each benchmark run can append a timestamp to its
run_id so stored outputs do not overwrite earlier trials.

Naming V5.2 accepts a precise one-word physical category. A single invalid
name no longer discards valid names for the entire locked object set: only the
invalid row retains its original placeholder. Naming failures are logged and
persisted as failed usage events. This fixes the observed Naming failure caused
by one one-word category being rejected under the former 2-3-word-only rule.

Three `jpeg_sonnet_clean` runs on the 27,904,163-byte, 39-page furniture PDF
were stored under unique run_ids:

| Run | Render | Detection | Total to File Review | Objects | Naming background |
|---|---:|---:|---:|---:|---:|
| 1 | 6.836 s | 141.315 s | 149.371 s | 25 | 17.011 s, succeeded |
| 2 | 6.743 s | 139.057 s | 146.470 s | 26 | 18.011 s, succeeded |
| 3 | 6.656 s | 114.593 s | 121.846 s | 27 | 5.320 s, succeeded |

All three runs used 67,278 input tokens and generated 5,735-5,991 output
tokens. Detection cost was $0.288-$0.292 per run. The median total to File
Review was 146.470 seconds. JSON generation after the first token was stable
at approximately 80-82 seconds; first-token time ranged 32-61 seconds.

This is a working transport and Naming checkpoint, **not a 27/27 quality
acceptance**. Run 1 missed the second `CM-6` and the pillow `CM-20`. Run 2
found both `CM-6` bodies but joined pillows with the wooden `CM-20`. Run 3
again missed the pillows, created a weak/dimensionless `CM-18`, and labelled
the quantity-four `CM-18` body as a second `CM-17`. The count 27 was therefore
accidental. File Review remains required before estimating this package.

Known limitation: the one-call image route rejects PDFs over 100 pages because
the provider request cannot contain more than 100 images. A universal route for
such packages is still pending. The rejected duplicate-identifier addendum,
OCR-plus-Identity-Lock path, and local index anchor are not part of this
checkpoint.
