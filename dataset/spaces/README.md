# Storage Spaces fixtures

Pools built by `spaces-fixture` ([`tools/lab`](../../tools/lab/README.md), design in [`tools/lab/docs/storage-spaces-fixtures.md`](../../tools/lab/docs/storage-spaces-fixtures.md)) for the read-only Storage Spaces reader.

A fixture is several images, plus `<name>.manifest.json`. The images are the pool's members, `<name>.d0.vhdx` … `<name>.dN.vhdx` (expandable VHDX), or `.raw` for the cut-off fixture. Every fixture is flat in this folder, as the reader's `SpacesDataset` expects. The manifest's `images` lists every member with its SHA-256; `pool`, `physicalDisks` (with `memberFile`) and `virtualDisks` (with their `extents`) are the MSFT_* CIM properties as Windows reported them before shutdown, with raw enum values.

Every virtual disk is filled from offset 0 to its `Size` with position-coded content (`content` in the manifest; `LabFixtures.Common/Content/PositionCoded.cs`): each 512-byte unit starts with `"SPFXUNIT"`, the seed, the space index (`spaceIndex`), its own byte offset and that offset's complement, followed by 60 xorshift64 words. A reader that maps an offset wrongly reads the offset it really reached.

### Baseline set, one per Windows release

Every VM builds the same three scenarios, so the config versions can be compared on identical layouts:
- `simple`: simple 1 column, 1 GiB, and simple 3 columns, 3 GiB.
- `mirror2`: two-way mirror, 2 columns, 2 GiB.
- `parity`: single parity, 3 columns, 2 GiB.

Each has 4 expandable 8 GB members, 0.1 to 1.2 GB each as files. Sizes are as Windows rounded them; the requests were 512 MiB/1536 MiB and 1 GiB.

