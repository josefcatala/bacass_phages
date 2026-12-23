# NanoPlot read distributions in MultiQC

When NanoPlot is enabled, **LONG-READ QC: NanoPlot / NanoStats** keeps its existing
summary table and adds two native MultiQC 1.19 line plots:

| Subsection   | X axis                          | Y axis                                             |
| ------------ | ------------------------------- | -------------------------------------------------- |
| Read quality | Mean quality per read, in Phred | Percentage of reads in each 1-Phred interval       |
| Read length  | Read length, in bp or kb        | Percentage of reads in each shared length interval |

Each sample has its own curve, with the same color in both plots. Native MultiQC
tooltips, sample controls, zoom and plot exports remain available. These are
frequency distributions rather than violin plots or kernel-density estimates.

## Data source

The pipeline runs [NanoPlot](https://github.com/wdecoster/NanoPlot) 1.48.0 with
`--raw` and its existing sample prefix. This produces
`SAMPLE-NanoPlot-data.tsv.gz` beside `SAMPLE-NanoStats.txt`, under
`reads_qc/longreads/nanoplot/`. See the NanoPlot/NanoPack reference in
[CITATIONS.md](../CITATIONS.md).

NanoPlot writes the native `lengths` and `quals` columns and computes NanoStats
from the same extracted reads. The pipeline's QC input is the concatenated
long-read input, before Porechop/Filtlong processing and optional Rasusa
subsampling. Read qualities are taken directly from NanoPlot's export; the
reporting code does not recalculate them from FASTQ quality characters or
reconstruct them from a summary median.

The native NanoPlot module patch exposes this optional file as `read_data`.
It is passed to the existing MultiQC process together with NanoStats. No extra
analysis process or package is added. Setting `skip_nanoplot: true` skips both
NanoPlot and the new distributions. Empty stub data does not generate plots.

## Interpreting the curves

- All exported reads contribute; there is no random sampling or profile cap.
- Curves are normalized separately, allowing comparison of samples with
  different read counts. Length frequencies count **reads**, not bases.
- Quality intervals are one Phred unit wide. A missing quality is excluded from
  that sample's quality denominator; it is not replaced by zero. The same read
  still contributes to the length distribution.
- Length intervals are shared across samples and chosen from readable widths
  (1, 2, 5 times a power of ten) to retain roughly at most 100 intervals over the
  full observed range. The effective width appears in the plot description.
- Points represent interval centers. An interval beginning at 10 Phred and ending
  before 11 Phred is plotted at 10.5. Curves connect histogram frequencies;
  they do not imply observations at every intermediate value.
- Long-read tails are retained. The whole percentage distribution sums to 100%
  for each sample with observations; zoom can help inspect a narrower range.

Exact read counts, observed ranges, quartiles and medians are exported in
`multiqc_data/nanoplot_read_distributions.yaml` and the report's raw data JSON.
The existing NanoStats table remains the primary summary view.

## Existing runs

NanoStats alone cannot supply either distribution. An older report without the
per-read TSV keeps its existing summary and does not invent distribution data.
To add the plots, regenerate NanoPlot with `--raw` and then regenerate MultiQC.
When a Nextflow work cache is retained, resuming the updated pipeline can reuse
unchanged assembly and annotation tasks.

MultiQC 1.19 normally excludes compressed files and large logs during discovery.
The reporting hook registers only NanoPlot's exact per-read suffix from the
discovered paths, respecting module path filters and ignore rules, and then reads
the gzip file explicitly. This does not change the global log-search limits.
