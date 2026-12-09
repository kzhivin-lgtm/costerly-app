# Labor 7.2.3: Issued References and Critical Geometry

Work 3.17.4.43. Owner authorized implementation, Furniture/HSL checks and deployment on 9 December. Base checkpoint: 88858bf2, Labor 7.2.2. Status: active, not deployed.

## Current acceptance status

Partially meets the release objective. ID/deadline fixes are implemented and tested; publication is withheld because the physical HSL partition benchmark is not met. No production deployment or project writes.

| Check | Result | Acceptance |
| --- | --- | --- |
| Actual Railway-rendered HSL06 page3, diagnostic60s |34.811s, HTTP200, exact failed requestSHA | Confirms first multipage allowance60s; single12/retry14 unchanged |
| Furniture, fresh server OCR/Detection/Parts |1object;55Parts;0missing panel axes;depth450/350mm | Scoped geometry/handoff passed;6inventory issues still explicit |
| HSL06, fresh60s OCR/Detection |15/15OCR,15requests;14objects vs13 | OCR passed; partition failed onpage3 |
| HSL07, fresh60s OCR plus exact-response continuation |11/11OCR,11requests;10objects vs9 | OCR/ID transport passed; partition failed onpage9 |
| Final local mandatory Python selection |2335passed,6subtests | Passed;69focused primary/batch/render/deadline checks also passed |
| Exact-SHA remote UI gate |2515418e passed;26989853 failed proposal-revocation assertion | Final transport delta still needs its own gate; do not publish via an older green SHA |

HSL07 continuation replayed its four unchanged Discovery/role/Membership responses, then made three previously skipped live recovery calls. Recovery failures are nowempty, no unknown/composite-ID rejects. The local response still relates other Views and omits markedV7-025, leaving two objects onpage9. HSL06 similarly omits a supported relation to markedV7-003 onpage3. These are residual physical-partition failures; changing the count or weakening identity proof is not an accepted fix. HSL Parts/Calculation acceptance remains unverified while the upstream physical partition differs from the agreed benchmark. The preliminary calculation itself still continues with justified dimensions; no product stop was added.

Fresh Railway Furniture costing was separately verified offline using its new55-Part report and the real saved company080catalog/profile:8749.53exVAT,10324.45withVAT,4274.70materials,723.40subcontract; net/VAT/material conservation and reopen stability passed. Estimate remainspartial from Labor/inventory; all panel axes are filled and catalog requirement resolution has no unresolved IDs. This does not claim the full physical inventory is accepted.

## Intended behavior

- Every nested technical reference is a choice from code-issued, request-scoped IDs. No 96-reference cutoff or split-Membership exemption. Parent choices survive batch schema rebuilding. Unknown/foreign references still fail strict ownership checks.
- Keep useful draft Parts, then finalize critical body and slab dimensions before final Parts Check. Existing normalized facts and orthographic routes have priority. The existing single source-component correction handles remaining critical body notes; an assignment to one of several bodies remains an explicit construction assumption and is checked against its owned native footprint.
- When source geometry remains unavailable, continue the preliminary estimate with an explicitly justified, versioned construction assumption. Keep its owner, axis, basis and original unresolved reading. Never insert that estimate as a direct OCR fact or reuse it in another processing cycle.
- One accepted envelope drives dependent carcass, drawer, slide, material and labor quantities. Preserve known axes and independent physical owners. The continuous owned plinth may register frontage to a plan without reclassifying or merging facade roles.
- Move compatible late costing dimension completion to the Parts owner; retain the imported compatibility helper for historical snapshots. Slides never borrow cabinet width.

## Protected behavior

Source PDF hashes, company/run identities, issued object IDs, foreign-reference rejection, typed materials and catalog semantics, manual prices/quantities, incremental price-only saves, established UI focus/borders/status and subcontract coating formula. No new UI notices, worker, polling or rerun.

## Verification in progress

