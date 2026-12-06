"""Rewrite a libSrc.so PLT stub to return a chosen constant.

Usage: patch_plt_ret.py <so> <name> <ret> [<name> <ret> ...]

  ret = 0   -> mov r0, #0    ; bx lr
  ret = -1  -> mvn r0, #0    ; bx lr
  ret = N   -> mov r0, #N    ; bx lr   (0 <= N <= 255)

Stub layout: .plt has a 20-byte header, then 12-byte stubs in .rel.plt order.
"""
import struct
import sys

import lief

SO = sys.argv[1]
pairs = sys.argv[2:]
if len(pairs) % 2:
    raise SystemExit('need <name> <ret> pairs')

b = lief.parse(SO)
plt = next(s for s in b.sections if s.name == '.plt')
data = bytearray(open(SO, 'rb').read())
order = [r.symbol.name for r in b.pltgot_relocations]

STUB0 = plt.virtual_address + 20
BX_LR = 0xE12FFF1E
NOP = 0xE1A00000


def mov_r0(val):
    if val == -1:
        return 0xE3E00000  # mvn r0, #0
    if 0 <= val <= 255:
        return 0xE3A00000 | (val & 0xFF)
    raise SystemExit(f'unsupported ret {val}')


for i in range(0, len(pairs), 2):
    name, ret = pairs[i], int(pairs[i + 1])
    if name not in order:
        print(f'{name}: NOT imported, skip')
        continue
    idx = order.index(name)
    va = STUB0 + idx * 12
    off = plt.file_offset + (va - plt.virtual_address)
    old = bytes(data[off:off + 12]).hex()
    new = struct.pack('<III', mov_r0(ret), BX_LR, NOP)
    data[off:off + 12] = new
    print(f'{name:12s} idx={idx:3d} va=0x{va:x} ret={ret} old={old}')

open(SO, 'wb').write(data)
print('written', SO)
