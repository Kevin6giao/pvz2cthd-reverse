/* libpvzfast.so — syscall-only native side-car for PvZ2 CN 1.7.5 (com.popcap.pvz2cthd).
 *
 * Problem: the side-car is loaded from TwApplication.onCreate, i.e. *before* the
 * game dlopen()s libSrc.so from SexyAppFrameworkActivity. A constructor that
 * blocks is not allowed (stalls onCreate) and pthread_create() kills the process
 * (EXIT_SELF). So we need a synchronous callback on the thread that loads libSrc.so.
 *
 * Mechanism (PLT / GOT rewrite, xhook-ElfHook style):
 *   1. at load time walk /proc/self/maps and, for every loaded ELF32 module, find the
 *      R_ARM_JUMP_SLOT / R_ARM_GLOB_DAT relocations whose symbol name is
 *      "android_dlopen_ext". The slots are BIND_NOW-resolved, so the value we
 *      overwrite *is* the real function pointer -> no dlsym, no libdl, no undefined
 *      symbols. Verified on this ROM (Android 16, PLJ110):
 *        libnativeloader.so -> .got.plt+0x196f0  (the System.load path)
 *        libart.so          -> .got.plt+0x80c598
 *        libc.so            -> .got.plt+0xbed50
 *      all of them hold libdl.so+0x1927, and mprotect(r-- -> rw-) on the RELRO page
 *      is permitted for the app domain.
 *   2. when the game loads libSrc.so the handler fires inline on that thread,
 *      forwards to the saved real pointer, then resolves libSrc.so's load bias from
 *      the (now populated) maps and inline-hooks HttpRequest::StartRequest
 *      (VA 0xF798EC; prologue push {r4-r8,sb,sl,fp,lr} / add fp,sp,#0x20).
 *   3. every StartRequest hit logs the request name.
 *
 * Every address taken from an ELF header/relocation is validated against the maps
 * range table before it is read: several vendor modules in this ROM have a mapping
 * whose "ELF header" is garbage, and an unchecked e_phoff walks straight into
 * SEGV_MAPERR.
 *
 * The whole side-car is built -marm (build_pvzdl.ps1). Instruction-set mixing is
 * safe in both directions: libSrc.so is ARM and its `ldr pc, [pc, #-4]` patch stays
 * in ARM state, while the Thumb bionic callers reach this ARM handler through
 * LoadWritePC/BLX interworking (the address carries the state bit).
 *
 * Build: tools/hook/build_pvzdl.ps1 (zig cc, -nostdlib, UND symbols must stay zero
 * or bionic refuses the dlopen with "cannot locate symbol").
 */

#define O_RDONLY 0
#define O_WRONLY 1
#define O_CREAT 0x40
#define O_APPEND 0x400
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
#define NR_openat 322
#define AT_FDCWD (-100)

#define LOGPATH "/data/data/com.popcap.pvz2cthd/files/pvzhook.log"

#define OFF_START_REQUEST 0xF798ECu

#define MAXCAND 24
#define MAXRNG  4096

typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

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

/* bionic resolves this from libgcc-compat paths; defining it keeps the .so at
 * zero undefined symbols (the ROM kills the process on "cannot locate symbol") */
void __clear_cache(void *begin, void *end) {
    sys6(0x0f0002L, 0, (long)begin, (long)end, 0, 0, 0);
}

#define SYS_write(fd, buf, n) SYSCALL(NR_write, fd, buf, n, 0, 0, 0)
#define SYS_open(p, fl, mode) SYSCALL(NR_open, p, fl, mode, 0, 0, 0)
#define SYS_openat(p, fl) SYSCALL(NR_openat, AT_FDCWD, p, fl, 0, 0, 0)
#define SYS_close(fd) SYSCALL(NR_close, fd, 0, 0, 0, 0, 0)
#define SYS_read(fd, buf, n) SYSCALL(NR_read, fd, buf, n, 0, 0, 0)
#define SYS_mprotect(a, l, p) SYSCALL(NR_mprotect, a, l, p, 0, 0, 0)
#define SYS_mmap2(a, l, p, fl) SYSCALL(NR_mmap2, a, l, p, fl, -1, 0)

static int ceq(const char *a, const char *b) {
    while (*a && *b) { if (*a != *b) return 0; a++; b++; }
    return *a == *b;
}

/* substring test */
static int has(const char *h, const char *n) {
    for (; *h; h++) {
        const char *p = h, *q = n;
        while (*q && *p == *q) { p++; q++; }
        if (!*q) return 1;
    }
    return 0;
}

static const char *base_name(const char *p) {
    const char *b = p;
    for (const char *s = p; *s; s++) if (*s == '/') b = s + 1;
    return b;
}

/* ---- logging: one write per line, no libc ---- */

static char g_line[256];
static u32 g_ln;

static void lreset(const char *tag) {
    g_ln = 0;
    while (*tag && g_ln < 120) g_line[g_ln++] = *tag++;
}
static void lstr(const char *s) { while (s && *s && g_ln < 200) g_line[g_ln++] = *s++; }
static void lhex(u32 v) {
    static const char d[] = "0123456789abcdef";
    if (g_ln > 188) return;
    g_line[g_ln++] = '0'; g_line[g_ln++] = 'x';
    for (int i = 28; i >= 0; i -= 4) g_line[g_ln++] = d[(v >> i) & 15];
}
static void ldec(int v) {
    char t[12]; int n = 0, neg = v < 0;
    u32 u = neg ? (u32)(-v) : (u32)v;
    if (!u) t[n++] = '0';
    while (u) { t[n++] = '0' + (u % 10); u /= 10; }
    if (neg && g_ln < 200) g_line[g_ln++] = '-';
    while (n > 0 && g_ln < 200) g_line[g_ln++] = t[--n];
}
static void lflush(void) {
    long fd = SYS_open(LOGPATH, O_WRONLY | O_CREAT | O_APPEND, 0660);
    if (fd < 0) return;
    if (g_ln < 250) g_line[g_ln++] = '\n';
    SYS_write(fd, g_line, g_ln);
    SYS_close(fd);
    g_ln = 0;
}

/* ---- maps: raw text + parsed range table ---- */

static char g_maps[524288];
static u32  g_mapstotal;

static int maps_load(void) {
    long fd = SYS_openat("/proc/self/maps", O_RDONLY);
    if (fd < 0) fd = SYS_open("/proc/self/maps", O_RDONLY, 0);
    if (fd < 0) return 0;
    long total = 0;
    while (total < (long)sizeof(g_maps) - 1) {
        long n = SYS_read(fd, g_maps + total, (long)sizeof(g_maps) - 1 - total);
        if (n <= 0) break;
        total += n;
    }
    SYS_close(fd);
    if (total <= 0) return 0;
    g_maps[total] = 0;
    g_mapstotal = (u32)total;
    return 1;
}

static u32 hexv(char c) {
    if (c >= '0' && c <= '9') return (u32)(c - '0');
    if (c >= 'a' && c <= 'f') return (u32)(c - 'a' + 10);
    if (c >= 'A' && c <= 'F') return (u32)(c - 'A' + 10);
    return 0xffffffffu;
}

/* parse "start-end" at the start of a line */
static int row_range(const char *line, u32 *start, u32 *end) {
    unsigned long v = 0;
    const char *p = line;
    u32 d = hexv(*p);
    if (d == 0xffffffffu) return 0;
    while (d != 0xffffffffu) { v = (v << 4) | d; p++; d = hexv(*p); }
    if (*p != '-') return 0;
    *start = (u32)v;
    p++;
    v = 0;
    d = hexv(*p);
    if (d == 0xffffffffu) return 0;
    while (d != 0xffffffffu) { v = (v << 4) | d; p++; d = hexv(*p); }
    *end = (u32)v;
    return 1;
}

typedef struct { u32 start, end; u8 r, w, x; } rng_t;

static rng_t g_rng[MAXRNG];
static int   g_nrng;

static void ranges_build(void) {
    g_nrng = 0;
    char *line = g_maps;
    while (line && *line && g_nrng < MAXRNG) {
        char *nl = line;
        while (*nl && *nl != '\n') nl++;
        char saved = *nl;
        *nl = 0;
        u32 s, e;
        if (row_range(line, &s, &e)) {
            const char *sp = line;
            while (*sp && *sp != ' ') sp++;
            if (*sp == ' ') {
                const char *p = sp + 1;
                if (p[0] && p[1] && p[2]) {
                    g_rng[g_nrng].start = s;
                    g_rng[g_nrng].end   = e;
                    g_rng[g_nrng].r = (p[0] == 'r');
                    g_rng[g_nrng].w = (p[1] == 'w');
                    g_rng[g_nrng].x = (p[2] == 'x');
                    g_nrng++;
                }
            }
        }
        *nl = saved;
        line = *nl ? nl + 1 : 0;
    }
}

