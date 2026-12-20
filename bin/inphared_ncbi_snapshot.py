#!/usr/bin/env python3
"""Acquire an explicit INPHARED selection as a new, resumable NCBI snapshot."""

import argparse
import csv
import fcntl
import hashlib
import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from kmerfinder_inphared import fasta_records, sha256


BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
FORMAT = "bacass-inphared-ncbi-snapshot-v1"
RANKS = ("Realm", "Kingdom", "Phylum", "Class", "Order", "Family", "Sub-family", "Genus")


def now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, data):
    temporary = path.with_suffix(path.suffix + ".part")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    temporary.replace(path)


def canonical(accession):
    return accession.split(".", 1)[0]


def read_metadata(path):
    with path.open() as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        fields = reader.fieldnames
        if not {"Accession", "Description", "Genome Length (bp)"}.issubset(fields or []):
            raise ValueError("Metadata requires Accession, Description and Genome Length (bp)")
        rows = list(reader)
    accessions = [r["Accession"] for r in rows]
    if not rows or len(set(accessions)) != len(rows):
        raise ValueError("Empty metadata or duplicate accessions")
    if any(not re.fullmatch(r"[A-Z]+_?[0-9]+(?:\.[0-9]+)?", a) for a in accessions):
        raise ValueError("Unsupported accession syntax")
    if len({canonical(a) for a in accessions}) != len(rows):
        raise ValueError("Multiple versions of the same accession in selection")
    return fields, rows


def resolve_summary(payload, requested):
    """Reject substitutions; an accession without a version resolves to the current one."""
    result = payload.get("result", {})
    by_base = {canonical(a): a for a in requested}
    records = {}
    for uid in result.get("uids", []):
        row = result[uid]
        version = row.get("accessionversion", "")
        if not re.fullmatch(r"[A-Z]+_?[0-9]+\.[0-9]+", version):
            continue
        accession = by_base.get(canonical(version))
        if accession is None or ("." in accession and accession != version):
            raise ValueError(f"NCBI returned an unrequested or substituted accession: {version}")
        if accession in records or int(row.get("slen", 0)) <= 0:
            raise ValueError(f"Duplicate accession or invalid NCBI length: {version}")
        records[accession] = {
            "accession_version": version, "length": int(row["slen"]),
            "taxid": row.get("taxid"), "title": row.get("title"), "uid": str(uid),
            "ncbi_updatedate": row.get("updatedate"),
        }
    return records


def check_fasta(path, resolved):
    expected = {r["accession_version"]: r["length"] for r in resolved.values()}
    seen = {}
    for accession, sequence in fasta_records(path):
        if accession not in expected or accession in seen:
            raise ValueError(f"Unexpected or duplicate FASTA accession: {accession}")
        if len(sequence) != expected[accession] or re.search(r"[^ACGTRYSWKMBDHVN]", sequence):
            raise ValueError(f"Invalid or incomplete FASTA sequence: {accession}")
        seen[accession] = {"length": len(sequence), "sequence_sha256": hashlib.sha256(sequence.encode()).hexdigest()}
    if set(seen) != set(expected):
        raise ValueError(f"FASTA missing {len(set(expected) - set(seen))} requested records")
    return seen


class Client:
    def __init__(self, attempts=4, timeout=180):
        self.attempts = attempts
        self.timeout = timeout
        self.last_request = 0
        self.rate_lock = Lock()

    def fetch(self, utility, accessions, target, json_response=False):
        parameters = {"db": "nuccore", "id": ",".join(accessions), "tool": "bacass_phages_snapshot",
                      "retmode": "json" if json_response else "text"}
        if not json_response:
            parameters["rettype"] = "fasta"
        # At most 100 records per GET: explicit identifiers, no expiring History session.
        url = BASE + utility + ".fcgi?" + urllib.parse.urlencode(parameters)
        for attempt in range(self.attempts):
            with self.rate_lock:
                time.sleep(max(0, 0.4 - (time.monotonic() - self.last_request)))
                self.last_request = time.monotonic()
            partial = target.with_suffix(target.suffix + ".part")
            try:
                request = urllib.request.Request(url, headers={"User-Agent": "bacass-phages-snapshot/1.0"})
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    with partial.open("wb") as handle:
                        while True:
                            block = response.read(1024 * 1024)
                            if not block:
                                break
                            handle.write(block)
                    expected = response.headers.get("Content-Length")
                    if expected and partial.stat().st_size != int(expected):
                        raise ValueError("Truncated HTTP response")
                if json_response:
                    payload = json.loads(partial.read_text())
                    if payload.get("error") or "result" not in payload:
                        raise ValueError(f"NCBI error response: {str(payload)[:200]}")
                elif not partial.read_bytes()[:1] == b">":
                    raise ValueError(f"NCBI did not return FASTA: {partial.read_text()[:200]}")
                partial.replace(target)
                return {"url": url, "retrieved_utc": now(), "sha256": sha256(target), "filename": target.name}
            except (OSError, ValueError, http.client.HTTPException, urllib.error.URLError) as exc:
                partial.unlink(missing_ok=True)
                if attempt + 1 == self.attempts:
                    raise
                print(f"Retry {utility} {attempt + 1}: {exc}", file=sys.stderr, flush=True)
                time.sleep(min(30, 2 ** (attempt + 1)))


