# ntfs-val-mft-003

**Facts** (generated from the build log and the tally): an image.

An edit of ntfs-lnx-base-c512 for NTFS-VAL-MFT-003: the record of the root folder is split over two runs of the MFT, which is valid with 512-byte clusters. A reader that reads it as one block fails on its second half. Windows Server 2025 lists the volume as on the base.
