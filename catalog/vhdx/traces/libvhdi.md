# libvhdi 20261228: reader trace for VHDX

Source `libvhdi` 20261228 (commit c155f046). Read-only; nothing run. `ms-vhdx` pointers are from the web notes and are not checked by the citation gate. Run-time results that code does not settle are `unobserved`.

## check: file type identifier

- The signature `vhdxfile` at offset 0 selects VHDX; otherwise the file is treated as VHD. Creator is not used. `libvhdi:libvhdi/libvhdi_file_information.c:197 libvhdi_file_information_read_data` `libvhdi:libvhdi/libvhdi_file.c:1160 libvhdi_internal_file_open_read`

## check: header signature and version

- Both headers (64 KiB, 128 KiB) are read and each must have `head` and Version 1; a bad one refuses the open although the other is valid (less than ms-vhdx 2.2.2 allows). `libvhdi:libvhdi/libvhdi_image_header.c:203 libvhdi_image_header_read_data` `libvhdi:libvhdi/libvhdi_image_header.c:383 libvhdi_image_header_read_data` `libvhdi:libvhdi/libvhdi_file.c:1505 libvhdi_internal_file_open_read_image_header`

## check: header checksum

- Checksum is read and never verified: a header with a wrong CRC-32C is used, even the newer one (more than ms-vhdx 2.2.2). `libvhdi:libvhdi/libvhdi_image_header.c:217 libvhdi_image_header_read_data`

## check: header choice

- The second header is used only if its SequenceNumber is strictly greater; on equal numbers the first is used (ms-vhdx does not define equal). `libvhdi:libvhdi/libvhdi_file.c:1555 libvhdi_internal_file_open_read_image_header`
- FileWriteGuid is not used; DataWriteGuid of the chosen header is the disk's identifier. `libvhdi:libvhdi/libvhdi_image_header.c:229 libvhdi_image_header_read_data` `libvhdi:libvhdi/libvhdi_file.c:3457 libvhdi_file_get_identifier`

## check: log

- The log is never read or replayed. LogGuid, LogVersion, LogLength and LogOffset are only printed in debug output, so a dirty file opens and returns the on-disk state (ms-vhdx 2.3.3 requires refusing when replay is impossible). `libvhdi:libvhdi/libvhdi_image_header.c:326 libvhdi_image_header_read_data` `libvhdi:libvhdi/libvhdi_image_header.c:365 libvhdi_image_header_read_data`

## check: region table

- Both copies (192 KiB, 256 KiB) are read; each needs `regi`, EntryCount <= 2047 and a correct CRC-32C over 64 KiB, so one bad copy refuses the open (no fallback). `libvhdi:libvhdi/libvhdi_region_table_header.c:197 libvhdi_region_table_header_read_data` `libvhdi:libvhdi/libvhdi_region_table.c:326 libvhdi_region_table_read_file_io_handle` `libvhdi:libvhdi/libvhdi_file.c:1695 libvhdi_internal_file_open_read_region_table`
- Only the first copy is used; the second is discarded uncompared (TODO). `libvhdi:libvhdi/libvhdi_file.c:1710 libvhdi_internal_file_open_read_region_table`
- Required, alignment, overlap, Length and duplicate GUIDs are not checked; unknown regions, required or not, are ignored (ms-vhdx 2.2.3.2 says refuse unknown required). The first matching GUID is used. `libvhdi:libvhdi/libvhdi_region_table_entry.c:210 libvhdi_region_table_entry_read_data` `libvhdi:libvhdi/libvhdi_region_table.c:413 libvhdi_region_table_get_entry_by_type_identifier`
- A missing Metadata or BAT region refuses the open. `libvhdi:libvhdi/libvhdi_file.c:1802 libvhdi_internal_file_open_read_metadata_values` `libvhdi:libvhdi/libvhdi_file.c:1983 libvhdi_internal_file_open_read_block_allocation_table`

## check: metadata table

