// Host-side unit test for the maps parser used by tools/hook/pvzhook.c.
// Same parsing logic, but with libc I/O so it can run on x86_64 Linux.
//
// build+run:  zig cc -target x86_64-linux -O2 -o /tmp/mapstest mapstest.c && /tmp/mapstest
#include <stdio.h>
#include <string.h>

static char g_maps[65536];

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

static int contains(const char *hay, const char *needle) {
    for (; *hay; hay++) {
        const char *a = hay, *b = needle;
        while (*a && *b && *a == *b) { a++; b++; }
        if (!*b) return 1;
    }
    return 0;
}

static unsigned char *find_lib(const char *wanted) {
    FILE *f = fopen("/proc/self/maps", "r");
    if (!f) return 0;
    size_t n = fread(g_maps, 1, sizeof(g_maps) - 1, f);
    fclose(f);
    if (!n) return 0;
    g_maps[n] = 0;

    char *line = g_maps;
    while (*line) {
        char *eol = line;
        while (*eol && *eol != '\n') eol++;
        char saved = *eol;
        *eol = 0;
        if (contains(line, wanted)) {
            const char *p = line;
            unsigned long start = parse_hex(&p);
            *eol = saved;
            if (start) return (unsigned char *)start;
        }
        *eol = saved;
        if (!*eol) break;
        line = eol + 1;
    }
    return 0;
}

int main(void) {
    int fails = 0;

    /* case 1: our own executable must be findable */
    unsigned char *self = find_lib("mapstest");
    printf("self   : %p %s\n", (void *)self, self ? "OK" : "FAIL");
    if (!self) fails++;

    /* case 2: an always-present non-library mapping ([vdso]) must be findable */
    unsigned char *vdso = find_lib("[vdso]");
    printf("vdso   : %p %s\n", (void *)vdso, vdso && ((unsigned long)vdso % 0x1000) == 0 ? "OK" : "FAIL");
    if (!vdso || ((unsigned long)vdso % 0x1000)) fails++;

    /* case 3: absent library must return NULL */
    unsigned char *none = find_lib("libSrc.so");
    printf("absent : %p %s\n", (void *)none, none == 0 ? "OK" : "FAIL");
    if (none) fails++;

    printf(fails ? "RESULT: %d FAIL\n" : "RESULT: all pass\n", fails);
    return fails ? 1 : 0;
}
