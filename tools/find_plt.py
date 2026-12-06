"""Find the PLT stubs for chosen imported functions in libSrc.so.

ARM PLT layout: 12-byte stubs; stub[i] corresponds to .rel.plt[i].
Each stub ends with `ldr pc, [ip, #imm]` where ip resolves to the GOT slot from
the relocation entry, so we match on that instead of guessing offsets.
"""
import struct
import sys

import lief
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM

SO = sys.argv[1] if len(sys.argv) > 1 else r'dec175f\lib\armeabi\libSrc.so.bak'
WANT = ('usleep', 'nanosleep', 'sleep', 'poll')

b = lief.parse(SO)
data = open(SO, 'rb').read()

sym_by_idx = {s.value: s.name for s in b.dynamic_symbols}
rel_plt = next(s for s in b.sections if s.name == '.rel.plt')
plt = next(s for s in b.sections if s.name == '.plt')
print(f'.plt va=0x{plt.virtual_address:x} size=0x{plt.size:x}')
print(f'.rel.plt size=0x{rel_plt.size:x} entries={rel_plt.size // 8}')

# collect GOT slot address -> imported name
got_to_name = {}
for r in b.relocations:
    if r.type not in (lief.ELF.Relocation.TYPE.ARM_JUMP_SLOT,):
        continue
    # symbol is on the plan
    pass

# lief python: iterate pltgot_relocations
alters = {}
for r in b.pltgot_relocations:
    idx = r.symbol.value if r.has_symbol else None
    name = r.symbol.name if r.has_symbol else None
    if name:
        alters[r.address] = name

print('pltgot entries:', len(alters))
for addr, name in list(alters.items())[:5]:
    print(f'  got 0x{addr:x} -> {name}')

# disassemble the PLT and resolve each stub's target GOT slot
md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
md.detail = False
code = data[plt.file_offset:plt.file_offset + plt.size]
base = plt.virtual_address

stubs = []
for ins in md.disasm(code, base):
    if ins.mnemonic == 'ldr' and 'pc' in ins.op_str and '[ip' in ins.op_str:
        # imm in the [ip, #imm]! form
        try:
            imm = int(ins.op_str.split('#')[-1].rstrip(']!'), 0)
        except Exception:
            imm = None
        stubs.append((ins.address, imm, ins.op_str))

print(f'\nldr-pc stubs found: {len(stubs)}')
for addr, imm, txt in stubs[:5]:
    print(f'  0x{addr:x} imm={imm} {txt}')

# match: stub's computed ip+imm equals a GOT slot address
hits = []
for addr, imm, txt in stubs:
    if imm is None:
        continue
    # ip = align4(pc) + (imm & ~1); pc = addr of the add instruction
    add_addr = addr - 4
    ip = ((add_addr + 8) & ~3) + (imm & ~1) if imm < 0 else ((add_addr + 8) | 1) + (imm & ~1)
    for slot, name in alters.items():
        if name in WANT and abs((ip & ~1) - slot) < 4:
            hits.append((name, addr - 4, slot))
print('\nmatched stubs:')
for name, stub_va, slot in hits:
    print(f'  {name:10s} stub_va=0x{stub_va:x} got=0x{slot:x} file_off=0x{stub_va:x}')
