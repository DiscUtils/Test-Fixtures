# ReFS dataset

Upload the existing ReFS lab dataset and its original manifests here, with the provider inventory at `dataset/refs/manifest.json`. This is the `refs` provider expected by [DiscUtils PR #100](https://github.com/LTRData/DiscUtils/pull/100), including its Windows Data Deduplication tests. Preserve the existing image stems, exact JSON sidecar names and manifest schema. Retaining the existing relative layout is preferred; the loader also supports subdirectories with unique basenames.

The tests at PR head `4c4f1af1c7894c1944f3db5f5ceab9ed431f7937` directly reference these image stems (not a complete inventory of the lab dataset):

| Group | Image stems |
|---|---|
| Basic | `fixture4k-none`, `fixture64k-none` |
| Compression | `fixture4k-lz4`, `fixture64k-lz4`, `fixture64k-zstd-1m` |
| Features | `fixture4k-devdrive`, `fixture4k-ea` |
| Replay | `fixture4k-dirty`, `fixture4k-dirtydata`, `fixture4k-dirtyextent`, `fixture4k-dirtystructure`, `fixture4k-dirtywrap` |
| Windows-version fixtures | `w2016-kitchen`, `w2022pre-plain-64k`, `w2025-kitchen` |
| Deduplication / integrity | `w2025-dedup`, `w2025-refsdedup-shared-lz4`, `w2028pre-xxh64-integrity` |

Retain associated `*.manifest.json` files and scenario sidecars, including `fixture4k-ea.ea.json`, `fixture4k-dirty.dirty.json`, `fixture4k-dirtydata.dirtydata.json`, `fixture4k-dirtyextent.dirtyextent.json`, `fixture4k-dirtywrap.dirtyextent.json` and `fixture4k-dirtystructure.dirtystructure.json`. The list above is derived from named test references; additional manifest-discovered images are welcome. Use the actual inventory from the contributor's dataset, not a reconstruction from this table.

The NTFS integration test using the ReFS Data Deduplication sample also resolves `w2025-dedup` here. Do not duplicate it under the NTFS provider.

The images and sidecars are built by the ReFS generator in [`tools/lab`](../../tools/lab/README.md), recipe `tools/lab/recipes/refs.json`: the `fixture*` stems are its fixture scenarios, the `w20xx-*` and `up-*` stems its lab scenarios; forefst's samples (the recipe's `samples`) cannot be rebuilt. Rebuild one with `lab-orchestrator build --recipe refs --dest <dir> --only <stem>` and compare its manifest with the one here before replacing anything. Git LFS is configured for disk images; JSON stays in normal Git.
