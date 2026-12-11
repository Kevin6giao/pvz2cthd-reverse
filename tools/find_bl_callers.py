"""Find who consumes the reply queue: every `bl <ProcessMsg 0xF97354>` site and its
enclosing function (prologue STMDB sp!,{...,lr}), plus every `bl 0x1328CB8` enqueue site."""
import struct

SO = r"D:\hermes\zhiwu\dec175f\lib\armeabi\libSrc.so"
TEXT_VA = 0x148818
TEXT_SIZE = 0x1499960

blob = open(SO, "rb").read()
text = blob[TEXT_VA:TEXT_VA + TEXT_SIZE]
n = len(text) // 4
words = struct.unpack_from("<%dI" % n, text, 0)

def heads(target):
    out = []
    for i, w in enumerate(words):
        if (w >> 24) != 0xEB:
            continue
        pc = TEXT_VA + i * 4 + 8
        imm = w & 0xFFFFFF
        if imm & 0x800000:
            imm -= 0x1000000
        if pc + imm * 4 == target:
            out.append(TEXT_VA + i * 4)
    return out

def func_head(va):
    i = (va - TEXT_VA) // 4
    while i > 0:
        w = words[i]
        if (w & 0xFFFF4000) == 0xE92D4000:
            return TEXT_VA + i * 4
        i -= 1
    return None

for name, tgt in (("ProcessMsg 0xF97354", 0xF97354), ("enqueue 0x1328CB8", 0x1328CB8)):
    sites = heads(tgt)
    print("== %s : %d site(s)" % (name, len(sites)))
    for s in sites:
        fh = func_head(s)
        print("   site %#x -> func %s" % (s, hex(fh) if fh else "?"))
