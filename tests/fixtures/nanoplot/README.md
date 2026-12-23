# NanoPlot reporting fixtures

Both sample directories intentionally contain `merged.fastq.gz`.
Sample A has 48 reads; sample B has 96. Each repeats the same six equally
represented length/quality pairs: lengths 200, 400, 600, 800, 1000 and 1200 bp,
with constant base qualities of Q8, Q12, Q16, Q20, Q24 and Q28 respectively.

Both samples therefore have a median read length of 700 bp, median per-read
quality of Q18 and identical percentage distributions despite different counts.
Sequences repeat ACGT; identifiers distinguish the sample and read index.
Gzip timestamps are zero for reproducibility. No biological data are included.
