# vmdk-val-chain-007

**Facts:** files `child/disk.vmdk` (image, 131072 bytes), `base/parent.vmdk` (parent, 262144 bytes). It is a disk of 64 MiB with 512-byte sectors: the parent's content at 0+65536; the disk's own content at 65536+65536; the parent's content at 50331648+65536; zeros elsewhere.

**A full path:** the disk names its parent by a full path alone, and the stored file has a placeholder there (`full_path` in the manifest). `lay-out.py` puts the real path in; or intercept the lookup, see `docs/using-the-sets.md`.

VMDK-VAL-CHAIN-007: The hint is an absolute path with /. A reader that joins it to the child's folder finds no parent.

Confirmed by qemu-img, qemu-io. libvmdk: refuses (vmdkmount 20260714 Unable to open source images(s). libcfile_file_open_with_error_code: no such file: child<the full path>. libcfile_file_open: unable to open file. libbfio_file_io_handle_open: unable to open file: child<the full path>. libbfio_handle_open: unable to open handle. libvmdk_handle_open_file_io_handle: unable to open file IO handle. libvmdk_handle_open: unable to open handle using a f). 7zip: refuses (7-Zip reads no child disk, sound or not). No VMware program has read it.
