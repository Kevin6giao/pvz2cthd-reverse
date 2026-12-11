# tools/ — 脚本索引

57 个脚本，全部只用 Python 标准库（`dump_class.py` 需要 androguard，见下），面向 `com.popcap.pvz2cthd` 1.7.5 的 `libSrc.so`（ARM32 PIE）与 apktool 解包树。

前提：把 `libSrc.so` 和解包树放回 `dec175f/`、`apk175/`（这两个目录不进仓库，见根目录 `README-PORT.md`）。

> **先看 `fact/` 的 `x-` 条目**。下面标注「废案」的脚本对应的方案已被实测推翻，留着是为了让失败路径有据可查——直接跑会白花时间，原因写在对应的 `fact/x-*.md` 里。

## PLT stub 改写（native patch 主线）

| 脚本 | 作用 |
|---|---|
| `find_plt.py` | 找出指定导入函数的 PLT stub 地址 |
| `plt_callers.py` | 把 PLT stub 映射回导入名，再找调用点与所在函数 |
| `patch_plt.py` | 按导入名把 stub 改成 `mov r0,#0 ; bx lr`（只对直接 `bl` 的有效） |
| `patch_plt_ret.py` | 按导入名把 stub 改成返回指定常量 |

只有被**直接 `bl`** 调用的导入函数改 stub 才生效；`libSrc.so` 带 `DF_BIND_NOW`，被间接调用的（如 `poll`）走 GOT 已解析地址，改 stub 无效。见 `fact/x-pvz2-bindnow-plt-stub-dead-end.md`。

## 运行时 GOT 改写 side-car（`hook/` 目录，真机可用）

进程内改**别的模块**的 `R_ARM_JUMP_SLOT`（不是改文件里的 `.plt`），零 UND 符号、纯 `svc #0`，装进 APK 的 `lib/armeabi/libpvzfast.so` 由 `TwApplication.onCreate` 加载。已实测抓住 `System.load(libSrc.so)`、hook 上 `StartRequest`，并**在进程内自己回包**（不再需要 frida），见 `fact/v-pvz2-plt-hook-android-dlopen-ext.md` 与 `fact/v-pvz2-inprocess-responder.md`。

| 文件 | 作用 |
|---|---|
| `hook/pvzdl.c` | side-car 源码：maps 范围表 + 内存 ELF32 解析 + `android_dlopen_ext` GOT 改写 + `StartRequest(0xF798EC)` inline hook + **进程内离线应答**（自拼 DSCP 帧调 `libSrc+0xF79EE0`，文件开关 `files/pvz_ok_<req>` / `files/pvz_pay_<req>`） |
| `hook/build_pvzdl.ps1` | `zig cc -target arm-linux-androideabi -shared -nostdlib -O2 -marm` 编译，再跑 `verify_so.py` |
| `hook/verify_so.py` | 静态验收：ELF32/EM_ARM/DYN、**零 UND 符号**、`.init_array` 只一条、打印每个函数的 ARM/Thumb 状态 |
| `hook/install_pvzdl.ps1` | `swap_lib.py` 换 so → `uber-apk-signer` → `install -r` → 起游戏 → dump `files/pvzhook.log` |
| `hook/pvzfast.c` / `hook/pvzhook.c` / `hook/libpvzfast.so` | 旧版（dlsym 版从未加载成功过；maps 版卡在时机），留作失败路径 |

## frida 运行时通道（真机建登录态 + 进程内观测）

前提：`adb forward tcp:27042 tcp:27042`，游戏里已装 frida gadget。**应答必须由非 native 线程投递**——`ProcessMsg` 从 native 线程调只进函数不派发。完整配方见 `fact/v-pvz2-frida-responder-login.md`。

