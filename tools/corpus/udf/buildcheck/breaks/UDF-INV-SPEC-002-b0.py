ID = 'UDF-INV-SPEC-002'; ELEMENT = 0
BASE = 'UDF-FID-013-r0'; CHECKSUM = 'recompute'
# the file identifier starts at byte 38 of the FID (no implementation use); 0xFF is the record's variant
EDITS = [dict(at='fid:/a+38', offset=0, size=1, value=0xFE, old=8)]
SUBJECT = '/a'
