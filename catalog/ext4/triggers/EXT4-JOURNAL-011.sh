#!/bin/bash
# Trigger of EXT4-JOURNAL-011: the first revoke sets the REVOKE incompat bit of the journal superblock. Make a directory, sync
# (its block is committed), remove it: the freed directory block is metadata, so jbd2_journal_revoke runs. The clean unmount
# after the driver writes the bit to the journal superblock. Volume case: no subject.
set -eu
mkdir -p "$MNT/cases/EXT4-JOURNAL-011"
mkdir "$MNT/cases/EXT4-JOURNAL-011/d"
sync -f "$MNT"
rmdir "$MNT/cases/EXT4-JOURNAL-011/d"
sync -f "$MNT"
