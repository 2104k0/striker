# Striker benchmark figures

DeepSeek in OpenCode on six real repositories, with tasks that ask for an engineering plan rather than an implementation. The three series are kept separate: different protocols, reviewers and samples should not be pooled into one uplift. The figures visualize recorded runs, not new experiments.

- **C**: an independent plan without Striker.
- **D**: a complete initial plan written before Striker is available.
- **R**: Striker’s revision of that same D.

**R − C** measures the observed difference from a separately generated plan. **R − D** isolates the change to the same draft, but does not control for spending a second pass. For that comparison, see [ordinary second-pass results](../draft-first/tables.md#против-дополнительного-прохода-без-навыка).

## 1. Quality by project and series

![Plan quality across six repositories. JSBSim improves by 1.42 points; Open WebUI drops by 2.50.](quality.svg)

The original three projects averaged **11.31 vs 11.47 / 20**, with Open WebUI down **2.50 points** even though its own draft improved **0.17**. The first fresh triplets averaged **11.00 → 12.17 → 13.67 / 20**. These two observations are compatible: initial drafts vary, and improving one draft does not guarantee beating an independent response.

## 2. Criterion-level detail on fresh projects

![Criterion scores for pytest retries and Pillow tiled TIFF resizing, including both independent controls.](criteria.svg)

In pytest the **0.50-point** increase over its own draft was all in the attempt-state criterion. Pillow added **2.50 points** over its draft, of which **0.50** came from the engineering core. Across both tasks the core rose from **7.67 to 8.17 / 12** after revision. See the [pytest rubric](../transfer/pytest/rubric.md), [Pillow rubric](../transfer/pillow/rubric.md) and [code probes](../transfer/diagnostics.md).

## 3. Individual reviewer scores

![Individual scores and their means for the five available texts per fresh project.](ratings.svg)

Each dot is one blinded rating session. Each project had six sessions, all from one family of reviewer agents. They rated the same available texts; neither the dots nor the differences are independent model repetitions. There was no final R2 in either project.

## 4. Tokens, time and interrupted runs

![Recorded cached input, uncached input and output tokens for each phase, with elapsed minutes and call counts.](cost.svg)

For the first fresh triplets, adding the draft and revision phases used **2.33×** and **10.18×** the recorded tokens of the corresponding plain controls; the ratio of sums was **4.86×**. Input counts repeated prompt history and cache reads, not context-window occupancy or price. The figures retain partial telemetry and do not count missing usage as zero.

| End-to-end CLI trial | Verdict | What was available |
| --- | --- | --- |
| pytest R1 | Strict check failed | Complete file; no full readback after the last edits |
| Pillow R1 | Passed | Complete file, strict trace checks and exact stdout |
| pytest R2 | Interrupted | Last snapshot only; not scored as a final answer |
| Pillow R2 | Interrupted | No final answer, no recorded provider usage |

**Bottom line:** one of four fresh invocations passed the strict CLI check. The evidence supports improvements on individual saved plans, not a general gain or a reliable end-to-end pass rate.

## Data and reproduction

[Original result tables](../draft-first/tables.md) · [Fresh result tables and raw traces](../transfer/tables.md) · [Fresh protocol](../transfer/protocol.md) · [Reviewer vectors](../transfer/ratings/) · [All benchmark notes](../README.md)

[Series CSV](series.csv) · [Per-phase usage CSV](usage.csv). Blank usage is unknown, not zero. Run `node checks/figures/render.mjs` from the repository root to regenerate all four SVGs and both CSVs from the committed score tables and review vectors without network access.

The [homepage pixel grids](pillow-pixel-test.svg) visualize the decoded RGB differences for the two negative controls in the [Pillow crop test](../transfer/pillow/box_oracle.py). With Pillow 11.3.0 installed, run `python3 -B checks/figures/render_readme_probe.py --check` to verify every cell; omit `--check` to rebuild the SVG. Blank cells match the reference on this input, not on all possible inputs.

The [homepage score comparison](review-vs-plain.svg) plots all seven unpooled reviewed-versus-plain differences from [the series CSV](series.csv); original HTTPX has no reviewed file. Verify or regenerate it with `python3 -B checks/figures/render_readme_scores.py --check` or the same command without `--check`.
