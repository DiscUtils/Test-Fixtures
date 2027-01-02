# The same, with the names that the newer driver put into an old folder padded, as drivers from 2.6.31 (caef5e31b2) on leave them
. $(dirname "$0")/lib.sh
C=REISERFS-VAL-DIR-012
. $(dirname "$0")/converted.sh
edit pad-names /cases/$C/a-directory-with-long-name new-file-in-old-directory,new-directory-in-old-dir,new-chr-device-in-old-dir
