# Phase 0: phage fork technical audit

Audit date: 2026-12-18. Scope: repository inspection, upstream interface review,
available baseline checks and implementation planning. No analysis workflow,
parameter default, module or CI configuration was changed during this audit.

Follow-up: the development tools have now been provisioned and initial checks
completed; see [environment and baseline results](environment_baseline.md).
The original environment limitations below describe the initial inspection.
Current results: lint exits successfully (490 passed, 50 warnings, 6 ignored,
0 failed overall), two inherited parameter-validation tests pass, and the Python
report test passes. Full execution and biological validation remain pending.

## Findings and readiness

The checkout is an exact match for the official bacass 2.7.0 release. Its existing
DSL2 architecture can accommodate independent CheckV and Pharokka branches from
the final assembly channel without changing the assemblers. Implementation is
feasible. With the user-selected Nextflow 26.10.8, the pipeline help starts
successfully. Lint and two selected nf-test validation cases also pass in the
new dedicated development environment; the default system PATH remains unchanged.

The immediate prerequisites are:

1. Use the user-selected Nextflow 26.10.8 executable and activate the dedicated
   nf-core/tools 4.1.0 / nf-test 0.9.4 environment for subsequent project commands.
   Provisioning and initial baseline checks are complete; existing system
   installations are preserved.
2. Select and pin compatible module revisions. The reviewed revisions are
   candidates, not experimentally validated installation choices.
3. Resolve missing Pharokka output declarations before promising GenBank, GFF,
   nucleotide/protein CDS exports or a downstream Phold interface.
4. Define phage defaults separately from the legacy regression configuration.
5. Address inherited reporting behavior that labels an assembly as "best" by N50.

## Repository baseline

| Item | Observed value |
| --- | --- |
| Branch | `master`, tracking `origin/master` |
| Commit | `ce30c3a857adad365856e5565455c4cdae60ef3f` |
| Commit subject | Merge pull request #331 from nf-core/dev; release 2.7.0 |
| Official tag | `2.7.0`, confirmed with `git ls-remote --tags upstream` |
| Local tags | None at audit start; no tags fetched |
| Origin | `https://github.com/josefcatala/bacass_phages.git` |
| Upstream | `https://github.com/nf-core/bacass.git` |
| History | Non-shallow checkout |
| Other local branches | None; no local `dev` or `TEMPLATE` branch |
| Initial working tree | Clean |
| Repository instructions | No applicable `AGENTS.md` found in repository or searched ancestors |
| License | MIT, copyright The nf-core/bacass team; preserve notices |

Release verification compares the full local SHA with the remote tag target, not
just the version string. No fetch, branch creation, commit, push or remote change
was performed. The presence of remote `dev`/`TEMPLATE` branches has not been
established by the locally available branch list.

## Architecture and file inventory

