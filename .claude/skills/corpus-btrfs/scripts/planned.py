"""The plan of the valid images: which image holds which cases, how it is made, and by which facts the tally knows each case. make-designs.py writes case-rules.tsv and fixture-plan.* from it.

A line `@slug | how` starts an image; `needs: ...` in the how names what is not at hand. A line `ID rule` is a case of it; the facts are written without `btrfs:`. Imported, not run."""
import re

TEXT = r"""
@btrfs-files-plain | mkfs.btrfs defaults on 256M; one tree of files per case, synced in steps
CSUM-001 super.csum_type=0 & ext.regular & !sum.none
CSUM-006 sum.before & !sum.at_start & ext.regular=1
CSUM-008 csum.items>=1 & sum.none & inode.flags~nodatasum
CSUM-009 sum.at_start & ext.regular=1 & on.moved
DIR-001 dir.entries=3 & dir.unordered
DIR-002 name.bytes>=5 & inode.type=file & name.index>=2
DIR-003 name.shared_item=3
DIR-004 inode.type=dir & dir.entries=0 & inode.size=0
DIR-005 dir.gaps>=1 & dir.entries=3
DIR-006 inode.type=socket & name.bytes>=1
DIR-008 name.bytes=255
DIR-009 name.non_utf8 & !name.control
DIR-010 name.case_twin & name.bytes>=1
DIR-011 dir.subdirs>=3 & inode.nlink=1
FILE-001 ext.inline & ext.inline_ram=100 & inode.size=100
FILE-004 ext.regular>=1 & ext.moved>=1 & !comp.extents & ext.leaves=1
FILE-005 ext.regular>=4 & ext.scattered
FILE-006 ext.stale>=1 & ext.past_size>=1
FILE-007 ext.stale=1 & ext.prealloc=1 & !ext.regular & inode.size>0
FILE-008 ext.part_written>=1 & ext.stale>=1
FILE-010 ext.gaps>=1 & ext.gap_first & !ext.holes
FILE-011 ext.part>=1 & ext.less>=1
INODE-001 inode.uid>65535 & inode.gid>65535 & inode.nlink=2 & inode.perm=0640
INODE-002 inode.perm=7777 & inode.type=file
INODE-003 inode.nbytes_is=less & ext.gaps>=1 & ext.regular>=1
INODE-004 time.differ & time.mtime=1100000000
INODE-005 time.after_2106>=1
INODE-006 time.before_1970>=1
INODE-010 inode.flags~immutable
INODE-013 inode.type=char & inode.major>255 & inode.minor>255
LINK-001 link.depth>=15 & inode.type=file
LINK-002 link.per_item>=3 & link.parents=1 & !link.ext
LINK-003 link.parents>=2 & link.per_item=1
LINK-004 link.per_item>=2 & link.ext>=1 & link.parents=1
LINK-005 link.ext_shared>=2 & link.ext_parents>=2
LINK-006 link.ext_only & link.ext>=1
RAID-002 chunk.profiles.metadata~dup & raid.stripes.dup~2
SB-002 backup.filled=4 & backup.older=3 & backup.newest=1 | backup.filled=4 & backup.older=3 & backup.newest=2
SUBVOL-001 !roots.subvolumes & roots.internal>=5
SYMLINK-001 sym.bytes>=1 & !sym.nul & !sym.compressed
SYMLINK-005 sym.non_utf8 & sym.multibyte
SYMLINK-006 sym.loop
TREE-001 tree.levels.fs>=1
TREE-007 tree.old_child>=1 & tree.generations>=2
XATTR-001 xattr.count=1 & xattr.names~user.color
XATTR-003 xattr.shared=2
XATTR-004 xattr.empty>=1 & xattr.nul>=1
XATTR-006 xattr.name_bytes=255 & xattr.multibyte>=1
XATTR-008 xattr.acl & xattr.acl_named
XATTR-009 xattr.non_utf8>=1

@btrfs-one-file | mkfs.btrfs defaults on 128M, one inline file
TREE-002 tree.levels.fs=0 & ext.inline & inode.size=5
TREE-003 tree.stale_space>=1

@btrfs-large-items | mkfs.btrfs -L with a Latin-1 byte on 256M; mounted with max_inline=4095
FILE-002 ext.inline_ram=4095 & !comp.inline
SB-008 super.label_non_utf8
SYMLINK-003 sym.bytes=4095
XATTR-002 xattr.leaves>=2 & xattr.count>=50
XATTR-005 xattr.full_item

@btrfs-compressed-kinds | mkfs.btrfs -L <60 bytes> on 256M, label changed by the driver; compress-force remounted per algorithm
COMP-001 comp.zlib>=1 & comp.tail>=1
COMP-002 comp.lzo>=1 & comp.lzo_crossing>=1
COMP-003 comp.lzo_padded>=1
COMP-004 comp.zstd>=1 & comp.tail>=1
COMP-005 comp.extents>=2
COMP-006 comp.part>=1 & comp.unordered>=1
COMP-008 comp.inline=zlib | comp.inline=lzo | comp.inline=zstd
COMP-010 comp.no_saving>=1
COMP-011 comp.lzo_long>=4097
INODE-011 inode.compress_differs
SB-005 super.label_bytes>=1 & super.label_tail & !super.label_non_utf8

@btrfs-rootdir-lzo | mkfs.btrfs --rootdir --compress lzo on 128M, small files only
COMP-009 comp.inline=lzo & comp.no_flag
SYMLINK-002 sym.nul

@btrfs-rootdir-zlib | mkfs.btrfs --rootdir --compress zlib on 128M
COMP-012 comp.longer>=1 & comp.zlib>=1

@btrfs-holes-explicit | mkfs.btrfs -O ^no-holes on 128M
FILE-009 ext.holes>=1 & !ext.gaps
FILE-014 ext.hole_offset>=1

@btrfs-csum-xxhash | mkfs.btrfs --csum xxhash on 128M
CSUM-002 super.csum_type=1 & sum.at_start

@btrfs-csum-sha256 | mkfs.btrfs --csum sha256 on 128M
CSUM-003 super.csum_type=2 & sum.at_start

@btrfs-csum-blake2 | mkfs.btrfs --csum blake2 on 128M
CSUM-004 super.csum_type=3 & sum.at_start

@btrfs-nodes-4k | mkfs.btrfs -n 4096 on 256M; a folder and a file of many leaves
CSUM-007 sum.split>=2 & sum.split_leaves
TREE-005 dir.leaves>=100 & dir.nodes>=2
TREE-006 ext.next_leaf>=1

@btrfs-forms-edited | the files of btrfs-files-plain in small, then fields that no driver writes: names, times, flags, numbers, extents
COMP-007 comp.short>=1
CSUM-005 tree.csum_tail>=1 & super.csum_tail
DIR-007 name.encrypted
DIR-012 name.index>4294967296
FILE-003 ext.inline_short>=1 & !ext.regular
FILE-012 ext.ram_less>=1
INODE-007 time.wrapped>=1
INODE-008 time.nsec_over>=1
INODE-009 inode.id>4294967296
INODE-012 inode.flags_upper=0x2
SYMLINK-004 sym.compressed
TREE-009 tree.unknown_type>=1

@btrfs-inode-cache | a file, then the inode -12 without a name
INODE-015 vol.free_ino>=1

@btrfs-super-edited | mkfs.btrfs -b 200M on 256M, simple files; then unknown compat bits, super flags, an odd total_bytes, another device item copy, boot code in front, device statistics
SB-006 super.compat_ro~bit63
SB-007 super.flags~error & super.flags~metadump_v2
CHUNK-012 super.dev_total=1048576 & super.dev_used=0
SB-004 dev.smaller>=1
SB-010 super.unaligned_total
SB-011 super.boot_code
SPACE-006 dev.stats>=1 & dev.stats_errors>=1

@btrfs-copies-newer | two commits, the primary super block then set back to the older one
SB-001 copy.newer>=1

@btrfs-sectors-64k | mkfs.btrfs -s 65536 --rootdir --compress lzo; needs: a kernel with 64 KiB pages and Btrfs for the Linux view (arm64)
SB-003 super.sectorsize=65536 & super.nodesize=65536

@btrfs-mixed-small | mkfs.btrfs -O mixed-bg on 32M
CHUNK-006 chunk.mixed>=1 & super.incompat~mixed_groups
SB-009 copy.there=0

@btrfs-balanced-high | mkfs.btrfs defaults on 512M; balance until every chunk lies above the device's size
CHUNK-001 array.entries=1 & array.root_entry=0 & chunk.beyond
CHUNK-004 chunk.beyond & chunk.gaps>=1
TREE-008 tree.reloc_flag>=1

@btrfs-old-addresses | mkfs.btrfs 4.14 -m single -d single: its first chunk lies at byte 0
CHUNK-005 chunk.low_stripes>=1

@btrfs-convert-unaligned | mkfs.ext4 on 1G, then btrfs-convert 4.1 -N 16384
TREE-010 tree.unaligned>=1

@btrfs-converted-ext4 | mkfs.ext4 on 8G, sparse, then btrfs-convert
FILE-013 ext.identity>=1 & ext.moved>=1 & inode.size>4294967296

@btrfs-high-addresses | mkfs.btrfs defaults on a sparse 15T device
CHUNK-010 chunk.highest>17592186044416 & chunk.top_stripe>4294967296

@btrfs-two-arrays | mkfs.btrfs -m raid1 -d raid1 on two devices; one mounted degraded and its system chunk balanced to single
CHUNK-002 array.entries>=2 & array.root_entry>=1 & array.stripe_counts~1 & array.stripe_counts~2

@btrfs-thirty-devices | mkfs.btrfs -n 4096 -m raid1 -d single on 30 devices of 128M; needs: a look at how many disks the VM takes
CHUNK-003 chunk.level>=1 & chunk.leaves>=2

@btrfs-58-devices | mkfs.btrfs -m raid0 -d single on 58 devices of 128M; needs: a look at how many disks the VM takes
CHUNK-011 array.bytes>=1900 & array.stripe_counts~58

@btrfs-converting-raid0 | mkfs.btrfs -m raid1 -d single on two devices, one data chunk converted to raid0
CHUNK-007 chunk.many_profiles>=1

@btrfs-raid1-files | mkfs.btrfs -m raid1 -d raid1 on two devices of 256M
DEV-001 dev.count=2 & dev.images=2 & chunk.profiles.data~raid1
RAID-005 on.profile~raid1 & on.devices~2

@btrfs-single-two | mkfs.btrfs -m single -d single on two devices of 256M
RAID-001 raid.single_devices>=2 & on.profile~single

@btrfs-raid0-files | mkfs.btrfs -m raid0 -d raid0 on five devices of 256M
RAID-003 on.profile~raid0 & on.columns>=2 & on.rows>=2
CHUNK-009 chunk.unaligned>=1

@btrfs-raid0-one | mkfs.btrfs -m single -d raid0 on one device of 256M
RAID-004 on.layout~raid0x1
CHUNK-008 chunk.sub_stripes~0 & !chunk.profiles.metadata~dup

@btrfs-raid1-three | mkfs.btrfs -m raid1 -d raid1 on three devices of 256M
RAID-006 raid.pairs>=2 & dev.count=3

@btrfs-raid1c3-files | mkfs.btrfs -m raid1c4 -d raid1c3 on four devices of 256M
RAID-007 on.profile~raid1c3 & super.incompat~raid1c34

@btrfs-raid10-files | mkfs.btrfs -m raid10 -d raid10 on four devices of 256M
RAID-008 on.profile~raid10 & on.stripes~4 & on.columns=2

@btrfs-raid10-two | mkfs.btrfs -m raid10 -d raid10 on two devices of 256M
RAID-009 on.layout~raid10x2

@btrfs-raid5-files | mkfs.btrfs -m raid5 -d raid5 on three devices of 256M
RAID-010 on.profile~raid5 & on.stripes~3 & on.rows>=3

@btrfs-raid5-two | mkfs.btrfs -m raid5 -d raid5 on two devices of 256M
RAID-011 on.layout~raid5x2

@btrfs-raid6-files | mkfs.btrfs -m raid6 -d raid6 on four devices of 256M
RAID-012 on.profile~raid6 & on.stripes~4 & on.rows>=4

@btrfs-raid6-three | mkfs.btrfs -m raid6 -d raid6 on three devices of 256M
RAID-013 on.layout~raid6x3

@btrfs-uneven-sizes | mkfs.btrfs -m raid1 -d raid5 on three devices of 1G and one of 192M, filled until chunks have three stripes
RAID-014 raid.stripes.raid5~3 & raid.stripes.raid5~4

@btrfs-raid1-damaged | the raid1 volume; the first copy of one sector and the second of another overwritten, and one copy of a tree block
RAID-015 raid.no_whole_copy & raid.bad.raid1>=2 | raid.no_whole_copy & raid.bad.raid1c3>=2

@btrfs-raid1c3-damaged | mkfs.btrfs -m raid1c3 -d raid1c3 on three devices; two copies of one sector and of a tree block overwritten, and the third of the next sector
RAID-015 raid.no_whole_copy & raid.bad.raid1>=2 | raid.no_whole_copy & raid.bad.raid1c3>=2

@btrfs-raid5-damaged | mkfs.btrfs -m raid5 -d raid5 on four devices; one sector in each of two data columns of one full stripe, in different sector rows, and one tree block overwritten
RAID-016 raid.bad.raid5>=3 & raid.bad_blocks.raid5>=1 & raid.bad_columns.raid5=1 & raid.bad_units.raid5>=2

@btrfs-raid6-damaged | mkfs.btrfs -m raid6 -d raid6 on four devices; both data columns of one row overwritten
RAID-017 raid.bad.raid6>=2 & raid.bad_columns.raid6=2

@btrfs-raid1-missing | the raid1 volume without its first device
RAID-018 raid.missing.raid1=1 & !raid.lost

@btrfs-raid10-missing | the raid10 volume without one device of each pair
RAID-019 raid.missing_pairs>=2 & !raid.lost

@btrfs-raid5-missing | the raid5 volume without one device
RAID-020 raid.missing.raid5=1 & raid.missing_data>=1 & !raid.lost

@btrfs-raid6-missing | the raid6 volume without two devices
RAID-021 raid.missing.raid6=2 & raid.missing_data>=1 & !raid.lost

@btrfs-raid6-three-missing | the raid6 volume of three devices with one of them left
RAID-021 raid.missing.raid6=2 & raid.missing_data>=1 & !raid.lost

@btrfs-raid6-missing-one | the raid6 volume without one device
RAID-023 raid.missing.raid6=1 & raid.missing_data=1 & !raid.lost

@btrfs-lost-data | mkfs.btrfs -m raid1 -d raid0 on two devices, without the second
RAID-022 raid.lost>=1 & raid.missing.raid0>=1

@btrfs-device-gap | raid1 on three devices; one removed, one added, one removed
DEV-002 dev.count=2 & dev.ids~4 & !dev.ids~1

@btrfs-device-sizes | raid1 on devices of 512M and 256M, the first shrunk
DEV-003 dev.smaller>=1 & dev.count=2

@btrfs-stale-member | raid1 on two devices; an older copy of the first with the newer second
DEV-004 dev.stale>=1 & dev.stale_first & dev.stale_leaf>=1

@btrfs-duplicate-member | raid1 on two devices; both members and an older copy of the second
DEV-005 dev.duplicate>=2 & dev.count=2

@btrfs-clone-two | one volume copied, a file more in each
DEV-006 dev.clone>=2

@btrfs-stray-device | raid1 on three devices; one removed, its older image beside the rest
DEV-007 dev.stray>=1

@btrfs-changed-fsid | raid1 on two devices, then btrfstune -m
DEV-008 super.metadata_uuid & dev.count=2

@btrfs-fsid-change-stopped | raid1 on two devices, the flag CHANGING_FSID_V2 set in every super block
DEV-009 dev.changing>=1

@btrfs-seed-device | mkfs.btrfs defaults on 256M, btrfstune -S 1
DEV-010 super.flags~seeding & dev.count=1

@btrfs-sprout-added | the seed volume with a device added
DEV-011 dev.seeds=1 & dev.seed_devices=1 & !dev.seed_missing

@btrfs-sprout-chain | a seed of two devices, a sprout of it made a seed, and a device added to that
DEV-012 dev.seeds>=2
DEV-013 dev.seeds>=1 & dev.seed_devices>=2

@btrfs-sprout-alone | the sprout without its seed
DEV-014 dev.seed_missing>=1

@btrfs-replaced-device | one device replaced by another
DEV-015 dev.replace=finished

@btrfs-replacing-stopped | mkfs.btrfs -m raid1 -d raid0 on two devices of 512M; a replace of the first stopped by a crash
DEV-016 dev.replace_target & !dev.missing

@btrfs-replacing-no-source | the same without the source
DEV-017 dev.replace_target & dev.replace_source_missing

@btrfs-replacing-no-target | the same without the target
DEV-018 dev.replace=started & !dev.replace_target & !dev.missing | dev.replace=suspended & !dev.replace_target & !dev.missing

@btrfs-reused-devid | raid1 on three devices; the third removed while absent, its number given again
DEV-019 dev.reused_id>=1

@btrfs-empty-device-missing | a device added and never used, then left out
DEV-020 dev.missing_empty>=1 & !raid.lost

@btrfs-subvolumes-nested | mkfs.btrfs defaults on 256M; subvolumes and snapshots, nested, moved, deleted, received twice, one the default
SUBVOL-002 sub.id>=256 & name.bytes>=1
SUBVOL-003 inode.twin_id & inode.type=file
SUBVOL-004 sub.template & sub.id>=256 & inode.perm=0700
SUBVOL-005 sub.depth>=2 & sub.in_folder
SUBVOL-006 sub.in_folder & sub.depth=1
SUBVOL-007 sub.foreign_blocks>=1
SUBVOL-008 stub.why=no-ref
SUBVOL-009 stub.why=other-name
SUBVOL-010 sub.readonly & !sub.no_init
SUBVOL-014 sub.snapshot & sub.source_gone & !sub.received
SUBVOL-016 roots.default>=256 & super.incompat~default_subvol
TREE-004 tree.high_ids>=1
XATTR-007 xattr.count>=1 & inode.type=symlink
SUBVOL-015 sub.received & sub.no_stime & sub.shared_received
SUBVOL-019 uuid.many>=1

@btrfs-subvolumes-edited | mkfs.btrfs defaults on 256M; a subvolume deleted and a file unlinked while open, then a crash; then the root items of older kernels and no default entry
SUBVOL-011 sub.no_init & sub.no_init_flags
SUBVOL-012 sub.short
SUBVOL-013 sub.stale_v2
SUBVOL-017 roots.no_default
SUBVOL-018 roots.deleted>=1 & roots.orphans>=1 & sub.dead_flag & !sub.no_init
INODE-014 vol.orphan_inodes>=1

@btrfs-verity-files | mkfs.btrfs defaults on 128M; one file with verity, one whose verity was not finished
VERITY-001 verity.flag & verity.items>=3
VERITY-002 verity.items>=1 & !verity.flag & verity.orphan

@btrfs-shared-extents | mkfs.btrfs defaults on 256M; one extent named a hundred times, a snapshot, a block group in pieces
SPACE-001 space.keyed_refs>=1 & space.shared_refs>=1 & space.group_tree
SPACE-002 space.free_bitmaps>=1 & super.compat_ro~free_space_tree & super.compat_ro~free_space_tree_valid

@btrfs-v1-cache | mkfs.btrfs -O ^block-group-tree,^free-space-tree,^skinny-metadata on 256M
SPACE-003 space.v1>=1 & space.v1_valid

@btrfs-quota-groups | mkfs.btrfs defaults on 256M; full quotas with groups of two levels and a limit
SPACE-004 space.quota~on & space.qrelations>=1 & space.qlimits>=1

@btrfs-balance-stopped | mkfs.btrfs defaults on 512M; a crash in the middle of a balance
SPACE-005 space.balance>=1 & space.reloc_trees>=1

@btrfs-log-files | mkfs.btrfs defaults on 256M; files synced alone, then a crash
LOG-001 logs.level=0 & log.new & log.extents>=1 & log.sums>=1
LOG-009 log.overlap>=1 & log.sums>=1
LOG-010 log.shrunk & log.size_inside
LOG-011 log.hole>=1
LOG-012 log.meta
LOG-013 log.xattr_shared>=1 & log.xattr_new>=1
LOG-014 log.xattr_gone>=1 & log.xattr_none
LOG-022 log.old_sums>=1
LOG-023 log.inline_over>=1

@btrfs-log-names | mkfs.btrfs defaults on 256M; folders, renames and links synced alone, then a crash
LOG-005 log.names>=2 & dir.subdirs>=1 & inode.type=dir & !logs.old_types
LOG-007 log.gen0 & !log.new
LOG-015 log.moved | log.renamed
LOG-016 log.name_taken
LOG-017 log.ranges>=1 & log.outside>=1
LOG-018 log.size_ignored & log.ranges>=1
LOG-019 log.count_differs
LOG-021 log.new & log.parent_gen0

@btrfs-log-large | mkfs.btrfs defaults on 256M; many subvolumes and many files synced alone, then a crash
LOG-002 logs.level>=1 & logs.tree_level>=1
LOG-003 logs.trees>=2 & logs.shared_ids>=1

@btrfs-log-hashed | mkfs.btrfs -O ^block-group-tree, the log written by linux 5.10
LOG-020 logs.old_types>=1

@btrfs-log-edited | a log of two subvolumes and of a folder, then a log for a subvolume that is gone, a name without an inode, an unlinked inode
LOG-004 logs.dead>=1
LOG-006 logs.missing_child>=1
LOG-008 logs.unlinked>=1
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
            at.append(("BTRFS-" + i, re.sub(r"(^|[&|] |!)([a-z]+\.)", r"\1btrfs:\2", rule)))
    return out
