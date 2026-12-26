# fat-inv-fsinfo-003-b0

**Facts** (generated from the build log and the tally): a 40 MiB image.

FSInfo counts more free clusters than the volume has. The mount trusts the count. What a careless reader does with it: gives the free count of FSInfo, also one above the number of clusters.