- 64 KiB table: signature `metadata`, EntryCount <= 2047. Reserved fields and flags (IsUser, IsVirtualDisk, IsRequired) are not acted on. `libvhdi:libvhdi/libvhdi_metadata_table_header.c:197 libvhdi_metadata_table_header_read_data` `libvhdi:libvhdi/libvhdi_metadata_table_header.c:253 libvhdi_metadata_table_header_read_data` `libvhdi:libvhdi/libvhdi_metadata_table_entry.c:267 libvhdi_metadata_table_entry_read_data`
- Every entry offset must be >= 64 KiB; no in-region or overlap check. `libvhdi:libvhdi/libvhdi_metadata_table_entry.c:287 libvhdi_metadata_table_entry_read_data`
- An entry with Length 0 refuses the open, for any item including unknown ones (ms-vhdx 2.6.1.2 allows present-but-empty items, with Offset 0, which the offset check also refuses). `libvhdi:libvhdi/libvhdi_metadata_values.c:811 libvhdi_metadata_values_read_item_file_io_handle`
- Every item is read; unknown items (required or not) are ignored (more than ms-vhdx 2.6.1.2). A user item with a known GUID is treated as the system item. Duplicates: the later value wins, except a second parent locator name, which errors. `libvhdi:libvhdi/libvhdi_metadata_values.c:455 libvhdi_metadata_values_read_item_data` `libvhdi:libvhdi/libvhdi_metadata_values.c:172 libvhdi_metadata_values_read_parent_locator_item_data`
- Required items are not checked as present: missing File Parameters (block size 0), Logical Sector Size or Virtual Disk Size fail later at BAT setup; Physical Sector Size and Disk ID may be absent. `libvhdi:libvhdi/libvhdi_file.c:1939 libvhdi_internal_file_open_read_block_allocation_table` `libvhdi:libvhdi/libvhdi_block_allocation_table.c:223 libvhdi_block_allocation_table_read_file_io_handle` `libvhdi:libvhdi/libvhdi_block_allocation_table.c:69 libvhdi_block_allocation_table_initialize`
- Known items must have exact lengths (File Parameters 8, sizes 4 or 8, ID 16). `libvhdi:libvhdi/libvhdi_metadata_values.c:460 libvhdi_metadata_values_read_item_data`

## check: file parameters

- BlockSize must be 1 MiB to 256 MiB and a multiple of 512; power of two is not checked here. `libvhdi:libvhdi/libvhdi_metadata_values.c:494 libvhdi_metadata_values_read_item_data`
- Only flag bits 0 and 1 are kept: 0 dynamic, 1 (LeaveBlockAllocated) "fixed", 2 differencing, 3 (both) refused, although ms-vhdx 2.6.2.1 says bit 0 is ignored with HasParent. Reserved bits are ignored. `libvhdi:libvhdi/libvhdi_metadata_values.c:519 libvhdi_metadata_values_read_item_data`

## check: sector sizes and disk size

- Logical and Physical Sector Size must be 512 or 4096. `libvhdi:libvhdi/libvhdi_metadata_values.c:577 libvhdi_metadata_values_read_item_data` `libvhdi:libvhdi/libvhdi_metadata_values.c:641 libvhdi_metadata_values_read_item_data`
- VirtualDiskSize is taken unchecked (not a multiple of the sector size, no 64 TB limit). `libvhdi:libvhdi/libvhdi_metadata_values.c:735 libvhdi_metadata_values_read_item_data`

## check: BAT layout

- Chunk ratio = 2^23 x sector size / block size; refused unless it divides 1048576. Some non-power-of-two block sizes whose integer quotient is a power of two (e.g. 4193792 with 512-byte sectors) pass. `libvhdi:libvhdi/libvhdi_block_allocation_table.c:255 libvhdi_block_allocation_table_read_file_io_handle` `libvhdi:libvhdi/libvhdi_block_allocation_table.c:271 libvhdi_block_allocation_table_read_file_io_handle`
- Payload entry n is at index (n / ratio)*(ratio+1) + n % ratio, for fixed files too; the bitmap entry of a chunk is at (chunk+1)*(ratio+1)-1. Entries are read on demand from the BAT region offset; the region Length is never used, so a short BAT is read past its end. `libvhdi:libvhdi/libvhdi_block_allocation_table.c:550 libvhdi_block_allocation_table_read_element_data` `libvhdi:libvhdi/libvhdi_block_allocation_table.c:637 libvhdi_block_allocation_table_read_element_data`
- State = bits 0-2, offset = entry >> 20 MiB; reserved bits 3-19 ignored; no alignment, range or overlap check on the offset. `libvhdi:libvhdi/libvhdi_block_descriptor.c:286 libvhdi_block_descriptor_read_table_entry_data`
- Debug build with verbose: the whole BAT is read at open. `libvhdi:libvhdi/libvhdi_block_allocation_table.c:314 libvhdi_block_allocation_table_read_file_io_handle`
- A failed element read returns 1 (error swallowed there); the effect is `unobserved`. `libvhdi:libvhdi/libvhdi_block_allocation_table.c:766 libvhdi_block_allocation_table_read_element_data`

## check: payload block states (fixed and dynamic)

- The sector bitmap offset is forced to -1, so each block is one run: states 0-5 (including reserved 4, 5) are unallocated and read zeros; 6 and 7 read at the entry offset. State 7 is invalid here (ms-vhdx 2.5.1.1), so libvhdi gives it meaning. `libvhdi:libvhdi/libvhdi_block_allocation_table.c:607 libvhdi_block_allocation_table_read_element_data` `libvhdi:libvhdi/libvhdi_block_descriptor.c:762 libvhdi_block_descriptor_read_sector_bitmap_file_io_handle`
- State 6 with offset 0 reads from the start of the file (headers). `libvhdi:libvhdi/libvhdi_file.c:2302 libvhdi_internal_file_read_buffer_from_file_io_handle`

## check: payload block states (differencing)

