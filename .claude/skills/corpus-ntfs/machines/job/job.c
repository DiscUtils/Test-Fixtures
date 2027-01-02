/* job.exe: the job program of the old Windows machines (NT 4.0, Windows 2000).
 *
 * As a service it finds its disks by what is on them, reads JOB.TXT from the job disk, does its steps on the target
 * volume, writes each step to the log disk and to COM1, lists the volume, closes it or waits to be cut off, and
 * shuts Windows down.
 *
 *   job.exe /install [/restart]        copy itself to the Windows folder, register the service, make the settings
 *   job.exe /folder ROOT JOB LOGDIR    folder mode: the steps that need no volume, for tests on any Windows
 *   job.exe /version                   nothing but exit code 0: proves that the program loads
 *
 * No C runtime: the imports are the functions named here and no others, so that they can be compared with the DLLs
 * of the CD. Service mode refuses to run on anything newer than Windows 2000. Works only on
 * the disk whose signature the job names. Without a job disk and a log disk it shuts Windows down again. The job's language is in README.md.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>

#define SVC "CorpusJob"
#define MAXARG 24
#define BUFSZ 65536

#ifndef FSCTL_SET_COMPRESSION
#define FSCTL_SET_COMPRESSION 0x0009C040
#endif
#define X_LOCK_VOLUME      0x00090018
#define X_DISMOUNT_VOLUME  0x00090020
#define X_SET_COMPRESSION  0x0009C040
#define X_SET_SPARSE       0x000900C4
#define X_SET_ZERO_DATA    0x000980C8
#define X_SET_OBJECT_ID    0x00090098
#define X_GET_OBJECT_ID    0x0009009C
#define X_SET_REPARSE      0x000900A4
#define X_GET_REPARSE      0x000900A8
#define X_NTFS_DATA        0x00090064
#define X_DEVICE_NUMBER    0x002D1080
#define X_OPEN_REPARSE     0x00200000

typedef unsigned __int64 U64;
typedef struct { DWORD id, attr, sizeLo, sizeHi, nameSize; } SID_HEAD; /* WIN32_STREAM_ID without its name: 20 bytes */

static HANDLE hLog = INVALID_HANDLE_VALUE, hList = INVALID_HANDLE_VALUE, hCom = INVALID_HANDLE_VALUE;
static CRITICAL_SECTION cs;
static int folderMode, major, failed, stepNo, cutAsked, lastStep;
static volatile LONG deadline;          /* tick count at which the running step expires; 0 = none */
static WCHAR root[MAX_PATH];            /* ends with a backslash; \\?\ form */
static char  rootA[MAX_PATH];           /* the same, plain */
static char  letter, jobRoot[8], logRoot[MAX_PATH];
static char  signature[16];
static DWORD targetDisk = 0xFFFFFFFF;
static BYTE  io[BUFSZ];
static SERVICE_STATUS_HANDLE hSvc;
static SERVICE_STATUS st;

/* ---- small things the C runtime would give ---- */
static int slen(const char *s) { int n = 0; while (s[n]) n++; return n; }
static int wlen(const WCHAR *s) { int n = 0; while (s[n]) n++; return n; }
static void zero(void *p, DWORD n) { BYTE *b = p; while (n--) *b++ = 0; }
static void copy(void *d, const void *s, DWORD n) { BYTE *a = d; const BYTE *b = s; while (n--) *a++ = *b++; }
static int same(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return *a == *b; }
static void add(char *d, const char *s) { d += slen(d); while ((*d++ = *s++) != 0) ; }
static void wadd(WCHAR *d, const WCHAR *s) { d += wlen(d); while ((*d++ = *s++) != 0) ; }
static void num(char *d, U64 v, int base, int width)
{
    char t[32]; int n = 0; DWORD hi, lo;
    /* 64-bit division by hand, 32 bits at a time, so that no helper is needed */
    do {
        DWORD r = 0; int i; U64 q = 0;
        for (i = 63; i >= 0; i--) { r = (r << 1) | (DWORD)((v >> i) & 1); q <<= 1; if (r >= (DWORD)base) { r -= base; q |= 1; } }
        t[n++] = "0123456789abcdef"[r]; v = q; hi = (DWORD)(v >> 32); lo = (DWORD)v;
    } while (hi || lo);
    while (n < width) t[n++] = '0';
    d += slen(d); while (n) *d++ = t[--n]; *d = 0;
}
static void dec(char *d, U64 v) { num(d, v, 10, 0); }
static void hex(char *d, U64 v, int w) { num(d, v, 16, w); }
static int digit(int c) { return c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1; }
static U64 number(const char *s) /* decimal, 0x hexadecimal, suffix K or M */
{
    U64 v = 0; int d, base = 10;
    if (s[0] == '0' && s[1] == 'x') { base = 16; s += 2; }
    while ((d = digit(*s)) >= 0 && d < base) { v = v * base + d; s++; }
    if (*s == 'K') v <<= 10; if (*s == 'M') v <<= 20;
    return v;
}
static int unhex(const char *s, BYTE *out, int max)
{
    int n = 0;
    while (s[0] && s[1] && n < max) { out[n++] = (BYTE)(digit(s[0]) * 16 + digit(s[1])); s += 2; }
    return n;
}

/* ---- log, serial line ---- */
static void put(HANDLE h, const char *s, int n) { DWORD w; if (h != INVALID_HANDLE_VALUE) WriteFile(h, s, n, &w, NULL); }
static void stamp(char *d)
{
    SYSTEMTIME t; GetSystemTime(&t);
    num(d, t.wYear, 10, 4); add(d, "-"); num(d, t.wMonth, 10, 2); add(d, "-"); num(d, t.wDay, 10, 2); add(d, "T");
    num(d, t.wHour, 10, 2); add(d, ":"); num(d, t.wMinute, 10, 2); add(d, ":"); num(d, t.wSecond, 10, 2); add(d, "Z");
}
static void say(const char *what, const char *text) /* one line to both, on disk before it returns */
{
    char b[1400]; int n;
    b[0] = 0; stamp(b); add(b, " "); add(b, what); if (*text) { add(b, " "); n = slen(b); lstrcpynA(b + n, text, 1300 - n); } add(b, "\r\n");
    EnterCriticalSection(&cs);
    put(hCom, b, slen(b)); put(hLog, b, slen(b));
    if (hLog != INVALID_HANDLE_VALUE) FlushFileBuffers(hLog);
    LeaveCriticalSection(&cs);
}
static void sayNum(const char *what, const char *text, U64 v) { char b[600]; b[0] = 0; lstrcpynA(b, text, 500); add(b, " "); dec(b, v); say(what, b); }
static DWORD WINAPI heart(LPVOID p)
{
    DWORD n = 0; (void)p;
    for (;;) {
        Sleep(1000);
        if (deadline && (LONG)(GetTickCount() - (DWORD)deadline) > 0) {
            deadline = 0; failed = 1; sayNum("EXPIRED", "step", stepNo);     /* the host sees this and cuts */
        }
        if (++n % 5 == 0) { char b[40]; b[0] = 0; add(b, "BEAT "); dec(b, n); add(b, "\r\n"); EnterCriticalSection(&cs); put(hCom, b, slen(b)); LeaveCriticalSection(&cs); }
    }
}
static void openCom(void)
{
    DCB d; COMMTIMEOUTS t;
    hCom = CreateFileA("\\\\.\\COM1", GENERIC_READ | GENERIC_WRITE, 0, NULL, OPEN_EXISTING, 0, NULL);
    if (hCom == INVALID_HANDLE_VALUE) return;
    zero(&d, sizeof d); d.DCBlength = sizeof d; GetCommState(hCom, &d);
    d.BaudRate = 115200; d.ByteSize = 8; d.Parity = 0; d.StopBits = 0; d.fOutxCtsFlow = 0; d.fOutxDsrFlow = 0; d.fOutX = 0; d.fInX = 0;
    SetCommState(hCom, &d);
    zero(&t, sizeof t); t.WriteTotalTimeoutConstant = 2000; SetCommTimeouts(hCom, &t);      /* a dead line never stops the job */
}

