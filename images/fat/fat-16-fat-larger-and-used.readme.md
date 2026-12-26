# fat-16-fat-larger-and-used

**Facts** (generated from the build log and the tally): a 16 MiB image.

FATs with room for more clusters than there are; the entries behind the last cluster say bad. What a careless reader does with it: takes the entries that are not 0 in the whole FAT, past the last cluster, for used clusters.
