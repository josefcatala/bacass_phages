# Experimental assembly coverage QC

This opt-in branch maps processed reads independently to each **final assembly**,
after optional polishing. It supports Illumina (single or paired end), Oxford
Nanopore, hybrids, multiple samples/assemblers and multi-contig assemblies.
It does not depend on KmerFinder, CheckV, annotation or reference genomes and
never edits, filters or circularizes an assembly.

## Enable coverage

Add these parameters to the YAML passed with `-params-file`:

```yaml
skip_coverage: false
coverage_window_size: 100
coverage_min_mapq: 20
coverage_save_bam: false
coverage_multiqc_max_profiles: 25
```

| Parameter                       | Default | Meaning                                                                                                                                            |
| ------------------------------- | ------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `skip_coverage`                 | `true`  | Skip all coverage tasks. Experimental analysis is disabled by default.                                                                             |
| `coverage_window_size`          | `100`   | Plot window width in bp, at least 1. Does not change exact statistics or raw depth.                                                                |
| `coverage_min_mapq`             | `20`    | Minimum mapping quality contributing to depth (0–60).                                                                                              |
| `coverage_save_bam`             | `false` | Publish sorted BAM and BAI. They are still needed temporarily in `work/`.                                                                          |
| `coverage_multiqc_max_profiles` | `25`    | Global maximum number of selectable contig profiles in MultiQC; 0 omits profiles but retains tables, native tool summaries and all external plots. |

Example using this checkout and the existing user configuration:

```bash
/home/egbiosca/Software/Nextflow_26.10.8/nextflow \
  run /home/jfcatala/Proyectos/bacass_phages \
  -profile singularity \
  -c "$PWD/bacass-recursos.config" \
  -params-file "$PWD/bacass-params-pharokka-kmerfinder.yaml" \
  --input "$PWD/test_20250409_bacass_lon.tsv" \
  --assembly_type long \
  --assembler unicycler \
  --skip_coverage false \
  --coverage_window_size 100 \
  --outdir "$PWD/results_coverage" \
  -work-dir "$PWD/work_coverage"
```

CLI booleans may require YAML `true`/`false` values rather than quoted strings
under parameter validation. Prefer setting `skip_coverage: false` in YAML and
omitting the corresponding CLI argument if your Nextflow invocation treats it
as a string. `--coverage_window_size` is a numeric option.

## Which reads are evaluated?

The main workflow preserves channels **before** its Rasusa branch:

| Technology | Evaluated reads                                                                     | Mapping preset                                   |
| ---------- | ----------------------------------------------------------------------------------- | ------------------------------------------------ |
| Illumina   | Concatenated, processed fastp output; concatenated input if `skip_fastp` is enabled | Minimap2 `-x sr`                                 |
| Nanopore   | Porechop or Filtlong output, before optional Rasusa subsampling                     | Minimap2 `-x map-ont`                            |
| Hybrid     | Both sets above, independently mapped to the same final candidate                   | Separate Illumina and Nanopore tasks and results |

Coverage therefore measures the processed read set, which can be larger than
the reads used for assembly. **Filtlong itself can discard reads**; the preserved
channel is before Rasusa, not before Filtlong. With fastp merging enabled, the
same `reads` output used by the assembly workflow is evaluated. Original/raw
input coverage is not claimed. Each report records `coverage_read_source`.

The branch uses every final candidate, including candidates that have not been
polished, and retains sample, assembly ID, assembler, polishing and technology.
Contig IDs are scoped to that candidate; identical `contig1` identifiers from
different assemblies do not merge.

## Alignment and depth policy

- Minimap2 emits coordinate-sorted BAM through its installed official module.
  Primary, secondary, supplementary and unmapped records are retained in BAM
  for auditing. No duplicate-marking operation is added.
- Mosdepth receives `--flag 3844 --mapq <coverage_min_mapq>`: unmapped (4),
  secondary (256), QC-failed (512), duplicate-marked (1024) and supplementary
  (2048) records do not contribute to depth. The mask is fixed and recorded.
- Mosdepth's mate-overlap correction remains enabled. Overlapping paired reads
  contribute once per overlapping base; no `--fast-mode` or fragment mode is used.
- Coverage follows aligned bases and CIGAR operations, not the entire reference
  span of a gapped alignment. No extra base-quality threshold is applied.
- SAMtools stats/flagstat summarize the full alignment, without the Mosdepth
  MAPQ/flag filters. Native plots can consequently use different denominators.
- The custom **mapped-read percentage** is `primary mapped / primary reads`,
  including QC-pass and QC-fail counts and all MAPQ values. Paired mates count
  as individual reads. It is not the fraction of reads passing the depth filter.

All contig lengths come from SAMtools faidx. Missing depth spans and completely
uncovered contigs are treated as zero. Exact base-weighted depth statistics use
the full contig/assembly length, never just mapped regions or plot windows:

- **Depth**: number of qualifying aligned reads covering a base, with mate-overlap
  correction. Mean, median, minimum, maximum and population standard deviation
  include zeros. Assembly statistics pool all bases, rather than averaging contig means.
