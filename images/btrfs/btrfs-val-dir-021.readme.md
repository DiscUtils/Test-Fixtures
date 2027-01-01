# btrfs-val-dir-021

**Facts** (generated from the build log and the tally): a 128 MiB image.

The size field of a folder with three files is 0. The size of a folder is a sum over its names that Linux needs only when it removes the folder; the names are found by their items. A reader that takes the size for the amount of data to read shows an empty folder.
