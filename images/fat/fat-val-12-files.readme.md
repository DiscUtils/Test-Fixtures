# fat-val-12-files

**Facts** (generated from the build log and the tally): a 1440 KiB image.

Files of every size against a cluster on FAT12; what lies behind a file's end in its last cluster is text. What a careless reader does with it: takes the last cluster for one outside the volume, numbering the clusters from 2 but counting from 0; gives an error for a file without a first cluster, an empty one too; takes the length of the chain for the size of a file.
