#!/usr/bin/env python3
"""Summarize zero-inclusive Mosdepth intervals and draw assembly coverage profiles."""

import argparse
import base64
import collections
import csv
import gzip
from html import escape
import json
import math
from pathlib import Path
import re


def read_lengths(path):
    lengths = {}
    for line in Path(path).read_text().splitlines():
        fields = line.split("\t")
        name, length = fields[0], int(fields[1])
        if name in lengths or length <= 0:
            raise ValueError(f"Invalid or duplicate FASTA index entry: {name}")
        lengths[name] = length
    if not lengths:
        raise ValueError("The FASTA index contains no contigs")
    return lengths


def read_intervals(path, lengths):
    """Fill missing spans with zero; reject overlapping or out-of-range BED rows."""
    intervals = {name: [] for name in lengths}
    with gzip.open(path, "rt") as handle:
        for line in handle:
            name, start, end, value = line.rstrip().split("\t")
            start, end, depth = int(start), int(end), int(value)
            if name not in lengths or not 0 <= start < end <= lengths[name] or depth < 0:
                raise ValueError(f"Invalid depth interval: {line.rstrip()}")
            rows = intervals[name]
            previous_end = rows[-1][1] if rows else 0
            if start < previous_end:
                raise ValueError(f"Overlapping or unsorted depth intervals: {name}")
            if start > previous_end:
                rows.append((previous_end, start, 0))
            rows.append((start, end, depth))
    for name, length in lengths.items():
        rows = intervals[name]
        end = rows[-1][1] if rows else 0
        if end < length:
            rows.append((end, length, 0))
    return intervals


def depth_histogram(rows):
    hist = collections.Counter()
    for start, end, depth in rows:
        hist[depth] += end - start
    return hist


def summarize(hist):
    length = sum(hist.values())
    mean = sum(depth * count for depth, count in hist.items()) / length
    # Population SD, evaluated around the mean to avoid cancellation.
    variance = sum(count * (depth - mean) ** 2 for depth, count in hist.items()) / length
    middle = ((length - 1) // 2, length // 2)
    medians, cumulative = [], 0
    for depth, count in sorted(hist.items()):
        medians.extend(depth for rank in middle if cumulative <= rank < cumulative + count)
        cumulative += count
    return {
        "length_bp": length,
        "mean_depth": mean,
        "median_depth": sum(medians) / 2,
        "min_depth": min(hist),
        "max_depth": max(hist),
        "std_depth": math.sqrt(variance),
        "breadth_percent": 100 * (length - hist.get(0, 0)) / length,
        "zero_coverage_bp": hist.get(0, 0),
    }


def mapping_counts(path):
    counts = {}
    for line in Path(path).read_text().splitlines():
        match = re.match(r"^(\d+) \+ (\d+) (.+)$", line)
        if match:
            key = match[3].split(" (")[0]
            counts[key] = int(match[1]) + int(match[2])
    # Require explicit primary categories: total alignment records can double count reads.
    if "primary" not in counts or "primary mapped" not in counts:
        raise ValueError("SAMtools flagstat lacks primary read counts; use the pinned SAMtools module")
    total, mapped = counts["primary"], counts["primary mapped"]
    return {
        "total_reads": total,
        "mapped_reads": mapped,
        "mapped_reads_percent": 100 * mapped / total if total else None,
    }


def window_intervals(rows, length, size):
    """Return exact base-weighted window means in zero-based half-open coordinates."""
    windows = []
    index = 0
    for start in range(0, length, size):
        end = min(start + size, length)
        while rows[index][1] <= start:
            index += 1
        current, total, zero = index, 0, 0
        while current < len(rows) and rows[current][0] < end:
            left, right, depth = rows[current]
            overlap = min(right, end) - max(left, start)
            total += overlap * depth
            if depth == 0:
                zero += overlap
            current += 1
        windows.append([start, end, total / (end - start), zero])
    return windows


def write_tsv(path, rows):
    with Path(path).open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)


