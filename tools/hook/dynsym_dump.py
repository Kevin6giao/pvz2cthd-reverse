import struct
b = open(r"libpvzhook.so","rb").read()
e_shoff = struct.unpack_from("<I", b, 0x20)[0]
e_shentsize = struct.unpack_from("<H", b, 0x2E)[0]
e_shnum = struct.unpack_from("<H", b, 0x30)[0]
e_shstrndx = struct.unpack_from("<H", b, 0x32)[0]
sh_str = e_shoff + e_shstrndx*e_shentsize
str_off = struct.unpack_from("<I", b, sh_str+0x10)[0]
dynsym = dynstr = None; size = 0
for i in range(e_shnum):
    o = e_shoff + i*e_shentsize
    name = struct.unpack_from("<I", b, o)[0]
    nm = b[str_off+name:b.index(b"\0", str_off+name)].decode("latin1")
    if nm == ".dynsym":
        dynsym = struct.unpack_from("<I", b, o+0x10)[0]; size = struct.unpack_from("<I", b, o+0x14)[0]
    if nm == ".dynstr": dynstr = struct.unpack_from("<I", b, o+0x10)[0]
for i in range(1, size//16):
    o = dynsym + i*16
    st_name, st_value, st_size, st_info, st_other, st_shndx = struct.unpack_from("<IIIBBH", b, o)
    nm = b[dynstr+st_name:b.index(b"\0", dynstr+st_name)].decode("latin1") if st_name else ""
    if nm:
        print(f"  {nm:20s} shndx={st_shndx} bind={st_info>>4} type={st_info&0xf} value={st_value:#x}")