/* ---- names ---- */
static int utf(const char *s, WCHAR *d, int max) /* UTF-8 and \uXXXX to UTF-16; lone surrogates are kept */
{
    int n = 0;
    while (*s && n < max - 2) {
        DWORD c = (BYTE)*s++;
        if (c == '\\' && *s == 'u') { c = digit(s[1]) << 12 | digit(s[2]) << 8 | digit(s[3]) << 4 | digit(s[4]); s += 5; d[n++] = (WCHAR)c; continue; }
        if (c >= 0xF0) { c = (c & 7) << 18 | (s[0] & 0x3F) << 12 | (s[1] & 0x3F) << 6 | (s[2] & 0x3F); s += 3; }
        else if (c >= 0xE0) { c = (c & 15) << 12 | (s[0] & 0x3F) << 6 | (s[1] & 0x3F); s += 2; }
        else if (c >= 0xC0) { c = (c & 31) << 6 | (s[0] & 0x3F); s += 1; }
        if (c > 0xFFFF) { c -= 0x10000; d[n++] = (WCHAR)(0xD800 | c >> 10); d[n++] = (WCHAR)(0xDC00 | (c & 0x3FF)); }
        else d[n++] = (WCHAR)c;
    }
    d[n] = 0; return n;
}
static void full(const char *path, WCHAR *d)
{
    int i, n; d[0] = 0; wadd(d, root); n = wlen(d);
    if (same(path, ".")) { if (n > 7 || folderMode) d[n - (folderMode ? 1 : 0)] = 0; return; }
    utf(path, d + n, 1000);
    for (i = n; d[i]; i++) if (d[i] == '/') d[i] = '\\';
}
static void out16(char *d, const WCHAR *s, int n) /* printable ASCII as it is, the rest as \uXXXX */
{
    char *e = d + slen(d); int i;
    for (i = 0; i < n && s[i]; i++) {
        if (s[i] == '\\') *e++ = '/';
        else if (s[i] > 32 && s[i] < 127) *e++ = (char)s[i];
        else { *e++ = '\\'; *e++ = 'u'; *e = 0; hex(e, s[i], 4); e += 4; }
    }
    *e = 0;
}

/* ---- SHA-256 ---- */
typedef struct { DWORD h[8]; BYTE b[64]; DWORD n; U64 len; } SHA;
static const DWORD K[64] = {
0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2 };
#define RR(x,n) (((x) >> (n)) | ((x) << (32 - (n))))
static void shaBlock(SHA *s)
{
    DWORD w[64], v[8], t1, t2; int i;
    for (i = 0; i < 16; i++) w[i] = (DWORD)s->b[i*4] << 24 | (DWORD)s->b[i*4+1] << 16 | (DWORD)s->b[i*4+2] << 8 | s->b[i*4+3];
    for (; i < 64; i++) w[i] = w[i-16] + (RR(w[i-15],7) ^ RR(w[i-15],18) ^ w[i-15] >> 3) + w[i-7] + (RR(w[i-2],17) ^ RR(w[i-2],19) ^ w[i-2] >> 10);
    for (i = 0; i < 8; i++) v[i] = s->h[i];
    for (i = 0; i < 64; i++) {
        t1 = v[7] + (RR(v[4],6) ^ RR(v[4],11) ^ RR(v[4],25)) + ((v[4] & v[5]) ^ (~v[4] & v[6])) + K[i] + w[i];
        t2 = (RR(v[0],2) ^ RR(v[0],13) ^ RR(v[0],22)) + ((v[0] & v[1]) ^ (v[0] & v[2]) ^ (v[1] & v[2]));
        v[7] = v[6]; v[6] = v[5]; v[5] = v[4]; v[4] = v[3] + t1; v[3] = v[2]; v[2] = v[1]; v[1] = v[0]; v[0] = t1 + t2;
    }
    for (i = 0; i < 8; i++) s->h[i] += v[i];
}
static void shaInit(SHA *s)
{
    static const DWORD h0[8] = { 0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19 };
    copy(s->h, h0, 32); s->n = 0; s->len = 0;
}
static void shaAdd(SHA *s, const BYTE *p, DWORD n) { s->len += n; while (n--) { s->b[s->n++] = *p++; if (s->n == 64) { shaBlock(s); s->n = 0; } } }
static void shaEnd(SHA *s, char *d)
{
    U64 bits = s->len << 3; BYTE b = 0x80; int i;
    shaAdd(s, &b, 1); b = 0; while (s->n != 56) shaAdd(s, &b, 1);
    for (i = 7; i >= 0; i--) { b = (BYTE)(bits >> (i * 8)); shaAdd(s, &b, 1); }
    for (i = 0; i < 8; i++) hex(d, s->h[i], 8);
}

/* ---- contents: str "text" | rand SEED SIZE | text SIZE | fill HH SIZE | mix SEED SIZE UNIT ---- */
typedef struct { int kind; DWORD x; U64 size, unit; BYTE fill; const char *s; } GEN;
static int genParse(char **a, int n, GEN *g)
{
    zero(g, sizeof *g);
    if (n >= 2 && same(a[0], "str"))  { g->kind = 1; g->s = a[1]; g->size = slen(a[1]); return 1; }
    if (n >= 3 && same(a[0], "rand")) { g->kind = 2; g->x = (DWORD)number(a[1]); g->size = number(a[2]); return 1; }
    if (n >= 2 && same(a[0], "text")) { g->kind = 3; g->size = number(a[1]); return 1; }
    if (n >= 3 && same(a[0], "fill")) { BYTE b; unhex(a[1], &b, 1); g->fill = b; g->kind = 4; g->size = number(a[2]); return 1; }
    if (n >= 4 && same(a[0], "mix"))  { g->kind = 5; g->x = (DWORD)number(a[1]); g->size = number(a[2]); g->unit = number(a[3]); return 1; }
    return 0;
}
static BYTE randByte(GEN *g, U64 pos)
{
    if ((pos & 3) == 0) { DWORD x = g->x; x ^= x << 13; x ^= x >> 17; x ^= x << 5; g->x = x; }
    return (BYTE)(g->x >> (((DWORD)pos & 3) * 8));
}
static BYTE textByte(U64 pos)   /* 16-byte lines: "line 00000001..\n" with a hexadecimal count */
{
    DWORD line = (DWORD)(pos >> 4), c = (DWORD)pos & 15;
    if (c < 5) return "line "[c];
    if (c < 13) return "0123456789abcdef"[(line >> ((12 - c) * 4)) & 15];
    return ".. \n"[c == 15 ? 3 : c - 13];
}
static void genFill(GEN *g, U64 pos, BYTE *p, DWORD n)
{
    DWORD i;
    for (i = 0; i < n; i++, pos++) switch (g->kind) {
        case 1: p[i] = g->s[(DWORD)pos]; break;
        case 2: p[i] = randByte(g, pos); break;
        case 3: p[i] = textByte(pos); break;
        case 4: p[i] = g->fill; break;
        default: { /* units in turn: text, random, zero, text then zero */
            DWORD u = (DWORD)(pos / g->unit) & 3, in = (DWORD)(pos % g->unit);
            p[i] = u == 0 ? textByte(pos) : u == 1 ? randByte(g, pos) : u == 2 ? 0 : in < (DWORD)g->unit / 2 ? textByte(pos) : 0; }
    }
}

