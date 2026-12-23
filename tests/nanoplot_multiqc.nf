include { QC_NANOPLOT_TOULLIGQC } from '../subworkflows/local/qc_nanoplot_toulliqc/main'
include { CUSTOM_MULTIQC } from '../modules/local/custom/multiqc/main'

workflow NANOPLOT_REPORT {
    take:
    reads
    skip_nanoplot

    main:
    QC_NANOPLOT_TOULLIGQC(reads, skip_nanoplot, true)
    ch_nanoplot = QC_NANOPLOT_TOULLIGQC.out.nanoplot_txt
        .mix(QC_NANOPLOT_TOULLIGQC.out.nanoplot_read_data)
        .map { _meta, files -> files }.collect().ifEmpty([])
    CUSTOM_MULTIQC(
        file("$projectDir/assets/multiqc_config.yml"), [], [],
        channel.value('id: nf-core-bacass-summary\nsection_name: nf-core/bacass Workflow Summary\nplot_type: html\ndata: "<p>NanoPlot reporting test</p>"\n')
            .collectFile(name: 'workflow_summary_mqc.yaml'),
        [], [], [], [], [], ch_nanoplot,
        [], [], [], [], [], [], [], [], [], [], []
    )

    emit:
    raw = QC_NANOPLOT_TOULLIGQC.out.nanoplot_read_data
    report = CUSTOM_MULTIQC.out.report
    data = CUSTOM_MULTIQC.out.data
    plots = CUSTOM_MULTIQC.out.plots
}
