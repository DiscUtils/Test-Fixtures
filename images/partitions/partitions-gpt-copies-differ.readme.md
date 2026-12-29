# partitions-gpt-copies-differ

**Facts** (generated from the build log and the tally): a 64 MiB image.

Both copies valid but different (update interrupted after the backup was written): the backup has a partition the older primary lacks. What a careless reader does with it: prefers the backup because it is the newer copy, or rejects the table because the copies differ: returns a third partition (LBA 49152, 4096 sectors) the valid primary does not have, or none.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