/* is [p, p+len) inside one mapping? use EXEC / READ masks */
#define M_READ 1
#define M_EXEC 2
static int  range_of(u32 p);
static void ranges_refresh_lazy(void);
static int rng_ok(u32 p, u32 len, int mask) {
    u32 end = p + len;
    if (end < p) return 0;
    for (int i = 0; i < g_nrng; i++) {
        if (p >= g_rng[i].start && end <= g_rng[i].end) {
            if ((mask & M_READ) && !g_rng[i].r) return 0;
            if ((mask & M_EXEC) && !g_rng[i].x) return 0;
            return 1;
        }
    }
    return 0;
}

/* load bias of libSrc.so: the offset-0 mapping row */
static u32 find_libsrc(void) {
    if (!maps_load()) return 0;
    char *line = g_maps;
    while (line && *line) {
        char *nl = line;
        while (*nl && *nl != '\n') nl++;
        char saved = *nl;
        *nl = 0;
        u32 r = 0;
        if (has(line, "libSrc.so") && has(line, " 00000000 ")) {
            u32 s, e;
            if (row_range(line, &s, &e)) r = s;
        }
        *nl = saved;
        if (r) return r;
        line = *nl ? nl + 1 : 0;
    }
    return 0;
}

/* ---- ELF32 parsing from memory (range-checked) ---- */

typedef struct { u8 e_ident[16]; u16 e_type, e_machine; u32 e_version, e_entry, e_phoff, e_shoff, e_flags;
                 u16 e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum, e_shstrndx; } ehdr_t;
typedef struct { u32 p_type, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_flags, p_align; } phdr_t;
typedef struct { u32 d_tag; u32 d_val; } dyn_t;
typedef struct { u32 st_name, st_value, st_size; u8 st_info, st_other; u16 st_shndx; } sym_t;
typedef struct { u32 r_offset, r_info; } rel_t;

#define PT_DYNAMIC 2
#define DT_NULL 0
#define DT_STRTAB 5
#define DT_SYMTAB 6
#define DT_HASH 4
#define DT_STRSZ 10
#define DT_REL 17
#define DT_RELSZ 18
#define DT_JMPREL 23
#define DT_PLTRELSZ 2
#define R_ARM_GLOB_DAT 21
#define R_ARM_JUMP_SLOT 22

/* bionic relocates d_ptr in the in-memory .dynamic by the load bias; a raw
 * (unrelocated) value is always far below the bias, so tolerate both */
static u32 fixp(u32 v, u32 bias) { return (v >= bias) ? v : (v + bias); }

typedef struct {
    u32 bias, strtab, symtab, strsz, hash;
    const rel_t *jmprel; u32 jmprelsz;
    const rel_t *rel; u32 relsz;
} elf_t;

static int elf_open(u32 bias, elf_t *e) {
    e->bias = bias; e->strtab = 0; e->symtab = 0; e->strsz = 0; e->hash = 0;
    e->jmprel = 0; e->jmprelsz = 0; e->rel = 0; e->relsz = 0;
    if (!rng_ok(bias, 4, M_READ)) return 0;
    if (*(const volatile u32 *)bias != 0x464c457Fu) return 0;          /* \x7fELF */
    const ehdr_t *eh = (const ehdr_t *)bias;
    if (eh->e_machine != 40) return 0;                                 /* EM_ARM */
    if (!eh->e_phnum || eh->e_phentsize != sizeof(phdr_t)) return 0;
    if (eh->e_phnum > 32 || !rng_ok(bias, sizeof(ehdr_t), M_READ)) return 0;
    if (!rng_ok(bias + eh->e_phoff, (u32)eh->e_phnum * sizeof(phdr_t), M_READ)) return 0;
    const phdr_t *ph = (const phdr_t *)(bias + eh->e_phoff);
    u32 dyn = 0;
    for (int i = 0; i < eh->e_phnum; i++)
        if (ph[i].p_type == PT_DYNAMIC && ph[i].p_vaddr < 0x40000000u)
            dyn = bias + ph[i].p_vaddr;
    if (!dyn || !rng_ok(dyn, 32 * sizeof(dyn_t), M_READ)) return 0;
    const dyn_t *d = (const dyn_t *)dyn;
    for (int i = 0; i < 32 && d[i].d_tag != DT_NULL; i++) {
        switch (d[i].d_tag) {
        case DT_STRTAB:   e->strtab   = fixp(d[i].d_val, bias); break;
        case DT_SYMTAB:   e->symtab   = fixp(d[i].d_val, bias); break;
        case DT_STRSZ:    e->strsz    = d[i].d_val; break;
        case DT_HASH:     e->hash     = fixp(d[i].d_val, bias); break;
        case DT_JMPREL:   e->jmprel   = (const rel_t *)fixp(d[i].d_val, bias); break;
        case DT_PLTRELSZ: e->jmprelsz = d[i].d_val; break;
        case DT_REL:      e->rel      = (const rel_t *)fixp(d[i].d_val, bias); break;
        case DT_RELSZ:    e->relsz    = d[i].d_val; break;
        }
    }
    if (!e->strtab || !e->symtab || !e->strsz) return 0;
    return 1;
}

/* address of the GOT slot for @name, 0 when the module does not import it */
static u32 elf_find_slot(const elf_t *e, const char *name) {
    u32 symcount = 0;
    if (e->hash && rng_ok(e->hash, 8, M_READ))
        symcount = *(const volatile u32 *)(e->hash + 4);               /* nchain */
    for (int pass = 0; pass < 2; pass++) {
        const rel_t *r = pass ? e->rel : e->jmprel;
        u32 sz = pass ? e->relsz : e->jmprelsz;
        if (!r || !sz) continue;
        u32 n = sz / sizeof(rel_t);
        if (n > 0x10000u) n = 0x10000u;
        if (!rng_ok((u32)(unsigned long)r, n * sizeof(rel_t), M_READ)) continue;
        for (u32 i = 0; i < n; i++) {
            u32 t = r[i].r_info & 0xff;
            if (t != R_ARM_JUMP_SLOT && t != R_ARM_GLOB_DAT) continue;
            u32 idx = r[i].r_info >> 8;
            if (symcount && idx >= symcount) continue;
            if (!symcount && idx > 0x8000u) continue;
            u32 sya = e->symtab + idx * sizeof(sym_t);
            if (!rng_ok(sya, sizeof(sym_t), M_READ)) continue;
            const sym_t *s = (const sym_t *)sya;
            if (s->st_name >= e->strsz) continue;
            u32 nma = e->strtab + s->st_name;
            if (!rng_ok(nma, 24, M_READ)) continue;
            if (ceq((const char *)nma, name)) {
                u32 slot = fixp(r[i].r_offset, e->bias);
                if (!rng_ok(slot, 4, M_READ)) return 0;
                return slot;
            }
        }
    }
    return 0;
}

/* ---- candidate collection / patching ---- */

typedef struct { u32 slot; u32 val; u32 bias; } cand_t;

static cand_t g_cand[MAXCAND];
static int    g_ncand;

typedef void *(*dlopen_ext_t)(const char *, int, const void *);

static dlopen_ext_t g_real;

static u32 hook_dlopen_ext(const char *name, int flag, const void *info);
static void on_start_request(void *a0, void *a1, void *a2, void *a3);

static void collect_modules(void) {
    if (!maps_load()) { lreset("[pvz] maps-fail"); lflush(); return; }
    ranges_build();
    lreset("[pvz] maps=");
    ldec((int)g_mapstotal);
    lstr(" rng=");
    ldec(g_nrng);
    lflush();
    char *line = g_maps;
    while (line && *line) {
        char *nl = line;
        while (*nl && *nl != '\n') nl++;
        char saved = *nl;
        *nl = 0;
        if (has(line, ".so") && has(line, " 00000000 ")) {
            const char *path = base_name(line);
            if (path[0] && !ceq(path, "libpvzfast.so")) {
                u32 s, e;
                if (row_range(line, &s, &e) && s) {
                    elf_t el;
                    if (elf_open(s, &el)) {
                        u32 slot = elf_find_slot(&el, "android_dlopen_ext");
                        if (slot && g_ncand < MAXCAND) {
                            g_cand[g_ncand].slot = slot;
                            g_cand[g_ncand].val  = *(volatile u32 *)slot;
                            g_cand[g_ncand].bias = s;
                            g_ncand++;
                            lreset("[pvz] cand ");
                            lhex(s);
                            lstr("+");
                            lhex(slot - s);
                            lstr(" val=");
                            lhex(*(volatile u32 *)slot);
                            lflush();
                        }
                    }
                }
            }
        }
        *nl = saved;
        line = *nl ? nl + 1 : 0;
    }
}

