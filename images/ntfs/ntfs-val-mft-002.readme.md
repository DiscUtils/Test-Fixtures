# ntfs-val-mft-002

**Facts** (generated from the build log and the tally): a 16 MiB image.

A volume whose MFT file has an attribute list, so that later records are mapped only by an extension record. It catches a reader that maps the MFT from record 0 alone and so cannot reach the files whose records lie behind that first extent.
