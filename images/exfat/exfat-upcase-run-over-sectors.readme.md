# exfat-upcase-run-over-sectors

**Facts** (generated from the build log and the tally): a 64 MiB image.

The up-case table: a run whose count lies in the next sector. What a careless reader does with it: expands the table sector by sector or buffer by buffer and drops the pending marker: takes the count as a mapping, so every later mapping is shifted and names with those characters opened in another case are not found. Here the careless reader maps 00C0h to 0020h and é (00E9h) to 0108h; ASCII names still open.
