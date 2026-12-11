import pathlib
p = pathlib.Path("pvzhook.c")
s = p.read_text(encoding="utf-8")
s = s.replace('__attribute__((visibility("default"))) int g_seen_pub = 0;',
 '__attribute__((visibility("default"))) int g_seen_pub = 0;\n__attribute__((visibility("default"))) int g_dbg_open = -999;\n__attribute__((visibility("default"))) int g_dbg_read = -999;\n__attribute__((visibility("default"))) int g_dbg_found = -999;')
# instrument find_libsrc
s = s.replace('    long fd = SYS_openat("/proc/self/maps", O_RDONLY);\n    if (fd < 0) fd = SYS_open("/proc/self/maps", O_RDONLY);\n    if (fd < 0) return 0;',
 '    long fd = SYS_openat("/proc/self/maps", O_RDONLY);\n    if (fd < 0) fd = SYS_open("/proc/self/maps", O_RDONLY);\n    g_dbg_open = (int)fd;\n    if (fd < 0) return 0;')
s = s.replace('    long n = SYS_read(fd, g_maps, sizeof(g_maps) - 1);',
 '    long n = SYS_read(fd, g_maps, sizeof(g_maps) - 1);\n    g_dbg_read = (int)n;')
s = s.replace('            if (start) {\n                *eol = saved;\n                return (unsigned char *)start;',
 '            if (start) {\n                g_dbg_found = 1;\n                *eol = saved;\n                return (unsigned char *)start;')
p.write_text(s, encoding="utf-8")
print("dbg globals added")