- Only state 6 skips the bitmap. States 0, 1, 2, 3, 4, 5 and 7 all read the chunk's sector bitmap and treat bits as present or parent. So ZERO and UNMAPPED blocks with clear bits show parent data instead of zeros (against ms-vhdx 2.5.1.1). `libvhdi:libvhdi/libvhdi_block_descriptor.c:762 libvhdi_block_descriptor_read_sector_bitmap_file_io_handle`
- A set bit reads at the payload entry's offset plus the block offset, whatever the state. `libvhdi:libvhdi/libvhdi_file.c:2302 libvhdi_internal_file_read_buffer_from_file_io_handle`
- The bitmap entry's state is ignored: if it is NOT_PRESENT (offset 0), the bytes at (n % ratio) x (block/(8 x sector)) near the start of the file are used as bitmap, and set bits then read the payload offset (0 for a not-present block). The exact data returned is `unobserved`. `libvhdi:libvhdi/libvhdi_block_allocation_table.c:682 libvhdi_block_allocation_table_read_element_data`

## check: sector bitmap

- Per block the reader takes 1048576 / ratio bytes of the chunk's bitmap block, at index (n % ratio) x that size; bits are least-significant first. `libvhdi:libvhdi/libvhdi_block_allocation_table.c:283 libvhdi_block_allocation_table_read_file_io_handle` `libvhdi:libvhdi/libvhdi_block_descriptor.c:542 libvhdi_block_descriptor_read_sector_bitmap_data`
- More than 16384 runs in one block (possible with large blocks) errors. `libvhdi:libvhdi/libvhdi_block_descriptor.c:571 libvhdi_block_descriptor_read_sector_bitmap_data`

## check: read path

- Differencing needs a parent set, or seek and read fail. Reads are clipped to the disk size; unallocated runs read zeros or the parent at the same virtual offset; a shorter parent gives an error. `libvhdi:libvhdi/libvhdi_file.c:2175 libvhdi_internal_file_read_buffer_from_file_io_handle` `libvhdi:libvhdi/libvhdi_file.c:2369 libvhdi_internal_file_read_buffer_from_file_io_handle` `libvhdi:libvhdi/libvhdi_file.c:2397 libvhdi_internal_file_read_buffer_from_file_io_handle`

## check: parent locator

- Locator type must be the VHDX GUID, else refused. Reserved is ignored. `libvhdi:libvhdi/libvhdi_parent_locator_header.c:202 libvhdi_parent_locator_header_read_data`
- Entries must fit the item; key and value offsets must be >= 20 (may point into the entry array) with nonzero lengths inside the item. `libvhdi:libvhdi/libvhdi_parent_locator.c:283 libvhdi_parent_locator_read_data` `libvhdi:libvhdi/libvhdi_parent_locator_entry.c:319 libvhdi_parent_locator_entry_read_key_value_data`
- Keys are matched exactly, case sensitive; the first match wins (duplicates accepted). `libvhdi:libvhdi/libvhdi_parent_locator.c:474 libvhdi_parent_locator_get_entry_by_utf8_key`
- `parent_linkage` is converted to a GUID; a malformed string does not error (returns 1), a missing key leaves the identifier zero. `libvhdi:libvhdi/libvhdi_metadata_values.c:231 libvhdi_metadata_values_read_parent_locator_item_data` `libvhdi:libvhdi/libvhdi_parent_locator_entry.c:662 libvhdi_parent_locator_get_value_as_guid`
- `parent_linkage2` is never read. `libvhdi:libvhdi/libvhdi_metadata_values.c:211 libvhdi_metadata_values_read_parent_locator_item_data`
- The path is `absolute_win32_path`, else `volume_path`, else `relative_path`: the reverse of ms-vhdx 2.6.2.6.3. With none, there is no parent name. `libvhdi:libvhdi/libvhdi_metadata_values.c:247 libvhdi_metadata_values_read_parent_locator_item_data`
- HasParent without a locator item opens; `vhdimount` then fails for the missing name (`unobserved` for the exact message). `libvhdi:vhditools/mount_handle.c:579 mount_handle_open_parent`

## check: parent identity

- The parent's header DataWriteGuid must equal `parent_linkage`, else set_parent fails (no `parent_linkage2` alternative). Sector size and disk size are not compared (ms-vhdx 2.6.2.4 requires equal sector sizes). `libvhdi:libvhdi/libvhdi_file.c:2992 libvhdi_file_set_parent_file` `libvhdi:libvhdi/libvhdi_file.c:2972 libvhdi_file_set_parent_file`

## check: parent lookup

- `vhdimount` keeps only the text after the last backslash of the chosen path and joins it with the child's directory; no other directory or path form is tried. Chains recurse with the same directory and no depth or cycle limit. `libvhdi:vhditools/mount_handle.c:636 mount_handle_open_parent` `libvhdi:vhditools/mount_handle.c:722 mount_handle_open_parent`
- `vhdiinfo` opens only the given file. `libvhdi:vhditools/info_handle.c:246 info_handle_open_input`

## check: writing

- libvhdi writes nothing (no GUID updates, no locator path refresh). `libvhdi:libvhdi/libvhdi_definitions.h.in:52 LIBVHDI_ACCESS_FLAGS`
