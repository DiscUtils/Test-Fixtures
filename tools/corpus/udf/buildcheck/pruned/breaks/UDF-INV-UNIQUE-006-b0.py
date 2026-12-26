ID = 'UDF-INV-UNIQUE-006'; ELEMENT = 0
BASE = 'UDF-FID-001-r0'; CHECKSUM = 'recompute'
def uid(v):                    # low 32 bits of the uniqueID: byte 160 of an FE, 200 of an EFE
    return v.num('fe:/file1', 160 if v.num('fe:/file1', 0, 2) == 261 else 200, 4)
EDITS = [dict(at='fid:/file1', offset=32, size=4, value=lambda v: uid(v) + 1 & 0xFFFFFFFF, old=uid)]
SUBJECT = '/file1'
