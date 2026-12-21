# nf-core/bacass: Usage

## :warning: Please read this documentation on the nf-core website: [https://nf-co.re/bacass/usage](https://nf-co.re/bacass/usage)

> _Documentation of pipeline parameters is generated automatically from the pipeline schema and can no longer be found in markdown files._

## Introduction

For optional maps of existing Pharokka annotation, see
[Pharokka Plot parameters and usage](pharokka_plot.md).

You will need to create a samplesheet with information about the samples you would like to analyse before running the pipeline. Use this parameter to specify its location. It has to be a comma-separated or tab-separated file with 6 columns, and a header row as shown in the examples below.

```bash
--input '[path to samplesheet file]'
```

### Samplesheet

The samplesheet must have 6 columns defined in the table below.

A final samplesheet file consisting of short read, long reads, or short and long reads. This is for 3 samples.

```console
ID    R1    R2    LongFastQ    Fast5    GenomeSize
shortreads    ./data/S1_R1.fastq.gz    ./data/S1_R2.fastq.gz    NA    NA    NA
longreads    NA    NA    ./data/S1_long_fastq.gz    ./data/FAST5    2.8m
shortNlong    ./data/S1_R1.fastq.gz    ./data/S1_R2.fastq.gz    ./data/S1_long_fastq.gz    ./data/FAST5    2.8m
```

> **NB:** `./data/FAST5` points at a folder containing all (i.e. one or mutiple) fast5 files that correspond to the long reads. `NA` indicates that the file is missing.

| Column       | Description                                                                                                                                                                                                                                     |
| ------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `sample`     | Custom sample name. May not contain spaces.                                                                                                                                                                                                     |
| `R1`         | Full path to FastQ file for Illumina short reads 1. File has to be gzipped and have the extension ".fastq.gz" or ".fq.gz". `NA` indicates that the file is missing.                                                                             |
| `R2`         | Full path to FastQ file for Illumina short reads 2. File has to be gzipped and have the extension ".fastq.gz" or ".fq.gz". `NA` indicates that the file is missing.                                                                             |
| `LongFastQ`  | Full path to FastQ file for ONT long reads. File has to be gzipped and have the extension ".fastq.gz" or ".fq.gz". `NA` indicates that the file is missing.                                                                                     |
| `Fast5`      | Full path to a folder containing Fast5 file(s) for ONT long reads. `NA` indicates that there are no Fast5 files available.                                                                                                                      |
| `GenomeSize` | Expected genome size in base pairs or using `k`, `m`, or `g` suffixes. For example, `2.8m` means an expected genome size of 2.8 million base pairs. This is required by Canu and Autocycler; samples with `NA` are skipped by those assemblers. |

An [example samplesheet](../assets/samplesheet.tsv) has been provided with the pipeline.

## Optional assembly coverage QC

Set `skip_coverage: false` in the parameters YAML to evaluate each final assembly
using processed reads before Rasusa. See [coverage parameters, read sources,
examples and limitations](coverage.md). This experimental analysis is disabled
by default and is independent of CheckV, annotation and taxonomy.

## KmerFinder with INPHARED phage references

Select `kmerfinder_db_type: inphared` to search processed reads against a prepared
local INPHARED collection. The inherited default is `bacteria`.

The installed collection combines INPHARED2 **29Nov2026** metadata exported from
PhageBank with a new NCBI sequence snapshot started on **2026-12-19**. All 32,432
selected accessions were recovered with frozen versions and checksums; KmerFinder,
local reference extraction, QUAST and MASH were technically validated against the
complete collection. Its identity with the official INPHARED2 sequence release
is unverified. See [the provenance record](../assets/inphared2_release.json) and
[the preparation guide](inphared_database.md) for the actual paths, acquisition,
resumption, index construction and limitations. The earlier **14Apr2025** plan
remains in [its historical record](../assets/inphared_release.json).

