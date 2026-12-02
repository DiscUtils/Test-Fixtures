# NTFS dataset

This provider will host independently generated NTFS images, including the native Windows F19 experiments. Place the provider inventory at `dataset/ntfs/manifest.json` when fixtures are added.

Initial research collection: [mft-mirror](mft-mirror/README.md). Additional collections (journal replay, compression, sparse files, named streams, allocation, etc.) may be added as needed. Existing small NTFS fixtures in DiscUtils remain unchanged. No external NTFS tests are wired up by this scaffold.

Use unique image stems across this provider; preserve original snapshots as immutable inputs and test on copies.

The lab images at the top of this provider (`w2016-*`, `w2019-*`, `w2025-*`, `w2028pre-*`: the kitchen images and their cluster and file-record variants, dedup, and the cut-off `dirty*` images with their `-readback` manifests) come from the NTFS generator in [`tools/lab`](../../tools/lab/README.md), recipe `tools/lab/recipes/ntfs.json`. Rebuild one with `lab-orchestrator build --recipe ntfs --dest <dir> --only <stem>` and compare its manifest with the one here before replacing anything.
