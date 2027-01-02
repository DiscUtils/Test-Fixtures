# ntfs-val-mft-001

**Facts** (generated from the build log and the tally): an image.

A volume that was filled before thousands of small files were made, so that the MFT file lies in several runs. It catches a reader that computes a record as the MFT start plus number times size, which loses the files whose records lie in later runs.
