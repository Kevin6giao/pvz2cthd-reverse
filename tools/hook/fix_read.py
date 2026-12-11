import pathlib
p = pathlib.Path("pvzhook.c")
s = p.read_text(encoding="utf-8")
s = s.replace("static char g_maps[65536];", "static char g_maps[262144];")
old = '''    long n = SYS_read(fd, g_maps, sizeof(g_maps) - 1);
    g_dbg_read = (int)n;
    SYS_close(fd);
    if (n <= 0) return 0;
    g_maps[n] = 0;'''
new = '''    long total = 0;
    while (total < (long)sizeof(g_maps) - 1) {
        long n = SYS_read(fd, g_maps + total, (long)sizeof(g_maps) - 1 - total);
        if (n <= 0) break;
        total += n;
    }
    g_dbg_read = (int)total;
    SYS_close(fd);
    if (total <= 0) return 0;
    g_maps[total] = 0;'''
assert old in s
s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("looped read, 256K buffer")
