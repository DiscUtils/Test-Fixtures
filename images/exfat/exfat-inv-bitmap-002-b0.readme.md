# exfat-inv-bitmap-002-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-BITMAP-002: allocation bitmap entry of the root (identifier 0) FirstCluster@20 u32le 0. The mistake it shows: Computes a sector from the index without a check and shows a free count read from unrelated sectors (3584 free) in place of a refusal. Right: as Linux (rules.md section 7): the mount is refused. fsck.exfat makes no repair and exits 4. relan refuses with -EIO. FirstCluster past the last cluster is the same test and is refused too (run). A run that passes the last cluster needs a bitmap of more than one cluster (or an oversize DataLength): Linux refuses it, fsck.exfat is unobserved (trace).

This does not hold here: FirstCluster of the Allocation Bitmap entry lies in 2..ClusterCount+1 and the clusters holding the bitmap end inside the cluster heap. What a careless reader does with it: computes a sector from the index without a check and shows a free count read from unrelated sectors (3584 free) in place of a refusal.
