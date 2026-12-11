import pathlib
p = pathlib.Path("pvzhook.c")
s = p.read_text(encoding="utf-8")
s = s.replace("int g_hook_rc = -1;\nint g_base_rc = -1;",
 '__attribute__((visibility("default"))) int g_hook_rc = -1;\n__attribute__((visibility("default"))) int g_base_rc = -1;\n__attribute__((visibility("default"))) int g_seen_pub = 0;')
s = s.replace("g_seen++;", "g_seen++; g_seen_pub = g_seen;")
p.write_text(s, encoding="utf-8")
print("exported globals")
