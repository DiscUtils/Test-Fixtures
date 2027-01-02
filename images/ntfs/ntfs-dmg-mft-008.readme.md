# ntfs-dmg-mft-008

**Facts** (generated from the build log and the tally): an image.

An edit of ntfs-val-srv-base for NTFS-DMG-MFT-008: record 0 of the file table is zeroed; its mirror is untouched. It exists to catch this mistake: a reader that never consults the mirror refuses the whole volume; a right one reads the volume through mirror record 0. Microsoft's description of NTFS says so, and Windows does it. ntfs3, ntfs-3g, libfsntfs and The Sleuth Kit do not: they refuse the volume.

Observed on Windows Server 2025: a read-only attach is refused (ERROR_WRITE_PROTECT); on a writable child it reads the whole volume with no error.
