# lvm-inv-vdo-022-4

**Facts** (generated from the build log and the tally): a 4 GiB image.

The first 4 MiB were overwritten, and only the recovery journal knows the newer blocks. The journal block before the newest has the newest one's number, and a copy of it with its own number stands in a place never written. The driver ignores both, since neither is in the place of its number, and ends before them; a reader that files the blocks by the number in the header finds every number and replays to the newest entry.
