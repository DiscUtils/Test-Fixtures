# libvhdi 20261228: reader trace for VHD

Source `libvhdi` 20261228 (commit c155f046). Read-only; nothing run. Tools: `vhdiinfo` (one file), `vhdimount` (opens the parent chain). Spec references `vhd-spec ...` are from the web notes and are not checked by the citation gate. "Run-time result" claims not settled by code are `unobserved`.

## check: file type detection

- Open reads a VHDX file identifier at offset 0 first; on no match (`0`) the file is taken as VHD without further detection. `libvhdi:libvhdi/libvhdi_file.c:1160 libvhdi_internal_file_open_read`
- A VHD (e.g. fixed) whose offset 0 holds `vhdxfile` is therefore read as VHDX (payload data can trigger it). `libvhdi:libvhdi/libvhdi_file_information.c:197 libvhdi_file_information_read_data`
- The separate signature check (`check_file_signature`, not used by open) looks for `vhdxfile` at 0, then `conectix` at end-512. `libvhdi:libvhdi/libvhdi_support.c:431 libvhdi_check_file_signature_file_io_handle`

## check: footer location and choice

- Only the 512 bytes at `file_size - 512` are read. `libvhdi:libvhdi/libvhdi_file.c:1223 libvhdi_internal_file_open_read`
- The footer copy at offset 0 is never read ("TODO check copy of file footer"): no fallback when the end footer is damaged, no comparison of the two. `libvhdi:libvhdi/libvhdi_file.c:1242 libvhdi_internal_file_open_read`
- A 511-byte footer (vhd-spec Hard Disk Footer Format) is not handled: at end-512 the cookie is shifted by one byte, so the open is refused. `libvhdi:libvhdi/libvhdi_file_footer.c:203 libvhdi_file_footer_read_data`
- A cookie other than `conectix` refuses the open. `libvhdi:libvhdi/libvhdi_file_footer.c:203 libvhdi_file_footer_read_data`

## check: footer checksum

- The checksum is read and never verified; a wrong footer checksum is accepted (more than vhd-spec Checksum allows). `libvhdi:libvhdi/libvhdi_file_footer.c:234 libvhdi_file_footer_read_data`

## check: footer fields

- File Format Version must be exactly 0x00010000, else refused. `libvhdi:libvhdi/libvhdi_file_footer.c:388 libvhdi_file_footer_read_data`
- Disk Type must be 2, 3 or 4; 0, 1, 5, 6 and others are refused. `libvhdi:libvhdi/libvhdi_file_footer.c:400 libvhdi_file_footer_read_data`
- Fixed: Data Offset must be all 64 bits set (-1); 0x00000000FFFFFFFF is refused. `libvhdi:libvhdi/libvhdi_file_footer.c:414 libvhdi_file_footer_read_data`
- Dynamic and differencing: Data Offset must be >= 512 as a signed value; no alignment or upper bound check. `libvhdi:libvhdi/libvhdi_file_footer.c:430 libvhdi_file_footer_read_data`
- Disk size is Current Size; sector size is always 512. `libvhdi:libvhdi/libvhdi_file_footer.c:225 libvhdi_file_footer_read_data` `libvhdi:libvhdi/libvhdi_file.c:1223 libvhdi_internal_file_open_read`
- Features, Original Size, geometry, Saved State, creator fields and time stamp are not used (printed in debug output only). `libvhdi:libvhdi/libvhdi_file_footer.c:266 libvhdi_file_footer_read_data`
- Saved State does not stop reading; the flag is ignored. `libvhdi:libvhdi/libvhdi_file_footer.c:376 libvhdi_file_footer_read_data`
- Unique Id is kept as the disk identifier. `libvhdi:libvhdi/libvhdi_file_footer.c:237 libvhdi_file_footer_read_data`

## check: dynamic header

