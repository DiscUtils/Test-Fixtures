# What the `vhd` collection does not cover

Every form on disk that we know of and that has no image of its own, with the reason. Written by `candidates.py report` from `candidates.tsv`: change the table,
not this text. What makes a form a case, and what valid, damage, guard and check mean, is in `.claude/skills/_shared/case-rules.md`.

| Part | Forms |
|---|---|
| To become a case | 0 |
| Cannot be built | 0 |
| Not decided | 41 |
| Left out | 61 |

## Not decided

Nobody has judged these yet, or no class of the rule book fits them. The reason says which, where there is one.

### BAT: block allocation table and the placement of blocks

- **a block size above 2 mib for example** (valid): A block size above 2 MiB (for example 16 MiB), so that the bitmap takes more than one sector
  - Reason: Blocks of 16 MiB, whose bitmap is longer than one sector. No writer; valid only if Windows opens it. Windows Server 2025 refuses blocks of 3 and 16 MiB (the block size is invalid).
  - Mistake of a careless reader: A reader that takes the bitmap as one sector returns bitmap bytes and shifted data as the content of the block
  - Old name: VHD-VAL-BAT-016
  - Where it comes from: vhd-spec Block Size
- **an allocated block at sector 0x80000000 or above** (valid): An allocated block at sector 0x80000000 or above, in a (sparse) file of more than 1 TiB
  - Reason: A block at sector 0x80000000 or above: the entry is not a signed number. Waits for a file store and a Windows volume that hold a sparse file above 1 TiB. Not built: Windows Server 2025 does not open a sparse file, and a full one has no room.
  - Mistake of a careless reader: A reader that holds the entry in a signed 32-bit number gets a negative position and fails, or takes the block as unused and returns zeros
  - Old name: VHD-VAL-BAT-007
  - Where it comes from: vhd-spec Dynamic Hard Disk Image
- **BAT sector stale**: One 512-byte sector of the BAT holds an older version: entries of written blocks are still 0xFFFFFFFF while the blocks lie in the file before the footer
  - Reason: Rule 2: the form fits the key bat-sector-stale, but an unused entry reads as zeros by the specification, and areas that no entry names are also in sound disks ('blocks out of order with gaps') and after a harmless stop of qemu's allocation, so the sentence tells no careless reader from a right one; question: must a reader report an area that no entry names (then DMG, b)
  - Mistake of a careless reader: A reader returns zeros or parent data for the lost blocks and does not say that the file holds sectors which no entry names
  - Where it comes from: vhd-spec Block Allocation Table and Data Blocks
- **batmap bit for unused block**: A batmap bit is set for a block whose BAT entry is 0xFFFFFFFF
  - Reason: B: the bit is no loop, pointer, size or length, the entry itself is sound, and causes.md has no key; a checker's message is no reason. Question: which cause leaves the bit, or does a flag that sends a reader outside count as a guard?
  - Mistake of a careless reader: A reader that asks the batmap before the BAT entry seeks to sector 0xFFFFFFFF, outside the file, and reports an error instead of zeros
  - Where it comes from: blktap:vhd/lib/vhd-util-check.c:905 vhd_util_check_batmap
- **max table entries is smaller than the number** (guard): Max Table Entries is smaller than the number of blocks that Current Size needs; all else is right
  - Reason: The table has fewer entries than the disk needs. A resize that stopped after the footer and before the header could leave it with right checksums, but the order of these writes is not known for any program.
  - Mistake of a careless reader: A reader that looks up a block without comparing its index with the entry count reads past its table in memory and crashes, or takes the bytes behind the table as entries
  - Old name: VHD-GRD-BAT-010
  - Where it comes from: virtualbox:src/VBox/Storage/VHD.cpp:1573 vhdRead

### BITMAP: sector bitmap of a block and the data sectors it marks

- **a block of 16 mib whose bitmap bits** (valid): A block of 16 MiB whose bitmap bits alternate sector by sector, which gives 32768 runs
  - Reason: A 16 MiB block with 32768 runs of sectors. Waits with BAT-016. It needs blocks that Windows Server 2025 refuses (the block size is invalid).
  - Mistake of a careless reader: A reader with a fixed limit for the runs of a block refuses the block, so the user gets an error in a sound disk
  - Old name: VHD-VAL-BITMAP-005
  - Where it comes from: libvhdi:libvhdi/libvhdi_block_descriptor.c:571 libvhdi_block_descriptor_read_sector_bitmap_data
- **an allocated block of a dynamic disk with** (valid): An allocated block of a dynamic disk with clear bits over sectors that hold non-zero old bytes
  - Reason: A dynamic disk with clear bits over old bytes: zeros, or the bytes? Readers give three answers (qemu the bytes, libvhdi zeros, 7-Zip an error) and Windows was not asked, so the answer is not known. Windows Server 2025 returns the bytes in the file, not zeros, for a sector whose bit is 0 in a disk without a parent.
  - Mistake of a careless reader: A reader that ignores the bitmap of a dynamic disk returns the stale bytes, so the user sees data where the disk reads as zeros
  - Old name: VHD-VAL-BITMAP-004
  - Where it comes from: vhd-spec Block Allocation Table and Data Blocks

### FOOTER: hard disk footer at the file end and its copy at offset 0

- **a fixed disk of before virtual pc 2004** (valid): A fixed disk of before Virtual PC 2004 whose footer is 511 bytes long, file length 512 n + 511, the cookie at length - 511
  - Reason: The 511-byte footer of programs before Virtual PC 2004. An old version counts, but no original program has read it yet.
  - Mistake of a careless reader: A reader that parses only the last 512 bytes finds the cookie shifted by one byte and refuses a sound old disk
  - Old name: VHD-VAL-FOOTER-012
  - Where it comes from: vhd-spec Hard Disk Footer Format
- **resize poisoned cookie** (damage): A dynamic disk after vhd-util resize -j was stopped before commit: both footers have the cookie v_poison with right checksums, and metadata and blocks are partly moved. Written: the poisoned footers and part of the moves; not written: the conectix cookie and the rest of the resize
  - Reason: The stated state is not left by the code read: in vhd-util resize -j a moved block is written over the end footer (blktap:vhd/lib/vhd-util-resize.c:992) and no footer is written again until the BAT is grown (blktap:vhd/lib/vhd-util-resize.c:793 vhd_add_bat_entries), so both poisoned footers and partly moved blocks do not coexist. Possible forms: copy at 0 poisoned with no end footer after the data move; or both footers poisoned before any move.
  - Mistake of a careless reader: A reader that takes a right checksum, or the poison value, as proof of a usable footer opens a half moved disk as sound and shows wrong blocks
  - Old name: VHD-DMG-FOOTER-017
  - Where it comes from: blktap:vhd/lib/libvhd-journal.c:1121 vhd_journal_disable_vhd

### PARENT: parent identity, parent locators and the differencing chain

- **the child was grown after it was made** (valid): The child was grown after it was made, so its Current Size is larger than the parent's; blocks past the parent's end are unused
  - Reason: A child that was grown past its parent's end. Windows fails on the like VHDX form with not-present blocks. Windows Server 2025 does not resize a VHD child (error 87).
  - Mistake of a careless reader: A reader that asks the parent for sectors past its end returns the parent's footer or an error where zeros are due
  - Old name: VHD-VAL-PARENT-017
  - Where it comes from: blktap:vhd/lib/vhd-util-resize.c:1072 vhd_dynamic_grow_fast
