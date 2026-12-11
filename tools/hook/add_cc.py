import pathlib
p = pathlib.Path("pvzhook.c")
s = p.read_text(encoding="utf-8")
if "__clear_cache" not in s:
    anchor = "#define SYSCALL(n, a, b, c, d, e, f)"
    add = """/* ARM cacheflush: syscall 0x0f0002 */
void __clear_cache(char *begin, char *end) {
    sys6(0x0f0002L, 0, (long)begin, (long)end, 0, 0, 0);
}

"""
    s = s.replace(anchor, add + anchor, 1)
    p.write_text(s, encoding="utf-8")
    print("added __clear_cache")
else:
    print("already present")
