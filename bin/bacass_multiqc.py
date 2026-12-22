#!/usr/bin/env python3
"""Run pinned MultiQC with native and custom coverage sections in one module."""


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

    plugin_hooks.hook_functions.setdefault("after_modules", []).append(group_coverage_sections)
    run_multiqc()


if __name__ == "__main__":
    main()
