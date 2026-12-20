#!/usr/bin/env python3
"""Convert CheckV 1.0.3 / Pharokka 1.9.1 tables to MultiQC 1.19 content."""

import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path
from urllib.parse import quote


FUNCTION_COUNTS = {
    "CDS": "CDS",
    "unknown function": "Unknown function",
    "tRNAs": "tRNAs",
    "tmRNAs": "tmRNAs",
    "CRISPRs": "CRISPRs",
    "VFDB_Virulence_Factors": "VFDB hits",
    "CARD_AMR_Genes": "CARD hits",
}

PARENT_SECTIONS = {
    "checkv": ("ASSEMBLY QC: CheckV", "Viral quality assessment of final assemblies with CheckV."),
    "pharokka": ("ANNOTATION: Pharokka", "Phage genome annotation of final assemblies with Pharokka."),
}


def read_tsv(path, required):
    with Path(path).open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        # Official module stubs create empty files; never invent metrics for them.
        if reader.fieldnames is None:
            return []
        missing = set(required) - set(reader.fieldnames)
        if missing:
            raise ValueError(f"{path}: missing columns: {', '.join(sorted(missing))}")
        return list(reader)


def number(value):
    if value is None or value.strip() in {"", "NA", "N/A", "None"}:
        return None
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError(f"Non-finite metric: {value}")
    return int(parsed) if parsed.is_integer() else parsed


def add_numbers(target, row, columns):
    for source, dest in columns.items():
        value = number(row.get(source))
        if value is not None:
            target[dest] = value


def add_contig(data, assembly, contig, metrics):
    # MultiQC cleans data keys as filenames; '/' would discard the assembly ID.
    key = f"{assembly} :: {contig}"
    if key in data:
        raise ValueError(f"Duplicate contig in assembly {assembly}: {contig}")
    data[key] = {"Assembly": assembly, "Contig": contig, **metrics}


def content(section_id, title, description, data, plot_type="table"):
    parent_id = section_id.split("_", 1)[0]
    parent_name, parent_description = PARENT_SECTIONS[parent_id]
    config = {"id": f"{section_id}_plot", "title": title}
    if plot_type == "table":
        config["col1_header"] = "Assembly :: contig"
    else:
        config.update({"ylab": "Count", "cpswitch": True})
    return {
        "id": section_id,
        "parent_id": parent_id,
        "parent_name": parent_name,
        "parent_description": parent_description,
        "section_name": {"checkv_quality": "Quality categories", "pharokka_functions": "CDS functions"}.get(section_id, "Contigs"),
        "description": description,
        "plot_type": plot_type,
        "pconfig": config,
        "data": data,
    }


def checkv_content(assembly, reports):
    if len(reports) != 1:
        raise ValueError("CheckV requires one quality_summary.tsv")
    rows = read_tsv(reports[0], ["contig_id", "contig_length", "checkv_quality", "completeness", "contamination"])
    if not rows:
        return []
    data, qualities = {}, Counter()
    for row in rows:
        metrics = {
            "CheckV quality": row["checkv_quality"],
            "MIUViG quality": row.get("miuvig_quality", ""),
            "Completeness method": row.get("completeness_method", ""),
            "Provirus": row.get("provirus", ""),
            "Warnings": row.get("warnings", ""),
        }
        add_numbers(metrics, row, {
            "contig_length": "Length (bp)", "proviral_length": "Proviral length (bp)",
            "gene_count": "Genes", "viral_genes": "Viral genes", "host_genes": "Host genes",
            "completeness": "Completeness (%)", "contamination": "Contamination (%)",
        })
        add_contig(data, assembly, row["contig_id"], metrics)
        qualities[row["checkv_quality"]] += 1
    return [
        content("checkv_contigs", "ASSEMBLY QC: CheckV — contigs",
                "CheckV quality, completeness and contamination for each assembly/contig. "
                "Missing estimates are left blank, not replaced with zero. "
                "Completeness describes the viral region for proviruses; see the method and warnings.", data),
        content("checkv_quality", "ASSEMBLY QC: CheckV — quality categories",
                "Number of contigs in each CheckV quality category per final assembly. "
                "This is not a mean genome completeness estimate.", {assembly: dict(qualities)}, "bargraph"),
    ]


def pharokka_content(assembly, reports):
    stats = [p for p in reports if p.name.endswith("_length_gc_cds_density.tsv")]
    functions = [p for p in reports if p.name.endswith("_cds_functions.tsv")]
    if len(stats) != 1 or len(functions) != 1 or len(reports) != 2:
        raise ValueError("Pharokka requires genome statistics and CDS functions tables")
    rows = read_tsv(stats[0], ["contig", "length", "gc_perc", "cds_coding_density"])
    annotations = read_tsv(functions[0], ["contig", "Description", "Count"])
    if not rows and not annotations:
        return []
    if not rows or not annotations:
        raise ValueError("Pharokka statistics and functions tables must both contain data")
    contigs = {row["contig"] for row in rows}
    counts, categories = {}, Counter()
    for row in annotations:
        contig, description = row["contig"], row["Description"]
        if contig not in contigs:
            raise ValueError(f"Pharokka functions refer to unknown contig: {contig}")
        count = number(row["Count"])
        if count is None or count < 0 or int(count) != count:
            raise ValueError(f"Invalid Pharokka function count: {row['Count']}")
        counts.setdefault(contig, {})
        if description in counts[contig]:
            raise ValueError(f"Duplicate Pharokka function: {contig} / {description}")
        counts[contig][description] = count
        if description not in FUNCTION_COUNTS or description == "unknown function":
            categories[description] += count
    data = {}
    for row in rows:
        contig = row["contig"]
        if contig not in counts:
            raise ValueError(f"No Pharokka function counts for contig: {contig}")
        metrics = {}
        add_numbers(metrics, row, {"length": "Length (bp)", "cds_coding_density": "Coding density (%)"})
        # Pharokka 1.9.1 writes gc_perc as a fraction, despite its column name.
        gc = number(row["gc_perc"])
        if gc is not None:
            metrics["GC (%)"] = round(gc * 100, 6)
        for description, label in FUNCTION_COUNTS.items():
            if description in counts[contig]:
                metrics[label] = counts[contig][description]
        add_contig(data, assembly, contig, metrics)
    return [
        content("pharokka_contigs", "ANNOTATION: Pharokka — contigs",
                "Genome statistics and annotation counts for each assembly/contig. "
                "GC is shown as a percentage. CARD/VFDB columns count annotation hits; "
                "they do not establish resistance or virulence phenotypes.", data),
        content("pharokka_functions", "ANNOTATION: Pharokka — CDS functions",
                "CDS functional category counts summed across contigs of each final assembly. "
                "RNA, CRISPR, CARD and VFDB counts are shown separately in the contig table.",
                {assembly: dict(categories)}, "bargraph"),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", choices=["checkv", "pharokka"], required=True)
    parser.add_argument("--assembly", required=True)
    parser.add_argument("--inputs", type=Path, nargs="+", required=True)
    parser.add_argument("--outdir", type=Path, default=Path("."))
    args = parser.parse_args()
    try:
        sections = (checkv_content if args.tool == "checkv" else pharokka_content)(args.assembly, args.inputs)
    except ValueError as exc:
        parser.error(str(exc))
    args.outdir.mkdir(parents=True, exist_ok=True)
    for section in sections:
        filename = f"{quote(args.assembly, safe='')}_{section['id']}_mqc.json"
        (args.outdir / filename).write_text(json.dumps(section, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
