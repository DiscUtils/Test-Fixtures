# udf-2k-past-linux-5-0-read-only-only-2

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 with 2048-byte blocks; partition maps type1; a free space bitmap.

Two objects have the number 0, because Linux 5.0 made a file on a volume without an integrity descriptor. A reader that finds objects by number mixes them up.
