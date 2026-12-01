# NTFS dataset

This provider will host independently generated NTFS images, including the native Windows F19 experiments. Place the provider inventory at `dataset/ntfs/manifest.json` when fixtures are added.

Initial research collection: [mft-mirror](mft-mirror/README.md). Additional collections (journal replay, compression, sparse files, named streams, allocation, etc.) may be added as needed. Existing small NTFS fixtures in DiscUtils remain unchanged. No external NTFS tests are wired up by this scaffold.

Use unique image stems across this provider; preserve original snapshots as immutable inputs and test on copies.