- **the only locator is w2ku with an absolute** (valid): The only locator is W2ku with an absolute path, no W2ru; the parent lies in another directory than the child, which only this path names
  - Reason: The parent is named only by a full Windows path. Needs an answer that does not hang on a path of the host.
  - Mistake of a careless reader: A reader that reads only W2ru, or looks only beside the child, finds no parent and refuses the disk although the file names it
  - Old name: VHD-VAL-PARENT-002
  - Where it comes from: vhd-spec Implementing a Differencing Hard Disk
- **the sector with the w2ru path reads as** (damage): The sector with the W2ru path reads as zeros; its entry (code, length, offset), another locator and the parent name are sound and still lead to the parent. Written: all else; not written: the path
  - Reason: The relative path's sector is lost; another path is sound. Its answer falls back on the parent name, which Windows never uses.
  - Mistake of a careless reader: A reader that takes the empty path and does not go on to the next locator or the name refuses the disk or opens the directory
  - Old name: VHD-DMG-PARENT-018
  - Where it comes from: vhd-spec Parent Locator Entries

### SIZE: disk size, geometry and file length (fixed layout included)

- **a dynamic disk with current size 0 geometry** (valid): A dynamic disk with Current Size 0, geometry 0 and no BAT entries, as qemu-img create writes for size 0
  - Reason: A disk of size 0 (qemu-img makes it). Waits on Windows opening it. Windows Server 2025 refuses a disk of size 0 (error 1392).
  - Mistake of a careless reader: A reader that insists on a BAT entry, divides by the size or geometry, or counts blocks from the size minus one, refuses or crashes on an empty disk
  - Old name: VHD-VAL-SIZE-005
  - Where it comes from: qemu:block/vpc.c:950 calculate_rounded_image_size
- **fixed resize footer inside** (damage): A fixed disk resized by vhd-util: the file is exactly Current Size long and the footer lies in the last 512 bytes of the virtual disk. Written: the footer; not written: a place for it behind the data
  - Reason: No pinned writer leaves the form. vhd-util v4.0.8 was run: its resize refuses a fixed disk with -j (exit 22, vhd_get_bat in vhd_journal_create) and with -f, file unchanged, so cause vhdutil-fixed-resize-footer-inside does not occur. VirtualBox refuses to resize a fixed VHD (virtualbox:src/VBox/Storage/VHD.cpp:2586); vhd-util modify -s does not change Current Size. No other line of causes.md leaves this form.
  - Mistake of a careless reader: A reader that does not require Current Size + 512 bytes returns the footer as the disk's last sector and reports nothing
  - Old name: VHD-DMG-SIZE-008
  - Where it comes from: blktap:vhd/lib/libvhd-journal.c:1312 vhd_journal_create; blktap:vhd/lib/libvhd.c:936 vhd_get_bat

### Other

- **allocated entry past the disk size**: An entry whose index lies beyond the last block of the disk size is allocated
  - Reason: B, last paragraph: no writer read here leaves it (tables made larger hold unused entries and no traced writer shrinks a dynamic disk), causes.md has no key, no line of the specification gives it a meaning, and no reader was found that hangs or crashes on it
  - Mistake of a careless reader: A reader that sizes the disk or its block map from the allocated entries shows data past the end of the disk or writes past a buffer sized by the disk size
  - Where it comes from: qemu:block/vpc.c:420 vpc_open
- **batmap bit set over a partly clear bitmap**: A batmap bit says that a block is full while the block's bitmap has clear bits over old bytes
  - Reason: B, last paragraph: causes.md has no key for a stale batmap, and the writers set a bit only when all bits of the bitmap are set and never clear single bits. Question: which program or crash leaves it?
  - Mistake of a careless reader: A reader that trusts the batmap returns the block's stale bytes where zeros or the parent's data belong
  - Where it comes from: blktap:drivers/block-vhd.c:1382 read_bitmap_cache; blktap:vhd/lib/vhd-util-coalesce.c:95 vhd_util_coalesce_block
- **block size not a power of two**: Block Size is a multiple of 512 but no power of two (for example 3 MiB)
  - Reason: B: the specification forbids it, no writer or cause leaves it and no reader hangs or crashes on it; question: does the Windows reader accept it (then VAL as a leniency), as VirtualBox and libvhdi do
  - Mistake of a careless reader: A reader that turns the size into a shift or a mask maps sectors to wrong places and returns wrong data
  - Where it comes from: vhd-spec Block Size
- **block size not a sector multiple**: Block Size is not a multiple of 512 (for example 0x1001)
  - Reason: B, last paragraph: forbidden, without a cause; the one guard for a zero or impossible block size is 'block size zero'
  - Mistake of a careless reader: A reader that rounds the sectors per block down maps sectors to wrong blocks
  - Where it comes from: libvhdi:libvhdi/libvhdi_dynamic_disk_header.c:475 libvhdi_dynamic_disk_header_read_data
- **child with all zero parent unique id**: A differencing disk whose Parent Unique ID is all zero while the named parent is a VHD with an id of its own
  - Reason: B, last paragraph: no writer or cause leaves it over a VHD parent; vhd-util refuses a null id, and as its mark of a raw parent the zero is out of scope (rules.md section 1)
  - Mistake of a careless reader: A reader that takes a zero id as matching any file links a wrong parent without an error
  - Where it comes from: blktap:include/libvhd.h:252 vhd_parent_raw; blktap:vhd/lib/libvhd.c:2984 vhd_initialize_header
- **current size not a sector multiple**: Current Size is not a multiple of 512, checksum right
  - Reason: rules.md section 7: a sector is always 512 bytes, no writer in scope leaves the form and nothing hangs or crashes. Windows Server 2025 refuses a dynamic disk of such a size.
  - Mistake of a careless reader: A reader that turns the size into a sector count drops the last partial sector, or one that rounds up reads bytes behind the disk
  - Where it comes from: vhd-spec Current Size
- **data appended behind the end footer**: A dynamic disk followed by zeros or other bytes behind its end footer; the copy at 0 is sound
  - Reason: B: the format puts the footer at the end of the file, no writer or program that leaves bytes behind it is named (libvhd writes the footer at the end of a block device too), and causes.md has no key for it; the sentence is also that of 'end footer lost on dynamic disk'
  - Mistake of a careless reader: A reader that takes the footer only from the last 512 bytes refuses a disk whose content is whole
  - Where it comes from: vhd-spec Dynamic Hard Disk Image; 7zip:CPP/7zip/Archive/VhdHandler.cpp:544 CHandler::Open3
- **data offset zero on dynamic disk**: A dynamic disk whose Data Offset is 0 in both footers, so that the header pointer lands on the footer copy; checksums right
  - Reason: B: the pointer stays inside the file, so it is no pointer outside; it is no size, count or loop; no cause leaves it; and a wrong header cookie is no second magic check, of which the format has one
  - Mistake of a careless reader: A reader that does not test the header cookie parses the footer copy as a dynamic header and takes its block size and table from unrelated fields
  - Where it comes from: vhd-spec Data Offset; qemu:block/vpc.c:362 vpc_open
