# Test Fixtures

Large, reusable test datasets for LTRData projects, initially [DiscUtils](https://github.com/LTRData/DiscUtils). This repository keeps disk images, independent expected results, and reproducibility tools separate from the library source.

## Layout

- `dataset/refs/` — ReFS and Windows Data Deduplication fixtures for [DiscUtils PR #100](https://github.com/LTRData/DiscUtils/pull/100).
- `dataset/ntfs/` — NTFS fixtures, starting with the large-cluster MFT mirror investigation (F19).
- `tools/lab/` — the lab dataset tools (C#, .NET 11): the NTFS and ReFS image generators that run on Windows lab VMs, and `lab-orchestrator`, which builds whole recipes on the VMs over SSH and writes, packs and unpacks dataset inventories. See [tools/lab/README.md](tools/lab/README.md).
- `tools/dataset/` — other dataset tooling: the NTFS MFT-mirror (F19) workloads, inspector and acceptance kit.

The filesystem conformance corpus (feature catalogs, origin-built images and their manifests) is described in [DESIGN.md](DESIGN.md) and built with the skills in [.claude/skills/](.claude/skills/README.md), where "Phase 1" and the other phases are defined. A corpus fixture's manifest, readme and build log are in `images/<format>/`; its disk images and its view, tally and dump files are published zstd-compressed as release assets, not in Git or LFS.

**To test a reader with the conformance corpus, start with [docs/using-the-sets.md](docs/using-the-sets.md)**: what a fixture's files are, what a right reader does with each disk, and the test loop.

Each provider has its own `manifest.json` inventory (`lab-orchestrator manifest --path dataset/<provider>` writes it). See [dataset instructions](dataset/README.md) and [contribution guidance](CONTRIBUTING.md).

## Obtaining fixtures

Install Git LFS before cloning. Disk images are stored through LFS; manifests, scripts and documentation remain normal Git files.

```sh
git lfs install
git clone https://github.com/LTRData/Test-Fixtures.git
```

For optional/selective downloads, clone with LFS smudging disabled and run `git lfs pull --include="dataset/refs/**"` or select the NTFS paths instead. Ensure actual image files (not LFS pointers) are present before running tests.

The DiscUtils dataset loader (`Tests/LibraryTests/Dataset/Dataset.cs`) expects `DISCUTILS_DATASET` to point to the **root of this repository's checkout**, not to `dataset/` or a provider folder: it reads `$DISCUTILS_DATASET/dataset/<provider>`. For example, on Linux:

```sh
export DISCUTILS_DATASET=/path/to/Test-Fixtures
```

On PowerShell:

```powershell
$env:DISCUTILS_DATASET = 'C:\src\Test-Fixtures'
```

Without the variable, the DiscUtils tests look for `dataset/<provider>` in the DiscUtils checkout itself.

The current directories are initially scaffolding. Do not enable a provider in a test run until its real manifest and all selected fixture files are present. Pin a commit or release when reproducing test results. Existing small fixtures in DiscUtils are not moved by this setup.

Only purpose-built or otherwise redistributable test data is accepted. Do not upload personal data, credentials, production disk images or proprietary material without permission.
