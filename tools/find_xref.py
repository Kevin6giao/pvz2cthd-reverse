"""Find pointer slots (u32 LE) that hold the address of our target strings, then
locate the code that loads those slots."""
import struct

SO = r'dec175f\lib\armeabi\libSrc.so'
data = open(SO, 'rb').read()

TARGETS = {
    'SetTimeout': 0x1751C30,
    'S2C_ICloud_LoginResult': 0x17421E8,
    'index.php': 0x1715708,
    'HttpTransactionComplete': 0x1751F80,
}

TEXT_LO, TEXT_HI = 0x148818, 0x148818 + 0x1499960


def find_u32(val):
    pat = struct.pack('<I', val)
    out = []
    i = data.find(pat)
    while i >= 0:
        out.append(i)
        i = data.find(pat, i + 1)
        if len(out) > 200:
            break
    return out


def region(off):
    if TEXT_LO <= off < TEXT_HI:
        return 'text'
    if 0x17873F0 <= off < 0x17873F0 + 0x9A158:
        return 'data.rel.ro'
    if 0x182166C <= off < 0x182166C + 0x1994:
        return 'got'
    if 0x1782130 <= off < 0x1782130 + 0x2CEC:
        return 'data.rel.ro.local'
    if 0x1823000 <= off < 0x1823000 + 0xCFE0:
        return 'data'
    if 0x16B5E40 <= off < 0x16B5E40 + 0xCB4F0:
        return 'rodata'
    return 'other@0x%x' % off


for name, va in TARGETS.items():
    slots = find_u32(va)
    print(f'\n=== {name} va=0x{va:x} -> {len(slots)} pointer slots')
    for s in slots[:12]:
        print(f'   slot 0x{s:x} [{region(s)}]')
