#!/usr/bin/env python3
"""Run MultiQC with reference-aware QUAST selection and grouped coverage plots."""

from pathlib import Path


COVERAGE_SECTIONS = {
    "mosdepth-cumcoverage-dist": (
        "Cumulative depth",
        "Mosdepth: percentage of bases in the final assembly covered by at least the indicated depth. "
        "Depth includes zero-coverage positions and uses the configured MAPQ and alignment-flag filters.",
    ),
    "mosdepth-coverage-per-contig-id": (
        "Mean contig depth",
        "Mosdepth: mean coverage depth of each final contig, including uncovered positions.",
    ),
    "samtools-stats-alignment": (
        "Mapped reads",
        "SAMtools stats: mapped reads, reads mapped with MAPQ 0 and unmapped reads against each final assembly. "
        "These alignment counts do not use the depth filters; custom coverage tables report primary reads.",
    ),
    "coverage_profiles": ("Genomic profiles", None),
    "coverage_contigs": ("Contig statistics", None),
    "coverage_summary": ("Assembly comparison", None),
}


def prioritize_reference_quast_reports():
    """Let native QUAST parsing finish with the reference report for each assembly."""
    from multiqc.utils import report

    files = report.files.get("quast", [])
    if not files:
        return

    def priority(log):
        path = Path(log["root"]) / log["fn"]
        with path.open() as handle:
            has_reference = any(line.split("\t", 1)[0] in ("Reference length", "Genome fraction (%)")
                                for line in handle)
        return has_reference, str(path)

    # MultiQC 1.19 replaces an assembly's entire row on every report. Read all
    # reference-free reports first, so each selected reference wins regardless
    # of discovery order. Assemblies without a reference retain their basic QC.
    report.files["quast"] = sorted(files, key=priority)


def group_coverage_sections():
    """Move rendered native sections without reparsing data or rebuilding plots."""
    from multiqc.modules.base_module import BaseMultiqcModule
    from multiqc.utils import report

    modules = report.modules_output
    parent = next((module for module in modules if module.anchor == "genome_coverage"), None)
    native = [module for module in modules if module.anchor in ("mosdepth", "Samtools")]
    if parent is None:
        if not any(section["anchor"] in COVERAGE_SECTIONS for module in native for section in module.sections):
            return
        parent = BaseMultiqcModule(
            name="ASSEMBLY QC: Coverage", anchor="genome_coverage",
            info="Processed reads mapped independently to each final assembly; Illumina and Nanopore remain separate.",
        )
        modules.insert(min(modules.index(module) for module in native), parent)

    for module in native:
        moved = [section for section in module.sections if section["anchor"] in COVERAGE_SECTIONS]
        parent.sections.extend(moved)
        module.sections = [section for section in module.sections if section not in moved]
        # Retain native software citations when their standalone headings disappear.
        parent.doi.extend(doi for doi in module.doi if doi not in parent.doi)
        if not module.sections:
            modules.remove(module)

    for section in parent.sections:
        if section["anchor"] in COVERAGE_SECTIONS:
            section["name"], description = COVERAGE_SECTIONS[section["anchor"]]
            if description:
                section["description"] = f"<p>{description}</p>"
    order = {anchor: index for index, anchor in enumerate(COVERAGE_SECTIONS)}
    parent.sections.sort(key=lambda section: order.get(section["anchor"], len(order)))


def main():
    from multiqc.__main__ import run_multiqc
    from multiqc.utils import plugin_hooks
    from nanoplot_distributions import add_nanoplot_distributions

    plugin_hooks.hook_functions.setdefault("before_modules", []).append(prioritize_reference_quast_reports)
    plugin_hooks.hook_functions.setdefault("after_modules", []).append(group_coverage_sections)
    plugin_hooks.hook_functions.setdefault("after_modules", []).append(add_nanoplot_distributions)
    run_multiqc()


if __name__ == "__main__":
    main()
