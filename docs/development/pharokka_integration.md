# Pharokka integration increment

Date: 2026-12-18. Branch: `feature/pharokka`. Base:
`cef2a8e2ab10bdcca6339d152def2755f2f1a842`, the published CheckV increment.
The branch was advanced directly to that commit before Pharokka work resumed.
The published `feature/checkv` branch was not changed.

## Behavior

Select `--annotation_tool pharokka` with either an existing `--pharokka_db` or an
explicit `--pharokka_db_download`. Prokka remains the inherited default; no
automatic phage default switch is part of this increment.

`FASTA_PHAROKKA` branches from final `ch_assembly`, independently of CheckV and
QUAST. It decompresses inputs through its own Gunzip alias, retains sample,
assembly strategy, assembler and polishing metadata, and reuses a single
database value channel across all assemblies. `skip_annotation` suppresses the
annotation and its database preparation without blocking QC.

The complete output directory is exposed with metadata as `results` and published
under `annotation/pharokka/<assembly-id>_pharokka/`. This retains GenBank, GFF,
CDS FASTAs, tables and logs, including products not individually declared by the
upstream module. Original assemblies are not overwritten or replaced with
CheckV outputs. No reorientation or metavirome mode is added by default.

## Version and database verification

- Official modules are fixed to nf-core/modules
  `a63474f323b5a802483df853b20e57b63ec34562`, installed through nf-core/tools.
- The actual pinned container reports **Pharokka 1.9.1**. Its native
  `databases.py` uses database **1.8.0** and the `VERSION_1_8_0` marker.
- Native checks require 30 database paths; the workflow checks these plus
  `all_phrogs.h3m`, used by the default HMM annotation path.
- INPHARED metadata/sketch names are `9Aug2025_data.tsv` and
  `9Aug2025_genomes.fa.msh`. Older placeholder names in the official stub did not
  match the pinned tool's runtime requirements.
- The installer selects a fixed Zenodo archive with expected MD5
  `a63c485241b900a11989bd1821bfbb09`. Actual full download was not performed.

The native layout checker was run in the real container against the synthetic
fixture and accepted its filenames. This verifies consistency of layout checks
only: the fixture intentionally contains no functional indices or annotations.

`pipeline_info/pharokka_database.json` records the release marker, source,
expected upstream archive MD5 and SHA-256 values of two metadata tables. It does
not verify the archive MD5 for an unpacked local directory or provide a full
database checksum. Preserve source archives and custom-build provenance.