/* ---- opening and writing ---- */
static HANDLE openIt(const WCHAR *p, DWORD access, DWORD how, DWORD extra)
{
    DWORD fl = FILE_FLAG_BACKUP_SEMANTICS | extra;
    if (major >= 5) fl |= X_OPEN_REPARSE;
    return CreateFileW(p, access, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, how, fl, NULL);
}
static DWORD writeGen(HANDLE h, GEN *g)
{
    U64 pos = 0; DWORD w;
    while (pos < g->size) {
        DWORD n = g->size - pos > BUFSZ ? BUFSZ : (DWORD)(g->size - pos);
        genFill(g, pos, io, n);
        if (!WriteFile(h, io, n, &w, NULL) || w != n) return GetLastError() ? GetLastError() : ERROR_DISK_FULL;
        pos += n;
    }
    return 0;
}
static DWORD done(HANDLE h, DWORD e) { if (h != INVALID_HANDLE_VALUE) CloseHandle(h); return e; }
static DWORD doFile(char **a, int n, DWORD extra, DWORD how)
{
    WCHAR p[1100]; GEN g; HANDLE h; DWORD e;
    if (!genParse(a + 1, n - 1, &g)) return ERROR_INVALID_PARAMETER;
    full(a[0], p); h = openIt(p, GENERIC_READ | GENERIC_WRITE, how, extra);
    if (h == INVALID_HANDLE_VALUE) return GetLastError();
    if (how == OPEN_EXISTING) SetFilePointer(h, 0, NULL, FILE_END);
    e = writeGen(h, &g); return done(h, e);
}
static DWORD doWeave(char **a) /* A B ROUNDS CHUNK: two files grow in turn, each closed after its turn, so that both get many runs */
{
    WCHAR p[1100]; GEN g[2]; HANDLE h; DWORD i, k, w, e, rounds = (DWORD)number(a[2]), chunk = (DWORD)number(a[3]); U64 pos = 0;
    if (chunk > BUFSZ) return ERROR_INVALID_PARAMETER;
    for (k = 0; k < 2; k++) { zero(&g[k], sizeof g[k]); g[k].kind = 2; g[k].x = 1000 + k; }
    for (i = 0; i < rounds; i++, pos += chunk) for (k = 0; k < 2; k++) {
        full(a[k], p); h = openIt(p, GENERIC_READ | GENERIC_WRITE, i ? OPEN_EXISTING : CREATE_NEW, 0); if (h == INVALID_HANDLE_VALUE) return GetLastError();
        SetFilePointer(h, 0, NULL, FILE_END); genFill(&g[k], pos, io, chunk);
        e = WriteFile(h, io, chunk, &w, NULL) && FlushFileBuffers(h) ? 0 : GetLastError(); if (done(h, e)) return e;
    }
    return 0;
}
static DWORD doMany(char **a) /* DIR COUNT PREFIX SUFFIX: files PREFIX0000SUFFIX, each holding its own number */
{
    DWORD i, n = (DWORD)number(a[1]), w, e; WCHAR p[1100]; char b[700], t[16]; HANDLE h;
    for (i = 0; i < n; i++) {
        b[0] = 0; add(b, a[0]); add(b, "/"); add(b, a[2]); num(b, i, 10, 4); add(b, a[3]); full(b, p);
        h = openIt(p, GENERIC_WRITE, CREATE_NEW, 0); if (h == INVALID_HANDLE_VALUE) return GetLastError();
        t[0] = 0; num(t, i, 10, 4); e = WriteFile(h, t, slen(t), &w, NULL) ? 0 : GetLastError();
        if (done(h, e)) return e;
    }
    return 0;
}
static DWORD doStreams(char **a) /* PATH COUNT PREFIX SIZE: named streams until the file record overflows */
{
    DWORD i, n = (DWORD)number(a[1]), e; char b[700]; WCHAR p[1100]; GEN g; HANDLE h;
    for (i = 0; i < n; i++) {
        b[0] = 0; add(b, a[0]); add(b, ":"); add(b, a[2]); num(b, i, 10, 3); full(b, p);
        zero(&g, sizeof g); g.kind = 2; g.x = i + 1; g.size = number(a[3]);
        h = openIt(p, GENERIC_WRITE, CREATE_NEW, 0); if (h == INVALID_HANDLE_VALUE) return GetLastError();
        e = writeGen(h, &g); if (done(h, e)) return e;
    }
    return 0;
}
static DWORD backupWrite(const WCHAR *p, DWORD access, DWORD id, const void *data, DWORD n)
{
    HANDLE h; LPVOID ctx = NULL; DWORD w, e = 0; SID_HEAD s;
    h = openIt(p, access, OPEN_EXISTING, 0); if (h == INVALID_HANDLE_VALUE) return GetLastError();
    s.id = id; s.attr = 0; s.sizeLo = n; s.sizeHi = 0; s.nameSize = 0;
    if (!BackupWrite(h, (LPBYTE)&s, 20, &w, FALSE, FALSE, &ctx)) e = GetLastError();
    else if (!BackupWrite(h, (LPBYTE)data, n, &w, FALSE, FALSE, &ctx)) e = GetLastError();
    BackupWrite(h, NULL, 0, &w, TRUE, FALSE, &ctx);
    return done(h, e);
}
static DWORD doLink(char **a) /* NEW EXISTING: through the backup API, which NT 4.0 has; CreateHardLink came later */
{
    WCHAR ex[1100], nw[1100], *q = nw; full(a[1], ex); full(a[0], nw);
    if (nw[0] == '\\' && nw[2] == '?') q = nw + 4;      /* this call wants the plain form */
    return backupWrite(ex, FILE_WRITE_ATTRIBUTES, 5, q, (wlen(q) + 1) * 2);
}
static DWORD doEa(char **a) /* PATH NAME HEXVALUE: a FILE_FULL_EA_INFORMATION list of one */
{
    WCHAR p[1100]; BYTE b[600]; int nn = slen(a[1]), vn; full(a[0], p); zero(b, sizeof b);
    vn = unhex(a[2], b + 8 + nn + 1, 300); b[5] = (BYTE)nn; b[6] = (BYTE)vn; b[7] = (BYTE)(vn >> 8); copy(b + 8, a[1], nn);
    return backupWrite(p, GENERIC_WRITE, 2, b, 8 + nn + 1 + vn);
}
static DWORD doTimes(char **a) /* PATH CREATED ACCESSED WRITTEN, FILETIME values */
{
    WCHAR p[1100]; FILETIME t[3]; int i; HANDLE h; DWORD e; full(a[0], p);
    for (i = 0; i < 3; i++) { U64 v = number(a[i + 1]); t[i].dwLowDateTime = (DWORD)v; t[i].dwHighDateTime = (DWORD)(v >> 32); }
    h = openIt(p, GENERIC_WRITE, OPEN_EXISTING, 0); if (h == INVALID_HANDLE_VALUE) return GetLastError();
    e = SetFileTime(h, &t[0], &t[1], &t[2]) ? 0 : GetLastError(); return done(h, e);
}

