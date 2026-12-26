ID = 'UDF-INV-VAT-029'; ELEMENT = 0
BASE = 'UDF-VAT-004-r0'; CHECKSUM = 'recompute'
from udfwhere import crc16

def older(v):
    b = bytearray(v.get('vatfe'))
    b[12:16] = (v.num('vatfe', 12, 4) + 1).to_bytes(4, 'little')
    b[368:372] = b'\xff' * 4          # entry 0: EFE header 216, VAT header 152
    b[8:10] = crc16(b[16:16 + int.from_bytes(b[10:12], 'little')]).to_bytes(2, 'little')
    b[4] = (sum(b[:16]) - b[4]) & 0xFF
    return bytes(b)

EDITS = [dict(at='block:?', offset=0, size=512, value=older,
              why='the copy is written with its new tagLocation, entry 0, CRC and checksum: bytes an edit writes are not recomputed'),
         dict(at='block:?', offset=12, size=4, value=lambda v: v.num('vatfe', 12, 4) + 1,
              struct_ok='the block is past the end of the base until the copy is written'),
         dict(at='block:?', offset=0, size=4, value=0xFFFFFFFF)]

def PREP(w):      # one block more at the end of the image
    x = w.at('vatfe') // w.bs
    w.d.extend(bytes(w.bs))
    w.nblocks += 1
    w.cache = {}
    EDITS[0]['at'] = EDITS[1]['at'] = 'block:%d' % (x + 1)
    EDITS[2]['at'] = 'block:%d+368' % (x + 1)
