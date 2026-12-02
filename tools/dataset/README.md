# Dataset tooling

Place reusable dataset builders, manifest generators, inspection utilities and workload documentation here.

The lab builders for the NTFS and ReFS datasets are in [`tools/lab`](../lab/README.md), not here: the generators, the orchestrator that runs them on the lab VMs, and the dataset tools (`manifest` writes a provider's `manifest.json`, `archive-export`/`archive-expand` pack and unpack a dataset).

Provider-specific tooling can live in `refs/` and `ntfs/` subdirectories. Keep generated images under `dataset/`, not here. Document prerequisites, invocations, expected outputs and tested OS versions. Destructive disk preparation tools must operate on explicitly selected disposable test disks and verify disk identity before formatting.
