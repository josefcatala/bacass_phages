# bacass_phages

**A fork of [nf-core/bacass](https://github.com/nf-core/bacass), adapted for bacteriophage assembly, quality assessment and annotation.**

Current fork version: **2.7.1**.

This repository builds on the nf-core/bacass 2.7.0 workflow and its Nextflow DSL2 implementation. It retains support for Illumina short reads, Oxford Nanopore long reads and hybrid assemblies, and adds phage-oriented analysis and reporting. The original pipeline, its authors and the nf-core community provide the foundation for this work; see [Credits and citations](#credits-and-citations).

This is an independently developed fork. Use this checkout to run its additional functionality; the upstream documentation and test results describe the original pipeline.

## Workflow and phage adaptations

The assembly workflow inherited from [nf-core/bacass](https://github.com/nf-core/bacass) provides read QC and processing, compatible assemblers selected by read type, optional polishing and QUAST assessment. Available assemblers include Unicycler, MEGAHIT, Canu, Flye, Miniasm/Racon, Raven, Dragonflye and Autocycler. Multiple assemblers can be requested for comparison.

The main additions in this fork are:

| Feature              | Behavior                                                                                                                                                          | Documentation                                                                  |
| -------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| Viral assembly QC    | Optional CheckV assessment of each final assembly, independent of annotation and reference selection.                                                             | [CheckV usage](docs/usage.md#checkv-viral-assembly-quality)                    |
| Phage annotation     | Pharokka annotation with complete annotation directories and dedicated MultiQC summaries.                                                                         | [Pharokka usage](docs/usage.md#pharokka-phage-annotation)                      |
| Genome maps          | Optional PNG/SVG maps from existing Pharokka GenBank annotations, one pair per annotated contig.                                                                  | [Pharokka plotting](docs/pharokka_plot.md)                                     |
| Phage references     | KmerFinder searches against a prepared local INPHARED collection, with reference selection per sample and local references for QUAST.                             | [Reference selection](docs/usage.md#kmerfinder-with-inphared-phage-references) |
| Assembly coverage    | Optional mapping of processed reads to every final assembly, with separate Illumina/Nanopore results, exact statistics and contig profiles.                       | [Coverage guide](docs/coverage.md)                                             |
| Integrated reporting | MultiQC sections for CheckV and Pharokka, sample-specific Porechop results, and a single Coverage block with dependent assembly, technology and contig selectors. | [Reporting changes](docs/development/porechop_multiqc.md)                      |

The workflow retains each assembly candidate for evaluation. Quality assessment, annotation and coverage operate on final assemblies, after optional polishing.

## Defaults and optional analyses

Several defaults are inherited from nf-core/bacass. Selecting phage-specific options is explicit:

| Setting                  | Default                        | To use the phage-oriented functionality                                                 |
| ------------------------ | ------------------------------ | --------------------------------------------------------------------------------------- |
| Read type                | `assembly_type: auto`          | Detects short, long or hybrid inputs per sample; an explicit mode can also be selected. |
| Annotation               | `annotation_tool: prokka`      | Select `pharokka` and provide a compatible database.                                    |
| CheckV                   | `skip_checkv: true`            | Set to `false` and provide a database or explicitly request its preparation.            |
| KmerFinder database mode | `kmerfinder_db_type: bacteria` | Select `inphared` and provide a prepared local database.                                |
| Coverage                 | `skip_coverage: true`          | Set to `false` to evaluate final assemblies.                                            |
| Pharokka maps            | `pharokka_plot: false`         | Set to `true` when using Pharokka annotation.                                           |
| BUSCO                    | Enabled, with `bacteria_odb10` | The example below sets `skip_busco: true` for its phage analysis.                       |

CheckV, Pharokka and INPHARED use separate databases. Supplying a database path does not by itself enable an analysis that is skipped. See [the parameter schema](nextflow_schema.json) and the [usage guide](docs/usage.md) for all options and compatibility checks.

## Quick start

### Requirements

- Nextflow **25.10.4 or later**, with a compatible Java runtime. Targeted fork validation has used Nextflow 26.10.8.
- Singularity or Docker for the pinned process containers. The examples below use Singularity.
- Gzipped FASTQ reads and compatible local databases for the analyses you enable.

### Prepare a samplesheet

Create a tab-separated `samplesheet.tsv` with these six columns. This example contains Nanopore reads for two phages:

```tsv
ID	R1	R2	LongFastQ	Fast5	GenomeSize
phageA	NA	NA	/path/to/reads/phageA/merged.fastq.gz	NA	47k
phageB	NA	NA	/path/to/reads/phageB/merged.fastq.gz	NA	47k
```

Use distinct sample IDs without spaces. FASTQ basenames may be identical when files belong to different sample directories. `NA` indicates an unavailable input; `47k` is an example expected genome size and must be adjusted for your samples. Canu and Autocycler require a genome-size estimate.

For short reads, fill `R1` and, for paired reads, `R2`. For hybrid data, supply both short reads and `LongFastQ`. Automatic routing selects compatible assembly strategies for each sample. See [the samplesheet guide](docs/usage.md#samplesheet).

### Choose the analyses

Save the following as `params-phage.yaml`. Replace the input, output and database paths. These are explicit example settings for Nanopore data, rather than a change to the inherited defaults:

```yaml
input: samplesheet.tsv
outdir: results

assembly_type: long
assembler: flye

# This example has no FAST5 files or taxonomic screening databases.
skip_pycoqc: true
skip_kraken2: true
skip_kmerfinder: true
skip_busco: true

skip_checkv: false
checkv_db: /path/to/checkv-db-v1.5

skip_annotation: false
annotation_tool: pharokka
pharokka_db: /path/to/pharokka_db
pharokka_plot: true

skip_coverage: false
coverage_multiqc_max_profiles: 25
```

Polishing follows the pipeline configuration: Medaka is the default method. Review the settings for your read data, or set `skip_polish: true` to omit polishing. For multiple assembly candidates, `assembler` accepts a comma-separated list of compatible assemblers.

To enable phage reference selection, replace `skip_kmerfinder: true` with:

```yaml
skip_kmerfinder: false
kmerfinder_db_type: inphared
kmerfinderdb: /path/to/prepared/inphared-kmerfinder
```

Prepare this database separately using the [database preparation guide](docs/inphared_database.md). INPHARED references are selected per sample; an accepted reference is used for that sample's assembly comparisons. Reference-free QUAST remains available when no reference is accepted.

### Run this fork

From a checkout containing the desired fork changes:

```bash
cd /path/to/bacass_phages

nextflow run . \
  -profile singularity \
  -params-file params-phage.yaml
```

Use `-profile docker` for the Docker profile. Pipeline parameters belong in the YAML passed with `-params-file` or on the command line; executor and resource settings can be supplied separately with `-c resources.config`. To inspect parameters, run `nextflow run . --help`.

## Results and MultiQC

Outputs are written below `outdir`, with optional directories created when their analyses run:

| Location         | Contents                                                                          |
| ---------------- | --------------------------------------------------------------------------------- |
| `reads_qc/`      | Read QC reports and processing logs; processed FASTQs when requested.             |
| `assembly/`      | Assembler outputs and optional polishing outputs under `assembly/polishing/`.     |
| `assembly_qc/`   | QUAST and optional CheckV, BUSCO and coverage results.                            |
| `annotation/`    | Annotation outputs and optional Pharokka maps under `annotation/plots/pharokka/`. |
| `taxonomy/`      | Optional Kraken2 and KmerFinder results, including selected references.           |
| `multiqc/`       | `multiqc_report.html`, exported data, plots and assembly-metric tables.           |
| `pipeline_info/` | Software versions and workflow execution records.                                 |

The report groups coverage results under **ASSEMBLY QC: Coverage**: Cumulative depth, Mean contig depth, Mapped reads, Genomic profiles, Contig statistics and Assembly comparison. Profiles have three dependent selectors: **Assembly → Technology → Contig**.

**LONG-READ QC: NanoPlot / NanoStats** retains its summary table and adds native
**Read quality** and **Read length** distributions, normalized per sample using
NanoPlot's per-read data. See the [distribution guide](docs/nanoplot_distributions.md).

By default, the HTML includes up to **25 profiles** across the run to bound report size. Change `coverage_multiqc_max_profiles` in your parameters YAML, or pass `--coverage_multiqc_max_profiles 50`, for example. All statistics and external PNG/SVG profiles are retained; `0` omits embedded profiles only.

See the [output guide](docs/output.md), [coverage guide](docs/coverage.md) and [Pharokka plotting guide](docs/pharokka_plot.md) for file layouts and metric definitions.

## Validation and interpretation

Targeted tests cover read routing, viral QC and annotation integration, native coverage calculations, database preparation, reporting and profile selection. Implementation and validation records are available in [development documentation](docs/development/dev_integration.md), the [reporting record](docs/development/porechop_multiqc.md) and the [changelog](CHANGELOG.md). These are technical checks; performance and biological interpretation must be evaluated for the dataset being analysed.

The documented local reference collection combines **INPHARED2 29Nov2026 metadata with independently acquired NCBI sequences**. Technical validation of the complete prepared collection is recorded, while identity with the official INPHARED2 release FASTA remains unverified. Consult the [provenance record](assets/inphared2_release.json) and [database guide](docs/inphared_database.md) when reproducing or citing this collection.

Coverage, reference similarity and annotation provide complementary evidence. Coverage alone does not establish assembly completeness or circularity, and a match in a phage-only reference collection does not demonstrate sample purity. Pharokka's circular map layout also does not establish genome circularity. The linked guides describe these limitations and the evidence each analysis provides.

## Credits and citations

This fork derives from **[nf-core/bacass](https://github.com/nf-core/bacass)**. Credit for the original pipeline belongs to its authors and contributors:

- [Andreas Wilm](https://github.com/andreas-wilm), who initiated the project.
- [Alexander Peltzer](https://github.com/apeltzer), who wrote the original DSL1 implementation.
- [Daniel Straub](https://github.com/d4straub), who rewrote the workflow in DSL2.
- [Daniel Valle-Millares](https://github.com/Daniel-VM), credited as maintainer in the inherited project.
- The nf-core community and contributors to the original pipeline and its modules.

When using this fork, cite the original pipeline and the methods actually used:

- **nf-core/bacass:** [10.5281/zenodo.2669428](https://doi.org/10.5281/zenodo.2669428).
- **nf-core framework:** Ewels et al. (2020), _The nf-core framework for community-curated bioinformatics pipelines_. [10.1038/s41587-020-0439-x](https://doi.org/10.1038/s41587-020-0439-x).
- **Nextflow:** Di Tommaso et al. (2017), _Nextflow enables reproducible computational workflows_. [10.1038/nbt.3820](https://doi.org/10.1038/nbt.3820).
- **Analysis tools:** references for CheckV, Pharokka, assemblers, QC tools and other dependencies are collected in [CITATIONS.md](CITATIONS.md).

Also record this fork's repository, branch or commit and the database releases used, so its adaptations can be identified separately from upstream Bacass.

## License and contributions

The repository retains the original **MIT license** and the nf-core/bacass copyright notice; see [LICENSE](LICENSE).

For contributions, see [the contributing guidelines](docs/CONTRIBUTING.md). Report fork-specific issues in this repository with the commit, relevant parameters and execution logs.
