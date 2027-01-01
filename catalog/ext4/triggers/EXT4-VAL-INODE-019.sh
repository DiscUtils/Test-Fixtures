#!/bin/bash
# Trigger of EXT4-VAL-INODE-019: a nonzero project id stored in i_projid (project feature volume, 256-byte inodes).
# subject: file with project id 42 set through FS_IOC_FSSETXATTR; control: file left at project id 0.
set -eu
ID=EXT4-VAL-INODE-019
D="$MNT/cases/$ID"
mkdir -p "$D"
for o in subject control; do $CONTENT write "$D/$o" --seed "$SEED" --identity "/cases/$ID/$o" --size 100; done
python3 - "$D/subject" <<'EOF'
import fcntl, struct, sys
GET, SET = 0x801c581f, 0x401c5820   # FS_IOC_FSGETXATTR, FS_IOC_FSSETXATTR (struct fsxattr, 28 bytes)
fd = open(sys.argv[1], 'rb')
buf = bytearray(fcntl.ioctl(fd, GET, bytes(28)))
struct.pack_into('<I', buf, 12, 42)  # fsx_projid
fcntl.ioctl(fd, SET, bytes(buf))
print('projid now', struct.unpack_from('<I', fcntl.ioctl(fd, GET, bytes(28)), 12)[0])
EOF
sync -f "$MNT"
