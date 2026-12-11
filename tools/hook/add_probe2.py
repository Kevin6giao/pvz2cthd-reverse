import pathlib
p = pathlib.Path("pvzhook.c")
s = p.read_text(encoding="utf-8")
# expose first bytes of the maps buffer and a global contains result
s = s.replace('__attribute__((visibility("default"))) int g_dbg_found = -999;',
 '__attribute__((visibility("default"))) int g_dbg_found = -999;\n__attribute__((visibility("default"))) int g_dbg_c0 = -999;\n__attribute__((visibility("default"))) int g_dbg_contains = -999;')
old = '''    if (total <= 0) return 0;
    g_maps[total] = 0;'''
new = '''    if (total <= 0) return 0;
    g_maps[total] = 0;
    g_dbg_c0 = (unsigned char)g_maps[0];
    g_dbg_contains = contains(g_maps, "libSrc.so") ? 1 : 0;'''
assert old in s
s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("added c0 + contains probe")
