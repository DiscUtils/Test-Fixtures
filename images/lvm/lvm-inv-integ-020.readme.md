# lvm-inv-integ-020

**Facts** (generated from the build log and the tally): a 128 MiB image.

Drops a journal in which all four commit sequences occur, says nothing and reads the data as it is: the first blocks are the older bytes. The driver fails every read.
