# reiser3-val-36-std

**Facts** (generated from the build log and the tally): a 64 MiB image.

A 3.6 volume with the standard log: a folder of 400 files, a file with a tail and one of many blocks. A reader that looks for the superblock elsewhere than at byte 65536 or does not know the magic ReIsEr2Fs does not recognise the volume; its user sees no file system.
