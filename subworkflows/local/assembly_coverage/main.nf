// Evaluate final candidates without changing assemblies or assembler input reads.
include { MINIMAP2_ALIGN as COVERAGE_ALIGN } from '../../../modules/nf-core/minimap2/align/main'
include { SAMTOOLS_INDEX as COVERAGE_INDEX } from '../../../modules/nf-core/samtools/index/main'
include { SAMTOOLS_FAIDX as COVERAGE_FAIDX } from '../../../modules/nf-core/samtools/faidx/main'
include { SAMTOOLS_STATS as COVERAGE_STATS } from '../../../modules/nf-core/samtools/stats/main'
include { SAMTOOLS_FLAGSTAT as COVERAGE_FLAGSTAT } from '../../../modules/nf-core/samtools/flagstat/main'
include { MOSDEPTH as COVERAGE_MOSDEPTH } from '../../../modules/nf-core/mosdepth/main'
include { GUNZIP as COVERAGE_GUNZIP } from '../../../modules/nf-core/gunzip/main'
include { GENOME_COVERAGE_REPORT } from '../../../modules/local/genome_coverage_report/main'
include { GENOME_COVERAGE_MULTIQC } from '../../../modules/local/genome_coverage_multiqc/main'

def coveragePathComponent(value) {
    def text = value.toString()
    if (text ==~ /[A-Za-z0-9][A-Za-z0-9._-]*/) {
        return text
    }
    def digest = java.security.MessageDigest.getInstance('SHA-256').digest(text.bytes).encodeHex().toString()
    return text.replaceAll(/[^A-Za-z0-9._-]/, '_').take(60) + '-' + digest.take(12)
}

def coverageMetadata(assembly, reads) {
    def identity = [assembly.sample, assembly.id, reads.technology]
    def digest = java.security.MessageDigest.getInstance('SHA-256')
        .digest(groovy.json.JsonOutput.toJson(identity).bytes).encodeHex().toString()
    return assembly + [
        id: coveragePathComponent(assembly.id).take(100) + '.' + reads.technology + '.' + digest.take(32),
        assembly_id: assembly.id,
        assembler: assembly.assembler ?: 'unknown',
        technology: reads.technology,
        single_end: reads.single_end,
        coverage_read_source: reads.coverage_read_source,
        coverage_sample: coveragePathComponent(assembly.sample),
        coverage_assembler: coveragePathComponent(assembly.assembler ?: 'unknown'),
        coverage_assembly: coveragePathComponent(assembly.id),
        polish: assembly.polish ?: 'none'
    ]
}

workflow ASSEMBLY_COVERAGE {
    take:
    assemblies // tuple(meta, final_fasta); meta.sample, id, assembler, polish
    reads      // tuple(meta, fastq); meta.sample, technology, single_end, coverage_read_source

    main:
    ch_fasta = assemblies.branch { _meta, fasta ->
        gzip: fasta.name.endsWith('.gz')
        plain: true
    }
    COVERAGE_GUNZIP(ch_fasta.gzip)
    ch_assemblies = ch_fasta.plain.mix(COVERAGE_GUNZIP.out.gunzip)
    COVERAGE_FAIDX(ch_assemblies.map { meta, fasta -> tuple(meta, fasta, []) }, false)

    // combine by sample retains every candidate and, for hybrids, both technologies.
    ch_inputs = ch_assemblies
        .map { meta, fasta -> tuple(meta.sample, meta, fasta) }
        .combine(reads.map { meta, fastq -> tuple(meta.sample, meta, fastq) }, by: 0)
        .map { _sample, assembly_meta, fasta, read_meta, fastq ->
            tuple(coverageMetadata(assembly_meta, read_meta), fastq, fasta)
        }
    COVERAGE_ALIGN(
        ch_inputs.map { meta, fastq, _fasta -> tuple(meta, fastq) },
        ch_inputs.map { meta, _fastq, fasta -> tuple(meta, fasta) },
        true, false, false
    )
    COVERAGE_INDEX(COVERAGE_ALIGN.out.bam)
    ch_bam_bai = COVERAGE_ALIGN.out.bam.join(COVERAGE_INDEX.out.bai)
    COVERAGE_FLAGSTAT(ch_bam_bai)
    COVERAGE_STATS(ch_bam_bai, channel.value([[:], [], []]))
    COVERAGE_MOSDEPTH(ch_bam_bai.map { meta, bam, bai -> tuple(meta, bam, bai, []) }, channel.value([[:], []]), [])

    ch_fai = COVERAGE_FAIDX.out.fai.map { meta, fai -> tuple(meta.id, fai) }
    ch_reports = COVERAGE_MOSDEPTH.out.per_base_bed
        .join(COVERAGE_FLAGSTAT.out.flagstat)
        .map { meta, depth, flagstat -> tuple(meta.assembly_id, meta, depth, flagstat) }
        .combine(ch_fai, by: 0)
        .map { _assembly_id, meta, depth, flagstat, fai -> tuple(meta, depth, flagstat, fai) }
    GENOME_COVERAGE_REPORT(ch_reports, params.coverage_window_size, params.coverage_min_mapq)
    GENOME_COVERAGE_MULTIQC(
        GENOME_COVERAGE_REPORT.out.report.map { _meta, report -> report }.collect().ifEmpty([]),
        params.coverage_multiqc_max_profiles
    )

    emit:
    summary = GENOME_COVERAGE_REPORT.out.summary
    report = GENOME_COVERAGE_REPORT.out.report
    alignment = ch_bam_bai
    multiqc = GENOME_COVERAGE_MULTIQC.out.multiqc
        .mix(COVERAGE_MOSDEPTH.out.global_txt.map { _meta, path -> path })
        .mix(COVERAGE_MOSDEPTH.out.summary_txt.map { _meta, path -> path })
        .mix(COVERAGE_STATS.out.stats.map { _meta, path -> path })
        .mix(COVERAGE_FLAGSTAT.out.flagstat.map { _meta, path -> path })
    versions = COVERAGE_ALIGN.out.versions.mix(COVERAGE_INDEX.out.versions)
}