/* ---- security ---- */
static int parseSid(const char *s, BYTE *d) /* S-1-A-B-... ; returns its length */
{
    int n = 0; DWORD v; U64 a = 0; s += 4;
    while (*s >= '0' && *s <= '9') a = a * 10 + (*s++ - '0');
    d[0] = 1; for (v = 0; v < 6; v++) d[2 + v] = (BYTE)(a >> ((5 - v) * 8));
    while (*s == '-' && n < 15) { v = 0; s++; while (*s >= '0' && *s <= '9') v = v * 10 + (*s++ - '0'); copy(d + 8 + n * 4, &v, 4); n++; }
    d[1] = (BYTE)n; return 8 + n * 4;
}
static DWORD setSec(const char *path, SECURITY_INFORMATION what, PSECURITY_DESCRIPTOR sd)
{
    WCHAR p[1100]; HANDLE h; DWORD e; full(path, p);      /* through a handle: the restore right then reaches a file that shuts us out */
    h = openIt(p, what == DACL_SECURITY_INFORMATION ? WRITE_DAC : WRITE_OWNER, OPEN_EXISTING, 0); if (h == INVALID_HANDLE_VALUE) return GetLastError();
    e = SetKernelObjectSecurity(h, what, sd) ? 0 : GetLastError(); return done(h, e);
}
static DWORD doOwner(char **a) /* PATH OWNER GROUP */
{
    SECURITY_DESCRIPTOR sd; BYTE o[80], g[80];
    InitializeSecurityDescriptor(&sd, 1); parseSid(a[1], o); parseSid(a[2], g);
    SetSecurityDescriptorOwner(&sd, o, FALSE); SetSecurityDescriptorGroup(&sd, g, FALSE);
    return setSec(a[0], OWNER_SECURITY_INFORMATION | GROUP_SECURITY_INFORMATION, &sd);
}
static BYTE aclBuf[32768];
static DWORD doAcl(char **a, int n) /* PATH empty | null | +SID:MASK:FLAGS -SID:MASK:FLAGS ... | many COUNT */
{
    SECURITY_DESCRIPTOR sd; ACL *acl = (ACL *)aclBuf; BYTE *q = aclBuf + 8; int i, l; DWORD k, cnt = 0;
    InitializeSecurityDescriptor(&sd, 1);
    if (same(a[1], "null")) { SetSecurityDescriptorDacl(&sd, TRUE, NULL, FALSE); return setSec(a[0], DACL_SECURITY_INFORMATION, &sd); }
    if (same(a[1], "many")) {
        for (k = 0; k < (DWORD)number(a[2]); k++) { char s[64]; DWORD mask = 0x00120089; s[0] = 0; add(s, "S-1-5-21-1-2-3-"); dec(s, 1000 + k);
            l = parseSid(s, q + 8); q[0] = 0; q[1] = 0; q[2] = (BYTE)(l + 8); q[3] = 0; copy(q + 4, &mask, 4); q += l + 8; cnt++; }
    } else if (!same(a[1], "empty")) for (i = 1; i < n; i++) {
        char s[200], *c; DWORD mask, fl; lstrcpynA(s, a[i] + 1, 190); c = s; while (*c != ':') c++; *c++ = 0; mask = (DWORD)number(c); while (*c != ':') c++; fl = (DWORD)number(c + 1);
        l = parseSid(s, q + 8); q[0] = a[i][0] == '-'; q[1] = (BYTE)fl; q[2] = (BYTE)(l + 8); q[3] = 0; copy(q + 4, &mask, 4); q += l + 8; cnt++;
    }
    acl->AclRevision = 2; acl->Sbz1 = 0; acl->AclSize = (WORD)(q - aclBuf); acl->AceCount = (WORD)cnt; acl->Sbz2 = 0;
    SetSecurityDescriptorDacl(&sd, TRUE, acl, FALSE); return setSec(a[0], DACL_SECURITY_INFORMATION, &sd);
}
static void privilege(const char *name)
{
    HANDLE t; TOKEN_PRIVILEGES tp;
    if (!OpenProcessToken(GetCurrentProcess(), TOKEN_ADJUST_PRIVILEGES | TOKEN_QUERY, &t)) return;
    tp.PrivilegeCount = 1; tp.Privileges[0].Attributes = SE_PRIVILEGE_ENABLED;
    if (LookupPrivilegeValueA(NULL, name, &tp.Privileges[0].Luid)) AdjustTokenPrivileges(t, FALSE, &tp, 0, NULL, NULL);
    CloseHandle(t);
}

/* ---- control codes ---- */
static DWORD ctl(const char *path, DWORD access, DWORD code, void *in, DWORD n)
{
    WCHAR p[1100]; HANDLE h; DWORD r, e; full(path, p); h = openIt(p, access, OPEN_EXISTING, 0); if (h == INVALID_HANDLE_VALUE) return GetLastError();
    e = DeviceIoControl(h, code, in, n, NULL, 0, &r, NULL) ? 0 : GetLastError(); return done(h, e);
}
static DWORD doJunction(char **a) /* PATH TARGET (such as C:\folder); the folder must exist */
{
    BYTE b[1024]; WCHAR t[300]; WORD l, v; DWORD tag = 0xA0000003; int n; zero(b, sizeof b);
    t[0] = '\\'; t[1] = '?'; t[2] = '?'; t[3] = '\\'; n = 4 + utf(a[1], t + 4, 250); l = (WORD)(n * 2);
    copy(b, &tag, 4); v = (WORD)(8 + l + 2 + 2); copy(b + 4, &v, 2); copy(b + 10, &l, 2); v = (WORD)(l + 2); copy(b + 12, &v, 2); copy(b + 16, t, l);
    return ctl(a[0], GENERIC_WRITE, X_SET_REPARSE, b, 8 + 8 + l + 4);
}