- ID contracts: 87 focused tests passed before geometry work, including 95/96/102/1000 choices and split Membership. Earlier 3 broad-test failures were reproduced on original HEAD and are not part of the official gate.
- Geometry/Materials/Components profile: 149 passed. Critical suite additionally covers source uncertainty, source/proxy priority, exact ownership, slide axis and nested provider-boundary refs.
- Saved Furniture replay: original responses unchanged, depths 450/350/350 restored, 20 inventory issues became 4. The fixed/movable classification and three draft body bands remain as recognized; this is not complete physical benchmark acceptance.
- First fresh local harness was INVALID: it omitted production OCR's annotate_page_images and bounded-delivery settings. Counts 1/30/12 and its source inventory are not a production comparison. All responses retained separately under /private/tmp/labor723-validation/*-basic-ocr-invalid, no recognition result overwritten. Harness numeric cost-summary error also retained; artifacts/handoff were already saved. The corrected harness calls the actual _run_optional_ocr entrypoint.
- Network approval review initially rejected the combined call for unspecified external recipients. After inspection confirmed the existing api.mistral.ai and api.anthropic.com production processors and explicit file-test authorization, a narrowly specified call was approved. No production project writes.
- Fresh production-path Furniture and HSL, full local UI gate, exact-SHA GitHub gate, protected publication and public-version checks are pending. No release acceptance inferred from unit tests.

## HSL comparison requested by owner, 9 December

Publication remains blocked by acceptance criteria, not deployed. Owner asked to explain the differences before proceeding with the Detection diagnosis.

[verified] Exact PDFs and model names match 7.1.7: SHA ae45b213… for Floor 06, 45e51f24… for Floor 07; Mistral mistral-ocr-4-1, Discovery/Membership claude-haiku-5-5. git diff 26d2cb34..88858bf2 shows no changes to OCR delivery, Detection routing, ordinary membership, prompts or config. Detection changes in that deployed interval extracted source-token, occurrence-ID, alias restoration and unit-factor helpers into the shared module, preserving their output formats.

| Evidence | Accepted 7.1.7 | Current 7.2.3 working tree |
|---|---|---|
| Floor 06 OCR | 15/15, one attempt, 15 requests | 13/15, pages 2/3 missing, 17 requests |
| Floor 07 OCR | 11/11, one attempt, 11 requests | 9/11, pages 2/4 missing, 13 requests |
| Floor 06 objects, fresh complete pipeline input | 13 | 14 with partial OCR |
| Floor 07 objects, fresh complete pipeline input | 9 | 13 with partial OCR |
| Control: current Detection with accepted complete OCR | baseline | Floor 06:13, Floor 07:10 |

[verified] All four missing OCR pages timed out waiting for response headers after request dispatch: first ~20.02–20.04 seconds, retry ~14.03–14.06 seconds. No HTTP response header arrived. The same pages previously succeeded in ~1.29–1.63 seconds with the same 20/14-second policy. No PDF pages were removed; absent OCR results lose graphic annotations and text evidence while original page/native fallback remains. Server vs network reason for the missing responses is unknown.

[verified] Source fact inventories changed 2932→2504 (Floor06), 2030→1699 (Floor07); Floor06 page3 was seven technical views and is now one. This cannot be explained as a final ID-validator rejection: no unknown-source-ID rejects appear in those runs.

[verified] The complete-input control restores Floor06 to13, but Floor07 still splits page9 into components {view-025,view-026} and {view-027}, yielding10. Thus partial OCR is not a complete causal explanation. Do not repeat entire runs until a desired count appears.

[verified] A concrete new contract mismatch was found in the unpublished 7.2.3 ID hardening: LOCAL_RULE requests both registry_view:<ID> source tokens, while the newly inherited closed parent menu lists bare View IDs and SF tokens without those prefixed tokens. Bare IDs are restored correctly, but the specifically requested spelling is not selectable. This needs fixing by code issuing and offering the existing valid registry-source aliases, without allowing arbitrary strings or weakening endpoint-source ownership. [hypothesis] It may explain missed local recovery; the exact rejected local reply was not retained, so page9 causality is not yet proven.

Additional progress: shared $defs removed three copies of the same 247-choice source enum, resolving a confirmed Anthropic HTTP400 compiled-grammar-size failure without removing IDs. Provider returned end_turn. Refined Furniture replay reuses its fresh recognition responses and one new corrective request:55 Parts, zero missing panel axes. The contextual plan scale yields450/350mm; previously unknown source readings remain explicit. Focused latest critical/component/orthographic tests99passed. Local UI checks passed through version_refresh; auth_resume stopped because its Python subprocess could not find .venv/bin/python. The local environment link has been restored. Remaining browser suites and final exact-SHA gate are still pending.

## Mistral reliability research, owner priority 9 December

Research result: a major annotation-path latency contribution was reproduced on one exact previously failing request; the precise provider/network reason for time/origin variability remains unknown. No product OCR/ID code or production settings changed in this research iteration. Owner explicitly prioritized the investigation over completing the ID fix; ID alignment remains active and required.

