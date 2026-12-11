import pathlib
p = pathlib.Path("pvzhook.c")
s = p.read_text(encoding="utf-8")
old = '''    unsigned char *page = (unsigned char *)((unsigned long)target & ~0xFFFu);
    if (SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE) != 0) {
        log2("mprotect-rw-failed", 0);
        return 0;
    }'''
new = '''    unsigned char *page = (unsigned char *)((unsigned long)target & ~0xFFFu);
    /* SEAndroid often refuses RW on an RX page; try RWX first, then RW */
    long rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE | PROT_EXEC);
    if (rc != 0) rc = SYS_mprotect(page, 0x1000, PROT_READ | PROT_WRITE);
    if (rc != 0) {
        log2("mprotect-failed", 0);
        return 0;
    }'''
assert old in s
s = s.replace(old, new)
# also record the outcome in a global the host can read via frida
s = s.replace("static int g_seen = 0;", "static int g_seen = 0;\nint g_hook_rc = -1;\nint g_base_rc = -1;")
s = s.replace('log2("hooked StartRequest", 0);\n    return 1;', 'log2("hooked StartRequest", 0);\n    g_hook_rc = 1;\n    return 1;')
s = s.replace('log2("mprotect-failed", 0);\n        return 0;', 'log2("mprotect-failed", 0);\n        g_hook_rc = -2;\n        return 0;')
s = s.replace('if (!g_tramp) return 0;', 'if (!g_tramp) { g_hook_rc = -3; return 0; }')
s = s.replace('if (b) { g_base = b; log2("about-to-hook", 0); install_hook(); }',
              'if (b) { g_base = b; g_base_rc = 1; install_hook(); } else { g_base_rc = 0; }')
p.write_text(s, encoding="utf-8")
print("rwx + rc globals")
