# zhiwu — 重建与移植说明

生成时间：2026-12-04 17:35 ｜ 来源机：Windows ｜ 原始路径：`<REPO>`

项目内容：植物大战僵尸2 失落之城高清版（`com.popcap.pvz2cthd` 1.7.5）反编译 / 改包 / native PLT patch。

> **仓库版说明**：这份文档原本是换机移植笔记，写于项目还在本地工作目录时。
> 开源仓库只含脚本与结论，下列目录**不在仓库里**，文中引用它们的地方按此理解：
> `apk175/`（原版 APK）、`dec175f/`（apktool 解包树）、`signed/`（签名产物）、
> `backup/`（so 备份与回滚材料）、`work/`（中间产物）。它们要么是 PopCap/EA 的版权内容，
> 要么是本机产物；复现请自备合法获得的 APK。文中给出的文件 hash 仍可作为校验原版二进制的参照。

---

## 一、解压到哪

解压后保持顶层目录名 `zhiwu`，放到**任意位置**都行，但推荐和原机一致：

```
<REPO>
```

原因：`fact/` 里的命令示例写的是 `<REPO>`，`tools/*.py` 里还有脚本硬编码了这个路径
（`batch_wait_sites.py`、`check_fact.py`）。放同名路径就不用改任何东西。

---

## 二、必须自备的依赖（仓库里没有）

仓库只放脚本和文档。两个 jar 因体积不入库（apktool 23 MB、uber-apk-signer 3 MB），按版本自行下载：

| 依赖 | 版本 | 用途 | 来源 |
|---|---|---|---|
| `tools/bin/apktool.jar` | 2.11.1 | 解包 / 回包 | https://github.com/iBotPeaches/Apktool/releases/tag/v2.11.1 |
| `tools/bin/uber-apk-signer.jar` | 1.3.0 | 签名（v1+v2+v3） | https://github.com/patrickfav/uber-apk-signer/releases/tag/v1.3.0 |
| JDK | 17 或 21 | 跑上面两个 jar | 任意发行版；不需要 apksigner |
| adb | platform-tools | 装机 / 拉文件 | Android SDK Platform Tools |
| Python | 3.8+ | `tools/*.py` | 脚本只用标准库，无第三方依赖 |
| 7-Zip | 任意 | 改 APK 条目 | 系统 `tar` 也能解 |

下好后放 `tools/bin/`，与下面命令里的路径一致。**版本别乱换**：apktool 2.11.1 能正确处理这个包的 `targetSdkVersion=12` 与 `apktool.yml`，换大版本可能改变回包行为；uber-apk-signer 1.3.0 内置的 `debug.keystore` 决定了签名证书，换版本会让证书变化、`adb install -r` 覆盖安装失败。

装好后**唯一要改的是命令里的这两个变量**：

```powershell
$java = "<新机的 java.exe 路径>"
$adb  = "<新机的 adb.exe 路径>"
```

---

## 三、签名身份：同一把钥匙，不用改、不用卸载

`uber-apk-signer.jar` 内置了 `debug.keystore`（jar 内条目，2023-02-16），每次签名时把它释放到
`%TEMP%\temp_*_debug.keystore` 再用。**钥匙跟着 jar 走，不跟机器走**，所以：

- 新机器重签出来的 APK 证书和原机器**完全一致** → `adb install -r` 覆盖安装，不用卸载、不丢存档、不丢 `/sdcard/Android/data/com.popcap.pvz2cthd`。
- 千万别在新机器上为了"签名不一致"去卸载重装——存档和外部资源都在那个 data 目录里，卸载就没了。

> 别把 `%TEMP%` 里那些 `temp_*_debug.keystore` 当宝贝，它们是临时释放的副本，删了无影响。

---

## 四、首跑验证（5 步，约 1 分钟）

```powershell
cd <解压后的 zhiwu>
$java = "<JDK>\bin\java.exe"
$adb  = "<ADB>"

# 0) 文件完整性与工具链自检（见第六节脚本，不含 java/adb 也能跑）
powershell -NoProfile -ExecutionPolicy Bypass -File .\verify-port.ps1

# 1) 从 dec175f 重新构建（约 23 s）
& $java -Xmx4g -jar tools\bin\apktool.jar b dec175f -o work\out.apk

# 2) 签名（约 13 s）
& $java -jar tools\bin\uber-apk-signer.jar -a work\out.apk -o signed

# 3) 手机连上（首次连接要在手机上点「允许 USB 调试」）
& $adb devices

# 4) 覆盖安装
& $adb install -r signed\out-aligned-debugSigned.apk
```

装完的预期表现（真机实测 2026-12-04）：约 15 s 起加载 → 约 35 s 出现「服务器通讯中」→ **约 65 s 转圈消失、菜单可用**。

---

## 五、当前基线（包里已带，拿来就能装）

