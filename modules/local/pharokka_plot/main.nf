// Native Pharokka plotting of existing annotation; no database or gene calling.
process PHAROKKA_PLOT {
    tag "$meta.id"
    label 'process_single'
    conda "${moduleDir}/../../nf-core/pharokka/pharokka/environment.yml"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/pharokka:1.9.1--pyhdfd78af_0' :
        'quay.io/biocontainers/pharokka:1.9.1--pyhdfd78af_0' }"

    input:
    tuple val(meta), path(genbank, stageAs: 'annotation.gbk')
    val dpi
    val annotations

    output:
    tuple val(meta), path('plots/*.png'), optional: true, emit: png
    tuple val(meta), path('plots/*.svg'), optional: true, emit: svg
    tuple val(meta), path('plots/contigs.tsv'), emit: contigs
    tuple val(meta), path('plots/provenance.json'), emit: provenance
    tuple val(meta), path('plots/plotting.log'), emit: log
    path 'versions.yml', emit: versions

    script:
    def metadata = groovy.json.JsonOutput.toJson(meta).bytes.encodeBase64().toString()
    def args = (task.ext.args ?: '').toString().bytes.encodeBase64().toString()
    """
    export MPLBACKEND=Agg
    export MPLCONFIGDIR="\$PWD/.matplotlib"
    export XDG_CACHE_HOME="\$PWD/.cache"
    pharokka_plot.py --genbank annotation.gbk --metadata-base64 $metadata \\
        --dpi $dpi --annotations $annotations --extra-base64 '$args'
    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        pharokka: \$(pharokka.py --version)
    END_VERSIONS
    """

    stub:
    """
    mkdir -p plots
    touch plots/contig_00001.png plots/contig_00001.svg plots/plotting.log
    printf 'contig_id\\tstatus\\n' > plots/contigs.tsv
    echo '{"validation": "stub only"}' > plots/provenance.json
    cat <<-END_VERSIONS > versions.yml
    "${task.process}":
        pharokka: \$(pharokka.py --version)
    END_VERSIONS
    """
}
