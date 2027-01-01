"""Wrong reader for EXFAT-GRD-CHAIN-020: follows /a.bin's FAT chain with no range check (only 0, 1 and FFFFFFF7h up stop it) and reads
each cluster at ClusterHeapOffset + (c-2)*cluster, taking what lies past the image as zeros. Usage: python3 naive_chain.py RAW FIRST SIZE"""
import struct, sys, hashlib
img, first, size = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
f = open(img, "rb"); b = f.read(512)
fat_off, fat_len, heap, count = struct.unpack_from("<IIII", b, 80); vol_len = struct.unpack_from("<Q", b, 72)[0]
bps, spc = 1 << b[108], 1 << b[109]; cl = bps * spc
def rd(off, n):
    f.seek(off); d = f.read(n); return d + bytes(n - len(d))
out, c, seen = b"", first, []
while len(out) < size and 2 <= c < 0xFFFFFFF7:
    seen.append(c); out += rd(heap * bps + (c - 2) * cl, cl)
    c = struct.unpack("<I", rd(fat_off * bps + 4 * c, 4))[0]
out = out[:size]
print(f"clusters {seen} ClusterCount {count} VolumeLength {vol_len}: read {len(out)} bytes, last 4096 all zero {out[-4096:] == bytes(4096)}, sha256 {hashlib.sha256(out).hexdigest()[:12]}, no error")
