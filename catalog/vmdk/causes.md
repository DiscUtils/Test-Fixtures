# Causes of damage in `vmdk`

## Write model
- Hosted sparse: tables (RGD, GTs, GD) are preallocated at creation; a write appends the grain, then sets the GTE in GT, then in RGT. qemu flushes once after both tables (qemu:block/vmdk.c:1557) and rewrites the CID on the first write of a session (qemu:block/vmdk.c:2182). VirtualBox issues GT and RGT writes together and sets uncleanShutdown while a disk is open for writing (virtualbox:src/VBox/Storage/VMDK.cpp:3397).
- No log and no checksum in hosted sparse, flat, stream or COWD: nothing is replayed. Nothing makes a change final except the GTE (or, for flat, the data write itself).
- Streams: grains appended; tables and footer at close (VirtualBox), header last (open-vmdk), or tables at the front filled in place (qemu).
- Closed writers (VMware: snapshot, rename, grow, shrink, defragment, COWD and seSparse allocation): write order unknown, so no key for an interruption of them.

| Key | Kind | Cause | Written | Not written | Source |
|---|---|---|---|---|---|
| `create-no-descriptor` | a | qemu creating a monolithicSparse file, stopped before the descriptor write | magic, header, RGD, GD | embedded descriptor text (its sectors are zero) | `qemu:block/vmdk.c:2257`, `qemu:block/vmdk.c:2682` |
| `create-tables` | a | qemu creating a sparse extent, stopped between header and grain directory writes | magic, header, file extended to overHead, possibly the RGD | GD (zero), descriptor | `qemu:block/vmdk.c:2257` |
| `grain-no-gte` | a | qemu or VirtualBox allocating a grain, stopped after the data | grain data at the end of the file | GTE in GT and RGT; CID | `qemu:block/vmdk.c:2161`, `virtualbox:src/VBox/Storage/VMDK.cpp:6658` |
| `gte-no-grain` | a | power loss with no flush between grain data and table update (qemu flushes only after both tables) | GTE in GT (and RGT) | grain data, or the file extension that holds it | `qemu:block/vmdk.c:1557`, `qemu:block/vmdk.c:2161` |
| `gt-ahead-of-rgt` | a | qemu stopped between the GT and the RGT write (data or zero GTE) | new GTE in GT | old GTE in RGT | `qemu:block/vmdk.c:1557` |
| `rgt-ahead-of-gt` | a | VirtualBox issues GT and RGT writes without a flush between; power loss keeps only the RGT one | new GTE in RGT | old GTE in GT | `virtualbox:src/VBox/Storage/VMDK.cpp:6543` |
| `cid-not-updated` | a | qemu stopped after data and tables, before the first CID rewrite of the session | data and GTEs | new CID in the descriptor | `qemu:block/vmdk.c:2161`, `qemu:block/vmdk.c:2182` |
| `convert-partial` | a | qemu-img convert to streamOptimized (or a qemu stream write) stopped before the end | header with real gdOffset, descriptor, GD and GTs at the front, some grains and their GTEs | later grains and GTEs; end-of-stream marker; last grain possibly cut | `qemu:block/vmdk.c:1865`, `qemu:block/vmdk.c:2205` |
| `stream-no-footer` | a | VirtualBox stream writer stopped before close | header with gdOffset GD_AT_END, descriptor, grain markers and grains, earlier GTs | last GT, GD, footer, end-of-stream marker | `virtualbox:src/VBox/Storage/VMDK.cpp:5728`, `virtualbox:src/VBox/Storage/VMDK.cpp:6096` |
| `stream-no-header` | a | open-vmdk vmdk-convert stopped before the final header write (also during grain reorder, which leaves a .reorder.tmp file) | grains; possibly tables and descriptor; sector 0 zero or with magic 'kdmv' | header with magic 'KDMV' | `open-vmdk:vmdk/sparse.c:796`, `open-vmdk:vmdk/sparse.c:1190`, `open-vmdk:vmdk/sparse.c:930` |
| `descriptor-stale-tail` | a | VirtualBox rewrites a separate descriptor file, then sets its size; stopped between | new text from offset 0 | the truncation: a tail of the longer old text stays | `virtualbox:src/VBox/Storage/VMDK.cpp:2675` |
| `lost-header` | b | a zeroed or stale sector 0 of a sparse extent | all other sectors | the KDMV header | `vmdk-spec Hosted Sparse Extent Header` |
| `lost-descriptor` | b | zeroed sectors of the embedded descriptor or of the descriptor file | extents | descriptor text, whole sectors | `vmdk-spec The Descriptor File` |
| `lost-gd` | b | a zeroed or stale sector of the grain directory | RGD, grain tables, grains | GD sector (128 entries) | `vmdk-spec Hosted Sparse Extent Metadata` |
| `lost-gt` | b | a zeroed or stale sector of a grain table | RGT, grains | GT sector (128 entries) | `vmdk-spec Hosted Sparse Extent Metadata` |
| `lost-redundant` | b | a zeroed or stale sector of the RGD or a redundant grain table | GD, GT, grains | the redundant sector | `vmdk-spec Hosted Sparse Extent Metadata`, `qemu:block/vmdk.c:954` |
| `lost-grain-marker` | b | a zeroed sector at a compressed grain | tables | grain marker or part of the compressed data | `vmdk-spec Stream-Optimized Compressed` |
| `lost-footer` | b | a zeroed footer, footer marker or end-of-stream sector | grains and tables | one of the last three sectors | `vmdk-spec Stream-Optimized Compressed` |
| `lost-stream-metadata` | b | a zeroed GT or GD marker or table sector inside a stream | grains | the marker or table sector | `vmdk-spec Stream-Optimized Compressed`, `virtualbox:src/VBox/Storage/VMDK.cpp:6022` |
| `lost-cowd-meta` | b | a zeroed or stale sector of a COWD header, GD or GT (no redundant copy) | data | header, GD or GT sector | `vmdk-spec ESXi Host Sparse Extents` |
| `extent-missing` | b | a file of the set is absent (partial copy, or a file renamed by hand) | descriptor and the other extents | one extent file | `vmdk-spec Layout Basics`, `vmdk-spec The Extents` |
| `extent-foreign` | b | an extent file of another disk stands under the named file (mixed copies) | descriptor | the matching extent; no identifier ties an extent to its descriptor | `vmdk-spec The Extents` |
| `parent-missing` | b | the parent is renamed or moved; parentFileNameHint is stale | child | the parent at the hinted path | `vmdk-spec The Header`, `qemu:block/vmdk.c:498` |
| `cut-grains` | c | a copy of a sparse extent ended early, behind the metadata | header, descriptor, tables, earlier grains | later grains; GTEs point past or across the end | `virtualbox:src/VBox/Storage/VMDK.cpp:2915`, `vmdk-spec Hosted Sparse Extent Metadata` |
| `cut-metadata` | c | a copy ended inside the metadata (shorter than overHead) | header, part of descriptor, GD or GT | the rest of the tables and all grains | `vmdk-spec Hosted Sparse Extent Header`, `qemu:block/vmdk.c:1071` |
| `cut-flat` | c | a copy of a flat extent ended early | leading sectors | the tail | `vmdk-spec The Extents` |
| `cut-descriptor` | c | a copy of a separate descriptor file ended early | leading lines | later extent lines and the disk database | `vmdk-spec The Descriptor File`, `vmdk-spec The Extents` |
| `cut-stream` | c | a copy or download of a stream ended early | header, descriptor, leading grains | later grains, tables at the end, footer, end-of-stream marker | `vmdk-spec Stream-Optimized Compressed` |
| `parent-changed` | d | the parent was written after the child was made (qemu, VMware: CID changes; VirtualBox: ddb.uuid) | new parent content and CID | the child's parentCID and unallocated grains stay | `vmdk-spec The Header`, `qemu:block/vmdk.c:406` |
| `ftp-text-mode` | e | a transfer in FTP text mode (no version named) | the file with line-end bytes rewritten | the binary content; the test bytes at offsets 73-76 show it | `vmdk-spec Hosted Sparse Extent Header`, `virtualbox:src/VBox/Storage/VMDK.cpp:2752` |
| `qemu-cid-nul` | e | qemu before 8.2.0, first write to a disk whose separate descriptor exceeds 10240 bytes (commit 9fb7b350ba) | a NUL at byte 10239 of the descriptor | the character it replaced | `qemu:block/vmdk.c:357` |
| `qemu-cid-rewrite` | e | qemu up to 11.2.0, CID rewrite on the first write of a session | CID, then the text from parentCID on; a separate descriptor ends in NUL bytes | lines that stood between CID and parentCID | `qemu:block/vmdk.c:357` |
| `qemu-desc-4096` | e | qemu before 2.0.0 creating a disk with many extents (commit af057fe740, buffer of 4096 bytes) | descriptor cut at the buffer size | later extent lines and the disk database | `qemu:block/vmdk.c:2682` |
| `qemu-parent-path` | e | qemu before 1.6.0 creating a child with a relative backing path (commit 8ed610a1c9) | a wrongly computed relative parentFileNameHint | the correct path | `qemu:block/vmdk.c:498` |
| `qemu-stream-overlap` | e | qemu 2.2.0 to before 2.4.0, compressed write longer than a grain (commit 5e82a31eb9) | the next grain placed inside the previous one | the tail of the previous compressed grain | `qemu:block/vmdk.c:1865` |
| `qemu-stream-subgrain` | e | qemu before 4.2.0, streamOptimized write that does not start on a grain (commit bedb8bb419) | compressed data at an offset inside the grain; GTE names the grain start | a marker at the GTE's sector | `qemu:block/vmdk.c:1865` |

