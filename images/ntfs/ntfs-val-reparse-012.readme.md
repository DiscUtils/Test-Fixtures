# ntfs-val-reparse-012

**Facts** (generated from the build log and the tally): a 16 MiB image.

A symbolic link made by ntfs3 whose reparse value lies outside the record. ntfs3 does not know the tag when it later renews the folder entry and writes 0 there.