### Controlled diagnostic, two calls only

Original HSL06 SHA ae45b213…; page3 PNG3410680bytes,200dpi. Request SHA82f5530c611cac346c9837c70b54240c4df3d9d48ae80128e317fb72057d0841 matches the prior local annotated request byte-for-byte. Same model mistral-ocr-4-1, api.mistral.ai, one worker, fresh pool per case, no retries. The diagnostic-only deadline was60seconds; production20/14seconds were not changed. Order was annotated, then basic, so this single pair cannot estimate tail percentiles or remove time/order effects.

| Measured | Annotated | Basic |
|---|---:|---:|
| Wall seconds | 40.940 | 4.212 |
| Envoy upstream milliseconds | 30755 | 604 |
| Cloudflare processing code | MRS | MRS |
| Upload seconds | 8.405 | 2.605 |
| Ordinary content blocks | 19 | 19 |
| Annotated images | 11 | 0 |
| Drawing-text entries from annotations | 316 | 0 |

[verified] This request was capable of finishing after the normal deadline. Much of the added duration appears in the provider gateway's upstream timing, not only local upload. [likely] The extra image-annotation stage is a major contributor for this page. It is not proven that all recent failures have this cause, nor that a global outage or GPU region change occurred. Removing annotations globally would lose valuable drawing data.

### Important correction to the old/new comparison

The accepted7.1.7 HSL observations were production-side, whereas the new tests ran the production functions locally on macOS. Original PDFs/model/policy match, but rendered PNG/request hashes do not. Every old success sampled had cf-ray suffixSJC, new local successesMRS. Cloudflare identifies request processing, not the inference GPU. Therefore this was not a controlled old/new release performance comparison.

A read-only query of68 existing OCR records from7December Jerusalem time through9December found65succeeded,2recovered,1partial. The older partial HSL07 run used12/14-second budgets and predates accepted7.1.7. In9December Jerusalem time there are5saved Furniture successes,2.479–5.707seconds, with no timeout; there is no new production HSL run in this selection. This does not establish that production HSL currently succeeds, but it does reject a claim that the local HSL results prove a new global production regression.

### External evidence and applicability

