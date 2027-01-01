# lvm-val-seg-written

**Facts** (generated from the build log and the tally): a 300 MiB image.

How an LV is put together from extents: stripes of several sizes, segments with gaps, in falling order and across PVs, and targets stacked on each other. The generated content differs in every block, so a segment placed wrongly shows at once. One volume is larger than 2^32 sectors: a zero segment of 2.5 TiB with a striped extent behind it.
