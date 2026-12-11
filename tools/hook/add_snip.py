import pathlib
p = pathlib.Path("pvzhook.c")
s = p.read_text(encoding="utf-8")
s = s.replace('__attribute__((visibility("default"))) int g_dbg_c0 = -999;',
 '__attribute__((visibility("default"))) int g_dbg_c0 = -999;\n__attribute__((visibility("default"))) unsigned char g_dbg_snip[64];')
s = s.replace('    g_dbg_c0 = (unsigned char)g_maps[0];',
 '    g_dbg_c0 = (unsigned char)g_maps[0];\n    for (int i = 0; i < 64; i++) g_dbg_snip[i] = (unsigned char)g_maps[i];')
p.write_text(s, encoding="utf-8")
print("snip exported")
