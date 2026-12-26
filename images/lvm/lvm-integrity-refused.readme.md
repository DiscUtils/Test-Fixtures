# lvm-integrity-refused

**Facts** (generated from the build log and the tally): a 600 MiB image.

Superblocks that the kernel does not open with the table that lvm2 builds. A reader should say why and not return what lies below.

`integ-009` and `integ-055` need table options that lvm2 cannot name. With those options, loaded read-only from the stored image, Linux 7.3 returns every byte that was written from both legs (`catalog/lvm/direct-tables.tsv`).
