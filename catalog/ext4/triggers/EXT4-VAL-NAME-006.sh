#!/bin/bash
# Trigger of EXT4-VAL-NAME-006: names that resemble . and .. ('...', '. ', '.. ', '.hidden').
# subject/: those four files; control/: four ordinary names.
set -eu
ID=EXT4-VAL-NAME-006
mkdir -p "$MNT/cases/$ID/subject" "$MNT/cases/$ID/control"
for n in '...' '. ' '.. ' '.hidden'; do
  $CONTENT write "$MNT/cases/$ID/subject/$n" --seed "$SEED" --identity "/cases/$ID/subject/$n" --size 50
done
for n in abc 'a b' 'ab ' hidden; do
  $CONTENT write "$MNT/cases/$ID/control/$n" --seed "$SEED" --identity "/cases/$ID/control/$n" --size 50
done
sync -f "$MNT"