/* ---- the listing ---- */
static void emit(const char *s) { put(hList, s, slen(s)); put(hList, "\r\n", 2); }
static void ft(char *d, FILETIME *t) { add(d, "\t"); hex(d, (U64)t->dwHighDateTime << 32 | t->dwLowDateTime, 16); }
static char line[200000];
static BYTE big[BUFSZ];
static void trouble(const char *path, const char *what) { char b[1500]; b[0] = 0; add(b, "!\t"); add(b, path); add(b, "\t"); add(b, what); add(b, "\t"); dec(b, GetLastError()); emit(b); }
static void hashOf(const char *shown, WCHAR *p, const WCHAR *stream, int sn)
{
    HANDLE h; SHA s; DWORD r; int n = wlen(p);
    if (sn) { copy(p + n, stream, sn * 2); p[n + sn] = 0; }
    h = openIt(p, GENERIC_READ, OPEN_EXISTING, FILE_FLAG_POSIX_SEMANTICS); p[n] = 0;
    if (h == INVALID_HANDLE_VALUE) { trouble(shown, "open-stream"); return; }
    shaInit(&s); do { if (!ReadFile(h, big, BUFSZ, &r, NULL)) { trouble(shown, "read"); break; } shaAdd(&s, big, r); } while (r);
    CloseHandle(h); line[0] = 0; add(line, "S\t"); add(line, shown); add(line, "\t"); out16(line, stream, sn); add(line, "\t"); dec(line, s.len); add(line, "\t"); shaEnd(&s, line); emit(line);
}
static BYTE secBuf[70000];
static WCHAR names[60000];      /* the stream names of one file, each with its zero; BackupRead locks a stream, so it is read afterwards */
static void record(const char *shown, WCHAR *p, DWORD isDir) /* what the record says, through a handle */
{
    HANDLE h; BY_HANDLE_FILE_INFORMATION f; DWORD n, r, i; LPVOID ctx = NULL; SID_HEAD s; WCHAR name[300]; int used = 0, at;
    h = openIt(p, GENERIC_READ, OPEN_EXISTING, FILE_FLAG_POSIX_SEMANTICS); if (h == INVALID_HANDLE_VALUE) { trouble(shown, "open"); return; }
    if (GetFileInformationByHandle(h, &f)) {
        line[0] = 0; add(line, "R\t"); add(line, shown); add(line, "\t"); hex(line, f.dwFileAttributes, 8); add(line, "\t"); dec(line, (U64)f.nFileSizeHigh << 32 | f.nFileSizeLow);
        ft(line, &f.ftCreationTime); ft(line, &f.ftLastAccessTime); ft(line, &f.ftLastWriteTime);
        add(line, "\t"); dec(line, f.nNumberOfLinks); add(line, "\t"); hex(line, (U64)f.nFileIndexHigh << 32 | f.nFileIndexLow, 16); emit(line);
    } else trouble(shown, "information");
    if (major >= 5) {
        if (DeviceIoControl(h, X_GET_REPARSE, NULL, 0, big, 16384, &r, NULL)) { line[0] = 0; add(line, "X\t"); add(line, shown); add(line, "\t"); for (i = 0; i < r; i++) hex(line, big[i], 2); emit(line); }
        if (DeviceIoControl(h, X_GET_OBJECT_ID, NULL, 0, big, 64, &r, NULL)) { line[0] = 0; add(line, "O\t"); add(line, shown); add(line, "\t"); for (i = 0; i < r; i++) hex(line, big[i], 2); emit(line); }
    }
    /* streams and extended attributes: only the backup API names them on NT 4.0 */
    for (;;) {
        if (!BackupRead(h, (LPBYTE)&s, 20, &r, FALSE, FALSE, &ctx) || r < 20) break;
        n = s.nameSize; if (n > 590) break;
        if (n && (!BackupRead(h, (LPBYTE)name, n, &r, FALSE, FALSE, &ctx) || r != n)) break;
        name[n / 2] = 0;
        if (s.id == 4) { if (used + n / 2 + 1 > 60000) trouble(shown, "too-many-streams"); else { copy(names + used, name, n + 2); used += n / 2 + 1; } }
        if (s.id == 2 && s.sizeLo < 60000) {
            if (BackupRead(h, big, s.sizeLo, &r, FALSE, FALSE, &ctx)) { line[0] = 0; add(line, "E\t"); add(line, shown); add(line, "\t"); for (i = 0; i < r; i++) hex(line, big[i], 2); emit(line); }
        } else if (s.sizeLo || s.sizeHi) { DWORD lo, hi; BackupSeek(h, s.sizeLo, s.sizeHi, &lo, &hi, &ctx); }
    }
    BackupRead(h, NULL, 0, &r, TRUE, FALSE, &ctx);
    if (GetKernelObjectSecurity(h, OWNER_SECURITY_INFORMATION | GROUP_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION, secBuf, sizeof secBuf, &n)) {
        n = GetSecurityDescriptorLength(secBuf); line[0] = 0; add(line, "P\t"); add(line, shown); add(line, "\t");
        if (n < 90000) for (i = 0, r = slen(line); i < n; i++) { line[r++] = "0123456789abcdef"[secBuf[i] >> 4]; line[r++] = "0123456789abcdef"[secBuf[i] & 15]; } line[r] = 0; emit(line);
    } else trouble(shown, "security");
    CloseHandle(h);
    if (!isDir) hashOf(shown, p, name, 0);
    for (at = 0; at < used; at += wlen(names + at) + 1) hashOf(shown, p, names + at, wlen(names + at));
}
static void walk(char *shown, WCHAR *p, int pass) /* pass 1: folders only, the index entry's copy; pass 2: each file */
{
    WIN32_FIND_DATAW *f = (WIN32_FIND_DATAW *)LocalAlloc(LPTR, sizeof *f); HANDLE h; int n = wlen(p), m = slen(shown);
    if (!f) return;
    if (p[n - 1] != '\\') { p[n] = '\\'; p[n + 1] = 0; } wadd(p, L"*"); h = FindFirstFileW(p, f); p[n] = 0;
    if (h == INVALID_HANDLE_VALUE) { trouble(shown, "list"); LocalFree(f); return; }
    do {
        WCHAR *c = f->cFileName; if (c[0] == '.' && (!c[1] || (c[1] == '.' && !c[2]))) continue;
        if (m + wlen(c) * 6 > 7000) { trouble(shown, "path-too-long"); continue; }
        if (p[n - 1] != '\\') { p[n] = '\\'; p[n + 1] = 0; } wadd(p, c); if (m) add(shown, "/"); out16(shown, c, 300);
        if (pass == 1) {
            line[0] = 0; add(line, "I\t"); add(line, shown); add(line, "\t"); out16(line, f->cAlternateFileName, 14); add(line, "\t"); hex(line, f->dwFileAttributes, 8); add(line, "\t");
            dec(line, (U64)f->nFileSizeHigh << 32 | f->nFileSizeLow); ft(line, &f->ftCreationTime); ft(line, &f->ftLastAccessTime); ft(line, &f->ftLastWriteTime);
            add(line, "\t"); hex(line, f->dwFileAttributes & 0x400 ? f->dwReserved0 : 0, 8); emit(line);
        } else record(shown, p, f->dwFileAttributes & 0x10);
        if ((f->dwFileAttributes & 0x10) && !(f->dwFileAttributes & 0x400)) walk(shown, p, pass);
        p[n] = 0; shown[m] = 0;
    } while (FindNextFileW(h, f));
    if (GetLastError() != ERROR_NO_MORE_FILES) trouble(shown, "next");
    FindClose(h); LocalFree(f);
}
static char shownBuf[8192];
static WCHAR walkBuf[4096];
static DWORD doList(const char *name)
{
    char b[MAX_PATH]; b[0] = 0; add(b, logRoot); add(b, name);
    hList = CreateFileA(b, GENERIC_WRITE, FILE_SHARE_READ, NULL, CREATE_ALWAYS, 0, NULL); if (hList == INVALID_HANDLE_VALUE) return GetLastError();
    shownBuf[0] = 0; walkBuf[0] = 0; wadd(walkBuf, root); if (folderMode) walkBuf[wlen(walkBuf) - 1] = 0; walk(shownBuf, walkBuf, 1);
    full(".", walkBuf); record(".", walkBuf, 1);
    shownBuf[0] = 0; walkBuf[0] = 0; wadd(walkBuf, root); if (folderMode) walkBuf[wlen(walkBuf) - 1] = 0; walk(shownBuf, walkBuf, 2);
    emit("END"); FlushFileBuffers(hList); CloseHandle(hList); hList = INVALID_HANDLE_VALUE; return 0;
}

/* ---- commands ---- */
static DWORD runCmd(char *cmd, const char *answers, DWORD limit, DWORD *code)
{
    SECURITY_ATTRIBUTES sa; HANDLE ri, wi, ro, wo, wo2, self = GetCurrentProcess(); STARTUPINFOA si; PROCESS_INFORMATION pi; DWORD r, w, t0 = GetTickCount(), e = 0, avail; char b[600]; int k = 0;
    sa.nLength = sizeof sa; sa.lpSecurityDescriptor = NULL; sa.bInheritHandle = TRUE;
    if (!CreatePipe(&ri, &wi, &sa, 4096) || !CreatePipe(&ro, &wo, &sa, 65536)) return GetLastError();
    DuplicateHandle(self, wi, self, &wi, 0, FALSE, DUPLICATE_SAME_ACCESS | DUPLICATE_CLOSE_SOURCE);
    DuplicateHandle(self, ro, self, &ro, 0, FALSE, DUPLICATE_SAME_ACCESS | DUPLICATE_CLOSE_SOURCE);
    DuplicateHandle(self, wo, self, &wo2, 0, TRUE, DUPLICATE_SAME_ACCESS);
    zero(&si, sizeof si); si.cb = sizeof si; si.dwFlags = STARTF_USESTDHANDLES; si.hStdInput = ri; si.hStdOutput = wo; si.hStdError = wo2;
    if (!CreateProcessA(NULL, cmd, NULL, NULL, TRUE, CREATE_NO_WINDOW, NULL, NULL, &si, &pi)) e = GetLastError();
    CloseHandle(ri); CloseHandle(wo); CloseHandle(wo2);
    if (e) { CloseHandle(wi); CloseHandle(ro); return e; }
    while (*answers) { char c = *answers++; if (c == ',') c = '\n'; if (c == '\n') WriteFile(wi, "\r", 1, &w, NULL); WriteFile(wi, &c, 1, &w, NULL); }
    CloseHandle(wi);
    for (;;) {
        int over = WaitForSingleObject(pi.hProcess, 100) == WAIT_OBJECT_0;
        while (PeekNamedPipe(ro, NULL, 0, NULL, &avail, NULL) && avail && ReadFile(ro, io, 512, &r, NULL) && r)
            for (w = 0; w < r; w++) { char c = io[w]; if (c == '\n' || c == '\r' || k > 500) { b[k] = 0; if (k) say("OUT", b); k = 0; } else if (c) b[k++] = c; }
        if (over) break;
        if (GetTickCount() - t0 > limit * 1000) { TerminateProcess(pi.hProcess, 999); e = WAIT_TIMEOUT; break; }
    }
    b[k] = 0; if (k) say("OUT", b);
    GetExitCodeProcess(pi.hProcess, code); CloseHandle(pi.hProcess); CloseHandle(pi.hThread); CloseHandle(ro); return e;
}

