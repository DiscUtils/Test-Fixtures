#!/bin/bash
# Trigger of EXT4-VAL-NAME-003: a file whose name bytes are FF FE 'a' C3 (not valid UTF-8) in a directory without the casefold flag.
# subject/: that name and "other"; control/: a plain ASCII name and "other".
set -eu
ID=EXT4-VAL-NAME-003
bad=$(printf '\xff\xfea\xc3')
for d in subject control; do
  mkdir -p "$MNT/cases/$ID/$d"
  name=$bad
  [ "$d" = control ] && name=plain-name
  $CONTENT write "$MNT/cases/$ID/$d/$name" --seed "$SEED" --identity "/cases/$ID/$d/name-under-test" --size 100
  $CONTENT write "$MNT/cases/$ID/$d/other" --seed "$SEED" --identity "/cases/$ID/$d/other" --size 100
done
sync -f "$MNT"