- Read at the footer's Data Offset for every non-fixed disk. `libvhdi:libvhdi/libvhdi_file.c:1240 libvhdi_internal_file_open_read`
- Cookie `cxsparse` and Header Version 0x00010000 are required. `libvhdi:libvhdi/libvhdi_dynamic_disk_header.c:221 libvhdi_dynamic_disk_header_read_data` `libvhdi:libvhdi/libvhdi_dynamic_disk_header.c:451 libvhdi_dynamic_disk_header_read_data`
- The header checksum is read only for debug output, never verified (more than vhd-spec: bad checksum means corrupt). `libvhdi:libvhdi/libvhdi_dynamic_disk_header.c:372 libvhdi_dynamic_disk_header_read_data`
- Its own Data Offset is read and not checked. `libvhdi:libvhdi/libvhdi_dynamic_disk_header.c:245 libvhdi_dynamic_disk_header_read_data`
- Block Size must be nonzero and a multiple of 512; power of two is not checked (TODO), so other sizes are accepted. `libvhdi:libvhdi/libvhdi_dynamic_disk_header.c:463 libvhdi_dynamic_disk_header_read_data`
- Table Offset is taken unchecked. `libvhdi:libvhdi/libvhdi_dynamic_disk_header.c:239 libvhdi_dynamic_disk_header_read_data`

## check: BAT

- Entry count is Max Table Entries (0 is refused). It is not compared with disk size / block size: more entries than needed are accepted; with fewer, a later block's entry is read from whatever follows the table (lookups are by block number without bound). `libvhdi:libvhdi/libvhdi_file.c:1953 libvhdi_internal_file_open_read_block_allocation_table` `libvhdi:libvhdi/libvhdi_block_allocation_table.c:563 libvhdi_block_allocation_table_read_element_data`
- Entries are read on demand, 4 bytes at Table Offset + 4n, big-endian; 0xFFFFFFFF is unallocated, any other value is a sector number with no range check. `libvhdi:libvhdi/libvhdi_block_descriptor.c:275 libvhdi_block_descriptor_read_table_entry_data`
- Data starts at entry*512 + bitmap size; the bitmap is at entry*512. `libvhdi:libvhdi/libvhdi_block_descriptor.c:281 libvhdi_block_descriptor_read_table_entry_data`
- No check for overlap, entries pointing past the file end (a short read then fails) or into the headers. `libvhdi:libvhdi/libvhdi_file.c:2348 libvhdi_internal_file_read_buffer_from_file_io_handle`
- Build with debug output and verbose: the whole table is read at open (with a bitmap-size shift added to the offset), so a short file can refuse the open there; other builds skip this. `libvhdi:libvhdi/libvhdi_block_allocation_table.c:314 libvhdi_block_allocation_table_read_file_io_handle`
- A failure while reading an entry or bitmap returns 1 from the element reader (error swallowed at that level); what the caller then does is `unobserved`. `libvhdi:libvhdi/libvhdi_block_allocation_table.c:766 libvhdi_block_allocation_table_read_element_data`
- Block descriptors are cached (8 entries). `libvhdi:libvhdi/libvhdi_definitions.h.in:97 LIBVHDI_MAXIMUM_CACHE_ENTRIES_BLOCK_DESCRIPTORS`

## check: sector bitmap

- Bitmap size is block_size / 4096 rounded up to 512 bytes (bits lost for block sizes not a multiple of 4096; size 0 for blocks under 4096 bytes, which then errors). `libvhdi:libvhdi/libvhdi_block_allocation_table.c:243 libvhdi_block_allocation_table_read_file_io_handle` `libvhdi:libvhdi/libvhdi_block_descriptor.c:750 libvhdi_block_descriptor_read_sector_bitmap_file_io_handle`
- Bits are most-significant first within a byte (vhd-spec leaves the order unstated). `libvhdi:libvhdi/libvhdi_block_descriptor.c:538 libvhdi_block_descriptor_read_sector_bitmap_data`
- The bitmap is honoured for dynamic disks too: a 0 bit reads zeros (parent for differencing). `libvhdi:libvhdi/libvhdi_block_descriptor.c:600 libvhdi_block_descriptor_read_sector_bitmap_data` `libvhdi:libvhdi/libvhdi_file.c:2369 libvhdi_internal_file_read_buffer_from_file_io_handle`
- Unused BAT entry: the whole block is unallocated. `libvhdi:libvhdi/libvhdi_block_descriptor.c:762 libvhdi_block_descriptor_read_sector_bitmap_file_io_handle`
- At most 16384 sector runs per block; more refuses the block. `libvhdi:libvhdi/libvhdi_block_descriptor.c:571 libvhdi_block_descriptor_read_sector_bitmap_data`

