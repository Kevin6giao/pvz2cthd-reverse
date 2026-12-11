import pathlib
p = pathlib.Path("pvzhook.c")
s = p.read_text(encoding="utf-8")
old = 'static const char LOGPATH[] = "/data/data/com.popcap.pvz2cthd/files/hook.log";'
new = 'static const char LOGPATH[] = "/sdcard/Android/data/com.popcap.pvz2cthd/files/hook.log";'
assert old in s
p.write_text(s.replace(old, new), encoding="utf-8")
print("log path -> sdcard")
