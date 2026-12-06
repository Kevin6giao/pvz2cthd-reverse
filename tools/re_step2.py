"""Step 2: find code referencing the 60000.0f constant and every call to read().

ARM32:
  BL      : 0xEB......  target = insn_addr + 8 + (signed imm24 << 2)
  LDR lit : 0xE59F0000 | (Rd<<12) | imm12   addr = insn_addr + 8 + imm12
"""
import struct

import lief

SO = r'backup\libSrc.so.original'
b = lief.parse(SO)
data = open(SO, 'rb').read()
text = next(s for s in b.sections if s.name == '.text')
VA, OFF, SIZE = text.virtual_address, text.file_offset, text.size
END = OFF + SIZE

READ_STUB = 0x148460
CONST_60000 = [0x159eff8, 0x159effc]  # both hits reported earlier
CONST_30 = 0x15d58d0

bl_read = []
ldr_const = []

p = OFF
while p < END:
    w = struct.unpack_from('<I', data, p)[0]
    va = VA + (p - OFF)

    # BL
    if (w & 0xFF000000) == 0xEB000000:
        imm = w & 0x00FFFFFF
        if imm & 0x800000:
            imm -= 0x1000000
        tgt = va + 8 + (imm << 2)
        if tgt == READ_STUB:
            bl_read.append(va)

    # LDR (literal)
    elif (w & 0x0F7F0000) == 0x051F0000 or (w & 0xFF7F0000) == 0xE51F0000 or (w & 0x0F7F0000) == 0x051F0000:
        pass
    elif (w & 0xFF7F0000) in (0xE51F0000, 0xE59F0000):
        imm12 = w & 0xFFF
        rd = (w >> 12) & 0xF
        target = va + 8 + imm12
        if target in CONST_60000:
            ldr_const.append((va, rd, target, '60000.0f'))
        elif target == CONST_30:
            ldr_const.append((va, rd, target, '30.0f'))
    p += 4

print(f'BL -> read stub (0x{READ_STUB:x}): {len(bl_read)} call sites')
for v in bl_read[:40]:
    print(f'   0x{v:x}')

print(f'\nLDR literal -> 60000.0f / 30.0f: {len(ldr_const)} sites')
for v, rd, t, nm in ldr_const[:40]:
    print(f'   0x{v:x}  r{rd} <- 0x{t:x}  ({nm})')
