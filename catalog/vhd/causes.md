# Causes of damage in `vhd`

## Write model

- No log, no journal in the format. A dynamic or differencing disk is footer copy (offset 0), dynamic header, BAT, blocks (bitmap then data), footer at the end; a fixed disk is data then one footer.
- A block allocation puts the new block where the end footer stands, moves the footer behind it and sets one BAT entry. The order differs per writer: QEMU syncs bitmap, footer, BAT and leaves data unsynced; VirtualBox writes bitmap, data, BAT, footer without any flush; libvhd writes zeros/BAT, data, bitmap, footers last.
- Nothing commits: the BAT entry and the bitmap bits are the only visible change. The footer copy at 0 is the only repair; VirtualBox rewrites both on flush, QEMU never rewrites the copy, tapdisk destroys the end footer while open.
- The order of Hyper-V's writes is not known.

## Keys

| Key | Kind | Cause | Written | Not written | Source |
|---|---|---|---|---|---|
| `qemu-alloc-no-footer` | a | qemu-img/QEMU allocates a block in a dynamic image; stopped after the bitmap, before the footer is moved | all-ones bitmap over the old end footer | new end footer, BAT entry, data | `qemu:block/vpc.c:561 alloc_block; qemu:block/vpc.c:541 rewrite_footer` |
| `qemu-alloc-bat-no-data` | a | QEMU allocates a block; stopped after the BAT entry is synced, before the unsynced data is durable | bitmap (all ones), new footer, BAT entry | block data (the area holds zeros or old bytes) | `qemu:block/vpc.c:561 alloc_block; vhd-spec Block Allocation Table and Data Blocks` |
| `vbox-alloc-no-footer` | a | VirtualBox allocates a block (bitmap, data, BAT entry, footer, no flush between); power lost before the footer | any of bitmap, data and BAT entry over the old footer | footer at the new end | `virtualbox:src/VBox/Storage/VHD.cpp:1720; virtualbox:src/VBox/Storage/VHD.cpp:1797` |
| `vbox-alloc-bat-first` | a | VirtualBox allocates a block with no barrier: the BAT entry reaches the disk, bitmap or data do not | BAT entry | bitmap and/or data of the block; possibly the footer | `virtualbox:src/VBox/Storage/VHD.cpp:1720; virtualbox:src/VBox/Storage/VHD.cpp:1797` |
| `vhdutil-alloc-footer-overwritten` | a | libvhd (vhd-util) allocates a block over the trailing footer and writes BAT before data and bitmap; stopped before the footers are rewritten | zeros over the old footer, BAT entry, perhaps data | footer at the end; possibly bitmap and data | `blktap:vhd/lib/libvhd.c:3693 __vhd_io_allocate_block; blktap:vhd/lib/libvhd.c:3758 __vhd_io_dynamic_write` |
| `tapdisk-footer-killed` | a | tapdisk opens read-write (strict) and overwrites the last 512 bytes with 0xC7; the host stops before close | 0xC7 bytes over the end footer, any later block writes | the footer at the end | `blktap:drivers/block-vhd.c:393 vhd_kill_footer; blktap:drivers/block-vhd.c:931 _vhd_close` |
| `tapdisk-alloc-bitmap-clear` | a | tapdisk allocates a block (zero bitmap and data, then BAT, then bitmap); stopped before the final bitmap write | data, BAT entry, zero bitmap | bitmap bits of the written sectors (the write was not acknowledged) | `blktap:drivers/block-vhd.c:1624 update_bat; blktap:drivers/block-vhd.c:2382 finish_data_transaction` |
| `qemu-create-partial` | a | qemu-img create of a dynamic image, stopped between its unsynced writes (footer copy, end footer, BAT, header) | footer copy at offset 0 and any later subset | the rest: header, BAT or end footer | `qemu:block/vpc.c:830 create_dynamic_disk` |
| `qemu-create-fixed-no-footer` | a | qemu-img create of a fixed image: file extended, footer not yet written | the file at full length, zero | the footer | `qemu:block/vpc.c:898 create_fixed_disk` |
| `vbox-resize-bat-swapped` | a | VirtualBox resize writes the BAT in host byte order, then rewrites it big-endian in the flush; stopped between | little-endian BAT | the big-endian BAT | `virtualbox:src/VBox/Storage/VHD.cpp:2720; virtualbox:src/VBox/Storage/VHD.cpp:524 vhdFlushImage` |
| `vhdutil-resize-poisoned` | a | vhd-util resize -j (journalled) stopped before commit | footer cookie poisoned at the end and at offset 0, partly moved metadata and blocks; journal file beside the image | the conectix cookie; the rest of the resize | `blktap:vhd/lib/libvhd-journal.c:1121 vhd_journal_disable_vhd; blktap:vhd/lib/libvhd-journal.c:1144 vhd_journal_enable_vhd` |
| `vhdutil-coalesce-partial` | a | vhd-util coalesce copies the child's sectors into the parent and is stopped part way | some of the child's sectors in the parent (with their BAT entries and bitmaps) | the remaining sectors | `blktap:vhd/lib/vhd-util-coalesce.c:78 vhd_util_coalesce_block; blktap:vhd/lib/vhd-util-coalesce.c:221 vhd_util_coalesce_parent` |
| `vhdutil-change-parent-partial` | a | vhd-util modify -p rewrites locator slots in place and fails (ENAMETOOLONG) or stops after some of them | the first locator slots with the new parent | later slots, parent name, parent ID, header | `blktap:vhd/lib/libvhd.c:3049 vhd_change_parent` |
| `footer-end-lost` | b | the sector with the end footer of a dynamic or differencing disk reads as zeros or stale | copy at offset 0 and all else | the end footer | `vhd-spec Checksum; vhd-spec Dynamic Hard Disk Image` |
| `fixed-footer-lost` | b | the footer sector of a fixed disk reads as zeros or stale | the data | the only footer | `vhd-spec Fixed Hard Disk Image` |
| `footer-copy-lost` | b | the sector at offset 0 of a dynamic or differencing disk reads as zeros or stale | end footer and all else | the copy | `vhd-spec Dynamic Hard Disk Image` |
| `dynamic-header-lost` | b | a sector of the 1024-byte dynamic header reads as zeros or stale (there is no copy) | footers, BAT, blocks | cookie, table offset, sizes or locator entries; checksum wrong | `vhd-spec Dynamic Disk Header; vhd-spec Checksum` |
| `bat-sector-zeroed` | b | a sector of the BAT reads as zeros (the BAT has no checksum) | other sectors | 128 entries, now 0 (sector 0, the footer copy) | `vhd-spec Block Allocation Table and Data Blocks` |
| `bat-sector-stale` | b | a sector of the BAT holds an older version (entries still unused or old offsets) | data blocks, footer | the entries of newly placed blocks | `qemu:block/vpc.c:561 alloc_block; vhd-spec Block Allocation Table and Data Blocks` |
| `bitmap-sector-zeroed` | b | a block's sector bitmap reads as zeros or stale | BAT entry, data | the bits of the written sectors | `vhd-spec Block Allocation Table and Data Blocks` |
| `locator-data-lost` | b | the sector with a parent locator's path reads as zeros or stale | header, entry with code and length | the path | `vhd-spec Parent Locator Entries` |
| `data-sector-lost` | b | a data sector of a block reads as zeros or stale | all metadata | the data | `vhd-spec Block Allocation Table and Data Blocks` |
| `image-cut` | c | a copy or download ended early | everything before the cut | everything behind it: first the end footer, then the last blocks | `qemu:block/vpc.c:438 vpc_open` |
| `footer-copy-older-after-crash` | d | libvhd or VirtualBox rewrites both footers (libvhd: end first, then offset 0; VirtualBox flush: offset 0 first, then end) and is stopped between | one footer new | the other footer (old size, geometry or field) | `blktap:vhd/lib/libvhd.c:2139 vhd_write_footer; virtualbox:src/VBox/Storage/VHD.cpp:524 vhdFlushImage` |
| `vhdutil-set-hidden-enospc` | d | vhd-util set -f hidden hits ENOSPC | only the copy at offset 0 with the new hidden byte | the end footer | `blktap:vhd/lib/vhd-util-set-field.c:44 vhd_util_set_field` |
| `qemu-alloc-footer-from-open` | d | QEMU writes the end footer from the footer read at open and never rewrites the copy; a disk whose footers already differed keeps them different | end footer as read at open | the copy at offset 0 | `qemu:block/vpc.c:541 rewrite_footer` |
| `qemu-bitmap-overwrite` | e | QEMU writes to an allocated block whose bitmap it did not write last: the whole bitmap is set to 0xFF | all-ones bitmap | the cleared bits of unwritten sectors | `qemu:block/vpc.c:519 get_image_offset` |
| `qemu-write-differencing-child` | e | QEMU writes into a differencing disk as if it were dynamic; the parent is never read | new block with all-ones bitmap and only the written sectors | the parent's data for the other sectors | `qemu:block/vpc.c:561 alloc_block; qemu:block/vpc.c:681 vpc_co_pwritev` |
| `vbox-compact-differencing` | e | VirtualBox compact on a differencing disk frees blocks whose data is all zero, without looking at the parent | BAT entry unused | the child's zero sectors | `virtualbox:src/VBox/Storage/VHD.cpp:2355 vhdCompact; virtualbox:src/VBox/Storage/VHD.cpp:2461` |
| `vbox-resize-over-locators` | e | VirtualBox resize of a differencing disk grows the BAT without regard to locator data placed after it (from the code, not observed) | larger BAT and moved blocks | the locator paths it overwrote | `virtualbox:src/VBox/Storage/VHD.cpp:2597` |
| `vbox-resize-parent-time-zero` | e | VirtualBox resize rewrites the dynamic header with the in-memory parent time stamp, which open never loads | header with parent time stamp 0 | the parent's time stamp | `virtualbox:src/VBox/Storage/VHD.cpp:2740; virtualbox:src/VBox/Storage/VHD.cpp:437 vhdDynamicHeaderUpdate` |
| `vhdutil-set-marker-batmap` | e | vhd-util set -f marker rewrites the batmap header with 1024 bytes and zeroes the first 512 bytes of the batmap (from the code, not observed) | marker | the first batmap bits; batmap checksum wrong | `blktap:vhd/lib/libvhd.c:2269 vhd_write_batmap_header` |
| `vhdutil-fixed-resize-footer-inside` | e | vhd-util resize of a fixed disk writes the footer at file length - 512 (from the code, not observed) | footer inside the last 512 bytes of the virtual size | a separate footer behind the data | `blktap:vhd/lib/vhd-util-resize.c:85 vhd_fixed_shrink; blktap:vhd/lib/vhd-util-resize.c:140 vhd_fixed_grow` |
| `vhd-parent-modified` | e | a parent is written after the child was made (vhd-util coalesce or any writer of the parent): same Unique ID, newer modification time | new parent data | the child's parent time stamp and any change to the child | `vhd-spec Modification of Parent Hard Disk Image; blktap:vhd/lib/vhd-util-coalesce.c:221 vhd_util_coalesce_parent` |
| `split-piece-missing` | c | a split disk copied without one of its pieces (not all files copied) | the other pieces, whole | the missing piece | `vhd-spec Splitting Hard Disk Images`; Virtual PC 2004 SP1 was run on such a disk and reports an error |