| Path | Role and relevant anchors in the baseline |
| --- | --- |
| `main.nf` | Includes initialisation, `BACASS` and completion; defines `NFCORE_BACASS` and the entry workflow |
| `workflows/bacass.nf` | Main analysis workflow; includes at lines 11–67, final assembly normalization at 800–805, downstream analysis at 807–1105 |
| `subworkflows/local/utils_nfcore_bacass_pipeline/main.nf` | Input validation (`validateInputParameters`, line 196), samplesheet handling, assembly compatibility and methods text |
| `nextflow.config` | Defaults, resource/profile includes, manifest at 313; minimum Nextflow at 353; `nf-schema@2.5.1` at 361 |
| `conf/base.config` | Resource labels; medium defaults to 6 CPUs/36 GB/8 h and high to 12 CPUs/72 GB/16 h before overrides |
| `conf/modules.config` | Per-process arguments, naming and publication; QUAST at 294, BUSCO at 342, Prokka at 357, custom MultiQC at 385 |
| `conf/containers_*.config` | Existing platform/container configuration files; do not assume new tools have the same architecture support |
| `nextflow_schema.json` | Pipeline parameter schema; BUSCO at 226, annotation selector at 283, skipping options including `skip_multiqc` at 362 |
| `assets/schema_input.json` | Samplesheet schema, metadata mapping of `ID` to `sample` and `GenomeSize` to `gsize` |
| `modules.json` | Official component revisions and the existing Unicycler patch declaration |
| `modules/local/custom/multiqc/main.nf` | Actual report process; 20 input declarations, two MultiQC invocations, custom CSV/YAML generation |
| `bin/multiqc_to_custom_csv.py` | Per-sample/per-assembly report tables; best-by-N50 selection at 462–487 |
| `assets/multiqc_config.yml` | Tool ordering, search paths and report configuration |
| `assets/methods_description_template.yml` | Methods report content; review alongside methods text in pipeline utilities |
| `tests/`, `nf-test.config` | Pipeline tests, snapshots, Python report test and test discovery configuration |
| `.nf-core.yml` | Tools version 4.1.0 and current template metadata identifying the pipeline as nf-core/bacass |
| `.github/workflows/` | nf-test, lint, AWS tests, downloads, release and other inherited automation |
| `README.md`, `docs/usage.md`, `docs/output.md`, `CITATIONS.md`, `CHANGELOG.md` | User-facing documentation and provenance to update during implementation |

The companion [component inventory](phase0_components.tsv) lists all registered
official modules/subworkflows with their SHAs, local components, pipeline tests,
profiles and CI files. It is an inventory of this checkout, not a module upgrade
request. Official entries retain their individual revisions.

The existing Unicycler patch changes stub FASTA/GFA creation from `cat ""` to
`echo ""`; preserve its `modules.json` registration. The installed official
MultiQC module is not the process called by the analysis workflow.

### Inputs and execution profiles

The samplesheet supports `ID`, `R1`, `R2`, `LongFastQ`, `Fast5`, `GenomeSize`;
only `ID` is schema-required, and runtime handling requires usable reads. Keep
this interface for the first implementation. No phage-specific column is needed.

Profiles include Conda, Mamba, Docker, Singularity, Apptainer, Podman, Shifter,
Charliecloud, Wave, ARM64/emulation and GPU options, plus the test profiles listed
in the inventory. Profile existence does not establish new module compatibility.
In particular, local legacy modules often special-case only Singularity, while
the reviewed new modules recognize both Singularity and Apptainer.

Institutional configs are loaded from `nf-core/configs/master` by default
(`nextflow.config:254,259`). This is inherited mutable configuration; record or
pin the configuration revision for reproducible production runs. The offline
configuration check deliberately avoided those remote includes.

## Workflow connections and metadata

The useful integration boundary is `ch_assembly`, normalized at
`workflows/bacass.nf:800` to `tuple(meta, fasta)`. It contains final selected
assembly products after the established polishing branch. Its metadata includes
`sample`, `id`, `assembly_type`, `assembler`, `subsample` and, where applicable,
`polish`. Original samplesheet metadata, including `gsize`, is propagated through
cloned maps. Keep the whole map in new processes; do not rebuild it from filenames.

IDs are constructed at lines 121–124 and extended with assembler names at
414–620, Autocycler at 637–638 and polishing at 694/750. Subsample products are
filtered at 655–665. Validate collisions with several samples, assembly methods
and polishing strategies rather than assuming `sample` alone is unique.

