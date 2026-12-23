# NanoPlot distribution reporting

Branch: `feature/nanoplot-multiqc-distributions`, based on `dev` at `dafb4ae`.
The requested violin plots were changed to native MultiQC distributions during
review. The report retains the NanoStats table and adds Read quality and Read
length under the same module.

## Implementation

- NanoPlot 1.48.0 runs with `--raw`. Its registered nf-core module patch exposes
  the optional `*NanoPlot-data.tsv.gz` output and emits only a header in stubs.
- The existing QC subworkflow and reporting channel carry this output to the
  same MultiQC process. No process or tool version is added.
- `bin/nanoplot_distributions.py` reads native per-read qualities and lengths.
  Histograms include all reads, use shared intervals and normalize each sample
  independently. Missing qualities remain missing; zero quality remains valid.
- The hook registers the exact compressed export suffix from MultiQC's
  discovered paths, bypassing only its general compressed-file/large-log skip
  for those exports. Module path filters and ignore rules remain active.
- Native MultiQC line plots handle rendering, tooltips, zoom and exports. Colors
  are assigned by the full sorted sample set so a sample stays the same color
  even when another sample has no quality data.
- The reporting process includes the imported helper's SHA-256 in its script,
  so a change to that helper invalidates the reporting task's resume cache.
- Legacy snapshot filename lists add only the nine new data/plot artifacts.
  Their generated numeric contents are checked explicitly in the new integration
  test rather than through unrelated whole-pipeline checksum snapshots.

## Verification

- Four numerical Python tests cover exact summaries, percentages, missing and
  zero qualities, long-read tails, empty inputs and invalid values.
- Real NanoPlot/MultiQC tests use two synthetic samples with the same FASTQ
  basename, 48 versus 96 reads and known medians. Their native curves are equal
  despite the different counts and each sums to 100%. Skip and stub behavior
  are checked separately.
- The complete review report uses the original input reads of 14B, 4AA and 8BA.
  Counts are 3385, 3569 and 1802. All previous raw metrics, including NanoStats,
  Porechop, reference-aware QUAST and coverage, match the previous corrected 9b
  report. The only new raw dataset is `nanoplot_read_distributions`.
- Quality curves use one-Phred intervals; the real-data length curves use shared
  500-bp intervals. All three curves sum to 100% in both plots.
- The report was inspected in Chromium with the same short sidebar labels.

Review artifacts are excluded from Git under
`testing/nanoplot-distributions-review/`; open `multiqc_report.html` there.
