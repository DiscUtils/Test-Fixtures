from udfwhere import crc16
ID = 'UDF-INV-FID-004'; ELEMENT = 0
BASE = 'UDF-FID-013-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='fid:/a', offset=10, size=2, value=28, old=24),
         dict(at='fid:/a', offset=8, size=2, value=lambda v: crc16(bytes(v.get('fid:/a')[16:40]) + bytes(v.get('fid:/ab')[:4])),
              extra='the CRC over 28 bytes, 4 of them in the next FID, which the harness does not reach')]
SUBJECT = '/a'