| Tool | Invocation and inputs | Outputs and downstream use |
| --- | --- | --- |
| Kraken2 | `workflows/bacass.nf:813–838`; separate short/long read channels; database prepared by local `KRAKEN2_DB_PREPARATION` | Read reports enter MultiQC; long-read metadata is reduced to `id` and `single_end` |
| KmerFinder | `workflows/bacass.nf:848–876`; reads selected according to assembly type; `KMERFINDER_SUMMARY_DOWNLOAD(reads, ch_assembly)` | Summary YAML plus assembly/reference groups; drives reference-dependent QUAST and optionally Liftoff |
| QUAST | `workflows/bacass.nf:882–935`; all assemblies collected into one global comparison; additional grouping per sample and per reference | `.out.results` goes to MultiQC; global/per-sample/per-reference report directories are published |
| BUSCO | `workflows/bacass.nf:949–960`; `ch_assembly`, mode, lineage, optional database/config and cleanup flag | Text summaries enter MultiQC; versions enter `ch_versions`; default lineage is `bacteria_odb10` |
| Prokka | `workflows/bacass.nf:967–978`; gzipped assemblies decompressed with `GUNZIP`, uncompressed inputs merged, optional proteins | `.out.txt` enters MultiQC; official module also exposes GFF, GenBank, FASTA/CDS products and logs |
| MultiQC | `workflows/bacass.nf:1078–1099`; invokes local `CUSTOM_MULTIQC`, not official `MULTIQC` | HTML, data directory and optional assembly metric CSVs; completion receives its report list |

BUSCO 5.8.3, Prokka 1.14.6, QUAST 5.3.0 and Kraken2 2.1.6 are declared in
their installed module environments. Existing topic-based version reporting
(`workflows/bacass.nf:1046–1068`) supports newer modules that emit version tuples,
alongside the older `versions.yml` channel. Do not assume a new module has
`.out.versions`: reviewed modules expose `versions_checkv`/`versions_pharokka`.

QUAST per-sample reports are not included in `ch_quast_multiqc` (only overall
and, when applicable, reference reports are mixed there). The extra per-sample
reports remain published; report scope should be documented.

### Reference and contamination limitations

`modules/local/kmerfinder/kmerfinder/main.nf:32` invokes `kmerfinder.py` 3.0.2
against `${tax_group}.ATG`, with `${tax_group}.name` or `.tax` metadata. The
subworkflow hard-codes `bacteria` at line 33. No direct SpeciesFinder/KMA command
was found in this path. Package-internal dependencies, index generation and
phage metadata compatibility have not been established by reading this wrapper.

The subworkflow groups hits by species, picks a winner, extracts a `GCF_...`
style accession and calls `datasets download genome accession` through
`modules/local/ncbi_datasets_download/main.nf`. This assumes a genome assembly
accession and matching downloadable FASTA/GFF. Phage sequence accessions cannot
be substituted without checking this entire chain. Unknown species are filtered
from winner selection; the assembly channel itself is independent.

Kraken2 database preparation unconditionally untars the input and moves `*.k2d`
files into a directory. It does not currently implement direct reuse of an
unpacked database directory. Input validation requires both classifier database
parameters unless the corresponding tools are skipped
(`subworkflows/local/utils_nfcore_bacass_pipeline/main.nf:199–215`).

For the first phage path, explicitly skip KmerFinder until the reference strategy
is validated; retain the existing optional bacterial path for regression. Require
an explicitly selected Kraken2 database or explicit omission. No classification
or best reference hit should automatically discard or transform an assembly.

## Official candidate modules

Inspected source snapshot: nf-core/modules commit
`a63474f323b5a802483df853b20e57b63ec34562`. Source and environment files were
retrieved into a temporary audit directory; nothing was installed into the fork.

| Module | Inputs | Outputs and constraints |
| --- | --- | --- |
| `checkv/endtoend` | `tuple(meta, fasta)`, `path db` | Quality, completeness, contamination, complete-genome TSVs plus provirus/virus FASTAs; CheckV 1.0.3 and DIAMOND 2.1.8; medium resource label |
| `checkv/downloaddatabase` | No declared inputs; optional `task.ext.args` | `checkv_db` emits `${prefix}/*`; verify the resulting database root/cardinality before reuse; CheckV 1.0.3 |
| `pharokka/pharokka` | `tuple(meta, phage_fasta)`, `path pharokka_db` | CDS annotation/function/density TSVs, optional CARD/VFDB/Mash/reoriented FASTA; Pharokka 1.9.1, PHANOTATE 1.6.7; high resource label |
| `pharokka/installdatabases` | No declared inputs; optional `task.ext.args` | `pharokka_db` directory; Pharokka 1.9.1 |

