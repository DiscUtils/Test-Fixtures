# ntfs-val-nt4-converted

**Facts** (generated from the build log and the tally): an image.

A FAT volume that NT 4.0 turned into NTFS, which differs from a formatted one: a user's files begin at record 17, the folder's index blocks are smaller than the boot sector says, and the list of bad clusters begins at cluster -1. Windows Server 2025 reads it on a writable child, where it makes the version 3.1; the image keeps what NT 4.0 wrote.
