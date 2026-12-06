"""Neutralise imported blocking-wait functions in libSrc.so by rewriting their
PLT stubs to `mov r0, #0 ; bx lr` (returns immediately/成功).

Stub layout: .plt starts with a 20-byte header, then 12-byte stubs in the same
order as .rel.plt.
"""
import struct
import sys

import lief

SO = sys.argv[1]
TARGETS = sys.argv[2:] or ['usleep', 'nanosleep']

b = lief.parse(SO)
plt = next(s for s in b.sections if s.name == '.plt')
data = bytearray(open(SO, 'rb').read())

PLT_VA = plt.virtual_address
PLT_OFF = plt.file_offset

# index of each imported name in the JUMP_SLOT relocation order
order = [r.symbol.name for r in b.pltgot_relocations]
print('rel.plt entries:', len(order))

STUB0 = PLT_VA + 20  # skip PLT[0] header (20 bytes)
# the header is 20 bytes => first stub at PLT_VA+20; verify by disassembly offset later

patched = []
for name in TARGETS:
    if name not in order:
        print(f'{name}: not imported')
        continue
    i = order.index(name)
    va = STUB0 + i * 12
    off = PLT_OFF + (va - PLT_VA)
    old = bytes(data[off:off + 12])
    new = struct.pack('<III', 0xE3A00000, 0xE12FFF1E, 0xE1A00000)  # mov r0,#0 ; bx lr ; nop
    data[off:off + 12] = new
    patched.append((name, i, va, off, old.hex()))
    print(f'{name:12s} idx={i:3d} stub_va=0x{va:x} off=0x{off:x} old={old.hex()}')

open(SO, 'wb').write(data)
print('patched', len(patched), 'stub(s) in', SO)
