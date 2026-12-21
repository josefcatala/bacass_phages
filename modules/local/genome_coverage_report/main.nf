process GENOME_COVERAGE_REPORT {
    tag "${meta.sample}:${meta.assembly_id}:${meta.technology}"
    label 'process_single'

    conda "${moduleDir}/environment.yml"
    container "${ workflow.containerEngine in ['singularity', 'apptainer'] && !task.ext.singularity_pull_docker_container ?
        'https://depot.galaxyproject.org/singularity/multiqc:1.19--pyhdfd78af_0' :
        'biocontainers/multiqc:1.19--pyhdfd78af_0' }"

    input:
    tuple val(meta), path(depth), path(flagstat), path(fai)
    val window_size
    val min_mapq

    output:
    tuple val(meta), path('statistics/*.summary.tsv'), emit: summary
    tuple val(meta), path('statistics/*.report.json'), emit: report
    tuple val(meta), path('statistics/*.tsv'), emit: statistics
    tuple val(meta), path('plots/*'), emit: plots
    tuple val(meta), path('depth/*'), emit: windows
    tuple val("${task.process}"), val('python'), eval('python --version | cut -d " " -f 2'), topic: versions, emit: versions_python
    tuple val("${task.process}"), val('matplotlib'), eval('python -c "import matplotlib; print(matplotlib.__version__)"'), topic: versions, emit: versions_matplotlib

    script:
    def metadata = groovy.json.JsonOutput.toJson(meta).bytes.encodeBase64().toString()
    """
    export MPLCONFIGDIR="\$PWD/.matplotlib"
    genome_coverage.py report --metadata-base64 $metadata --depth $depth --flagstat $flagstat --fai $fai \\
        --window-size $window_size --min-mapq $min_mapq
    """

    stub:
    """
    mkdir -p statistics plots depth
    touch statistics/${meta.id}.summary.tsv statistics/${meta.id}.contigs.tsv
    echo '{}' > statistics/${meta.id}.report.json
    touch plots/${meta.id}.png plots/${meta.id}.svg
    touch depth/${meta.id}.windows.bed.gz
    """
}
