#!/bin/bash
# Trigger of EXT4-NAME-001: an entry whose name is 1 byte long, in a directory that holds other entries after it.
# subject/: files "a" and "other"; control/: files "ab" and "other" (the same layout, no 1-byte name).
set -eu
ID=EXT4-NAME-001
for d in subject control; do
  mkdir -p "$MNT/cases/$ID/$d"
done
first=a
for d in subject control; do
  [ "$d" = control ] && first=ab
  $CONTENT write "$MNT/cases/$ID/$d/$first" --seed "$SEED" --identity "/cases/$ID/$d/$first" --size 100
  $CONTENT write "$MNT/cases/$ID/$d/other" --seed "$SEED" --identity "/cases/$ID/$d/other" --size 100
done
sync -f "$MNT"