| 文件 | SHA256 | 说明 |
|---|---|---|
| `signed\pvz_settimeout-aligned-debugSigned.apk` | `11b8ba24…861fd3` | **手机现在装的就是这一版**（已用设备上 `base.apk` 的 sha256 核对，完全一致） |
| `signed\pvz_fast-aligned-debugSigned.apk` | `c649f527…44a7cd` | 17:11 出的更新一版，尚未定论，回滚点 |
| `apk175\base.apk` | `2b68a71a…2014f` | 原始未改包，只读基线 |
| `dec175f\lib\armeabi\libSrc.so` | `f86f9df7…b609d` | **当前基线里真正在用的那份**（与上面两个签名包内的 so 逐字节一致，重建时直接用这个，别换） |
| `backup\libSrc.so.BASELINE-20261204-f86f9d.so` | 同上 `f86f9df7…` | 上一条的备份副本，方便单独替换/对比 |
| `backup\libSrc.so.original` | `a35d7a90…2014f` | 原始 24 MB native 库，零 patch |
| `backup\libSrc.so.connect-usleep-nanosleep-patched` | `ce249f3f…060e2` | 旧 conn 版用的 patch：connect 返回 **-1**；与当前基线只差 1 字节（`0x147bb6`），**不是**现在用的那份 |

基线 so 的 patch 实况（对原始 so 只有 4 处 12 字节改动，全在 `.plt`，证据见 `fact\v-pvz2-baseline-libsrc-stub-state.md`）：

| stub | 导入符号 | 改成 | 效果 |
|---|---|---|---|
| `0x147914` | `usleep` | `mov r0,#0; bx lr` | 秒返回，不睡 |
| `0x147bb4` | `connect` | `mov r0,#0; bx lr` | **返回 0（成功）**，旧 conn 版这里是 -1 |
| `0x147f68` | `pthread_cond_timedwait` | `mov r0,#0x6e` | 110 = ETIMEDOUT，条件等待立即超时 |
| `0x1484f0` | `nanosleep` | `mov r0,#0; bx lr` | 秒返回 |

一条命令回滚到当前基线：

```powershell
& $adb install -r "signed\pvz_settimeout-aligned-debugSigned.apk"
```

---

## 六、包里有什么

```
zhiwu/
├─ AGENTS.md              项目约定（先读这个）
├─ fact/                  事实库：v-可行 / x-封路 / q-存疑，INDEX.md 是入口
├─ re/                    Ghidra 导出与函数分析 JSON（libSrc.so 逆向证据）
├─ dec175f/               apktool 解包树 = 当前工作副本（改这里再 apktool b）
│   ├─ smali/ smali_classes2/  ~4900 个 smali
│   ├─ lib/               12 个 .so（355 MB，含改过的 libSrc.so）
│   ├─ assets/ res/ build/ original/
│   └─ AndroidManifest.xml apktool.yml
├─ apk175/base.apk        原始未改 APK（只读基线）
├─ signed/                当前基线 + 回滚点（各含 .idsig）
├─ backup/                patch 脚本 + 原始/基线/旧版 so + 回滚说明
│   ├─ libSrc.so.BASELINE-20261204-f86f9d.so   当前基线在用的 so（= dec175f/lib/armeabi/libSrc.so）
│   ├─ patch_plt.py       python patch_plt.py <so> usleep nanosleep
│   ├─ patch_plt_ret.py   python patch_plt_ret.py <so> connect -1
│   ├─ replace_entry.py   替换 APK 内任意条目（15 s 一轮，不用 apktool b）
│   └─ swap_lib.py        专替换 lib/armeabi/libpvzfast.so
├─ tools/                 一次性/可复用脚本 + bin/apktool.jar + bin/uber-apk-signer.jar
├─ crash_1.7.5.txt        启动崩溃栈证据
├─ manifest_175.xml       原始 manifest 解出来的明文（和 dec175f 对比用）
└─ verify-port.ps1        完整性 + 工具链自检
```

## 七、**没**打包的东西（原机还在，需要再拷）

| 原机路径 | 体积 | 为什么没带 |
|---|---|---|
| 根目录 15 个 `pvz_*.apk` / `pvz175_*.apk` | 2.47 GB | 历史实验中间产物，都能从 `dec175f` 重建 |
| `signed/` 另外 13 个 APK | 2.80 GB | 同上，只留最新两版 |
| `backup/pvz_conn-GOOD-20261204.apk`、`pvz_plt-GOOD-20261204.apk` | 416 MB | 更早的回滚基线（85 s 版），已被当前基线取代 |
| `backup/libSrc.so.{connect-only,usleep-nanosleep-patched,usleep-nanosleep-connect-patched,sem-patched-BAD-cpuburn}` | 97 MB | `patch_plt.py` 一条命令就能重现；`sem-patched-BAD` 是有害废案（CPU 265% 忙等），别带 |
| `work/` | 804 MB | 临时解包产物（`work\dev\*.rsb.smf` 是改过的外部资源，重做方法见 `fact/v-pvz2-external-resources-editable.md`） |
| `shots/` | 179 MB | 97 张过程截图，只是证据留存 |
| `.playwright-cli/` | 2.1 MB | 本机浏览器会话状态 |

真要全量带走，在原机上直接：

```powershell
robocopy <REPO> <目标>\zhiwu /E /R:1 /W:1
```

---

## 八、换机后第一件事

1. 读 `AGENTS.md`
2. 读 `fact/INDEX.md`，**先看「已失效 / 别再试」那一节**，别重走死路
3. 核对 `libSrc.so` 的 stub 状态，对照 `fact/v-pvz2-baseline-libsrc-stub-state.md`（`backup/` 不在仓库里，状态以该结论为准）
