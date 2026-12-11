import pathlib
p = pathlib.Path("pvzhook.c")
s = p.read_text(encoding="utf-8")
# add openat syscall (Android seccomp blocks the legacy open on some kernels)
s = s.replace("#define NR_nanosleep 162", "#define NR_nanosleep 162\n#define NR_openat 322\n#define AT_FDCWD (-100)")
s = s.replace("#define SYS_open(p, fl) SYSCALL(NR_open, p, fl, 0, 0, 0, 0)",
              "#define SYS_open(p, fl) SYSCALL(NR_open, p, fl, 0, 0, 0, 0)\n#define SYS_openat(p, fl) SYSCALL(NR_openat, AT_FDCWD, p, fl, 0, 0, 0)")
# use openat first, fall back to open
s = s.replace('    long fd = SYS_open("/proc/self/maps", O_RDONLY);\n    if (fd < 0) return 0;',
              '    long fd = SYS_openat("/proc/self/maps", O_RDONLY);\n    if (fd < 0) fd = SYS_open("/proc/self/maps", O_RDONLY);\n    if (fd < 0) return 0;')
p.write_text(s, encoding="utf-8")
print("openat added")
