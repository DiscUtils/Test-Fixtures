ID = 'UDF-INV-VOLSET-001'; ELEMENT = 0
BASE = 'fresh image'; CHECKSUM = 'recompute'
# fresh image: mkudffs --blocksize=2048, every other option default; the 8 MiB size is a choice
HOST = 'truncate -s 8M img.img; $MKUDFFS --blocksize=2048 img.img'
EDITS = [dict(at='pvd', offset=56, size=2, value=0, old=1)]
