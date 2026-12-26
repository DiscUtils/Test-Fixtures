CASE = 'UDF-FID-270'; ROUTE = 0
WRITER = ('udftools@1.3',)
# image form chosen: CD-RW, 2048-byte blocks, made by mkudffs 1.3; the name is the single byte 0xFF
# wrudf first asks whether to go on (y). 'mkdir \377' makes nothing: the empty name matches the parent FID, characteristics
# 0x0A (wrudf-desc.c:142-147). Copying a host directory that holds such a file asks to overwrite it (y) and writes the FID.
# DOUBT the record says the command path is traced only to makeFileIdentDesc
HOST = '''
truncate -s 8M img.img
$MKUDFFS --blocksize=2048 --media-type=cdrw --udfrev=0x0150 img.img 4096
printf 'set convert-meta off\\nset input-meta on\\n' >inputrc
mkdir sub; echo hi >sub/$(printf '\\377')
printf 'y\\ncp sub /\\ny\\nquit\\n' | INPUTRC=$PWD/inputrc $WRUDF img.img
'''
def empty(i):
    fe, ref = i.lookup('/sub')
    hit = [r for _, _, r in i.fids(fe, ref) if r[19] == 0 and not r[18] & 8]
    return 261 if hit else 0                       # a FID with lengthFileIdent 0 that is not the parent
CHECKS = [('fe:/', 0, 2, empty)]
