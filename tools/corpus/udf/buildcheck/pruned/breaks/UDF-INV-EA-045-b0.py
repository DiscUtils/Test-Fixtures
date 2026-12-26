ID = 'UDF-INV-EA-045'; ELEMENT = 0
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
import struct
def _crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def PREP(v):
    # as UDF-EA-004: the allocation descriptor area moves from byte 216 to 240; an EAHD is made at 216, its CRC and
    # checksum already for the values the record's edits then write (identifier and locations are left zero here)
    lad = v.num('fe:$sys', 212, 4)
    area = v.get('fe:$sys')[216:216 + lad]
    fe = v.get('fe:$sys')
    h = bytearray(struct.pack('<HHBBHHHI', 262, 3, 0, 0, int.from_bytes(fe[6:8], 'little'), _crc(struct.pack('<II', 24, 24)), 8,
                              int.from_bytes(fe[12:16], 'little')))
    h[4] = sum(h) & 0xFF
    h[0:2] = bytes(2)
    v.put('fe:$sys', 216, bytes(24))
    v.put('fe:$sys', 240, area)
    v.put('fe:$sys', 216, bytes(h) + bytes(8))
EDITS = [dict(at='fe:$sys', offset=208, size=4, value=24, old=0),
         dict(at='fe:$sys+216', offset=0, size=2, value=262),
         dict(at='fe:$sys+216', offset=16, size=4, value=24),
         dict(at='fe:$sys+216', offset=20, size=4, value=24),
         dict(at='fe:$sys', offset=10, size=2, value=lambda v: v.num('fe:$sys', 10, 2) + 24, extra="the record's how: recompute descCRCLength (24 bytes more)")]
NOTE = 'fe:$sys is the system stream directory (the FSD names it); the base root entry has none of its own'