/* the real pointer: the candidate value that is executable and shared by the most
 * modules (lazy/odd slots hold junk such as 0x2060 and must not win) */
static u32 pick_real(void) {
    u32 best = 0;
    int bestn = 0;
    for (int i = 0; i < g_ncand; i++) {
        int n = 0;
        for (int j = 0; j < g_ncand; j++)
            if (g_cand[j].val == g_cand[i].val) n++;
        if (n > bestn && rng_ok(g_cand[i].val & ~1u, 4, M_READ | M_EXEC)) {
            best = g_cand[i].val;
            bestn = n;
        }
    }
    return best;
}

/* RELRO GOT page: mprotect(r--) -> rw is allowed for the app domain; the page is
 * left writable, which is functionally harmless and avoids a fault window */
static int got_write(u32 slot, u32 val) {
    u32 page = slot & ~0xFFFu;
    if (SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE) != 0) return -1;
    *(volatile u32 *)slot = val;
    return 0;
}

/* ---- StartRequest inline hook ---- */

static void install_tick_hook(void);      /* defined after raw_feed() */
static void install_login_observer(void); /* same */
static void install_svc_hook(void);       /* same */
static void install_done_hook(void);      /* same */
static void install_recv_observer(void);  /* same */
static void install_recvdata_hook(void);  /* same */
static void patch_http_received_data(void); /* same */
static void patch_processmsg_vtable(void); /* same */
static void install_e_queue_hook(void);    /* same */
static void dump_queue(const char *tag);    /* same */
static int  feed_processmsg(u8 *buf, int n);  /* same */

static u32 g_tramp;
static int g_hook_rc = -1;
static int g_libsrc_done;
static u32 g_libsrc_base;
static int g_probe = 1;          /* dump the 4 hook arguments for the first calls */
static int g_probe_calls;
static int g_boot_fed;   /* one-shot V202 injection done */
static int g_boot_tries;

/* generic 2-word ARM hook: `ldr pc,[pc,#-4]` + handler, prologue copied to a trampoline */
static u32 g_tick_tramp;
static u32 g_tick_w0, g_tick_w1;
static int g_tick_hooked;
static int g_tick_count;

/* deferred reply buffer (declared early: the dlopen hook below is also a tick) */
static u8   g_pend[2048];
static int  g_pend_len;
static char g_pend_name[48];
static void raw_feed(u8 *buf, int n, const char *tag);
static void drop_for_java(const u8 *buf, int n);

static int is_pcrel(u32 w) {    if ((w & 0x0E000000u) == 0x0A000000u) return 1;      /* B / BL       */
    if ((w & 0x0FFFFFF0u) == 0x012FFF10u) return 1;      /* BX rX        */
    if ((w & 0x0FFFFFF0u) == 0x012FFF30u) return 1;      /* BLX rX       */
    if ((w & 0x0F7F0000u) == 0x051F0000u) return 1;      /* LDR rX,[pc]  */
    if ((w & 0x0F7F0000u) == 0x031F0000u) return 1;      /* LDRB/H,[pc]  */
    if ((w & 0x0FEF0000u) == 0x028F0000u) return 1;      /* ADD rX,pc    */
    if ((w & 0x0FEF0000u) == 0x024F0000u) return 1;      /* SUB rX,pc    */
    return 0;
}

static int hook_start_request(u32 base) {
    u32 target = base + OFF_START_REQUEST;
    if (!rng_ok(target, 8, M_READ | M_EXEC)) { g_hook_rc = -6; return 0; }
    u32 w0 = *(volatile u32 *)target;
    u32 w1 = *(volatile u32 *)(target + 4);

    lreset("[pvz] startreq ");
    lhex(target);
    lstr(" w0=");
    lhex(w0);
    lstr(" w1=");
    lhex(w1);
    lflush();

    if (is_pcrel(w0) || is_pcrel(w1)) { g_hook_rc = -2; return 0; }

    /* mmap2 addresses here live above 0x80000000, so "negative" is not an error:
     * the kernel only hands back 0xffffe000..0xffffffff for -errno */
    u32 t = (u32)SYS_mmap2(0, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS);
    if (!t || t >= 0xFFFFE000u) { g_hook_rc = -3; return 0; }
    volatile u32 *tp = (volatile u32 *)t;
    tp[0] = w0;
    tp[1] = w1;
    tp[2] = 0xE51FF004u;                 /* ldr pc, [pc, #-4] */
    tp[3] = target + 8;
    SYS_mprotect(t, 4096, PROT_READ | PROT_EXEC);
    __clear_cache((void *)t, (void *)(t + 16));
    g_tramp = t;

    u32 page = target & ~0xFFFu;
    long rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE | PROT_EXEC);
    if (rc != 0) rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE);
    if (rc != 0) { g_hook_rc = -4; return 0; }

    volatile u32 *p = (volatile u32 *)target;
    p[0] = 0xE51FF004u;
    p[1] = (u32)(unsigned long)&on_start_request;
    SYS_mprotect(page, 0x1000, PROT_READ | PROT_EXEC);
    __clear_cache((void *)target, (void *)(target + 8));
    g_hook_rc = 1;
    return 1;
}

static void post_load(u32 base) {
    g_libsrc_done = 1;
    g_libsrc_base = base;
    lreset("[pvz] libSrc base ");
    lhex(base);
    lflush();
    /* the range table was built while libSrc.so was not mapped yet */
    if (maps_load()) ranges_build();
    if (0) {   /* StartRequest inline hook disabled: frida owns 0xF798EC now */
        lreset("[pvz] StartRequest hooked");
        lflush();
    } else {
        lreset("[pvz] StartRequest hook FAIL rc=");
        ldec(g_hook_rc);
        lflush();
    }
    install_tick_hook();
    install_login_observer();
    install_svc_hook();
    install_done_hook();
    install_recv_observer();
    install_recvdata_hook();
    patch_http_received_data();
    patch_processmsg_vtable();
    install_e_queue_hook();
}

/* ---- the hook handler ---- */

static int g_dlopen_logged;

static u32 hook_dlopen_ext(const char *name, int flag, const void *info) {
    dlopen_ext_t real = g_real;
    if (!real) return 0;
    u32 h = (u32)(unsigned long)real(name, flag, info);
    if (g_dlopen_logged < 40) {
        g_dlopen_logged++;
        lreset("[pvz] dlopen ");
        lstr(name ? base_name(name) : "(null)");
        lstr(h ? " ok" : " null");
        lflush();
    }
    if (h && !g_libsrc_done) {
        u32 base = find_libsrc();
        if (base) post_load(base);
    }
    /* dlopen also happens during boot after the request was issued, so it doubles
     * as a tick for the held reply */
    /* no reply injection here: android_dlopen_ext runs under the linker lock */
    return h;
}

/* ---- offline responder (data driven, no rebuild per experiment) ---- */
/*
 * `NetworkMgr::ReceivedMsgCallback(unsigned char *buf, int len)` = libSrc+0xF79EE0 takes the
 * game's own serialized StructuredData buffer ("DSCP" format, see tools/sd_build.py and
 * fact/v-pvz2-structdata-sample.md), exactly what ServiceRequestFailed(0xF79714) hands it:
 *   magic 0x50435344 | version 3 | i32 stringsLen + pool | i32 count | count x value
 *   value = i32 nameOffset, u8 type (1=string: i32 poolOffset, 3=int64: 8B, 5=container: 2x i32)
 * A reply is {i: <request name>, r: 0} plus an optional "e" payload string; for a container of
 * N members the pair is (N, N+1) — the shape of the captured {i:"V202",r:-1} sample.
 *
 * Gates are files in the app's private dir so a run needs no reinstall:
 *   files/pvz_ok_<req>   present  -> answer that request with r=0
 *   files/pvz_pay_<req>  contents -> the "e" payload (JSON text) for that request
 */