def make_plot(path, metadata, contig, length, rows, windows, mean):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    scale, unit = (1000, "kb") if length >= 10000 else (1, "bp")
    # BED boundaries are plotted as base boundaries (0.5, 1.5, ...), so bases are 1-based.
    edges = [(windows[0][0] + 0.5) / scale] + [(x[1] + 0.5) / scale for x in windows]
    values = [x[2] for x in windows]
    with plt.rc_context({"font.size": 10, "svg.fonttype": "none", "axes.spines.top": False, "axes.spines.right": False}):
        fig, ax = plt.subplots(figsize=(11, 3.8), layout="constrained")
        ax.stairs(values, edges, fill=True, alpha=0.28, color="#0072B2", label="Window mean depth")
        ax.stairs(values, edges, color="#0072B2", linewidth=0.9)
        ax.axhline(mean, linestyle="--", linewidth=1.1, color="#D55E00", label=f"Contig mean: {mean:.2f}×")
        # Mark exact zero-depth spans even if window averaging hides a short uncovered gap.
        zero_spans = [(a, b) for a, b, depth in rows if depth == 0]
        if zero_spans:
            ax.broken_barh([((a + 0.5) / scale, (b - a) / scale) for a, b in zero_spans],
                           (0.0, 0.025), transform=ax.get_xaxis_transform(), facecolors="#CC79A7", label="Zero coverage")
        ax.set(xlim=(0.5 / scale, (length + 0.5) / scale), ylim=(0, max(1, max(values) * 1.15, mean * 1.15)),
               xlabel=f"Genomic position ({unit}; 1-based)", ylabel="Coverage depth (×)",
               title=f"{metadata['sample']} | {metadata['assembler']} | {metadata['polish']} | {metadata['technology']}\n"
                     f"{metadata['assembly_id']} | Contig: {contig}")
        ax.legend(loc="upper right", fontsize=8)
        for extension in ("png", "svg"):
            fig.savefig(f"{path}.{extension}", dpi=180)
        plt.close(fig)


def report(args):
    metadata = json.loads(base64.b64decode(args.metadata_base64))
    lengths = read_lengths(args.fai)
    intervals = read_intervals(args.depth, lengths)
    counts = mapping_counts(args.flagstat)
    for directory in ("statistics", "depth", "plots"):
        Path(directory).mkdir(exist_ok=True)
    identifier = metadata["id"]
    identity = {key: metadata[key] for key in ("sample", "assembly_id", "assembler", "polish", "technology", "coverage_read_source")}
    hist = collections.Counter()
    contigs, profiles, distributions = [], [], []
    with gzip.open(f"depth/{identifier}.windows.bed.gz", "wt") as window_file:
        window_file.write("#contig\tstart_0based\tend_exclusive\tmean_depth\tzero_coverage_bp\n")
        for ordinal, (contig, length) in enumerate(lengths.items(), 1):
            rows = intervals[contig]
            contig_hist = depth_histogram(rows)
            hist.update(contig_hist)
            summary = summarize(contig_hist)
            contigs.append(identity | {"contig": contig} | summary)
            distributions.extend({"contig": contig, "depth": depth, "positions": n} for depth, n in sorted(contig_hist.items()))
            windows = window_intervals(rows, length, args.window_size)
            for start, end, mean, zero in windows:
                window_file.write(f"{contig}\t{start}\t{end}\t{mean:.10g}\t{zero}\n")
            # Ordinal prevents unsafe contig names becoming paths; full name remains in the plot/table.
            plot = f"plots/{identifier}.contig_{ordinal:05d}"
            make_plot(plot, metadata, contig, length, rows, windows, summary["mean_depth"])
            # Bound data embedded in MultiQC independently of raw depth and external plots.
            display_size = max(args.window_size, math.ceil(length / 2000))
            display_windows = window_intervals(rows, length, display_size)
            profiles.append({"contig": contig, "length_bp": length, "mean_depth": summary["mean_depth"],
                             "display_window_bp": display_size, "windows": display_windows,
                             "zero_intervals": [[a, b] for a, b, depth in rows if depth == 0]})
    aggregate = identity | {"contigs": len(contigs)} | counts | summarize(hist)
    write_tsv(f"statistics/{identifier}.summary.tsv", [aggregate])
    write_tsv(f"statistics/{identifier}.contigs.tsv", contigs)
    # Scope is explicit: a real contig may itself be named "__assembly__".
    distributions = [{"scope": "contig"} | row for row in distributions]
    distributions.extend({"scope": "assembly", "contig": "", "depth": depth, "positions": n} for depth, n in sorted(hist.items()))
    write_tsv(f"statistics/{identifier}.depth_distribution.tsv", distributions)
    payload = {"metadata": metadata, "summary": aggregate, "contigs": contigs, "profiles": profiles,
               "alignment_policy": {"excluded_flags": 3844, "min_mapq": args.min_mapq,
                                    "paired_overlap_correction": True, "base_quality_filter": "none",
                                    "mapped_reads": "primary mapped / primary reads, all MAPQ, QC pass + fail; mates counted separately"},
               "plot_window_bp": args.window_size}
    Path(f"statistics/{identifier}.report.json").write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")


