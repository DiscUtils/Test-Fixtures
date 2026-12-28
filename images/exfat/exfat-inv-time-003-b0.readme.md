# exfat-inv-time-003-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: OffsetFromUtc (bits 0..6 of a UtcOffset field) is 0 where OffsetValid (bit 7) is clear. What a careless reader does with it: applies OffsetFromUtc without testing OffsetValid and shows all three times of /a.bin 4 hours early.
