# Pharokka genome maps

Optional visualization of the **original Pharokka GenBank**, using the existing
Pharokka 1.9.1 container. It does not rerun gene calling, access a database,
change an assembly or reorient sequences. Each annotated contig gets native
PNG and SVG maps, PHROG functional colors, strand arrows, GC content/skew and
the native legend. This is separate from coverage profiles and Phold.

## Parameters

```yaml
skip_annotation: false
annotation_tool: pharokka
# Keep your existing pharokka_db configuration.
pharokka_plot: true
pharokka_plot_dpi: 300
pharokka_plot_annotations: 1.0
pharokka_plot_args: "--label_size 8 --truncate 25"
```

Plotting is disabled by default (`pharokka_plot: false`). With `skip_annotation:
true`, plotting and Pharokka database preparation are both omitted. Enabling
plotting with a different annotation tool produces an explicit parameter error.
The label fraction must be 0–1 and DPI must be positive. PNG DPI defaults to 300;
SVG is vector output. The same pinned annotation container/Conda environment is
reused, including the repository's existing PHANOTATE pin.
Title size defaults to 12 points to keep the assembly/contig and topology labels
clear of the native legends; it can be overridden with `--title_size`.

Supported extra styling flags: `--title_size`, `--label_size`, `--interval`,
`--truncate` (positive integers) and `--remove_other_features_labels`.
Input/output paths, title, overwrite flags, label files, DPI and label fraction
are controlled by the module. Arguments are parsed and passed as a subprocess
argument list, never evaluated as shell commands.

## Outputs and identity

```text
annotation/plots/pharokka/ASSEMBLY_ID/
├── contig_00001.png
├── contig_00001.svg
├── contig_00002.png
├── contig_00002.svg
├── contigs.tsv
├── provenance.json
└── plotting.log
```

Assembly IDs preserve sample, assembler and optional polishing suffix. Contig
ordinals avoid path separators and filename collisions from contig names.
`contigs.tsv` maps each ordinal to its original ID, length, input topology,
CDS count, status and output filenames. `provenance.json` records metadata,
source GenBank SHA-256, software versions and effective plotting options.

The native multiplotter is invoked once per contig on an isolated scratch
GenBank copy. Only its display identifier is replaced by the ordinal, because
Pharokka uses that identifier as a filename. Sequence, feature coordinates and
original annotation files remain unchanged. Figure titles retain the assembly
and original contig IDs and state the input topology. Source hashes are checked
before and after plotting. Native logs and versions are retained; Pharokka's
version is included in Software Versions. Original annotation outputs continue
to be published separately.

## Native renderer limitations

- **A circular layout is not evidence that the phage genome is circular.**
  Linear contigs are visualized with the same layout, explicitly labeled linear.
  The input coordinates/orientation are preserved; no terminase reorientation
  output is substituted for the original GenBank.
- Records without CDS are listed as `skipped` in `contigs.tsv`. The native
  renderer requires CDS and fails otherwise. No hypothetical genes or empty
  image files are invented. An assembly consisting entirely of these records
  therefore publishes the manifest/log without PNG/SVG outputs.
- Pharokka 1.9.1's renderer fails when all eligible label lengths are empty.
  Its `--label_hypotheticals` flag also encounters this issue in the inspected
  container. For all-hypothetical/unknown CDS, the wrapper uses the native
  `--label_ids` interface to force **one truthful hypothetical label**, leaving
  functional annotations intact. This is recorded as a fallback in provenance,
  including when the requested label fraction is zero. The broken direct
  `--label_hypotheticals` flag is not accepted as an extra option in this version.
- An empty GenBank, duplicate contig IDs, or CDS lacking the Pharokka-specific
  `phrog`, `function`, `product` or `locus_tag` qualifiers produce explicit
  errors. Arbitrary external GenBank annotations are not claimed to be supported.
- Label placement and thinning follow Pharokka's native algorithm. Crowded
  maps can be adjusted with the supported styling parameters. No PDF output
  or automatic insertion of all genome maps into MultiQC is added here.

## Example

Add the YAML options above to your existing parameters file, then run:

```bash
/home/egbiosca/Software/Nextflow_26.10.8/nextflow \
  run /home/jfcatala/Proyectos/bacass_phages \
  -profile singularity \
  -c "$PWD/bacass-recursos.config" \
  -params-file "$PWD/bacass-params-pharokka-kmerfinder.yaml" \
  --input "$PWD/test_20250409_bacass_lon.tsv" \
  --assembly_type long --assembler unicycler \
  --outdir "$PWD/resultados_pharokka_plot" \
  -work-dir "$PWD/work_pharokka_plot"
```

For a compatible previous run, `-resume` with its original work directory can
reuse completed annotation tasks; the new plotting tasks then consume their
GenBank outputs. Source code, parameters and cache availability determine
whether reuse is possible.

See the [development audit and validation record](development/pharokka_plot.md).
Native plotting reference: [Pharokka documentation](https://pharokka.readthedocs.io/en/latest/plotting/).
