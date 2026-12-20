# Widget bundles used on the Software page

Built from source on 2026-12-20; rebuild to update.

| File | Source | Commit | License |
|---|---|---|---|
| heat-tree.iife.min.js | github.com/grunwaldlab/heat-tree (`npm run build`), v0.3.1 | 2634290 | MIT |
| msnwidget.iife.min.js, msnwidget.css | github.com/grunwaldlab/msnwidget (`npm run build:lib`) | 839dab6 | see repo |

Example data:
- `data/weisberg_2020_mlsa.tre`, `data/weisberg_2020_metadata.tsv` — from the heattree R package (inst/extdata); Weisberg et al. 2020, Science.
- `data/prubi_gbs.vcf.gz.bin`, `data/population_data.gbs.txt` — from msnwidget docs; Tabima et al. 2018, MPMI. The `.bin` copy avoids servers auto-decompressing `.gz`.
| meta-map-widget.iife.min.js | github.com/grunwaldlab/meta-map-widget (`npm run build`), v0.1.1 | fbd2980 | MIT |

- `data/pathogensurveillance-test-samples.tsv` — the 10-sample bacterial test set from the PathogenSurveillance pipeline (via msnwidget notes); coordinates are illustrative.
