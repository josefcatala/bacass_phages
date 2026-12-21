# Synthetic Pharokka plotting data

All sequences are synthetic 12,000-bp strings generated using
`random.Random(20261221).choices('ACGT', k=12000)` in record order. No biological
sample data or external downloads are used. GenBank records have molecule_type
DNA and date 21-DEC-2026.

`multicontig.gbk` contains `contigA` (linear) and `contigB` (circular), each with
three CDS carrying Pharokka PHROG/function/product/locus_tag qualifiers and one
tRNA. `hypothetical.gbk` contains `unsafe/contig` with hypothetical CDS and
`no_CDS` without coding features. `duplicate.gbk` intentionally repeats contigA.
`empty.gbk` is deliberately empty for manual validation/debugging.

Sequence lengths and feature coordinates must remain unchanged during rendering.
Topology labels describe the fixture input, not a circularity inference by the
pipeline. Tests use DPI 60 to keep native plot tests lightweight.