- **deprecated ANSI locators only**: The only locators are Wi2r or Wi2k with an 8-bit path into another directory, and the parent name in the header
  - Reason: A4 and B Valid not met: the specification names both codes only as deprecated and gives neither the encoding nor the meaning of their data, no writer is known (VirtualBox creates neither code) and one program's code is no agreement. Windows Server 2025 refuses a child that has only such a locator.
  - Mistake of a careless reader: A reader that decodes these codes as UTF-16, or does not know them, does not find the parent
  - Where it comes from: vhd-spec Parent Locator Entries; virtualbox:src/VBox/Storage/VHD.cpp:337 vhdLocatorUpdate
- **dynamic disk with stale parent fields**: A type 3 disk whose dynamic header still holds a parent id, a parent name and a locator
  - Reason: rules.md section 7: the specification wants the entries zero in a dynamic disk (V16), and no writer or cause leaves them set. Windows Server 2025 refuses it.
  - Mistake of a careless reader: A reader that links a parent because the fields are set shows the parent's data in unwritten sectors where zeros are due
  - Where it comes from: vhd-spec Parent Locator Entries
- **dynamic header data offset not all ones**: Dynamic header Data Offset is 0x00000000FFFFFFFF or 0 instead of 64 bits of ones, checksum right
  - Reason: rules.md section 7: no writer or cause leaves it; the specification prints 0xFFFFFFFF for the 8-byte field and qemu notes that Microsoft's tools expect all 64 bits. Windows Server 2025 refuses the printed value, and 0.
  - Mistake of a careless reader: A reader that requires 64 bits of ones refuses a disk whose contents are all sound
  - Where it comes from: vhd-spec Dynamic Disk Header; qemu:block/vpc.c:872 create_dynamic_disk
- **end footer checksum wrong with damaged field**: A dynamic disk whose end footer has its cookie, one altered field (size or type) and a checksum that does not match, while the copy at 0 is sound
  - Reason: B Damage: a lost or stale sector changes the whole sector, and a stale footer still has a right checksum; no key in causes.md leaves one altered field. Not valid either: causes.md, Marked states, holds that the format has no flag for a bad footer checksum
  - Mistake of a careless reader: A reader that does not verify the end footer's checksum takes the altered size or type instead of the sound copy and shows a disk of the wrong size or type
  - Where it comes from: vhd-spec Checksum
- **fixed disk longer than its size**: A fixed disk with bytes between its Current Size and the footer at the end of the file or device
  - Reason: decide unit not sure; in doubt no case (orchestrator, rule book). B Valid by its writer: vhd-util create -r on a larger block device puts the footer at the device's end, and vhd_set_phys_size moves it in a file; both read the data from offset 0, 7-Zip counts back (7zip:CPP/7zip/Archive/VhdHandler.cpp:413). A writer leaves it, so rules.md section 7 does not make it wait. Question: the specification gives the file as size + 512, so does a common writer's form against that line count as valid?
  - Mistake of a careless reader: A reader that takes the file length less 512 as the disk's size shows extra sectors, and one that counts the data back from the footer returns every sector shifted
  - Where it comes from: blktap:vhd/lib/libvhd.c:3408 \__vhd_create; blktap:vhd/lib/libvhd.c:3243 vhd_set_phys_size
- **fixed footer data offset 32 bit all ones**: A fixed disk whose 8-byte Data Offset is 0x00000000FFFFFFFF, the value as the specification prints it, right checksum
  - Reason: decide unit not sure; in doubt no case (orchestrator, rule book). B Valid: the line of the defining source prints this value for fixed disks; libvhdi (libvhdi:libvhdi/libvhdi_file_footer.c:416) and 7-Zip (7zip:CPP/7zip/Archive/VhdHandler.cpp:133) refuse it. Question: does Windows open it? qemu:block/vpc.c:873 says of the same printed value in the dynamic header that Microsoft's tools expect all 64 bits; if Windows refuses, the value is only shorthand and this row is open
  - Mistake of a careless reader: A reader that accepts only 64 one bits in a fixed disk refuses a disk made to the letter of the specification
  - Where it comes from: vhd-spec Data Offset
- **fixed footer data offset not all ones**: A fixed disk whose Data Offset is a small number such as 512, right checksum
  - Reason: B: the specification forbids it, no writer makes it, no key in causes.md fits, and the pointer is not outside anything. Question: does Windows (reference reader) open it? Only then is it a valid leniency
  - Mistake of a careless reader: A reader that follows Data Offset whatever the disk type parses payload as a dynamic header and refuses the disk or shows wrong data
  - Where it comes from: vhd-spec Fixed Hard Disk Image; blktap:vhd/lib/vhd-util-check.c:280 vhd_util_check_validate_footer
- **locator path with trailing nul**: A W2ru or W2ku locator whose Platform Data Length counts a terminating zero unit behind the path
  - Reason: rules.md section 7: blktap and VirtualBox write the length without a terminator, the specification gives none a meaning, 7-Zip stops at a zero. Windows Server 2025 opens it: VHD-VAL-PARENT-025 has the form.
  - Mistake of a careless reader: A reader that keeps the zero as part of the file name does not find the parent, so the user cannot open the disk
  - Where it comes from: vhd-spec Parent Locator Entries; 7zip:CPP/7zip/Archive/VhdHandler.cpp:463 CHandler::Open3
- **old tap checksum excludes hidden byte**: A footer of creator tap, version 1.1, with the hidden byte 1 and a checksum that is right only with that byte taken as 0
  - Reason: B Damage e would be the class: early td-util set the byte without a new checksum, says the comment in the cited lines. But causes.md has no key for it and the program's version is not established. Question: is a key for early td-util to be added, and are disks of these old tapdisk versions in scope?
  - Mistake of a careless reader: A reader that sums all bytes calls the footer corrupt and refuses a disk whose data is sound
  - Where it comes from: blktap:vhd/lib/libvhd.c:402 vhd_validate_footer_impl
- **parent file time differs on a sound chain**: Parent Time Stamp is not 0 and differs from the parent's time, as when the parent file was copied; its content and Unique Id are unchanged
  - Reason: A gap: no disk has a Parent Time Stamp that differs from its parent's. In our chains it is 0, as Windows writes it, or right, and a reader may take 0 as not set. Windows Server 2025 opens a child whose time stamp differs from the parent's, older or newer. A disk for it needs a time stamp other than 0 in the child that no time of the parent matches.
  - Mistake of a careless reader: A reader that requires the time stamp to match refuses a chain whose data is all right
  - Where it comes from: blktap:vhd/lib/libvhd.c:2982 vhd_initialize_header
- **parent missing**: A sound differencing disk whose parent file exists at none of the recorded paths
  - Reason: B Damage without a cause in causes.md: a key for a set of files of which not all were copied is lacking. Question: add it, as the missing middle piece of a split disk is damage (split-piece-missing)? Then this row is DMG
  - Mistake of a careless reader: A reader that takes the missing parent as zeros returns wrong data instead of saying that the parent is missing
  - Where it comes from: vhd-spec Read Operation for a Differencing Hard Disk; 7zip:CPP/7zip/Archive/VhdHandler.cpp:1017 CHandler::Open2
