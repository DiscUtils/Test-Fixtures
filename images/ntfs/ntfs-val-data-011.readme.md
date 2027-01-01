# ntfs-val-data-011

**Facts** (generated from the build log and the tally): an image.

A 7 GiB volume, stored sparse, on which a file has its data above byte 4 GiB. It catches a reader that keeps a byte offset in 32 bits and so reads from 4 GiB lower, where it finds other bytes than the file's. The file was placed by preallocating it behind fillers that were removed afterwards; its content is a fixed pattern.