## Marked states (valid, not damage)

- Saved State byte 1 (footer offset 84): the format marks a disk of a suspended VM (vhd-spec Saved State); it is not damage. What Windows does with it was not tried.
- Bad checksum of one footer on a dynamic disk: the specification says to use the copy (vhd-spec Checksum). The format gives no flag that marks it, so the lost-footer states stay damage keys above.

## Operations that leave nothing, or have no key

- A QEMU allocation stopped after the footer move and before the BAT entry: a longer file with an orphan area that the next open reuses (qemu:block/vpc.c:417).
- A torn or lost data write into an allocated block with nothing else changed: no format-level state (covered by `data-sector-lost` for a lost sector).
- `vhd-util repair`: rewrites both footers and truncates what lies after the last block; no damage form of its own (blktap:vhd/lib/vhd-util-repair.c:44).
- `vhd-util modify -z` empties the BAT, then footers, then truncate: each stop leaves an openable disk (blktap:vhd/lib/vhd-util-modify.c:48).
- VirtualBox compact and block relocation in resize, and `vhd-util resize -f` and dynamic grow: not walked write by write (see Gaps).
- Hyper-V (all operations): the program is closed and its write order not known; no key. qemu-img resize is not supported for vpc; convert uses the create and allocation paths above.

## Gaps

- VirtualBox compact and resize block moves, and `vhd-util` dynamic grow without a journal: intermediate states not established from the sources read; no key.
- A drive that ignores a flush: only QEMU's allocation relies on syncs; its states are those of `qemu-alloc-no-footer` and `bat-sector-stale`.
- qemu 2.2.1 to 2.5 'bad VHDs' (a note on the web): it names no on-disk state, so no key.