def batch_download(client, root, accessions):
    root.mkdir(exist_ok=True)
    resolution_file = root / "resolution.json"
    if resolution_file.exists():
        resolution = json.loads(resolution_file.read_text())
        if resolution["requested"] != accessions:
            raise ValueError("Batch selection has changed")
        verified_records = {}
        for response in resolution["responses"]:
            if sha256(root / response["filename"]) != response["sha256"]:
                raise ValueError("Cached NCBI summary checksum mismatch")
            verified_records.update(resolve_summary(json.loads((root / response["filename"]).read_text()), accessions))
        if verified_records != resolution["records"]:
            raise ValueError("Cached accession resolution differs from preserved NCBI summaries")
    else:
        response = client.fetch("esummary", accessions, root / "summary.json", json_response=True)
        records = resolve_summary(json.loads((root / "summary.json").read_text()), accessions)
        resolution = {"requested": accessions, "records": records, "responses": [response]}
        write_json(resolution_file, resolution)
    # Retry only unresolved identifiers; already resolved versions stay frozen.
    for accession in accessions:
        if accession in resolution["records"]:
            continue
        path = root / f"summary_{accession}.json"
        response = client.fetch("esummary", [accession], path, json_response=True)
        resolution["records"].update(resolve_summary(json.loads(path.read_text()), [accession]))
        # A retry may replace an earlier empty summary, so keep its latest hash.
        resolution["responses"] = [r for r in resolution["responses"] if r["filename"] != path.name] + [response]
        write_json(resolution_file, resolution)
    records = resolution["records"]
    unresolved = sorted(set(accessions) - set(records))
    if unresolved:
        raise ValueError(f"NCBI could not resolve these accessions: {','.join(unresolved)}")
    fasta = root / "genomes.fna"
    complete_file = root / "complete.json"
    if complete_file.exists():
        complete = json.loads(complete_file.read_text())
        if complete["resolution_sha256"] != sha256(resolution_file) or complete["response"]["sha256"] != sha256(fasta):
            raise ValueError("Cached batch checksum mismatch")
        check_fasta(fasta, records)
        return complete
    # Versioned IDs and lengths are frozen above, including after an interruption.
    response = client.fetch("efetch", [records[a]["accession_version"] for a in accessions], fasta)
    checks = check_fasta(fasta, records)
    complete = {"response": response, "resolution_sha256": sha256(resolution_file), "sequences": checks}
    write_json(complete_file, complete)
    return complete


def finalize(root, fields, rows, batch_size, identity):
    combined = root / "genomes.fna.part"
    metadata = root / "metadata.tsv.part"
    ledger = root / "accessions.tsv.part"
    changed = []
    ledger_fields = ["inphared_accession", "accession_version", "length", "inphared_length", "sequence_sha256", "taxid", "retrieved_utc", "ncbi_updatedate"]
    with combined.open("wb") as output, metadata.open("w", newline="") as meta, ledger.open("w", newline="") as trace:
        added = ["INPHARED_Accession", "NCBI_Length", "NCBI_TaxID", "NCBI_Description", "Classification"]
        writer = csv.DictWriter(meta, fieldnames=fields + [f for f in added if f not in fields], delimiter="\t")
        writer.writeheader()
        audit = csv.DictWriter(trace, fieldnames=ledger_fields, delimiter="\t")
        audit.writeheader()
        for start in range(0, len(rows), batch_size):
            batch = root / "batches" / f"{start:06d}"
            resolved = json.loads((batch / "resolution.json").read_text())["records"]
            complete = json.loads((batch / "complete.json").read_text())
            sequences = dict(fasta_records(batch / "genomes.fna"))
            for row in rows[start:start + batch_size]:
                original = row["Accession"]
                record = resolved[original]
                accession = record["accession_version"]
                sequence = sequences[accession]
                output.write((f">{accession} {record['title']}\n" + "\n".join(sequence[i:i + 80] for i in range(0, len(sequence), 80)) + "\n").encode())
                updated = dict(row, Accession=accession, INPHARED_Accession=original,
                               NCBI_Length=record["length"], NCBI_TaxID=record["taxid"], NCBI_Description=record["title"])
                # Preserve source taxonomy; never derive the viral taxonomy from the host.
                if not updated.get("Classification"):
                    updated["Classification"] = "; ".join(row[r] for r in RANKS if row.get(r) and row[r].lower() not in {"unclassified", "unknown", "na", "n/a"}) or "Viruses"
                writer.writerow(updated)
                audit.writerow({"inphared_accession": original, "accession_version": accession,
                                "length": record["length"], "inphared_length": row["Genome Length (bp)"],
                                "sequence_sha256": complete["sequences"][accession]["sequence_sha256"],
                                "taxid": record["taxid"], "retrieved_utc": complete["response"]["retrieved_utc"],
                                "ncbi_updatedate": record["ncbi_updatedate"]})
                if record["length"] != int(row["Genome Length (bp)"]):
                    changed.append({"accession": original, "accession_version": accession,
                                    "metadata_length": int(row["Genome Length (bp)"]), "ncbi_length": record["length"]})
    files = {}
    for path in (combined, metadata, ledger):
        destination = path.with_suffix("")
        path.replace(destination)
        files[destination.name] = {"sha256": sha256(destination), "bytes": destination.stat().st_size}
    manifest = {**identity, "status": "complete", "finished_utc": now(), "records": len(rows),
                "official_inphared_sequence_identity": "unverified; independently acquired NCBI snapshot",
                "metadata_scope": "Preserved PhageBank fields; Accession is resolved NCBI accession.version; INPHARED_Accession keeps the original key",
                "length_differences": changed, "files": files,
                "batch_manifests": {str(p.relative_to(root)): sha256(p) for p in sorted((root / "batches").glob("*/complete.json"))},
                "acquisition_runs": {str(p.relative_to(root)): sha256(p) for p in sorted((root / "runs").glob("*")) if p.is_file()}}
    write_json(root / "manifest.json", manifest)
    return manifest


