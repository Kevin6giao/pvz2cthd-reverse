"""Proper ARM32 PIE xref (B form) for a global data address: every `ldr rX,[pc,#imm]`
whose pool word, combined with a following `add rX,pc,rX`, resolves to the target."""
import struct
import sys

SO = r"D:\hermes\zhiwu\dec175f\lib\armeabi\libSrc.so"
TEXT_VA = 0x148818
TEXT_SIZE = 0x1499960

blob = open(SO, "rb").read()
text = blob[TEXT_VA:TEXT_VA + TEXT_SIZE]
n = len(text) // 4
words = struct.unpack_from("<%dI" % n, text, 0)

target = int(sys.argv[1], 0)
hits = []
for i, w in enumerate(words):
    if (w & 0x0F7F0000) != 0x051F0000:
        continue
    rd = (w >> 12) & 0xF
    imm = w & 0xFFF
    ldr_va = TEXT_VA + i * 4
    pool_va = ldr_va + 8 + imm
    pi = (pool_va - TEXT_VA) // 4
    if pi < 0 or pi >= n:
        continue
    v = words[pi]
    signed = v - (1 << 32) if v & 0x80000000 else v
    for k in range(1, 9):
        j = i + k
        if j >= n:
            break
        a = words[j]
        if (a & 0x0FEFF000) == 0x008F0000 and ((a >> 16) & 0xF) == 0xF and ((a >> 12) & 0xF) == rd:
            add_va = TEXT_VA + j * 4
            if add_va + 8 + signed == target:
                hits.append(ldr_va)
            break


def func_head(va):
    i = (va - TEXT_VA) // 4
    while i > 0:
        if (words[i] & 0xFFFF4000) == 0xE92D4000:
            return TEXT_VA + i * 4
        i -= 1
    return None


print("target %#x -> %d site(s)" % (target, len(hits)))
for h in hits[:20]:
    print("   site %#x -> func %s" % (h, hex(func_head(h)) if func_head(h) else "?"))
