# ntfs-val-lnx-compressed

**Facts** (generated from the build log and the tally): a 16 MiB image.

LZNT1 files as ntfs-3g writes them: long back-references, a partial last unit, raw, compressed and all-hole units, and one data run that spans several units. It catches a reader that decides per run rather than per unit, or keeps one length/offset split for a whole chunk. A unit split over several runs is not in it.
