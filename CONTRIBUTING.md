# Contributing fixtures

Use a normal branch and pull request. Install Git LFS before adding any disk images, and verify that `git lfs ls-files` lists the binary files. Use lowercase file extensions for the LFS patterns. Keep images uncompressed at the dataset level when consumed directly by DiscUtils; compressed transport archives must be unpacked before testing. Prefer compact dynamic, standalone VHDX images or appropriately sized raw images. Do not rely on an external differencing parent.

Provide reproducible provenance and expected results from an independent implementation where possible (e.g. the native Windows driver). Include the generator or workload, OS and tool versions, observed volume geometry, workload stage, clean/dirty status, and SHA-256 of the uploaded image. Keep manifests and tools in ordinary Git. Do not list README files, scripts or transport archives as images in the provider inventory.

Only upload synthetic or otherwise redistributable contents. Inspect the complete image, including deleted data, free space and metadata, for sensitive information before publishing. Use dedicated disposable test environments and synthetic accounts/data. Document any third-party origin and redistribution terms; do not assume permission for images sourced from others.

Keep existing fixture names and contents stable; publish changed fixtures under distinct names and update the provider inventory in the same contribution. Keep the provider manifest consistent with files actually available. Large datasets can consume Git LFS storage and bandwidth; coordinate unusually large additions with the maintainer. Tests should open fixtures read-only or operate on a private copy.

The structure is intentionally extensible to other file systems and disk formats. No automatic download or CI policy is established yet.
