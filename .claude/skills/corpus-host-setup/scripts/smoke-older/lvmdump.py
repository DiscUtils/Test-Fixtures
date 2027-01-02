#!/usr/bin/env python3
"""Print what the older-release smoke checks read of an LVM2 physical volume image: the label's pv_header extension version, the
first PE position, the first metadata area (start, size, the current text's offset) and that text. Usage: lvmdump.py IMAGE"""
import struct
import sys


def main():
    data = open(sys.argv[1], "rb").read(4 << 20)
    label = next(s for s in range(4) if data[s * 512:s * 512 + 8] == b"LABELONE")
    o = label * 512 + struct.unpack_from("<I", data, label * 512 + 20)[0] + 40   # past pv_uuid and device_size

    def areas(o):
        out = []
        while True:
            off, size = struct.unpack_from("<QQ", data, o)
            o += 16
            if not off:
                return out, o
            out.append((off, size))

    da, o = areas(o)
    mda, o = areas(o)
    print(f"pvext version {struct.unpack_from('<I', data, o)[0]}")
    print(f"data_start {da[0][0]}")
    if not mda:
        return
    start = mda[0][0]
    size = struct.unpack_from("<Q", data, start + 32)[0]
    off, n = struct.unpack_from("<QQ", data, start + 40)
    print(f"mda_start {start} mda_size {size} text_offset {off}")
    text = data[start + off:start + min(off + n, size)]
    if off + n > size:
        text += data[start + 512:start + 512 + off + n - size]
    print(text.rstrip(b"\0").decode("utf-8", "replace"))


main()
