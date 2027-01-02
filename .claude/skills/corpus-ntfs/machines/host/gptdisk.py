"""gptdisk.py SRC.vhdx DST.vhdx: the volume in SRC as the one partition of a GPT disk, for p2.ps1 -Read of a volume above 2 TiB.
Only what is stored is read and written. DST.sha256 gets the hash of the volume (fixturelib.sha256_disk). In WSL, as root."""
import os, struct, subprocess, sys, tempfile, uuid, zlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[5] / 'tools/corpus/common')); import fixturelib
src, dst = sys.argv[1:3]; M = 1 << 20
with tempfile.TemporaryDirectory(dir='/var/tmp') as t:
    v, d = t + '/v.raw', t + '/d.raw'
    subprocess.run(['qemu-img', 'convert', '-f', 'vhdx', '-O', 'raw', src, v], check=True)
    Path(dst).with_suffix('.sha256').write_text(fixturelib.sha256_disk(v) + '\n')
    n = os.path.getsize(v); size = n + 2 * M; total = size // 512
    f, o = os.open(v, os.O_RDONLY), os.open(d, os.O_RDWR | os.O_CREAT); os.ftruncate(o, size); at = 0
    while True:
        try: a = os.lseek(f, at, os.SEEK_DATA)
        except OSError: break
        b = os.lseek(f, a, os.SEEK_HOLE)
        for i in range(a, b, M): os.pwrite(o, os.pread(f, min(M, b - i), i), M + i)
        at = b
    entry = uuid.UUID('EBD0A0A2-B9E5-4433-87C0-68B6B72699C7').bytes_le + uuid.UUID(int=0x11112222333344445555666677778888).bytes_le + struct.pack('<QQQ', 2048, 2048 + n // 512 - 1, 0) + 'volume'.encode('utf-16-le').ljust(72, b'\0')
    table = entry.ljust(128 * 128, b'\0'); guid = uuid.UUID(int=0x99990000AAAA4BBB8CCCDDDDEEEEFFFF).bytes_le
    def head(me, other, tab):
        h = struct.pack('<8sIIIIQQQQ16sQIII', b'EFI PART', 0x10000, 92, 0, 0, me, other, 34, total - 34, guid, tab, 128, 128, zlib.crc32(table))
        return h[:16] + struct.pack('<I', zlib.crc32(h)) + h[20:]
    os.pwrite(o, b'\0' * 446 + bytes([0, 0, 2, 0, 0xEE, 255, 255, 255]) + struct.pack('<II', 1, 0xFFFFFFFF) + bytes(48) + b'\x55\xaa', 0)
    os.pwrite(o, head(1, total - 1, 2), 512); os.pwrite(o, table, 1024); os.pwrite(o, table, size - 512 * 33); os.pwrite(o, head(total - 1, 1, total - 33), size - 512)
    subprocess.run(['qemu-img', 'convert', '-f', 'raw', '-O', 'vhdx', '-o', 'subformat=dynamic', d, dst], check=True); print(dst, os.path.getsize(dst), 'volume', n)
