#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Patch libSrc.so: make ProcessMsg store the $.e string into NetWorkMsg.msg.

At 0xF9760C the original is `sub r2, fp, #0x34` right after the $.e lookup.
We redirect it to a code cave that does:
    str r0, [r4, #0x1cc]      ; NetWorkMsg.msg = the $.e char*
    sub r2, fp, #0x34         ; original instruction
    b   0xF97610              ; resume
"""
import struct
import sys

import os
SRC = os.environ.get("SRC_SO", r"backup\libSrc.so.original")
DST = os.environ.get("DST_SO", r"work\libSrc.patched.so")

PATCH_VA = 0xF9760C
RESUME_VA = 0xF97610


def phdrs(b):
    assert b[:4] == b"\x7fELF", "not an ELF"
    e_phoff = struct.unpack_from("<I", b, 0x1C)[0]
    e_phentsize = struct.unpack_from("<H", b, 0x2A)[0]
    e_phnum = struct.unpack_from("<H", b, 0x2C)[0]
    out = []
    for i in range(e_phnum):
        o = e_phoff + i * e_phentsize
        p_type, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_flags, p_align = struct.unpack_from("<8I", b, o)
        out.append(dict(type=p_type, off=p_offset, va=p_vaddr, filesz=p_filesz, flags=p_flags))
    return out


def exec_ranges(b):
    """Restrict to the real .text section: earlier zero runs live in .dynstr/.hash."""
    e_shoff = struct.unpack_from("<I", b, 0x20)[0]
    e_shentsize = struct.unpack_from("<H", b, 0x2E)[0]
    e_shnum = struct.unpack_from("<H", b, 0x30)[0]
    e_shstrndx = struct.unpack_from("<H", b, 0x32)[0]
    sh_str = e_shoff + e_shstrndx * e_shentsize
    str_off = struct.unpack_from("<I", b, sh_str + 0x10)[0]
    for i in range(e_shnum):
        o = e_shoff + i * e_shentsize
        name, typ, flags, addr, off, size = struct.unpack_from("<IIIIII", b, o)
        nm = b[str_off + name:b.index(b"\0", str_off + name)].decode("latin1")
        if nm == ".text":
            return [(addr, addr + size)]
    raise SystemExit(".text not found")


def find_cave(b, ranges, need=12):
    for va_start, va_end in ranges:
        i = va_start
        while i < va_end - need:
            if b[i] == 0:
                j = i
                while j < va_end and b[j] == 0:
                    j += 1
                if j - i >= need:
                    return i, j - i
                i = j
            else:
                i += 1
    return None, 0


def enc_str(rn, rd, imm):
    assert 0 <= imm <= 0xFFF
    return 0xE5800000 | (rn << 16) | (rd << 12) | imm


def enc_b(pc, target):
    off = (target - (pc + 8)) >> 2
    assert -0x800000 <= off <= 0x7FFFFF
    return 0xEA000000 | (off & 0xFFFFFF)


def main():
    b = bytearray(open(SRC, "rb").read())
    ranges = exec_ranges(b)
    print("exec ranges:", [(hex(a), hex(c)) for a, c in ranges])

    cave, size = find_cave(b, ranges, 12)
    if cave is None:
        print("[!] no code cave found")
        sys.exit(2)
    print(f"code cave @ {cave:#x} size {size}")

    orig = struct.unpack_from("<I", b, PATCH_VA)[0]
    print(f"orig @ {PATCH_VA:#x} = {orig:#010x}")

    stub = [
        enc_str(4, 0, 0x1CC),            # str r0, [r4, #0x1cc]
        0xE24B2034,                      # sub r2, fp, #0x34
        enc_b(cave + 8, RESUME_VA),      # b 0xF97610
    ]
    for i, w in enumerate(stub):
        struct.pack_into("<I", b, cave + i * 4, w)
    print("stub:", [hex(w) for w in stub])

    struct.pack_into("<I", b, PATCH_VA, enc_b(PATCH_VA, cave))
    print(f"patched {PATCH_VA:#x} -> b {cave:#x}  ({struct.unpack_from('<I', b, PATCH_VA)[0]:#010x})")

    # --- signature check bypass ---
    # 0xF936D4: beq 0xF938A0  ->  b 0xF938A0   (always compare contents)
    SIG_LEN = 0xF936D4
    len_branch = 0xEA000000 | (((0xF938A0 - (SIG_LEN + 8)) >> 2) & 0xFFFFFF)
    struct.pack_into("<I", b, SIG_LEN, len_branch)
    print(f"patched {SIG_LEN:#x} -> b 0xF938A0 ({len_branch:#010x})")

    # 0xF938B4: bne 0xF936D8  ->  nop         (ignore mismatch)
    SIG_CMP = 0xF938B4
    struct.pack_into("<I", b, SIG_CMP, 0xE1A00000)
    print(f"patched {SIG_CMP:#x} -> nop")

    open(DST, "wb").write(b)
    print("wrote", DST, len(b))


if __name__ == "__main__":
    main()
