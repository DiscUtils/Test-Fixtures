# squashfs-dmg-super-015

**Facts** (generated from the build log and the tally): a 64 KiB image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-DMG-SUPER-015: --size 65536. The mistake it shows: A reader that does not compare bytes_used with the length of the image takes the missing tables for zeros and shows an empty or garbled root without an error, instead of refusing the volume.

A cut-off image: the image file ends at byte 65536, inside the first data block of /big; the rest of /big, /f and every metadata table (inodes, directories, fragments, ids) lie behind the end, while bytes_used still counts them.
A reader with the mistake a reader that does not compare bytes_used with the length of the image takes the missing bytes for zeros and shows an empty or garbled root without an error; right: the volume is refused (bytes_used > device size).
No reader with a mistake is named for it.
