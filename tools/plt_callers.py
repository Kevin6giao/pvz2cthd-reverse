"""Map libSrc.so's PLT stubs to their imported names, then find callers and the
enclosing function of each call site.

The stub layout is fixed for ARM: .plt[0] is a 20-byte header, then 12-byte stubs
in the same order as the JUMP_SLOT relocations. tools/patch_plt.py relies on the
same fact, so a stub VA printed here is directly usable with that patcher.

Function boundaries come from a backwards prologue scan (STMDB sp!, {…lr} =
0xE92D4xxx with bit 14 set), because the binary is stripped and the built-in
engine's function list stops at its 50000-function cap.

Usage
  python tools/plt_callers.py <so> [import-name ...]
  python tools/plt_callers.py dec175f/lib/armeabi/libSrc.so connect read socket
"""
import struct
import sys

import lief

ARM_PUSH_LR_MASK = 0xFFFF4000
ARM_PUSH_LR = 0xE92D4000


def main():
    so = sys.argv[1]
    want = sys.argv[2:] or ['connect', 'read', 'write', 'socket', 'send', 'writev',
                            'select', 'recv', 'recvfrom', 'sendto', 'close', 'shutdown',
                            'gethostbyname', 'getaddrinfo', 'usleep', 'nanosleep']

    data = open(so, 'rb').read()
    b = lief.parse(so)

    segs = []
    for s in b.segments:
        if s.physical_size:
            segs.append((s.virtual_address, s.virtual_address + s.physical_size, s.file_offset))

    def va2off(va):
        for va0, va1, fo in segs:
            if va0 <= va < va1:
                return fo + (va - va0)
        return None

    plt = next((s for s in b.sections if s.name == '.plt'), None)
    if plt is None:
        sys.exit('no .plt')
    text = next((s for s in b.sections if s.name == '.text'), None)

    order = [r.symbol.name for r in b.pltgot_relocations]
    stub0 = plt.virtual_address + 20
    stub_of = {name: stub0 + i * 12 for i, name in enumerate(order)}
    print(f'.plt va=0x{plt.virtual_address:x}  stubs={len(order)}')
    print(f'stub[i] = 0x{stub0:x} + i*12')

    # ---- scan .text once: every BL target ------------------------------------
    bl = {}
    off = va2off(text.virtual_address)
    end = off + text.size
    for i in range(off, end - 3, 4):
        w = struct.unpack_from('<I', data, i)[0]
        if (w >> 25) & 0x07 == 0b101 and (w >> 28) & 0xF != 0xF:
            imm = w & 0xFFFFFF
            if imm & 0x800000:
                imm -= 1 << 24
            target = text.virtual_address + (i - off) + 8 + imm * 4
            bl.setdefault(target, []).append(text.virtual_address + (i - off))
    print(f'bl targets = {len(bl)}')

    # ---- prologue index ------------------------------------------------------
    prologues = []
    for i in range(off, end - 3, 4):
        w = struct.unpack_from('<I', data, i)[0]
        if w & ARM_PUSH_LR_MASK == ARM_PUSH_LR:
            prologues.append(text.virtual_address + (i - off))
    prologues.sort()
    print(f'prologues (push {{…,lr}}) = {len(prologues)}')

    def enclosing(va):
        lo, hi = 0, len(prologues) - 1
        best = None
        while lo <= hi:
            mid = (lo + hi) // 2
            if prologues[mid] <= va:
                best = prologues[mid]
                lo = mid + 1
            else:
                hi = mid - 1
        return best

    # ---- report --------------------------------------------------------------
    for name in want:
        stub = stub_of.get(name)
        if stub is None:
            print(f'\n=== {name}: not imported ===')
            continue
        sites = bl.get(stub, [])
        print(f'\n=== {name}  (PLT stub 0x{stub:x}) ===')
        if not sites:
            print('  no direct bl — called indirectly (ldr + blx through the GOT)')
            continue
        print(f'  {len(sites)} call site(s)')
        seen = {}
        for va in sites:
            f = enclosing(va)
            seen.setdefault(f, []).append(va)
        for f, vas in sorted(seen.items(), key=lambda kv: -len(kv[1])):
            print(f'  function 0x{f:x}  ({len(vas)} call site(s))')
            for va in sorted(vas)[:8]:
                print(f'      bl @ 0x{va:x}')


if __name__ == '__main__':
    main()
