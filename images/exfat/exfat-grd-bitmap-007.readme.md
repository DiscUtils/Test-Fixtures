# exfat-grd-bitmap-007

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-GRD-BITMAP-007: allocation bitmap entry of the root (identifier 0) FirstCluster@20 u32le 0. The mistake it shows: Computes a sector from the bitmap's FirstCluster without a check and shows a free count read from unrelated sectors instead of refusing.

This does not hold here: FirstCluster of the Allocation Bitmap entry lies in 2..ClusterCount+1 and the clusters holding the bitmap end inside the cluster heap. What a careless reader does with it: computes a sector from the index without a check and shows a free count read from unrelated sectors (3584 free) in place of a refusal.
