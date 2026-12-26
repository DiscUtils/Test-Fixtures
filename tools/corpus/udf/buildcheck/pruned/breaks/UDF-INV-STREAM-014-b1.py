ID = 'UDF-INV-STREAM-014'; ELEMENT = 1
BASE = 'UDF-STREAM-011-r0'; CHECKSUM = 'recompute'
nas = '$sys/*UDF Non-Allocatable Space'
EDITS = [dict(at='fe:' + nas, offset=56, size=8, value=1, old=0)]
