# vmdk-val-header-004

**Facts:** files `disk.vmdk` (image, 196608 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1048576+65536; zeros elsewhere.

VMDK-VAL-HEADER-004: Flag bit 0 clear, the four newline bytes zero. A reader that tests the bytes without looking at the flag (libvmdk) refuses a sound disk.

Confirmed by qemu-img, qemu-io, 7zip. qemu is the writer too. libvmdk: refuses (vmdkmount 20260714 Unable to open source images(s). libvmdk_extent_file_read_file_header_data: unsupported single end of line character. libvmdk_extent_file_read_file_header_file_io_handle: unable to read file header data. libvmdk_internal_handle_open_read: unable to read extent file header. libvmdk_handle_open_file_io_handle: unable to read from file IO handle. libvmdk_handle_open: unable to open). No VMware program has read it.
