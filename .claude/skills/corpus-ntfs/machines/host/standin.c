/* Stands in for NT's WINNT.EXE when the chain is tested: says what it was given and makes the disk start DOS. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(int n, char **a)
{
    FILE *f = fopen("C:\\HOST\\WINNT.TXT", "w"), *u; char line[200]; int i, key = 0;
    for (i = 1; i < n; i++) fprintf(f, "argument %s\n", a[i]);
    u = fopen(n > 3 ? a[3] + 3 : "", "r");
    while (u && fgets(line, sizeof line, u)) if (strstr(line, "ProductID")) key = strstr(line, "111-1111111") != NULL;
    fprintf(f, "answer file %s, key %s\n", u ? "read" : "MISSING", key ? "put in" : "MISSING");
    u = fopen("C:\\I386\\$OEM$\\CMDLINES.TXT", "r"); fprintf(f, "cmdlines.txt %s\n", u ? "read" : "MISSING");
    u = fopen("C:\\I386\\SUB\\DEEP.TXT", "r"); fprintf(f, "subfolder %s\n", u ? "read" : "MISSING"); fclose(f);
    system("A:\\SYS.COM A:\\ C:"); system("MEM > C:\\HOST\\MEM.TXT");
    return 0;
}
