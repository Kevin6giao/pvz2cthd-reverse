"""Step 4: validate BL scanning against a known-called import (connect/send),
then use the same relaxed matcher for read.

ARM32 BL/BLX-immediate: cond bits 31..28, 1011 in 27..24 => (w & 0x0F000000) == 0x0B000000
target = va + 8 + (signed imm24 << 2)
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
plt = next(s for s in b.sections if s.name == '.plt')
STUB0 = plt.virtual_address + 20
order = [r.symbol.name for r in b.pltgot_relocations]

targets = {}
for nm in ('connect', 'send', 'read', 'write', 'usleep', 'nanosleep'):
    if nm in order:
        targets[STUB0 + order.index(nm) * 12] = nm
print('stub map:', {hex(k): v for k, v in targets.items()})

found = {nm: [] for nm in targets.values()}
p = OFF
while p < END:
    w = struct.unpack_from('<I', data, p)[0]
    if (w & 0x0F000000) == 0x0B000000:
        imm = w & 0x00FFFFFF
        if imm & 0x800000:
            imm -= 0x1000000
        va = VA + (p - OFF)
        tgt = va + 8 + (imm << 2)
        if tgt in targets:
            found[targets[tgt]].append(va)
    p += 4

for nm, lst in found.items():
    print(f'\nBL -> {nm}: {len(lst)} sites')
    for v in lst[:10]:
        print(f'   0x{v:x}')

# context for the first read caller
if found.get('read'):
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    va0 = found['read'][0]
    off0 = OFF + (va0 - VA)
    print(f'\n--- context around first read caller 0x{va0:x} ---')
    for ins in md.disasm(data[off0 - 40:off0 + 60], va0 - 40):
        print(f'  0x{ins.address:x}: {ins.mnemonic:8s} {ins.op_str}')
