ID = 'UDF-INV-VAT-004'; ELEMENT = 1
BASE = 'UDF-VAT-010-r0'; CHECKSUM = 'recompute'
from udfwhere import crc16

def moved(v):
    b = bytearray(v.get('vatfe'))
    b[12:16] = ((v.num('vatfe', 12, 4) - 4) & 0xFFFFFFFF).to_bytes(4, 'little')
    b[8:10] = crc16(b[16:16 + int.from_bytes(b[10:12], 'little')]).to_bytes(2, 'little')
    b[4] = (sum(b[:16]) - b[4]) & 0xFF
    return bytes(b)
NOTE = 'on this base N lies before the partition start, so N minus the start is negative: written modulo 2**32'
EDITS = [dict(at='block:?', offset=0, size=512, value=moved,
              why='the copy is written with its new tagLocation, CRC and checksum already in it: bytes an edit writes are not recomputed'),
         dict(at='block:?', offset=12, size=4, value=lambda v: (v.num('vatfe', 12, 4) - 4) & 0xFFFFFFFF,
              struct_ok='the block is free until the copy is written'),
         dict(at='block:?', offset=0, size=512, value=bytes(512))]

def PREP(w):
    x = w.at('vatfe') // w.bs
    EDITS[0]['at'] = EDITS[1]['at'] = 'block:%d' % (x - 4)
    EDITS[2]['at'] = 'block:%d' % x
