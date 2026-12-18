// Viral quality assessment without modifying the original assembly channel.
include { CHECKV_ENDTOEND        } from '../../../modules/nf-core/checkv/endtoend/main'
include { CHECKV_DOWNLOADDATABASE } from '../../../modules/nf-core/checkv/downloaddatabase/main'
include { GUNZIP as GUNZIP_CHECKV } from '../../../modules/nf-core/gunzip/main'

def checkvRequiredFiles() {
    // Mirrors checkv 1.0.3 utility.check_database; this checks layout, not biology.
    return [
        'genome_db/checkv_reps.dmnd',
        'genome_db/checkv_reps.tsv',
        'genome_db/checkv_error.tsv',
        'hmm_db/checkv_hmms.tsv'
    ]
}

def validateCheckvDatabase(db) {
    if (!db.isDirectory()) {
        error("CheckV database must be an unpacked directory: ${db}")
    }
    def missing = checkvRequiredFiles().findAll { !db.resolve(it).isFile() }
    if (!db.resolve('hmm_db/checkv_hmms').isDirectory()) {
        missing = missing + ['hmm_db/checkv_hmms/']
    }
    if (missing) {
        error("Invalid CheckV database '${db}'; missing required files or directories: ${missing.join(', ')}")
    }
    return db
}

def checkvDownloadedDatabaseRoot(paths) {
    def entries = paths instanceof List ? paths : [paths]
    // Real downloads emit one versioned directory. The official stub emits
    // the children of a flat database directory instead.
    def roots = entries.findAll { it.isDirectory() && it.resolve('genome_db').isDirectory() && it.resolve('hmm_db').isDirectory() }
    if (roots.size() == 1) {
        return roots[0]
    }
    if (entries && entries.every { it.parent == entries[0].parent }) {
        def parent = entries[0].parent
        if (parent.resolve('genome_db').isDirectory() && parent.resolve('hmm_db').isDirectory()) {
            return parent
        }
    }
    error('CheckV download did not produce one recognizable database root.')
}

def checkvDatabaseRelease(db, requested_version) {
    def inferred = db.name.startsWith('checkv-db-v') ? db.name.substring('checkv-db-'.length()) : null
    if (requested_version && inferred && requested_version != inferred) {
        error("CheckV database release '${inferred}' does not match '--checkv_db_version ${requested_version}'.")
    }
    if (!requested_version && !inferred) {
        error("Cannot identify the CheckV database release; supply '--checkv_db_version' or use a directory named 'checkv-db-v<version>'.")
    }
    return requested_version ?: inferred
}

def checkvDatabaseManifest(db, requested_version, downloaded) {
    def release = checkvDatabaseRelease(db, requested_version)
    def hashes = [:]
    ['genome_db/checkv_reps.tsv', 'hmm_db/checkv_hmms.tsv'].each { name ->
        def marker = db.resolve(name)
        if (marker.isFile()) {
            def digest = java.security.MessageDigest.getInstance('SHA-256')
            hashes[name] = digest.digest(marker.bytes).encodeHex().toString()
        }
    }
    return groovy.json.JsonOutput.prettyPrint(groovy.json.JsonOutput.toJson([
        release: release,
        directory: db.name,
        acquisition: downloaded ? 'checkv download_database' : 'user-provided local directory',
        source: downloaded ? "https://portal.nersc.gov/CheckV/${db.name}.tar.gz" : db.toString(),
        release_identification: db.name.startsWith('checkv-db-v') ? 'directory name' : 'user-supplied label',
        metadata_sha256: hashes,
        integrity_scope: 'metadata tables only; not a full database checksum'
    ])) + '\n'
}

workflow FASTA_CHECKV {
    take:
    assemblies       // channel: tuple(meta, fasta)
    db_path          // value: existing unpacked database directory or null
    download_db      // value: explicit download opt-in
    db_version       // value: release label, or inferred from checkv-db-v<version>

    main:
    if (db_path && download_db) {
        error("Use either '--checkv_db' or '--checkv_db_download', not both.")
    }
    if (db_path) {
        def db = validateCheckvDatabase(file(db_path, checkIfExists: true))
        checkvDatabaseRelease(db, db_version)
        ch_database = channel.value(db)
    } else if (download_db) {
        CHECKV_DOWNLOADDATABASE()
        // A value channel broadcasts the same database to every assembly.
        ch_database = CHECKV_DOWNLOADDATABASE.out.checkv_db
            .map { checkvDownloadedDatabaseRoot(it) }
    } else {
        error("CheckV requires '--checkv_db' or an explicit '--checkv_db_download'.")
    }

    ch_database_info = ch_database
        .map { checkvDatabaseManifest(it, db_version, download_db) }
        .collectFile(name: 'checkv_database.json', storeDir: "${params.outdir}/pipeline_info")

    assemblies.branch { meta, fasta ->
        gzip: fasta.name.endsWith('.gz')
        plain: true
    }.set { ch_input }

    GUNZIP_CHECKV(ch_input.gzip)
    CHECKV_ENDTOEND(ch_input.plain.mix(GUNZIP_CHECKV.out.gunzip), ch_database)

    emit:
    quality_summary = CHECKV_ENDTOEND.out.quality_summary
    completeness    = CHECKV_ENDTOEND.out.completeness
    contamination   = CHECKV_ENDTOEND.out.contamination
    complete_genomes = CHECKV_ENDTOEND.out.complete_genomes
    proviruses      = CHECKV_ENDTOEND.out.proviruses
    viruses         = CHECKV_ENDTOEND.out.viruses
    database_info   = ch_database_info
}
