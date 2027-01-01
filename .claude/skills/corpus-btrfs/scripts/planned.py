"""The plan of the images that are no broken form of an edit (breaks*.py): which image holds which cases, how it is made, and by which facts the tally knows each case. make-designs.py writes fixture-plan.* from it, and the rules stand in the catalog's tally-rules.tsv.

A line `@slug | how` starts an image; `needs: ...` in the how names what is not at hand. A line `ID rule` is a case of it; the facts are written without `btrfs:`. Imported, not run."""
import re

TEXT = r"""
@btrfs-val-files-plain | mkfs.btrfs defaults on 256M; one tree of files per case, synced in steps
BTRFS-VAL-CSUM-001 super.csum_type=0 & ext.regular & !sum.none
BTRFS-VAL-CSUM-006 sum.before & !sum.at_start & ext.regular=1
BTRFS-VAL-CSUM-008 csum.items>=1 & sum.none & inode.flags~nodatasum
BTRFS-VAL-CSUM-009 sum.at_start & ext.regular=1 & on.moved
BTRFS-VAL-DIR-001 dir.entries=3 & dir.unordered
BTRFS-VAL-DIR-002 name.bytes>=5 & inode.type=file & name.index>=2
BTRFS-VAL-DIR-003 name.shared_item=3
BTRFS-VAL-DIR-004 inode.type=dir & dir.entries=0 & inode.size=0
BTRFS-VAL-DIR-005 dir.gaps>=1 & dir.entries=3
BTRFS-VAL-DIR-006 inode.type=socket & name.bytes>=1
BTRFS-VAL-DIR-008 name.bytes=255
BTRFS-VAL-DIR-009 name.non_utf8 & !name.control
BTRFS-VAL-DIR-010 name.case_twin & name.bytes>=1
BTRFS-VAL-DIR-011 dir.subdirs>=3 & inode.nlink=1
BTRFS-VAL-EXTENT-001 ext.inline & ext.inline_ram=100 & inode.size=100
BTRFS-VAL-EXTENT-004 ext.regular>=1 & ext.moved>=1 & !comp.extents & ext.leaves=1
BTRFS-VAL-EXTENT-005 ext.regular>=4 & ext.scattered
BTRFS-VAL-EXTENT-006 ext.stale>=1 & ext.past_size>=1
BTRFS-VAL-EXTENT-007 ext.stale=1 & ext.prealloc=1 & !ext.regular & inode.size>0
BTRFS-VAL-EXTENT-008 ext.part_written>=1 & ext.stale>=1
BTRFS-VAL-EXTENT-010 ext.gaps>=1 & ext.gap_first & !ext.holes
BTRFS-VAL-EXTENT-011 ext.part>=1 & ext.less>=1
BTRFS-VAL-INODE-001 inode.uid>65535 & inode.gid>65535 & inode.nlink=2 & inode.perm=0640
BTRFS-VAL-INODE-002 inode.perm=7777 & inode.type=file
BTRFS-VAL-INODE-003 inode.nbytes_is=less & ext.gaps>=1 & ext.regular>=1
BTRFS-VAL-INODE-004 time.differ & time.mtime=1100000000
BTRFS-VAL-INODE-005 time.after_2106>=1
BTRFS-VAL-INODE-006 time.before_1970>=1
BTRFS-VAL-INODE-010 inode.flags~immutable
BTRFS-VAL-INODE-013 inode.type=char & inode.major>255 & inode.minor>255
BTRFS-VAL-LINK-001 link.depth>=15 & inode.type=file
BTRFS-VAL-LINK-002 link.per_item>=3 & link.parents=1 & !link.ext
BTRFS-VAL-LINK-003 link.parents>=2 & link.per_item=1
BTRFS-VAL-LINK-004 link.per_item>=2 & link.ext>=1 & link.parents=1
BTRFS-VAL-LINK-005 link.ext_shared>=2 & link.ext_parents>=2
BTRFS-VAL-LINK-006 link.ext_only & link.ext>=1
BTRFS-VAL-RAID-002 chunk.profiles.metadata~dup & raid.stripes.dup~2
BTRFS-VAL-SUPER-002 backup.filled=4 & backup.older=3 & backup.newest=1 | backup.filled=4 & backup.older=3 & backup.newest=2
BTRFS-VAL-SUBVOL-001 !roots.subvolumes & roots.internal>=5
BTRFS-VAL-SYMLINK-001 sym.bytes>=1 & !sym.nul & !sym.compressed
BTRFS-VAL-SYMLINK-005 sym.non_utf8 & sym.multibyte
BTRFS-VAL-SYMLINK-006 sym.loop
BTRFS-VAL-TREE-001 tree.levels.fs>=1
BTRFS-VAL-TREE-007 tree.old_child>=1 & tree.generations>=2
BTRFS-VAL-XATTR-001 xattr.count=1 & xattr.names~user.color
BTRFS-VAL-XATTR-003 xattr.shared=2
BTRFS-VAL-XATTR-004 xattr.empty>=1 & xattr.nul>=1
BTRFS-VAL-XATTR-006 xattr.name_bytes=255 & xattr.multibyte>=1
BTRFS-VAL-XATTR-008 xattr.acl & xattr.acl_named
BTRFS-VAL-XATTR-009 xattr.non_utf8>=1

@btrfs-val-one-file | mkfs.btrfs defaults on 128M, one inline file
BTRFS-VAL-TREE-002 tree.levels.fs=0 & ext.inline & inode.size=5
BTRFS-VAL-TREE-003 tree.stale_space>=1

@btrfs-val-large-items | mkfs.btrfs -L with a Latin-1 byte on 256M; mounted with max_inline=4095
BTRFS-VAL-EXTENT-002 ext.inline_ram=4095 & !comp.inline
BTRFS-VAL-SUPER-008 super.label_non_utf8
BTRFS-VAL-SYMLINK-003 sym.bytes=4095
BTRFS-VAL-XATTR-002 xattr.leaves>=2 & xattr.count>=50
BTRFS-VAL-XATTR-005 xattr.full_item

@btrfs-val-compressed-kinds | mkfs.btrfs -L <60 bytes> on 256M, label changed by the driver; compress-force remounted per algorithm
BTRFS-VAL-COMPRESS-001 comp.zlib>=1 & comp.tail>=1
BTRFS-VAL-COMPRESS-002 comp.lzo>=1 & comp.lzo_crossing>=1
BTRFS-VAL-COMPRESS-003 comp.lzo_padded>=1
BTRFS-VAL-COMPRESS-004 comp.zstd>=1 & comp.tail>=1
BTRFS-VAL-COMPRESS-005 comp.extents>=2
BTRFS-VAL-COMPRESS-006 comp.part>=1 & comp.unordered>=1
BTRFS-VAL-COMPRESS-008 comp.inline=zlib | comp.inline=lzo | comp.inline=zstd
BTRFS-VAL-COMPRESS-010 comp.no_saving>=1
BTRFS-VAL-COMPRESS-011 comp.lzo_long>=4097
BTRFS-VAL-INODE-011 inode.compress_differs
BTRFS-VAL-SUPER-005 super.label_bytes>=1 & super.label_tail & !super.label_non_utf8

@btrfs-val-rootdir-lzo | mkfs.btrfs --rootdir --compress lzo on 128M, small files only
BTRFS-VAL-COMPRESS-009 comp.inline=lzo & comp.no_flag
BTRFS-VAL-SYMLINK-002 sym.nul

@btrfs-val-compress-012 | mkfs.btrfs --rootdir --compress zlib on 128M
BTRFS-VAL-COMPRESS-012 comp.longer>=1 & comp.zlib>=1

@btrfs-val-holes-explicit | mkfs.btrfs -O ^no-holes on 128M
BTRFS-VAL-EXTENT-009 ext.holes>=1 & !ext.gaps
BTRFS-VAL-EXTENT-014 ext.hole_offset>=1

@btrfs-val-csum-002 | mkfs.btrfs --csum xxhash on 128M
BTRFS-VAL-CSUM-002 super.csum_type=1 & sum.at_start

@btrfs-val-csum-003 | mkfs.btrfs --csum sha256 on 128M
BTRFS-VAL-CSUM-003 super.csum_type=2 & sum.at_start

@btrfs-val-csum-004 | mkfs.btrfs --csum blake2 on 128M
BTRFS-VAL-CSUM-004 super.csum_type=3 & sum.at_start

@btrfs-val-nodes-4k | mkfs.btrfs -n 4096 on 256M; a folder and a file of many leaves
BTRFS-VAL-CSUM-007 sum.split>=2 & sum.split_leaves
BTRFS-VAL-TREE-005 dir.leaves>=100 & dir.nodes>=2
BTRFS-VAL-TREE-006 ext.next_leaf>=1
BTRFS-VAL-TREE-015 tree.levels.fs>=2

@btrfs-val-forms-edited | the files of btrfs-val-files-plain in small, then fields that no driver writes: names, times, flags, numbers, extents
BTRFS-VAL-COMPRESS-007 comp.short>=1
BTRFS-VAL-CSUM-005 tree.csum_tail>=1 & super.csum_tail
BTRFS-VAL-DIR-007 name.encrypted
BTRFS-VAL-DIR-012 name.index>4294967296
BTRFS-VAL-EXTENT-003 ext.inline_short>=1 & !ext.regular
BTRFS-VAL-EXTENT-012 ext.ram_less>=1
BTRFS-VAL-INODE-007 time.wrapped>=1
BTRFS-VAL-INODE-008 time.nsec_over>=1
BTRFS-VAL-INODE-009 inode.id>4294967296
BTRFS-VAL-INODE-012 inode.flags_upper=0x2
BTRFS-VAL-SYMLINK-004 sym.compressed
BTRFS-VAL-TREE-009 tree.unknown_type>=1

@btrfs-val-inode-015 | a file, then the inode -12 without a name
BTRFS-VAL-INODE-015 vol.free_ino>=1

@btrfs-val-super-edited | mkfs.btrfs -b 200M on 256M, simple files; then unknown compat bits, super flags, an odd total_bytes, another device item copy, boot code in front, device statistics
BTRFS-VAL-SUPER-006 super.compat_ro~bit63
BTRFS-VAL-SUPER-007 super.flags~error & super.flags~metadump_v2
BTRFS-VAL-SUPER-004 dev.smaller>=1
BTRFS-VAL-SUPER-010 super.unaligned_total
BTRFS-VAL-SUPER-011 super.boot_code

@btrfs-dmg-device-021 | mkfs.btrfs defaults on 256M, a file in the last chunk, then the image cut to 160M
BTRFS-DMG-DEVICE-021 check.broken~BTRFS-DMG-DEVICE-021

@btrfs-dmg-super-001 | two commits, the primary super block then set back to the older one
BTRFS-DMG-SUPER-001 copy.newer>=1

@btrfs-val-super-003 | mkfs.btrfs -s 65536 --rootdir --compress lzo; needs: a kernel with 64 KiB pages and Btrfs for the Linux view (arm64)
BTRFS-VAL-SUPER-003 super.sectorsize=65536 & super.nodesize=65536

@btrfs-val-mixed-small | mkfs.btrfs -O mixed-bg on 32M
BTRFS-VAL-CHUNK-006 chunk.mixed>=1 & super.incompat~mixed_groups
BTRFS-VAL-SUPER-009 copy.there=0

@btrfs-val-balanced-high | mkfs.btrfs defaults on 512M; balance until every chunk lies above the device's size
BTRFS-VAL-CHUNK-001 array.entries=1 & array.root_entry=0 & chunk.beyond
BTRFS-VAL-CHUNK-004 chunk.beyond & chunk.gaps>=1
BTRFS-VAL-TREE-008 tree.reloc_flag>=1

@btrfs-val-chunk-005 | mkfs.btrfs 4.14 -m single -d single: its first chunk lies at byte 0
BTRFS-VAL-CHUNK-005 chunk.low_stripes>=1

@btrfs-val-tree-010 | mkfs.ext4 on 1G, then btrfs-convert 4.1 -N 16384
BTRFS-VAL-TREE-010 tree.unaligned>=1
BTRFS-VAL-SUBVOL-019 roots.subvolumes>=1 & !uuid.items

@btrfs-val-extent-013 | mkfs.ext4 on 8G, sparse, then btrfs-convert
BTRFS-VAL-EXTENT-013 ext.identity>=1 & ext.moved>=1 & inode.size>4294967296

@btrfs-val-chunk-010 | mkfs.btrfs defaults on a sparse 15T device
BTRFS-VAL-CHUNK-010 chunk.highest>17592186044416 & chunk.top_stripe>4294967296

@btrfs-val-chunk-002 | mkfs.btrfs -m raid1 -d raid1 on two devices; one mounted degraded and its system chunk balanced to single
BTRFS-VAL-CHUNK-002 array.entries>=2 & array.root_entry>=1 & array.stripe_counts~1 & array.stripe_counts~2

@btrfs-val-chunk-003 | mkfs.btrfs -n 4096 -m raid1 -d single on 30 devices of 128M; needs: a look at how many disks the VM takes
BTRFS-VAL-CHUNK-003 chunk.level>=1 & chunk.leaves>=2

@btrfs-val-chunk-011 | mkfs.btrfs -m raid0 -d single on 58 devices of 128M; needs: a look at how many disks the VM takes
BTRFS-VAL-CHUNK-011 array.bytes>=1900 & array.stripe_counts~58

@btrfs-val-chunk-007 | mkfs.btrfs -m raid1 -d single on two devices, one data chunk converted to raid0
BTRFS-VAL-CHUNK-007 chunk.many_profiles>=1

@btrfs-val-raid1-files | mkfs.btrfs -m raid1 -d raid1 on two devices of 256M
BTRFS-VAL-RAID-005 on.profile~raid1 & on.devices~2

@btrfs-val-raid-001 | mkfs.btrfs -m single -d single on two devices of 256M
BTRFS-VAL-RAID-001 raid.single_devices>=2 & on.profile~single

@btrfs-val-raid0-files | mkfs.btrfs -m raid0 -d raid0 on five devices of 256M
BTRFS-VAL-RAID-003 on.profile~raid0 & on.columns>=2 & on.rows>=2
BTRFS-VAL-CHUNK-009 chunk.unaligned>=1
BTRFS-VAL-DEVICE-001 dev.count=5 & dev.images=5 & chunk.profiles.data~raid0

@btrfs-val-raid0-one | mkfs.btrfs -m single -d raid0 on one device of 256M
BTRFS-VAL-RAID-004 on.layout~raid0x1
BTRFS-VAL-CHUNK-008 chunk.sub_stripes~0 & !chunk.profiles.metadata~dup

@btrfs-val-raid-006 | mkfs.btrfs -m raid1 -d raid1 on three devices of 256M
BTRFS-VAL-RAID-006 raid.pairs>=2 & dev.count=3

@btrfs-val-raid-007 | mkfs.btrfs -m raid1c4 -d raid1c3 on four devices of 256M
BTRFS-VAL-RAID-007 on.profile~raid1c3 & super.incompat~raid1c34

@btrfs-val-raid-008 | mkfs.btrfs -m raid10 -d raid10 on four devices of 256M
BTRFS-VAL-RAID-008 on.profile~raid10 & on.stripes~4 & on.columns=2

@btrfs-val-raid-009 | mkfs.btrfs -m raid5 -d raid5 on three devices of 256M
BTRFS-VAL-RAID-009 on.profile~raid5 & on.stripes~3 & on.rows>=3

@btrfs-val-raid-010 | mkfs.btrfs -m raid6 -d raid6 on four devices of 256M
BTRFS-VAL-RAID-010 on.profile~raid6 & on.stripes~4 & on.rows>=4

@btrfs-val-raid-011 | mkfs.btrfs -m raid1 -d raid5 on three devices of 1G and one of 192M, filled until chunks have three stripes
BTRFS-VAL-RAID-011 raid.stripes.raid5~3 & raid.stripes.raid5~4

@btrfs-dmg-raid-012 | the raid1 volume; the first copy of one sector and the second of another overwritten, and one copy of a tree block
BTRFS-DMG-RAID-012 raid.no_whole_copy & raid.bad.raid1>=2 | raid.no_whole_copy & raid.bad.raid1c3>=2

@btrfs-dmg-raid-013 | mkfs.btrfs -m raid1c3 -d raid1c3 on three devices; two copies of one sector and of a tree block overwritten, and the third of the next sector
BTRFS-DMG-RAID-013 raid.no_whole_copy & raid.bad.raid1>=2 | raid.no_whole_copy & raid.bad.raid1c3>=2

@btrfs-dmg-raid-014 | mkfs.btrfs -m raid5 -d raid5 on four devices; one sector in each of two data columns of one full stripe, in different sector rows, and one tree block overwritten
BTRFS-DMG-RAID-014 raid.bad.raid5>=3 & raid.bad_blocks.raid5>=1 & raid.bad_columns.raid5=1 & raid.bad_units.raid5>=2

@btrfs-dmg-raid-015 | mkfs.btrfs -m raid6 -d raid6 on four devices; both data columns of one row overwritten
BTRFS-DMG-RAID-015 raid.bad.raid6>=2 & raid.bad_columns.raid6=2

@btrfs-val-raid-016 | the raid1 volume without its first device
BTRFS-VAL-RAID-016 raid.missing.raid1=1 & !raid.lost

@btrfs-val-raid-017 | the raid10 volume without one device of each pair
BTRFS-VAL-RAID-017 raid.missing_pairs>=2 & !raid.lost

@btrfs-val-raid-018 | the raid5 volume without one device
BTRFS-VAL-RAID-018 raid.missing.raid5=1 & raid.missing_data>=1 & !raid.lost

@btrfs-val-raid6-missing | the raid6 volume without two devices
BTRFS-VAL-RAID-019 raid.missing.raid6=2 & raid.missing_data>=1 & !raid.lost

@btrfs-val-raid6-three-missing | the raid6 volume of three devices with one of them left
BTRFS-VAL-RAID-019 raid.missing.raid6=2 & raid.missing_data>=1 & !raid.lost

@btrfs-val-raid-021 | the raid6 volume without one device
BTRFS-VAL-RAID-021 raid.missing.raid6=1 & raid.missing_data=1 & !raid.lost

@btrfs-dmg-raid-020 | mkfs.btrfs -m raid1 -d raid0 on two devices, without the second
BTRFS-DMG-RAID-020 raid.lost>=1 & raid.missing.raid0>=1

@btrfs-val-device-002 | raid1 on three devices; one removed, one added, one removed
BTRFS-VAL-DEVICE-002 dev.count=2 & dev.ids~4 & !dev.ids~1

@btrfs-val-device-003 | raid1 on devices of 512M and 256M, the first shrunk
BTRFS-VAL-DEVICE-003 dev.smaller>=1 & dev.count=2

@btrfs-val-device-004 | raid1 on two devices; an older copy of the first with the newer second
BTRFS-VAL-DEVICE-004 dev.stale>=1 & dev.stale_first & dev.stale_leaf>=1

@btrfs-val-device-005 | raid1 on two devices; both members and an older copy of the second
BTRFS-VAL-DEVICE-005 dev.duplicate>=2 & dev.count=2

@btrfs-val-device-006 | one volume copied, a file more in each
BTRFS-VAL-DEVICE-006 dev.clone>=2

@btrfs-val-device-007 | raid1 on three devices; one removed, its older image beside the rest
BTRFS-VAL-DEVICE-007 dev.stray>=1

@btrfs-val-device-008 | raid1 on two devices, then btrfstune -m
BTRFS-VAL-DEVICE-008 super.metadata_uuid & dev.count=2

@btrfs-val-device-010 | mkfs.btrfs defaults on 256M, btrfstune -S 1
BTRFS-VAL-DEVICE-010 super.flags~seeding & dev.count=1

@btrfs-val-device-011 | the seed volume with a device added
BTRFS-VAL-DEVICE-011 dev.seeds=1 & dev.seed_devices=1 & !dev.seed_missing

@btrfs-val-sprout-chain | a seed of two devices, a sprout of it made a seed, and a device added to that
BTRFS-VAL-DEVICE-012 dev.seeds>=2
BTRFS-VAL-DEVICE-013 dev.seeds>=1 & dev.seed_devices>=2

@btrfs-dmg-device-014 | the sprout without its seed
BTRFS-DMG-DEVICE-014 dev.seed_missing>=1

@btrfs-val-device-015 | one device replaced by another
BTRFS-VAL-DEVICE-015 dev.replace=finished

@btrfs-val-device-016 | mkfs.btrfs -m raid1 -d raid0 on two devices of 512M; a replace of the first stopped by a crash
BTRFS-VAL-DEVICE-016 dev.replace_target & !dev.missing

@btrfs-dmg-device-017 | the same without the source
BTRFS-DMG-DEVICE-017 dev.replace_target & dev.replace_source_missing

@btrfs-val-device-018 | the same without the target
BTRFS-VAL-DEVICE-018 dev.replace=started & !dev.replace_target & !dev.missing | dev.replace=suspended & !dev.replace_target & !dev.missing

@btrfs-val-device-019 | raid1 on three devices; the third removed while absent, its number given again
BTRFS-VAL-DEVICE-019 dev.reused_id>=1

@btrfs-val-dir-021 | a folder size of 0 written into a volume of mkfs.btrfs
BTRFS-VAL-DIR-021 inode.type=dir & inode.size=0 & dir.entries>=1

@btrfs-dmg-device-022 | num_devices 2 written into a volume of one device
BTRFS-DMG-DEVICE-022 super.num_devices=2 & dev.count=1

@btrfs-val-device-020 | a device added and never used, then left out
BTRFS-VAL-DEVICE-020 dev.missing_empty>=1 & !raid.lost

@btrfs-val-subvolumes-nested | mkfs.btrfs defaults on 256M; subvolumes and snapshots, nested, moved, deleted, received twice, one the default
BTRFS-VAL-SUBVOL-002 sub.id>=256 & name.bytes>=1
BTRFS-VAL-SUBVOL-003 inode.twin_id & inode.type=file
BTRFS-VAL-SUBVOL-004 sub.template & sub.id>=256 & inode.perm=0700
BTRFS-VAL-SUBVOL-005 sub.depth>=2 & sub.in_folder
BTRFS-VAL-SUBVOL-007 sub.foreign_blocks>=1
BTRFS-VAL-SUBVOL-008 stub.why=no-ref
BTRFS-VAL-SUBVOL-009 stub.why=other-name
BTRFS-VAL-SUBVOL-014 sub.snapshot & sub.source_gone & !sub.received
BTRFS-VAL-SUBVOL-016 roots.default>=256 & super.incompat~default_subvol
BTRFS-VAL-TREE-004 tree.high_ids>=1
BTRFS-VAL-XATTR-007 xattr.count>=1 & inode.type=symlink
BTRFS-VAL-SUBVOL-015 sub.received & sub.no_stime & sub.shared_received

@btrfs-val-subvolumes-edited | mkfs.btrfs defaults on 256M; a subvolume deleted and a file unlinked while open, then a crash; then the root items of older kernels and no default entry
BTRFS-VAL-SUBVOL-012 sub.short
BTRFS-VAL-SUBVOL-017 roots.no_default
BTRFS-VAL-SUBVOL-018 roots.deleted>=1 & roots.orphans>=1 & sub.dead_flag & !sub.no_init
BTRFS-VAL-INODE-014 vol.orphan_inodes>=1

@btrfs-val-verity-files | mkfs.btrfs defaults on 128M; one file with verity, one whose verity was not finished
BTRFS-VAL-VERITY-001 verity.flag & verity.items>=3
BTRFS-VAL-VERITY-002 verity.items>=1 & !verity.flag & verity.orphan

@btrfs-val-shared-extents | mkfs.btrfs defaults on 256M; one extent named a hundred times, a snapshot, a block group in pieces
BTRFS-VAL-SPACE-002 space.free_bitmaps>=1 & super.compat_ro~free_space_tree & super.compat_ro~free_space_tree_valid

@btrfs-val-space-003 | mkfs.btrfs -O ^block-group-tree,^free-space-tree,^skinny-metadata on 256M
BTRFS-VAL-SPACE-003 space.v1>=1 & space.v1_valid

@btrfs-val-space-004 | mkfs.btrfs defaults on 256M; full quotas with groups of two levels and a limit
BTRFS-VAL-SPACE-004 space.quota~on & space.qrelations>=1 & space.qlimits>=1

@btrfs-val-space-005 | mkfs.btrfs defaults on 512M; a crash in the middle of a balance
BTRFS-VAL-SPACE-005 space.balance>=1 & space.reloc_trees>=1

@btrfs-val-log-files | mkfs.btrfs defaults on 256M; files synced alone, then a crash
BTRFS-VAL-LOG-001 logs.level=0 & log.new & log.extents>=1 & log.sums>=1
BTRFS-VAL-LOG-009 log.overlap>=1 & log.sums>=1
BTRFS-VAL-LOG-010 log.shrunk & log.size_inside
BTRFS-VAL-LOG-011 log.hole>=1
BTRFS-VAL-LOG-012 log.meta
BTRFS-VAL-LOG-013 log.xattr_shared>=1 & log.xattr_new>=1
BTRFS-VAL-LOG-014 log.xattr_gone>=1 & log.xattr_none
BTRFS-VAL-LOG-022 log.old_sums>=1
BTRFS-VAL-LOG-023 log.inline_over>=1

@btrfs-val-log-names | mkfs.btrfs defaults on 256M; folders, renames and links synced alone, then a crash
BTRFS-VAL-LOG-005 log.names>=2 & dir.subdirs>=1 & inode.type=dir & !logs.old_types
BTRFS-VAL-LOG-007 log.gen0 & !log.new
BTRFS-VAL-LOG-015 log.moved | log.renamed
BTRFS-VAL-LOG-016 log.name_taken
BTRFS-VAL-LOG-017 log.ranges>=1 & log.outside>=1
BTRFS-VAL-LOG-018 log.size_ignored & log.ranges>=1
BTRFS-VAL-LOG-019 log.count_differs
BTRFS-VAL-LOG-021 log.new & log.parent_gen0

@btrfs-val-log-large | mkfs.btrfs defaults on 256M; many subvolumes and many files synced alone, then a crash
BTRFS-VAL-LOG-002 logs.level>=1 & logs.tree_level>=1
BTRFS-VAL-LOG-003 logs.trees>=2 & logs.shared_ids>=1

@btrfs-val-log-020 | mkfs.btrfs -O ^block-group-tree, the log written by linux 5.10
BTRFS-VAL-LOG-020 logs.old_types>=1

@btrfs-val-log-edited | a log of an inode that is unlinked
BTRFS-VAL-LOG-008 logs.unlinked>=1
"""


def plan():
    """{slug: (how, needs, [(id, rule)])}, the rules with their prefixes."""
    out, at = {}, None
    for l in TEXT.strip().splitlines():
        if l.startswith("@"):
            slug, _, how = l[1:].partition(" | ")
            how, _, needs = how.partition("; needs: ")
            at = out.setdefault(slug, (how, needs, []))[2]
        elif l.strip():
            i, rule = l.split(" ", 1)
            at.append((i, re.sub(r"(^|[&|] |!)([a-z]+\.)", r"\1btrfs:\2", rule)))
    return out
