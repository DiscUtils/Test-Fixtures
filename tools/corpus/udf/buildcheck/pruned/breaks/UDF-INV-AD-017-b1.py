ID = 'UDF-INV-AD-017'; ELEMENT = 1
BASE = 'UDF-AD-006-r0'; CHECKSUM = 'recompute'
# short_ad 1 is at EFE byte 224 (L_EA 0), behind the 8 bytes of lengthAllocDescs that the base holds
EDITS = [dict(at='fe:/f', offset=212, size=4, value=16, old=8),
         dict(at='fe:/f+224', offset=0, size=4, value=0x40000000),
         dict(at='fe:/f+224', offset=4, size=4, value=0, same_ok='the slot holds zeros; the record writes it'),
         dict(at='fe:/f', offset=10, size=2, value=216, old=208, extra='how: descCRCLength 216 (200 + L_AD)')]
SUBJECT = '/f'