- [Official annotation pipeline](https://docs.mistral.ai/studio/document-processing/annotations): bbox annotations invoke a vision LLM per extracted image after base OCR. Our request asks for verbatim labels and dimensions inside every drawing image.
- [paperless-gpt issue947](https://github.com/icereed/paperless-gpt/issues/947): a developer reports intermittent OCR503/Envoy overload, successful adjacent pages and a client timeout awaiting headers. Their no-retry queue cascade differs from our bounded per-page retry and is not proof of our root cause.
- [Forum latency discussion](https://www.reddit.com/r/MistralAI/comments/1l5ohro/mistral_ocr_considerably_slower_than_before/): reports of slow annotations versus fast ordinary OCR. Anecdotal, different workloads and model dates.
- [Forum annotation regression](https://www.reddit.com/r/MistralAI/comments/1xv3pt7/mistralocrlatest_issue/): users report schema/annotation failures while raw text remains usable. This is not identical to our pinned-model no-header timeout.
- [Official November16 OCR incident](https://status.mistral.ai/incidents/b60ace4c-71c6-451f-95cc-aaf0d0778472): Mistral acknowledged elevated latency and server errors. [Current status](https://status.mistral.ai/) lists no active incident; no December9 OCR incident was found.
- [Official errors and retry guidance](https://docs.mistral.ai/resources/error-glossary): distinguish quota/capacity429 from5xx. Our failed requests received no status, so429, billing and overload remain unproven.
- [Python SDK issue449](https://github.com/mistralai/client-python/issues/449) does not match this request path: we use direct httpx with an outer asyncio timeout, not that SDK timeout setting.
- [Cloudflare cf-ray](https://developers.cloudflare.com/fundamentals/reference/http-headers/) and [Envoy timing](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/router_filter) support the timing/route interpretation and its limits.

### Next proposal, not implemented

First compare the exact raster/payload from the Railway origin, avoiding a whole Recognition rerun. Then choose the page-level policy using measured latency and recovered evidence. Candidate: when an expensive annotated request misses its deadline, make the bounded recovery seek basic OCR and drawing regions, retaining explicit missing-annotation provenance, rather than simply restarting the same expensive request with a shorter14-second budget. This requires HSL count/view-coverage validation. A longer annotation allowance is another option with a visible latency cost. Cross-run source caching, global provider switches, unlimited retries and removal of all annotations were not approved.

Diagnostic artifacts: /private/tmp/labor723-validation/mistral-research/{annotation-probe-plan.json,annotation-probe-results.json,research-summary.json}; production metadata /private/tmp/labor723-validation/mistral-production-history.json. No new backup/checkpoint or deployment created.


## Owner-authorized Railway-origin probe and ID completion, 9 December

[verified] The exact previously slow HSL06 page3 raster/request was run inside the actual Railway service75eec217-756a-4ee0-bd3e-0c6d53554778, deploymented1c324c-922d-4b78-ac04-b7fbbeb2b6ea, using the deployed app environment and a diagnostic-only single60-second attempt. Request SHA82f5530c611cac346c9837c70b54240c4df3d9d48ae80128e317fb72057d0841 matches the local40.940-second request. Railway wall1.687seconds, request1.258seconds, HTTP200,11annotated images, cf-raySJC, Envoy upstream559ms. The owner's condition to increase the first-attempt deadline only if this Railway test exceeds20seconds was not met. Product single-page12/multipage20/retry14seconds remain unchanged. This single probe does not prove tail reliability; both complete HSL files still need the fresh server-origin check.

[verified] The incomplete Membership menu now also includes the code-issued registry_view:<ViewID> spellings explicitly required by LOCAL_RULE. Parent, primary and batch contracts preserve these aliases alongside existing bare Views and SF IDs. The integrated prepared-request tests cover the requested prefixes, arbitrary compound IDs remain invalid. The87-test ID profile passed after this final change. Critical geometry/component/orthographic/OCR profile110passed. Final mandatory Python selection2326passed,6subtests; the four previously uncompleted UI suites now pass with the restored local Python environment, completing all11local browser suites across the recorded unchanged-UI runs. The first resumption failed solely because the sandbox forbade localhost socket bind; the approved resumption passed. This is aggregated local evidence, not a fresh exact-SHA remote gate or deployment acceptance.

The Railway browser file-panel transfer stalled after128KiB and was abandoned. Automatic approval review rejected an intermediate private Supabase transfer until the owner explicitly authorized the diagnostic HSL archive. Private bucket evidence allows only image MIME types, so the archive was transferred to existing private originals instead. The two probe outputs were retrieved into /private/tmp/labor723-validation/mistral-research/railway-page3-{result,response}.json. No project, estimate or company settings changed. A separate automatic review then rejected the prepared source-code archive because the earlier permission specifically covered the HSL diagnostic payload. An explicit asynchronous request for temporary candidate-code and three-test-result transfer is pending. No rejected code transfer was performed.

Fresh candidate code is prepared for /tmp/labor723-candidate in the existing Railway container, using existing private originals for Furniture and both HSL PDFs. It does not replace /app or deployed modules, and its handoff transport is a local fake DB/storage client. Provider responses will be retained so any residual split can be diagnosed without repeated blind whole-file reruns. Acceptance and publication remain pending.


[verified] Owner separately authorized the temporary candidate-code and three-test-result transfer through the existing private Supabase route. Candidate2515418e2c72f7d84646a59dead108d59395a9f9 was pushed to codex/labor-v7-2-3-critical-dimensions only. The exact-SHA UI release gate succeeded in GitHub run48300166335 (gate job148294139781), all Python and three browser shards successful. No promotion performed while file acceptance is pending.

Server test scaffolding correction: the first candidate archive omitted Markdown prompts. Furniture OCR was received, but Detection failed loading detection_visual_registry_vnext_prompt.md before a Detection model call. The second launch stopped on the existing output folder, without new OCR/model calls. Inspection confirmed retained ocr.json and the missing-prompt error. Unchanged /app/agents/prompts is now linked read-only into the isolated candidate; the diagnostic resumes with the already obtained OCR for the same validation rather than charging for another identical OCR call. Initial failure is retained as startup-failure.json. HSL files still perform fresh OCR. Results are exported under server-<case>-v2.tgz to distinguish the failed diagnostic artifact. These harness failures are not product/provider acceptance evidence.


## Fresh Railway acceptance and confirmed deadline change

The first server-origin file validation did not pass HSL acceptance. Furniture recognized1object,110source refs,66measurements and its strict handoff hash passed. Fresh Parts Check completed in114.22seconds with7provider calls,55Parts,4drawers/5doors/1open shelf, zero missing panel axes, depth450/350mm. Six inventory issues remain; this does not prove the complete physical BOM. No production project writes.

Floor06 returned15objects instead of13; OCR13/15, missing3and14,17requests. Both pages timed out before response headers at20seconds then14seconds. Floor07 had9/11OCR, missing2and7,13requests, then its Membership reply failed the unchanged strict presentation-render validator. Captured response referred to known technical Views V7-017 (technical_drawing) andV7-020(section) as no_match renders with blank witnesses. No unknown/compound source-ID failure occurred. The source menu now stays closed, but its render_group_id field was still incorrectly offering every View and technical_group_id was offering renders.

The scoped ID correction restricts render_group_id to issued attachment-only Views and technical_group_id to issued technical Views plus the existing blank abstention. With no renders, omit the irrelevant output field instead of offering technical IDs. The final validator is unchanged. Mixed isometric/technical and no-render prepared-schema tests added;48focused tests passed.

Crucial raster distinction: the earlier1.687-second origin-control reused the macOS-rendered PNG (request82f5530c...). The actual Linux production renderer produces3409343bytes and requestbbc6a6a7b967c63ed5a1c35a42fff6b35455582db97069066815f3119b92c0d3. An additional single60-second test of this exact failed Railway request succeeded in34.811seconds, HTTP200, request34.544seconds, cf-raySJC, Envoy33768ms. Thus the owner's >20-second condition is met for the actual server-rendered page3. Multipage first attempt is now60seconds; single-page12seconds, one retry14seconds, existing max4workers and per-file/page scheduling unchanged. There is no added global wait when a page finishes early. This does not identify the provider's internal reason for content/time variability.

Both HSL files are being tested with fresh full OCR in /tmp/labor723-server-results-deadline60, retaining prior failed results. Diagnostic archives use server-<case>-v3.tgz. The new runtime delta needs a fresh exact-SHA gate; earlier2515418e gate no longer qualifies for the changed candidate. Production7.2.2 remains unchanged.

Offline Furniture costing of the retained refined recognition report, using the saved real080catalog/profile and network forbidden, conserves costs before and after reopen:8641.12exVAT,10196.52withVAT,4478.92materials and643.51subcontract. All panel axes known; catalog requirements resolved. Estimate partial remains true from Labor. This is deterministic saved-response validation, not the fresh Railway report. Generic old cost verification assumed no separate subcontract amount and was not applicable to this company profile; it was not weakened. The diagnostic used the canonical four-component net equation including subcontract. Initial harness serialization/field-type errors were corrected only in /private/tmp, not product code.


## Complete OCR acceptance, transport regression caught before publication

With60seconds, fresh HSL06 OCR15/15 and HSL07 OCR11/11 succeeded without retries (15and11requests). Fresh Floor06 still returns14rather than13: page3's technical wall-section View view-003 remains standalone, while view-001/view-002/view-005 form the other component. The targeted local response cited a pair not containing markedV7-003, so it was correctly ignored. Semantic rejects were duplicates, not unknown/composite IDs. This residual partition mismatch is not explained by missing OCR after the new deadline. Do not force a merge merely to obtain the benchmark count.

Floor07 exposed a regression in the unpublished optional-render transport change: provider correctly omitted presentation_render_decisions because the schema no longer requested it, but the old compiler envelope still required it. A first fix canonicalized absent render decisions to the existing empty compiler list (only when no render was issued, without changing the final validator). The saved-response replay then exposed the same optional-field assumption in batch_request, which raised KeyError before any recovery model request. Its14-object intermediate output is invalid acceptance evidence because supplements never ran. Both consumers now follow the optional contract; batch copies the render contract only when the parent has one. Tests now include no-render primary output as actually emitted by the provider and parent/batch variants with and without the optional field.69focused checks pass. The four original Discovery/role/Membership responses and fresh complete OCR are reused only in this diagnostic continuation; no cross-run product cache was added. A new continuation will execute only the previously skipped recovery calls.

GitHub run48305634106 for26989853 failed its navigation shard at objects_v2.mjs:564 (changing production days did not revoke the old proposal URL by the assertion). Navigation itself, Python, calculation and profile passed; the screenshot/DOM capture also timed out. Root cause unknown. No affected UI runtime/test files changed between the earlier passing2515418e and26989853. No test was weakened or deadline changed; a fresh exact-SHA gate is required for the final transport fixes.