| Fixtures | Built on | `spaceport.sys` | Pool `Version` | Logical sector |
|---|---|---|---|---|
| `win2012-{simple,mirror2,parity}` | Windows Server 2012, build 9200 | 6.2.9200.16384 | (no such property) | 512 |
| `win2012r2-{simple,mirror2,parity}` | Windows Server 2012 R2, build 9600 | 6.3.9600.20518 | 3 | **4096** (Windows' default there) |
| `win81x64-{simple,mirror2,parity}` | Windows 8.1, build 9600 | 6.3.9600.20518 | 3 | **4096** (Windows' default there) |
| `win2016-{simple,mirror2,parity}` | Windows Server 2016, build 14393 | 10.0.14393.4046 | 19 | 512 |
| `win2019-{simple,mirror2,parity}` | Windows Server 2019, build 17763 | 10.0.17763.1728 | 22 | 512 |
| `win10v2004x64-{simple,mirror2,parity}` | Windows 10 22H2, build 19045 | 10.0.19041.1 | 25 | 512 |
| `win2022dc-{simple,mirror2,parity}` | Windows Server 2022, build 20348 | 10.0.20348.4163 | 27 | 512 |
| `win11-{simple,mirror2,parity}` | Windows 11, build 26300 (the registry's ProductName says "Windows 10 Pro") | 10.0.26100.5074 | 29 | 512 |
| `win2025-{simple,mirror2,parity}` | Windows Server 2025, build 26100 | 10.0.26100.5074 | 29 | 512 |
| `win2028pre-{simple,mirror2,parity}` | Windows Server 2028 preview, build 29706 | 10.0.29706.1000 | 29 | 512 |

Windows 8.1, Server 2012 R2 and Server 2012 have no physical-extent API: there is neither `MSFT_VirtualDisk.GetPhysicalExtent` nor a `Get-PhysicalExtent` cmdlet. Their manifests therefore have empty `extents`, and a note says so. The parity space's automatic write-back cache (`WriteCacheSize`) varies by build:

| Builds | Parity write-back cache |
|---|---|
| Windows 10 2004, Server 2022, Windows 11, Server 2025, Server 2028 preview | 1 GiB |
| Windows 8.1, Server 2012 R2, 2016 and 2019 | 32 MiB |
| Server 2012 | none |

The parity space has 13 extents on 11, 2025 and 2028 preview, and 5 on 10 2004, 2016, 2019 and 2022.

The first 18 baselines (2016, 2019, 10 2004, 2022, 11 and 2028 preview) were built before `contentSeed` and `images[].physicalDiskUniqueId` existed. Their content seed is `content.seed`.

Shutdown is clean: spaces detached (`IsManualAttach`), pool set read-only, members released. `win2025-simple` was built before the manifest's `shutdown` field was added.

### WIN2025 variants

All variants were built on Windows Server 2025, build 26100: pool version 29, `spaceport.sys` 10.0.26100.5074. Every space passes its interleave explicitly (256 KiB unless stated). "Cache" is the space's `WriteCacheSize`. Members are expandable 8 GB VHDX unless stated; the sizes listed are the files' sizes.

| Fixture | Members | Spaces | What it covers |
|---|---|---|---|
| `win2025-multislab` | 4 (3.2–4.1 GB) | simple 2 columns 6 GiB; two-way mirror 2 columns 4 GiB | Several slabs per column. The simple space has 3 slabs per column at virtual offsets 0, 2 GiB and 4 GiB; the mirror has 2. |
| `win2025-parity2` | 7 (2.9–3.1 GB) | dual parity 7 columns 5 GiB; the same at a 64 KiB interleave | Dual parity (Q), 1 GiB cache each, 22 extents each |
| `win2025-mirror3` | 5 (0.2–1.2 GB) | three-way mirror 1 column 1 GiB | 3 copies on 5 members |
| `win2025-degraded` | 4 (1.2–3.7 GB) | two-way mirror 2 columns 2 GiB; single parity 3 columns 2 GiB | Column records (see the steps below) |
| `win2025-thin` | 4 (0.3–0.5 GB) | thin simple 2 columns 4 GiB; thin two-way mirror 2 columns 4 GiB | Thin provisioning. Only [0, 256 MiB) and [3 GiB, 3 GiB + 64 MiB) were written (`contentRanges`); 1 GiB of each space is allocated. |
| `win2025-sector4k` | 4 4K-native VHDX (2.2–3.2 GB) | simple 2 columns; two-way mirror 2 columns; single parity 3 columns; 2 GiB each | 4096-byte logical sectors on the members, the pool and the spaces |
| `win2025-tiered` | 4 (1.2–2.1 GB) | one tiered space of 3 GiB: an SSD tier (two-way mirror, 1 column, 1 GiB) on d0–d1 and an HDD tier (the same, 2 GiB) on d2–d3 | Tiers (`tiers`). The space has 34 extents and got a 1 GiB cache; its `ResiliencySettingName` is empty. |
| `win2025-dirtycache` | 4 fixed 7 GB, delivered as `.raw` | single parity 3 columns 2 GiB with a 1 GiB cache; two-way mirror 2 columns 2 GiB | Unclean shutdown (see below) |
| `win2025-interleave` | 4, 16 GB expandable (6.5–6.6 GB) | simple 2 columns at 16 KiB, 64 KiB and 16 MiB; two-way mirror 2 columns at the same three; single parity 3 columns at 64 KiB and 4 MiB; 2 GiB each | Interleaves: the smallest and largest accepted on 26100, plus 64 KiB. The default 256 KiB is in the other fixtures; dual parity at 64 KiB is in `parity2`. |

**`win2025-degraded`** was built in this order:
1. Both spaces were filled with seed 1.
2. The pool was set to `RetireMissingPhysicalDisks` Never.
3. Member d1 was detached from the live pool. d1 is delivered too and marked `removed`. By construction its columns hold seed 1, which is stale; this was not read back.
4. Both spaces were written again with seed 2, then shut down cleanly.

Both spaces report Degraded (`OperationalStatus` 3). The lost disk is listed in `physicalDisks` with `OperationalStatus` 13 (Lost Communication) and a new `UniqueId`, so it has no `memberFile`. `physicalDisksBeforeRemoval` maps it. A clean degraded read, with a member missing after a clean shutdown, needs no image of its own: leave a member out of any fixture.

**`win2025-dirtycache`** is an unclean shutdown, built in this order:
1. Both spaces were filled with seed 1 and read back.
2. [0, 128 MiB) and [512 MiB, 576 MiB) of each space were written with seed 2, write-through.
3. 14 s later, a VSS shadow copy of the VM's volume froze all four fixed .vhd members at once. The pool was online, the spaces attached, and the pool not read-only.

The members are the shadow's copies without the .vhd footer. After Windows' replay the `writesAfter` ranges hold seed 2 and everything else seed 1.

**The parity's write-back cache was still dirty.** A scan of the raw members for position-coded units showed:
- **Parity space:** all 192 MiB of the rewritten ranges still hold seed 1 in place. Their seed-2 data exists only as 384 MiB, which is two copies in the mirrored cache. A reader must apply the cache overlay to read seed 2 there.
- **Mirror space (the control):** no seed-1 units are left in those ranges, and seed 2 is in place on both copies. The mirror has no cache: an explicit 256 MiB cache on a mirror (1 or 2 columns) next to the parity space was refused on 4 members ("not sufficient eligible resources").

### Volumes on a space (WIN2028PRE)

Built on Windows Server 2028 preview, build 29706: pool version 29, `spaceport.sys` 10.0.29706.1000. Four expandable 8 GB members (0.7–1.8 GB as files), 256 KiB interleave.

| Fixture | Spaces | What it covers |
|---|---|---|
| `win2028pre-ntfs` | s1: simple 2 columns 2 GiB, position-coded; s2: two-way mirror 2 columns 4 GiB holding a volume; s3: single parity 3 columns 2 GiB holding a volume | GPT disks on a mirror and a parity space, each with one NTFS partition (Windows' default 4 KiB clusters) |
| `win2028pre-refs` | the same | The same with ReFS |

Windows rounded the requested sizes (s1 1 GiB, s2 3 GiB) up to whole slabs. The parity space got Windows' default 1 GiB write-back cache. Each volume space's GPT has the Microsoft reserved partition and one data partition at 16 MiB (4,277,141,504 bytes on s2, 2,130,640,896 on s3). Every volume holds the same files:

| Path | Length | Content |
|---|---|---|
| `readme.txt` | 32 | ASCII `Storage Spaces fixture volume.` and CR LF (resident in its NTFS file record) |
| `data\nested\æøå-unicode.txt` | 23 | UTF-8 `Navn med æ, ø og å.` and LF |
| `data\seeded-1m.bin` | 1 MiB | `new Random(1).NextBytes` |
| `data\seeded-300m.bin` | 300 MiB | `new Random(300)`, 300 calls of `NextBytes` on 1 MiB; it crosses interleaves, columns and slabs |

The space's `fileSystem` lists the partition (`MSFT_Partition`), the volume (`MSFT_Volume`) and every entry with its length and SHA-256. The space has no `contentSeed`, `contentLength` or `contentRanges`: it holds no position-coded content.

### Not produced

- **Extents on 8.1, 2012 R2 and 2012:** these builds have no physical-extent API, so their manifests have empty `extents`.
- **Dual parity on fewer than 7 members:** not tried. `parity2` uses 7 members and 7 columns, and the minimum member count was not probed.
- **4K members on older builds:** not built. 2012 R2 and 8.1 make 4096-byte pools by default anyway.
- **Mirror-plus-parity tiering:** not built. `tiered` uses mirror tiers on both media.
- **`dirtywrite` and `dirtyvdt`:** not built. There is no journal-only cut-off and no VDT scenario.
- **`readback`** (Windows' own replay of the cut-off members), **`kitchen`** and **`upgrade`:** not built.
- **Variants on VMs other than WIN2025:** not built, except the two volume fixtures on WIN2028PRE. Only the baseline set runs elsewhere.

### Manifest fields added for the variants

- `images[]`: `physicalDiskUniqueId`, `logicalSectorSize` (4K-native members), and `removed: true` (the member taken out in `degraded`).
- `virtualDisks[]`: `contentSeed`, plus either `contentLength` (filled 0..Size) or `contentRanges` (`[{offset, length}]`, thin spaces; the rest was never written and reads as zeros). Also `tiers` (tiered).
- `degraded`: `content.seed` is the seed of the final content and `content.initialSeed` the first fill's. `physicalDisksBeforeRemoval` and `virtualDisks[].extentsBeforeRemoval` hold the state before the member was removed.
- `ntfs` and `refs`: `virtualDisks[].fileSystem` (`fileSystem`, `partitionStyle`, `partition`, `volume`, `entries[]` with `path`, `directory`, `length`, `sha256`) on the space that holds a volume.
- `dirtycache`: `clean: false`, and `writesAfter` (`[{spaceIndex, offset, length, seed}]`, the ranges holding that seed once Windows has replayed the pool). Members are `.raw`.
