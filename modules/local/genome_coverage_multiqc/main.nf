// Aggregate once so a global profile limit applies across all samples/assemblers.
process GENOME_COVERAGE_MULTIQC {
    label 'process_single'
    conda "${moduleDir}/../genome_coverage_report/environment.yml"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/multiqc:1.19--pyhdfd78af_0' :
        'biocontainers/multiqc:1.19--pyhdfd78af_0' }"

    input:
    path reports
    val max_profiles

    output:
    path '*_mqc.json', optional: true, emit: multiqc

    script:
    """
    genome_coverage.py multiqc --max-profiles $max_profiles --reports $reports
    """

    stub:
    """
    echo '{}' > coverage_summary_mqc.json
    """
}
