# .github/searches/ 索引

> 外部检索结论（四字段，见 [`README.md`](README.md)）。本项目自己的做法在 [`../../fact/INDEX.md`](../../fact/INDEX.md)。

| 文件 | 一句话结论 |
|---|---|
| [`v-dobby-arm32-inline-hook.md`](v-dobby-arm32-inline-hook.md) | `jmpews/Dobby` 支持 ARM/ARM64 + Android，且有预编译产物 → 进程内 inline hook 的现成方案 |
| [`v-elfhook-dlopen-base.md`](v-elfhook-dlopen-base.md) | `asLody/ElfHook`：拦 dlopen 拿 base 的套路 + SEAndroid 下 `PROT_EXEC\|PROT_WRITE` 同置会异常 |
| [`x-pvz2cthd-no-third-party.md`](x-pvz2cthd-no-third-party.md) | `pvz2cthd` 全网只有本项目自己的仓库；中国版 1.7.5 没有第三方材料 |
| [`q-pvz2-structdata-value-types.md`](q-pvz2-structdata-value-types.md) | `ValueType` 枚举 `SD_NULL..SD_JSON` 补齐 type1/3/5，剩余 2/4/6/7 可直接填；`ReadFromBuffer` 要求 magic `0x50435344`、`version<4` |
| [`q-pvz2-httprequest-frame-and-v202.md`](q-pvz2-httprequest-frame-and-v202.md) | V202 每秒重发的根因：失败帧 `i` 对 V202 不填本地消息 ID；发包外层 `trace=VerifyReceipt11 / url / formData{req,e,ev:1}` |
| [`q-pvz2-s2c-icloud-keys.md`](q-pvz2-s2c-icloud-keys.md) | 35 个 `S2C_ICloud_*.cpp` 给出协议反射短名，签到 `nrl/ds/gdl/bl`、登录 15 字段可直抄 |
| [`q-pvz2-decomp-source-repos.md`](q-pvz2-decomp-source-repos.md) | 两套可读源码（3.5.7 decomp + 3.3.0 头）+ `GetNetworkStatus` 唯一入口；`pvz2 network` 仓库维度 0 结果 |
| [`q-pvz2-hook-lib-repos.md`](q-pvz2-hook-lib-repos.md) | 7 个注入库模板，`PVZ2ExampleMod` 9.4.1 ARMv7a + Substrate、`libSCT` Dobby 最值得照抄 |
| [`q-pvz2-inapp-http-server-libs.md`](q-pvz2-inapp-http-server-libs.md) | 进程内 HTTP 服务器三个来源（`NanoHttpd/nanohttpd`、`android-fake-server`、`VpnService` 系）**都要引入新类**，而本项目引用外部类就 `EXIT_SELF` → 选库无意义 |
| [`x-android-process-self-exit.md`](x-android-process-self-exit.md) | `EXIT_SELF` 语义在 issue 维度不存在（66 + 67 条全无关），别再换词；结论只能靠本机对照实验 |
| [`q-pvz2-sign-rebate-s2c-fields.md`](q-pvz2-sign-rebate-s2c-fields.md) | 签到与 60 倍返还的 S2C 字段表（DailySignInfo/SignReward/ChristmasRebate/CheckRebate/7DaysLoginReward 共 22 短名），INetworkData 无公共字段；Lawnstrings-Server 不实现协议 |
| [`v-maafw-maatouch-input-speed.md`](v-maafw-maatouch-input-speed.md) | MaaFw Maatouch 输入法实测可用且快一倍、坐标用设备像素；AdbShell 不支持 touch_down/up |
| [`x-android16-adb-screencap-ceiling.md`](x-android16-adb-screencap-ceiling.md) | Android 16 上 adb 截图 430-500 ms 是硬底，缩尺寸无效；Minicap/RawByNetcat 起不来 |
| [`x-pvz2-uiautomator-no-nodes.md`](x-pvz2-uiautomator-no-nodes.md) | PVZ2 游戏内无 a11y 节点（dump 1895 B），元素级自动化只能用在原生 Activity |
| [`q-scrcpy-stream-frame-source.md`](q-scrcpy-stream-frame-source.md) | 低延迟帧源只能走 scrcpy H.264 流（本机 5.0.1 可连 Android 16），参考 pyscrcpy；未实测延迟 |
| [`q-maafw-pipeline-json-recognition.md`](q-maafw-pipeline-json-recognition.md) | MaaFw Pipeline（JSON recognition+action+next）可替手写轮询；Python 侧只 post_bundle + post_task |

| [`q-pvz2-netmgr-frame-consume-path.md`](q-pvz2-netmgr-frame-consume-path.md) | 应答帧消费点在 `NetworkMgr::Update()`：`ReceivedMsgCallback` 只 `PushAPacket` 入队，派发在 `Update` 里 `CheckGetAPackage` → `ProcessMsg`（对应 native `0x1328CB8` 入队 / `0xF97354` 处理） |

## 已失效 / 别再搜

| 说法 | 结果 | 说明 |
|---|---|---|
| `pvz2 network` / `pvz2 protocol` / `pvz2 talkweb` / `pvz2 socket` / `pvz2 lawnsrv` / `pvz2 cheat`（repositories） | 0 / 0 / 0 / 0 / 0 / 0 | 网络术语在 GitHub 仓库维度不存在，别再加词重搜；直接进 `PvZ2C*` 仓库内 `type=code` |
| `repo:jaykrow/pvz2-experimental Network` | 0 files | 该库只做玩法 hook |
| `repo:evilhack28/PvZ2C_Decomp NetworkUdp` | 0 files | decomp 无 UDP 层 |
| `pvz2 frida`（repositories） | 1 | 唯一命中是本项目自己的 `Kevin6giao/pvz2cthd-reverse`，没有第三方 1.7.5 材料 |
| `pvz2cthd`（repositories） | 1 | 同上，只有本项目 |
| `inline hook arm32 in:name` | 0 | 长句陷阱，改用 `dobby in:name` 立刻出货 |
| `android inline hook no root in:name` | 0 | 同上，缩成 `dobby` / `dlopen hook android in:readme` |
