#!/usr/bin/env python3
"""Prepare a local INPHARED/KMA database and recover selected reference records."""

import argparse
import csv
import gzip
import hashlib
import json
import math
import re
import subprocess
import tempfile
from pathlib import Path


FORMAT = "bacass-inphared-kmerfinder-v1"
INDEX_FILES = ["phages.ATG" + suffix for suffix in (".comp.b", ".length.b", ".name", ".seq.b")]
REQUIRED_FILES = INDEX_FILES + ["phages.tax", "references.fna", "references.tsv"]


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def open_text(path):
    return gzip.open(path, "rt", encoding="utf-8-sig", newline="") if str(path).endswith(".gz") else Path(path).open(encoding="utf-8-sig", newline="")


def fasta_records(path):
    accession, sequence = None, []
    with open_text(path) as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            if line.startswith(">"):
                if accession is not None:
                    yield accession, "".join(sequence)
                fields = line[1:].split()
                if not fields:
                    raise ValueError("FASTA header has no accession")
                accession = fields[0]
                if not re.fullmatch(r"[A-Za-z0-9_.-]+", accession):
                    raise ValueError(f"Unsupported FASTA accession: {accession}")
                sequence = []
            else:
                if accession is None:
                    raise ValueError("FASTA sequence before the first header")
                sequence.append(line.upper())
    if accession is not None:
        yield accession, "".join(sequence)


def metadata_rows(path):
    rows = {}
    with open_text(path) as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if not reader.fieldnames or not {"Accession", "Description"}.issubset(reader.fieldnames):
            raise ValueError("INPHARED metadata requires Accession and Description columns")
        for row in reader:
            accession = row["Accession"].strip()
            if accession in rows:
                raise ValueError(f"Duplicate metadata accession: {accession}")
            rows[accession] = row
    return rows


def clean(value, fallback="unknown"):
    value = " ".join((value or "").split())
    return value if value and value not in {"NA", "N/A", "None"} else fallback