## check: read path

- Differencing with no parent set: seek and read fail. `libvhdi:libvhdi/libvhdi_file.c:2175 libvhdi_internal_file_read_buffer_from_file_io_handle`
- Offsets at or past the disk size return 0 bytes; reads are clipped to the disk size. `libvhdi:libvhdi/libvhdi_file.c:2222 libvhdi_internal_file_read_buffer_from_file_io_handle` `libvhdi:libvhdi/libvhdi_file.c:2315 libvhdi_internal_file_read_buffer_from_file_io_handle`
- Fixed disks: virtual offset equals file offset; file length is not checked against size+512 (a short file gives a read error, extra bytes are ignored). `libvhdi:libvhdi/libvhdi_file.c:2230 libvhdi_internal_file_read_buffer_from_file_io_handle`
- Unallocated runs read zeros without a parent, else from the parent at the same virtual offset; a parent shorter than the child gives a short read, hence an error. `libvhdi:libvhdi/libvhdi_file.c:2369 libvhdi_internal_file_read_buffer_from_file_io_handle` `libvhdi:libvhdi/libvhdi_file.c:2397 libvhdi_internal_file_read_buffer_from_file_io_handle`

## check: parent identity

- The child's Parent Unique ID must equal the parent's footer Unique Id, else set_parent fails. Parent time stamp is not checked. `libvhdi:libvhdi/libvhdi_file.c:2992 libvhdi_file_set_parent_file`
- The parent's sector size and disk size are not compared. `libvhdi:libvhdi/libvhdi_file.c:2882 libvhdi_file_set_parent_file`

## check: parent name and locators

- The parent name comes only from the dynamic header's Parent Unicode Name, decoded as UTF-16 big-endian. `libvhdi:libvhdi/libvhdi_dynamic_disk_header.c:275 libvhdi_dynamic_disk_header_read_data` `libvhdi:libvhdi/libvhdi_dynamic_disk_header.c:420 libvhdi_dynamic_disk_header_read_data`
- The 8 parent locator entries are never parsed (debug print only): W2ku/W2ru/MacX and their data are ignored. `libvhdi:libvhdi/libvhdi_dynamic_disk_header.c:437 libvhdi_dynamic_disk_header_read_data`
- An unterminated 512-byte name is taken as 512 bytes plus 2 more (into the locator area). `libvhdi:libvhdi/libvhdi_dynamic_disk_header.c:275 libvhdi_dynamic_disk_header_read_data`
- An empty name on a differencing disk fails `vhdimount`. `libvhdi:vhditools/mount_handle.c:579 mount_handle_open_parent`
- `vhdimount` cuts the name at the last backslash and looks only in the child's directory for that file name (directories, relative or absolute, are ignored; "/" separators are not cut). `libvhdi:vhditools/mount_handle.c:636 mount_handle_open_parent`
- Grandparents are opened recursively from the same top child directory; there is no depth limit or cycle check (identity is compared only after recursion). `libvhdi:vhditools/mount_handle.c:722 mount_handle_open_parent`
- A missing parent file fails the whole open in `vhdimount`; `vhdiinfo` opens only the given file. `libvhdi:vhditools/mount_handle.c:705 mount_handle_open_parent` `libvhdi:vhditools/info_handle.c:246 info_handle_open_input`

## check: log and writing

- VHD has no log; libvhdi opens read-only and writes nothing (write access is reserved). `libvhdi:libvhdi/libvhdi_definitions.h.in:52 LIBVHDI_ACCESS_FLAGS`

## check: split files

- The code has no split-file (`.v01`) handling: only the given file is opened. `libvhdi:libvhdi/libvhdi_file.c:1073 libvhdi_internal_file_open_read`
