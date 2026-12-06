"""Step 3: locate GOT-slot loads for read/send/connect, i.e. the indirect call sites.

ARM32 patterns:
  ldr rX, [pc, #imm]   (0xE59F....)   -> rX = address of the GOT slot
  ldr rX, [rY, #off]                  -> rX = function pointer
  blx rX                              -> call
We find every `ldr rd, [pc, #imm]` whose target == the GOT slot VA of the import.
"""
import struct

import lief
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM

SO = r'backup\libSrc.so.original'
b = lief.parse(SO)
data = open(SO, 'rb').read()
text = next(s for s in b.sections if s.name == '.text')
VA, OFF, SIZE = text.virtual_address, text.file_offset, text.size
END = OFF + SIZE

# GOT slot VA for each interesting import
slot = {}
for r in b.pltgot_relocations:
    nm = r.symbol.name if r.has_symbol else None
    if nm in ('read', 'send', 'connect', 'write', 'recv'):
        slot[nm] = r.address
print('GOT slots:', {k: hex(v) for k, v in slot.items()})

want = {v: k for k, v in slot.items()}

hits = {k: [] for k in slot}
p = OFF
while p < END:
    w = struct.unpack_from('<I', data, p)[0]
    if (w & 0xFF7F0000) in (0xE59F0000, 0xE51F0000):
        imm12 = w & 0xFFF
        va = VA + (p - OFF)
        tgt = va + 8 + imm12
        if tgt in want:
            rd = (w >> 12) & 0xF
            hits[want[tgt]].append((va, rd))
    p += 4

for nm, lst in hits.items():
    print(f'\n{nm}: {len(lst)} GOT-load sites')
    for va, rd in lst[:12]:
        print(f'   0x{va:x}  r{rd}')

# disassemble around the first read site to confirm the call shape
if hits.get('read'):
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    va0 = hits['read'][0][0]
    off0 = OFF + (va0 - VA)
    print(f'\n--- context around 0x{va0:x} ---')
    for ins in md.disasm(data[off0 - 24:off0 + 48], va0 - 24):
        print(f'  0x{ins.address:x}: {ins.mnemonic:8s} {ins.op_str}')
