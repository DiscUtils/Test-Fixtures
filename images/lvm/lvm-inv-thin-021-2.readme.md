# lvm-inv-thin-021-2

**Facts** (generated from the build log and the tally): a 64 MiB image.

The other half of the rule of LVM-INV-THIN-021: the last key of thin1's first mapping leaf is 127, past the next key of its parent, while the first keys agree. A reader that compares only first keys goes on and shows chunk 125 as zeros. thin_check and lvm2 refuse the pool; the checker's repair exits 0 and leaves only thin1, with nothing mapped.