- **parent name fills the field**: Parent Unicode Name holds 256 units and no terminator; the locators behind it are sound and lead to the parent
  - Reason: decide unit not sure; in doubt no case (orchestrator, rule book). B Guard: a string without an end runs past its container; no writer fills the field, as a file name has at most 255 units. Question: does the full text ask for a terminator? If it allows a full field, the class is VAL
  - Mistake of a careless reader: A reader that looks for a terminator runs past the 512 bytes into the locator entries and builds a wrong name, or reads outside its buffer
  - Where it comes from: libvhdi:libvhdi/libvhdi_dynamic_disk_header.c:275 libvhdi_dynamic_disk_header_read_data; vhd-spec Dynamic Disk Header
- **reserved feature bit clear**: Features is 0 in the footer and its copy, right checksum, data sound
  - Reason: B: the specification says that bit 1 must be set, no writer that leaves it clear is known, no key in causes.md fits, and nothing hangs or reads outside. Question: does Windows (reference reader) open it? Only then is it a valid leniency; open readers that ignore the field do not make it valid
  - Mistake of a careless reader: A reader that insists on bit 1 refuses a disk whose data is sound and its user loses access
  - Where it comes from: vhd-spec Features; blktap:vhd/lib/vhd-util-check.c:271 vhd_util_check_validate_footer
- **table offset not sector aligned**: Table Offset is not a multiple of 512 and the table stands exactly there
  - Reason: B: no writer makes it, no cause leaves it and it is no guard; question: does the Windows reader accept an unaligned table (then VAL as a leniency), as qemu and VirtualBox do in taking the byte offset as it is
  - Mistake of a careless reader: A reader that turns the offset into a sector number reads the entries from a shifted place and returns wrong data
  - Where it comes from: vhd-spec Block Allocation Table and Data Blocks
- **table offset zero or inside the headers**: Table Offset is 0 or points into the footer copy or the dynamic header, with a right header checksum
  - Reason: B, last paragraph: no cause is known (dynamic-header-lost also breaks the checksum), and the offset lies inside the file, so a reader shows wrong data or an error but neither hangs nor crashes
  - Mistake of a careless reader: A reader that does not test the offset against the end of the headers takes header bytes as entries and returns wrong data or read errors
  - Where it comes from: blktap:vhd/lib/vhd-util-check.c:344 vhd_util_check_validate_header
- **tapdisk hidden byte set in footer**: A dynamic disk after vhd-util set -f hidden -v 1: byte 85 is 1 in both footers, checksums right
  - Reason: decide unit not sure; in doubt no case (orchestrator, rule book). B Valid: a common writer makes it and gives the byte a meaning, and 7-Zip refuses it (7zip:CPP/7zip/Archive/VhdHandler.cpp:146), so it is more than rule E's reserved bytes. Question: the specification calls the byte reserved and zero, so is a writer's own use of it valid, or damage by a named program (e), for which causes.md has no key?
  - Mistake of a careless reader: A reader that requires all bytes from 85 on to be zero refuses a sound parent disk and with it every child that needs it
  - Where it comes from: blktap:vhd/lib/vhd-util-set-field.c:103 vhd_util_set_field; blktap:include/vhd.h:66 hd_ftr
- **two entries share a block**: Two entries hold the same sector number, or numbers whose blocks overlap
  - Reason: B, last paragraph: quiet wrong data without a named cause; question: may bat-sector-stale (old offsets) be named after a VirtualBox compaction, which copies a block into a freed slot and writes the BAT only at the end (virtualbox:src/VBox/Storage/VHD.cpp:2526), though causes.md lists compaction under Gaps
  - Mistake of a careless reader: A reader that does not test for overlap returns the data of one block for another without a report
  - Where it comes from: blktap:vhd/lib/vhd-util-check.c:846 vhd_util_check_bat
- **two locators with one code**: Two W2ru entries with different paths, one of them stale
  - Reason: rules.md section 7: no writer, cause or line of the specification gives the pair a meaning; 7-Zip keeps the last, libvhd the first that resolves, its checker refuses. Windows Server 2025 refuses two W2ru entries, in either order.
  - Mistake of a careless reader: A reader that takes only one of the two opens a missing file and gives up
  - Where it comes from: 7zip:CPP/7zip/Archive/VhdHandler.cpp:450 CHandler::Open3; blktap:vhd/lib/vhd-util-check.c:915 vhd_util_check_parent_locators
- **undefined feature bit set**: Features has a bit beyond Temporary and the reserved one, for example 0x00000102, right checksum
  - Reason: E and B: the other bits are reserved as zero, the format calls none of them a required feature, no writer sets one and no cause leaves one; a checker's message for it gives no class
  - Mistake of a careless reader: A reader that refuses every undefined bit refuses a disk whose data is sound
  - Where it comes from: vhd-spec Features; blktap:vhd/lib/vhd-util-check.c:274 vhd_util_check_validate_footer

## Left out

These were cases once, or say the same as another one. They stay here so that nobody adds them again.

### BAT: block allocation table and the placement of blocks

- **a block size of 512 1024 or 2048** (valid): A block size of 512, 1024 or 2048 bytes, whose bitmap has fewer than 8 bits and still takes one sector
  - Reason: Another block size without a writer.
  - Mistake of a careless reader: A reader that divides the block size by 4096 before it rounds up gets a bitmap of no length and returns the bitmap sector as the first data sector
  - Old name: VHD-VAL-BAT-017
  - Where it comes from: vhd-spec Block Allocation Table and Data Blocks
- **a power of two block size from 4** (valid): A power-of-two block size from 4 KiB to 256 KiB
  - Reason: More values of the block size; the mistake is the fixed size.
  - Mistake of a careless reader: A reader that holds 512 KiB for the smallest block refuses a disk that the specification allows
  - Same as: VHD-VAL-BAT-015
  - Old name: VHD-VAL-BAT-018
  - Where it comes from: vhd-spec Block Size
- **an allocated block is followed in the disk** (valid): An allocated block is followed in the disk by an unused one, and in the file by the data of another block
  - Reason: A way of reading the same disk, not a form.
  - Mistake of a careless reader: A reader that resolves only the first block of a request reads on in the file and returns the bytes of another block where the disk has zeros
  - Same as: VHD-VAL-BAT-004
  - Old name: VHD-VAL-BAT-027
  - Where it comes from: vhd-spec Mapping a Disk Sector to a Sector in the Block
- **batmap present and consistent**: A blktap disk with a tdbatmap header and map between the BAT and the first block, bits set for the fully written blocks
  - Reason: A3, across areas: taking a block's place from a packed layout instead of its entry is the sentence of the BAT case, whose writer (libvhd) also puts a batmap before the first block; the batmap keeps its own checks, guard and checksum cases
  - Mistake of a careless reader: A reader that takes the blocks to begin right behind the BAT, instead of at their BAT entries, returns the batmap as disk data
  - Same as: VHD-VAL-BAT-004
  - Where it comes from: blktap:vhd/lib/libvhd.c:3134 vhd_create_batmap
- **block size is 0 all else the checksum** (guard): Block Size is 0; all else, the checksum included, is right
  - Reason: Guard, not realistic: block size 0 under a right header checksum. A lost header sector gives zeros too, but its checksum is wrong (CHK-HEADER-002).
  - Mistake of a careless reader: A reader that divides an offset by the block size, or by the sectors per block, crashes
  - Old name: VHD-GRD-BAT-019
  - Where it comes from: virtualbox:src/VBox/Storage/VHD.cpp:2992 vhdRepair
