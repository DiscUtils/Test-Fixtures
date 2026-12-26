ID = 'UDF-INV-EA-008'; ELEMENT = 0
BASE = 'UDF-EA-012-r0'; CHECKSUM = 'recompute'
def checksum(v):
    crc = v.num('eahd:/dev0', 8, 2)
    return v.num('eahd:/dev0', 4, 1) - (crc & 0xFF) + ((crc ^ 1) & 0xFF) & 0xFF
EDITS = [dict(at='eahd:/dev0', offset=8, size=2, value=lambda v: v.num('eahd:/dev0', 8, 2) ^ 1),
         dict(at='eahd:/dev0', offset=4, size=1, value=checksum)]
SUBJECT = '/dev0'
