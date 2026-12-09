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
