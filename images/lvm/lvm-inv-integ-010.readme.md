# lvm-inv-integ-010

**Facts** (generated from the build log and the tally): a 128 MiB image.

The superblock has the flag of tags inside the sectors and yet a journal of one section. Puts the data behind the journal and the first tags, as without the flag, and reads bytes from further on. The driver refuses the table.