def run(args):
    fields, rows = read_metadata(args.metadata)
    args.outdir.mkdir(parents=True, exist_ok=True)
    with (args.outdir / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        identity = {"format": FORMAT, "label": args.label, "metadata_sha256": sha256(args.metadata),
                    "metadata_filename": args.metadata.name, "batch_size": args.batch_size,
                    "sequence_provider": "NCBI nuccore", "selection_records": len(rows),
                    "script_sha256": sha256(Path(__file__))}
        plan = args.outdir / "plan.json"
        if plan.exists():
            saved = json.loads(plan.read_text())
            for field in ("format", "label", "metadata_sha256", "batch_size", "selection_records"):
                if saved[field] != identity[field]:
                    raise ValueError(f"Cannot change snapshot identity on resume: {field}")
            identity = saved
        else:
            identity["started_utc"] = now()
            write_json(plan, identity)
            (args.outdir / "selection.tsv").write_bytes(args.metadata.read_bytes())
        if sha256(args.outdir / "selection.tsv") != identity["metadata_sha256"]:
            raise ValueError("Snapshot selection checksum mismatch")
        existing = args.outdir / "manifest.json"
        if existing.exists():
            manifest = json.loads(existing.read_text())
            for filename, details in manifest["files"].items():
                if sha256(args.outdir / filename) != details["sha256"]:
                    raise ValueError(f"Completed snapshot checksum mismatch: {filename}")
            print(f"Snapshot already complete and verified: {manifest['records']} records", flush=True)
            return
        runs = args.outdir / "runs"
        runs.mkdir(exist_ok=True)
        code = Path(__file__).read_bytes()
        code_hash = hashlib.sha256(code).hexdigest()
        (runs / f"downloader_{code_hash}.py").write_bytes(code)
        write_json(runs / (now().replace(":", "-") + ".json"),
                   {"started_utc": now(), "script_sha256": code_hash, "workers": getattr(args, "workers", 1)})
        (args.outdir / "batches").mkdir(exist_ok=True)
        client = Client(args.attempts, args.timeout)
        failures = []
        validated, processed = 0, 0

        def download_one(start):
            selected = [r["Accession"] for r in rows[start:start + args.batch_size]]
            try:
                batch_download(client, args.outdir / "batches" / f"{start:06d}", selected)
                return start, selected, None
            except (OSError, ValueError, KeyError, http.client.HTTPException) as exc:
                return start, selected, str(exc)

        with ThreadPoolExecutor(max_workers=getattr(args, "workers", 1)) as pool:
            futures = [pool.submit(download_one, start) for start in range(0, len(rows), args.batch_size)]
            for future in as_completed(futures):
                start, selected, error = future.result()
                processed += len(selected)
                if error:
                    failures.append({"batch": start, "accessions": selected, "error": error})
                    print(f"Batch {start} failed: {error}", file=sys.stderr, flush=True)
                else:
                    validated += len(selected)
                    print(f"Validated {validated}/{len(rows)}", flush=True)
                write_json(args.outdir / "progress.json", {"updated_utc": now(), "processed": processed, "validated": validated,
                                                           "total": len(rows), "failed_batches": failures})
        if failures:
            raise ValueError(f"Incomplete snapshot: {len(failures)} failed batches; rerun the same command to resume")
        manifest = finalize(args.outdir, fields, rows, args.batch_size, identity)
        print(f"COMPLETE: {manifest['records']} records; {len(manifest['length_differences'])} lengths differ from source metadata", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--outdir", type=Path, required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--batch-size", type=int, default=100, choices=range(1, 101), metavar="1..100")
    parser.add_argument("--attempts", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--workers", type=int, default=3, choices=range(1, 5), help="Concurrent batches; shared limit of 2.5 requests/second")
    args = parser.parse_args()
    if not args.label.strip() or args.attempts < 1 or args.timeout < 1:
        parser.error("A nonempty label and positive attempts/timeout are required")
    try:
        run(args)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
