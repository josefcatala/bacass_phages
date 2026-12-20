// Convert small viral QC/annotation tables into MultiQC custom content.
process VIRAL_MULTIQC {
    tag "$meta.id"
    label 'process_single'

    conda "${moduleDir}/../custom/multiqc/environment.yml"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/multiqc:1.19--pyhdfd78af_0' :
        'biocontainers/multiqc:1.19--pyhdfd78af_0' }"

    input:
    tuple val(meta), path(reports)
    val tool

    output:
    tuple val(meta), path('*_mqc.json'), optional: true, emit: multiqc

    script:
    // Sample IDs come from user input; preserve them without shell expansion.
    def assembly = "'" + meta.id.replace("'", "'\"'\"'") + "'"
    def inputs = (reports instanceof List ? reports : [reports])
        .collect { "'" + it.toString().replace("'", "'\"'\"'") + "'" }.join(' ')
    """
    viral_to_multiqc.py --tool $tool --assembly $assembly --inputs $inputs
    """
}
