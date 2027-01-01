# vhdx-chk-parent-001

**Facts:** files `disk.vhdx` (image, 5242880 bytes), `parent.vhdx` (parent, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the disk at 5242880+65536; an error for every sector of 0+5242880, 5308416+3080192.

**Two answers are right:** the disk is refused with an error, or it reads exactly as the listing.

VHDX-CHK-PARENT-001: A differencing disk whose LocatorType is a GUID other than B04AEFB7-D19E-4A81-B789-25B8E9445913; all else sound. A reader that does not check the type reads the keys of an unknown layout as VHDX keys and follows a parent it cannot identify; its user sees another file's data as the parent's instead of a refusal.

Read by Windows Server 2025, with an error, as expected.