def custom_content(identifier, section, plot_type, data, **extra):
    return {"id": identifier, "parent_id": "genome_coverage", "parent_name": "ASSEMBLY QC: Coverage",
            "parent_description": "Processed reads mapped independently to each final assembly; Illumina and Nanopore remain separate.",
            "section_name": section, "plot_type": plot_type, "data": data} | extra


def embedded_profile_svg(metadata, profile):
    """A bounded SVG profile selectable in MultiQC 1.19 Custom Content HTML."""
    length, mean = profile["length_bp"], profile["mean_depth"]
    maximum = max(1, mean * 1.15, max(x[2] for x in profile["windows"]) * 1.15)
    left, top, width, height = 80, 65, 900, 210
    def x(position):
        return left + position / length * width
    def y(depth):
        return top + height - depth / maximum * height
    points = []
    for start, end, depth, _zero in profile["windows"]:
        points.extend([(x(start), y(depth)), (x(end), y(depth))])
    line = " ".join(f"{a:.3f},{b:.3f}" for a, b in points)
    title = escape(f"{metadata['sample']} | {metadata['assembler']} | {metadata['polish']} | {metadata['technology']}")
    subtitle = escape(f"{metadata['assembly_id']} | Contig: {profile['contig']}")
    elements = [f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{subtitle}" viewBox="0 0 1050 350" style="width:100%;max-width:1100px">',
                f'<title>{subtitle}</title><rect width="1050" height="350" fill="white"/>',
                f'<text x="80" y="22" font-size="16">{title}</text><text x="80" y="44" font-size="13">{subtitle}</text>',
                f'<path d="M {left} {top} V {top+height} H {left+width}" fill="none" stroke="#333"/>',
                f'<polyline points="{line}" fill="none" stroke="#0072B2" stroke-width="1.5"/>',
                f'<line x1="{left}" x2="{left+width}" y1="{y(mean):.3f}" y2="{y(mean):.3f}" stroke="#D55E00" stroke-dasharray="6 4"/>']
    for start, end in profile["zero_intervals"]:
        elements.append(f'<rect x="{x(start):.3f}" y="{top+height-5}" width="{(end-start)/length*width:.3f}" height="5" fill="#CC79A7"/>')
    for tick in range(5):
        depth = maximum * tick / 4
        elements.append(f'<text x="72" y="{y(depth)+4:.3f}" text-anchor="end" font-size="11">{depth:.1f}</text>')
    for tick in range(5):
        pos = length * tick / 4
        elements.append(f'<text x="{x(pos):.3f}" y="295" text-anchor="middle" font-size="11">{max(1, round(pos))}</text>')
    elements.extend(['<text x="530" y="320" text-anchor="middle" font-size="13">Genomic position (bp; 1-based)</text>',
                     '<text x="20" y="170" transform="rotate(-90 20 170)" text-anchor="middle" font-size="13">Coverage depth (×)</text>',
                     f'<text x="80" y="342" font-size="12">Blue: window mean | Dashed orange: contig mean {mean:.2f}× | Magenta: zero coverage</text></svg>'])
    return "".join(elements)


