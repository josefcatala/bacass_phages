"""Read-level NanoPlot histograms for native MultiQC line plots."""

from collections import Counter
import csv
import fnmatch
import gzip
import math
from pathlib import Path

import numpy as np


RAW_SUFFIX = "-NanoPlot-data.tsv.gz"


def load_read_data(path):
    """Use NanoPlot's exported qualities, without recalculating Phred means."""
    def values():
        with gzip.open(path, "rt") as handle:
            reader = csv.DictReader(handle, delimiter="\t")
            if not reader.fieldnames or "lengths" not in reader.fieldnames:
                raise ValueError(f"{path}: missing NanoPlot lengths column")
            for number, row in enumerate(reader, 2):
                try:
                    length = float(row["lengths"])
                    quality = (row.get("quals") or "").strip()
                    quality = float(quality) if quality else math.nan
                except (TypeError, ValueError) as error:
                    raise ValueError(f"{path}: invalid read statistics on line {number}") from error
                if not math.isfinite(length) or length <= 0 or not length.is_integer():
                    raise ValueError(f"{path}: invalid read length on line {number}")
                if not math.isnan(quality) and (not math.isfinite(quality) or quality < 0):
                    raise ValueError(f"{path}: invalid read quality on line {number}")
                yield length
                yield quality

    data = np.fromiter(values(), dtype=float).reshape(-1, 2)
    if not len(data):
        return None

    def summary(vector):
        if not len(vector):
            return {"reads": 0}
        q1, median, q3 = np.quantile(vector, [0.25, 0.5, 0.75])
        return {"reads": len(vector), "min": float(vector.min()), "max": float(vector.max()),
                "q1": float(q1), "median": float(median), "q3": float(q3)}

    lengths = data[:, 0]
    qualities = data[:, 1][~np.isnan(data[:, 1])]
    lengths, length_counts = np.unique(lengths, return_counts=True)
    quality_bins, quality_counts = np.unique(np.floor(qualities), return_counts=True)
    return {
        "length": summary(data[:, 0]), "quality": summary(qualities),
        "length_counts": dict(zip(map(int, lengths), map(int, length_counts))),
        "quality_counts": dict(zip(map(int, quality_bins), map(int, quality_counts))),
    }


def length_bin_width(maximum, max_bins=100):
    """Choose one shared, readable interval width, with roughly <=100 bins."""
    target = max(1, maximum / max_bins)
    scale = 10 ** math.floor(math.log10(target))
    return next(int(multiplier * scale) for multiplier in (1, 2, 5, 10)
                if multiplier * scale >= target)


def histogram_percentages(counts, width, maximum, scale=1):
    """Include every observation and zero-count interval; weight reads equally."""
    bins = Counter()
    for value, count in counts.items():
        bins[int(value // width)] += count
    total = sum(bins.values())
    if not total:
        return {}
    return {(index + 0.5) * width / scale: 100 * bins[index] / total
            for index in range(max(2, int(maximum // width) + 1))}


def add_nanoplot_distributions():
    from multiqc.plots import linegraph
    from multiqc.utils import config, mqc_colour, report

    parent = next((module for module in report.modules_output if module.anchor == "nanostat"), None)
    if parent is None:
        return
    # MultiQC 1.19's general log scanner skips compressed files (and logs over
    # 50 MB). Register only NanoPlot's exact per-read export suffix from its
    # already discovered paths, preserving ignore rules and module path filters.
    report.files["nanostat/read_data"] = [
        {"fn": filename, "root": root}
        for filename, root in report.searchfiles
        if filename.endswith(RAW_SUFFIX)
        and not any(fnmatch.fnmatch(filename, pattern) for pattern in config.fn_ignore_files)
        and (Path(root) / filename).is_file()
    ]
    samples, seen = {}, set()
    for log in parent.find_log_files("nanostat/read_data", filecontents=False):
        path = Path(log["root"]) / log["fn"]
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        if not path.name.endswith(RAW_SUFFIX):
            raise ValueError(f"{path}: per-read NanoPlot data must have a sample prefix")
        sample = parent.clean_s_name(path.name[:-len(RAW_SUFFIX)], log)
        if not parent.ignore_samples({sample: True}):
            continue
        if sample in samples:
            raise ValueError(f"Duplicate NanoPlot per-read sample: {sample}")
        data = load_read_data(path)
        if data is not None:
            samples[sample] = data
            parent.add_data_source(log, s_name=sample, section="read_distributions")
    if not samples:
        return
    samples = dict(sorted(samples.items()))
    palette = mqc_colour.mqc_colour_scale("plot_defaults")
    colors = {sample: palette.get_colour(index, lighten=1) for index, sample in enumerate(samples)}
    parent.write_data_file({sample: {"length": data["length"], "quality": data["quality"]}
                            for sample, data in samples.items()}, "nanoplot_read_distributions")
    qualities = {sample: data for sample, data in samples.items() if data["quality"]["reads"]}
    if qualities:
        maximum = max(data["quality"]["max"] for data in qualities.values())
        parent.add_section(
            name="Read quality", anchor="nanoplot-read-quality",
            description="NanoPlot mean quality per read, grouped into 1-Phred intervals. "
                        "Each sample is normalized to its reads with available quality values; no reads are subsampled. "
                        "Points mark interval centers. These are the same reads used for the NanoStats summary, before trimming and Rasusa.",
            plot=linegraph.plot({sample: histogram_percentages(data["quality_counts"], 1, maximum)
                                 for sample, data in qualities.items()},
                                {"id": "nanoplot_read_quality", "title": "NanoPlot: Read quality distribution",
                                 "xlab": "Mean read quality (Phred)", "ylab": "% reads per 1-Phred interval",
                                 "xmin": 0, "ymin": 0, "colors": colors,
                                 "tt_label": "<b>{point.x:.1f} Phred</b>: {point.y:.2f}%"}),
        )
    maximum = max(data["length"]["max"] for data in samples.values())
    width = length_bin_width(maximum)
    scale, unit = (1000, "kb") if maximum >= 10000 else (1, "bp")
    parent.add_section(
        name="Read length", anchor="nanoplot-read-length",
        description=f"NanoPlot read lengths, grouped into shared {width:,}-bp intervals across all samples. "
                    "Each sample is normalized to its read count; all reads and the full length range are retained. "
                    "Points mark interval centers. Percentages count reads, not sequenced bases.",
        plot=linegraph.plot({sample: histogram_percentages(data["length_counts"], width, maximum, scale)
                             for sample, data in samples.items()},
                            {"id": "nanoplot_read_length", "title": "NanoPlot: Read length distribution",
                             "xlab": f"Read length ({unit})", "ylab": f"% reads per {width:,}-bp interval",
                             "xmin": 0, "ymin": 0, "colors": colors,
                             "tt_label": f"<b>{{point.x:.2f}} {unit}</b>: {{point.y:.2f}}%"}),
    )
