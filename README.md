# zhiwu — 植物大战僵尸2 失落之城高清版 逆向笔记

对 `com.popcap.pvz2cthd` 1.7.5（label「植物大战僵尸2失落之城高清版」，代码内包名实为 `com.popcap.pvz2cmhd`）的逆向分析记录与改包工具集。

目标机：无 root 的 Android 16 真机。全部手段只依赖 apktool 重打包 + native PLT stub 改写 + frida-gadget 运行时观测，不需要 root、不需要 Magisk、不需要 Xposed。

## 仓库里有什么

| 目录 | 内容 |
|---|---|
| `fact/` | 50 条已验证结论，每条四字段（`summary` / `confidence` / `detail` / `evidence`）。`v-` 可行、`x-` 封路、`q-` 存疑、`pending-` 待审。入口见 [`fact/INDEX.md`](fact/INDEX.md) |
| `tools/` | 63 个脚本：PLT stub patch、ARM32 PIE 交叉引用扫描、字符串提取、MaaFw 驱动、APK 条目替换、smali 开关补丁。逐个说明见 [`tools/README.md`](tools/README.md) |
| `tools/hook/` | native hook 的 C 源码（zig 交叉编译 ARM32） |
| `README-PORT.md` | 换机移植说明：工具链路径、打包耗时、一条命令重建 |

**不包含**：原版 APK、apktool 解包树、签名产物、游戏资源。这些都是 PopCap/EA 的版权内容，仓库里只留可读的结论与脚本；复现请自备合法获得的 APK，步骤见 `README-PORT.md`。

## 几条结论摘要

`fact/` 里最花时间才啃下来的几件事：

**`pp.dat` 存档完全解开**。2 字节头 + Rijndael-192 CBC（key = `MD5("com_popcap_pvz2_magento_product_2013_05_05")` 的 hex，IV = key[4:28]，ZeroPadding），密文取 `raw[2:]` 而非 `raw[2:-2]`——后者会截掉 24 字节让明文末尾的 `csir` 键断裂，这个坑排查了很久。明文是 RTON，货币字段 `g`/`c` 是定长 INT32、值 = 真实值 `<< 13`，可原地改 4 字节，往返自检与原文件逐字节一致。

**ARM32 PIE 的交叉引用怎么找**。按绝对地址搜 `.rodata` 引用必然 0 命中——ARM32 PIE 用 literal pool 存相对偏移，再 `add rX, pc, rX` 取址。改成 4 字节字直接匹配 ARM 编码就永不失步，`tools/xref_arm.py` 是这么写的。

**`DF_BIND_NOW` 让一半的 PLT patch 失效**。`libSrc.so` 带 `DF_BIND_NOW | DF_1_NOW`，GOT 加载即解析：凡是被**间接调用**的导入函数（`poll` 就是），改 `.plt` stub 一律无效；只有直接 `bl` 的（`usleep` / `nanosleep` / `connect`）改 stub 才生效。

**无 root 的 frida 路线**。把 frida-gadget 打进 `lib/armeabi/`，`TwApplication.onCreate` 里 `loadLibrary("gadget")`，config 用 `listen 127.0.0.1:27042` + `on_load:resume`，`adb forward` 之后 attach 名为 `Gadget` 的进程。这条路替代了在这个 ROM 上必失败的 `wrap.sh`。

**云端协议是纯文本**。`\x00\x00` + `名称|字段|字段|…` + `\n`，大端 uint16 长度前缀帧，明文 TCP 无 TLS。`0xf6f408` 是唯一发送入口，`0xfb288c` / `0xfb2940` 是按名字查表分发 `S2C_ICloud_*` 的 handler。

**商店打不开不是缺数据，是「在线」判定**。native 的网络状态唯一入口是 JNI `com/popcap/SexyAppFramework/AndroidHttpProxy.GetNetworkStatus()I`（方法名与类名在 `libSrc.so` 的 `.rodata` 0x1751ac8 / 0x1751b20，和 `CreateHttpTransaction` 等同一张 JNI 名称表）。把它改成恒返回 `0`（`NET_NOT_REACHABLE`）后，游戏走离线分支：不再请求已注销的 `cloud.pvz2android.popcap.com.cn`（启动那 35 ms 一次的事务重建风暴跟着消失），商店改用本地兜底商品表**正常打开**，金币三档 / 钻石四档都出，实测购买生效。之前两次「伪装断网」失败，是因为改的 `Diag_GetNetworkType()` 只是诊断日志方法，根本没碰到状态机。

**APK 内的假服务器（无 socket、无 adb reverse）**。在 `AndroidHttpTransaction.run()` 头部插一个 `fakeServe()`：开关文件存在时**永不联网**——有对应响应体就喂进去（三段回调 `FireReceivedResponse` / `FireReceivedData` / `FireTransactionComplete`），没有就回一个空成功。它跑在事务自己的线程上、只读一个小文件，不占端口、拔掉 USB 也能用、不会阻塞 GL 线程。两条硬规矩都是踩出来的：**不要用 `FireTransactionError`**（失败是业务层重发请求的扳机，一用就是 35 ms 一轮的重试风暴）；**不要给 `AndroidHttpTransaction` 新增任何字段**（smali 不校验字段存在性，`iput` 到不存在的字段照样编译签名，运行期抛 `NoSuchFieldError`——它是 `Error`，`catch Exception` 抓不住——构造函数整体失败，于是**一个 HTTP 事务都建不出来而且完全静默**）。

## 用法

工具链需要自备 JDK 21、adb、Python 3（脚本只用标准库）。路径和耗时见 [`README-PORT.md`](README-PORT.md)。

```powershell
# 改 PLT stub：按导入函数名把 stub 改成 mov r0,#0 ; bx lr
python tools/patch_plt.py <libSrc.so> usleep nanosleep

# 指定返回值
python tools/patch_plt_ret.py <libSrc.so> connect -1

# ARM32 交叉引用：给定 .rodata 地址，列出所有引用它的代码
python tools/xref_arm.py <libSrc.so> 0x17421e8

# 替换 APK 内任意条目并重签
python tools/replace_entry.py <apk> lib/armeabi/libSrc.so <new.so> <out.apk>
```

`fact/` 的写法约定见 [`fact/README.md`](fact/README.md)：一条结论一个文件，`detail` 必须按「触发条件 → 根因 → 正确做法 → 试过但不行」串成一段，失败路径也要写——不写的话下一次会原路重走。

## 免责

纯技术研究。所有分析针对本人设备上已安装的应用，不涉及服务器、不涉及他人账号、不用于分发。仓库不含任何游戏本体文件或第三方 SDK 凭证。引用的游戏、SDK 名称与商标归各自权利人所有。