def profile_selector(profiles):
    """Three dependent selectors, scoped to the profiles embedded in this report."""
    assemblies = list(dict.fromkeys((meta["sample"], meta["assembly_id"]) for meta, _profile in profiles))
    assembly_ids = collections.Counter(assembly_id for _sample, assembly_id in assemblies)
    assembly_options = []
    for index, (sample, assembly_id) in enumerate(assemblies):
        label = f"{sample} | {assembly_id}" if assembly_ids[assembly_id] > 1 else assembly_id
        assembly_options.append(f'<option value="{index}">{escape(label)}</option>')

    first_meta = profiles[0][0]
    first_assembly = assemblies[0]
    technologies = list(dict.fromkeys(meta["technology"] for meta, _profile in profiles
                                     if (meta["sample"], meta["assembly_id"]) == first_assembly))
    technology_options = [f'<option value="{escape(technology)}">{escape(technology)}</option>'
                          for technology in technologies]
    contig_options, panels = [], []
    for index, (meta, profile) in enumerate(profiles):
        assembly = assemblies.index((meta["sample"], meta["assembly_id"]))
        if assembly == 0 and meta["technology"] == first_meta["technology"]:
            contig_options.append(f'<option value="{index}">{escape(profile["contig"])}</option>')
        visible = "block" if index == 0 else "none"
        panels.append(f'<div class="coverage-profile-panel" data-profile="{index}" data-assembly="{assembly}" '
                      f'data-technology="{escape(meta["technology"])}" data-contig="{escape(profile["contig"])}" '
                      f'style="display:{visible}">'
                      + embedded_profile_svg(meta, profile) + '</div>')

    # Inline events also work when MultiQC inserts Custom Content HTML. Rebuild
    # options from the scoped panels, preserving a selection only when valid.
    onchange = escape("""
        var root = this.closest('.coverage-profile-browser');
        var assembly = root.querySelector('[data-role=assembly]');
        var technology = root.querySelector('[data-role=technology]');
        var contig = root.querySelector('[data-role=contig]');
        var panels = Array.from(root.querySelectorAll('.coverage-profile-panel'));
        function fill(select, options) {
            var previous = select.value;
            select.options.length = 0;
            options.forEach(function(option) { select.add(new Option(option[1], option[0])); });
            if (options.some(function(option) { return option[0] === previous; })) select.value = previous;
        }
        var available = panels.filter(function(panel) { return panel.dataset.assembly === assembly.value; });
        var technologies = Array.from(new Set(available.map(function(panel) { return panel.dataset.technology; })));
        fill(technology, technologies.map(function(value) { return [value, value]; }));
        available = available.filter(function(panel) { return panel.dataset.technology === technology.value; });
        fill(contig, available.map(function(panel) { return [panel.dataset.profile, panel.dataset.contig]; }));
        panels.forEach(function(panel) { panel.style.display = panel.dataset.profile === contig.value ? 'block' : 'none'; });
    """.strip())
    controls = []
    for role, label, options in (("assembly", "Assembly", assembly_options),
                                 ("technology", "Technology", technology_options),
                                 ("contig", "Contig", contig_options)):
        controls.append(f'<label style="min-width:180px;max-width:100%">{label}: '
                        f'<select class="form-control" data-role="{role}" onchange="{onchange}">'
                        + ''.join(options) + '</select></label>')
    return ('<div class="coverage-profile-browser"><div style="display:flex;flex-wrap:wrap;gap:12px">'
            + ''.join(controls) + '</div>' + ''.join(panels) + '</div>')