/* ---- the target: found by its disk signature, never by a letter ---- */
static int diskOf(char l) /* number of the disk behind a drive letter, or -1 */
{
    char v[] = "\\\\.\\?:", d[] = "?:", t[300]; HANDLE h; DWORD o[3], r; int i, n = 0; v[4] = l; d[0] = l;
    h = CreateFileA(v, 0, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING, 0, NULL);
    if (h != INVALID_HANDLE_VALUE) { BOOL ok = DeviceIoControl(h, X_DEVICE_NUMBER, NULL, 0, o, sizeof o, &r, NULL); CloseHandle(h); if (ok && o[0] == 7) return (int)o[1]; }
    if (!QueryDosDeviceA(d, t, sizeof t)) return -1;            /* NT 4.0: \Device\Harddisk1\Partition1 */
    for (i = 0; "\\Device\\Harddisk"[i]; i++) if (t[i] != "\\Device\\Harddisk"[i]) return -1;
    if (t[i] < '0' || t[i] > '9') return -1;
    while (t[i] >= '0' && t[i] <= '9') n = n * 10 + (t[i++] - '0');
    return t[i] == '\\' ? n : -1;
}
static int findTarget(void)
{
    char p[] = "\\\\.\\PhysicalDrive?", s[16], b[80]; BYTE mbr[512]; HANDLE h; DWORD r, i, found = 0; char l;
    for (i = 0; i < 8; i++) {
        p[17] = (char)('0' + i); h = CreateFileA(p, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING, 0, NULL); if (h == INVALID_HANDLE_VALUE) continue;
        r = 0; ReadFile(h, mbr, 512, &r, NULL); CloseHandle(h); if (r != 512) continue;
        s[0] = 0; hex(s, *(DWORD *)(mbr + 0x1B8), 8); b[0] = 0; add(b, p); add(b, " signature "); add(b, s); say("DISK", b);
        if (same(s, signature)) { targetDisk = i; found++; }
    }
    if (found != 1) { sayNum("ERROR", "disks with the target's signature:", found); return 0; }
    for (l = 'C'; l <= 'Z'; l++) if (diskOf(l) == (int)targetDisk) { letter = l; break; }
    if (!letter) { /* an unformatted partition may have none */
        char d[60]; d[0] = 0; add(d, "\\Device\\Harddisk"); dec(d, targetDisk); add(d, "\\Partition1");
        if (!DefineDosDeviceA(DDD_RAW_TARGET_PATH, "T:", d)) { sayNum("ERROR", "no letter for the target, error", GetLastError()); return 0; }
        letter = 'T'; say("NOTE", "letter T: made for the target");
    }
    b[0] = letter; b[1] = 0; add(b, ": is the target"); say("DISK", b);
    root[0] = 0; wadd(root, L"\\\\?\\?:\\"); root[4] = letter; rootA[0] = letter; rootA[1] = 0; add(rootA, ":\\"); return 1;
}
static HANDLE openVol(void) { char v[] = "\\\\.\\?:"; v[4] = letter; return CreateFileA(v, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING, 0, NULL); }
static HANDLE hHeld = INVALID_HANDLE_VALUE;
static DWORD doClose(void) /* flush, lock, dismount; the handle stays open so that nothing mounts the volume again */
{
    DWORD r, i, e = 0; HANDLE h = openVol(); if (h == INVALID_HANDLE_VALUE) return GetLastError();
    if (!FlushFileBuffers(h)) sayNum("NOTE", "flush of the volume, error", GetLastError());
    for (i = 0; i < 20; i++) { e = DeviceIoControl(h, X_LOCK_VOLUME, NULL, 0, NULL, 0, &r, NULL) ? 0 : GetLastError(); if (!e) break; Sleep(500); }
    if (e) { sayNum("NOTE", "lock, error", e); CloseHandle(h); return e; }
    e = DeviceIoControl(h, X_DISMOUNT_VOLUME, NULL, 0, NULL, 0, &r, NULL) ? 0 : GetLastError();
    if (!e) hHeld = h; else CloseHandle(h);
    return e;
}
static DWORD doQuery(void)
{
    char fs[32], lb[64], b[300]; DWORD sn, mx, fl, r; HANDLE h; BYTE d[96]; int i; lb[0] = fs[0] = 0;
    if (!GetVolumeInformationA(rootA, lb, sizeof lb, &sn, &mx, &fl, fs, sizeof fs)) return GetLastError();
    b[0] = 0; add(b, fs); add(b, " label="); add(b, lb); add(b, " serial="); hex(b, sn, 8); add(b, " flags="); hex(b, fl, 8); say("VOLUME", b);
    h = openVol(); if (h == INVALID_HANDLE_VALUE) return GetLastError();
    if (DeviceIoControl(h, X_NTFS_DATA, NULL, 0, d, sizeof d, &r, NULL)) { b[0] = 0; for (i = 0; i < (int)r; i++) hex(b, d[i], 2); say("NTFSDATA", b); } else sayNum("NOTE", "NTFS volume data, error", GetLastError());
    CloseHandle(h); return 0;
}
static void doSettings(void) /* what changes how NTFS writes, as this machine has it */
{
    static const char *n[] = { "NtfsDisable8dot3NameCreation", "NtfsDisableLastAccessUpdate", "NtfsAllowExtendedCharacterIn8dot3Name", "NtfsMftZoneReservation", "NtfsEncryptPagingFile", "Win31FileSystem", NULL };
    HKEY k; DWORD v, t, l; int i; OSVERSIONINFOA o; char b[300];
    o.dwOSVersionInfoSize = sizeof o; GetVersionExA(&o); b[0] = 0; dec(b, o.dwMajorVersion); add(b, "."); dec(b, o.dwMinorVersion); add(b, "."); dec(b, o.dwBuildNumber & 0xFFFF); add(b, " "); add(b, o.szCSDVersion); say("WINDOWS", b);
    if (RegOpenKeyExA(HKEY_LOCAL_MACHINE, "SYSTEM\\CurrentControlSet\\Control\\FileSystem", 0, KEY_READ, &k)) return;
    for (i = 0; n[i]; i++) { l = 4; if (RegQueryValueExA(k, n[i], NULL, &t, (LPBYTE)&v, &l)) { b[0] = 0; add(b, n[i]); add(b, " absent"); say("SETTING", b); } else sayNum("SETTING", n[i], v); }
    RegCloseKey(k);
}

