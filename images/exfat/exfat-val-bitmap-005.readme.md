# exfat-val-bitmap-005

**Facts** (generated from the build log and the tally): a 16 MiB image.

The allocation bitmap lies at cluster 100, and a file in cluster 2. What a careless reader does with it: assumes the bitmap at cluster 2 and shows a wrong free count. Spec 7.1.3 allows any cluster; Linux and fsck.exfat follow FirstCluster. mkfs.exfat (also with --pack-bitmap) puts it at cluster 2; defrag.exfat moves the root to cluster 2 and the bitmap behind it (cluster 3 on a fresh volume with a one-cluster root), read from the code, not run.