#define OFF_RECV_MSG 0xF79EE0u
/* the send loop of libSrc's network thread: `mov r0,r4 / bl 0xF6ED74 / b 0xF6EE24`.
 * Hooking 0xF6ED74 gives a real native tick, which is what a deferred reply needs:
 * V202 is the only request during boot, so there is no "next StartRequest" to wait for. */
#define OFF_SEND_TICK 0xF6ED74u
/* observation point for the V202 answer: OnICloudRequstLogin(0xF93448) only runs when the
 * reply "e" JSON parsed, so its log line separates "frame ignored" from "login ran". */
#define OFF_LOGIN_HANDLER 0xF93448u
/* ServiceRequestFailed: the game's own "request failed -> build reply frame" path. Posting
 * our success frame right after it gives the reply the same thread and the same request
 * state native uses for its own {i,req,r:-1} frame. */
#define OFF_SVC_FAILED 0xF79714u
/* ServiceRequestCompleted: `WriteToBuffer(this+4, response)` -> `ReceivedMsgCallback`.
 * Hooked here the reply frame gets the same thread, request and moment as native's own
 * frame, which is what a StartRequest-time post could never get. */
#define OFF_SVC_DONE 0xF77CB0u
/* HttpReceivedData(J[BI)V: the JNI byte-array copy. Three instructions make it drop the
 * data; patched below so the copy always runs and the success path is always taken. */
#define OFF_RECV_DATA 0x136B1E8u
/* androidNetworkMsgProcess vtable slot holding ProcessMsg(0xF97354): one word at file
 * offset 0x18029E4 (verified by scanning for the word 0xF97354 in the image). */
#define OFF_PMSG_VT 0x18029E4u
#define OFF_PMSG_FN 0xF97354u
/* QueueE: ProcessMsg's $.e enqueue helper (only caller 0xF97624 inside ProcessMsg). */
#define OFF_E_QUEUE 0xF91EB0u
/* StreamBuffer object used by PushAPacket(0x1328CB8): 0x1328CD4 + pool word 0x593E78. */
#define OFF_QUEUE_OBJ 0x18BCB4Cu
/* gNetworkMgr global (holds the NetworkMgr*). Its +0x8 is m_pNetWorkMsgProc, and
 * ProcessMsg = base+0xF97354. Calling it directly bypasses the dead queue consumer. */
#define OFF_GNM_GLOBAL 0x18A2174u
#define OFF_PROC_FIELD 0x8u
#define FILESDIR "/data/data/com.popcap.pvz2cthd/files/"

static u8 g_reply[2048];
static u32 g_answered;
static int g_feed_depth;

static u32 wr32(u8 *p, u32 v) { p[0] = (u8)v; p[1] = (u8)(v >> 8); p[2] = (u8)(v >> 16); p[3] = (u8)(v >> 24); return 4; }
static u32 wr64(u8 *p, long long v) { for (int i = 0; i < 8; i++) p[i] = (u8)((unsigned long long)v >> (8 * i)); return 8; }

/* serialize {i:<name>, r:<r>[, e:<payload>]} into out; returns total bytes or 0.
 * String-pool order follows the emit order of tools/sd_build.py: "" -> "i" -> name
 * -> "r" -> ["e" -> payload], so the bytes are identical to the reference builder. */
static int build_reply(u8 *out, const char *name, int r, const char *payload) {
    u32 nl = 0, pl = 0;
    while (name && name[nl] && nl < 40) nl++;
    if (payload) while (payload[pl] && pl < 906) pl++;

    u8 *pool = out + 12;
    u32 po = 0;
    pool[po++] = 0;                                        /* ""      @0 */
    u32 off_i = po; pool[po++] = 'i'; pool[po++] = 0;       /* "i"     @1 */
    u32 off_name = po;
    for (u32 i = 0; i < nl; i++) pool[po++] = (u8)name[i];
    pool[po++] = 0;
    u32 off_r = po; pool[po++] = 'r'; pool[po++] = 0;       /* "r"     @3/… */
    u32 off_e = 0, off_pl = 0;
    if (pl) {
        off_e = po; pool[po++] = 'e'; pool[po++] = 0;
        off_pl = po;
        for (u32 i = 0; i < pl; i++) pool[po++] = (u8)payload[i];
        pool[po++] = 0;
    }

    u8 *v = out + 12 + po;
    u32 vo = 0;
    int members = pl ? 3 : 2;
    u32 count = (u32)(1 + members);

    vo += wr32(v + vo, 0); v[vo++] = 5;                    /* root container, nameless */
    u32 ctr = vo;
    vo += wr32(v + vo, 0); vo += wr32(v + vo, 0);          /* (lo,hi) patched below */
    vo += wr32(v + vo, off_i); v[vo++] = 1; vo += wr32(v + vo, off_name);
    vo += wr32(v + vo, off_r); v[vo++] = 3; vo += wr64(v + vo, (long long)r);
    if (pl) { vo += wr32(v + vo, off_e); v[vo++] = 1; vo += wr32(v + vo, off_pl); }
    wr32(v + ctr, count - 1);
    wr32(v + ctr + 4, count);

    wr32(out + 0, 0x50435344u);                            /* "DSCP" magic */
    wr32(out + 4, 3);                                      /* version */
    wr32(out + 8, po);                                     /* stringsLen  */
    wr32(v, count);                                        /* count       */
    return (int)(12 + po + 4 + vo);
}

/* files/pvz_<prefix><req>; returns 1 when the file exists, reads up to cap bytes into dst */
static char g_gate_path[160];
static int gate_read(const char *prefix, const char *req, u8 *dst, u32 cap, u32 *got) {
    u32 o = 0;
    const char *s = FILESDIR;
    while (*s && o < 140) g_gate_path[o++] = *s++;
    while (*prefix && o < 150) g_gate_path[o++] = *prefix++;
    for (u32 i = 0; req[i] && o < 157; i++) g_gate_path[o++] = req[i];
    g_gate_path[o] = 0;

    long fd = SYS_open(g_gate_path, O_RDONLY, 0);
    if (fd < 0) return 0;
    u32 total = 0;
    if (dst && cap) {
        while (total < cap) {
            long n = SYS_read(fd, dst + total, cap - total);
            if (n <= 0) break;
            total += n;
        }
        if (got) *got = total;
    }
    SYS_close(fd);
    return 1;
}

/* hand the frame to the Java side: AndroidHttpTransaction.run() reads this file and
 * calls FireReceivedData(bytes,len), which is the path that actually reaches
 * ServiceRequestCompleted(0xF77CB0) with a non-zero mNativeTransaction. */
static void drop_for_java(const u8 *buf, int n) {
    if (!buf || n <= 0) return;
    long fd = SYS_open(FILESDIR "fake_resp_last.bin", O_WRONLY | O_CREAT | 0x200, 0660);
    if (fd < 0) return;
    SYS_write(fd, (void *)buf, n);
    SYS_close(fd);
}

static void feed_reply(const char *name, int r, const char *payload) {
    if (!g_tramp || !g_libsrc_done || g_feed_depth) return;
    if (range_of(g_libsrc_base + OFF_RECV_MSG) < 0) ranges_refresh_lazy();
    if (!rng_ok(g_libsrc_base + OFF_RECV_MSG, 4, M_READ | M_EXEC)) {
        lreset("[pvz] reply no-recv-fn");
        lflush();
        return;
    }
    int n = build_reply(g_reply, name, r, payload);
    if (n <= 0) return;
    g_feed_depth = 1;
    ((void (*)(u8 *, int))(unsigned long)(g_libsrc_base + OFF_RECV_MSG))(g_reply, n);
    g_feed_depth = 0;    if (g_answered < 60) {
        g_answered++;
        lreset("[pvz] reply ");
        lstr(name);
        lstr(" r=");
        ldec(r);
        lstr(payload ? " e=" : " e=none");
        if (payload) {
            int i = 0;
            while (payload[i] && i < 24) {
                char c = payload[i];
                g_line[g_ln++] = (c >= 32 && c < 127) ? c : '.';
                i++;
            }
        }
        lstr(" bytes=");
        ldec(n);
        lstr(" hdr=");
        for (int i = 0; i < 8 && i < n; i++) {
            static const char hx[] = "0123456789abcdef";
            g_line[g_ln++] = hx[(g_reply[i] >> 4) & 15];
            g_line[g_ln++] = hx[g_reply[i] & 15];
        }
        lflush();
    }
}

/* index of the mapping containing p, or -1 */
static int range_of(u32 p) {
    for (int i = 0; i < g_nrng; i++)
        if (p >= g_rng[i].start && p < g_rng[i].end) return i;
    return -1;
}

