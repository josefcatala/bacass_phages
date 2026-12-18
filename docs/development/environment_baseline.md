# Development environment and baseline checks

Date: 2026-12-18. Pipeline baseline: bacass 2.7.0 at
`ce30c3a857adad365856e5565455c4cdae60ef3f`.

Development tools were installed in a dedicated directory alongside the checkout,
`.bacass-phages-dev/`. No system Python packages, shell startup files, pipeline
defaults or analysis modules were changed.

## Installed environment

| Component | Selected version |
| --- | --- |
| Nextflow | User-provided executable, 26.10.8 build 15536 |
| Python | 3.12.3, isolated with `python3 -m venv` |
| nf-core/tools | 4.1.0, matching `.nf-core.yml` |
| nf-test | 0.9.4, matching inherited CI |
| nft-utils | 0.0.3, loaded by the existing `nf-test.config` |
| Singularity | Existing Singularity CE 4.2.2-jammy |

Use the local activation script from the repository directory:

```bash
source ../.bacass-phages-dev/activate.sh
nextflow -version
nf-core --version
nf-test version
```

The activation script prepends the selected Nextflow directory, virtual environment
and nf-test release directory to the current shell's PATH. It does not change the
default Nextflow in other shells. Its machine-specific paths stay outside the
versioned pipeline.

The installation includes:

- `venv/`: nf-core/tools and Python dependencies; `python -m pip check` passes.
- `nf-test-0.9.4/`: official release launcher and JAR, kept together so the
  launcher resolves the local JAR without replacing a home-directory install.
- `requirements.lock.txt`: installed Python package versions from `pip freeze`.
- `installation-sha256.json`: SHA-256 values for the release archive, JAR and lock
  file. These record the downloaded artifacts; they are not publisher signatures.
- `logs/`: command logs, TAP results and lint reports. These are local artifacts,
  outside the pipeline repository.

The [nf-test installation documentation](https://www.nf-test.com/installation/)
supports manual release installation. The installed archive came from the
[official v0.9.4 release](https://github.com/askimed/nf-test/releases/tag/v0.9.4).
nf-core/tools was installed using `python -m pip install 'nf-core==4.1.0'` in the
virtual environment. New installations should use the recorded dependency lock
and recheck compatibility with the chosen Python/platform.

## Checks performed

Activate the environment before reproducing these commands from the checkout.

| Command | Observed result |
| --- | --- |
| `python -m pip check` | PASS: no broken requirements |
| `nf-test version` | PASS: 0.9.4, runtime Nextflow 26.10.8 |
| `nf-test test --dry-run --ci` | Discovery succeeds: 18 cases from 15 pipeline test files; no test bodies executed |
| `nf-test test tests/assembly_type_assembler_compat.nf.test@3ff207a0 --ci --profile +singularity` | PASS: short reads with Canu rejected by the expected validation |
| `nf-test test tests/assembly_type_assembler_compat.nf.test@1b905aab --ci --profile +singularity` | PASS: hybrid reads with Flye rejected by the expected validation |
| `python -m unittest discover -s tests -p 'test_*.py'` | PASS: one existing report-converter test in the new Python environment |
| `nf-core pipelines lint --dir . --markdown <log-dir>/lint-baseline.md --json <log-dir>/lint-baseline.json --plain-text` | PASS, exit 0: overall console summary reports 490 passed, 6 ignored, 50 warnings and 0 failed |

Lint was run without `--fix`, `--release`, `--fail-warned` or changes to ignore
settings. Its JSON/Markdown report summarizes the pipeline checks separately:
293 passed, 6 ignored, 8 warnings and 0 failed. The console summary additionally
includes module and subworkflow checks, producing the totals above. Preserve both
reports when comparing later runs.

Pipeline warnings concern the missing optional `conf/igenomes_ignored.config`,
the release version lacking a `dev` suffix during a non-release lint run,
inherited TODO comments, and a null fallback for the Bakta version channel in the Bakta subworkflow.
Component warnings include newer upstream versions and unused includes. The
six ignored checks come from the inherited `.nf-core.yml`; none were newly
disabled. No warning was fixed through an unrelated component update.

Reports are stored in the dedicated environment under `logs/lint-baseline.log`,
`logs/lint-baseline.md` and `logs/lint-baseline.json`. Test results are in
`logs/compatibility-baseline.{log,tap}`,
`logs/compatibility-hybrid-baseline.{log,tap}`, `logs/nft-discovery.log` and
`logs/python-baseline.log`.

The first attempt supplied both hashes from the same test file in one command;
nf-test executed only the first selected case. The second case was therefore
executed separately, and the actual total is two executed nf-test cases. Logs
and TAP files distinguish these runs. No snapshots were changed or regenerated.

The dry run prints `PASSED`/`SUCCESS` for discovered cases, but does not execute
them. It establishes test discovery and plugin loading only. The two executed
cases establish parameter rejection, not successful assembly or container
execution. Full tests and real phage/database validation remain outstanding.

No analysis tasks, large database downloads or benchmarks were requested during
these initial checks. The pipeline and module sources remain unchanged.