- **block start not aligned**: A block's bitmap begins at a sector that is no multiple of 8
  - Reason: Rule 3: taking the entry for something other than the sector it names is the mistake of the typical map, whose first block (sector 4 with QEMU) is already unaligned
  - Mistake of a careless reader: A reader that rounds the entry to an alignment boundary, and so does not use it as written, returns shifted data
  - Same as: VHD-VAL-BAT-001
  - Where it comes from: qemu:block/vpc.c:578 alloc_block
- **cut off dynamic image**: A dynamic disk cut at a sector boundary inside its last blocks: the end footer and the data of those blocks are gone, the copy at 0, header and BAT are sound and still name the missing blocks
  - Reason: Rules 3 and 5, across areas: zeros without a report for a block behind the end of the file is the sentence of the BAT case named in into; the same disk is already the image of the BAT case 'image cut inside block', whose sentence is the needless refusal of the whole disk
  - Mistake of a careless reader: A reader that falls back to the copy returns zeros for the blocks behind the cut and reports nothing, so its user takes lost data for empty space
  - Same as: VHD-DMG-BAT-028
  - Where it comes from: qemu:block/vpc.c:438 vpc_open
- **differencing disk with W2ku and W2ru locators**: A type 4 disk with an absolute W2ku and a relative W2ru locator, parent name and parent id; some sectors live only in the parent
  - Reason: A3, across areas: zeros for what the child does not hold, because it is treated like a dynamic disk, is the sentence of the BAT case; the pair of locators itself is on the disk of 'only the relative locator resolves'
  - Mistake of a careless reader: A reader that opens a type 4 disk as if it were dynamic returns zeros for every sector that lives in the parent
  - Same as: VHD-VAL-BAT-003
  - Where it comes from: vhd-spec Implementing a Differencing Hard Disk
- **locators overwritten by resized BAT**: The data of a locator is overwritten by entries of a grown BAT; the parent name is sound
  - Reason: A3: unusable locator data with a sound name asks for the same fallback; this cause is read from the code only and never observed
  - Mistake of a careless reader: A reader that does not go on to another locator or the name takes BAT bytes as a path and refuses the disk
  - Where it comes from: virtualbox:src/VBox/Storage/VHD.cpp:2597 vhdResize
- **max table entries is 0x40000000 or more so** (guard): Max Table Entries is 0x40000000 or more, so that the count times 4 no longer fits in 32 bits
  - Reason: Guard, not realistic: a wild count under a right header checksum. (It was merged into BAT-014, which goes.).
  - Mistake of a careless reader: A reader that computes the size of the table in 32 bits allocates a small or empty buffer and then reads or indexes outside it
  - Old name: VHD-GRD-BAT-012
  - Where it comes from: qemu:block/vpc.c:391 vpc_open
- **max table entries is so large for example** (guard): Max Table Entries is so large (for example 0x10000000) that the table would end far behind the end of the file
  - Reason: Guard, not realistic: the count stands under the header's checksum. The realistic form, a file cut inside the table, is DMG-BAT-029.
  - Mistake of a careless reader: A reader that allocates and reads the table by the field alone takes about 1 GiB of memory for a small file, or fails for want of memory, before it notices that the file is short
  - Old name: VHD-GRD-BAT-011
  - Where it comes from: qemu:block/vpc.c:401 vpc_open
- **one entry points at or behind the end** (guard): One entry points at or behind the end of the file; footers and all other entries are right
  - Reason: Same comparison as the cut file, which has a cause.
  - Mistake of a careless reader: A reader that does not compare the entry with the file length reads outside the file and hands out zeros or old buffer contents as the block's data without a report
  - Same as: VHD-DMG-BAT-028
  - Old name: VHD-GRD-BAT-021
  - Where it comes from: libvhdi:libvhdi/libvhdi_block_descriptor.c:281 libvhdi_block_descriptor_read_table_entry_data
- **table offset is close to 2 64 so** (guard): Table Offset is close to 2^64, so that offset plus table length wraps to a small number
  - Reason: Guard, not realistic: a wild offset under a right header checksum.
  - Mistake of a careless reader: A reader that tests offset plus length against the file length in 64 bits accepts the offset and then seeks to a negative or wrapped position and crashes or reads another place
  - Old name: VHD-GRD-BAT-014
  - Where it comes from: virtualbox:src/VBox/Storage/VHD.cpp:2922 vhdRepair
- **table offset points behind the end of the** (guard): Table Offset points behind the end of the file; the header checksum is right
  - Reason: Same comparison, table against file length; the cut file has a cause.
  - Mistake of a careless reader: A reader that does not compare the offset with the file length reads outside the file and either crashes or takes an unfilled buffer as the table and returns the start of the file as disk data
  - Same as: VHD-DMG-BAT-029
  - Old name: VHD-GRD-BAT-013
  - Where it comes from: qemu:block/vpc.c:408 vpc_open
- **tapdisk allocation before bitmap write**: Block data and BAT entry written, bitmap still zero, after tapdisk was stopped
  - Reason: A3: the same disk and sentence as clear bits over non-zero data, which the specification itself defines; tapdisk-alloc-bitmap-clear is a way in which that form arises
  - Mistake of a careless reader: A reader that ignores the bitmap returns bytes of a write that was never acknowledged instead of zeros or the parent's data
  - Where it comes from: blktap:drivers/block-vhd.c:2382 finish_data_transaction
- **the block size is a large power of** (valid): The block size is a large power of two up to 2 GiB, so that one block holds a whole small disk in a sparse file
  - Reason: Another block size without a writer.
  - Mistake of a careless reader: A reader that allocates a buffer of a whole block, or holds the size in a signed 32-bit number, takes gigabytes of memory, crashes or refuses the disk
  - Old name: VHD-VAL-BAT-026
  - Where it comes from: vhd-spec Block Size
- **the rest of the last bat sector behind** (valid): The rest of the last BAT sector, behind Max Table Entries entries, is zero and not 0xFF
  - Reason: Padding behind the counted entries stands in ordinary disks.
  - Mistake of a careless reader: A reader that takes the table as whole sectors sees the zero padding as further blocks at sector 0 and refuses the disk because they overlap the headers, or shows a larger disk
  - Same as: VHD-VAL-BAT-001
  - Old name: VHD-VAL-BAT-020
  - Where it comes from: virtualbox:src/VBox/Storage/VHD.cpp:1123 vhdCreateDynamicImage

### BITMAP: sector bitmap of a block and the data sectors it marks

- **a blktap disk with batmap version 1 1** (valid): A blktap disk with batmap version 1.1 whose checksum sums the map's bytes as signed values, with map bytes of 0x80 and above
  - Reason: No known program version writes it; a checksum variant of an optional hint.
  - Mistake of a careless reader: A reader that sums the bytes as unsigned for every version finds a wrong checksum and refuses a sound disk or its map
  - Old name: VHD-VAL-BITMAP-011
  - Where it comes from: blktap:vhd/lib/libvhd.c:533 vhd_checksum_batmap
- **a differencing disk with a set bit over** (valid): A differencing disk with a set bit over a sector of zeros where the parent holds non-zero data
  - Reason: Another bit value in the same block.
  - Mistake of a careless reader: A reader that takes a sector of zeros as a hole and goes on to the parent returns the old data that the child had overwritten
  - Same as: VHD-VAL-BITMAP-001
  - Old name: VHD-VAL-BITMAP-010
  - Where it comes from: vhd-spec Block Allocation Table and Data Blocks
