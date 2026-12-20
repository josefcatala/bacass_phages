include { KMERFINDER_KMERFINDER         } from '../../../modules/local/kmerfinder/kmerfinder'
include { KMERFINDER_SUMMARY            } from '../../../modules/local/kmerfinder/summary'
include { KMERFINDER_INPHARED_REFERENCE } from '../../../modules/local/kmerfinder/inphared_reference'

def validateInpharedDatabase(db) {
    if (!db.isDirectory() || !db.resolve('manifest.json').isFile()) {
        error("INPHARED requires a local database prepared with 'kmerfinder_inphared.py prepare'.")
    }
    def manifest = new groovy.json.JsonSlurper().parseText(db.resolve('manifest.json').text)
    if (manifest.format != 'bacass-inphared-kmerfinder-v1' || !manifest.release) {
        error('Invalid prepared INPHARED database format or missing release label.')
    }
    def required = ['phages.ATG.comp.b', 'phages.ATG.length.b', 'phages.ATG.name', 'phages.ATG.seq.b',
                    'phages.tax', 'references.fna', 'references.tsv']
    def missing = required.findAll { !db.resolve(it).isFile() || db.resolve(it).size() == 0 }
    if (missing) {
        error("Incomplete prepared INPHARED database; missing or empty files: ${missing.join(', ')}")
    }
    return manifest
}

workflow READS_KMERFINDER_INPHARED {
    take:
    reads
    assemblies
    database // value channel: one prepared database shared by all samples

    main:
    ch_database = database.map { db ->
        validateInpharedDatabase(db)
        db
    }
    ch_database_info = ch_database.map { db ->
        groovy.json.JsonOutput.prettyPrint(groovy.json.JsonOutput.toJson(
            validateInpharedDatabase(db) + [validation_scope: 'layout at startup; reference index and selected FASTA record hashes at extraction']
        )) + '\n'
    }.collectFile(name: 'kmerfinder_database.json', storeDir: "${params.outdir}/pipeline_info")

    KMERFINDER_KMERFINDER(reads, ch_database, 'phages')
    KMERFINDER_SUMMARY(KMERFINDER_KMERFINDER.out.report.map { _meta, report -> report }.collect())
    KMERFINDER_INPHARED_REFERENCE(
        KMERFINDER_KMERFINDER.out.report, ch_database,
        params.kmerfinder_min_template_coverage, params.kmerfinder_min_query_coverage
    )

    KMERFINDER_INPHARED_REFERENCE.out.reference
        .cross(assemblies) { it[0].sample }
        .map { reference, assembly ->
            def reference_info = new groovy.json.JsonSlurper().parseText(reference[2].text)
            [reference_info.accession, assembly[0], assembly[1], reference[1]]
        }
        .groupTuple(by: 0)
        .map { accession, metas, fastas, references ->
            [[id: accession], metas, fastas, references[0], []]
        }
        .set { ch_consensus_byrefseq }

    emit:
    summary_yaml = KMERFINDER_SUMMARY.out.yaml
    consensus_byrefseq = ch_consensus_byrefseq
    reference_status = KMERFINDER_INPHARED_REFERENCE.out.status
    database_info = ch_database_info
    versions = KMERFINDER_KMERFINDER.out.versions
        .mix(KMERFINDER_SUMMARY.out.versions, KMERFINDER_INPHARED_REFERENCE.out.versions)
}
