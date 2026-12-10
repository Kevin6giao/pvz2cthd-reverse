// libpvzfast.so —— native side-car for PvZ2 CN 1.7.5.
// Built -nostdlib: no libc, no libdl. Everything goes through raw syscalls, so
// there is no "cannot locate symbol dlsym" failure at dlopen time.
//
//   1. fast-forward long sleeps (original behaviour)
//   2. find libSrc.so via /proc/self/maps, inline-hook HttpRequest::StartRequest
//
// Build: zig cc -target arm-linux-androideabi -shared -nostdlib -O2 -fPIC
#define O_RDONLY 0
#define PROT_READ 1
#define PROT_WRITE 2
#define PROT_EXEC 4
#define MAP_PRIVATE 2
#define MAP_ANONYMOUS 0x20

#define NR_write 4
#define NR_open 5
#define NR_close 6
#define NR_read 3
#define NR_mprotect 125
#define NR_mmap2 192
#define NR_nanosleep 162
#define NR_openat 322
#define AT_FDCWD (-100)

static long sys6(long n, long a, long b, long c, long d, long e, long f) {
    register long r7 __asm__("r7") = n;
    register long r0 __asm__("r0") = a;
    register long r1 __asm__("r1") = b;
    register long r2 __asm__("r2") = c;
    register long r3 __asm__("r3") = d;
    register long r4 __asm__("r4") = e;
    register long r5 __asm__("r5") = f;
    __asm__ volatile("svc #0"
                     : "+r"(r0)
                     : "r"(r7), "r"(r1), "r"(r2), "r"(r3), "r"(r4), "r"(r5)
                     : "memory");
    return r0;
}
#define SYSCALL(n, a, b, c, d, e, f) sys6((n), (long)(a), (long)(b), (long)(c), (long)(d), (long)(e), (long)(f))

/* ARM cacheflush lives in libc; provide our own so the so has zero undefined symbols */
void __clear_cache(void *begin, void *end) {
    sys6(0x0f0002L, 0, (long)begin, (long)end, 0, 0, 0);
}
#define SYS_write(fd, buf, n) SYSCALL(NR_write, fd, buf, n, 0, 0, 0)
#define SYS_open(p, fl) SYSCALL(NR_open, p, fl, 0, 0, 0, 0)
#define SYS_openat(p, fl) SYSCALL(NR_openat, AT_FDCWD, p, fl, 0, 0, 0)
#define SYS_close(fd) SYSCALL(NR_close, fd, 0, 0, 0, 0, 0)
#define SYS_read(fd, buf, n) SYSCALL(NR_read, fd, buf, n, 0, 0, 0)
#define SYS_mprotect(a, l, p) SYSCALL(NR_mprotect, a, l, p, 0, 0, 0)
#define SYS_mmap2(a, l, p, fl) SYSCALL(NR_mmap2, a, l, p, fl, -1, 0)

static unsigned long slen(const char *s) { unsigned long n = 0; while (s && s[n]) n++; return n; }

#define O_WRONLY 1
#define O_CREAT 0x40
#define O_APPEND 0x400
static const char LOGPATH[] = "/sdcard/Android/data/com.popcap.pvz2cthd/files/hook.log";

static void log2(const char *a, const char *b) {
    long fd = SYS_open(LOGPATH, O_WRONLY | O_CREAT | O_APPEND);
    if (fd < 0) return;
    SYS_write(fd, "[pvzhook] ", 10);
    SYS_write(fd, a, slen(a));
    if (b) { SYS_write(fd, " ", 1); SYS_write(fd, b, slen(b)); }
    SYS_write(fd, "\n", 1);
    SYS_close(fd);
}

/* ---- sleep fast-forward: override the libc symbols ---- */

struct timespec { long tv_sec; long tv_nsec; };
static int g_budget = 600;

int usleep(unsigned int us) {
    if (g_budget > 0 && us >= 100000u) { g_budget--; return 0; }
    struct timespec ts;
    ts.tv_sec = us / 1000000u;
    ts.tv_nsec = (long)(us % 1000000u) * 1000L;
    return (int)SYSCALL(NR_nanosleep, &ts, 0, 0, 0, 0, 0);
}

unsigned int sleep(unsigned int s) {
    if (g_budget > 0 && s >= 1u) { g_budget--; return 0; }
    struct timespec ts;
    ts.tv_sec = (long)s;
    ts.tv_nsec = 0;
    SYSCALL(NR_nanosleep, &ts, 0, 0, 0, 0, 0);
    return 0;
}

int nanosleep(const struct timespec *req, struct timespec *rem) {
    if (g_budget > 0 && req && (req->tv_sec > 0 || req->tv_nsec >= 100000000L)) {
        g_budget--;
        return 0;
    }
    return (int)SYSCALL(NR_nanosleep, req, rem, 0, 0, 0, 0);
}

/* ---- find libSrc.so base by parsing /proc/self/maps ---- */

__attribute__((visibility("default"))) int g_dbg_open = -999;
__attribute__((visibility("default"))) int g_dbg_read = -999;
__attribute__((visibility("default"))) int g_dbg_found = -999;
__attribute__((visibility("default"))) int g_dbg_c0 = -999;
__attribute__((visibility("default"))) unsigned char g_dbg_snip[64];
__attribute__((visibility("default"))) int g_dbg_contains = -999;
static char g_maps[262144];

static int hexv(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return 0;
}