- **a tdbatmap header whose batmap_offset lies past the** (guard): A tdbatmap header whose batmap_offset lies past the end of the file; all else right, batmap_size and checksum included
  - Reason: Same: a reader needs no block map.
  - Mistake of a careless reader: A reader that loads the map from the stored offset without a check reads outside the file, so the user sees a crash or a refusal of sound data
  - Same as: VHD-DMG-BITMAP-009
  - Old name: VHD-GRD-BITMAP-008
  - Where it comes from: blktap:vhd/lib/libvhd.c:1324 vhd_read_batmap_map
- **a tdbatmap header with one version above 1** (check): A tdbatmap header with one version above 1.2; map, checksum and blocks sound
  - Reason: One case for the optional block map of vhd-util is enough.
  - Mistake of a careless reader: A reader that uses the map without looking at the version trusts bits of a layout it does not know, so the user may get unwritten sectors as data
  - Same as: VHD-DMG-BITMAP-009
  - Old name: VHD-CHK-BITMAP-007
  - Where it comes from: blktap:vhd/lib/libvhd.c:548 vhd_validate_batmap_header
- **an allocated block of a dynamic disk partly** (valid): An allocated block of a dynamic disk, partly written: the bits of the unwritten sectors are clear and their bytes are zero
  - Reason: No reader is known to refuse a clear bit over zeros (7-Zip refuses only over other bytes).
  - Mistake of a careless reader: A strict reader that takes an unmarked sector of an allocated block as missing or corrupt refuses the block, so the user gets an error where zeros belong
  - Old name: VHD-VAL-BITMAP-003
  - Where it comes from: blktap:vhd/lib/libvhd.c:3822 \__vhd_io_dynamic_write
- **batmap checksum wrong**: The batmap header's checksum does not match its map, all else sound
  - Reason: A3: the same sentence as the damage that vhd-util's marker command leaves; the classes are asked in order, damage before check, and that disk has a real cause
  - Mistake of a careless reader: A reader that refuses the disk because the checksum of an optional map is wrong loses sound data
  - Same as: VHD-DMG-BITMAP-009
  - Where it comes from: blktap:vhd/lib/libvhd.c:563 vhd_validate_batmap
- **child block with all bits clear**: An allocated block of a differencing disk whose bitmap is all zero
  - Reason: A3: the same mistake as the block with mixed bits, with another value of the bitmap; the mixed block shows it and also the split
  - Mistake of a careless reader: A reader that decides by the BAT entry alone returns the child's bytes instead of the parent's data
  - Same as: VHD-VAL-BITMAP-001
  - Where it comes from: vhd-spec Block Allocation Table and Data Blocks
- **qemu overwrote a child bitmap**: QEMU set the whole bitmap of an allocated child block to ones; the sectors that were left to the parent hold zeros
  - Reason: A2 and A3: the same state as a set bit over zeros; the lost bits cannot be seen on the disk
  - Mistake of a careless reader: A reader that takes a zero sector as a hole returns parent data although the bit is set
  - Same as: VHD-VAL-BITMAP-001
  - Where it comes from: qemu:block/vpc.c:519 get_image_offset
- **qemu wrote into a child**: A block that QEMU allocated in a differencing disk: all bits set, zeros in the sectors that were not written, where the parent holds non-zero data
  - Reason: A2 and A3: nothing on the disk marks the loss and a right reader returns the child's zeros, so the only mistake left is that of a set bit over zeros
  - Mistake of a careless reader: A reader that takes a zero sector as a hole returns parent data although the bit is set
  - Same as: VHD-VAL-BITMAP-001
  - Where it comes from: qemu:block/vpc.c:581 alloc_block

### FOOTER: hard disk footer at the file end and its copy at offset 0

- **a dynamic disk whose data offset equal in** (valid): A dynamic disk whose Data Offset, equal in both footers, points to a dynamic header at another sector than offset 512, for example behind the BAT; offset 512 holds no header
  - Reason: Windows Server 2025 refuses the disk (error 1392) with the dynamic header behind the blocks and with it behind the table, so no working system reads the form.
  - Mistake of a careless reader: A reader that assumes the dynamic header at 512 reads other bytes as the header and refuses a sound disk or shows wrong blocks
  - Old name: VHD-VAL-FOOTER-003
  - Where it comes from: vhd-spec Data Offset
- **a dynamic disk whose two footers agree on** (guard): A dynamic disk whose two footers agree on a Data Offset beyond the end of the file (small enough that adding 1024 does not wrap); checksums right
  - Reason: Guard, not realistic: a wild offset under right checksums in both footers.
  - Mistake of a careless reader: A reader that does not compare Data Offset with the file length reads outside the file and crashes, or parses an unfilled buffer as the header
  - Old name: VHD-GRD-FOOTER-004
  - Where it comes from: vhd-spec Data Offset
- **a dynamic disk whose two footers agree on a** (guard): A dynamic disk whose two footers agree on a Data Offset so near 2^64 that adding 1024 wraps to a small number, for example 0xFFFFFFFFFFFFFE00; checksums right
  - Reason: Guard, not realistic: a wild offset under right checksums in both footers.
  - Mistake of a careless reader: A reader whose bound check adds the header size gets a small number, passes its own check and then reads at a negative or huge offset, and crashes or reads outside the file
  - Old name: VHD-GRD-FOOTER-005
  - Where it comes from: virtualbox:src/VBox/Storage/VHD.cpp:2885 vhdRepair
- **a dynamic disk with unused sectors all zero** (valid): A dynamic disk with unused sectors, all zero, between the end of the last block (or of the BAT) and the end footer, which stands in the last 512 bytes
  - Reason: Only a checker works out the footer's place from the last block.
  - Mistake of a careless reader: A reader that computes the footer's place from the last block instead of the file end finds none there and reports a sound disk as damaged
  - Old name: VHD-VAL-FOOTER-013
  - Where it comes from: vhd-spec Dynamic Hard Disk Image
- **a fixed disk at its full length whose** (damage): A fixed disk at its full length whose last sector, its only footer, reads as zeros; the data before it is whole. Written: the data; not written: the footer
  - Reason: A fixed disk without its footer is a file without the cookie.
  - Mistake of a careless reader: A reader that falls back to raw when it finds no footer shows a disk 512 bytes too long, with the lost footer as its last sector, and reports no error
  - Same as: VHD-CHK-FOOTER-001
  - Old name: VHD-DMG-FOOTER-011
  - Where it comes from: vhd-spec Fixed Hard Disk Image
- **features is 0x00000003 temporary and the reserved bit** (valid): Features is 0x00000003 (Temporary and the reserved bit that is always set) in the footer and its copy, right checksum
  - Reason: No writer sets the flag and no reader was seen to refuse it.
  - Mistake of a careless reader: A reader that requires Features to be exactly 2 refuses a sound disk and its user cannot open it
  - Old name: VHD-VAL-FOOTER-002
  - Where it comes from: vhd-spec Features
- **saved state is 1 in the footer and** (valid): Saved State is 1 in the footer and its copy, right checksum
  - Reason: No reader was seen to act on the saved-state byte, and the specification lets the disk be read.
  - Mistake of a careless reader: A reader that takes the byte for a dirty mark refuses a sound disk and its user loses access
  - Old name: VHD-VAL-FOOTER-016
  - Where it comes from: vhd-spec Saved State