For original [INPHARED](https://github.com/RyanCook94/inphared) downloads, obtain
a FASTA and matching metadata TSV from the **same named release**. Use the matching
`<release>_genomes_excluding_refseq.fa` and
`<release>_data_excluding_refseq.tsv` files if you want to omit the RefSeq
duplicates described by INPHARED. Plain and gzip files are accepted. A Mash
`.msh` sketch or Pharokka database alone is not a prepared KmerFinder database.

Build the database once outside Nextflow, using the same KmerFinder container
as the pipeline. Replace all example paths and the release label below. The
destination must not already exist. Bind the input, output and repository paths
if your Singularity configuration does not expose them:

```bash
singularity exec -B /path/to/data -B /path/to/bacass_phages \
    /path/to/kmerfinder-3.0.2--hdfd78af_0.img \
    /path/to/bacass_phages/bin/kmerfinder_inphared.py prepare \
    --fasta /path/to/data/RELEASE_genomes_excluding_refseq.fa \
    --metadata /path/to/data/RELEASE_data_excluding_refseq.tsv \
    --release RELEASE \
    --outdir /path/to/data/inphared-kmerfinder-RELEASE

python3 /path/to/bacass_phages/bin/kmerfinder_inphared.py validate \
    --database /path/to/data/inphared-kmerfinder-RELEASE --verify-hashes
```

The builder runs KMA 1.4.3 from the pinned KmerFinder 3.0.2 container, using
`kma index -k 16 -Sparse ATG`. It creates an index, a compatibility taxonomy
table, local references and a manifest recording source filenames, checksums,
record count and indexing parameters. It retains all supplied accessions; it
does not deduplicate identical sequences or infer missing accession versions.

Enable it in your parameters YAML:

```yaml
skip_kmerfinder: false
kmerfinder_db_type: inphared
kmerfinderdb: /path/to/data/inphared-kmerfinder-RELEASE
kmerfinder_min_template_coverage: 0.0
kmerfinder_min_query_coverage: 0.0
```

Run the local fork, for example `nextflow run /path/to/bacass_phages ...`, rather
than `nextflow run nf-core/bacass -r 2.7.0`. This integration does not download
INPHARED or references at runtime. CheckV and Pharokka retain their independent
database parameters.

Both coverage parameters are percentages from 0 to 100. The first ranked hit
meeting **both** thresholds is selected independently per sample. With the
default zero thresholds, this means the first reported hit; this is a ranking
policy, not a biologically validated acceptance cutoff. All assemblies of a
sample share its selected reference. Assemblies sharing an accession are grouped
for QUAST, without a species vote across samples. No match or no acceptable hit
retains the classification report and reference-free QUAST.

The database contains FASTA references without GFF. Automatic Liftoff references
from this mode are rejected: provide your own compatible `reference_fasta` and
`reference_gff` and set `liftoff_ref_from_kmerfinder: false` to use Liftoff.
When KmerFinder is enabled, QUAST uses the references selected by KmerFinder;
the supplied reference parameters are used by the independent Liftoff branch.

KmerFinder searches reads, once per sample. A phage-only collection and a ranked
hit do not establish sample purity, host identity or a confirmed species
assignment. Validation includes synthetic inputs and a technical self-comparison
against the complete NCBI snapshot; biological behaviour on new samples and
systematic performance evaluation remain to be tested.
See [outputs](output.md#reads-qc-and-sample-purity) and the
[implementation record](development/kmerfinder_inphared_integration.md).

## Coverage and Pharokka plotting together (`dev`)

The `dev` integration branch includes both optional features. Add the following
settings to your existing parameters YAML, retaining your current Pharokka and
CheckV database paths:

```yaml
skip_coverage: false
skip_annotation: false
annotation_tool: pharokka
pharokka_plot: true
```

Coverage results are under `assembly_qc/coverage/`, including a MultiQC section;
genome maps are under `annotation/plots/pharokka/<assembly-id>/`. Both consume
the final assembly independently. CheckV remains controlled by `skip_checkv`.
See the [integration record](development/dev_integration.md),
[coverage guide](coverage.md) and [plotting guide](pharokka_plot.md).

## CheckV viral assembly quality

CheckV is optional in this first fork increment and is skipped by default.
For a phage analysis with an existing database:

```bash
nextflow run . -profile singularity \
    --input samplesheet.tsv --outdir results \
    --skip_checkv false --checkv_db /path/to/checkv-db-v1.5 \
    --skip_busco --skip_kmerfinder --skip_kraken2
```

Choose the assembly and annotation options appropriate to your reads separately.
Pharokka can be selected independently. QUAST and the current annotation options remain
available independently of CheckV. Supplying a database alone does not enable
CheckV; `--skip_checkv false` is required. When CheckV is skipped, its database
options are ignored and no CheckV database download or assessment is launched.

`--checkv_db` must point to an unpacked database root, not its parent, an archive,
or a single index. Preflight checks require the four files checked by CheckV
1.0.3: `genome_db/checkv_reps.dmnd`, `genome_db/checkv_reps.tsv`,
`genome_db/checkv_error.tsv` and `hmm_db/checkv_hmms.tsv`, plus the directory
`hmm_db/checkv_hmms/`.
These are layout checks; they cannot establish index/content compatibility.
The official end-to-end module pins CheckV 1.0.3 and DIAMOND 2.1.8.

The database release is inferred from a root named `checkv-db-v<version>`. For a
renamed directory, supply `--checkv_db_version v1.5` (using its actual release).
If both a recognizable root name and an explicit release are supplied, they must
match. A user-supplied label is recorded as such; it does not authenticate the
database. Preserve the source archive, its checksum and any custom-build history.

Alternatively, explicitly request database preparation:

```bash
nextflow run . -profile singularity \
    --input samplesheet.tsv --outdir results \
    --skip_checkv false --checkv_db_download \
    --skip_busco --skip_kmerfinder --skip_kraken2
```

The official CheckV downloader resolves `CURRENT_RELEASE.txt`, downloads that
release and builds its DIAMOND index. This can require substantial storage and
network access. No download occurs as an implicit fallback. `--checkv_db` and
`--checkv_db_download` are mutually exclusive. For reproducible later runs, reuse
the published versioned directory with `--checkv_db` rather than resolving the
current release again. `--checkv_db_version` is a label/check, not a way to ask
the downloader for an older release.

One database is shared by all assemblies in the run. Software versions enter the
existing pipeline version report; database provenance is recorded separately in
`pipeline_info/checkv_database.json`. This includes the release label, acquisition
source and SHA-256 values for two metadata tables, not a full database checksum.
CheckV results are published separately and are not yet added to the custom
MultiQC tables. See [output interpretation](output.md#checkv-viral-quality-assessment).

## Pharokka phage annotation

Select Pharokka explicitly; Prokka remains the inherited default in this increment:

```bash
nextflow run . -profile singularity \
    --input samplesheet.tsv --outdir results \
    --annotation_tool pharokka --pharokka_db /path/to/pharokka_v1.8.0_databases \
    --skip_busco --skip_kmerfinder --skip_kraken2
```

CheckV is independent. Add `--skip_checkv false --checkv_db /path/to/checkv-db-v1.5`
when both viral QC and annotation are wanted. Both branches use the final assembly,
and neither uses CheckV-derived sequences to replace the annotation input.
`--skip_annotation` suppresses Pharokka and its database preparation, while QC
and assembly continue. When another annotation tool is selected, Pharokka's
database parameters are ignored.

The pinned tool is Pharokka 1.9.1, which requires the **1.8.0 database**, including
the `VERSION_1_8_0` marker and the 9 August 2025 INPHARED sketch/metadata. Point
`--pharokka_db` to the unpacked root, not an archive or its parent. The workflow
checks the expected PHROGs, CARD, VFDB, INPHARED and HMM paths before annotation;
this checks layout, not the contents or index compatibility.

An explicit alternative is `--pharokka_db_download` instead of `--pharokka_db`.
It invokes the official installer for database 1.8.0, whose source fixes the
Zenodo archive and expected MD5. It requires substantial storage and download
time, and is never enabled implicitly. The two database choices are mutually
exclusive. Reuse the published directory under `databases/pharokka/` in later
runs. Preserve archive checksums and the history of any database modifications.

`--pharokka_args ' --skip_mash'` passes additional CLI options. Keep pipeline-owned
input, output, prefix, database and thread arguments unchanged. The defaults do
not request `--dnaapler` or `--terminase`, so genomes are not reoriented by the
workflow. Explicit reorientation options produce derived annotation sequences;
the original assembly remains separate. Original assemblies can be fragmented
isolates: Pharokka's standard mode accepts multiple contigs. `--meta` changes
gene-prediction/search behavior and is not enabled automatically.

The complete output directory is exposed by a small, registered nf-core patch
because the reviewed official module declares only selected tables. No search
or gene-prediction command was changed by the patch. A separate stub-only patch
updates database placeholders to release 1.8.0. See
[implementation and validation](development/pharokka_integration.md).

Database provenance is in `pipeline_info/pharokka_database.json`: release marker,
source, expected upstream archive MD5 and SHA-256 values for two metadata tables.
These are not full checksums of the unpacked database and do not authenticate its
contents. Software versions enter the existing version report. Pharokka tables
are not yet integrated into the custom MultiQC summaries.

Pharokka inherits the `process_high` resource label (12 CPUs and 72 GB before
profile overrides). Use an external resource configuration appropriate to your
machine and dataset; no hardware-specific paths or limits are versioned here.

## Running the pipeline

The typical command for running the pipeline is as follows:

```bash
nextflow run nf-core/bacass --input samplesheet.tsv --outdir results -profile docker
```

This will launch the pipeline with the `docker` configuration profile. By default, `--assembly_type auto` detects whether each sample contains short reads, long reads, or both, and routes it only to compatible assemblers. See below for more information about profiles.

Note that the pipeline will create the following files in your working directory:

```bash
work                # Directory containing the nextflow working files
<OUTDIR>            # Finished results in specified location (defined with --outdir)
.nextflow_log       # Log file from Nextflow
# Other nextflow hidden files, eg. history of pipeline runs and old logs.
```

If you wish to repeatedly use the same parameters for multiple runs, rather than specifying each flag in the command, you can specify these in a params file.

Pipeline settings can be provided in a `yaml` or `json` file via `-params-file <file>`.

> [!WARNING]
> Do not use `-c <file>` to specify parameters as this will result in errors. Custom config files specified with `-c` must only be used for [tuning process resource specifications](https://nf-co.re/docs/running/run-pipelines#configuring-pipelines), other infrastructural tweaks (such as output directories), or module arguments (args).

The above pipeline run specified with a params file in yaml format:

```bash
nextflow run nf-core/bacass -profile docker -params-file params.yaml
```

with:

```yaml title="params.yaml"
input: './samplesheet.tsv'
outdir: './results/'
<...>
```

You can also generate such `YAML`/`JSON` files via [nf-core/launch](https://nf-co.re/launch).

### Choosing the right assembler

Assemblers have often specific biases originating from their specific implementation. Assembler performance is often sample and context dependent. Therefore, it can be of advantage to compare the outcome of several tools.

This pipeline integrates multiple assembler tools that are all activated by default, allowing a comparison and choice based on the results. With the default `--assembly_type auto`, each sample is routed only to assemblers compatible with its detected read type. The assemblers applied to the data can be restricted with the [--assembler](https://nf-co.re/bacass/parameters/#assembler) parameter to reduce runtime.

> [!TIP]
> Autocycler uses several long-read assemblers and combines their results, reducing assembler-specific biases. The assemblers used for Autocycler can be restricted with the [--autocycler_assemblers](https://nf-co.re/bacass/parameters#autocycler_assemblers) parameter.

> [!TIP]
> [MEGAHIT](https://github.com/voutcn/megahit) is available as a fast and memory-efficient option for short-read assembly. Use `--assembly_type short --assembler megahit`.

> [!NOTE]
> Dragonflye is a comprehensive pipeline designed for genome assembly of Oxford Nanopore Reads. It facilitates the utilization of Flye (default), Miniasm, and Raven assemblers, along with Racon (default) and Medaka polishers. For more information, visit the [Dragonflye GitHub](https://github.com/rpetit3/dragonflye) repository.

### Updating the pipeline

When you run the above command, Nextflow automatically pulls the pipeline code from GitHub and stores it as a cached version. When running the pipeline after this, it will always use the cached version if available - even if the pipeline has been updated since. To make sure that you're running the latest version of the pipeline, make sure that you regularly update the cached version of the pipeline:

```bash
nextflow pull nf-core/bacass
```

### Reproducibility

It is a good idea to specify the pipeline version when running the pipeline on your data. This ensures that a specific version of the pipeline code and software are used when you run your pipeline. If you keep using the same tag, you'll be running the same version of the pipeline, even if there have been changes to the code since.

First, go to the [nf-core/bacass releases page](https://github.com/nf-core/bacass/releases) and find the latest pipeline version - numeric only (eg. `1.3.1`). Then specify this when running the pipeline with `-r` (one hyphen) - eg. `-r 1.3.1`. Of course, you can switch to another version by changing the number after the `-r` flag.

This version number will be logged in reports when you run the pipeline, so that you'll know what you used when you look back in the future. For example, at the bottom of the MultiQC reports.

To further assist in reproducibility, you can use share and reuse [parameter files](#running-the-pipeline) to repeat pipeline runs with the same settings without having to write out a command with every single parameter.

> [!TIP]
> If you wish to share such profile (such as upload as supplementary material for academic publications), make sure to NOT include cluster specific paths to files, nor institutional specific profiles.

## Core Nextflow arguments

> [!NOTE]
> These options are part of Nextflow and use a _single_ hyphen (pipeline parameters use a double-hyphen)

### `-profile`

Use this parameter to choose a configuration profile. Profiles can give configuration presets for different compute environments.

Several generic profiles are bundled with the pipeline which instruct the pipeline to use software packaged using different methods (Docker, Singularity, Podman, Shifter, Charliecloud, Apptainer, Conda) - see below.

> [!IMPORTANT]
> We highly recommend the use of Docker or Singularity containers for full pipeline reproducibility, however when this is not possible, Conda is also supported.

The pipeline also dynamically loads configurations from [https://github.com/nf-core/configs](https://github.com/nf-core/configs) when it runs, making multiple config profiles for various institutional clusters available at run time. For more information and to check if your system is supported, please see the [nf-core/configs documentation](https://github.com/nf-core/configs#documentation).

Note that multiple profiles can be loaded, for example: `-profile test,docker` - the order of arguments is important!
They are loaded in sequence, so later profiles can overwrite earlier profiles.

If `-profile` is not specified, the pipeline will run locally and expect all software to be installed and available on the `PATH`. This is _not_ recommended, since it can lead to different results on different machines dependent on the computer environment.

- `test`
  - A profile with a complete configuration for automated testing
  - Includes links to test data so needs no other parameters
- `docker`
  - A generic configuration profile to be used with [Docker](https://docker.com/)
- `singularity`
  - A generic configuration profile to be used with [Singularity](https://sylabs.io/docs/)
- `podman`
  - A generic configuration profile to be used with [Podman](https://podman.io/)
- `shifter`
  - A generic configuration profile to be used with [Shifter](https://nersc.gitlab.io/development/shifter/how-to-use/)
- `charliecloud`
  - A generic configuration profile to be used with [Charliecloud](https://charliecloud.io/)
- `apptainer`
  - A generic configuration profile to be used with [Apptainer](https://apptainer.org/)
- `wave`
  - A generic configuration profile to enable [Wave](https://seqera.io/wave/) containers. Use together with one of the above (requires Nextflow `24.03.0-edge` or later).
- `conda`
  - A generic configuration profile to be used with [Conda](https://conda.io/docs/). Please only use Conda as a last resort i.e. when it's not possible to run the pipeline with Docker, Singularity, Podman, Shifter, Charliecloud, or Apptainer.

### `-resume`

Specify this when restarting a pipeline. Nextflow will use cached results from any pipeline steps where the inputs are the same, continuing from where it got to previously. For input to be considered the same, not only the names must be identical but the files' contents as well. For more info about this parameter, see [this blog post](https://www.nextflow.io/blog/2019/demystifying-nextflow-resume.html).

You can also supply a run name to resume a specific run: `-resume [run-name]`. Use the `nextflow log` command to show previous run names.

### `-c`

Specify the path to a specific config file (this is a core Nextflow command). See the [nf-core website documentation](https://nf-co.re/usage/configuration) for more information.

## Custom configuration

### Resource requests

Whilst the default requirements set within the pipeline will hopefully work for most people and with most input data, you may find that you want to customise the compute resources that the pipeline requests. Each step in the pipeline has a default set of requirements for number of CPUs, memory and time. For most of the pipeline steps, if the job exits with any of the error codes specified [here](https://github.com/nf-core/rnaseq/blob/4c27ef5610c87db00c3c5a3eed10b1d161abf575/conf/base.config#L18) it will automatically be resubmitted with higher resources request (2 x original, then 3 x original). If it still fails after the third attempt then the pipeline execution is stopped.

To change the resource requests, please see the [max resources](https://nf-co.re/docs/running/configuration/nextflow-for-your-system#set-max-resources) and [customise process resources](https://nf-co.re/docs/running/configuration/nextflow-for-your-system#customize-process-resources) section of the nf-core website.

### Custom Containers

In some cases, you may wish to change the container or conda environment used by a pipeline steps for a particular tool. By default, nf-core pipelines use containers and software from the [biocontainers](https://biocontainers.pro/) or [bioconda](https://bioconda.github.io/) projects. However, in some cases the pipeline specified version maybe out of date.

To use a different container from the default container or conda environment specified in a pipeline, please see the [updating tool versions](https://nf-co.re/docs/running/configuration/nextflow-for-your-system#update-tool-versions) section of the nf-core website.

### Custom Tool Arguments

A pipeline might not always support every possible argument or option of a particular tool used in pipeline. Fortunately, nf-core pipelines provide some freedom to users to insert additional parameters that the pipeline does not include by default.

To learn how to provide additional arguments to a particular tool of the pipeline, please see the [customising tool arguments](https://nf-co.re/docs/running/configuration/nextflow-for-your-system#modifying-tool-arguments) section of the nf-core website.

### nf-core/configs

In most cases, you will only need to create a custom config as a one-off but if you and others within your organisation are likely to be running nf-core pipelines regularly and need to use the same settings regularly it may be a good idea to request that your custom config file is uploaded to the `nf-core/configs` git repository. Before you do this please can you test that the config file works with your pipeline of choice using the `-c` parameter. You can then create a pull request to the `nf-core/configs` repository with the addition of your config file, associated documentation file (see examples in [`nf-core/configs/docs`](https://github.com/nf-core/configs/tree/master/docs)), and amending [`nfcore_custom.config`](https://github.com/nf-core/configs/blob/master/nfcore_custom.config) to include your custom profile.

See the main [Nextflow documentation](https://www.nextflow.io/docs/latest/config.html) for more information about creating your own configuration files.

If you have any questions or issues please send us a message on [Slack](https://nf-co.re/join/slack) on the [`#configs` channel](https://nfcore.slack.com/channels/configs).

## Running in the background

Nextflow handles job submissions and supervises the running jobs. The Nextflow process must run until the pipeline is finished.

The Nextflow `-bg` flag launches Nextflow in the background, detached from your terminal so that the workflow does not stop if you log out of your session. The logs are saved to a file.

Alternatively, you can use `screen` / `tmux` or similar tool to create a detached session which you can log back into at a later time.
Some HPC setups also allow you to run nextflow within a cluster job submitted your job scheduler (from where it submits more jobs).

## Nextflow memory requirements

In some cases, the Nextflow Java virtual machines can start to request a large amount of memory.
We recommend adding the following line to your environment to limit this (typically in `~/.bashrc` or `~./bash_profile`):

```bash
NXF_OPTS='-Xms1g -Xmx4g'
```