/* ---- the job ---- */
static int split(char *s, char **a) /* words, "quoted words"; \" and \\ inside quotes, \uXXXX is left for utf() */
{
    int n = 0;
    while (*s && n < MAXARG) {
        while (*s == ' ' || *s == '\t') s++; if (!*s || *s == '#') break;
        if (*s == '"') { char *d = ++s; a[n++] = s; while (*s && *s != '"') { if (*s == '\\' && (s[1] == '"' || s[1] == '\\')) s++; *d++ = *s++; } if (*s) s++; *d = 0; }
        else { a[n++] = s; while (*s && *s != ' ' && *s != '\t') s++; if (*s) *s++ = 0; }
    }
    return n;
}
static DWORD step(char **a, int n, DWORD limit, DWORD *code, DWORD *want)
{
    WCHAR p[1100], q[1100]; char *v = a[0]; HANDLE h; DWORD e;
    #define NEED(k) if (n < (k)) return ERROR_INVALID_PARAMETER
    if (same(v, "mkdir"))    { NEED(2); full(a[1], p); return CreateDirectoryW(p, NULL) ? 0 : GetLastError(); }
    if (same(v, "file"))     { NEED(4); return doFile(a + 1, n - 1, 0, CREATE_NEW); }
    if (same(v, "posix"))    { NEED(4); return doFile(a + 1, n - 1, FILE_FLAG_POSIX_SEMANTICS, CREATE_NEW); }
    if (same(v, "append"))   { NEED(4); return doFile(a + 1, n - 1, 0, OPEN_EXISTING); }
    if (same(v, "many"))     { NEED(5); return doMany(a + 1); }
    if (same(v, "streams"))  { NEED(5); return doStreams(a + 1); }
    if (same(v, "weave"))    { NEED(5); return doWeave(a + 1); }
    if (same(v, "link"))     { NEED(3); return doLink(a + 1); }
    if (same(v, "ea"))       { NEED(4); return doEa(a + 1); }
    if (same(v, "times"))    { NEED(5); return doTimes(a + 1); }
    if (same(v, "owner"))    { NEED(4); return doOwner(a + 1); }
    if (same(v, "acl"))      { NEED(3); return doAcl(a + 1, n - 1); }
    if (same(v, "attr"))     { NEED(3); full(a[1], p); return SetFileAttributesW(p, (DWORD)number(a[2])) ? 0 : GetLastError(); }
    if (same(v, "delete"))   { NEED(2); full(a[1], p); return DeleteFileW(p) || RemoveDirectoryW(p) ? 0 : GetLastError(); }
    if (same(v, "rename"))   { NEED(3); full(a[1], p); full(a[2], q); return MoveFileW(p, q) ? 0 : GetLastError(); }
    if (same(v, "compress")) { WORD f = 1; NEED(2); return ctl(a[1], GENERIC_READ | GENERIC_WRITE, X_SET_COMPRESSION, &f, 2); }
    if (same(v, "sparse"))   { NEED(2); return ctl(a[1], GENERIC_WRITE, X_SET_SPARSE, NULL, 0); }
    if (same(v, "hole"))     { U64 z[2]; NEED(4); z[0] = number(a[2]); z[1] = z[0] + number(a[3]); return ctl(a[1], GENERIC_WRITE, X_SET_ZERO_DATA, z, 16); }
    if (same(v, "objid"))    { BYTE b[64]; NEED(3); zero(b, 64); unhex(a[2], b, 64); return ctl(a[1], GENERIC_WRITE, X_SET_OBJECT_ID, b, 64); }
    if (same(v, "junction")) { NEED(3); return doJunction(a + 1); }
    if (same(v, "size"))     { LONG hi; U64 z; NEED(3); z = number(a[2]); hi = (LONG)(z >> 32); full(a[1], p); h = openIt(p, GENERIC_WRITE, OPEN_EXISTING, 0); if (h == INVALID_HANDLE_VALUE) return GetLastError();
                               SetFilePointer(h, (LONG)z, &hi, FILE_BEGIN); e = SetEndOfFile(h) ? 0 : GetLastError(); return done(h, e); }
    if (same(v, "flush"))    { NEED(2); full(a[1], p); h = openIt(p, GENERIC_READ | GENERIC_WRITE, OPEN_EXISTING, 0); if (h == INVALID_HANDLE_VALUE) return GetLastError(); e = FlushFileBuffers(h) ? 0 : GetLastError(); return done(h, e); }
    if (same(v, "idle"))     { NEED(2); Sleep((DWORD)number(a[1]) * 1000); return 0; }
    if (same(v, "settings")) { doSettings(); return 0; }
    if (same(v, "list"))     { NEED(2); return doList(a[1]); }
    if (folderMode) return ERROR_CALL_NOT_IMPLEMENTED;          /* everything below needs a volume of its own */
    if (same(v, "query"))    return doQuery();
    if (same(v, "close"))    return doClose();
    if (same(v, "cut"))      { cutAsked = 1; return 0; }
    if (same(v, "tool"))     { /* tool ANSWERS COMMAND...: {T} becomes the target's letter; exit code must be 0 */
        char c[700]; int i, k; NEED(3); c[0] = 0; for (i = 2; i < n; i++) { if (i > 2) add(c, " "); add(c, a[i]); }
        for (k = 0; c[k]; k++) if (c[k] == '{' && c[k+1] == 'T' && c[k+2] == '}') { c[k] = letter; copy(c + k + 1, c + k + 3, slen(c + k + 3) + 1); }
        say("RUN", c); *want = 0; return runCmd(c, same(a[1], "-") ? "" : a[1], limit, code); }
    return ERROR_INVALID_FUNCTION;
}
static char *jobText;
static int readJob(const char *name)
{
    HANDLE h = CreateFileA(name, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL); DWORD n, r; if (h == INVALID_HANDLE_VALUE) return 0;
    n = GetFileSize(h, NULL); jobText = (char *)LocalAlloc(LPTR, n + 2); r = 0; ReadFile(h, jobText, n, &r, NULL); CloseHandle(h); return r == n && n;
}
static void eachLine(int look) /* look: only the header words; else the steps */
{
    char *s = jobText, *e, *a[MAXARG], text[900]; int n, may; DWORD limit, err, code, want, t0;
    while (*s && !cutAsked) {
        e = s; while (*e && *e != '\n' && *e != '\r') e++;
        { int l = (int)(e - s); if (l > 890) { if (!look) { failed = 1; say("ERROR", "line too long"); } return; } copy(text, s, l); text[l] = 0; }
        s = e; while (*s == '\n' || *s == '\r') s++;
        limit = 60; may = 0;
        n = split(text, a); if (!n) continue;
        if (same(a[0], "job") || same(a[0], "base") || same(a[0], "signature")) { if (look && n > 1 && same(a[0], "signature")) lstrcpynA(signature, a[1], 16); continue; }
        if (look) continue;
        { char shown[900]; shown[0] = 0;
          { int i; for (i = 0; i < n; i++) { if (i) add(shown, " "); add(shown, a[i]); } }
          stepNo++; { char b[1000]; b[0] = 0; dec(b, stepNo); add(b, " "); add(b, shown); say("START", b); } }
        { char **x = a; int m = n; /* prefixes: limit=SECONDS, may (the job goes on when it fails) */
          while (m) { if (same(x[0], "may")) may = 1; else if (x[0][0] == 'l' && x[0][1] == 'i' && x[0][5] == '=') limit = (DWORD)number(x[0] + 6); else break; x++; m--; }
          code = want = 0; t0 = GetTickCount(); deadline = (LONG)((t0 + limit * 1000 + 15000) | 1); err = m ? step(x, m, limit, &code, &want) : ERROR_INVALID_PARAMETER; deadline = 0; }
        { char b[200]; b[0] = 0; dec(b, stepNo); add(b, " error="); dec(b, err); add(b, " exit="); dec(b, code); add(b, " ms="); dec(b, GetTickCount() - t0); if (may && (err || code != want)) add(b, " allowed"); say("END", b); }
        if ((err || code != want) && !may) { failed = 1; say("ERROR", "the job stops here"); return; }
    }
}

/* ---- finding the job and the log disk ---- */
static int hasFile(char l, const char *name) { char b[40]; b[0] = l; b[1] = 0; add(b, ":\\"); add(b, name); return GetFileAttributesA(b) != 0xFFFFFFFF; }
static void copyLogs(void) /* not $winnt$.inf: it holds the product key */
{
    static const char *f[] = { "?:\\$WIN_NT$.~LS\\setuplog.txt", "%\\setuplog.txt", "%\\setupact.log", "%\\setuperr.log", "%\\setupapi.log", "%\\corpusjob.txt", NULL };
    static const char *g[] = { "System", "Application", NULL };
    char win[MAX_PATH], from[MAX_PATH], to[MAX_PATH]; int i; GetWindowsDirectoryA(win, sizeof win); CreateDirectoryA(logRoot, NULL);
    for (i = 0; f[i]; i++) { const char *b = f[i]; from[0] = 0; if (*b == '%') { add(from, win); add(from, b + 1); } else { from[0] = win[0]; from[1] = 0; add(from, b + 1); }
        to[0] = 0; add(to, logRoot); add(to, "SETUP"); dec(to, i); add(to, ".TXT"); CopyFileA(from, to, FALSE); }
    for (i = 0; g[i]; i++) { HANDLE h = OpenEventLogA(NULL, g[i]); if (!h) continue; to[0] = 0; add(to, logRoot); add(to, i ? "APPLIC.EVT" : "SYSTEM.EVT"); DeleteFileA(to); if (!BackupEventLogA(h, to)) sayNum("NOTE", "event log, error", GetLastError()); CloseEventLog(h); }
}
static void runJob(void)
{
    char b[MAX_PATH], l; int i, jobs = 0, logs = 0; OSVERSIONINFOA o; DWORD k;
    openCom(); say("HELLO", "job.exe");
    o.dwOSVersionInfoSize = sizeof o; GetVersionExA(&o); major = (int)o.dwMajorVersion;
    if (major > 5 || (major == 5 && o.dwMinorVersion > 0)) { say("ERROR", "refused: service mode is for NT 4.0 and Windows 2000"); return; }
    CreateThread(NULL, 0, heart, NULL, 0, &k);
    for (i = 0; i < 60; i++) { /* the disks may come late */
        jobs = logs = 0;
        for (l = 'C'; l <= 'Z'; l++) { if (hasFile(l, "JOBDISK.TAG")) { jobs++; jobRoot[0] = l; jobRoot[1] = 0; add(jobRoot, ":\\"); } if (hasFile(l, "LOGDISK.TAG")) { logs++; logRoot[0] = l; logRoot[1] = 0; add(logRoot, ":\\"); } }
        if (jobs && logs) break; Sleep(1000);
    }
    if (!jobs && !logs) { say("IDLE", "no job disk, no log disk: nothing to do"); goto down; }     /* the first start after the installation */
    if (jobs != 1 || logs != 1) { sayNum("ERROR", "job disks times 10 plus log disks:", jobs * 10 + logs); goto down; }
    if (GetFileAttributesA((b[0] = 0, add(b, logRoot), add(b, "LOG.TXT"), b)) != 0xFFFFFFFF) { say("ERROR", "this log disk was used already"); goto down; }
    hLog = CreateFileA(b, GENERIC_WRITE, FILE_SHARE_READ, NULL, CREATE_NEW, FILE_FLAG_WRITE_THROUGH, NULL);
    if (hLog == INVALID_HANDLE_VALUE) { sayNum("ERROR", "log, error", GetLastError()); goto down; }
    say("LOG", "opened");
    privilege("SeRestorePrivilege"); privilege("SeBackupPrivilege"); privilege("SeSecurityPrivilege"); privilege("SeTakeOwnershipPrivilege"); privilege("SeShutdownPrivilege");
    b[0] = 0; add(b, jobRoot); add(b, "JOB.TXT"); if (!readJob(b)) { say("ERROR", "JOB.TXT cannot be read"); failed = 1; goto down; }
    eachLine(1); if (!signature[0] || !findTarget()) { say("ERROR", "no target"); failed = 1; goto down; }
    doSettings(); eachLine(0);
    if (cutAsked) { say("CUT", "now"); for (;;) Sleep(60000); }
    copyLogs();
down:
    say("RESULT", failed ? "FAILED" : "OK");
    if (hLog != INVALID_HANDLE_VALUE) { FlushFileBuffers(hLog); CloseHandle(hLog); hLog = INVALID_HANDLE_VALUE; }
    privilege("SeShutdownPrivilege");
    if (!InitiateSystemShutdownA(NULL, NULL, 0, TRUE, FALSE)) sayNum("ERROR", "shutdown, error", GetLastError());
}

