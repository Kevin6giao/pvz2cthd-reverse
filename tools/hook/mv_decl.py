import pathlib
p = pathlib.Path("pvzhook.c")
s = p.read_text(encoding="utf-8")
decl = '__attribute__((visibility("default"))) int g_dbg_open = -999;\n__attribute__((visibility("default"))) int g_dbg_read = -999;\n__attribute__((visibility("default"))) int g_dbg_found = -999;\n'
s = s.replace(decl, "")
s = s.replace('static char g_maps[65536];', decl + 'static char g_maps[65536];')
p.write_text(s, encoding="utf-8")
print("moved decls")