| 脚本 | 作用 |
|---|---|
| `frida_responder.py` | **假服务器**：hook `StartRequest(0xF798EC)` 读 req 名 → JS 线程构造 DSCP 帧 → 直调 `ProcessMsg(base+0xF97354)`；统计每 5 s 写 `work/resp_stats.json`。配「纯在线 smali + 空 side-car」实测能进地图 |
| `frida_watch_exit.py` | 同上 + hook `exit/_exit/abort/kill/pthread_exit/raise` 与 `syscall(94|248)`，谁被调都打 backtrace（用于确认某操作是不是 native `exit()`） |
| `frida_inject_login.py` | 一次性注入 `{i:"V202",r:0,e:<15 字段 JSON>}`，让 `OnICloudRequstLogin(0xF93448)` 以 `erro=0` 触发。登录态写入 `filesNo_Backup/networkcache.dat`，成功一次后不用再注 |
| `frida_proc_dump.py` | dump `m_pNetWorkMsgProc`（`*(gNetworkMgr+8)`）的字段，找它的 dispatch 表（`+0x2c`/`+0x4c`/`+0x64` 是条目数，初始化完成后才出现） |
| `frida_refs_near.py` | 在指定表地址附近找指向某个字符串的槽，用来从 req 名反查 handler |
| `frida_thread_dump.py` | dump 一个 futex 地址周围 0x80 字节 + 全部线程 backtrace（查卡死用） |

关键坐标（相对 `libSrc.so` base）：`gNetworkMgr = +0x18A2174`（`+0x8` 是 `m_pNetWorkMsgProc`）、`ProcessMsg = +0xF97354`（vtable 槽 `+0x18039E4`，索引 3）、`StartRequest = +0xF798EC`、`OnICloudRequstLogin = +0xF93448`。

## ARM32 交叉引用与反汇编

| 脚本 | 作用 |
|---|---|
| `xref_arm.py` | 按 literal pool 相对偏移找 `.rodata` 引用（按绝对地址搜必然 0 命中） |
| `xref_b.py` | **B 形式 PIE xref 的正确写法**：`ldr rX,[pc,#imm]` → 池字，配紧随的 `add rX,pc,rX`，目标 = add 地址 + 8 + 池值。找全局数据对象的引用只能用它（`xref_arm.py` 会 0 命中） |
| `find_bl_callers.py` | 列某个 VA 的全部 `bl` 调用点及其所属函数（扫 `0xEB` 编码）；虚函数拿不到结果时说明它只走 vtable |
| `xref_str.py` | 定位引用指定字符串的代码 |
| `find_xref.py` | 找持有目标字符串地址的指针槽（u32 LE） |
| `find_strings.py` | 定位关键字符串并找引用它的代码 |
| `disasm_range.py` | 可靠地反汇编指定 VA 区间，并找某 VA 的 `bl` 调用者 |
| `context.py` | 打印若干 VA 附近的反汇编与所属函数 |
| `chain.py` | 从某个函数向上走调用链（stripped 二进制也能用） |

## 网络与等待链分析

| 脚本 | 作用 |
|---|---|
| `re_step1.py` | 判断 `libSrc.so` 是否加壳，扫 60s 量级常量 |
| `re_step2.py` | 找引用 `60000.0f` 的代码与所有 `read()` 调用 |
| `re_step3.py` | 定位 `read`/`send`/`connect` 的 GOT 槽加载，即间接调用点 |
| `re_step4.py` | 用已知被调用的导入（connect/send）验证 `bl` 扫描的正确性 |
| `batch_wait_sites.py` | 批量研究每个 pthread 等待调用点，归纳所在函数行为 |
| `find_wait_calls.py` | 找所有指向 pthread join/condwait PLT stub 的 `bl` |
| `find_pay_net.py` | 在 `PayHelper.pay(String)` 内找网络/请求调用点 |

## smali / Java 层 patch

对 `dec175f/` 解包树就地改写，改完 `apktool b` + 签名。

