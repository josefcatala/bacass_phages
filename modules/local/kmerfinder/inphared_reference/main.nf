process KMERFINDER_INPHARED_REFERENCE {
    tag "$meta.id"
    label 'process_single'

    conda "${moduleDir}/../kmerfinder/environment.yml"
    container "${ workflow.containerEngine == 'singularity' && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/kmerfinder:3.0.2--hdfd78af_0' :
        'biocontainers/kmerfinder:3.0.2--hdfd78af_0' }"

    input:
    tuple val(meta), path(report)
    path database
    val min_template_coverage
    val min_query_coverage

    output:
    tuple val(meta), path("${prefix}.reference.fna"), path("${prefix}.reference.json"), optional: true, emit: reference
    tuple val(meta), path("${prefix}.reference.json"), emit: status
    path 'versions.yml', emit: versions

    script:
    prefix = "${meta.id}"
    """
    kmerfinder_inphared.py reference \\
        --database $database \\
        --report $report \\
        --out-prefix $prefix \\
        --min-template-coverage $min_template_coverage \\
        --min-query-coverage $min_query_coverage

    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        python: \$(python3 --version | awk '{print \$2}')
    END_VERSIONS
    """

    stub:
    prefix = "${meta.id}"
    """
    touch ${prefix}.reference.fna
    echo '{"selected": true, "accession": "inphared-stub", "reason": "synthetic stub"}' > ${prefix}.reference.json
    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        python: \$(python3 --version | awk '{print \$2}')
    END_VERSIONS
    """
}