- **unknown file format version**: A sound footer (checksum right, copy equal) whose File Format Version is not 0x00010000, for example 0x00020000
  - Reason: B Check: one unknown version, type or required feature for each structure, so one for the footer; the disk type stays, because its wrong data is visible in a real reader (qemu:block/vpc.c:296 vpc_open takes any type behind a cookie at offset 0 as dynamic)
  - Mistake of a careless reader: A reader that does not test the version reads a layout it does not know as version 1.0 and shows its content as sound without a word
  - Same as: VHD-CHK-FOOTER-006
  - Where it comes from: vhd-spec File Format Version

### HEADER: dynamic disk header ("cxsparse")

- **dynamic header wrong cookie**: A dynamic disk with sound footers whose dynamic header lacks the cxsparse cookie
  - Reason: A3: the same sentence as the lost header sector, which also takes the cookie away and has a cause; the one wrong magic of the format (B Check) belongs to the footer
  - Mistake of a careless reader: A reader that does not test the header cookie takes table offset and block size from bytes that are no header, and its user sees wrong data or a crash
  - Same as: VHD-CHK-HEADER-002
  - Where it comes from: vhd-spec Dynamic Disk Header
- **image creation stopped after footer copy**: The footer copy at offset 0 is sound, the dynamic header was never written (zeros or end of file)
  - Reason: A3: a header that is absent behind a sound footer is the same sentence as the lost header sector, whose disk also holds data that can be lost (cause here qemu-create-partial)
  - Mistake of a careless reader: A reader that does not verify the header takes the missing header as zeros and shows an empty disk as sound, or crashes
  - Same as: VHD-CHK-HEADER-002
  - Where it comes from: qemu:block/vpc.c:844 create_dynamic_disk; qemu:block/vpc.c:888 create_dynamic_disk
- **the first 512 bytes of the dynamic header** (damage): The first 512 bytes of the dynamic header read as zeros (cookie, table offset, entry count, block size and checksum gone); its second sector, the footers, BAT and blocks are sound. Written: all else; not written: that sector
  - Reason: Its only mistake is not to check cookie and checksum; by the new rule such damage belongs to class Check.
  - Mistake of a careless reader: A reader that verifies neither cookie nor checksum takes table offset, entry count and block size as zero, and its user sees a crash (division by zero) or an empty or wrong disk instead of a report that the header is lost
  - Same as: VHD-CHK-HEADER-002
  - Old name: VHD-DMG-HEADER-003
  - Where it comes from: vhd-spec Dynamic Disk Header

### PARENT: parent identity, parent locators and the differencing chain

- **a type 4 disk whose eight locator entries** (valid): A type 4 disk whose eight locator entries are all code 0; Parent Unicode Name and Parent Unique ID name the parent beside the child
  - Reason: Windows refuses a child without locators in all four forms.
  - Mistake of a careless reader: A reader that needs a locator refuses a chain that the name in the header resolves
  - Old name: VHD-VAL-PARENT-004
  - Where it comes from: vhd-spec Identification of the Parent Hard Disk Image
- **a used parent locator entry whose platform data** (guard): A used parent locator entry whose Platform Data Length is 0xFFFFFFF0, far past the end of the file; offset, space and checksum right
  - Reason: Guard, not realistic: the length stands under the header's checksum.
  - Mistake of a careless reader: A reader that allocates or converts by the stored length takes about 4 GiB of memory or reads far past the file, and the user sees a crash or an out-of-memory stop
  - Old name: VHD-GRD-PARENT-022
  - Where it comes from: blktap:vhd/lib/libvhd.c:1738 vhd_parent_locator_read
- **a used parent locator entry whose platform data length** (guard): A used parent locator entry whose Platform Data Length is larger than its Platform Data Space, with the end still inside the file
  - Reason: Guard, not realistic: the length stands under the header's checksum.
  - Mistake of a careless reader: A reader that reads the reserved space into a buffer and then decodes Data Length bytes runs over the buffer, and the user sees a crash or a parent path with foreign bytes
  - Old name: VHD-GRD-PARENT-023
  - Where it comes from: blktap:vhd/lib/libvhd.c:1734 vhd_parent_locator_read
- **a w2ru or w2ku locator whose platform data** (guard): A W2ru or W2ku locator whose Platform Data Length is odd, so that the last UTF-16 unit is half; its data and all else right
  - Reason: Guard, not realistic: the length stands under the header's checksum.
  - Mistake of a careless reader: A reader that takes two bytes at a time until the remaining length is zero never meets zero and runs past the data, and the user sees a crash or a garbage parent path
  - Old name: VHD-GRD-PARENT-024
  - Where it comes from: vhd-spec Parent Locator Entries
- **locator and parent name disagree**: The locator leads to the right parent while Parent Unicode Name is another file name
  - Reason: A3: a reader without locators already fails on the parent in another directory; the reverse (only the name is right) is 'parent name only without usable locator'. No writer or cause leaves the pair, so it adds nothing
  - Mistake of a careless reader: A reader that looks only for the header's name beside the child does not find the parent that the locator names
  - Same as: VHD-VAL-PARENT-003
  - Where it comes from: blktap:vhd/lib/libvhd.c:3049 vhd_change_parent
- **parent time stamp is 0 with a right** (damage): Parent Time Stamp is 0 with a right header checksum; the parent is unchanged and its Unique Id matches. Written: the header; not written: the parent's time stamp
  - Reason: Windows itself writes time 0 and opens it: the children made by Windows have this form.
  - Mistake of a careless reader: A reader that requires the time stamp to match refuses a chain whose data is all right
  - Same as: VHD-VAL-PARENT-001
  - Old name: VHD-DMG-PARENT-013
  - Where it comes from: virtualbox:src/VBox/Storage/VHD.cpp:2740 vhdResize
- **parent unique id mismatch**: The file at the recorded path is another disk: its Unique Id differs from the child's Parent Unique ID
  - Reason: A3: the half-finished change of parent shows the same mistake with a named cause; causes.md has no key for a parent file that was replaced
  - Mistake of a careless reader: A reader that takes the file by its path without comparing the ids returns the data of a wrong parent without an error
  - Same as: VHD-DMG-PARENT-019
  - Where it comes from: vhd-spec Identification of the Parent Hard Disk Image; 7zip:CPP/7zip/Archive/VhdHandler.cpp:933 CHandler::Open2
- **platform data offset is just below 2 64** (guard): Platform Data Offset is just below 2^64, so that offset plus length wraps to a small number; all else right, checksum included
  - Reason: Guard, not realistic: the offset stands under the header's checksum.
  - Mistake of a careless reader: A reader that adds before it compares takes the range as inside the file and then reads at a negative or huge offset, crashes or takes wrong bytes as a path
  - Old name: VHD-GRD-PARENT-021
  - Where it comes from: blktap:vhd/lib/vhd-util-check.c:476 vhd_util_check_validate_parent_locator
- **the locator data lies behind the last data** (valid): The locator data lies behind the last data block, before the end footer; entry, header and BAT point rightly
  - Reason: Only a checker objects; Windows reads paths that lie behind the blocks.
  - Mistake of a careless reader: A reader that takes the end of the locator data as the end of the metadata finds the blocks inside the headers and refuses a sound disk
  - Old name: VHD-VAL-PARENT-011
  - Where it comes from: vhd-spec Parent Locator Entries
