# Synthetic coverage fixtures

Generated with Python's `random.Random(20261221)` using `choices('ACGT', k=1500)`
followed by `choices('ACGT', k=300)`. Gzip timestamps are zero.
No biological data or external downloads are needed.

- `contigA`: 1,500 bp; `contigZero`: 300 bp, deliberately uncovered.
- Nanopore: exact 600-bp reads covering BED intervals `[0,600)` and `[400,1000)`.
  Expected total depth sum 1,200, zero positions 800, median 1, maximum 2.
- Illumina: a pair covering `[0,200)` and reverse-complement `[150,350)`, plus
  an unmapped all-N pair. Expected primary mapped fraction 2/4, covered positions
  350, total depth sum 350 after mate-overlap correction, maximum depth 1.

The plain and gzipped assemblies have identical sequences. Tests assert exact
coverage and plotting window coordinates, not only successful task completion.

`flags.sam` is a separate hand-written alignment-policy fixture. Its 10-bp
records cover distinct intervals on `contigA`: one ordinary primary alignment,
one MAPQ-0 primary alignment, one secondary, one supplementary, one QC-failed,
one duplicate-marked and one unmapped record. Expected primary total/mapped
counts are 5/4; qualifying depth sums are 10 at MAPQ 20 and 20 at MAPQ 0.
