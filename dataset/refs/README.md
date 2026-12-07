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

The images and sidecars are built by the ReFS generator in [`tools/lab`](../../tools/lab/README.md), recipe `tools/lab/recipes/refs.json`: the `fixture*` stems are its fixture scenarios, the `w20xx-*` and `up-*` stems its lab scenarios. forefst's samples (the recipe's `samples`) are third-party images that the generator cannot build; see [Third-party images](#third-party-images). Rebuild one with `lab-orchestrator build --recipe refs --dest <dir> --only <stem>` and compare its manifest with the one here before replacing anything. Git LFS is configured for disk images; JSON stays in normal Git.

## Third-party images

These four images are not ours. They come from the sample images of the forefst project by Baptiste Bonnet ([@xbqt](https://github.com/xbqt)), <https://github.com/xbqt/forefst>, documented at <https://xbpt.gitlab.io/forefst/>:

| Image | Original image |
|---|---|
| `win11refs2tsnapshots.vhdx` | `win11refs2tsnapshots.raw` |
| `win11refs2tspecials.vhdx` | `win11refs2tspecials.raw` |
| `win11refstestmftecmd.vhdx` | `win11refstestmftecmd.raw` |
| `wininsiderrefs8gtest2.vhdx` | `wininsiderrefs8gtest2.raw` |

The originals have since been published by the author as **Bonnet, B. "ReFS test disk images (raw)", v1, Zenodo, 2026. DOI: [10.5281/zenodo.24747110](https://doi.org/10.5281/zenodo.24747110)**. The record is licensed under [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). Third-party files inside the images, if any, keep their own terms. Please cite the DOI when you use these images.

**Changes:** the files here are not the original images. Each `.vhdx` is a partial extract of the original sparse raw image. It holds only the 1 MiB blocks the DiscUtils tests read; the rest of the volume is left out. The extracts are stored as VHDX. The `<stem>.json` sidecar of each image records its source file name, source length and modification time, the block size and number of blocks kept, and the length and SHA-256 of the extract. The extracts were made from the samples as distributed by the forefst repository before the Zenodo publication; they have not been compared byte for byte with the Zenodo copies. Neither the author nor the forefst project endorses this dataset or DiscUtils.
