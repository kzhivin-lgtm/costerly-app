# Labor V5.14, row-level price activation safety

3.17.4.18, active implementation/verification. Owner explicitly approved next
releaseV5.14 after diagnosis-only. Remote mainf1eb6d4a/branchce86afa5 checked;
.17 was latest distinct objective, same3.17.4block, .18 free. Last technical
releaseV5.13 preserved, full accepted checkpointV5.4 unchanged. Foreign DONE41,
LEGACY71, TODO strategy52 and node_modules/outputs remain protected/excluded.

Confirmed mechanism: strict ready positive-price assertion has existed since
21September2026,56a9aee4e; recent Labor releases did not add it. Activation guard
missed zero normalized price/zero conversion, so one contradictory ready row
aborted the agent result before existing non-candidate filtering/Needs Review.
Synthetic replay confirmed this; exact original photo row/OCR/model cause stays
unknown and is not claimed repaired by changing a recognizer.

Approved boundary: existing arithmetic recomputes only from positive printed
raw_price and proven conversion_factor, including a zero output within cent
tolerance. Existing activation guard demotes unresolved normalized price or
conversion to existing Review, no schema relaxation. No-price non-candidates
continue through existing discard/count rules. Known supplier service billing
retains its existing proven-unit resolution and clears the new transient reason.
Manual Review save clears it only after existing valid-price checks. Existing supplier/default checks keep unresolved conversion blocked and may
resolve only their already-proven positive pricing basis. No new model calls/retries, fields,
DB migration, uploader/layout/navigation/timer/observer or notification system.

Protected behavior: printed-price authority (no deriving unit price from total),
strict final validator, active positive catalog prices, unrelated good rows and
prior files, source audit/counts, VAT/supplier/catalog identity, existing service
rows, manual Review/save, UI responsiveness and all prior release contracts.

Verification: mixed-source agent replay with mocked external response and real
normalizers/validator, deterministic recoverable zero, positive-price unresolved
conversion, no-price filtering, malformed strict failure, manual Review fix and
existing service behavior. Full local/clean exact-SHA remote contract and public
Core/wrapper/version/reload/handoff required before publication.

Targeted evidence:335existing Price Sources checks passed after the runtime
change. Seven selected checks passed (six new parameterized cases plus the
extended existing manual-save audit); the mixed-source replay uses actual
run_price_source_agent normalizers/strict validator with only the external
response mocked. No paid request or production data write. Full gate pending.