/* the table is built at load time; thread stacks and later heap regions appear
 * afterwards, so refresh on demand (bounded: this reads 340 KB of maps). */
static int g_refresh_count;
static void ranges_refresh_lazy(void) {
    if (g_refresh_count >= 8) return;
    g_refresh_count++;
    if (maps_load()) ranges_build();
}

/* copy a NUL-terminated string that lives at p, bounded by its own mapping */
static int read_cstr(u32 p, char *dst, u32 cap) {
    int i = range_of(p);
    if (i < 0 || !g_rng[i].r) return -1;
    u32 lim = g_rng[i].end;
    u32 n = 0;
    while (p + n < lim && n + 1 < cap) {
        char c = *(volatile char *)(long)(p + n);
        if (!c) break;
        dst[n] = c;
        n++;
    }
    dst[n] = 0;
    return (int)n;
}

/* read a libstdc++ COW std::string at (obj + off): first word is the data pointer */
static void peek_str(const char *tag, void *obj, u32 off) {
    if (!obj) return;
    u32 base = (u32)(unsigned long)obj + off;
    if (range_of(base) < 0) ranges_refresh_lazy();
    if (range_of(base) < 0) return;
    u32 data = *(volatile u32 *)(long)base;
    char s[48];
    int len = read_cstr(data, s, sizeof(s));
    lreset("[pvz] ");
    lstr(tag);
    lstr("+");
    lhex(off);
    lstr(" -> ");
    if (len > 0) {
        lstr("'");
        for (int i = 0; i < len && g_ln < 190; i++)
            g_line[g_ln++] = (s[i] >= 32 && s[i] < 127) ? s[i] : '.';
        lstr("'");
    } else {
        lstr("data=");
        lhex(data);
        lstr(" len=");
        ldec(len);
    }
    lflush();
}

/* log "<tag>=<ptr> *=<word> '<string>'" for one hook argument */
static void log_arg(const char *tag, void *p) {
    lreset("[pvz] ");
    lstr(tag);
    lstr("=");
    lhex((u32)(unsigned long)p);
    if (p) {
        int ri = range_of((u32)(unsigned long)p);
        if (ri >= 0 && g_rng[ri].r) {
            u32 v = *(volatile u32 *)(unsigned long)p;
            lstr(" *=");
            lhex(v);
            char s[44];
            int n = read_cstr(v, s, sizeof(s));
            if (n > 0) {
                lstr(" '");
                for (int i2 = 0; i2 < n && g_ln < 190; i2++)
                    g_line[g_ln++] = (s[i2] >= 32 && s[i2] < 127) ? s[i2] : '.';
                if (g_ln < 195) g_line[g_ln++] = '\'';
            } else if (n == 0) {
                lstr(" ''");
            } else {
                lstr(" (not-str)");
            }
        } else {
            lstr(" (not-mapped)");
        }
    }
    lflush();
}

/* ---- deferred delivery ----
 * A reply posted from inside StartRequest is discarded: the frame lands in the
 * inbound queue before native enters the wait state, and that path clears it
 * (fact x-pvz2-firendata-skipped-native-null / v-pvz2-fakehttp-delay-45s).
 * So a reply is built on the request that produced it and posted one request
 * later, when native is already sitting in the wait loop.
 */
static void raw_feed(u8 *buf, int n, const char *tag) {
    if (!g_tramp || !g_libsrc_done || g_feed_depth || n <= 0) return;
    if (range_of(g_libsrc_base + OFF_RECV_MSG) < 0) ranges_refresh_lazy();
    if (!rng_ok(g_libsrc_base + OFF_RECV_MSG, 4, M_READ | M_EXEC)) return;
    g_feed_depth = 1;
    ((void (*)(u8 *, int))(unsigned long)(g_libsrc_base + OFF_RECV_MSG))(buf, n);
    g_feed_depth = 0;
    if (g_answered < 200) {
        g_answered++;
        lreset("[pvz] ");
        lstr(tag);
        lstr(" ");
        lstr(g_pend_name);
        lstr(" bytes=");
        ldec(n);
        lflush();
    }
}

void on_start_request(void *a0, void *a1, void *a2, void *a3) {
    char nm[44];
    /* thread stacks / heap grow after the table was built -> retry once per miss */
    if (a1 && range_of((u32)(unsigned long)a1) < 0) ranges_refresh_lazy();
    u32 rawarg = a1 ? *(volatile u32 *)a1 : 0;
    int n = -1;
    if (a1 && range_of((u32)(unsigned long)a1) >= 0)
        n = read_cstr(rawarg, nm, sizeof(nm));
    if (n <= 0) nm[0] = 0;

    /* one-shot: hand the V202 login reply to ProcessMsg from the network thread.
     * Measured: the same call from the Java/main thread reaches ProcessMsg but never
     * fires OnICloudRequstLogin, while a non-main-thread call does. */
    if (!g_boot_fed && gate_read("pvz_ok_", "V202", 0, 0, 0)) {
        u8 bpay[908];
        u32 bplen = 0;
        int bhas = gate_read("pvz_pay_", "V202", bpay, sizeof(bpay) - 1, &bplen);
        if (bhas) {
            while (bplen > 0 && (bpay[bplen - 1] == '\n' || bpay[bplen - 1] == '\r')) bplen--;
            bpay[bplen] = 0;
        }
        int bn = build_reply(g_pend, "V202", 0, bhas ? (const char *)bpay : 0);
        if (bn > 0) {
            int fr = feed_processmsg(g_pend, bn);
            if (fr == 1) g_boot_fed = 1;
            lreset("[pvz] net-feed V202 rc=");
            ldec(fr);
            lstr(" bytes=");
            ldec(bn);
            lstr(bhas ? " with-e" : " no-e");
            lflush();
        }
    }

    lreset("[pvz] req ");
    if (n > 0) {
        lstr(nm);
    } else {
        lstr("raw=");
        lhex(rawarg);
        lstr(" n=");
        ldec(n);
    }
    lflush();
    if (g_probe && g_probe_calls < 6) {
        g_probe_calls++;
        log_arg("a0", a0);
        log_arg("a1", a1);
        log_arg("a2", a2);
        log_arg("a3", a3);
        peek_str("http", a0, 4);
        peek_str("http", a0, 0x20);
        peek_str("http", a0, 0x24);
    }
    /* queue sampled from the Java tick only */

    /* 1) post whatever we owed from the previous request (native is waiting now) */
    if (g_pend_len) {
        int pn = g_pend_len;
        g_pend_len = 0;
        raw_feed(g_pend, pn, "flush");
    }

    /* 2) run the real StartRequest so this request gets queued first */
    ((void (*)(void *, void *, void *, void *))(unsigned long)g_tramp)(a0, a1, a2, a3);

    /* 3) build this request's reply and hold it until the next request arrives */
    if (n <= 0) return;
    if (!gate_read("pvz_ok_", nm, 0, 0, 0)) return;
    u8 pay[908];
    u32 plen = 0;
    int has = gate_read("pvz_pay_", nm, pay, sizeof(pay) - 1, &plen);
    if (has) {
        while (plen > 0 && (pay[plen - 1] == '\n' || pay[plen - 1] == '\r')) plen--;
        pay[plen] = 0;
    }
    int bn = build_reply(g_pend, nm, 0, has ? (const char *)pay : 0);
    if (bn > 0) {
        /* feed ProcessMsg directly: the queue consumer never runs in this build */
        int fr = feed_processmsg(g_pend, bn);
        if (g_answered < 200) {
            g_answered++;
            lreset("[pvz] feed ");
            lstr(nm);
            lstr(" rc=");
            ldec(fr);
            lstr(" bytes=");
            ldec(bn);
            lflush();
        }
        drop_for_java(g_pend, bn);
        g_pend_len = bn;
        for (int i = 0; i < 47; i++) g_pend_name[i] = (i < n) ? nm[i] : 0;
        g_pend_name[47] = 0;
        if (g_answered < 200) {
            g_answered++;
            lreset("[pvz] held ");
            lstr(g_pend_name);
            lstr(" bytes=");
            ldec(bn);
            lflush();
        }
    }
}

/* ---- bootstrap ---- */

/* hooking the network thread's send loop: the only reliable tick while V202 is the
 * sole request. Fires once, posts the held frame, then restores the original code. */
