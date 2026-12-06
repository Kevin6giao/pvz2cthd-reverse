"""Locate key strings in libSrc.so and find code that references them."""
import struct

import lief

SO = r'dec175f\lib\armeabi\libSrc.so'
b = lief.parse(SO)

targets = [b'cloud.pvz2android.popcap.com.cn', b'SetTimeout', b'S2C_ICloud_LoginResult',
           b'index.php', b'HttpTransactionComplete']

data = open(SO, 'rb').read()
rodata = next(s for s in b.sections if s.name == '.rodata')
print('rodata va=0x%x off=0x%x size=0x%x' % (rodata.virtual_address, rodata.file_offset, rodata.size))

for t in targets:
    idx = data.find(t)
    if idx < 0:
        print(f'{t!r}: NOT FOUND')
        continue
    # map file offset -> va by scanning segments
    va = None
    for seg in b.segments:
        if seg.file_offset <= idx < seg.file_offset + seg.physical_size:
            va = seg.virtual_address + (idx - seg.file_offset)
            break
    print(f'{t!r}: file_off=0x{idx:x} va=0x{va:x}' if va else f'{t!r}: off 0x{idx:x} unmapped')

# relocations that point into rodata
print('\n--- relocations into .rodata (first 40) ---')
lo, hi = rodata.virtual_address, rodata.virtual_address + rodata.size
cnt = 0
for r in b.relocations:
    v = r.address
    # for REL, addend lives at target; for RELA it is explicit
    if r.addend and lo <= r.addend < hi:
        print(f'  reloc @0x{r.address:x} type={r.type} addend=0x{r.addend:x}')
        cnt += 1
        if cnt >= 40:
            break
print('shown', cnt)
