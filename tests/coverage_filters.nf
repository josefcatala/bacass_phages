include { MOSDEPTH as COVERAGE_MOSDEPTH } from '../modules/nf-core/mosdepth/main'
include { SAMTOOLS_FLAGSTAT as COVERAGE_FLAGSTAT } from '../modules/nf-core/samtools/flagstat/main'
include { SAMTOOLS_FAIDX as COVERAGE_FAIDX } from '../modules/nf-core/samtools/faidx/main'
include { GENOME_COVERAGE_REPORT } from '../modules/local/genome_coverage_report/main'

// Test fixture preparation only; production alignments use the official module.
process PREPARE_COVERAGE_FILTER_BAM {
    label 'process_single'
    conda "${projectDir}/modules/nf-core/samtools/stats/environment.yml"
    container 'community.wave.seqera.io/library/htslib_samtools:1.25--704fb80d75745bd4'
    input:
    tuple val(meta), path(sam)
    output:
    tuple val(meta), path('flags.bam'), path('flags.bam.bai'), emit: bam
    path 'versions.yml', emit: versions
    script:
    """
    samtools view -b $sam > flags.bam
    samtools index flags.bam
    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        samtools: \$(samtools version | sed '1!d;s/.* //')
    END_VERSIONS
    """
}

workflow COVERAGE_FILTERS_TEST {
    take:
    sam
    main:
    PREPARE_COVERAGE_FILTER_BAM(sam)
    COVERAGE_FLAGSTAT(PREPARE_COVERAGE_FILTER_BAM.out.bam)
    COVERAGE_MOSDEPTH(PREPARE_COVERAGE_FILTER_BAM.out.bam.map { meta, bam, bai -> tuple(meta,bam,bai,[]) }, [[:], []], [])
    COVERAGE_FAIDX(PREPARE_COVERAGE_FILTER_BAM.out.bam.map { meta, _bam, _bai -> tuple(meta, file("$projectDir/tests/fixtures/coverage/assembly.fasta"), []) }, false)
    ch_reports = COVERAGE_MOSDEPTH.out.per_base_bed.join(COVERAGE_FLAGSTAT.out.flagstat).join(COVERAGE_FAIDX.out.fai)
    GENOME_COVERAGE_REPORT(ch_reports, params.coverage_window_size, params.coverage_min_mapq)
    emit:
    report = GENOME_COVERAGE_REPORT.out.report
    versions = PREPARE_COVERAGE_FILTER_BAM.out.versions
}
