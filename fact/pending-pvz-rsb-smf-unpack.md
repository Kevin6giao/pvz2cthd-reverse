---
summary: PVZ2 的 `assets/*.rsb.smf` 是「8 字节头 + zlib」，`zlib.decompress(data[8:])` 直接得到明文；字符串表是 `[KEY]\n值\n\n` 纯文本，所以找界面文案/资源键不用 Ghidra 也不用抓包。
confidence: observed
detail: 触发条件：需要在 PopCap 系（PVZ2 一类）APK 里定位某个界面文字的键名，或确认某段文案属于哪个资源包。做法：`assets/<name>.rsb.smf` 的前 8 字节是 `d4feadde` + 4 字节，从偏移 8 开始是标准 zlib 流，`zlib.decompress(z.read(n)[8:])` 即可解出（实测 `init.rsb.smf` 9.2MB、`kongfu.rsb.smf` 2.7MB、`dynamic.rsb.smf` 9.2MB→6.4MB 都成立）；解出的内容里字符串表是纯文本 `[KEY]\n中文值\n\n`，直接 `bytes.find()` 就能定位并读懂上下文。配套经验：`*.rsb.tag.smf` 有的只是 34 字节的目录索引、有的干脆 0 字节（该包没有对应资源），别拿它当数据源；`LuaScripts.rsb.tag.smf` 在本机这版是 0 字节，说明编译进去时没带 Lua 脚本。试过但不行：① 在 `resources.arsc` / `classes.dex` / 全部 `.so` 里搜界面中文（如「服务器通讯中」）——全部 0 命中，因为它只在压缩的资源包里；② 在 0 字节的 `LuaScripts.rsb.tag.smf` 上尝试解压。
evidence: $ python -c "import zipfile,zlib;z=zipfile.ZipFile('apk175/base.apk');d=z.read('assets/dynamic.rsb.smf');print(len(d), d[:8].hex());o=zlib.decompress(d[8:]);print(len(o))" → 9217163 d4feadde00006b01 / 6389760；$ 同法解 init.rsb.smf / kongfu.rsb.smf 均成功；$ 解开内容偏移 0x819c3 附近明文含 `[NET_CONNECTING]` `服务器通讯中...` `[DIALOG_WAITING_OVERTIME]` `等待超时`
---
