# lvm-thin-damaged

**Facts** (generated from the build log and the tally): a 160 MiB image.

Nine thin pools in one group, six with one thing wrong in the metadata superblock. Three do not activate: `thin-002` has a stale
checksum (lvm2's own thin_check stops it before the kernel sees it), `thin-003` a wrong magic and `thin-003.blocknr` a wrong block
number, which the kernel refuses although thin_check 1.3.5 accepts both. `thin-008` and `thin-140` carry needs_check and `thin-009` an
unknown flag bit; all three still open. `thin-023.empty`, `.part` and `.full` are sound and differ in how full their data is.