Primary source inspected for CLI and database behavior:
[Pharokka 1.9.1 source](https://github.com/gbouras13/pharokka/tree/9715f39133758f0db36e084594a65fa71e10d3c5).
The current upstream module was also reviewed at
`58e64ad70d80e53f5857233db083cb92cbecd652`; it still lacked a complete-directory
output. Selecting that revision would not resolve the missing products.

## Registered module patches

Both patches were generated and registered with `nf-core modules patch`:

1. `pharokka-pharokka.diff` adds a complete-directory output and its metadata.
   Stub outputs include GFF and CDS FASTAs and no longer fabricate an unrequested
   reoriented genome. Tests verify GenBank/GFF presence separately from snapshots
   of stable named outputs, avoiding timestamped logs in directory checksums.
2. `pharokka-installdatabases.diff` changes only stub/test content to match the
   runtime's 1.8.0 marker, INPHARED date and profile-index filenames. Its actual
   download command is unchanged.

The search/gene-prediction command and fixed containers/environments are unchanged.
No duplicated local annotation module was introduced. The patches are candidates
for a future upstream improvement; no upstream issue or PR was opened.

## File inventory

| Paths                                                                           | Purpose                                                                    |
| ------------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| `modules/nf-core/pharokka/`, `modules.json`                                     | Pinned official modules, registered patches and associated tests           |
| `subworkflows/local/fasta_pharokka/`                                            | Composition, database checks/provenance and local tests                    |
| `workflows/bacass.nf`                                                           | Optional Pharokka branch on final assemblies                               |
| `nextflow.config`, `nextflow_schema.json`                                       | Annotation enum and `pharokka_db`, `pharokka_db_download`, `pharokka_args` |
| `subworkflows/local/utils_nfcore_bacass_pipeline/main.nf`                       | Validate enabled annotation database choices                               |
| `conf/modules.config`                                                           | Extra arguments and directory/database publication                         |
| `tests/pharokka_pipeline.nf.test`, its new snapshot, `tests/fixtures/pharokka/` | Pipeline tests and synthetic database fixture                              |
| `README.md`, `docs/usage.md`, `docs/output.md`, `CITATIONS.md`, `CHANGELOG.md`  | User instructions, interpretation, provenance and citation                 |
| `ro-crate-metadata.json`                                                        | README description synchronization when lint runs                          |

## Validation and reproducibility

Development environment: Nextflow 26.10.8, nf-core/tools 4.1.0, nf-test 0.9.4,
Singularity CE 4.2.2-jammy. The pipeline test configuration retains nft-utils
0.0.3. Official module tests require nft-utils 2.0.0, matching their upstream
configuration; an external module-test configuration loads it separately.

```bash
nf-test test tests/pharokka_pipeline.nf.test \
    subworkflows/local/fasta_pharokka/tests \
    tests/checkv_pipeline.nf.test subworkflows/local/fasta_checkv/tests \
    --ci --profile +singularity
```

PASS: 18 tests (8 new Pharokka cases and all 10 CheckV cases). They cover multiple
assemblies, plain/gzipped input, preserved metadata, complete output publication,
explicit stub installation, incompatible/missing/conflicting databases, CheckV
omitted, both tools enabled, and annotation omitted while CheckV continues.
Only the new Pharokka pipeline version snapshot was initialized; CheckV snapshots
remain unchanged. Stub results verify wiring, not annotation quality.

The two patched official module stub tests also pass, using their separate
configuration with nft-utils 2.0.0. Its essential configuration is:

```groovy
config {
    testsDir = "."
    workDir = System.getenv("NFT_WORKDIR") ?: ".nf-test"
    configFile = "tests/nextflow.config"
    profile = "test"
    plugins { load "nft-utils@2.0.0" }
}
```

Run only the stub cases, without invoking the full database download:

```bash
nf-test test modules/nf-core/pharokka/pharokka/tests/main.nf.test \
    modules/nf-core/pharokka/installdatabases/tests/main.nf.test \
    --tag 'sarscov2 - genome - fasta -- stub' \
    --tag 'No input required -- stub' \
    -c /path/to/pharokka-modules.nf-test.config --ci --profile +singularity
```

PASS: 20 executed tests in total. Module stub snapshots were adjusted only for
the deliberate filename/reorientation changes. Snapshots of the real upstream
execution cases are unchanged and were not re-recorded or executed. The complete
directory is checked separately for GenBank/GFF presence, then excluded from the
stable table snapshot to avoid nondeterministic log filenames. Initial failures
from an unsupported suite-level setup hook, the older helper plugin and snapshot
ordering were corrected before the final test runs.

Final direct `nf-core pipelines lint` passes: **555 passed, 6 ignored, 54 warnings,
0 failed**, with no fixes requested or new ignores. The six ignores are inherited.
The two warnings above the CheckV baseline are upstream-version notices for the
new modules. The first lint synchronized the README description into RO-Crate
metadata; the final run needed no automatic fixes. Existing module registry
entries and all CheckV modules/subworkflow/tests remain unchanged. No staged
changes or new commits were created. `git diff --check` passes.

Runtime logs are retained outside Git in the dedicated development environment's
`logs/pharokka-*` files, including `pharokka-integration.tap`,
`pharokka-official-stubs.tap` and `pharokka-lint-final.{log,md,json}`.
The module-test configuration is retained there as
`pharokka-modules.nf-test.config`.

## Limits and next steps

Pharokka genome maps are implemented on `feature/pharokka-plot`; see the
[plotting guide](../pharokka_plot.md) and its validation record. Optional downstream
Phold annotation remains planned in [the annotation and visualization roadmap](phold_genome_visualization_roadmap.md);
the proposed Phold parameters and integration are not implemented or validated.

The subsequent CheckV/Pharokka MultiQC integration is documented in
[multiqc_viral_pending.md](multiqc_viral_pending.md).

No real annotation, full database download or biological benchmark has been run.
Real phage inputs, gene calls, optional absent hits, production database integrity,
real `-resume` behavior and resource requirements remain to be validated. Only
Singularity was executed; Docker/Conda/Apptainer support remains untested.

The high resource label is inherited (12 CPUs, 72 GB before overrides); the
small stub tests use the repository's existing test resource limits. Pharokka
tables are not yet added to custom MultiQC summaries. Phold and automatic phage
defaults are separate later increments. No new commit or push is part of this
implementation request.

Suggested commit message when authorized:
`feat: add optional Pharokka annotation with complete outputs`.
