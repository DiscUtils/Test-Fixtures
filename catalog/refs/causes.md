# Causes of damage for `refs`

Each key names one way a damaged volume comes to be, with its letter (a a write that stopped half-way, b a sector or block that is lost, zeroed or stale, c a copy that ends early, d a second copy that differs from the first). The write model: ReFS never writes a metadata page in place; a page goes to free clusters with its digest in the reference above it, and the checkpoint that names the new trees is written last, by turns in two slots. So an interrupted write leaves no half-written tree; what is left is a part lost after it was written, and the tail of the log.

| Key | Kind | Cause | Written | Not written | Source |
|---|---|---|---|---|---|
| `boot-sector-zeroed` | b | Sector 0 is lost while the copy in the last sector is whole | the copy in the last sector and every other sector | sector 0 | forefst:docs/structures/vbr.md:8 |
| `checkpoint-torn` | a | The write of the newest checkpoint stops after its first sector | the first sector of the newest checkpoint; the older checkpoint and everything it names | the other sectors of the newest checkpoint, which the storage gives back as zeros | forefst:docs/structures/chkp.md:144 |
| `compressed-unit-lost` | b | A sector of compressed data is lost | every other sector | one sector, which holds parts of two units and one whole unit | forefst:docs/concepts/compression.md:229 |
| `container-table-lost` | b | The page of one container table is lost while the other is whole | the second container table | the page of the first one | forefst:docs/structures/container_table.md:184 failover |
| `folder-page-lost` | b | A page of a folder without a copy is lost | every other page of the folder | one leaf page | forefst:docs/concepts/checksum_architecture.md:255 |
| `image-cut` | c | A copy of the volume ends early | every sector before the cut | every sector behind the cut | linux-refs:fs/refs/refs_vbr.c:261 |
| `log-record-torn` | a | The write of a 4 KiB log record stops half-way | the first half of the last record, every record before it | the second half of the last record | forefst:docs/structures/mlog.md:65 |
| `object-table-lost` | b | The root page of one object table is lost while the other is whole | the second object table | the root page of the first one | forefst:docs/structures/object_table.md:137 failover |
| `run-page-lost` | b | A page of runs without a copy is lost | every other page of the run table, the file's record | one page of runs | forefst:docs/structures/extent_descriptors.md:250 |
| `superblock-lost` | b | The cluster of the first superblock is lost while its two copies are whole | the copies 2 and 3 clusters before the end of the volume | the superblock at cluster 0x1E | forefst:docs/structures/supb.md:32 |
