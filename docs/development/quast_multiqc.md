# QUAST reference metrics in MultiQC

The 7c and 9b reports showed reference metrics for 14B only. All three samples
had valid reference-based QUAST reports: 14B against PZ019802.1, 4AA against
PZ019799.1 and 8BA against PZ019800.1. Each sample had seven assemblies.

The native QUAST parser in MultiQC 1.19 replaces an assembly's entire data row
whenever it encounters that name in another report. The pipeline stages both
the overall reference-free report and the reports grouped by selected reference.
Their discovery order could therefore erase previously parsed reference metrics.
In both runs, 4AA and 8BA ended with the overall report as their data source.

`bin/bacass_multiqc.py` now uses a `before_modules` hook to order the QUAST input
files: reference-free reports first, reference-based reports last. Reference
reports are recognized by their `Reference length` or `Genome fraction (%)`
metrics, independently of directory names. Paths provide a deterministic order
within each group. This preserves the native parser, tables, plots and original
data-source records. An assembly without a reference retains its basic report;
missing values are not converted to zero.

The pipeline selects at most one accepted reference per sample in INPHARED mode.
This ordering policy does not select between competing biological references.

## Validation

- `tests/test_quast_multiqc.py` reproduced the failure before the correction and
  passes with the pinned MultiQC 1.19 container after it.
- The regression varies both alphabetical and directory creation order, uses
  three reference reports plus a sample without a reference, and checks missing
  alignment values, a real zero genome fraction and the original data sources.
- All 38 Python tests pass.
- All four real viral-reporting Nextflow tests pass, including reports without
  QUAST inputs. Formatting checks also pass.
- A complete copy of the 9b report was regenerated from published results,
  without rerunning assembly, mapping, annotation or QUAST. Its previous Nextflow
  work directory was unavailable. CheckV and Pharokka custom content was rebuilt
  from their published source tables, KmerFinder's intermediate YAML from its
  published CSV, and the original workflow summary/version record was preserved.
- All 84 reference-metric values (four metrics across 21 assemblies) match the
  original QUAST TSVs. Every assembly now points to its own reference report.
- Comparing `report_saved_raw_data` with the original 9b report changes only
  `multiqc_quast`. All other raw metrics and the main report sections are retained.

Local review artifacts, excluded from Git:

```text
testing/quast-multiqc-9b-review/
  stage_review.py
  regenerate.sh
  multiqc_report.html
  multiqc_data/
```
