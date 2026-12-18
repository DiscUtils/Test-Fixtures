# Dataset layout

This is the datasets folder DiscUtils reads: `DISCUTILS_DATASET` names the repository's checkout (its parent), and the tests read `dataset/<provider>` under it. Each lowercase provider directory (e.g. `refs`, `ntfs`) contains its inventory `manifest.json`, disk images, and JSON expected-result manifests or scenario sidecars. Images and JSON sidecars can be grouped in subdirectories; the current loader finds listed files by **unique, case-insensitive file name**. Image stems must also be unique within a provider.

The inventory format follows [Dataset.cs in DiscUtils PR #100](https://github.com/ldy985/DiscUtils/blob/4c4f1af1c7894c1944f3db5f5ceab9ed431f7937/Tests/LibraryTests/Dataset/Dataset.cs). Example (illustrative only; replace paths and lengths with actual values):

```json
{
  "files": [
    { "path": "example.vhdx", "length": 123456 },
    { "path": "example.manifest.json", "length": 789 }
  ]
}
```

Lengths are actual file sizes in bytes, not virtual disk capacities. Relative paths may use Windows backslashes (escaped in JSON); the loader normalizes them on other platforms. JSON sidecars are not treated as disk images. Do not list documentation, scripts or archives. List every image and required JSON sidecar. A listed but missing file is a test failure; an unlisted fixture may be skipped. A present provider directory without its inventory is treated as incomplete/broken, not absent. The initial scaffold deliberately has no fabricated inventories; populate them when uploading the real datasets. Until then, use a separate dataset root containing only populated provider folders when running dataset tests.

The ReFS opener supports .raw and .vhdx and other registered virtual disk formats. A per-image `<stem>.manifest.json` describes independently observed file content and metadata; scenario-specific JSON files retain their original names and schemas. See the [manifest reader](https://github.com/ldy985/DiscUtils/blob/4c4f1af1c7894c1944f3db5f5ceab9ed431f7937/Tests/LibraryTests/Dataset/DatasetManifest.cs).

Additional provenance fields or sidecar documents may be kept alongside fixtures without altering the test-required schema. Do not add non-image/non-JSON files to the inventory. Store larger experiment tooling under `tools/dataset/`.

The lab images of `ntfs` and `refs` (the `fixture*`, `up-*` and `w20xx-*` stems, whose `<stem>.manifest.json` records the OS build and driver version) are built by the generators in [`tools/lab`](../tools/lab/README.md) from the recipes `tools/lab/recipes/ntfs.json` and `refs.json`. The inventory is written with `lab-orchestrator manifest --path dataset/<provider>`; it lists every file but `unused\`, `logs\` and itself.

`spaces` holds Storage Spaces pools built by `spaces-fixture` in `tools/lab`: each fixture is several member images (`<name>.dN.vhdx`) and one `<name>.manifest.json`. See [spaces/README.md](spaces/README.md).
