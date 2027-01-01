#!/bin/bash
# Trigger of EXT4-VAL-TIME-003: extended timestamp with epoch bits 0 1 (2038-01-19..2106-02-07), written by the driver.
# subject: atime and mtime touched to 2070-01-01; control: touched to 2020-06-15 (epoch bits 0 0).
set -eu
ID=EXT4-VAL-TIME-003
D="$MNT/cases/$ID"
mkdir -p "$D"
for o in subject control; do $CONTENT write "$D/$o" --seed "$SEED" --identity "/cases/$ID/$o" --size 100; done
touch -d '2070-01-01T00:00:00Z' "$D/subject"
touch -d '2020-06-15T00:00:00Z' "$D/control"
sync -f "$MNT"
