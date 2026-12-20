// Annotate each final assembly without depending on CheckV-derived sequences.
include { PHAROKKA_PHAROKKA       } from '../../../modules/nf-core/pharokka/pharokka/main'
include { PHAROKKA_INSTALLDATABASES } from '../../../modules/nf-core/pharokka/installdatabases/main'
include { GUNZIP as GUNZIP_PHAROKKA } from '../../../modules/nf-core/gunzip/main'

def pharokkaRequiredFiles() {
    // Pharokka 1.9.1 databases.py: database release 1.8.0. Include the HMM
    // database needed by the default annotation path as well as native checks.
    return [
        'VERSION_1_8_0',
        'phrogs_profile_db', 'phrogs_profile_db.dbtype', 'phrogs_profile_db.index',
        'phrogs_profile_db.lookup', 'phrogs_profile_db.source',
        'phrogs_profile_db_h', 'phrogs_profile_db_h.dbtype', 'phrogs_profile_db_h.index',
        'all_phrogs.h3m', 'phrog_annot_v4.tsv',
        'vfdb', 'vfdb.dbtype', 'vfdb.index', 'vfdb.lookup', 'vfdb.source',
        'vfdb_h', 'vfdb_h.dbtype', 'vfdb_h.index',
        'VFDBclusterRes_cluster.tsv', 'VFDBclusterRes_rep_seq.fasta',
        'CARD', 'CARD.dbtype', 'CARD.index', 'CARD.lookup', 'CARD.source',
        'CARD_h', 'CARD_h.dbtype', 'CARD_h.index',
        '9Aug2025_data.tsv', '9Aug2025_genomes.fa.msh'
    ]
}

def validatePharokkaDatabase(db) {
    if (!db.isDirectory()) {
        error("Pharokka database must be an unpacked directory: ${db}")
    }
    def missing = pharokkaRequiredFiles().findAll { !db.resolve(it).isFile() }
    if (missing) {
        error("Invalid Pharokka 1.8.0 database '${db}'; missing required files: ${missing.join(', ')}")
    }
    return db
}

def pharokkaDatabaseManifest(db, downloaded) {
    def hashes = [:]
    ['phrog_annot_v4.tsv', '9Aug2025_data.tsv'].each { name ->
        def digest = java.security.MessageDigest.getInstance('SHA-256')
        hashes[name] = digest.digest(db.resolve(name).bytes).encodeHex().toString()
    }
    return groovy.json.JsonOutput.prettyPrint(groovy.json.JsonOutput.toJson([
        release: '1.8.0',
        release_identification: 'required VERSION_1_8_0 marker; contents not authenticated',
        directory: db.name,
        acquisition: downloaded ? 'install_databases.py' : 'user-provided local directory',
        source: downloaded ? 'https://zenodo.org/record/17110353/files/pharokka_v1.8.0_databases.tar.gz' : db.toString(),
        upstream_archive_md5: 'a63c485241b900a11989bd1821bfbb09',
        archive_checksum_scope: 'expected upstream archive MD5; not verified against a local unpacked directory',
        metadata_sha256: hashes,
        integrity_scope: 'metadata tables only; not a full database checksum'
    ])) + '\n'
}

workflow FASTA_PHAROKKA {
    take:
    assemblies       // channel: tuple(meta, fasta), optionally gzipped
    db_path          // value: existing unpacked database directory or null
    download_db      // value: explicit download opt-in

    main:
    if (db_path && download_db) {
        error("Use either '--pharokka_db' or '--pharokka_db_download', not both.")
    }
    if (db_path) {
        ch_database = channel.value(validatePharokkaDatabase(file(db_path, checkIfExists: true)))
    } else if (download_db) {
        PHAROKKA_INSTALLDATABASES()
        // A process without queue inputs emits a reusable value channel.
        ch_database = PHAROKKA_INSTALLDATABASES.out.pharokka_db.map { validatePharokkaDatabase(it) }
    } else {
        error("Pharokka requires '--pharokka_db' or an explicit '--pharokka_db_download'.")
    }

    ch_database_info = ch_database
        .map { pharokkaDatabaseManifest(it, download_db) }
        .collectFile(name: 'pharokka_database.json', storeDir: "${params.outdir}/pipeline_info")

    assemblies.branch { meta, fasta ->
        gzip: fasta.name.endsWith('.gz')
        plain: true
    }.set { ch_input }

    GUNZIP_PHAROKKA(ch_input.gzip)
    PHAROKKA_PHAROKKA(ch_input.plain.mix(GUNZIP_PHAROKKA.out.gunzip), ch_database)

    emit:
    results         = PHAROKKA_PHAROKKA.out.results
    cds_annotations = PHAROKKA_PHAROKKA.out.cds_final_merged_output
    cds_functions   = PHAROKKA_PHAROKKA.out.cds_functions
    genome_stats    = PHAROKKA_PHAROKKA.out.length_gc_cds_density
    card            = PHAROKKA_PHAROKKA.out.card
    vfdb            = PHAROKKA_PHAROKKA.out.vfdb
    mash            = PHAROKKA_PHAROKKA.out.mash
    database_info   = ch_database_info
}