static unsigned long parse_hex(const char **pp) {
    const char *p = *pp;
    unsigned long v = 0;
    while (*p) {
        int d = hexv(*p);
        if (!((*p >= '0' && *p <= '9') || (*p >= 'a' && *p <= 'f') || (*p >= 'A' && *p <= 'F'))) break;
        v = (v << 4) | (unsigned long)d;
        p++;
    }
    *pp = p;
    return v;
}

/* volatile + unrolled: the plain loop got optimised away at -O2 */
static int has_libsrc(volatile const char *p) {
    for (; *p; p++) {
        if (p[0] == 'l' && p[1] == 'i' && p[2] == 'b' && p[3] == 'S' && p[4] == 'r' &&
            p[5] == 'c' && p[6] == '.' && p[7] == 's' && p[8] == 'o') return 1;
    }
    return 0;
}

static unsigned char *find_libsrc(void) {
    long fd = SYS_openat("/proc/self/maps", O_RDONLY);
    if (fd < 0) fd = SYS_open("/proc/self/maps", O_RDONLY);
    g_dbg_open = (int)fd;
    if (fd < 0) return 0;
    long total = 0;
    while (total < (long)sizeof(g_maps) - 1) {
        long n = SYS_read(fd, g_maps + total, (long)sizeof(g_maps) - 1 - total);
        if (n <= 0) break;
        total += n;
    }
    g_dbg_read = (int)total;
    SYS_close(fd);
    if (total <= 0) return 0;
    g_maps[total] = 0;
    g_dbg_c0 = (unsigned char)g_maps[0];
    for (int i = 0; i < 64; i++) g_dbg_snip[i] = (unsigned char)g_maps[i];
    g_dbg_contains = has_libsrc((volatile const char *)g_maps) ? 1 : 0;

    char *line = g_maps;
    while (*line) {
        char *eol = line;
        while (*eol && *eol != '\n') eol++;
        char saved = *eol;
        *eol = 0;
        if (has_libsrc((volatile const char *)line)) {
            const char *p = line;
            unsigned long start = parse_hex(&p);
            if (start) {
                g_dbg_found = 1;
                *eol = saved;
                return (unsigned char *)start;
            }
        }
        *eol = saved;
        if (!*eol) break;
        line = eol + 1;
    }
    return 0;
}

/* ---- inline hook ---- */

#define OFF_START_REQUEST 0xF798ECu

static unsigned char *g_base = 0;
static void *g_tramp = 0;
static int g_seen = 0;
__attribute__((visibility("default"))) int g_hook_rc = -1;
__attribute__((visibility("default"))) int g_base_rc = -1;
__attribute__((visibility("default"))) int g_seen_pub = 0;

void on_start_request(void *self, void *req, void *content, void *url);

static void *make_trampoline(unsigned long resume) {
    unsigned char *t = (unsigned char *)SYS_mmap2(0, 4096, PROT_READ | PROT_WRITE,
                                                  MAP_PRIVATE | MAP_ANONYMOUS);
    if ((long)t < 0) return 0;
    unsigned int *p = (unsigned int *)t;
    p[0] = 0xE92D4FF0u;                 /* push {r4,r5,r6,r7,r8,sb,sl,fp,lr} */
    p[1] = 0xE28DB020u;                 /* add fp, sp, #0x20 */
    p[2] = 0xE51FF004u;                 /* ldr pc, [pc, #-4] */
    p[3] = (unsigned int)resume;
    SYS_mprotect(t, 4096, PROT_READ | PROT_EXEC);
    __builtin___clear_cache((char *)t, (char *)t + 16);
    return t;
}

static int install_hook(void) {
    unsigned char *target = g_base + OFF_START_REQUEST;
    g_tramp = make_trampoline((unsigned long)(target + 8));
    if (!g_tramp) { g_hook_rc = -3; return 0; }

    unsigned char *page = (unsigned char *)((unsigned long)target & ~0xFFFu);
    /* SEAndroid often refuses RW on an RX page; try RWX first, then RW */
    long rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE | PROT_EXEC);
    if (rc != 0) rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE);
    if (rc != 0) {
        log2("mprotect-failed", 0);
        g_hook_rc = -2;
        return 0;
    }
    volatile unsigned int *p = (volatile unsigned int *)target;
    p[0] = 0xE51FF004u;
    p[1] = (unsigned int)(unsigned long)&on_start_request;
    SYS_mprotect(page, 0x1000, PROT_READ | PROT_EXEC);
    __builtin___clear_cache((char *)target, (char *)target + 8);
    log2("hooked StartRequest", 0);
    g_hook_rc = 1;
    return 1;
}

void on_start_request(void *self, void *req, void *content, void *url) {
    const char *name = req ? *(const char **)req : 0;
    if (name && name[0] && g_seen < 24) {
        g_seen++; g_seen_pub = g_seen;
        log2("req", name);
    }
    ((void (*)(void *, void *, void *, void *))g_tramp)(self, req, content, url);
}

/* ---- bootstrap ---- */

__attribute__((constructor)) static void pvzfast_init(void) {
    log2("ctor-enter", 0);
    unsigned char *b = find_libsrc();
    log2(b ? "libSrc-ok" : "libSrc-missing", 0);
    if (b) { g_base = b; g_base_rc = 1; install_hook(); } else { g_base_rc = 0; }
    log2("ctor-exit", 0);
}
