# ntfs-val-mft-004

**Facts** (generated from the build log and the tally): an image.

An edit of ntfs-val-lnx-base for NTFS-VAL-MFT-004: a copied record lies past the initialized size of the MFT. A reader that walks to the data or allocated size lists a file GHOSTFIL that does not exist. Windows Server 2025 does not list it.