/* ---- service ---- */
static void report(DWORD s) { st.dwServiceType = SERVICE_WIN32_OWN_PROCESS; st.dwCurrentState = s; st.dwControlsAccepted = s == SERVICE_RUNNING ? SERVICE_ACCEPT_SHUTDOWN : 0; SetServiceStatus(hSvc, &st); }
static void WINAPI control(DWORD c) { if (c == SERVICE_CONTROL_SHUTDOWN) say("DOWN", "Windows is shutting down"); report(SERVICE_RUNNING); }
static void WINAPI serviceMain(DWORD n, LPSTR *a) { (void)n; (void)a; hSvc = RegisterServiceCtrlHandlerA(SVC, control); report(SERVICE_RUNNING); runJob(); for (;;) Sleep(60000); }
static void setValue(const char *key, const char *name, DWORD v)
{
    HKEY k; DWORD d; if (RegCreateKeyExA(HKEY_LOCAL_MACHINE, key, 0, NULL, 0, KEY_WRITE, NULL, &k, &d)) return;
    RegSetValueExA(k, name, 0, REG_DWORD, (LPBYTE)&v, 4); RegCloseKey(k);
}
static int install(int restart)
{
    /* off on Windows 2000, because they write to the target: Indexing, Link Tracking, scheduler. NT 4.0 has no such ones but the last. */
    static const char *off[] = { "cisvc", "TrkWks", "TrkSvr", "Schedule", NULL };
    char me[MAX_PATH], to[MAX_PATH]; SC_HANDLE m, s; int ok, i;
    GetModuleFileNameA(NULL, me, sizeof me); GetWindowsDirectoryA(to, sizeof to); add(to, "\\job.exe"); CopyFileA(me, to, FALSE);
    if (GetFileAttributesA(to) == 0xFFFFFFFF) return 1; SetFileAttributesA(to, FILE_ATTRIBUTE_NORMAL);
    m = OpenSCManagerA(NULL, NULL, SC_MANAGER_ALL_ACCESS); if (!m) return 2;
    s = CreateServiceA(m, SVC, "Corpus job", SERVICE_ALL_ACCESS, SERVICE_WIN32_OWN_PROCESS, SERVICE_AUTO_START, SERVICE_ERROR_NORMAL, to, NULL, NULL, NULL, NULL, NULL);
    ok = s || GetLastError() == ERROR_SERVICE_EXISTS; if (s) CloseServiceHandle(s);
    for (i = 0; off[i]; i++) if ((s = OpenServiceA(m, off[i], SERVICE_CHANGE_CONFIG)) != NULL) { ChangeServiceConfigA(s, SERVICE_NO_CHANGE, SERVICE_DISABLED, SERVICE_NO_CHANGE, NULL, NULL, NULL, NULL, NULL, NULL, NULL); CloseServiceHandle(s); }
    CloseServiceHandle(m);
    setValue("SYSTEM\\CurrentControlSet\\Control\\FileSystem", "NtfsDisableLastAccessUpdate", 1);
    setValue("SYSTEM\\CurrentControlSet\\Control\\CrashControl", "AutoReboot", 0);
    setValue("SYSTEM\\CurrentControlSet\\Control\\Windows", "ErrorMode", 2);
    setValue("SYSTEM\\CurrentControlSet\\Control\\Windows", "NoPopUpsOnBoot", 1);
    if (ok && restart) { privilege("SeShutdownPrivilege"); InitiateSystemShutdownA(NULL, NULL, 0, TRUE, TRUE); }
    return ok ? 0 : 3;
}
static int isOld(void) { OSVERSIONINFOA o; o.dwOSVersionInfoSize = sizeof o; GetVersionExA(&o); return o.dwMajorVersion < 5 || (o.dwMajorVersion == 5 && o.dwMinorVersion == 0); }
void __cdecl entry(void)
{
    static char cmd[2000]; char *a[MAXARG]; int n; SERVICE_TABLE_ENTRYA t[2]; OSVERSIONINFOA o;
    InitializeCriticalSection(&cs); SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | 0x8000);
    lstrcpynA(cmd, GetCommandLineA(), sizeof cmd); { char *c; for (c = cmd; *c; c++) if (*c == '\\') *c = '/'; }   /* split() treats a backslash as an escape */
    n = split(cmd, a);
    if (n > 1 && same(a[1], "/version")) ExitProcess(0);
    if (n > 1 && same(a[1], "/install")) ExitProcess(isOld() ? install(n > 2 && same(a[2], "/restart")) : 4);     /* never on a newer Windows */
    if (n > 4 && same(a[1], "/folder")) {
        char *f; int i; folderMode = 1; o.dwOSVersionInfoSize = sizeof o; GetVersionExA(&o); major = (int)o.dwMajorVersion;
        root[0] = 0; wadd(root, L"\\\\?\\"); i = 4 + utf(a[2], root + 4, 200); root[i] = '\\'; root[i + 1] = 0; for (i = 4; root[i]; i++) if (root[i] == '/') root[i] = '\\';
        lstrcpynA(logRoot, a[4], 200); add(logRoot, "/"); for (f = logRoot; *f; f++) if (*f == '/') *f = '\\';
        { char b[MAX_PATH]; b[0] = 0; add(b, logRoot); add(b, "LOG.TXT"); hLog = CreateFileA(b, GENERIC_WRITE, FILE_SHARE_READ, NULL, CREATE_ALWAYS, 0, NULL); }
        if (!readJob(a[3])) ExitProcess(3);
        eachLine(0); say("RESULT", failed ? "FAILED" : "OK"); ExitProcess(failed);
    }
    t[0].lpServiceName = SVC; t[0].lpServiceProc = serviceMain; t[1].lpServiceName = NULL; t[1].lpServiceProc = NULL;
    ExitProcess(StartServiceCtrlDispatcherA(t) ? 0 : 2);
}
