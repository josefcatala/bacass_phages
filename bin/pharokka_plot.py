#!/usr/bin/env python3
"""Run Pharokka's native renderer on display-only per-contig GenBank copies."""

import argparse
import base64
import csv
import copy
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shlex
import subprocess
import tempfile


def plotting_options(text):
    # These options control only native styling; input/output, overwrite and
    # file-loading flags are owned by this wrapper, not arbitrary shell text.
    valued = {"--title_size", "--label_size", "--interval", "--truncate"}
    switches = {"--remove_other_features_labels"}
    tokens = shlex.split(text)
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token in switches:
            index += 1
        elif token in valued and index + 1 < len(tokens):
            if int(tokens[index + 1]) <= 0:
                raise ValueError(f"{token} must be a positive integer")
            index += 2
        else:
            raise ValueError(f"Unsupported pharokka_plot_args option: {token}. Use the documented styling flags.")
    return tokens


def run(args):
    from Bio import SeqIO

    metadata = json.loads(base64.b64decode(args.metadata_base64))
    extra = plotting_options(base64.b64decode(args.extra_base64).decode())
    source = Path(args.genbank)
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    records = list(SeqIO.parse(source, "genbank"))
    if not records:
        raise ValueError("Pharokka Plot requires a non-empty annotated GenBank file")
    ids = [record.id for record in records]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate contig IDs in GenBank; refusing to merge or overwrite plots")
    output = Path("plots")
    output.mkdir()
    rows, commands = [], []
    with (output / "plotting.log").open("w") as log:
        for ordinal, record in enumerate(records, 1):
            identifier = record.id
            cds = [feature for feature in record.features if feature.type == "CDS"]
            row = {"ordinal": ordinal, "contig_id": identifier, "length_bp": len(record),
                   "input_topology": record.annotations.get("topology", "unspecified"),
                   "cds": len(cds), "status": "plotted", "reason": "", "png": "", "svg": ""}
            if not cds:
                row.update(status="skipped", reason="no CDS; native Pharokka renderer requires CDS")
                rows.append(row)
                log.write(f"Skipped contig {ordinal}: no CDS\n")
                continue
            for feature in cds:
                for field in ("phrog", "function", "product", "locus_tag"):
                    if not feature.qualifiers.get(field):
                        raise ValueError(f"Contig {identifier}: CDS lacks Pharokka qualifier '{field}'")
            # Native 1.9.1 quantile() fails without any eligible CDS labels;
            # --label_hypotheticals itself also leaves that list empty. Use its
            # label_ids interface to retain one truthful hypothetical label.
            fallback = not any(feature.qualifiers["product"][0] and not feature.qualifiers["product"][0].startswith(("hypothetical", "unknown")) for feature in cds)
            native_annotations = args.annotations
            name = f"contig_{ordinal:05d}"
            # Renderer uses record.id as a filename. Only the scratch copy gets
            # an ordinal ID: original IDs, sequences and coordinates are retained
            # in provenance and the source GenBank is never written.
            display_record = copy.deepcopy(record)
            display_record.id = name
            display_record.name = name
            title = f"{metadata['id']} | {identifier}\nTopology: {row['input_topology']}; circular layout"
            title = title.replace("$", "\\$")
            with tempfile.TemporaryDirectory(prefix="pharokka_plot_", dir=".") as temporary:
                scratch = Path(temporary)
                single = scratch / "input.gbk"
                native_output = scratch / "rendered"
                native_extra = list(extra)
                if '--title_size' not in native_extra:
                    native_extra += ['--title_size', '12']
                if fallback:
                    display_cds = next(feature for feature in display_record.features if feature.type == 'CDS')
                    display_cds.qualifiers['ID'] = ['plot_hypothetical_CDS']
                    force_labels = scratch / 'label_ids.txt'
                    force_labels.write_text('plot_hypothetical_CDS\n')
                    native_extra += ['--label_ids', str(force_labels)]
                SeqIO.write([display_record], single, "genbank")
                command = ["pharokka_multiplotter.py", "--genbank", str(single), "--outdir", str(native_output),
                           "--dpi", str(args.dpi), "--annotations", str(native_annotations), "--plot_title", title, *native_extra]
                subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT)
                for extension in ("png", "svg"):
                    rendered = native_output / f"{name}.{extension}"
                    if not rendered.is_file() or rendered.stat().st_size == 0:
                        raise ValueError(f"Native renderer did not produce {name}.{extension}")
                    rendered.rename(output / rendered.name)
                    row[extension] = rendered.name
            commands.append({"contig_id": identifier, "display_id": name, "dpi": args.dpi,
                             "annotations": native_annotations, "extra_args": extra,
                             "title_size": int(native_extra[native_extra.index('--title_size') + 1]),
                             "plot_title": title,
                             "forced_hypothetical_labels": 1 if fallback else 0,
                             "all_hypothetical_fallback": fallback})
            rows.append(row)
    if hashlib.sha256(source.read_bytes()).hexdigest() != source_hash:
        raise ValueError("Source GenBank changed during plotting")
    with (output / "contigs.tsv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)
    provenance = {"metadata": metadata, "source_sha256": source_hash, "source_unchanged": True,
                  "layout": "circular; not evidence of physical circularity", "reoriented": False,
                  "input_contigs": len(records), "plotted_contigs": len(commands), "contigs": rows,
                  "plotting": commands,
                  "software": {name: importlib.metadata.version(name) for name in ("pharokka", "pycirclize", "matplotlib", "biopython")}}
    (output / "provenance.json").write_text(json.dumps(provenance, indent=2, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--genbank", required=True)
    parser.add_argument("--metadata-base64", required=True)
    parser.add_argument("--extra-base64", default="")
    parser.add_argument("--dpi", type=int, required=True)
    parser.add_argument("--annotations", type=float, required=True)
    args = parser.parse_args()
    if args.dpi < 1 or not 0 <= args.annotations <= 1:
        parser.error("DPI must be positive and annotations must be between 0 and 1")
    run(args)


if __name__ == "__main__":
    main()
