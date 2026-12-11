import struct
b = open(r"libpvzhook.so","rb").read()
e_shoff = struct.unpack_from("<I", b, 0x20)[0]
e_shentsize = struct.unpack_from("<H", b, 0x2E)[0]
e_shnum = struct.unpack_from("<H", b, 0x30)[0]
e_shstrndx = struct.unpack_from("<H", b, 0x32)[0]
sh_str = e_shoff + e_shstrndx*e_shentsize
str_off = struct.unpack_from("<I", b, sh_str+0x10)[0]
dynsym = dynstr = None
for i in range(e_shnum):
    o = e_shoff + i*e_shentsize
    name = struct.unpack_from("<I", b, o)[0]
    nm = b[str_off+name:b.index(b"\0", str_off+name)].decode("latin1")
    if nm == ".dynsym": dynsym = struct.unpack_from("<I", b, o+0x10)[0]; size = struct.unpack_from("<I", b, o+0x14)[0]
    if nm == ".dynstr": dynstr = struct.unpack_from("<I", b, o+0x10)[0]
und = []
for i in range(1, (size or 0)//16):
    o = dynsym + i*16
    st_name = struct.unpack_from("<I", b, o)[0]
    st_shndx = struct.unpack_from("<H", b, o+14)[0]
    if st_shndx == 0 and st_name:
        und.append(b[dynstr+st_name:b.index(b"\0", dynstr+st_name)].decode("latin1"))
print("UND symbols:", und if und else "none")
