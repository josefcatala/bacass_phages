# Pharokka Plot integration

Date: 2026-12-21. Branch `feature/pharokka-plot`, created from clean `master`
at `9485bd7`. No AGENTS.md was found in the repository or ancestor directories.
The earlier MultiQC name change and annotation/visualization roadmap were
preserved in the stash named **pre-pharokka-plot: MultiQC display name and
annotation roadmap**, created from `feature/genome-coverage`. No previous work
was discarded, no branch was merged and no push was performed.

Both plotting and coverage are now combined on `dev`; see the
[integration record](dev_integration.md). The branch-specific stash notes below
describe the earlier steps; its two coverage-test changes are also included in
`dev`. The stash is retained only as a backup.

## Audit and plan

The plan presented before implementation was to reuse existing Pharokka GenBank
outputs, use the installed native multiplotter, preserve sample/assembler/polish
identity, and validate enabled/disabled execution with synthetic fixtures.

- Annotation is Pharokka 1.9.1; `FASTA_PHAROKKA.out.results` exposes the complete
  directory. Its configured prefix is `meta.id`, so the original input for
  plotting is `<results>/<meta.id>.gbk`.
- The nf-core catalogue consulted on 2026-12-21 contains only
  `pharokka/pharokka` and `pharokka/installdatabases`; no Pharokka plotting module
  was found. No official module was duplicated, edited or newly installed.
- The installed container contains `pharokka_multiplotter.py`; its source was
  inspected, including `plot.create_single_plot`. Unlike older documentation
  describing PNG alone, the pinned renderer natively saves both PNG and SVG.
- The native renderer writes filenames from GenBank IDs. A local wrapper
  creates display-only scratch copies with ordinal IDs and a mapping manifest,
  preserving original labels in titles and provenance.
- Inspection and native tests revealed empty-label `numpy.quantile` failures,
  including the `--label_hypotheticals` path. The native `--label_ids` interface
  avoids that failure for all-hypothetical records without altering functional
  assignments. Contigs without CDS are explicitly recorded and skipped.

## Implementation

`modules/local/pharokka_plot` reuses the exact annotation container and its
versioned Conda environment. `bin/pharokka_plot.py` validates GenBank/style input,
isolates per-contig native calls, publishes PNG/SVG maps and records provenance.
The module uses the existing process labels, external configuration and version
collation mechanism. It uses no database, GPU, external service or additional
model download.

`workflows/bacass.nf` calls plotting only inside the Pharokka branch and after
annotation. The original annotation channel remains unchanged. Schema/config
add four optional parameters. Publication is under
`annotation/plots/pharokka/<assembly-id>/`. The complete policy and limitations
are in [the user guide](../pharokka_plot.md).

## Validation

```bash
source ../.bacass-phages-dev/activate.sh
export NXF_SINGULARITY_CACHEDIR=/path/to/cache
nf-test test --tag pharokka_plot --ci --profile +singularity
nf-test test tests/pharokka_pipeline.nf.test --ci --profile +singularity
python -m unittest discover -s tests -p 'test_*.py'
nf-core pipelines lint --dir . --plain-text
```

Native fixtures include two samples/assemblers with identical contig IDs,
multiple contigs, linear/circular topology, all-hypothetical CDS, unsafe filename
characters, a no-CDS contig and duplicate IDs. Tests inspect PNG signatures,
SVG content, lengths, original IDs, topology, provenance and source preservation.
Main-pipeline stubs check annotation-to-plot wiring and skip_annotation behavior;
an additional pipeline test checks rejection with Prokka;
the existing Pharokka regression explicitly checks plotting remains disabled
by default. These tests do not establish annotation quality or completeness.

### Results (2026-12-21)

- Three native process tests passed, including multiple assemblies/contigs,
  all-hypothetical CDS, no-CDS records and rejection of duplicate IDs.
- Three pipeline routing tests passed: plotting enabled, annotation skipped,
  and incompatible annotation tool rejected before analysis.
- All five existing Pharokka pipeline regression tests passed.
- All 29 Python unit tests passed.
- All repository pre-commit hooks passed, including Prettier, Nextflow lint
  and the pipeline-output guard; `git diff --check` was clean.
- The full nf-core/tools 4.1.0 lint reported 606 passes, 6 ignored checks,
  54 warnings and the same two inherited failures in
  `tests/pipeline_version.nf.test`: a missing `outdir` parameter and no
  `versions.yml` snapshot. That file tests a function, not a workflow/process;
  these existing generic lint findings were neither suppressed nor changed.
- Native PNG/SVG rendering was also run at the default 300 DPI against the
  existing `7c` Unicycler/Medaka GenBank files of the three user samples below.
  Each produced one PNG/SVG pair and retained the original GenBank SHA-256.
  The 8BA map was visually inspected, including its title, functional tracks,
  feature labels, GC content/skew, scale and legends.

| Assembly             | Original contig | Length (bp) | CDS | Input topology |
| -------------------- | --------------- | ----------: | --: | -------------- |
| 8BA-unicycler-medaka | 1               |      47,423 |  81 | linear         |
| 4AA-unicycler-medaka | 1               |      47,885 |  82 | linear         |
| 14B-unicycler-medaka | 1               |      47,424 |  82 | linear         |

The native smoke-test outputs are outside Git at
`../.bacass-phages-dev/pharokka-plot-7c-b9o_yaag/<assembly>/plots/`.
Their provenance records Pharokka 1.9.1, pyCirclize 1.10.1, Matplotlib 3.10.8
and Biopython 1.86. Logs are retained outside Git in
`../.bacass-phages-dev/logs/pharokka-plot-*`.

Only the existing Singularity environment was exercised; Conda/Docker were not
independently tested. The main-pipeline routing tests use stubs, while the
standalone process tests and three real annotation smoke tests invoke the native
renderer. A complete production pipeline rerun with plotting enabled remains
for user validation. No annotation was repeated, database downloaded or GPU used.
The Pharokka citation DOI was corrected to `10.1093/bioinformatics/btac776` while
adding the plotting software reference. The implementation is isolated on
`feature/pharokka-plot`; the earlier work remains preserved in the named stash.

## Follow-up: restore MultiQC name and roadmap

The saved Software Versions rename and roadmap were incorporated into
`feature/pharokka-plot`. The workflow entry is now `bacass_phages`, retaining the
existing pipeline-version/commit format. Existing pipeline snapshots and the new
plotting snapshot use that name; the native MultiQC reporting test checks its
HTML table and absence of the old software name. The roadmap now distinguishes
implemented Pharokka plotting from planned Phold work.

The stash remains as a backup. Its two coverage-test changes cannot be applied
here because those files belong to the separate `feature/genome-coverage` branch;
they should accompany that feature when it is integrated. No coverage code or
upstream module was added by this follow-up.

Validation of the follow-up on 2026-12-21: all 11 targeted nf-test cases passed
(4 revision-function tests, 4 real MultiQC report tests and 3 plotting pipeline
routing tests) with Nextflow 26.10.8 and the Singularity profile. Static comparison
confirmed that 36 existing/new test and snapshot files differ only by the
pipeline display name; biological values were unchanged. Test logs are
`../.bacass-phages-dev/logs/plot-stash-report-tests.log` and
`../.bacass-phages-dev/logs/plot-stash-pipeline-tests.log`.
