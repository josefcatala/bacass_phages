include { ASSEMBLY_COVERAGE } from '../subworkflows/local/assembly_coverage/main'
include { CUSTOM_MULTIQC } from '../modules/local/custom/multiqc/main'

workflow COVERAGE_TEST {
    take:
    assemblies
    reads
    main:
    ASSEMBLY_COVERAGE(assemblies, reads)
    CUSTOM_MULTIQC(
        file("$projectDir/assets/multiqc_config.yml"), [], [],
        channel.value('id: nf-core-bacass-summary\nsection_name: nf-core/bacass Workflow Summary\nplot_type: html\ndata: "<p>Coverage test</p>"\n')
            .collectFile(name: 'workflow_summary_mqc.yaml'),
        [], [], [], [], [], [], [], [], [], [], [], [], [], [], [], [],
        ASSEMBLY_COVERAGE.out.multiqc.collect().ifEmpty([])
    )
    emit:
    report = ASSEMBLY_COVERAGE.out.report
    summary = ASSEMBLY_COVERAGE.out.summary
    alignment = ASSEMBLY_COVERAGE.out.alignment
    html = CUSTOM_MULTIQC.out.report
    data = CUSTOM_MULTIQC.out.data
    versions = ASSEMBLY_COVERAGE.out.versions
}
