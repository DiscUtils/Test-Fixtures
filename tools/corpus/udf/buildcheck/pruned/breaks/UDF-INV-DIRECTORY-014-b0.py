ID = 'UDF-INV-DIRECTORY-014'; ELEMENT = 0
BASE = 'UDF-FID-011-r0'; CHECKSUM = 'recompute'
why = 'the record counts from the start of the directory data block, where FID a starts at byte 40'
EDITS = [dict(at='fid:/a', offset=36, size=2, value=30, old=32, why=why),
         dict(at='fid:/a', offset=68, size=4, value=b'\x08a\0\0', old=b'\0\0\x08a', why=why)]
SUBJECT = '/a'