- **Breadth**: percentage of assembly/contig positions with depth at least 1.
- **Mapped-read percentage**: read-level alignment measure defined above; it
  must not be interpreted as breadth or genome completeness.

TSV depth distributions give exact counts of positions at each integer depth.
Mosdepth's native distributions additionally describe the fraction at or above
each depth. Unavailable read percentages (no reads) are recorded as missing,
not as a fictitious zero.

## Results and coordinates

```text
assembly_qc/coverage/
├── SAMPLE/
│   └── ASSEMBLER/
│       └── ASSEMBLY_ID/              # includes polishing suffix when present
│           └── illumina|nanopore/
│               ├── statistics/
│               │   ├── *.summary.tsv
│               │   ├── *.contigs.tsv
│               │   ├── *.depth_distribution.tsv
│               │   ├── *.report.json
│               │   ├── *.stats
│               │   ├── *.flagstat
│               │   └── *.mosdepth.*.txt
│               ├── depth/
│               │   ├── *.per-base.bed.gz
│               │   ├── *.per-base.bed.gz.csi
│               │   └── *.windows.bed.gz
│               ├── plots/
│               │   └── *.contig_NNNNN.png|svg
│               └── alignment/       # only with coverage_save_bam
│                   └── *.bam|bam.bai
└── multiqc/
    └── coverage_*_mqc.json
```

Task/file IDs use a stable digest of sample, assembly ID and technology to avoid
collisions. Directory components preserve safe names; unsafe names are escaped
with an additional digest. Original labels remain in metadata and plot titles.
Contig ordinals are filenames only; complete contig IDs are recorded in tables,
JSON and figure titles, avoiding unsafe paths and collisions from contig names.

Mosdepth's per-base BED is lossless **run-length encoding**, not averaged depth.
BED and windows use 0-based half-open `[start,end)` coordinates. Plots use
**1-based** genomic positions, with base boundaries at `start + 0.5` and
`end + 0.5`. The final window is shortened at the contig end. Window means are
weighted by actual covered bases, including zeros. The dashed line is the
exact contig mean. A colored baseline marks exact zero-depth spans even when
window averaging masks them. Labels are in English.

## MultiQC

Native Mosdepth and SAMtools modules consume the original logs. Their retained
plots and the pipeline's custom content share one **ASSEMBLY QC: Coverage**
section, with short subsection titles in the sidebar:

1. **Cumulative depth** — Mosdepth: percentage of assembly bases covered by at
   least each depth.
2. **Mean contig depth** — Mosdepth: average depth of each final contig.
3. **Mapped reads** — SAMtools stats: mapped, MAPQ-zero and unmapped reads.
4. **Genomic profiles** — pipeline profiles from Mosdepth intervals.
5. **Contig statistics** — exact zero-inclusive depth statistics per contig.
6. **Assembly comparison** — assembly statistics with SAMtools primary-read
   counts and Mosdepth-derived depth and breadth.

The software and metric definitions appear in each subsection's description.
The non-cumulative coverage distribution, alignment-metrics panel and Flagstat
panel are omitted from the report. Their original logs and parsed data remain
available. Software Versions and the Workflow Summary retain their final positions.

Genomic profiles have three dependent selectors: **Assembly**, **Technology**
and **Contig**. Changing the assembly updates the available technologies;
changing either selection updates the matching contigs. Only combinations
with an embedded profile are offered. Assembly IDs shared by different samples
are disambiguated with the sample name.

All external PNG/SVG profiles are generated. Embedded profiles are sorted by
sample, assembly and technology, capped by `coverage_multiqc_max_profiles`, and
limited to approximately 2,000 windows per contig. The report states how many
profiles were included, the configured limit and how to override it. The default
limit is 25; change it in the parameters YAML, for example
`coverage_multiqc_max_profiles: 50`, or on the command line with
`--coverage_multiqc_max_profiles 50`. A value of 0 omits embedded profiles.
This cap does not remove table rows or external files.
The embedded profile uses window means, so consult external zero-span marks or
the raw BED for exact numeric values. Embedded SVG also marks exact zero spans
on the baseline. Large sample/contig tables can still
increase report size.

## Scientific limitations

Coverage alone does not demonstrate completeness, circularity or absence of
assembly errors. Repeats, duplicated regions, chimeric alignments, coverage bias,
read processing and ambiguous mapping can change depth. Excluding supplementary
alignments can reduce apparent support near circular boundaries or structural
breakpoints. MAPQ filtering can remove ambiguous repeat support. Minimap2's
short-read preset is used for consistency with the installed module; this is
not a validated claim that it outperforms dedicated short-read aligners.

The branch does not choose a winning assembler, correct consensus sequences,
detect circularity or remove contigs. Comparisons are most interpretable when
the same read set and alignment policy are used. Hybrid technology depths must
be interpreted separately, not added as interchangeable evidence.

See the [development audit and validation record](development/genome_coverage.md)
for module versions, design decisions and reproducible test commands.
