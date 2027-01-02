# vmdk-val-stream-large

**Facts:** files `disk.vmdk` (image, 134556672 bytes). It is a disk of 2097184 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1048576+65536; the disk's own content at 2199024304128+65536; zeros elsewhere.

VMDK-VAL-HEADER-022: streamOptimized extent with a header capacity above 2^32 sectors, data before and behind that bound. keeps the 64-bit capacity of the header in 32 bits, so it shows a disk that is too small and loses the data behind the bound.

Confirmed by qemu-img, qemu-io, libvmdk. qemu is the writer too. 7zip: refuses (7-Zip reads no stream without a marker before its tables, sound or not). No VMware program has read it.
