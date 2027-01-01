# partitions-val-apm-status-0-data

**Facts** (generated from the build log and the tally): a 64 MiB image.

Status word with the valid and allocated bits clear on a listed partition (as free entries and some writers leave it). What a careless reader does with it: filters entries on the valid or allocated bit: the map entry and both free entries (status 0) are missing, and with the second route data2 too.

The right list was read from this disk by Linux and by libblkid, grub, 7zip, sleuthkit, disktype, file.