static void tick_unhook(void) {
    if (!g_tick_hooked) return;
    u32 target = g_libsrc_base + OFF_SEND_TICK;
    u32 page = target & ~0xFFFu;
    if (SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE | PROT_EXEC) != 0)
        SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE);
    volatile u32 *p = (volatile u32 *)target;
    p[0] = g_tick_w0;
    p[1] = g_tick_w1;
    SYS_mprotect(page, 0x1000, PROT_READ | PROT_EXEC);
    __clear_cache((void *)target, (void *)(target + 8));
    g_tick_hooked = 0;
}

void on_send_tick(void *a0, void *a1, void *a2, void *a3) {
    ((void (*)(void *, void *, void *, void *))(unsigned long)g_tick_tramp)(a0, a1, a2, a3);
    if (g_pend_len && g_tick_count < 8) {
        g_tick_count++;
        int pn = g_pend_len;
        g_pend_len = 0;
        raw_feed(g_pend, pn, "tick");
        tick_unhook();
    }
}

static void install_tick_hook(void) {
    if (g_tick_hooked || !g_libsrc_base) return;
    u32 target = g_libsrc_base + OFF_SEND_TICK;
    if (!rng_ok(target, 8, M_READ | M_EXEC)) {
        lreset("[pvz] tick no-code");
        lflush();
        return;
    }
    u32 w0 = *(volatile u32 *)target;
    u32 w1 = *(volatile u32 *)(target + 4);
    lreset("[pvz] tick w0=");
    lhex(w0);
    lstr(" w1=");
    lhex(w1);
    lflush();
    if (is_pcrel(w0) || is_pcrel(w1)) {
        lreset("[pvz] tick pcrel-skip");
        lflush();
        return;
    }
    u32 t = (u32)SYS_mmap2(0, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS);
    if (!t || t >= 0xFFFFE000u) return;
    volatile u32 *tp = (volatile u32 *)t;
    tp[0] = w0;
    tp[1] = w1;
    tp[2] = 0xE51FF004u;
    tp[3] = target + 8;
    SYS_mprotect(t, 4096, PROT_READ | PROT_EXEC);
    __clear_cache((void *)t, (void *)(t + 16));
    g_tick_tramp = t;
    g_tick_w0 = w0;
    g_tick_w1 = w1;

    u32 page = target & ~0xFFFu;
    long rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE | PROT_EXEC);
    if (rc != 0) rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE);
    if (rc != 0) {
        lreset("[pvz] tick mprotect-fail");
        lflush();
        return;
    }
    volatile u32 *p = (volatile u32 *)target;
    p[0] = 0xE51FF004u;
    p[1] = (u32)(unsigned long)&on_send_tick;
    SYS_mprotect(page, 0x1000, PROT_READ | PROT_EXEC);
    __clear_cache((void *)target, (void *)(target + 8));
    g_tick_hooked = 1;
    lreset("[pvz] send-tick hooked");
    lflush();
}

/* JNI entry called from AndroidHttpProxy.GetNetworkStatus() in smali: the one Java
 * method native always goes through, so it doubles as a cheap tick for the held
 * reply (there is no native loop running during the V202 wait). */
__attribute__((visibility("default")))

void Java_com_popcap_SexyAppFramework_AndroidHttpProxy_PvzTick(void *env, void *cls) {
    (void)env; (void)cls;
    dump_queue("tick");

    /* V202 injection moved to StartRequest (network thread) */
    /* no reply injection here: GetNetworkStatus may be called with the network queue lock held */
}

__attribute__((constructor)) static void pvzdl_init(void) {
    lreset("[pvz] ctor enter");
    lflush();

    u32 base = find_libsrc();
    if (base) {                                   /* libSrc already mapped */
        post_load(base);
        return;
    }

    collect_modules();
    g_real = (dlopen_ext_t)(unsigned long)pick_real();
    if (!g_real) {
        lreset("[pvz] no-real cand=");
        ldec(g_ncand);
        lflush();
        return;
    }
    lreset("[pvz] real=");
    lhex((u32)(unsigned long)g_real);
    lstr(" cand=");
    ldec(g_ncand);
    lflush();

    int patched = 0;
    for (int i = 0; i < g_ncand; i++) {
        int rc = got_write(g_cand[i].slot, (u32)(unsigned long)&hook_dlopen_ext);
        lreset("[pvz] slot ");
        lhex(g_cand[i].bias);
        lstr("+");
        lhex(g_cand[i].slot - g_cand[i].bias);
        if (rc == 0) { lstr(" patched"); patched++; }
        else { lstr(" FAIL rc="); ldec(rc); }
        lflush();
    }
    lreset("[pvz] ctor exit slots=");
    ldec(patched);
    lflush();
}

/* ---- observer: OnICloudRequstLogin ---- */

static u32 g_lh_tramp;
static int g_lh_hooked;
static int g_lh_seen;

void on_login_handler(void *a0, void *a1, void *a2, void *a3) {
    if (g_lh_seen < 6) {
        g_lh_seen++;
        int erro = -999;
        u32 pa = (u32)(unsigned long)a1;
        if (pa && rng_ok(pa + 4, 4, M_READ)) erro = *(volatile int *)(long)(pa + 4);
        lreset("[pvz] login-handler erro=");
        ldec(erro);
        lflush();
    }
    ((void (*)(void *, void *, void *, void *))(unsigned long)g_lh_tramp)(a0, a1, a2, a3);
}

static void install_login_observer(void) {
    if (g_lh_hooked || !g_libsrc_base) return;
    u32 target = g_libsrc_base + OFF_LOGIN_HANDLER;
    if (!rng_ok(target, 8, M_READ | M_EXEC)) return;
    u32 w0 = *(volatile u32 *)target;
    u32 w1 = *(volatile u32 *)(target + 4);
    if (is_pcrel(w0) || is_pcrel(w1)) { lreset("[pvz] login-obs pcrel"); lflush(); return; }
    u32 tr = (u32)SYS_mmap2(0, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS);
    if (!tr || tr >= 0xFFFFE000u) return;
    volatile u32 *tp = (volatile u32 *)tr;
    tp[0] = w0; tp[1] = w1; tp[2] = 0xE51FF004u; tp[3] = target + 8;
    SYS_mprotect(tr, 4096, PROT_READ | PROT_EXEC);
    __clear_cache((void *)tr, (void *)(tr + 16));
    g_lh_tramp = tr;
    u32 page = target & ~0xFFFu;
    long rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE | PROT_EXEC);
    if (rc != 0) rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE);
    if (rc != 0) return;
    volatile u32 *p = (volatile u32 *)target;
    p[0] = 0xE51FF004u;
    p[1] = (u32)(unsigned long)&on_login_handler;
    SYS_mprotect(page, 0x1000, PROT_READ | PROT_EXEC);
    __clear_cache((void *)target, (void *)(target + 8));
    g_lh_hooked = 1;
    lreset("[pvz] login-observer hooked");
    lflush();
}

/* ---- delivery point: after ServiceRequestFailed ---- */

static u32 g_sf_tramp;
static int g_sf_hooked;
static int g_sf_seen;

void on_svc_failed(void *a0, void *a1, void *a2, void *a3) {
    ((void (*)(void *, void *, void *, void *))(unsigned long)g_sf_tramp)(a0, a1, a2, a3);
    if (g_sf_seen < 8) {
        g_sf_seen++;
        lreset("[pvz] svc-failed #");
        ldec(g_sf_seen);
        lflush();
    }
    if (g_pend_len && g_tick_count < 16) {
        g_tick_count++;
        int pn = g_pend_len;
        g_pend_len = 0;
        raw_feed(g_pend, pn, "svc-failed");
    }
}

static void install_svc_hook(void) {
    if (g_sf_hooked || !g_libsrc_base) return;
    u32 target = g_libsrc_base + OFF_SVC_FAILED;
    if (!rng_ok(target, 8, M_READ | M_EXEC)) return;
    u32 w0 = *(volatile u32 *)target;
    u32 w1 = *(volatile u32 *)(target + 4);
    if (is_pcrel(w0) || is_pcrel(w1)) { lreset("[pvz] svc pcrel"); lflush(); return; }
    u32 tr = (u32)SYS_mmap2(0, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS);
    if (!tr || tr >= 0xFFFFE000u) return;
    volatile u32 *tp = (volatile u32 *)tr;
    tp[0] = w0; tp[1] = w1; tp[2] = 0xE51FF004u; tp[3] = target + 8;
    SYS_mprotect(tr, 4096, PROT_READ | PROT_EXEC);
    __clear_cache((void *)tr, (void *)(tr + 16));
    g_sf_tramp = tr;
    u32 page = target & ~0xFFFu;
    long rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE | PROT_EXEC);
    if (rc != 0) rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE);
    if (rc != 0) return;
    volatile u32 *p = (volatile u32 *)target;
    p[0] = 0xE51FF004u;
    p[1] = (u32)(unsigned long)&on_svc_failed;
    SYS_mprotect(page, 0x1000, PROT_READ | PROT_EXEC);
    __clear_cache((void *)target, (void *)(target + 8));
    g_sf_hooked = 1;
    lreset("[pvz] svc-hook hooked");
    lflush();
}

