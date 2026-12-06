"""Step 1: is libSrc.so packed? Disassemble .text head and scan 60s-ish constants."""
import struct

import lief
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM

SO = r'dec175f\lib\armeabi\libSrc.so.orig_for_re' if False else r'backup\libSrc.so.original'
b = lief.parse(SO)
data = open(SO, 'rb').read()

text = next(s for s in b.sections if s.name == '.text')
print(f'.text va=0x{text.virtual_address:x} size=0x{text.size:x} off=0x{text.file_offset:x}')

# 1) disassemble the first 160 bytes of .text
md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
start = text.file_offset
chunk = data[start:start + 160]
print('\n--- .text head (first 20 insns) ---')
n = 0
for ins in md.disasm(chunk, text.virtual_address):
    print(f'  0x{ins.address:x}: {ins.mnemonic:8s} {ins.op_str}')
    n += 1
    if n >= 20:
        break

# 2) scan for 60s constants
print('\n--- 60s-ish constants in .text ---')
cands = {
    'int 60 (0x3c)': None,
    'int 60000 (0xea60)': struct.pack('<I', 60000),
    'int 600000 (0x927c0)': struct.pack('<I', 600000),
    'float 60.0f': struct.pack('<f', 60.0),
    'float 60000.0f': struct.pack('<f', 60000.0),
    'float 30.0f': struct.pack('<f', 30.0),
    'float 0.5f': struct.pack('<f', 0.5),
}
for name, pat in cands.items():
    if pat is None:
        continue
    hits = []
    i = text.file_offset
    end = text.file_offset + text.size
    while True:
        i = data.find(pat, i, end)
        if i < 0:
            break
        hits.append(i)
        i += 1
        if len(hits) > 200:
            break
    print(f'{name:22s} hits={len(hits):4d}  first_va=' +
          (f'0x{text.virtual_address + (hits[0]-text.file_offset):x}' if hits else '-'))

# 3) how many call sites reference the read PLT stub?
print('\n--- PLT stub addresses of interest ---')
order = [r.symbol.name for r in b.pltgot_relocations]
plt = next(s for s in b.sections if s.name == '.plt')
STUB0 = plt.virtual_address + 20
for nm in ('read', 'write', 'send', 'connect'):
    if nm in order:
        i = order.index(nm)
        print(f'  {nm:8s} plt_stub=0x{STUB0 + i*12:x}')
