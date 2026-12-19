// Exercise the real converter and the complete two-pass reporting process.
include { VIRAL_MULTIQC as CHECKV_MULTIQC   } from '../modules/local/viral_multiqc'
include { VIRAL_MULTIQC as PHAROKKA_MULTIQC } from '../modules/local/viral_multiqc'
include { CUSTOM_MULTIQC                  } from '../modules/local/custom/multiqc'
include { workflowVersionWithCommitToYAML } from '../subworkflows/local/utils_nfcore_bacass_pipeline'

workflow VIRAL_REPORT {
    take:
    checkv_reports
    pharokka_reports

    main:
    CHECKV_MULTIQC(checkv_reports, 'checkv')
    PHAROKKA_MULTIQC(pharokka_reports, 'pharokka')
    ch_reports = CHECKV_MULTIQC.out.multiqc.mix(PHAROKKA_MULTIQC.out.multiqc)
        .map { _meta, reports -> reports }.collect().ifEmpty([])

    CUSTOM_MULTIQC(
        file("$projectDir/assets/multiqc_config.yml"),
        [], [],
        channel.value('id: nf-core-bacass-summary\nsection_name: nf-core/bacass Workflow Summary\nplot_type: html\ndata: "<p>Viral reporting test</p>"\n')
            .collectFile(name: 'workflow_summary_mqc.yaml'),
        [],
        channel.value(workflowVersionWithCommitToYAML() + '\nMultiQC:\n  multiqc: "1.19"\n')
            .collectFile(name: 'test_software_mqc_versions.yml'),
        [], [], [], [], [], [], [], [], [], [], [], [], [], [],
        ch_reports
    )

    emit:
    report = CUSTOM_MULTIQC.out.report
    data = CUSTOM_MULTIQC.out.data
    versions = CUSTOM_MULTIQC.out.versions
}