/* ---- delivery point: after ServiceRequestCompleted ---- */

static u32 g_sd_tramp;
static int g_sd_hooked;
static int g_sd_seen;

void on_svc_done(void *a0, void *a1, void *a2, void *a3) {
    ((void (*)(void *, void *, void *, void *))(unsigned long)g_sd_tramp)(a0, a1, a2, a3);
    if (g_sd_seen < 8) {
        g_sd_seen++;
        lreset("[pvz] svc-done #");
        ldec(g_sd_seen);
        lflush();
    }
    if (g_pend_len && g_tick_count < 24) {
        g_tick_count++;
        int pn = g_pend_len;
        g_pend_len = 0;
        raw_feed(g_pend, pn, "svc-done");
    }
}

static void install_done_hook(void) {
    if (g_sd_hooked || !g_libsrc_base) return;
    u32 target = g_libsrc_base + OFF_SVC_DONE;
    if (!rng_ok(target, 8, M_READ | M_EXEC)) return;
    u32 w0 = *(volatile u32 *)target;
    u32 w1 = *(volatile u32 *)(target + 4);
    if (is_pcrel(w0) || is_pcrel(w1)) { lreset("[pvz] done pcrel"); lflush(); return; }
    u32 tr = (u32)SYS_mmap2(0, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS);
    if (!tr || tr >= 0xFFFFE000u) return;
    volatile u32 *tp = (volatile u32 *)tr;
    tp[0] = w0; tp[1] = w1; tp[2] = 0xE51FF004u; tp[3] = target + 8;
    SYS_mprotect(tr, 4096, PROT_READ | PROT_EXEC);
    __clear_cache((void *)tr, (void *)(tr + 16));
    g_sd_tramp = tr;
    u32 page = target & ~0xFFFu;
    long rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE | PROT_EXEC);
    if (rc != 0) rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE);
    if (rc != 0) return;
    volatile u32 *p = (volatile u32 *)target;
    p[0] = 0xE51FF004u;
    p[1] = (u32)(unsigned long)&on_svc_done;
    SYS_mprotect(page, 0x1000, PROT_READ | PROT_EXEC);
    __clear_cache((void *)target, (void *)(target + 8));
    g_sd_hooked = 1;
    lreset("[pvz] done-hook hooked");
    lflush();
}

/* ---- observer: ReceivedMsgCallback ---- */

static u32 g_rc_tramp;
static int g_rc_hooked;
static int g_rc_seen;

void on_recv_msg(void *a0, void *a1, void *a2, void *a3) {
    if (g_rc_seen < 10) {
        g_rc_seen++;
        lreset("[pvz] recv-msg len=");
        ldec((int)(long)a1);
        lstr(" buf=");
        lhex((u32)(unsigned long)a0);
        lflush();
    }
    ((void (*)(void *, void *, void *, void *))(unsigned long)g_rc_tramp)(a0, a1, a2, a3);
}

static void install_recv_observer(void) {
    if (g_rc_hooked || !g_libsrc_base) return;
    u32 target = g_libsrc_base + OFF_RECV_MSG;
    if (!rng_ok(target, 8, M_READ | M_EXEC)) return;
    u32 w0 = *(volatile u32 *)target;
    u32 w1 = *(volatile u32 *)(target + 4);
    lreset("[pvz] recv-obs w0=");
    lhex(w0);
    lstr(" w1=");
    lhex(w1);
    lflush();
    if (is_pcrel(w0) || is_pcrel(w1)) { lreset("[pvz] recv-obs pcrel"); lflush(); return; }
    u32 tr = (u32)SYS_mmap2(0, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS);
    if (!tr || tr >= 0xFFFFE000u) return;
    volatile u32 *tp = (volatile u32 *)tr;
    tp[0] = w0; tp[1] = w1; tp[2] = 0xE51FF004u; tp[3] = target + 8;
    SYS_mprotect(tr, 4096, PROT_READ | PROT_EXEC);
    __clear_cache((void *)tr, (void *)(tr + 16));
    g_rc_tramp = tr;
    u32 page = target & ~0xFFFu;
    long rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE | PROT_EXEC);
    if (rc != 0) rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE);
    if (rc != 0) return;
    volatile u32 *p = (volatile u32 *)target;
    p[0] = 0xE51FF004u;
    p[1] = (u32)(unsigned long)&on_recv_msg;
    SYS_mprotect(page, 0x1000, PROT_READ | PROT_EXEC);
    __clear_cache((void *)target, (void *)(target + 8));
    g_rc_hooked = 1;
    lreset("[pvz] recv-observer hooked");
    lflush();
}

/* ---- HttpReceivedData: observe + patch the drop ---- */

static u32 g_rd_tramp;
static int g_rd_hooked;
static int g_rd_seen;

void on_recv_data(void *a0, void *a1, void *a2, void *a3) {
    if (g_rd_seen < 10) {
        g_rd_seen++;
        lreset("[pvz] recv-data env=");
        lhex((u32)(unsigned long)a0);
        lstr(" obj=");
        lhex((u32)(unsigned long)a1);
        lstr(" jlong=");
        lhex((u32)(unsigned long)a2);
        lstr(" len(stack)=");
        ldec((int)(long)a2 ? -1 : -1);       /* placeholder, real len is on the stack */
        lflush();
    }
    ((void (*)(void *, void *, void *, void *))(unsigned long)g_rd_tramp)(a0, a1, a2, a3);
}

static void put_word(u32 va, u32 w) {
    u32 page = va & ~0xFFFu;
    long rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE | PROT_EXEC);
    if (rc != 0) rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE);
    if (rc != 0) return;
    *(volatile u32 *)va = w;
    SYS_mprotect(page, 0x1000, PROT_READ | PROT_EXEC);
    __clear_cache((void *)va, (void *)(va + 4));
}

static void patch_http_received_data(void) {
    if (!g_libsrc_base) return;
    u32 b = g_libsrc_base;
    if (!rng_ok(b + OFF_RECV_DATA, 0x60, M_READ | M_EXEC)) return;
    lreset("[pvz] rxdata before: ");
    lhex(*(volatile u32 *)(b + 0x136B22C));
    lstr(" ");
    lhex(*(volatile u32 *)(b + 0x136B25C));
    lstr(" ");
    lhex(*(volatile u32 *)(b + 0x136B278));
    lflush();
    put_word(b + 0x136B22C, 0xEA000001u);   /* beq -> b 0x136B238  */
    put_word(b + 0x136B25C, 0xE3A02000u);   /* mov r2, r8 -> mov r2,#0 */
    put_word(b + 0x136B278, 0xE1A00000u);   /* bne -> nop          */
    lreset("[pvz] rxdata after:  ");
    lhex(*(volatile u32 *)(b + 0x136B22C));
    lstr(" ");
    lhex(*(volatile u32 *)(b + 0x136B25C));
    lstr(" ");
    lhex(*(volatile u32 *)(b + 0x136B278));
    lflush();
}

static void install_recvdata_hook(void) {
    if (g_rd_hooked || !g_libsrc_base) return;
    u32 target = g_libsrc_base + OFF_RECV_DATA;
    if (!rng_ok(target, 8, M_READ | M_EXEC)) return;
    u32 w0 = *(volatile u32 *)target;
    u32 w1 = *(volatile u32 *)(target + 4);
    if (is_pcrel(w0) || is_pcrel(w1)) { lreset("[pvz] rxdata pcrel"); lflush(); return; }
    u32 tr = (u32)SYS_mmap2(0, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS);
    if (!tr || tr >= 0xFFFFE000u) return;
    volatile u32 *tp = (volatile u32 *)tr;
    tp[0] = w0; tp[1] = w1; tp[2] = 0xE51FF004u; tp[3] = target + 8;
    SYS_mprotect(tr, 4096, PROT_READ | PROT_EXEC);
    __clear_cache((void *)tr, (void *)(tr + 16));
    g_rd_tramp = tr;
    u32 page = target & ~0xFFFu;
    long rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE | PROT_EXEC);
    if (rc != 0) rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE);
    if (rc != 0) return;
    volatile u32 *p = (volatile u32 *)target;
    p[0] = 0xE51FF004u;
    p[1] = (u32)(unsigned long)&on_recv_data;
    SYS_mprotect(page, 0x1000, PROT_READ | PROT_EXEC);
    __clear_cache((void *)target, (void *)(target + 8));
    g_rd_hooked = 1;
    lreset("[pvz] rxdata-hook hooked");
    lflush();
}

