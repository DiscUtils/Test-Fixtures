# Dataset tooling

Place reusable dataset builders, manifest generators, inspection utilities and workload documentation here. The generic DiscUtils loader refers to `Export-GoldenList.ps1` for inventory generation and `Expand-DatasetArchive.ps1` for unpacking datasets; those tools are not yet supplied in this repository. Preserve existing tool names and supporting files when contributing the ReFS lab builder.

Provider-specific tooling can live in `refs/` and `ntfs/` subdirectories. Keep generated images under `dataset/`, not here. Document prerequisites, invocations, expected outputs and tested OS versions. Destructive disk preparation tools must operate on explicitly selected disposable test disks and verify disk identity before formatting.
