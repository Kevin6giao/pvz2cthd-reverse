import struct

b = open("libpvzhook.so","rb").read()
e_shoff = struct.unpack_from("<I", b, 0x20)[0]
e_shentsize = struct.unpack_from("<H", b, 0x2E)[0]
e_shnum = struct.unpack_from("<H", b, 0x30)[0]
e_shstrndx = struct.unpack_from("<H", b, 0x32)[0]
sh_str = e_shoff + e_shstrndx*e_shentsize
str_off = struct.unpack_from("<I", b, sh_str+0x10)[0]

secs = {}
for i in range(e_shnum):
    o = e_shoff + i*e_shentsize
    name, typ, flags, addr, off, size = struct.unpack_from("<IIIIII", b, o)
    nm = b[str_off+name:b.index(b"\0", str_off+name)].decode("latin1")
    secs[nm] = (addr, off, size, typ)

print("== .init_array ==")
a,o,sz,t = secs[".init_array"]
print(f"  addr={a:#x} off={o:#x} size={sz:#x}")
for k in range(0, sz, 4):
    v = struct.unpack_from("<I", b, o+k)[0]
    print(f"  [{k//4}] = {v:#010x}")

print("== .symtab entries pointing at ctor ==")
a,o,sz,t = secs[".symtab"]
st_a, st_o, st_sz, _ = secs[".strtab"]
for k in range(0, sz, 16):
    name, val, size_, info, other, shndx = struct.unpack_from("<IIIBBH", b, o+k)
    nm = b[st_o+name:b.index(b"\0", st_o+name)].decode("latin1")
    if "init" in nm or "ctor" in nm:
        print(f"  {nm:24s} value={val:#010x} size={size_}")

print("== .dynamic tags ==")
a,o,sz,t = secs[".dynamic"]
dynstr_a, dynstr_o, dynstr_sz, _ = secs[".dynstr"]
for k in range(0, sz, 8):
    tag, val = struct.unpack_from("<iI", b, o+k)
    if tag == 0: break
    if tag in (1, 12, 13, 25, 26, 27, 32):
        extra = ""
        if tag in (1,):
            extra = " " + b[dynstr_o+val:b.index(b"\0", dynstr_o+val)].decode("latin1")
        print(f"  tag={tag:3d} val={val:#010x}{extra}")
