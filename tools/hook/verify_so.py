"""Static acceptance checks for libpvzdl.so before it goes into the APK.

Hard requirements (see fact/q-pvz2-sidecar-loads-maps-parse-fails.md):
  - ELF32 / EM_ARM / shared object
  - zero undefined symbols   (otherwise bionic refuses: "cannot locate symbol")
  - .init_array holds exactly the constructor
Also prints the instruction-set mode (ARM/Thumb) of every sized function, because
the inline hook interworking assumption depends on it.
"""
import sys
import lief

lief.logging.disable()
path = sys.argv[1]
b = lief.parse(path)
fail = []
h = b.header
machine = getattr(h, "machine_type", getattr(h, "machine", None))
ftype = getattr(h, "file_type", None)

print("== header ==")
print("  class  ", h.identity_class)
print("  machine", machine)
print("  type   ", ftype)
if "ARM" not in str(machine):
    fail.append("machine != ARM")
if "DYN" not in str(ftype):
    fail.append("not a shared object")

print("== dynamic ==")
und = [s.name for s in b.dynamic_symbols if s.shndx == 0 and s.name]
print("  UND symbols:", und if und else "none")
if und:
    fail.append("undefined symbols present")
print("  exported   :", [s.name for s in b.dynamic_symbols if s.name and s.shndx != 0])
print("  NEEDED     :", list(b.libraries))
flags = b.get(lief.ELF.DynamicEntry.TAG.FLAGS)
print("  DT_FLAGS   :", hex(flags.value) if flags is not None else "none")

print("== sections ==")
for name in (".init_array", ".text", ".got.plt", ".dynamic", ".rel.plt"):
    s = b.get_section(name)
    if s is None:
        print("  %-12s MISSING" % name)
        continue
    print("  %-12s va=0x%06x off=0x%06x size=0x%05x" % (name, s.virtual_address, s.offset, s.size))

ia = b.get_section(".init_array")
if ia is None or ia.size == 0:
    fail.append(".init_array empty -> constructor will not run")
else:
    vals = [int.from_bytes(ia.content[i:i + 4], "little") for i in range(0, ia.size, 4)]
    print("  .init_array:", [hex(v) for v in vals])
    if len(vals) != 1:
        fail.append(".init_array has %d entries, expected 1" % len(vals))

print("== function modes ==")
for s in b.symbols:
    if "FUNC" not in str(s.type) or s.value == 0 or s.size == 0:
        continue
    mode = "THUMB" if (s.value & 1) else "ARM  "
    print("  %-26s %s va=0x%06x size=%d" % (s.name, mode, s.value & ~1, s.size))

print()
if fail:
    print("FAIL:", "; ".join(fail))
    sys.exit(1)
print("OK: zero UND symbols, constructor wired, armv7 shared object")