- **the parent s file name holds a surrogate** (valid): The parent's file name holds a surrogate pair, in Parent Unicode Name and in the locators
  - Reason: Another value of the same string.
  - Mistake of a careless reader: A reader that converts each 16-bit unit on its own gets every other name right but breaks this one and reports the parent as missing
  - Same as: VHD-VAL-PARENT-005
  - Old name: VHD-VAL-PARENT-006
  - Where it comes from: vhd-spec Dynamic Disk Header
- **the parent was written after the child was** (damage): The parent was written after the child was made (vhd-util coalesce of another child): same Unique Id, other data, modification time newer than the child's Parent Time Stamp. Written: the parent's data; not written: anything in the child
  - Reason: Its answer "refuses" is wrong: Windows opens it and reads the parent as it is now.
  - Mistake of a careless reader: A reader that ignores the time stamp mixes changed parent sectors with the child's and reports nothing
  - Same as: VHD-VAL-PARENT-001
  - Old name: VHD-DMG-PARENT-012
  - Where it comes from: vhd-spec Modification of Parent Hard Disk Image
- **the platform data offset of one locator lies** (guard): The Platform Data Offset of one locator lies behind the end of the file, all else right, checksum included
  - Reason: Guard, not realistic: the offset stands under the header's checksum.
  - Mistake of a careless reader: A reader that does not test the offset against the file reads outside it and crashes, or takes the bytes of an earlier buffer as a path
  - Old name: VHD-GRD-PARENT-020
  - Where it comes from: blktap:vhd/lib/libvhd.c:1717 vhd_parent_locator_read

### SIZE: disk size, geometry and file length (fixed layout included)

- **a fixed disk with a sound end footer** (guard): A fixed disk with a sound end footer whose Current Size is many sectors larger than the whole file
  - Reason: Guard, not realistic: no operation is known that leaves a sound end footer behind too little data.
  - Mistake of a careless reader: A reader that does not compare the size with the length of the file reads past its end, so the user sees a crash, or unfilled buffers as disk data
  - Old name: VHD-GRD-SIZE-007
  - Where it comes from: vhd-spec Fixed Hard Disk Image
- **a footer whose current size is near 2** (guard): A footer whose Current Size is near 2^64 in a disk whose file is small, checksum right
  - Reason: Guard, not realistic: a wild size under the footer's checksum.
  - Mistake of a careless reader: A reader that adds the footer or rounds the size up wraps to a small number, or allocates by the size, so the user sees a crash, a huge allocation or reads outside the file
  - Old name: VHD-GRD-SIZE-006
  - Where it comes from: 7zip:CPP/7zip/Archive/VhdHandler.cpp:125 CFooter::Parse
- **a footer whose cylinders heads and sectors per** (guard): A footer whose cylinders, heads and sectors per track are 0 while Current Size is right and not zero; checksum right
  - Reason: Guard, not realistic: no program is known to write geometry 0 on a disk with a size.
  - Mistake of a careless reader: A reader that divides by heads or sectors per track crashes, and one that sizes the disk by the geometry shows an empty disk
  - Old name: VHD-GRD-SIZE-003
  - Where it comes from: vhd-spec Appendix: CHS Calculation
- **a small disk with geometry 65535 x 16** (valid): A small disk with geometry 65535 x 16 x 255 and a much smaller Current Size (qemu-img force_size)
  - Reason: Geometry and size disagree the other way.
  - Mistake of a careless reader: A reader that holds the geometry against the size and wants it no larger refuses a sound disk as corrupt
  - Same as: VHD-VAL-SIZE-001
  - Old name: VHD-VAL-SIZE-002
  - Where it comes from: qemu:block/vpc.c:944 calculate_rounded_image_size
- **geometry larger than current size**: A footer whose geometry gives more sectors than Current Size
  - Reason: A3: the same mistake as the maximum geometry on a small disk with another value, and that one has a writer
  - Mistake of a careless reader: A reader that holds the geometry against the size refuses the disk, and one that takes the size from the geometry shows the footer or other bytes as disk sectors
  - Same as: VHD-VAL-SIZE-001
  - Where it comes from: qemu:block/vpc.c:337 vpc_open

### Other

- **bitmap sector zeroed**: A block's bitmap reads as zeros while its data sectors hold written data
  - Reason: A3: on disk it is a clear bit over non-zero data and nothing marks the loss, so it is the same image and the same mistake; the cause (bitmap-sector-zeroed) can be named in that record
  - Mistake of a careless reader: A reader that ignores the bitmap returns the bytes under the clear bits instead of zeros
  - Where it comes from: vhd-spec Block Allocation Table and Data Blocks
- **current size above 2040 GiB**: A dynamic disk with Current Size above 2^32 sectors, its table consistent with the size
  - Reason: A3 and B: the text allows at most 2040 GB, no writer passes it, and qemu, 7-Zip and VirtualBox refuse it, so it is no leniency and 32-bit sector numbers are no mistake within the format; what is left is the one guard for a Current Size too large for the arithmetic
  - Mistake of a careless reader: A reader that keeps sector numbers in too few bits wraps and returns the data of low sectors for high ones
  - Where it comes from: qemu:block/vpc.c:349 vpc_open
- **impossibly large block size**: Block Size is 0x80000000 or more
  - Reason: Rule 3: same sentence; the only power of two in the range, 2 GiB, is allowed by the specification and is the image of the other line
  - Mistake of a careless reader: A reader that allocates a buffer by the block size, or adds bitmap and block in 32 bits, takes huge memory or overflows
  - Where it comes from: virtualbox:src/VBox/Storage/VHD.cpp:775 vhdLoadDynamicDisk
- **letter case differs between the stored parent path** (valid): Letter case differs between the stored parent path and the name of the parent file
  - Reason: Owner, 2026-12-31: no case; the form is in the file names and not in the disk, and on Linux not found is a right answer.
  - Mistake of a careless reader: A reader on a file system that tells letter case apart reports the parent as missing
- **Mac alias locator only**: The only locator is code Mac with an alias blob, with the parent name in the header
  - Reason: A3: an alias blob gives no path, so what is asked is the fallback to the name, the same sentence
  - Mistake of a careless reader: A reader that needs a locator with a path refuses a chain that the name in the header resolves
  - Where it comes from: vhd-spec Parent Locator Entries
- **reserved locator with zero data length**: A locator entry with code, space and offset but Platform Data Length 0, beside a sound locator
  - Reason: A3: a zeroed locator sector gives the same empty path and the same mistake, with a named cause; the zero length is only VirtualBox's state before it stores the parent
  - Mistake of a careless reader: A reader that resolves the empty path opens the directory or fails instead of going on to the next locator or the name
  - Where it comes from: virtualbox:src/VBox/Storage/VHD.cpp:1063 vhdAllocateParentLocators
- **zero entries for a nonzero size**: Max Table Entries is 0 while Current Size is not 0
  - Reason: Rule 3: 0 is another value of the same mistake, a table smaller than the size needs; one comparison of index and count catches both
  - Mistake of a careless reader: A reader that does not compare the block index with the entry count indexes an empty table and crashes
  - Where it comes from: virtualbox:src/VBox/Storage/VHD.cpp:783 vhdLoadDynamicDisk
