# exfat-root-unknown-entries

**Facts** (generated from the build log and the tally): a 64 MiB image.

Unknown benign sets in the root, ahead of the bitmap and up-case entries and between the files. What a careless reader does with it: stops at or rejects the unknown entry, or reads its secondaries as further objects, so system entries are not found or the root listing fails or holds an extra or garbled name. exfat-spec section 8.2: unrecognized benign primaries are not to be modified, which fsck.exfat does not honour. relan treats every unknown type as an error: the mount fails -EIO. Set A lies ahead of the bitmap and up-case entries, set B among the file sets.
