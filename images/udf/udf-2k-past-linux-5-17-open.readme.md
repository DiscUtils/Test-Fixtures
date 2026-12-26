# udf-2k-past-linux-5-17-open

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

A name that Linux 5.17 wrote into the slot of a deleted one. The old entry had four bytes of implementation use; the driver put the name behind them and then set their length to zero, so by the entry's own fields the name begins four bytes early. The right answer is the name that is stored, `abc`, a byte 08 and `ZZZZZ`, not the one that was asked for.
