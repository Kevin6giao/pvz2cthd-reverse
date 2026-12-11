import pathlib
p = pathlib.Path("pvzhook.c")
s = p.read_text(encoding="utf-8")
# replace contains() with a volatile, unrolled matcher
old_contains = '''static int contains(const char *hay, const char *needle) {
    for (; *hay; hay++) {
        const char *a = hay, *b = needle;
        while (*a && *b && *a == *b) { a++; b++; }
        if (!*b) return 1;
    }
    return 0;
}'''
new_contains = '''/* volatile + unrolled: the plain loop got optimised away at -O2 */
static int has_libsrc(volatile const char *p) {
    for (; *p; p++) {
        if (p[0] == 'l' && p[1] == 'i' && p[2] == 'b' && p[3] == 'S' && p[4] == 'r' &&
            p[5] == 'c' && p[6] == '.' && p[7] == 's' && p[8] == 'o') return 1;
    }
    return 0;
}'''
assert old_contains in s
s = s.replace(old_contains, new_contains)
s = s.replace('g_dbg_contains = contains(g_maps, "libSrc.so") ? 1 : 0;',
              'g_dbg_contains = has_libsrc((volatile const char *)g_maps) ? 1 : 0;')
s = s.replace('if (contains(line, "libSrc.so")) {', 'if (has_libsrc((volatile const char *)line)) {')
p.write_text(s, encoding="utf-8")
print("unrolled volatile matcher")
