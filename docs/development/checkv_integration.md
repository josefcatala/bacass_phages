# CheckV integration increment

Date: 2026-12-18. Branch: `feature/checkv`. Base:
`ce30c3a857adad365856e5565455c4cdae60ef3f` (bacass 2.7.0).

## Result and scope

CheckV is connected to the final assembly channel through the local
`FASTA_CHECKV` subworkflow. It preserves full metadata, handles plain/gzipped
FASTA independently of annotation, shares one database across assemblies and
publishes each assembly's tables and derived FASTAs separately. QUAST, BUSCO,
assemblers, polishing and existing annotation defaults are retained.

This increment is opt-in: `skip_checkv=true` remains the default. Enable with
`--skip_checkv false` and either `--checkv_db` or `--checkv_db_download`.
Database download is never an implicit fallback. Local layout checks cover the
four files and HMM directory used by CheckV 1.0.3. Release identification is
required, inferred from a versioned root name or supplied explicitly.

The JSON database manifest records release identification, acquisition source
and hashes of two metadata tables. It does not authenticate a user label or
replace a complete database archive checksum. Software versions use the existing
topic-based version aggregation.

## Changed files

| Paths | Change |
| --- | --- |
| `modules/nf-core/checkv/endtoend/`, `modules/nf-core/checkv/downloaddatabase/`, `modules.json` | Official modules installed with nf-core/tools at `a63474f323b5a802483df853b20e57b63ec34562`; existing module revisions unchanged |
| `subworkflows/local/fasta_checkv/` | Composition of official modules, database validation/root normalization, provenance and focused local tests |
| `workflows/bacass.nf` | Optional branch from final `ch_assembly` |
| `nextflow.config`, `nextflow_schema.json` | Matching declarations/schema for `checkv_db`, `checkv_db_download`, `checkv_db_version`, `skip_checkv` |
| `subworkflows/local/utils_nfcore_bacass_pipeline/main.nf` | Reject missing/conflicting database choices when CheckV is enabled |
| `conf/modules.config`, four `conf/containers_*_amd64.config` files | Publication rules and generated pinned CheckV container entries |
| `tests/checkv_pipeline.nf.test`, its new snapshot, `tests/fixtures/checkv/` | Full-pipeline stub coverage, initial software-version snapshot and small synthetic fixtures |
| `README.md`, `docs/usage.md`, `docs/output.md`, `CITATIONS.md`, `CHANGELOG.md` | Activation, database preparation, outputs, interpretation and citation |
| `ro-crate-metadata.json` | README description synchronized by nf-core lint |
| `docs/development/environment_baseline.md` | Avoid a literal null-fallback example being misidentified by lint as analysis code |

No installed official module was patched. Local code handles composition and
project-specific validation; existing official modules and their patches remain
unchanged. No commit, push or remote repository modification was performed.

## Validation performed

Tools: Nextflow 26.10.8, nf-core/tools 4.1.0, nf-test 0.9.4 and Singularity CE
4.2.2-jammy. Both CheckV containers report DIAMOND 2.1.8.

### Automated integration tests

```bash
nf-test test tests/checkv_pipeline.nf.test \
    subworkflows/local/fasta_checkv/tests \
    --ci --profile +singularity
```

PASS: 10 cases. Coverage includes compressed/plain assemblies, multiple samples
and assemblers with polishing metadata, database reuse, publication paths,
explicit stub download/root normalization, invalid layouts, unidentified or
conflicting releases, missing/conflicting database parameters, CheckV enabled
with annotation omitted, and CheckV skipped while QUAST continues.

The new version snapshot was initialized for the new successful pipeline stub
case, then checked without snapshot updates in CI mode. Existing snapshots were
not changed. Synthetic databases and stubs establish routing, not biology.

```bash
nf-test test tests/assembly_type_assembler_compat.nf.test \
    --tag 'fails when assembly_type=short and assembler=canu' \
    --tag 'fails when assembly_type=hybrid and assembler=flye' \
    --ci --profile +singularity
```

PASS: both selected inherited validation cases. The entire inherited assembly
regression suite was not executed.

### Real small execution and resume

A real subworkflow run used the same public reduced database and bacterial
contig fixture referenced by the official module test, not a production phage
database. The database archive is 47,114,240 bytes, from nf-core/test-datasets
commit `567d58af9ead5a16dbcc3e6ecc3cab2459ac4cf9`, SHA-256
`7b281d62baedd8e6a776a8a7d1b4e6eb775e5a84e178536f6f75799f627408c8`.
The compressed FASTA is 496,170 bytes, SHA-256
`1a0d2be35ce9ab79ad71e43dae001a54fa7f7c6c1d7102c648fe4dbe01c3cd6a`.

PASS: real decompression, CheckV execution, six published output files and JSON
provenance; the quality summary contains 272 contigs. A repeat with `-resume`
cached both the decompression and CheckV tasks. This is a technical smoke test,
not evidence of accuracy or expected phage completeness.

The smoke test used 2 CPUs and 4 GB for CheckV and 1 GB for decompression in an
external test configuration. The inherited medium label requests 36 GB, exceeding
this machine's approximately 31 GB; those general defaults were not changed.
The first real attempt also exposed the HMM directory/file distinction, which
was corrected and covered by the final synthetic fixture layout.

Fixtures, the smoke workflow/configuration, checksums and results are retained
outside the repository in the dedicated development environment's `checkv-smoke/`
directory. Exact runtime logs are under `logs/checkv-real*` and `logs/checkv-resume*`.

### Lint and generated files

PASS: full lint on an isolated indexed copy, without fixes or new ignores:
523 passed, 6 inherited ignored checks, 52 warnings, 0 failures. The two warnings
above the baseline are upstream-version notices for the newly pinned modules.

nf-core/tools 4.1.0's container-config lint compares generated files with the Git
index, rather than with their pre-generation contents. An ordinary lint on this
uncommitted source tree therefore flags the four new container entries and
restores their files to the index state. Its `--fix` mode refuses an uncommitted
tree (and returned zero despite not running checks). Neither run is counted as
the successful final lint.

The files were regenerated using the official
`nf_core.pipelines.containers_utils.ContainerConfigs` API. A temporary local
clone then received the working files and staged them only in that copy, allowing
full lint to check their actual generated content. The source index was never
changed and no commits were created. Reports are retained as
`logs/checkv-lint-reviewed.{log,md,json}`; the temporary path is recorded in
`lint-snapshot-path.txt` in the dedicated environment.

The initial test failures from unsupported strict-syntax constructs and Path
methods were corrected before the final test run. Inherited nf-schema config
warnings remain visible. `git diff --check` passes.

## Remaining work

- Production phage runs with a versioned full CheckV database, including real
  short, long and hybrid assembly regressions and biological interpretation.
- Real database-download execution; only the official downloader's stub route
  was exercised. Both of its root layouts are covered without a full download.
- Docker, Conda, Apptainer and other platform runs; only Singularity was executed.
- CheckV custom MultiQC tables, Pharokka and the phage default switch belong to
  later independent increments. Original assemblies are never replaced by
  CheckV-derived sequences.

Suggested commit message, when committing is authorized:
`feat: add optional CheckV assessment for final assemblies`.
