# lvm-val-integrity-journal

**Facts** (generated from the build log and the tally): a 600 MiB image.

Journals that must be replayed in the right order: the entry with the later sequence wins, and a section that was not written completely does not count. One sequence has wrapped from 3 to 0, one journal has 4096-byte blocks with ten entries, and one area is a dirty bitmap that also passes for a journal with used entries.
