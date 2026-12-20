# Synthetic INPHARED inputs

Random nucleotide sequences generated with Python's random.Random(8741), with
invented accessions and descriptions. These are format/function tests, not real
phage genomes or biological validation data. The TSV uses column names from the
INPHARED source. `query.fna` matches the first genome, `fragment.fna` contains
its first 3000 bases and `nohit.fna` is independently generated random sequence.
`reads_1.fastq` and `reads_2.fastq` contain paired 150-base reads sampled every
50 bases from the first genome, with 350-base fragments and reverse-complemented
second mates. They exercise native paired FASTQ input without external data.
Indexes are built by the real pinned KMA tool during tests; no binary index or
real INPHARED collection is committed.
