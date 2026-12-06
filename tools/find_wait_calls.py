"""Find all BL call sites to the pthread join/condwait PLT stubs."""
import struct

import lief

SO = r'backup\libSrc.so.original'
b = lief.parse(SO)
data = open(SO, 'rb').read()
text = next(s for s in b.sections if s.name == '.text')
VA, OFF, SIZE = text.virtual_address, text.file_offset, text.size
END = OFF + SIZE

TARGETS = {
    0x148580: 'pthread_join',
    0x147B60: 'pthread_cond_wait',
    0x147F68: 'pthread_cond_timedwait',
    0x147FA4: 'pthread_create',
    0x147B6C: 'pthread_exit',
}

found = {v: [] for v in TARGETS.values()}
p = OFF
while p < END:
    w = struct.unpack_from('<I', data, p)[0]
    if (w & 0x0F000000) == 0x0B000000:
        imm = w & 0x00FFFFFF
        if imm & 0x800000:
            imm -= 0x1000000
        va = VA + (p - OFF)
        tgt = va + 8 + (imm << 2)
        if tgt in TARGETS:
            found[TARGETS[tgt]].append(va)
    p += 4

for name, sites in found.items():
    print(f'\n{name}: {len(sites)} call site(s)')
    for s in sites[:15]:
        print(f'   0x{s:x}')