| 脚本 | 作用 |
|---|---|
| `patch_clean.py` | 基线：去 cloudinject 壳 + 拉伸 1024x600 视口 |
| `patch_final2.py` | native 侧快进：`FAKE_SUCCESS` 让死掉的 HTTP 端点直接返回 |
| `patch_httpok.py` | 让 `AndroidHttpTransaction` 不碰网络就报成功 |
| `patch_payfail.py` | 让 `PayHelper.payInternal` 立即失败 |
| `patch_tmul.py` | 缩放 `Util_GetElapsedRealtime`，改变 native 的秒级时钟 |
| `patch_cfglog.py` | 给 `Config_ConfigReadBoolean/String` 加日志，看 native 读了哪些 key |
| `patch_preload.py` | 在游戏 native 库之前加载 `libpvzfast.so` |
| `patch_scale.py` | 改 `AndroidSurfaceView.onMeasure` 拉伸居中视口 |
| `patch_httpdata.py` | **废案**：先发空 `ReceivedData` 再 Complete |
| `patch_netoff.py` | **废案**：让 `Diag_GetNetworkType()` 返回 null，伪装断网（那是诊断日志方法，不是状态机，见下条 `patch_netnotreach.py`） |
| `patch_netnone.py` | **废案**：同上，另一处注入点 |
| `patch_netnotreach.py` | **有效**：把 `AndroidHttpProxy.GetNetworkStatus()` 改成恒返回 `0`(NET_NOT_REACHABLE)，native 判离线 → 不发 cloud 请求 + 商店走离线兜底。`--revert` 回滚，幂等。实测见 `fact/v-pvz2-shop-offline-switch.md` |
| `patch_skipinit.py` | **废案**：整体跳过 `TwApplication.onCreateInit`（直接退出） |
| `revert_scale.py` | **废案回滚**：撤销 `setScaleX` 拉伸（会破坏 SurfaceView 触摸分发） |
| `patch_timeout.py` | 压 `SetTimeout` 时长（只把可用时间从 85s 提前到 65s，转圈仍在） |

## APK 条目操作

| 脚本 | 作用 |
|---|---|
| `replace_entry.py` | 用磁盘文件替换 APK 内某个条目（比 `apktool b` 快得多） |
| `swap_lib.py` | 替换 `lib/armeabi/libpvzfast.so` |
| `swap_wrap.py` | 替换 `lib/armeabi/wrap.sh`，保持 0755 |
| `drop_entry.py` | 删除 zip 条目（默认 `lib/armeabi/wrap.sh`） |
| `fix_zip.py` | 确保 `wrap.sh` 是 STORED + 0755 |

这个 ROM 不支持 APK 内 `wrap.sh`（zygote 报 `Error reading pid from wrapped process`），相关脚本留着只为记录尝试过程，见 `fact/pending-android-no-root-native-hook.md`。

## 资源、字符串与 smali 检索

| 脚本 | 作用 |
|---|---|
| `dump_strings.py` | 导出 AXML 字符串池 + 扫 dex 里的类名 |
| `find_spinner_text.py` | 在 APK 各 payload 里找「服务器通讯中」这类中文串 |
| `parse_axml.py` | 最小 AXML 解析器，打印 manifest 元素与属性 |
| `find_egame_login.py` | 在 egame SDK 的 smali 里找登录/回调入口 |
| `find_postdelayed.py` | 找 smali 树里长延时的 `Handler.postDelayed` |
| `dump_class.py` | 用 androguard 反编译某个类（**唯一需要第三方库的脚本**） |
| `dump_cls.py` / `dump_msdk.py` | 上面两个的简化版，按需改路径 |

## MaaFw 自动化（点弹窗、跑启动流程）

| 脚本 | 作用 |
|---|---|
| `maa_driver.py` | 连接、截图、点击；坐标换算在帧空间与设备像素之间 |
| `maa_probe.py` | 探测已装 MaaFw 的 Python API 面 |
| `maa_enums.py` | 枚举常量导入 |
| `calib.py` | 在橙色弹窗里定位两个紫色按钮，标定坐标 |
| `pvz_auto.py` | 启动流程自动化 |

`maa_driver.py` 和 `pvz_auto.py` 里的 `ADDRESS` 是设备序列号占位符 `SERIAL_PLACEHOLDER`，跑之前换成 `adb devices` 里的实际值。

## 仓库自检

| 脚本 | 作用 |
|---|---|
| `check_fact.py` | 校验 `fact/`：四字段 frontmatter 完整、`INDEX.md` 的链接都能解析 |
| `check_ctrl.ps1` | 检查本地环境（java / adb / 目录）是否齐 |

## native hook 源码

`hook/pvzfast.c` 是用 zig 交叉编译成 ARM32 的 native hook，配合 `patch_preload.py` 注入；`hook/wrap_*.sh` 是三种 `wrap.sh` 变体（这个 ROM 上全部失败，见上文）。

编译产物 `libpvzfast.so` 不入库。原始编译命令没有留存下来，能确认的只有产物形态：ELF32 ARM（armeabi）、共享库、非 PIE 无关的普通 `.so`，落在 `lib/armeabi/`。用任意能产出 ARM32 Android 目标的工具链（NDK `armv7a-linux-androideabi` 或 `zig cc -target arm-linux-androideabi`）编出同名文件即可，源码里没有依赖非标准头。
