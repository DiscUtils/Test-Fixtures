# ntfs-val-attrlist-009

**Facts** (generated from the build log and the tally): a 16 MiB image.

Files whose first cluster is a piece of its own: each got one cluster, then so many small streams that its record was full, and then grew in another place. ntfs-3g then leaves the first run alone and puts the rest in another record. The files have different numbers of streams, since only some of them fill the record to the last byte.
