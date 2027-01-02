# ntfs-dmg-attrlist-013

**Facts** (generated from the build log and the tally): an image.

Lost writes: the record of a file and its attribute list are the older versions, from before some streams were deleted, and one of the records that the list names already belongs to another file. Both are whole, so only the sequence numbers of the list's entries tell it. Put back from the bytes that the job of `ntfs-val-srv-more` read before the deletion.
