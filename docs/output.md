# nf-core/bacass: Output

Optional Pharokka genome maps are published under
`annotation/plots/pharokka/<assembly-id>/`, with PNG/SVG per plotted contig and
contig/provenance tables. See [Pharokka Plot](pharokka_plot.md).

## Introduction

This document describes the output produced by the pipeline. Most of the plots are taken from the MultiQC report, which summarises results at the end of the pipeline.

The directories listed below will be created in the results directory after the pipeline has finished. All paths are relative to the top-level results directory.

## Pipeline overview

The pipeline is built using [Nextflow](https://www.nextflow.io/) and processes data using the following steps:

- [Quality trimming and QC](#quality-trimming-and-qc)
  - [Short Read Trimming](#short-read-trimming)
  - [Short Read RAW QC](#short-read-raw-qc)
  - [Long Read Trimming](#long-read-trimming)
  - [Long Read RAW QC](#long-read-raw-qc)
- [Taxonomic classification](#taxonomic-classification)
- [Assembly Output](#assembly-output)
  - [Polished assemblies](#polished-assemblies)
- [CheckV viral quality assessment](#checkv-viral-quality-assessment)
- [Pharokka phage annotation](#pharokka-phage-annotation)
- [Assembly QC with QUAST and BUSCO](#assembly-qc-with-quast-and-busco)
- [Annotation](#annotation)
- [Report](#report)
- [Pipeline information](#pipeline-information) - Report metrics generated during the workflow execution

## Quality trimming and QC

### Short Read Trimming

This step quality trims the end of reads, removes degenerate or too short reads and if needed,
combines reads coming from multiple sequencing runs.

<details markdown="1">
<summary>Output files</summary>

- `reads_qc/shortreads/fastp/trimmed_reads/`
  - `*.fastp.fastq.gz`: The trimmed/modified/unmerged fastq reads

</details>

### Short Read RAW QC

[FastQC](http://www.bioinformatics.babraham.ac.uk/projects/fastqc/) gives general quality metrics about your sequenced reads. It provides information about the quality score distribution across your reads, per base sequence content (%A/T/G/C), adapter contamination and overrepresented sequences. For further reading and documentation see the [FastQC help pages](http://www.bioinformatics.babraham.ac.uk/projects/fastqc/Help/).

![MultiQC - FastQC sequence counts plot](images/mqc_fastqc_counts.png)

![MultiQC - FastQC mean quality scores plot](images/mqc_fastqc_quality.png)

![MultiQC - FastQC adapter content plot](images/mqc_fastqc_adapter.png)

> [!NOTE]
> The FastQC plots displayed in the MultiQC report shows _untrimmed_ reads. They may contain adapter sequence and potentially regions with low quality.

<details markdown="1">
<summary>Output files</summary>

- `reads_qc/shortreads/fastqc/raw/`
  - `*.html`: FastQC report containing quality metrics.
  - `*.zip`: Zip archive containing the FastQC report, tab-delimited data file and plot images.

![FastQC report](images/fastqc.png)

</details>

### Assembly coverage QC (optional)

With `skip_coverage: false`, `assembly_qc/coverage/` contains statistics, exact
zero-inclusive depth, window means and PNG/SVG profiles for every final
assembly/technology. BAM and BAI publication requires `coverage_save_bam: true`.
MultiQC includes native Mosdepth/SAMtools results and custom assembly/contig
tables with a bounded set of selectable profiles. See [the coverage guide](coverage.md)
for the directory layout, coordinates, alignment policy and scientific limits.

### Long Read Trimming

This step performs long read trimming on Nanopore input (if provided) using [PoreChop](https://github.com/rrwick/Porechop) or filtering using [Filtlong](https://github.com/rrwick/Filtlong). Optionally, long reads can be downsampled to a target genome coverage using [Rasusa](https://github.com/mbhall88/rasusa) prior to trimming.

<details markdown="1">
<summary>Output files</summary>

- `reads_qc/longreads/porechop/`
  - `*.fastq.gz`: The trimmed FASTQ file
  - `*.log*`: Log file

- `reads_qc/longreads/filtlong/`
  - `*.fastq.gz`: The trimmed FASTQ file
  - `*.log*`: Log file

- `reads_qc/longreads/rasusa/`
  - `*.fastq.gz`: The downsampled FASTQ file
  - `*.log*`: Log file with downsampling statistics

</details>

### Long Read RAW QC

These steps perform long read QC for input data (if provided).

NanoPlot exports `SAMPLE-NanoPlot-data.tsv.gz` alongside `SAMPLE-NanoStats.txt`
under `reads_qc/longreads/nanoplot/`. MultiQC uses the per-read export to add
**Read quality** and **Read length** distributions to the existing NanoPlot /
NanoStats section. Curves show percentages of reads in shared intervals; the
summary table is retained. See [data sources and interpretation](nanoplot_distributions.md).

Please refer to the documentation of [NanoPlot](https://github.com/wdecoster/NanoPlot), [PycoQC](https://a-slide.github.io/pycoQC/) and [ToulligQC](https://github.com/GenomiqueENS/toulligQC) if you want to know more about the plots created by these tools.

<details markdown="1">
<summary>Output files</summary>

- `reads_qc/longreads/nanoplot/`: Various plots in HTML and PNG format

- `reads_qc/longreads/pycoqc/`
  - `*_pycoqc.html`: QC report in HTML format
  - `*_pycoqc.json`: QC report in JSON format

- `reads_qc/longreads/toulligqc/`
  - `*/report.html`: QC report in HTML format

Example plot from Nanoplot:

![Nanoplot](images/nanoplot.png)

Example plot from ToulligQC:

![ToulligQC](images/toulligqc.png)

</details>

## Taxonomic classification

This QC step classifies your reads using [Kraken2](https://ccb.jhu.edu/software/kraken2/) a k-mer based approach. This helps to identify samples that have purity
issues. Ideally you will not want to assemble reads from samples that are contaminated or contain
multiple species. If you like to visualize the report, try
[Pavian](https://github.com/fbreitwieser/pavian) or [Krakey](http://krakey.info/).

<details markdown="1">
<summary>Output files</summary>

- `taxonomy/kraken2/shortreads/`
  - `*.kraken2.report.txt`: Classification of short reads in the Kraken(1) report format.
- `taxonomy/kraken2/longreads/`
  - `*_longreads.kraken2.report.txt`: Classification of long reads in the Kraken(1) report format.

See [webpage](http://ccb.jhu.edu/software/kraken/MANUAL.html#sample-reports) for more details.

Exemplary Kraken2 report screenshot:

![Kraken2 report](images/kraken2.png)

</details>

## Reads QC and Sample purity

The pipeline includes a dedicated step for short and long reads QC as well as contamination analysis using [Kmerfinder](https://bitbucket.org/genomicepidemiology/kmerfinder/src/master/). This process helps assess the quality and purity of the samples.

<details markdown="1">
<summary>Output files</summary>

- `taxonomy/kmerfinder/{ID}/`
  - `*_results.txt`: Kmerfinder report table containing reads QC results and taxonomic information.
- `taxonomy/kmerfinder/`
  - `kmerfinder_summary.csv`: A CSV file containing the most relevant results of all samples analyzed with Kmerfinder.

</details>

With `kmerfinder_db_type: inphared`, the existing KmerFinder reports are retained.
Additional outputs are:

- `taxonomy/kmerfinder/selected_references/{sample}/{sample}.reference.json`:
  selected accession, rank, coverages, thresholds and database release, or
  `no_hits` / `below_coverage_thresholds` when no reference was selected.
- `taxonomy/kmerfinder/selected_references/{sample}/{sample}.reference.fna`:
  local reference sequence, only when selected. No GFF is generated.
- `pipeline_info/kmerfinder_database.json`: preparation manifest and the scope
  of runtime validation. Startup checks the layout; extraction verifies the
  reference lookup table and selected FASTA record. Full database checksums
  can be checked explicitly with `kmerfinder_inphared.py validate --verify-hashes`.

For a prepared INPHARED2/NCBI snapshot, the database manifest identifies the
metadata collection and actual sequence provider separately. Its embedded source
manifest preserves acquisition hashes and the PhageBank provenance. Curated
metadata describe the original collection and are not recalculated for NCBI
sequence updates; the acquisition manifest records length differences.

In this mode, the native report's `# Assembly` compatibility field holds a
**sequence accession**, including its version when present in the input.
Its `Species` compatibility field contains the reference description, not an
inferred species. The sample summary in CSV/MultiQC labels accession columns
as `Best/Second hit reference accession (KmerFinder)`. These ranked hits can
differ from the selected QUAST reference if coverage thresholds exclude them;
the reference JSON records the actual selection. Missing TaxID or species in
the source metadata is recorded as `unknown`.

## Assembly Output

Trimmed reads are assembled with [Unicycler](https://github.com/rrwick/Unicycler) or [MEGAHIT](https://github.com/voutcn/megahit) in `short` assembly mode. In `hybrid` mode, [Unicycler](https://github.com/rrwick/Unicycler) and [Dragonflye](https://github.com/rpetit3/dragonflye) are available. For long-read assembly, the pipeline supports [Unicycler](https://github.com/rrwick/Unicycler), [Canu](https://github.com/marbl/canu), [Miniasm](https://github.com/lh3/miniasm), [Flye](https://github.com/mikolmogorov/Flye), [Raven](https://github.com/lbcb-sci/raven), [Dragonflye](https://github.com/rpetit3/dragonflye), and [Autocycler](https://github.com/rrwick/Autocycler).
Unicycler is a pipeline on its own, which at least for Illumina reads mainly acts as a frontend to Spades with added polishing steps.

With the default `--assembly_type auto`, nf-core/bacass detects the read type for each sample and runs only compatible assemblers. Output sample IDs include a `-short`, `-long`, or `-hybrid` suffix before the assembler name by default; this can be disabled with `--assembly_type_label false`. Sample IDs are unchanged when an explicit `--assembly_type` is selected.

<details markdown="1">
<summary>Output files</summary>

- `assembly/unicycler/`
  - `*-unicycler.scaffolds.fa`: Final assembly in fasta format
  - `*-unicycler.assembly.gfa`: Final assembly in Graphical Fragment Assembly (GFA) format
  - `*-unicycler.unicycler.log`: Log file summarizing steps and intermediate results on the Unicycler execution

Check out the [Unicycler documentation](https://github.com/rrwick/Unicycler) for more information on Unicycler output.

- `assembly/megahit/`
  - `*-megahit.contigs.fa.gz`: Final assembly in FASTA format
  - `*-megahit.log`: Log file summarizing MEGAHIT execution

Check out the [MEGAHIT documentation](https://github.com/voutcn/megahit) for more information on MEGAHIT output.

- `assembly/canu/`
  - `*-canu.contigs.fasta.gz`: Final assembly in fasta format
  - `*-canu.report`: Log file summarizing steps and intermediate results

Check out the [Canu documentation](https://canu.readthedocs.io/en/latest/index.html) for more information on Canu output.

- `assembly/miniasm/`
  - `*-miniasm.fasta.gz`: Assembly in Fasta format
  - `*-miniasm_assembly_consensus.fasta.gz`: Consensus assembly in fasta format (polished by Racon)

Check out the [Miniasm documentation](https://github.com/lh3/miniasm) for more information on Miniasm output.

- `assembly/flye/`
  - `*-flye.assembly.fasta.gz`: Assembly in Fasta format

Check out the [Flye documentation](https://github.com/mikolmogorov/Flye) for more information on Flye output.

- `assembly/raven/`
  - `*-raven.fasta.gz`: Assembly in Fasta format

Check out the [Raven documentation](https://github.com/lbcb-sci/raven) for more information on Raven output.

- `assembly/dragonflye/`
  - `*-dragonflye.fa`: Assembly in Fasta format
  - `*-dragonflye.dragonflye.log`: Log file containing the report of the dragonflye process

Checkout the [Dragonflye](https://github.com/rpetit3/dragonflye) documentation for more information of the Dragonflye output.

- `assembly/autocycler/`
  - `<assembler>/<sample>-<subset>-<assembler>*.fasta.gz`: Assembly of `assembler` and `sample` of `subset`. Also includes other assembler-specific files as detailed above.
- `assembly/autocycler/combine/`
  - `<sample>-autocycler/consensus_assembly.fasta`: Assembly of `sample` in Fasta format
  - `<sample>-autocycler/consensus_assembly.gfa`: Assembly of `sample` in Graphical Fragment Assembly (GFA) format
  - `<sample>-autocycler/consensus_assembly.yaml`: Assembly statistics of `sample` in yaml format

Checkout the [Autocycler](https://github.com/rrwick/Autocycler) documentation for more information of the Autocycler output.

</details>

### Polished assemblies

Assemblies that include ONT long reads, including hybrid assemblies, can be polished using [Medaka](https://github.com/nanoporetech/medaka) or [NanoPolish](https://github.com/jts/nanopolish). Nanopolish requires Fast5 files.

<details markdown="1">
<summary>Output files</summary>

- `assembly/polishing/medaka/*_polished_genome.fa`
  - `*_polished_genome.fa`: Polished consensus assembly in fasta format
  - `calls_to_draft.bam`: Alignment in bam format
  - `calls_to_draft.bam.bai`: Index of alignment
  - `consensus.fasta.gaps_in_draft_coords.bed`
  - `consensus_probs.hdf`

- `assembly/polishing/nanopolish/`
  - `polished_genome.fa`: Polished consensus assembly in fasta format

</details>

## CheckV viral quality assessment

When enabled, CheckV assesses each final assembly independently, retaining sample,
assembler, assembly type and polishing metadata. Compressed assemblies are
decompressed in a separate task; the original assembly is preserved.

- `assembly_qc/checkv/<assembly-id>/`:
  - `quality_summary.tsv`: integrated per-contig quality and completeness results.
  - `completeness.tsv`: detailed completeness estimates and associated evidence.
  - `contamination.tsv`: detected nonviral regions and contamination estimates.
  - `complete_genomes.tsv`: candidate complete genomes and terminal-repeat evidence.
  - `viruses.fna`, `proviruses.fna`: CheckV-derived sequences, kept separate from
    the original assemblies and never used automatically as annotation inputs.
- `pipeline_info/checkv_database.json`: release, source and metadata-table checksums.
- `databases/checkv/`: prepared database files, only when explicit download is enabled.

Estimates apply per contig. Do not sum completeness across contigs without a
validated biological justification. An unavailable estimate is not proof of an
incomplete genome, and terminal repeats do not establish physical circularity.
CheckV complements QUAST and does not establish assembly correctness, purity or
taxonomic identity on its own. MultiQC includes a per-contig results table and
a chart counting quality categories per final assembly. Missing estimates remain
blank; completeness is not averaged or summed across contigs.

## Pharokka phage annotation

With `--annotation_tool pharokka`, the complete annotation directory is published
under `annotation/pharokka/<assembly-id>_pharokka/`. Assembly IDs retain sample,
assembler and polishing provenance. The directory preserves all products from
the pinned Pharokka version, including:

- `<assembly-id>.gbk` and `<assembly-id>.gff`.
- CDS nucleotide/protein FASTAs, normally `phanotate.ffn` and `phanotate.faa` in
  standard mode. Their basename follows the selected gene predictor.
- Merged CDS annotations, function counts, length/GC/CDS-density tables.
- Optional CARD, VFDB and INPHARED Mash results, when produced.
- Logs and any explicitly requested derived/reoriented products.

The complete directory is also available on the subworkflow's `results` channel
with the original metadata map, so files not individually declared by the
upstream module are preserved. Pharokka does not promise a separate unchanged
genome FASTA in this directory; retain the pipeline's original assembly products.
The annotation's GenBank/GFF carry sequence information, and any reoriented
FASTA remains a separate derived product. No automatic reorientation is enabled.

`pipeline_info/pharokka_database.json` records database provenance; software
versions remain in the common pipeline version report. Databases prepared through
explicit download are published in `databases/pharokka/`. MultiQC includes a
per-contig table of length, GC percentage, coding density, CDS, unknown functions,
RNAs, CRISPRs and CARD/VFDB hit counts, plus a CDS functional-category chart per
assembly. CARD/VFDB hits are annotation evidence, not phenotypic confirmation.

## Assembly QC with QUAST and BUSCO

The assembly QC is performed with [QUAST](http://quast.sourceforge.net/quast) for all assemblies in one report. It reports multiple metrics including number of contigs, N50, lengths etc in form of an html report. It further creates an HTML file with integrated contig viewer (Icarus).

When reference-based QUAST reports are available, MultiQC prioritizes them for
each assembly over the reference-free reports. Misassemblies, mismatches, indels
and genome fraction therefore come from that assembly's selected reference
comparison. Assemblies without a reference retain their basic QC metrics;
unavailable reference metrics remain missing rather than being replaced by zero.

It also runs [BUSCO](https://busco.ezlab.org/), a software which assess genome quality based on the presence of lineage-specific single-copy orthologs

<details markdown="1">
<summary>Output files</summary>

- `assembly_qc/quast/overall/report/`
  - `report.tsv`: Assembly QC metrics in tab-separated format.
  - `icarus.html`: QUAST's contig browser as HTML
  - `report.html`: QUAST assembly QC as HTML report
  - `report.pdf`: QUAST assembly QC as pdf

- `assembly_qc/quast/per_sample/<sample>/`: comparisons of assembly candidates for a sample.
- `assembly_qc/quast/per_reference/<reference>/`: comparisons against accepted references, when available.

- `assembly_qc/busco/`: BUSCO reports
  - `<SampleName>-<Assembler>-<PolishingMethod>-<BuscoLineage>-busco.batch_summary.txt`: BUSCO batch summary
  - `<SampleName>-<Assembler>-<PolishingMethod>-<BuscoLineage>-busco.log`: BUSCO execution log.
  - `short_summary.specific.<BuscoLineage>.<SampleName>-<Assembler>-<AssemblyFileName>.txt`: BUSCO short summary in text format.
  - `short_summary.specific.<BuscoLineage>.<SampleName>-<Assembler>-<AssemblyFileName>.json`: BUSCO short summary in JSON format.

![QUAST QC](images/quast.png)

![Icarus](images/icarus.png)

</details>

## Annotation

By default, the assembly is annotated with [Prokka](https://github.com/tseemann/prokka) which acts as frontend for several annotation tools and includes rRNA and ORF predictions. Alternatively, on request, the assembly is annotated with [Bakta](https://github.com/oschwengers/bakta), [DFAST](https://github.com/nigyta/dfast_core) or [LIFTOFF](https://github.com/agshumate/Liftoff).

<details markdown="1">
<summary>Output files</summary>

- `annotation/prokka/{ID}/`
  - `*.gff`: Annotation in gff format
  - `*.txt`: Annotation in text format
  - `*.faa`: Protein sequences in fasta format

See [Prokka's documentation](https://github.com/tseemann/prokka#output-files) for a full description of all output files.

![Prokka annotation](images/prokka.png)

- `annotation/bakta/{ID}/`
  - `*.gff3`: Annotations in gff3 format
  - `*.txt`: Summary in txt format
  - `*.faa`: CDS/sORF amino acid sequences in fasta format

See [Baktas's documentation](https://github.com/oschwengers/bakta#output) for a full description of all output files.

- `annotation/dfast/{ID}_results/`
  - `genome.gff`: Annotation in gff format
  - `statistics.txt`: Annotation statistics in text format
  - `protein.faa`: Protein sequences in fasta format

- `annotation/liftoff/`
  - `{ID}.gff3`: Annotation in gff format
  - `{ID}.polished.gff3`: Polished lifted annotations in gff format
  - `{ID}.unmapped.txt`: Unmapped reference annotations

See [LIFTOFF's documentation](https://github.com/agshumate/Liftoff#output) for a full description of all output files.

</details>

## Report

[MultiQC](http://multiqc.info) generates a single HTML report summarising pipeline QC results for all samples. Further statistics are available in the report data directory, and software versions are included for traceability. For more information about MultiQC reports, see <http://multiqc.info>.

When enabled, CheckV and Pharokka appear as assembly QC and annotation sections,
alongside the inherited BUSCO and Prokka sections. The viral sections use
[MultiQC custom content](https://docs.seqera.io/multiqc/custom_content), compatible
with the pipeline's pinned MultiQC 1.19. Each table row identifies its assembly
(including assembler/polishing suffixes) and contig, so contig names reused across
samples remain separate. Only small summary tables are staged for viral reporting.
Skipped tools do not create report sections.

`Software Versions` is the penultimate section, immediately before
`nf-core/bacass Workflow Summary`, including when viral tools are enabled.
Its `bacass_phages` entry shows the pipeline version and seven-character Git
commit, for example `2.7.2 - 654bf36`. The version and commit are also saved in
`pipeline_info/nf_core_bacass_software_mqc_versions.yml`. Local checkouts use
their Git HEAD when Nextflow does not supply a commit. If neither source is
available, the entry explicitly says `commit unavailable`. The commit identifies
the committed revision; local uncommitted changes are not represented by that ID.

Each tool has one main section in the report and navigation menu:
`ASSEMBLY QC: CheckV` contains `Quality categories` and `Contigs`;
`ANNOTATION: Pharokka` contains `CDS functions` and `Contigs`.

To update an existing run, repeat its original command against this local fork
with the same inputs, YAML/config files, work directory and output directory,
adding `-resume`. Nextflow can reuse successful unchanged tasks and run the new
report converters and updated MultiQC task. Keep the original database settings
and software versions to preserve cache reuse. Files that have been deleted from
the work directory may require the corresponding tasks to run again.

<details markdown="1">
<summary>Output files</summary>

- `multiqc/`
  - `multiqc_report.html`: a standalone HTML file that can be viewed in your web browser.
  - `multiqc_data/`: directory containing parsed statistics from the different tools used in the pipeline.
    The viral sections export `multiqc_checkv_contigs_plot.yaml`,
    `multiqc_checkv_quality_plot.yaml`, `multiqc_pharokka_contigs_plot.yaml` and
    `multiqc_pharokka_functions_plot.yaml` when those tools produce results.
  - `multiqc_plots/`: directory containing static images from the report in various formats.
  - `summary_assembly_metrics_mqc.csv`: custom table containing most relevant assembly QC metrics.

</details>

### Pipeline information

[Nextflow](https://www.nextflow.io/docs/latest/tracing.html) provides excellent functionality for generating various reports relevant to the running and execution of the pipeline. This will allow you to troubleshoot errors with the running of the pipeline, and also provide you with other information such as launch commands, run times and resource usage.

<details markdown="1">
<summary>Output files</summary>

- `pipeline_info/`
  - Reports generated by Nextflow: `execution_report.html`, `execution_timeline.html`, `execution_trace.txt` and `pipeline_dag.dot`/`pipeline_dag.svg`.
  - Reports generated by the pipeline: `pipeline_report.html`, `pipeline_report.txt` and `software_versions.yml`. The `pipeline_report*` files will only be present if the `--email` / `--email_on_fail` parameter's are used when running the pipeline.
  - Reformatted samplesheet files used as input to the pipeline: `samplesheet.valid.csv`.
  - Parameters used by the pipeline run: `params.json`.

</details>

[Nextflow](https://docs.seqera.io/platform-cloud/reports/overview) provides excellent functionality for generating various reports relevant to the running and execution of the pipeline. This will allow you to troubleshoot errors with the running of the pipeline, and also provide you with other information such as launch commands, run times and resource usage.
