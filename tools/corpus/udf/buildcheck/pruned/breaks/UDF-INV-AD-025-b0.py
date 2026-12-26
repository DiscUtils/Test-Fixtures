ID = 'UDF-INV-AD-025'; ELEMENT = 0
BASE = 'UDF-AD-001-r0'; CHECKSUM = 'recompute'
# offset 8 counts from the allocation descriptors (EFE byte 216, L_EA 0)
EDITS = [dict(at='fe:/f+216', offset=8, size=1, value=0xFF, old=0)]
SUBJECT = '/f'
