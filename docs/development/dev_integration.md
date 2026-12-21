# Integration of coverage and Pharokka plotting in dev

Date: 2026-12-21. The local `dev` branch was created from
`feature/pharokka-plot` at `41a8f0e` and merges `feature/genome-coverage` at
`9f82e93`. The feature branches and `master` are retained. No push is performed.

## Combined behavior

Both features retain their defaults: `skip_coverage: true` and
`pharokka_plot: false`. Enable both with the YAML settings in
[the usage guide](../usage.md#coverage-and-pharokka-plotting-together-dev).
Coverage maps processed reads before Rasusa to each final assembly. Pharokka
Plot consumes that assembly's existing Pharokka GenBank. CheckV and taxonomy
remain independently configurable. Coverage summaries and viral reports are
collected together by MultiQC, which keeps Software Versions penultimate.
The workflow software name is `bacass_phages`, retaining version and commit.

## Merge resolutions

- Retain both coverage and plotting changelog entries and citations. Preserve
  the corrected Pharokka DOI `10.1093/bioinformatics/btac776`.
- Synchronize RO-Crate description with the combined README.
- Apply the two remaining coverage-test name adaptations from the saved stash,
  so its version snapshot uses `bacass_phages`. The stash remains a backup;
  its earlier MultiQC and roadmap changes are now included in `dev` as well.
- Add a main-pipeline stub test enabling coverage, CheckV, Pharokka and plotting
  together, checking their outputs and software versions for one assembly.

Native-tool tests exercise coverage and rendering independently; the combined
main-pipeline test checks routing using stubs. A complete production run with
both features enabled remains to be validated. No database/model downloads or
production annotation/assembly reruns are part of this merge.

## Validation

All checks used the requested Nextflow 26.10.8 and the Singularity profile.

| Check                                                                 | Result                                                            |
| --------------------------------------------------------------------- | ----------------------------------------------------------------- |
| Coverage native/filter/main-pipeline tests                            | 7/7 passed                                                        |
| Pharokka Plot native/main-pipeline tests, including the combined test | 7/7 passed                                                        |
| Pharokka and real viral MultiQC regressions                           | 9/9 passed                                                        |
| Python unit tests                                                     | 34/34 passed                                                      |
| nf-core/tools 4.1.0 full lint                                         | Console: 672 passed, 6 ignored, 54 warnings, 2 inherited failures |

The two lint failures are the existing `tests/pipeline_version.nf.test` findings
about a workflow `outdir` and a `versions.yml` snapshot in a function test. No
new lint exclusions were introduced. Official modules match their feature-branch
sources; their upstream snapshots retain existing whitespace. The local merge
changes pass `git diff --cached --check` excluding those unmodified official
modules. RO-Crate JSON matches the combined README.

Reproduce the targeted tests with:

```bash
source ../.bacass-phages-dev/activate.sh
export NXF_SINGULARITY_CACHEDIR=/path/to/cache
nf-test test tests/coverage.nf.test tests/coverage_filters.nf.test tests/coverage_pipeline.nf.test --ci --profile +singularity
nf-test test tests/pharokka_plot.nf.test tests/pharokka_plot_pipeline.nf.test --ci --profile +singularity
nf-test test tests/pharokka_pipeline.nf.test tests/viral_multiqc.nf.test --ci --profile +singularity
python -m unittest discover -s tests -p 'test_*.py'
nf-core pipelines lint --dir . --plain-text
```

Logs are retained outside Git under `../.bacass-phages-dev/logs/dev-*`,
including the three nf-test runs, Python results, hooks and full lint reports.
