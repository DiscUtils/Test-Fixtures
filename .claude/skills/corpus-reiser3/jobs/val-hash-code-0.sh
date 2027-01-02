# Names with the tea hash under hash code 0, which says that no function was recorded yet
. $(dirname "$0")/lib.sh
mk 8M --format 3.6 -h tea -s 513 -u 5e0a1c2d-3b4f-4a6b-8c9d-0e1f2a3b4c5d
machine 2.4 <<J
mount @D1 /m reiserfs -
mkdir /m/d
$(for i in $(seq -w 0 59); do echo "fill /m/d/file-$i-in-d 16 d"; done)
$(for i in $(seq 0 7); do echo "fill /m/name-tea-$i 12 t"; done)
umount /m
J
edit super s_hash_function_code 0