def multiqc(args):
    reports = [json.loads(Path(path).read_text()) for path in args.reports]
    reports = sorted((x for x in reports if x), key=lambda x: (x["metadata"]["sample"], x["metadata"]["assembly_id"], x["metadata"]["technology"]))
    if not reports:
        return
    summaries, contigs = {}, {}
    for report_data in reports:
        meta = report_data["metadata"]
        label = f"{meta['assembly_id']} | {meta['technology']} [{meta['id'][-8:]}]"
        summaries[label] = report_data["summary"]
        for row in report_data["contigs"]:
            contigs[f"{label} :: {row['contig']}"] = row
    for name, section, data in [("summary", "Assembly comparison", summaries), ("contigs", "Contig statistics", contigs)]:
        content = custom_content(f"coverage_{name}", section, "table", data,
                                 description=("Pipeline summary using Mosdepth depth and SAMtools flagstat primary-read counts. "
                                              "Each final assembly and sequencing technology is evaluated independently. "
                                              "Depth statistics include uncovered bases; mapped reads and covered bases are distinct metrics."
                                              if name == "summary" else
                                              "Pipeline statistics for each final contig, calculated from Mosdepth intervals. "
                                              "Depth and breadth include uncovered bases and use the configured MAPQ and alignment-flag filters."),
                                 pconfig={"id": f"coverage_{name}_table", "title": section, "namespace": "Coverage"})
        Path(f"coverage_{name}_mqc.json").write_text(json.dumps(content, allow_nan=False) + "\n")
    # One selectable plot for all included profiles, never one report section per contig.
    profiles = []
    available = sum(len(x["profiles"]) for x in reports)
    for report_data in reports:
        for profile in report_data["profiles"]:
            if len(profiles) >= args.max_profiles:
                break
            profiles.append((report_data["metadata"], profile))
    if profiles:
        # MultiQC 1.19 Custom Content does not support a list of linegraph datasets.
        content = custom_content("coverage_profiles", "Genomic profiles", "html", profile_selector(profiles),
                                 description=f"Showing {len(profiles)} of {available} profiles, sorted by sample, assembly and technology. "
                                             f"HTML profile limit: {args.max_profiles}. This cap keeps the report size manageable. "
                                             "To change it, set `coverage_multiqc_max_profiles` in your parameters YAML "
                                             "(for example, `coverage_multiqc_max_profiles: 50`) or pass "
                                             "`--coverage_multiqc_max_profiles 50` when running the pipeline. "
                                             "The limit applies only to embedded profiles; all statistics and external plots are retained. "
                                             "Pipeline profiles from Mosdepth: select an assembly, an available technology and then a contig. "
                                             "All PNG/SVG profiles and exact zero-inclusive depth data are published separately. "
                                             "Window means are shown in blue; exact zero-depth spans are marked on the baseline.")
        Path("coverage_profiles_mqc.json").write_text(json.dumps(content, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    sub = commands.add_parser("report")
    for name in ("metadata-base64", "depth", "flagstat", "fai"):
        sub.add_argument(f"--{name}", required=True)
    sub.add_argument("--window-size", type=int, required=True)
    sub.add_argument("--min-mapq", type=int, required=True)
    sub.set_defaults(function=report)
    sub = commands.add_parser("multiqc")
    sub.add_argument("--reports", nargs="*", default=[])
    sub.add_argument("--max-profiles", type=int, required=True)
    sub.set_defaults(function=multiqc)
    args = parser.parse_args()
    if getattr(args, "window_size", 1) < 1 or getattr(args, "max_profiles", 0) < 0:
        parser.error("Window size must be positive and profile limit cannot be negative")
    args.function(args)


if __name__ == "__main__":
    main()