def prepare(args):
    if args.outdir.exists():
        raise ValueError(f"Output already exists; choose a new directory: {args.outdir}")
    metadata = metadata_rows(args.metadata)
    args.outdir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".inphared-", dir=args.outdir.parent) as temp:
        work = Path(temp)
        records, seen = [], set()
        with (work / "references.fna").open("wb") as fasta, (work / "phages.tax").open("w") as tax:
            # The header also makes KmerFinder 3.0.2 detect the extended metadata
            # layout for a collection containing just one sequence.
            tax.write("#Accession Description\tReference\tTAXID\tTaxonomy\tTAXID Species\tSpecies\n")
            for accession, sequence in fasta_records(args.fasta):
                if accession in seen:
                    raise ValueError(f"Duplicate FASTA accession: {accession}")
                seen.add(accession)
                if accession not in metadata:
                    raise ValueError(f"No INPHARED metadata for FASTA accession: {accession}")
                if not sequence or re.search(r"[^ACGTRYSWKMBDHVN]", sequence):
                    raise ValueError(f"Empty or invalid nucleotide sequence: {accession}")
                row = metadata[accession]
                name = clean(row["Description"], accession)
                taxid = clean(row.get("TaxID") or row.get("Taxid") or row.get("TAXID") or row.get("NCBI_TaxID"))
                species = clean(row.get("Species"))
                classification = clean(row.get("Classification"), "Viruses")
                # This compatibility column is a label, not a species assignment.
                label = name
                tax.write(f"{accession} {name}\t{accession}\t{taxid}\t{classification}\tunknown\t{label}\n")
                block = (f">{accession} {name}\n" + "\n".join(sequence[i:i + 80] for i in range(0, len(sequence), 80)) + "\n").encode()
                offset = fasta.tell()
                fasta.write(block)
                records.append({"accession": accession, "name": name, "taxid": taxid,
                                "species": species, "classification": classification,
                                "offset": offset, "bytes": len(block),
                                "length": len(sequence), "sha256": hashlib.sha256(block).hexdigest()})
        if not records:
            raise ValueError("The input FASTA contains no genomes")
        with (work / "references.tsv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(records[0]), delimiter="\t")
            writer.writeheader()
            writer.writerows(records)
        command = [args.kma, "index", "-i", "references.fna", "-o", "phages.ATG", "-k", "16", "-Sparse", "ATG"]
        version = subprocess.run([args.kma, "-v"], check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout.strip()
        subprocess.run(command, cwd=work, check=True)
        for name in REQUIRED_FILES:
            if not (work / name).is_file() or (work / name).stat().st_size == 0:
                raise ValueError(f"Preparation did not produce required file: {name}")
        source = getattr(args, "source", "inphared")
        source_urls = {"inphared": "https://github.com/RyanCook94/inphared",
                       "inphared2": "https://github.com/amillard/INPHARED2"}
        manifest = {
            "format": FORMAT, "source": source_urls[source],
            "source_database": source,
            "sequence_source": getattr(args, "sequence_source", None) or source,
            "release": args.release, "release_identification": "user-supplied label",
            "records": len(records), "extra_metadata_records": len(metadata) - len(records),
            "deduplication": "accessions retained; choose matching excluding_refseq inputs to omit RefSeq duplicates",
            "kmerfinder_version": "3.0.2", "kma_version": version,
            "index_command": command, "index_prefix": "phages.ATG", "taxonomy": "phages.tax",
            "taxonomy_scope": "Species compatibility column contains the reference description, not an inferred taxonomic rank",
            "input_files": {"fasta": {"name": args.fasta.name, "sha256": sha256(args.fasta)},
                            "metadata": {"name": args.metadata.name, "sha256": sha256(args.metadata)}},
            "sha256": {name: sha256(work / name) for name in REQUIRED_FILES},
        }
        provenance = getattr(args, "source_manifest", None)
        if provenance:
            details = json.loads(provenance.read_text())
            if not isinstance(details, dict):
                raise ValueError("Source manifest must contain a JSON object")
            manifest["source_manifest"] = {"name": provenance.name, "sha256": sha256(provenance), "data": details}
        (work / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        work.rename(args.outdir)


def validate(database, verify_hashes=False):
    manifest = json.loads((database / "manifest.json").read_text())
    if manifest.get("format") != FORMAT or not manifest.get("release"):
        raise ValueError("Not a prepared bacass INPHARED database with a release label")
    for name in REQUIRED_FILES:
        path = database / name
        if not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f"Incomplete INPHARED database; missing or empty file: {name}")
        if verify_hashes and sha256(path) != manifest["sha256"].get(name):
            raise ValueError(f"Database checksum mismatch: {name}")
    return manifest


def coverage(value):
    value = float(value)
    if not math.isfinite(value) or not 0 <= value <= 100:
        raise ValueError("Coverage thresholds must be finite percentages between 0 and 100")
    return value


def reference(args):
    manifest = validate(args.database)
    # Verify the small accession/offset table before using its byte offsets.
    if sha256(args.database / "references.tsv") != manifest["sha256"]["references.tsv"]:
        raise ValueError("Reference index checksum mismatch")
    with (args.database / "references.tsv").open() as handle:
        records = {row["accession"]: row for row in csv.DictReader(handle, delimiter="\t")}
    with args.report.open() as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        required = {"# Assembly", "Query_Coverage", "Template_Coverage"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("KmerFinder report lacks accession/coverage columns")
        hits = list(reader)
    status = {"database_release": manifest["release"], "selected": False,
              "policy": "first ranked KmerFinder hit meeting configured coverage thresholds",
              "min_template_coverage": args.min_template_coverage,
              "min_query_coverage": args.min_query_coverage,
              "reason": "no_hits" if not hits else "below_coverage_thresholds"}
    for rank, hit in enumerate(hits, 1):
        accession = hit["# Assembly"].strip()
        if accession not in records:
            raise ValueError(f"Hit accession absent from the prepared database: {accession}")
        query_cov = float(hit["Query_Coverage"])
        template_cov = float(hit["Template_Coverage"])
        if not math.isfinite(query_cov) or not math.isfinite(template_cov):
            raise ValueError("Non-finite KmerFinder coverage")
        if query_cov < args.min_query_coverage or template_cov < args.min_template_coverage:
            continue
        row = records[accession]
        with (args.database / "references.fna").open("rb") as handle:
            handle.seek(int(row["offset"]))
            block = handle.read(int(row["bytes"]))
        if hashlib.sha256(block).hexdigest() != row["sha256"]:
            raise ValueError(f"Reference record checksum mismatch: {accession}")
        Path(str(args.out_prefix) + ".reference.fna").write_bytes(block)
        status.update({"selected": True, "reason": "selected", "accession": accession,
                       "name": row["name"], "taxid": row["taxid"], "species": row["species"],
                       "rank": rank, "query_coverage": query_cov, "template_coverage": template_cov,
                       "reference_sha256": row["sha256"], "gff_available": False})
        break
    stale_reference = Path(str(args.out_prefix) + ".reference.fna")
    if not status["selected"] and stale_reference.exists():
        stale_reference.unlink()
    Path(str(args.out_prefix) + ".reference.json").write_text(json.dumps(status, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare", help="Build from local matching INPHARED FASTA and TSV files")
    prep.add_argument("--fasta", type=Path, required=True)
    prep.add_argument("--metadata", type=Path, required=True)
    prep.add_argument("--release", required=True)
    prep.add_argument("--outdir", type=Path, required=True)
    prep.add_argument("--kma", default="kma")
    prep.add_argument("--source", choices=["inphared", "inphared2"], default="inphared",
                      help="Metadata collection; does not change the prepared database format")
    prep.add_argument("--sequence-source", choices=["inphared", "inphared2", "ncbi"],
                      help="Actual sequence provider; defaults to --source")
    prep.add_argument("--source-manifest", type=Path,
                      help="JSON acquisition provenance to embed with its checksum")
    check = commands.add_parser("validate")
    check.add_argument("--database", type=Path, required=True)
    check.add_argument("--verify-hashes", action="store_true")
    ref = commands.add_parser("reference")
    ref.add_argument("--database", type=Path, required=True)
    ref.add_argument("--report", type=Path, required=True)
    ref.add_argument("--out-prefix", type=Path, required=True)
    ref.add_argument("--min-template-coverage", type=coverage, default=0)
    ref.add_argument("--min-query-coverage", type=coverage, default=0)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            if not args.release.strip():
                raise ValueError("A nonempty release label is required")
            prepare(args)
        elif args.command == "validate":
            print(json.dumps(validate(args.database, args.verify_hashes), indent=2))
        else:
            reference(args)
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
