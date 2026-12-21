# Genome coverage: audit, architecture and validation

Date: 2026-12-21. Development branch: `feature/genome-coverage`, created from
clean `master` at `9485bd7`, synchronized with `origin/master`.
No `AGENTS.md` was found in the repository or its ancestor directories.
Existing changes were preserved. No push, merge or automatic commit is performed.

Coverage is also integrated with Pharokka Plot on `dev`; see the
[combined integration and validation record](dev_integration.md). The audit
below records the original feature branch.

## Audit and plan before implementation

The technical plan was presented before implementation:

1. Retain `ch_short_preprocessed` (fastp output or concatenated input when skipped)
   and `ch_longreads_filtered` (Porechop/Filtlong output) before Rasusa replaces
   the long-read channel. Preserve the existing assembly inputs.
2. Evaluate `ch_assembly` after optional polishing and final tuple normalization.
   Pair each candidate with the processed reads by `meta.sample`, retaining
   one independent mapping per technology for hybrids.
3. Reuse official Minimap2/SAMtools modules and install missing Mosdepth,
   faidx, stats and flagstat modules using nf-core/tools 4.1.0.
4. Compute exact zero-inclusive statistics from Mosdepth intervals and contig
   lengths, then generate external plots and bounded MultiQC custom content.
5. Test real synthetic mappings, missing coverage, channel multiplicity,
   technology separation, disabled defaults and main-pipeline routing.

Relevant metadata: `meta.sample`, `meta.id`, `meta.assembler`, `meta.assembly_type`
and optional `meta.polish`. Existing assembler subsamples have `meta.subsample`
and are removed before the final candidate channel. Rasusa is separate from
Autocycler's internal subsampling. Coverage uses neither subsampled channel.
Final candidates can be gzipped, so an alias of the existing GUNZIP is reused.

## Modules and compatibility

| Component                             | Origin and version                                                                                         | Decision                                                                                                                                                                            |
| ------------------------------------- | ---------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `minimap2/align`                      | Existing official module `2c2d1cf...`, Minimap2 2.24 / bundled SAMtools 1.18                               | Reuse under alias; already produces sorted BAM.                                                                                                                                     |
| `samtools/index`                      | Existing official module `f4596fe...`, SAMtools 1.19.2                                                     | Reuse BAI output.                                                                                                                                                                   |
| `samtools/sort`                       | Already installed                                                                                          | Evaluated; unnecessary second sorting pass.                                                                                                                                         |
| `samtools/faidx`, `stats`, `flagstat` | Installed via nf-core/tools at `9804fc814f848fd7100b2203e35ff6d5321d031f`, SAMtools/HTSlib 1.25            | Reuse unmodified. Version-topic interfaces coexist with legacy version files.                                                                                                       |
| `mosdepth`                            | Installed via nf-core/tools at `4bb3a64846ec51065b2b275b813ce27f8afae10c`, Mosdepth 0.3.14 / HTSlib 1.23.1 | Exact per-base intervals, native summaries and distributions.                                                                                                                       |
| `samtools/depth`, `samtools/coverage` | Official alternatives evaluated                                                                            | Not installed: duplicate depth computation; Mosdepth plus exact summary covers required metrics.                                                                                    |
| `bam_sort_stats_samtools`             | Official source inspected                                                                                  | Not installed: redundant sorting and latest index/sort interfaces differ from installed legacy modules. Use compatible existing index plus newly installed stats/flagstat directly. |
| `jvarkit/wgscoverageplotter`          | Official module inspected using nf-core/tools' repository cache                                            | SVG-only BAM-based rendering, extra dictionary input and independent depth calculation; does not directly consume the exact Mosdepth statistics/windows used here.                  |
| `deeptools/plotprofile`               | Official module inspected                                                                                  | Requires a computed matrix and produces aggregate profiles/PDF; not a direct per-contig Mosdepth renderer.                                                                          |
| Local report/aggregation modules      | Python 3.11.7, Matplotlib 3.8.2, NumPy 1.26.2                                                              | Minimal read-only summary/visualization; no alignment implementation duplicated.                                                                                                    |

`modules.json` records complete upstream SHAs. No official module code was edited
or duplicated. Plotting reuses the already installed immutable MultiQC 1.19
container (`multiqc:1.19--pyhdfd78af_0`), with Python/Matplotlib/NumPy versions
verified inside it and pinned in the local Conda environment. Local modules
register plotting versions through the existing `versions` topic.

The official remote catalogue was queried using `nf-core modules list remote
--json`; the inspected source was in the nf-core/tools managed clone, rather
than a manually copied module. See upstream documentation:

- [Mosdepth depth policy and output](https://github.com/brentp/mosdepth)
- [SAMtools flagstat primary-read definitions](https://www.htslib.org/doc/samtools-flagstat.html)
- [Native MultiQC Mosdepth integration](https://docs.seqera.io/multiqc/modules/mosdepth)
- [MultiQC custom content](https://docs.seqera.io/multiqc/custom_content)
- [Official sorting/statistics subworkflow](https://github.com/nf-core/modules/tree/master/subworkflows/nf-core/bam_sort_stats_samtools)

## Architecture and files

```text
processed pre-Rasusa reads ─┐
                           ├─ sample × candidate × technology
final candidate FASTA ─────┘        │
                         Minimap2 → sorted BAM → SAMtools index
                                        ├─ stats + flagstat
                                        └─ Mosdepth per-base intervals
final FASTA → faidx ───────────────────────────┐
                                              ├─ exact summary + PNG/SVG
                                              └─ aggregated MultiQC tables/profiles
```

Production additions: `subworkflows/local/assembly_coverage/`, local reporting
modules, `bin/genome_coverage.py`, official modules and their registry entries.
Integration: `workflows/bacass.nf`, `nextflow.config`, `nextflow_schema.json`,
`conf/modules.config`, `assets/multiqc_config.yml`. Documentation and tests are
listed by Git. Existing MultiQC's generic additional-report input is reused so
the signatures of other reporting tests/workflows remain compatible.

MultiQC 1.19 Custom Content only accepts one dictionary for linegraph data;
native multi-dataset linegraph input is not supported there. The custom profile
section therefore embeds a bounded HTML selector with inline SVG, escaped labels,
the exact mean and exact zero-depth spans. It has no external assets or runtime
dependencies and displays only one contig at a time. Native Mosdepth/SAMtools
plots retain their usual interactive behavior.

Coverage parameters and full numerical/coordinate policy are in
[the user guide](../coverage.md). BAM publication is opt-in. Summary records
capture read source, technology and fixed alignment policy. Identifiers are
stable digests, while published directories retain readable safe sample and
assembly names. MultiQC has a global profile cap; no external plots are dropped.

## Validation

Use the development environment documented in [environment_baseline.md](environment_baseline.md):

```bash
source ../.bacass-phages-dev/activate.sh
export NXF_SINGULARITY_CACHEDIR=/path/to/singularity-cache
nf-test test tests/coverage.nf.test --ci --profile +singularity
nf-test test tests/coverage_pipeline.nf.test --ci --profile +singularity
nf-test test tests/coverage_filters.nf.test --ci --profile +singularity
python3 -m unittest discover -s tests -p 'test_genome_coverage.py'
nf-core pipelines lint --dir . --plain-text
```

Synthetic fixture provenance and exact expected depths are in
`tests/fixtures/coverage/README.md`. Native tests cover Nanopore, Illumina with
mate overlap and unmapped reads, hybrid technology separation, multiple samples,
multiple assemblers, plain/gzipped multi-contig FASTA, completely uncovered
contigs, final shortened windows, optional BAM publication and the actual
two-pass MultiQC report. Main-pipeline stub tests cover disabled defaults and
processed pre-Rasusa routing independently of annotation/taxonomy/CheckV.
An explicit SAM fixture verifies secondary/supplementary/QC-failed/duplicate
exclusion and the effect of MAPQ 20 versus 0 while primary mapped-read counts
remain constant. Python tests additionally check even medians, population SD,
missing zero spans, shortened terminal windows, invalid intervals and SVG escaping.

### Results on 2026-12-21

| Check                                                                  | Result                                                                                                                                                              |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `nf-test test --tag coverage --ci --profile +singularity`              | **7/7 passed**: 5 real-tool tests and 2 main-pipeline stub tests; snapshots checked in CI mode.                                                                     |
| `nf-test test tests/viral_multiqc.nf.test --ci --profile +singularity` | **4/4 passed**: CheckV/Pharokka sections, independent tool omission, final Software Versions/Workflow Summary order.                                                |
| `python -m unittest discover -s tests -p 'test_*.py'`                  | **31/31 passed**, including 5 new coverage numerical/coordinate tests.                                                                                              |
| Repository hooks (`prek run --files ...`)                              | Passed, including Prettier, Nextflow lint, whitespace and output-directory guards.                                                                                  |
| `nf-core pipelines lint --dir . --plain-text`                          | Console: **657 passed, 6 ignored, 54 warnings, 2 inherited failures**. Pipeline-only JSON: 352 passed, 6 ignored, 8 warnings, 2 failures. No new coverage failures. |

The two remaining lint failures are in the unchanged function-test file
`tests/pipeline_version.nf.test`: no workflow `outdir` parameter and no
`versions.yml` snapshot. They were reproduced by running nf-core's
`nf_test_content` check against that file and the two test configurations
extracted from `master` (`9485bd7`). No lint exclusions were added.

nf-core/tools 4.1.0 regenerates container configs and compares them with the Git
index. The eight derived `conf/containers_*.config` files were regenerated using
its official `container_configs` function, temporarily staged for the full lint,
and unstaged afterwards. This avoids its unstaged-file comparison reporting
expected new SAMtools entries as stale. Its CLI `--fix` requires a clean checkout;
no premature commit was created to satisfy that condition. Before committing,
stage those derived configs before reproducing the full lint. The final lint
also synchronized the RO-Crate description with README.

Logs and machine-readable lint reports are under the development environment:

```text
../.bacass-phages-dev/logs/coverage-final.log
../.bacass-phages-dev/logs/coverage-regression.log
../.bacass-phages-dev/logs/coverage-python.log
../.bacass-phages-dev/logs/coverage-hooks.log
../.bacass-phages-dev/logs/coverage-lint-final.{log,md,json}
../.bacass-phages-dev/logs/coverage-lint-inherited.json
```

The produced PNG was visually inspected: depth steps, mean line and uncovered
tail agree with the synthetic intervals. The actual MultiQC HTML contains the
grouped custom section, inline SVG selector, native Mosdepth and SAMtools sections.
No inference of biological validity is made from synthetic/stub test success;
a real phage run remains the next scientific validation step. Docker, ARM and
Conda execution were not tested; native tests used Singularity and the requested
Nextflow 26.10.8.