Sources at that revision:

- [CheckV process](https://github.com/nf-core/modules/blob/a63474f323b5a802483df853b20e57b63ec34562/modules/nf-core/checkv/endtoend/main.nf)
  and [environment](https://github.com/nf-core/modules/blob/a63474f323b5a802483df853b20e57b63ec34562/modules/nf-core/checkv/endtoend/environment.yml).
- [CheckV database process](https://github.com/nf-core/modules/blob/a63474f323b5a802483df853b20e57b63ec34562/modules/nf-core/checkv/downloaddatabase/main.nf).
- [Pharokka process](https://github.com/nf-core/modules/blob/a63474f323b5a802483df853b20e57b63ec34562/modules/nf-core/pharokka/pharokka/main.nf)
  and [environment](https://github.com/nf-core/modules/blob/a63474f323b5a802483df853b20e57b63ec34562/modules/nf-core/pharokka/pharokka/environment.yml).
- [Pharokka database process](https://github.com/nf-core/modules/blob/a63474f323b5a802483df853b20e57b63ec34562/modules/nf-core/pharokka/installdatabases/main.nf).

Pharokka's stub creates a GenBank file and log, but neither is declared as an
output. GFF and nucleotide/protein CDS FASTAs are also not declared. No complete
output directory is exposed. `publishDir` alone cannot fix this. Prefer an
official revision exposing the required products or an upstream improvement;
if neither is available, a small documented nf-core patch is preferable to a
duplicated local module. This is a proposed exception, not an applied change.

The modules do not inject reorientation arguments themselves. Verify actual
Pharokka 1.9.1 CLI defaults and fragmented-genome behavior in a real test before
selecting arguments; no real annotation has been run. Never replace the original
assembly with CheckV-derived or reoriented output.

Database download wrappers do not by themselves establish a pinned database
release or checksum manifest. Prefer an existing, validated local database root
as a reusable value channel, with explicit opt-in downloads. Record tool and
database versions separately, with source and checksum where available. Database
file validation, licensing and release compatibility still need implementation
and real execution; no databases were downloaded in this audit.

## Inherited behavior to resolve or track

| Finding | Evidence | Impact and proposed disposition |
| --- | --- | --- |
| `skip_multiqc` has no effective guard in the called workflow/process | Unconditional call at `workflows/bacass.nf:1078`; no `when` in the local process | Add an effective guard and preserve a defined empty report channel; regression-test omission |
| Report labels a winner by N50 | `bin/multiqc_to_custom_csv.py:462–487,579` | Conflicts with phage design; expose comparisons and remove/disable winner labels in phage mode; no assembly is actually deleted by this summary |
| Pharokka exports insufficient outputs | Reviewed official output block | Blocks full annotation deliverables and future Phold input; resolve before integration acceptance |
| Development tools unavailable on PATH | Baseline checks below | Nextflow 26.10.8 help works; missing nf-core/tools and nf-test block managed module installation, lint and nf-test validation |
| Existing reference lookup assumes bacterial-style assembly accessions | KmerFinder subworkflow and NCBI wrapper | Defer phage database integration to Phase 2; prevent inappropriate defaults in Phase 1 |
| QUAST collection changes identity granularity | Grouping at `workflows/bacass.nf:882–904` | New tools should branch before these grouping operations and retain each assembly's full metadata |
| Legacy profiles and new containers differ | Singularity-only tests in some local container expressions | Validate Singularity first in this environment, then Docker/Apptainer/Conda where available; do not claim cross-platform support from config inspection |

These are static findings against the untouched baseline. Except for the toolchain
startup problem and Python test, their behavior has not been verified by real
pipeline runs. Do not attribute them to the phage implementation.

## Baseline checks and limitations

| Command/check | Result |
| --- | --- |
| `git status --short --branch`, `git remote -v`, `git log -1 --format=fuller` | Clean baseline, remotes and SHA recorded above |
| `git ls-remote --tags upstream '2.7.0' 'v2.7.0' '2.7.0^{}' 'v2.7.0^{}'` | Official `2.7.0` points to the exact local SHA |
| `git tag --list`, `git branch -a`, `git rev-parse --is-shallow-repository` | No tags; local master only; full checkout |
| `nextflow -version` | 24.10.3 build 5933, below pipeline minimum |
| User-selected Nextflow executable, `-version` | 26.10.8 build 15536; use this executable explicitly rather than the older PATH default |
| `java -version` | Temurin OpenJDK 17.0.10 |
| `singularity --version` | Singularity CE 4.2.2-jammy |
| `command -v` / Python `shutil.which` | Docker executable present; nf-core, nf-test, Conda, Apptainer, uv and pytest absent from PATH; Docker daemon availability not tested |
| `NXF_OFFLINE=true nextflow config -flat` | Configuration rendered; does not compile or validate the workflow |
| `NXF_OFFLINE=true nextflow run . --help` | Startup failed: `nf-schema@2.5.1 requires Nextflow version >=25.04.0 (current 24.10.3)`; also warns about `manifest.diagram`. Launcher returned zero despite the failure message; this is not a successful pipeline check |
| `NXF_OFFLINE=true <selected-nextflow-26.10.8> run . --help` | PASS: displays the bacass 2.7.0 parameter help without launching analysis tasks. Warns about unrecognized `validation.defaultIgnoreParams` and `validation.monochromeLogs`; these inherited settings need investigation before claiming validation compatibility |
| `nf-core --version`, `nf-test version` | Command not found; lint and nf-test not executed |
| `python3 -m unittest discover -s tests -p 'test_*.py'` | PASS: 1 existing test, preserving QUAST reference metrics without KmerFinder; expected warnings for absent optional fixture inputs |

The CI baseline uses nf-test 0.9.4, nft-utils 0.0.3, Nextflow 25.10.4 and
`latest-everything`, and container matrices covering Docker/Singularity/Conda
depending on the target branch. Lint installs nf-core 4.1.0 from `.nf-core.yml`.
The 15 pipeline test files cover short, long, hybrid, auto/multiple assemblers,
annotation alternatives and assembler compatibility. Only one test explicitly
requests `-stub-run`; do not launch the whole suite as if it were a cheap stub
suite. Official component tests are excluded by the current `nf-test.config`.

The newer executable resolves the observed startup blocker. A successful help
request establishes startup/help behavior only; it does not exercise input
validation or any bioinformatics process. The warnings above remain recorded.

No lint baseline, full regression, container execution, database compatibility
test, biological validation or performance estimate is established. Container
availability and module syntax compatibility remain untested. No new toolchain
or large data download was performed. Nextflow's local logs/cache are ignored by
Git; tracked analysis files remain untouched.

## Proposed implementation by file and increment

All parameter names below are proposals. Match declarations, schema defaults,
validation, documentation and tests in the same increment.

| Increment | Files | Planned change and acceptance gate |
| --- | --- | --- |
| Environment baseline | External/project development environment; no analysis code | Provide pinned development tools, run lint and targeted inherited tests, retain command/output records before implementation |
| CheckV | `modules.json`; official `modules/nf-core/checkv/{endtoend,downloaddatabase}/`; `workflows/bacass.nf` | Install pinned modules via nf-core/tools; branch independently from final assemblies; use separate gunzip alias if needed; retain full metadata and topic versions |
| CheckV configuration | `nextflow.config`, `nextflow_schema.json`, `conf/modules.config`, pipeline utilities | Propose `checkv_db`, `checkv_db_download`, `skip_checkv`; validate only when enabled; reuse one database value channel; publish beneath `assembly_qc/checkv/<assembly-id>/` |
| Pharokka | `modules.json`; official `modules/nf-core/pharokka/{pharokka,installdatabases}/`; `workflows/bacass.nf` | Resolve full output interface first; add `annotation_tool=pharokka`, independent from CheckV; gunzip alias; no default reorientation |
| Pharokka configuration | `nextflow.config`, `nextflow_schema.json`, `conf/modules.config`, pipeline utilities | Propose `pharokka_db`, `pharokka_db_download`, `pharokka_args`; honor `skip_annotation`; publish under `annotation/pharokka/<assembly-id>/`; validate/persist database provenance |
| Phage defaults and legacy regression | `nextflow.config`, schema, test configs; possibly a dedicated phage profile | Initially exercise new branches by explicit options; at the functional milestone make CheckV/Pharokka the phage defaults, skip bacterial BUSCO/KmerFinder, retain explicit legacy settings for regression; avoid conflicting selectors |
| Reports | Local MultiQC process, `workflows/bacass.nf`, `assets/multiqc_config.yml`, `bin/multiqc_to_custom_csv.py` or a focused converter | Verify native support in pinned MultiQC 1.19 first; otherwise supply documented custom content keyed by assembly and contig; expand positional inputs/call together; fix effective skip; suppress best-by-N50 phage labeling |
| Documentation | `README.md`, `docs/usage.md`, `docs/output.md`, `CITATIONS.md`, methods assets/utilities, `CHANGELOG.md` | Explain fork status, prerequisites, database provisioning/provenance, outputs, skips, biological limitations and original license/attribution |
| Tests | New targeted `tests/*.nf.test`, small `conf/test_*.config`, converter tests where needed | Separate stub connection checks from real public/synthetic phage execution; explicitly execute relevant official module tests; keep large DBs out of normal CI |

For new tools, normalize compressed inputs through separate aliases or a narrowly
scoped shared subworkflow. Do not reuse the existing Prokka/Bakta gunzip calls in
a way that makes CheckV depend on annotation. A database must be a reusable value
channel so multiple assemblies do not consume a single queue emission. Validate
missing/incompatible databases early and do not download on an implicit fallback.

The first CheckV increment should leave legacy defaults intact until its tests
pass; the phage default switch is a separate, reviewable step. Proposed download
options default to false. CheckV, Pharokka and QUAST remain independent; do not
feed CheckV's derived viral FASTAs into annotation automatically.

## Validation plan and acceptance criteria

After provisioning development tools, establish the unchanged baseline with
`nf-core pipelines lint` and targeted inherited nf-test commands such as
`nf-test test tests/assembly_type_assembler_compat.nf.test --profile +singularity`.
This command includes real assembly execution, so review its inputs/resources
before running. Record pre-existing lint failures rather than disabling checks.

For each implementation increment, verify:

- Short, long and hybrid paths; known and unknown genome size with the existing
  assembler compatibility/omission behavior unchanged.
- Multiple samples, assemblers and polishing metadata without channel mixing or
  publication collisions; preserve all candidate assembly identities.
- CheckV skipped, annotation skipped, both skipped and MultiQC skipped independently.
- Local databases reused once per workflow, explicit download routing tested with
  stubs, missing inputs rejected clearly and absent optional hits retained.
- Full Pharokka outputs declared and published; annotation does not rewrite the
  original assembly. Optional empty hit outputs do not fail a valid sample.
- Resume behavior against compatible tasks; software and database provenance.
- Contig-level CheckV values remain per contig; no unjustified aggregation of
  completeness or claims of biological circularity/purity from a single tool.
- Real small public/synthetic phage runs outside routine large-database CI,
  independently distinguished from successful stubs and lint checks.

Implementation branches should start from the verified release commit, preserving
history and the existing upstream remote. Do not run template sync or update
unrelated modules. Audit CI/release settings before any future public activation;
this fork is not an officially accepted nf-core pipeline. No remote action is
part of the next local implementation increment.

Phase 0 concludes with this static audit and explicit validation blockers. The
next milestone is environment preparation and the first isolated CheckV change,
following review of this report; Phase 1 has not been started.
