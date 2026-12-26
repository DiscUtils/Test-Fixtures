CASE = 'UDF-FTYPE-015'; ROUTE = 0
HOST = '$MKUDFFS --media-type=dvdr --udfrev=0x0200 --new-file img.img 4096'
CHECKS = [('vatfe', 27, 1, 248), ('vatfe', 34, 2, ('mask', 7, 3))]
