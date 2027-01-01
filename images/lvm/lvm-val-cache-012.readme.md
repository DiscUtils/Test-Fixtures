# lvm-val-cache-012

**Facts** (generated from the build log and the tally): a 4200 MiB image.

A cache pool of 4 GiB with 32 KiB chunks. Its mapping array has more blocks than one node of the array's tree can name, so the root is an inner node over leaves. Newer blocks that only the cache has lie at the start and behind the first leaf: a reader that takes the root for a leaf, or knows one level only, gives the origin's old bytes there.