## Second copies (d)
- RGD/RGT against GD/GT: keys `gt-ahead-of-rgt`, `rgt-ahead-of-gt`, `lost-redundant`, `lost-gd`, `lost-gt`.
- Footer header against the first header (stream): both written once; they differ by design in gdOffset; any other difference only by `lost-header` or `lost-footer`.
- parentCID against the parent's CID, and VirtualBox ddb.uuid.parent against the parent's ddb.uuid.image: `parent-changed`.
- Extent line size against header capacity; embedded descriptor in a split extent: no writer in the sources rewrites one of the two alone (`extent-foreign` only).
- COWD savedGeneration and parentGeneration: written by a closed program; no key.

## Marked states (valid, not damage)
- uncleanShutdown left set (hosted sparse byte 72; COWD offset 1648): a consistency check is due (vmdk-spec Hosted Sparse Extent Header; vmdk-spec ESXi Host Sparse Extents). VirtualBox sets it while open (virtualbox:src/VBox/Storage/VMDK.cpp:3397); a stopped session leaves it set together with any state above.
- COWD savedGeneration mismatch (vmdk-spec ESXi Host Sparse Extents).
- seSparse journal pending (replay_journal; qemu refuses it, qemu:block/vmdk.c:824).
- open-vmdk's 'kdmv' header is a temporary mark without a stated recovery: kept as `stream-no-header`.

## Operations that leave nothing, or no key
- qemu split and flat create: extents first, descriptor last (qemu:block/vmdk.c:2640, qemu:block/vmdk.c:2682); stopped before it, there is no disk to open through a descriptor.
- Zero write over a zero grain writes no table entry.
- Descriptor rewrite of the same length, torn: old and new text differ only in the CID (see `cid-not-updated`).
- qemu data-content bugs (commits b1649fae49, 0e69c54394, 4823cde58e, c336500df5) leave wrong payload in sound structures: nothing a reader can see; no key.
- Hand edits (BOM, CRLF, trailing spaces): no source names a program that leaves them; CRLF and spacing are reader leniencies, not damage.
- VirtualBox Diff writing parentCID ffffffff and no hint is a writer's form, not damage; left to enumeration.
