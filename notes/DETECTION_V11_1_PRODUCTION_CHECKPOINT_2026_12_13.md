# Detection 11.1 production checkpoint, 13 December 2026

The owner requested a recoverable baseline after six live runs. Grouping acceptance remains partial. No runtime or configuration changes accompany this checkpoint.

* Deployed commit `d548a004c90151d6860669b281bb7adcf145fa15`, tag `detection-v11.1-production-checkpoint-2026-12-13`, build `detection-v11.1-b20261213173009-projections`.
* Separate records tag `detection-v11.1-checkpoint-records-2026-12-13` adds this note only. Rollback tag `detection-v11-pre-v11.1-rollback-2026-12-13` points to the previous release `55fcddf6650336d35691af14dbf5ef0950e7c491`. Restore through a new gated release with synchronized build markers.
* The [required gate](https://github.com/kzhivin-lgtm/costerly-app/actions/runs/49128108641/job/151126661369) passed on the deployed SHA. The separate Workers Builds job failed. Cloudflare Pages passed. After a registry upload error, Railway successfully deployed the same commit. The public wrapper and embedded Core reported the same build.
* Six server cycles reached first File Review render. Both OCR providers covered 35 pages. One timeout recovered. All six naming ID checks passed. Four browser completion events were captured. These measurements cover Detection only.

## Verified boundaries

On the larger indexed document, the reference pair score increased from 65/101 to 98/101. Fourteen cards remained for thirteen expected items. A three-view group still split and one reference view lacked a geometric match. In the eleven-item document, fourteen cards were published. Sixteen expected pairs were present as owned views, twenty-one when counting three whole-plan references. Previously the score was twenty-two with two incorrect links. No incorrect links were found among comparable pairs in this run. Shared context must remain distinct from production ownership. Neither count alone nor one run proves stability. Two smaller controls retained all expected pairs. Separate checks covered the other two documents at the object level.

Keep the original technical evidence private. Prioritize the split on the sixth sheet, shared-plan attribution, missing or differently bounded views and partner spelling. Recheck all controls before accepting changes. No new experiment is authorized by the checkpoint.
