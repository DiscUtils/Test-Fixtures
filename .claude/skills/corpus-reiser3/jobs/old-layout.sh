# A clean 3.5 volume by Linux 2.2.19, laid out anew as mkreiserfs did before 3.5.12: sourced by the two jobs that use it
mk 64M --format 3.5
machine 2.2 <<'J'
mount @D1 /m reiserfs -
mkdir /m/folder-with-a-long-name
fill /m/folder-with-a-long-name/five-thousand-bytes-a 5000 a
fill /m/three-hundred-thousand-of-b 300000 b
fill /m/file-with-hole-in-it 0 h
write /m/file-with-hole-in-it 100000 50 h
symlink folder-with-a-long-name /m/symbolic-link-to-folder
umount /m
J
edit old-layout
