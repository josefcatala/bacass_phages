include { READS_KMERFINDER_INPHARED } from '../subworkflows/local/reads_kmerfinder_inphared'
include { QUAST                    } from '../modules/nf-core/quast'
include { QUAST as QUAST_REFERENCE } from '../modules/nf-core/quast'
include { CUSTOM_MULTIQC           } from '../modules/local/custom/multiqc'

process PREPARE_INPHARED_TEST_DB {
    label 'process_single'
    conda "${projectDir}/modules/local/kmerfinder/kmerfinder/environment.yml"
    container 'https://depot.galaxyproject.org/singularity/kmerfinder:3.0.2--hdfd78af_0'

    input:
    path genomes
    path metadata

    output:
    path 'database', emit: database

    script:
    """
    kmerfinder_inphared.py prepare --fasta $genomes --metadata $metadata --release synthetic-v1 --outdir database
    kmerfinder_inphared.py validate --database database --verify-hashes > verified.json
    """
}

workflow INPHARED_REPORT {
    take:
    reads
    assemblies

    main:
    PREPARE_INPHARED_TEST_DB(file("$projectDir/tests/fixtures/inphared/genomes.fna"), file("$projectDir/tests/fixtures/inphared/metadata.tsv"))
    READS_KMERFINDER_INPHARED(reads, assemblies, PREPARE_INPHARED_TEST_DB.out.database)
    QUAST(assemblies.collect { it[1] }.map { [[id: 'report'], it] }, [[:], []], [[:], []])
    ch_reference = READS_KMERFINDER_INPHARED.out.consensus_byrefseq
    QUAST_REFERENCE(
        ch_reference.map { refmeta, _metas, fastas, _ref, _gff -> [refmeta, fastas] },
        ch_reference.map { refmeta, _metas, _fastas, ref, _gff -> [refmeta, ref] },
        ch_reference.map { refmeta, _metas, _fastas, _ref, gff -> [refmeta, gff] }
    )
    CUSTOM_MULTIQC(
        file("$projectDir/assets/multiqc_config.yml"), [], [],
        channel.value('id: nf-core-bacass-summary\nsection_name: nf-core/bacass Workflow Summary\nplot_type: html\ndata: "<p>INPHARED test</p>"\n').collectFile(name: 'workflow_summary_mqc.yaml'),
        [], [], [], [], [], [], [], [], [], [], [],
        QUAST.out.results.mix(QUAST_REFERENCE.out.results).collect { it[1] },
        [], [], [],
        READS_KMERFINDER_INPHARED.out.summary_yaml.collectFile(name: 'multiqc_kmerfinder.yaml'), []
    )

    emit:
    consensus_byrefseq = READS_KMERFINDER_INPHARED.out.consensus_byrefseq
    status = READS_KMERFINDER_INPHARED.out.reference_status
    database = PREPARE_INPHARED_TEST_DB.out.database
    report = CUSTOM_MULTIQC.out.report
    data = CUSTOM_MULTIQC.out.data
    csv = CUSTOM_MULTIQC.out.csv_assembly
    versions = CUSTOM_MULTIQC.out.versions
}
