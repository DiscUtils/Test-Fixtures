# ntfs-dmg-index-013

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. NTFS-DMG-INDEX-013: 512 zero bytes at cluster 517 byte 512. The mistake it shows: a reader that skips the fixup check parses the zeros as entries (a zero length: a loop, or a root listing that ends after the first stride); one that skips a block with a bad stride lists an empty or shortened root without an error. A right reader reports the block as corrupt. Judged: nothing but zeros and the lost entries shows the mistake.

An edit of ntfs-val-lnx-base for NTFS-DMG-INDEX-013: the second stride of an index block of the root is zeros. A reader that skips the fixup check loops or lists a shortened root without an error (judged). Windows Server 2025 cannot open the root.
