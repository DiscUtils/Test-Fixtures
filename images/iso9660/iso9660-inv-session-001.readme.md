# iso9660-inv-session-001

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-INV-SESSION-001: fill 1016 00 2048. The mistake it shows: Silently lists an earlier session as if it were the whole disc (here session 1 from sector 16: keep.txt, same.txt of 3000 bytes A, gone.txt and dir/f1.txt, no new.txt), or reads on past the end, instead of reporting an error. ecma-119 C.5.1.4: the sequence of the last session supersedes all others, so a reader told that the session starts at block 1000 has no values to read on with and reports the fault; falling back to the previous session with a warning would be a recovery that no document describes. Linux: with -o sbsector=1000 the mount refuses (it skips block 1016, meets the terminator and has no primary descriptor). Linux differs without the option: not-detected, on an image file it ha.

This does not hold here: The last session of a disc has a volume descriptor sequence, with its primary volume descriptor, beginning at the 16th logical sector from the start of that session.
