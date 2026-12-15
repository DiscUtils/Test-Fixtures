#!/bin/bash
# EXT4-STATE-009, host step after the driver (build.py post_step): the field edit of the record's default route, on the unmounted
# image $IMG, with the pinned e2fsprogs on PATH.
# after: mount
#
# Edit: journal_superblock_t (first block of the journal inode), field s_errno, offset 32, size 4, value 0xFFFFFFFB (-EIO,
# big-endian, include/linux/jbd2.h journal_superblock_s). Reference resolved read-only on the built image: `debugfs -R 'bmap <8> 0'`
# gives the block, `dumpe2fs -h` the block size. The record says checksum `none` (a fresh image's journal superblock carries none),
# but by this point the driver has mounted the volume and, with metadata_csum, set journal_checksum_v3: so the checksum is
# recomputed (jbd2_superblock_csum: crc32c seeded ~0 over the 1024-byte superblock with s_checksum zero, stored big-endian at
# 0xFC). The script checks the stored checksum before it writes and fails when it does not match.
# Prints the resolved block, the byte offset, the old and new values.
set -euo pipefail
blk=$(debugfs -R 'bmap <8> 0' "$IMG" 2>/dev/null | tr -d '[:space:]')
bs=$(dumpe2fs -h "$IMG" 2>/dev/null | awk -F: '/^Block size:/ {gsub(/ /, "", $2); print $2}')
[[ "$blk" =~ ^[0-9]+$ && "$bs" =~ ^[0-9]+$ ]] || { echo "cannot resolve the journal superblock (block '$blk', block size '$bs')"; exit 2; }
python3 - "$IMG" "$blk" "$bs" <<'EOF'
import struct, sys
img, blk, bs = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
off = blk * bs

def crc32c(crc, data):
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ (0x82F63B78 if crc & 1 else 0)
    return crc

def csum(sb):
    return crc32c(0xFFFFFFFF, sb[:0xFC] + b"\0\0\0\0" + sb[0x100:1024])

with open(img, "r+b") as f:
    f.seek(off)
    sb = bytearray(f.read(1024))
    magic, btype = struct.unpack_from(">II", sb, 0)
    if magic != 0xC03B3998 or btype not in (3, 4):
        print(f"block {blk} is not a journal superblock (magic {magic:#x}, type {btype})"); sys.exit(2)
    incompat = struct.unpack_from(">I", sb, 0x28)[0]
    has_csum = bool(incompat & 0x18)  # JBD2_FEATURE_INCOMPAT_CSUM_V2 | _V3
    if has_csum and struct.unpack_from(">I", sb, 0xFC)[0] != csum(sb):
        print("the stored journal superblock checksum does not match crc32c: not editing"); sys.exit(2)
    old = struct.unpack_from(">I", sb, 0x20)[0]
    struct.pack_into(">I", sb, 0x20, 0xFFFFFFFB)
    note = "no journal checksum"
    if has_csum:
        struct.pack_into(">I", sb, 0xFC, csum(sb))
        note = f"s_checksum recomputed {struct.unpack_from('>I', sb, 0xFC)[0]:#010x}"
    f.seek(off)
    f.write(sb)
print(f"journal superblock at block {blk} (block size {bs}, byte {off}); s_errno at byte {off + 0x20}: "
      f"{old:#010x} -> 0xfffffffb (-EIO); {note}")
EOF
