# ntfs-dmg-record-023

**Facts** (generated from the build log and the tally): an image.

One lost write: the folder's block that no longer names a deleted file never reached the disk, while the record of that file was already another's. The older block is whole, so only the sequence number of the reference tells that the name is dead. Put back from the bytes that the job of `ntfs-val-srv-ordinary` read before the deletion.