/* ---- ProcessMsg via vtable: is the reply queue ever consumed? ---- */

static int g_pm_seen;

void on_process_msg(void *self, void *buf, void *len) {
    if (g_pm_seen < 20) {
        g_pm_seen++;
        lreset("[pvz] ProcessMsg self=");
        lhex((u32)(unsigned long)self);
        lstr(" buf=");
        lhex((u32)(unsigned long)buf);
        lstr(" len=");
        ldec((int)(long)len);
        lflush();
    }
    ((void (*)(void *, void *, void *))(unsigned long)(g_libsrc_base + OFF_PMSG_FN))(self, buf, len);
}

static void patch_processmsg_vtable(void) {
    if (!g_libsrc_base) return;
    u32 vt = g_libsrc_base + OFF_PMSG_VT;
    if (!rng_ok(vt, 4, M_READ)) return;
    u32 old = *(volatile u32 *)vt;
    lreset("[pvz] pmsg-vt old=");
    lhex(old);
    lstr(" expect=");
    lhex(g_libsrc_base + OFF_PMSG_FN);
    lflush();
    if (old != g_libsrc_base + OFF_PMSG_FN) {
        lreset("[pvz] pmsg-vt mismatch, skip");
        lflush();
        return;
    }
    u32 page = vt & ~0xFFFu;
    if (SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE) != 0) {
        lreset("[pvz] pmsg-vt mprotect fail");
        lflush();
        return;
    }
    *(volatile u32 *)vt = (u32)(unsigned long)&on_process_msg;
    __clear_cache((void *)vt, (void *)(vt + 4));
    lreset("[pvz] pmsg-vt patched -> ");
    lhex(*(volatile u32 *)vt);
    lflush();
}

/* ---- ProcessMsg probe: the $.e enqueue helper ---- */

static u32 g_eq_tramp;
static int g_eq_hooked;
static int g_eq_seen;

void on_e_queue(void *a0, void *a1, void *a2, void *a3) {
    if (g_eq_seen < 12) {
        g_eq_seen++;
        lstr("");
        g_ln = 0;
        lreset("[pvz] e-queue arg1=");
        lhex((u32)(unsigned long)a1);
        if (a1 && range_of((u32)(unsigned long)a1) >= 0) {
            u32 data = *(volatile u32 *)(long)(u32)(unsigned long)a1;
            char s[44];
            int len = read_cstr(data, s, sizeof(s));
            lstr(" data=");
            lhex(data);
            if (len > 0) {
                lstr(" '");
                for (int i = 0; i < len && g_ln < 185; i++)
                    g_line[g_ln++] = (s[i] >= 32 && s[i] < 127) ? s[i] : '.';
                lstr("'");
            } else {
                lstr(" len=");
                ldec(len);
            }
        }
        lflush();
    }
    ((void (*)(void *, void *, void *, void *))(unsigned long)g_eq_tramp)(a0, a1, a2, a3);
}

static void install_e_queue_hook(void) {
    if (g_eq_hooked || !g_libsrc_base) return;
    u32 target = g_libsrc_base + OFF_E_QUEUE;
    if (!rng_ok(target, 8, M_READ | M_EXEC)) return;
    u32 w0 = *(volatile u32 *)target;
    u32 w1 = *(volatile u32 *)(target + 4);
    lreset("[pvz] e-queue w0=");
    lhex(w0);
    lstr(" w1=");
    lhex(w1);
    lflush();
    if (is_pcrel(w0) || is_pcrel(w1)) { lreset("[pvz] e-queue pcrel"); lflush(); return; }
    u32 tr = (u32)SYS_mmap2(0, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS);
    if (!tr || tr >= 0xFFFFE000u) return;
    volatile u32 *tp = (volatile u32 *)tr;
    tp[0] = w0; tp[1] = w1; tp[2] = 0xE51FF004u; tp[3] = target + 8;
    SYS_mprotect(tr, 4096, PROT_READ | PROT_EXEC);
    __clear_cache((void *)tr, (void *)(tr + 16));
    g_eq_tramp = tr;
    u32 page = target & ~0xFFFu;
    long rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE | PROT_EXEC);
    if (rc != 0) rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE);
    if (rc != 0) return;
    volatile u32 *p = (volatile u32 *)target;
    p[0] = 0xE51FF004u;
    p[1] = (u32)(unsigned long)&on_e_queue;
    SYS_mprotect(page, 0x1000, PROT_READ | PROT_EXEC);
    __clear_cache((void *)target, (void *)(target + 8));
    g_eq_hooked = 1;
    lreset("[pvz] e-queue hooked");
    lflush();
}

/* ---- queue pointer probe ---- */

static int g_q_seen;

static void dump_queue(const char *tag) {
    if (g_q_seen >= 14 || !g_libsrc_base) return;
    u32 q = g_libsrc_base + OFF_QUEUE_OBJ;
    if (!rng_ok(q, 0x20, M_READ)) {
        if (g_q_seen == 0) { lreset("[pvz] queue no-mem"); lflush(); }
        return;
    }
    g_q_seen++;
    lreset("[pvz] q[");
    lstr(tag);
    lstr("] w=");
    lhex(*(volatile u32 *)(long)(q + 0x0c));
    lstr(" r=");
    lhex(*(volatile u32 *)(long)(q + 0x10));
    lstr(" h=");
    lhex(*(volatile u32 *)(long)(q + 0x08));
    lstr(" t=");
    lhex(*(volatile u32 *)(long)(q + 0x14));
    lflush();
}

/* ---- direct ProcessMsg delivery ---- */

static int g_pm_fed;
static int g_pm_dbg;

static int feed_processmsg(u8 *buf, int n) {
    if (!g_libsrc_base || !buf || n <= 0) return 0;
    u32 gp = g_libsrc_base + OFF_GNM_GLOBAL;
    if (!rng_ok(gp, 4, M_READ)) { ranges_refresh_lazy(); if (!rng_ok(gp, 4, M_READ)) return -1; }
    u32 nm = *(volatile u32 *)(long)gp;
    if (!nm) return -2;
    if (!rng_ok(nm, 4, M_READ)) {
        ranges_refresh_lazy();
        if (!rng_ok(nm, 4, M_READ)) return -2;
    }
    /* NetworkMgr is not polymorphic (its first word is m_pMsgQueue), so no vtable check here */
    if (!rng_ok(nm + OFF_PROC_FIELD, 4, M_READ)) {
        ranges_refresh_lazy();
        if (!rng_ok(nm + OFF_PROC_FIELD, 4, M_READ)) return -2;
    }
    u32 proc = *(volatile u32 *)(long)(nm + OFF_PROC_FIELD);
    if (!proc) return -3;
    if (!rng_ok(proc, 4, M_READ)) {
        ranges_refresh_lazy();
        if (!rng_ok(proc, 4, M_READ)) return -4;
    }
    u32 pvt = *(volatile u32 *)(long)proc;
    if (pvt < g_libsrc_base || pvt > g_libsrc_base + 0x1900000u) {
        if (g_pm_dbg++ < 6) { lreset("[pvz] proc-bad "); lhex(proc); lstr(" vt="); lhex(pvt); lflush(); }
        return -6;
    }
    ((void (*)(u32, u8 *, int))(unsigned long)(g_libsrc_base + OFF_PMSG_FN))(proc, buf, n);
    g_pm_fed++;
    if (g_pm_dbg++ < 6) {
        lreset("[pvz] fed nm=");
        lhex(nm);
        lstr(" proc=");
        lhex(proc);
        lstr(" vt=");
        lhex(*(volatile u32 *)(long)proc);
        lstr(" hdr=");
        for (int i = 0; i < 8 && i < n; i++) {
            static const char hx[] = "0123456789abcdef";
            g_line[g_ln++] = hx[(buf[i] >> 4) & 15];
            g_line[g_ln++] = hx[buf[i] & 15];
        }
        lflush();
    }
    return 1;
}
