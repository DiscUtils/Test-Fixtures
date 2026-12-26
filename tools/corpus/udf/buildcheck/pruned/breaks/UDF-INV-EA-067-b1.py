ID = 'UDF-INV-EA-067'; ELEMENT = 1
BASE = 'UDF-EA-013-r0'; CHECKSUM = 'recompute'
def _crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
EDITS = [dict(at='eahd:/dev0', offset=10, size=2, value=16, old=8),
         dict(at='eahd:/dev0', offset=8, size=2, value=lambda v: _crc(v.get('fe:/dev0')[192:208]), extra="the record's how: descCRC over the 16 bytes (the eahd locator ends at byte 24)")]
SUBJECT = '/dev0'
