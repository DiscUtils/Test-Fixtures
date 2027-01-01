#!/bin/bash
# Trigger of EXT4-VAL-NAME-001: an entry whose name is 255 bytes long (EXT4_NAME_LEN), followed by another entry.
# subject/: a 255-byte name and "other"; control/: a 254-byte name and "other".
set -eu
ID=EXT4-VAL-NAME-001
n255=$(python3 -c 'print("x"*255)')
n254=$(python3 -c 'print("x"*254)')
for d in subject control; do
  mkdir -p "$MNT/cases/$ID/$d"
  first=$n255
  [ "$d" = control ] && first=$n254
  $CONTENT write "$MNT/cases/$ID/$d/$first" --seed "$SEED" --identity "/cases/$ID/$d/$first" --size 100
  $CONTENT write "$MNT/cases/$ID/$d/other" --seed "$SEED" --identity "/cases/$ID/$d/other" --size 100
done
sync -f "$MNT"
