# fact/ 索引

> 只放**当前仍然成立**的结论（四字段，见 [`_TEMPLATE.md`](_TEMPLATE.md)）。
> 前缀含义：`v-` 可行 / `x-` 封路 / `q-` 存疑 / `pending-` 待审草稿。
> 能直接跑的脚本在 [`../tools/`](../tools/README.md)。`backup/` 里的 so 备份不进仓库，
> 当前基线的 stub 状态见 [`v-pvz2-baseline-libsrc-stub-state.md`](v-pvz2-baseline-libsrc-stub-state.md)。

## 一、目标与基线

| 项 | 值 |
|---|---|
| 包名 / 版本 | `com.popcap.pvz2cthd` / 1.7.5（label「植物大战僵尸2失落之城高清版」，代码内包名实为 `com.popcap.pvz2cmhd`） |
| 设备 | DEVICE_MODEL / Android 16 / 1256×2760 / density 560，**无 root**，但包 `debuggable=true`（`run-as` 可用） |
| 关卡渲染 | native 固定 1024×600，按高度铺满、左右留黑（实测内容 2133×1256） |
| 另装的包 | `com.popcap.pvz2cthdbk` 4.3.0（2.02 GB，含 mod 菜单），与本项目无关，别误动 |

## 二、能不能跑起来

| 文件 | 一句话结论 |
|---|---|
| [`v-pvz2-cloudinject-boot-crash.md`](v-pvz2-cloudinject-boot-crash.md) | 原包启动即崩：`android:name` 是 cloudinject 云注入壳，`CryptoBox.decrypt` native 返回 null → `MessageDigest.getInstance(null)`；改成 `com.talkweb.securitypay.TwApplication` 即修好，游戏本体对壳零引用 |

## 三、卡在「服务器通讯中」

| 文件 | 一句话结论 |
|---|---|
| [`x-pvz2-cloud-save-spinner.md`](x-pvz2-cloud-save-spinner.md) | 转圈 = 连已关停的 `cloud.pvz2android.popcap.com.cn` 云存档，native 收到 error 后每 35ms 重试一次；**Java/assets 层十条路全试过无解**；断网时会改弹「网络故障 → 跳过」，联网则约 60 秒才自跳 |
| → 最终解 | **native connect patch**：libSrc.so 的 connect PLT stub 恒返回 -1，网络检测立即失败走离线分支，转圈整个不再出现，见 [`v-pvz2-native-hook-plt.md`](v-pvz2-native-hook-plt.md) |
| ⚠ 修正 | [`v-pvz2-spinner-online-30s.md`](v-pvz2-spinner-online-30s.md) | **connect patch 并没有真正解决转圈**：联网实测仍转约 30 秒（≈50s 出现、≈80s 自消失），旧结论是断网下测的；「服务器通讯中」不在 APK 任何明文里，是 native 从压缩资源画出来的 |
| ✖ 已封路 | [`x-pvz2-resolver-patch-no-effect.md`](x-pvz2-resolver-patch-no-effect.md) | 把 `0xf6df1c`（gethostbyname 包装）改成恒失败、connect 保持原值，装机实测**照样转 30 秒** → 转圈不在 native 的 TCP 链路里，libSrc.so 这条路到此为止；下一步进 Java 渠道 SDK（`TwSplashActivity` / `assets/Platform.apk` / egame / talkweb HttpClient） |
| ✖ 已定案 | [`x-pvz2-wait-is-java-not-native.md`](x-pvz2-wait-is-java-not-native.md) | **frida 实测拍死 native 方向**：冷启动 95 秒里 `libSrc.so` 调用 `poll/nanosleep/usleep/sem_timedwait` **0 次**。阻塞在 Java 层——`libopenjdk.so!NET_Timeout ← SocketInputStream_socketRead0` 与 `libjavacore.so!Linux_poll` 每隔 0~1 ms 一轮、连打几十轮，就是连接重试循环。**改法只能落在 Java/smali** |
| ✖ 别再试 | [`x-pvz2-bindnow-plt-stub-dead-end.md`](x-pvz2-bindnow-plt-stub-dead-end.md) | `libSrc.so` 带 `DF_BIND_NOW`+`DF_1_NOW`，GOT 加载即解析 → 凡是 **间接调用**的导入函数（poll 就是，literal pool 5 处引用 GOT `0x1822f94`）改 `.plt` stub 一律无效；有直接 bl 的（usleep/nanosleep/connect）改 stub 才有效。清 BIND_NOW + patch poll stub 装机实测转圈仍 37 s→67 s |
| ✖ 穷举排除 | [`x-pvz2-30s-is-not-any-blocking.md`](x-pvz2-30s-is-not-any-blocking.md) | **那 25~30 秒不是阻塞/超时/IO/时钟**：sleep 0 次、运行期用户态时钟 0 次、DNS 0 次、转圈期间读字节数不增、主线程恒 `waiting`、.bss 无毫秒计时器且转圈期无标志位翻转；96% CPU 的是 libSrc 收帧线程（`0xf6ee2c: b #0xf6ee24` 无限循环），把它读帧返回值改成 1 也不影响转圈。`FinalHttp.socketTimeout` 改小反而更慢（已回滚） |
| ？ 已定位形态 | [`q-pvz2-30s-is-event-wakeup.md`](q-pvz2-30s-is-event-wakeup.md) | 主线程在 `epoll_wait` 等，但 **timeout 递交的是 3.58M ms（近 1 小时），实际 32 s 就返回** → **不是超时，是被事件唤醒**。还剩最后一环没闭环：谁往 Looper 的 eventfd 写入。工具 `work/hook_wake.py` 已就位，重跑时要在 `am start` 后 30~40 s 再 attach |
| ✔ 已破解 | [`v-pvz2-iap-fake-success.md`](v-pvz2-iap-fake-success.md) | **内购可用，点价位直接到账**：`PayHelper.payInternal` 开头那段自造的 `# FAIL_FAST_PAY` 把 what 从 `0x3e8` 改成 `0x270f` 即可（一行）。实测 3,895 → 3,915 → 4,200，`PaymentHook(1)→(0)`。**之前「点充值没反应」就是这段补丁自己造成的**；伪造在 `MobilePayerImpl.pay` 里无效，真实入口是 `PayHelper.payInternal` |
| ✖ 服务器死了 | [`x-pvz2-online-features-dead.md`](x-pvz2-online-features-dead.md) | **签到 / 60倍返还 / 商店三个是一个病**：数据全在 `cloud.pvz2android.popcap.com.cn`（域名已注销，NXDOMAIN），本地 `init`/`uicommon`/`uiactive` 包里只有特效名和图片名（`Effects_SignReward`、`IMAGE_STORE_SPEECHBUBBLE2`、`price_38yuan`），一份表格都没有。点签到**连请求都不发**（native 前置判定失败），所以「点了没反应」。要恢复只能伪造 `S2C_ICloud_*` 的响应体 |
| ✔ 协议已解 | [`v-pvz2-protocol-text-format.md`](v-pvz2-protocol-text-format.md) | **云端协议是纯文本**：`\x00\x00` + `名称\|字段\|字段\|…` + `\n`。发送钩子 `0xf6f408(ctx,buf,len)`，收帧 `0xf6efd4(fd,buf,len)` 可用 `Interceptor.replace` 直接喂伪造帧（实测注入 23 字节，游戏不崩）。抓到 `userlogin_6\|uid\|1.7.5\|…\|7190\|2320\|…`（7190=钻石、2320=金币，登录会上报余额）。**伪造响应的通道已验证可用，只差各协议的字段定义**（`S2C_ICloud_*` 的解析在 `0xfb288c`/`0xfb2940` 后面的 handler 里） |
| ✔ 充值链路 | [`v-pvz2-recharge-chain.md`](v-pvz2-recharge-chain.md) | **充值必须服务器确认，客户端只做乐观自增**：付款成功 → `PaymentHook(0)` → 上报 `Recharge_Info`（含 `PaidGem,20,7310,7290`）→ 连发两次 `getrechargegems_2`（带商品钻数与当前钻石数）→ 等回话才认账。服务器注销后**钻石从未真加**，这就是「改了 999,999 但真消费按 7250 算」的根因。**签名已解出**：`MD5(uid + 整数 + "A7198D8B54ABE")`（实测 `%s` = uid、`%d` = 788058991 这类数），另一条 `%d%dEA82E706D5A67` 在充值流程里**从不执行** → **客户端不校验回包签名**。发包函数 `0x4847a8`，支付结果分派 `0xde0544`（`r4==0` 跳 `0xde074c`）。**⚠ 其中「必须服务器确认才加」已被 `v-pvz2-iap-purchase-works.md` 推翻** |
| ✔ 购买已通 | [`v-pvz2-iap-purchase-works.md`](v-pvz2-iap-purchase-works.md) | **点 2 元档钻石真实 +20，写存档、重启保持、可无限刷**（实测连买 3 次 +63）。核心是 `PayHelper.payInternal` 的 `# PAY_FAKE_SUCCESS`（直接回报 `0x270f`，不唤起真实支付）。**全程无需网络 hook** → 到账是客户端本地结算，`getrechargegems_2` 只是同步。**此前「充值加不上」是误判**：`libmoney.js` 把界面盖成 999,999，淹掉了真实 +20。上限受存档 INT32<<13 约束，单次 ≤262143 |
| ✖ 注入无效 | [`x-pvz2-recv-not-called.md`](x-pvz2-recv-not-called.md) | **不能靠 hook `read` 伪造回包**：libSrc 不导入 `recv`（0 处），收数据走 `read()`，但服务器不通时连接从未建立，**加了 socket 过滤后 socket read 归零**——接收路径压根不执行。`0xf6efd4` 是待发队列不是收帧（`0xf6ed74` 末尾 `b 0xf6f408` 是发包）。要伪造必须先让游戏「连上」：hook `getaddrinfo` 指向 `127.0.0.1` + `adb reverse` + PC 假服务器 |
| ✔ 商店已修 | [`v-pvz2-shop-open-fixed.md`](v-pvz2-shop-open-fixed.md) | **商店打不开是自己挖的坑**：早前为加速冷启动给 `AndroidHttpTransaction` 打了「短路补丁」（`run()` 直接 `FireReceivedResponse`+`FireTransactionComplete` 后返回、`GetResponseHeader` 恒 null、`GetResponseLength` 恒 0），所有 HTTP 请求都不发出、响应恒空 → 商店解析不到商品、卡死在黑洞转场（不是崩溃，`crash`/`am_proc_died` 全空）。撤销这三处后**商店正常打开**（金币 10000/10钻、50000+5000/50钻、100000+30000/100钻），实测购买生效：金币 200,013→210,000、钻石 200,853→200,838 |
| ⚠ 商店待续 | [`v-pvz2-spinner-fixed-shop-pending.md`](v-pvz2-spinner-fixed-shop-pending.md) | **转圈消了，商店还卡**：`AndroidHttpTransaction.run()` 按 URL 分流（含 `pvz-shop` 的报失败、其余报成功）→ 联网 70 秒出登录页、转圈消失；但点商店仍停在黑底转场。**关键否定证据**：点商店后 45 秒内 frida 一条 `connect`/`getaddrinfo` 都没触发、`logcat` 里 `AndroidHttpTransaction` 构造日志为空、`GLThread` 92.8% 与收帧线程 85.7% 都在跑 → 不是网络问题也不是死锁，是在等一个不会来的事件；飞行模式下同一按钮能正常打开商店，差别在游戏的「在线/离线」状态机 |
| ✔ 商店可进（短路保留） | [`v-pvz2-shop-offline-switch.md`](v-pvz2-shop-offline-switch.md) | **这条解决上一条**：`AndroidHttpProxy.GetNetworkStatus()` 恒返回 `0`(NET_NOT_REACHABLE) → native 判离线 → 启动**不再发 cloud 请求**（「重复加载」消失）+ 商店走离线兜底；**`AndroidHttpTransaction` 三处短路原样保留、联网（不开飞行模式）即可开商店**。实测：冷启动 40 s 弹「网络故障 → 跳过」，跳过进登录页 → 「开始游戏」→ 地图（再跳过一次）→ 商店金币三档 / 钻石四档。包 `backup/pvz_netnr-GOOD-20261207.apk`；脚本 `tools/patch_netnotreach.py`（`--revert` 可回滚） |
| ？ 假成功路线 | [`q-pvz2-fake-success-protocol-route.md`](q-pvz2-fake-success-protocol-route.md) | **「假装成功」可行，但成本全在协议帧**：3.5.7 matching decomp 证实 ① 网络状态唯一入口 `AndroidHttpDriver::GetNetworkStatus` → JNI `AndroidHttpProxy.GetNetworkStatus()I`；② `NetworkMgr::Update()` 用 `gLawnApp->IsConnected()` 门控整段在线循环；③ HTTP 失败被 `HttpRequest::ServiceRequestFailed` 转成 `{i,req,r:-1}` 假应答塞回队列，`NetworkServiceManager` **自己不重试**，35 ms 重建是业务层 handler 收到 r=-1 后重发。要在线得同时满足：状态非 0 + 成功三段回调 + `\x00\x00req|…\n` 合法帧 + **每个 req 的字段表**。可借力 `viiguess/Lawnstrings-Server`、`rspforhp/PopCapBetaServerMinimized` |
| ⚠ 假服务器已通 | [`q-pvz2-fakehttp-interposer.md`](q-pvz2-fakehttp-interposer.md) | **APK 内响应工厂打通**：`fake_enable` 存在 → 永不联网（有 `fake_resp_<hex>.bin` 喂响应体，没有回空成功 `EMPTYOK`），实测在线模式下登录页/地图**无转圈无弹窗**、`CreateHttpTransaction` 每次只发一次无重试风暴。两条铁律：**绝不用 `FireTransactionError`**（失败=35 ms 重试扳机）；**绝不在 `AndroidHttpTransaction` 新增字段**（smali 不查字段存在性 → 运行期 `NoSuchFieldError` → 构造函数失败 → 零事务且静默）。文件通道只走 `/data/data/<pkg>/files` + `run-as cp`。产物 `backup/pvz_fake-obs-20261207.apk`（观测版，url/body 日志已埋） |
| ？ 签名已解 | [`q-pvz2-signature-algorithm.md`](q-pvz2-signature-algorithm.md) | **V202 登录签名算法解出**：`GetServerSignature() = MD5(userId + sk + GetRandom() + "EA82E716DBA67")`、`GetClientSignature(id) = MD5(id + GetRandom() + "B7108D8B5TABE")`，`GetRandom()` = `srand(SexyTime()); rand()` 只算一次。两个盐在 `libSrc.so` 0x1741578 / 0x1741588 相邻存放，与 decomp 逐字一致。**不必逆推随机数**：把 `GetRandom()` patch 成常量即可客户端/服务端自洽；旧 fact 记的盐 `A7198D8B54ABE` 在 so 里 0 处、`EA82E706D5A67` 属另一处用途，用旧盐拼签名必然不匹配 |
| ？ 签名地址 | [`q-pvz2-signature-addresses.md`](q-pvz2-signature-addresses.md) | **签名代码定位到地址级**：`GetServerSignature()` = VA `0xf7cfa0`（0xf7d190 `ldr r1,[pc,#0x150]` 取盐 + `mov r2,#0xd` 定长）；`GetRandom()` 是**虚函数**，调用点 0xf7d17c `ldr r2,[r7]; ldr r2,[r2,#0x100]; blx r2`（**vtable +0x100**）。两盐各 2 处引用且等距 0x14FE4。`rand/srand` 不在 355 个导入里（自实现）。**工具坑**：`xref_str.py` 的 pcrel 恒 0（按 `add rX,pc,#imm` 匹配，实际是 `ldr`+`add rX,pc,rX` 两段式），它报「无引用」不等于真没引用 |
| ✔ 随机数已钉 | [`q-pvz2-getrandom-pinned.md`](q-pvz2-getrandom-pinned.md) | **`GetRandom()` = VA 0xf7abd8 已 patch**：真实符号是 **`srand48`+`lrand48`**（decomp 写的 `rand()` 是简化），seed = **毫秒**时间戳（`tv_sec*1000 + usec/1000`），缓存成员偏移 **0x1D4**。改写成 `mov r0,#0x2a ; bx lr` 后 `GetServerSignature() = MD5(uid + sk + "42" + "EA82E716DBA67")` 可被外部服务端算出 → `m_signature` 卡点消掉。脚本 `tools/patch_getrandom.py`（`--revert` 可回滚）。**未装机验证** |
| ✖ 响应格式 | [`x-pvz2-fake-response-format.md`](x-pvz2-fake-response-format.md) | **纯 JSON 响应体无效**：`fakeServe` 投递字节**能成功**（`SERVED` 92 次不崩、三段回调顺序对），但 native 要的是 `StructuredData` 的**二进制**序列化，纯文本 JSON 解不出 `erro`/`msg` → `OnICloudRequstLogin` 不执行（`adnroid v202 Load Rsb` 0 条）→ V202 每秒重发。**判据只有这条日志**。下一步：拿 `StructuredData::WriteToBuffer` 的字节格式（最省事是让一次请求走 `ServiceRequestFailed` 再 dump 它自己造的 buffer）。另：`fakeServe` 里 `p0.mConnection` 读出来是 **null**，不能靠 URL 分流；`GetRandom` 粗 patch 会卡加载（只能替换 `bl srand48`/`bl lrand48` 两条） |
| ？ frida 扫描 | [`q-pvz2-frida-structdata-scan.md`](q-pvz2-frida-structdata-scan.md) | **frida 环境可用但扫描抓不到样本**：gadget 装好、`forward 27042`、`attach('Gadget')` 正常；`ServiceRequestFailed` 造的 buffer 毫秒级被消费，2 s×90 轮与 50 ms×1800 轮（只扫 heap）**双双 0 命中**。静态也断在「magic 检查被内联」：`--calls 0x12070d8` → 0 站点。**已拿到外层格式**：`Int32(0x50435344)` + `Int32(3)` + `Int32(len)+字符串池` + `Int32(count)` + 各 Value；`Buffer` 原语全小端、`WriteBuffer`=`Int32(len)+raw`。**缺 Value 布局**；下一步改 hook `NetworkMgr::ReceivedMsgCallback(buffer,len)`（首参即数据指针），入口用唯一串 `VerifyReceipt11`(0x1741408) 定位 `StartRequest` 再取相邻函数 |
| ✔ 原生地址全钉 | [`v-pvz2-http-native-addresses.md`](v-pvz2-http-native-addresses.md) | **HTTP 回包链地址级定位**：`ServiceRequestFailed`=0xf79714 → `0xf797f0 bl 0x120a674`(**`StructuredData::WriteToBuffer`**)、`0xf79810 bl 0xf79ee0`(**`NetworkMgr::ReceivedMsgCallback(buf,len)`**)；`StartRequest`=0xf798ec（唯一串 `VerifyReceipt11`@0x1741408 反查）。frida 能挂上（`base+0xf79ee0`），参数 `args[0]` 即数据指针。**frida 三个坑**：PIE 必须 base+offset、frida 17 无 `findModuleByName`、`libSrc.so` dlopen 晚需轮询等模块。缺一次「游戏真发请求并失败」的触发机会才拿得到样本 |
| ✔ 序列化格式已破 | [`v-pvz2-structdata-sample.md`](v-pvz2-structdata-sample.md) | **抓到 61 字节真实样本并解出 `Value` 布局**：`int32 magic 0x50435344` + `int32 ver 3` + `int32 stringsLen + 紧凑串池(\0 分隔)` + `int32 count` + count × `[int32 nameOffset][u8 type][data]`。已确认 `type1`=字符串(data 为池偏移)、`type3`=int64(8B)、`type5`=容器(两个 int32)。自校验：按此布局走完三个值 `consumed 35 of 35` 零剩余。样本是 `ServiceRequestFailed` 造的 `{i:"V202", r:-1}`。**下一步只需确定 `NetWorkMsg` 里 `erro`/`msg` 的反射短名**即可造合法 V202 响应 |
| ✖ Java 层拦截死路 | [`x-pvz2-java-interpose-blocks-transactions.md`](x-pvz2-java-interpose-blocks-transactions.md) | **在 `run()` 里不联网直接回调 = native 判定网络不可用**：`fakeServe` 返回 1 后 `CreateHttpTransaction` 从 **165 掉到 0**（连事务都不建、永远停在加载画面），真空 / 合法 `{r:0}` / 按 body 分流**三种都是 0**；一放行就恢复 165 次 + 160 次重试风暴。另：`pnserver.intelligent.popcap.com.cn` 的 DNS **能解析**（101.64.177.12），只是连接 1ms 超时。**方向要换成真发到本地端口**（APK 内 ServerSocket 或 `adb reverse`），让 native 走完整 socket 生命周期，再用 `sd_build.py` 造合法 body |
| ？ 内建服务器 | [`q-pvz2-fakesrv-impl.md`](q-pvz2-fakesrv-impl.md) | **APK 内 `ServerSocket` 写好了但两个注入点都 `EXIT_SELF`**：`FakeSrv`（`extends Thread`，监听 `127.0.0.1:8099`，按路径首段选响应文件、回 200 + StructuredData）`apktool b` 能过；放 `TwApplication.onCreate` 或 `AndroidHttpTransaction.<init>`，装机启动后进程都自行退出（`reason=1 (EXIT_SELF)`，crash buffer 空，`FakeSrv` 一条日志没有）。**URL 重写可行**：`p4.replace("http://","http://127.0.0.1:8099/")` 一处覆盖所有接口。**下一步先拆变量**：只留 URL 重写、服务器交给 PC + `adb reverse tcp:8099`，一步判断 EXIT_SELF 是重写还是 FakeSrv 类造成的 |
| ✖ 内建服务器自杀 | [`x-pvz2-inapk-server-exit-self.md`](x-pvz2-inapk-server-exit-self.md) | **连官方 d8 编出来的合法 `FakeSrv` 也让进程 `EXIT_SELF`，一行日志都写不出**：`javac --release 8` + `d8 9.6.0` + baksmali 往返（`PORT=0x1fa3` = 8099 证明字节正确），注入 `<init>` 或 `run()` 都一样；`<init>` 加**任何**代码（连只写文件的探针）都死——它是 native `NewObject` 直调的，验证失败直接 JNI abort，所以没有任何 Java 异常。**这排除了「smali 不合法」**。最可能：进程内新起线程 / 绑定监听端口被拦（`fakeServe` 在 `run()` 里只读文件、不起线程，曾稳定工作 92 次）。**工具链已就位**（`tools/bin/r8-9.6.0.jar` = D8 9.6.0），不用再下载。下一步把「起线程」和「绑端口」两个变量拆开 |
| ✖ 常驻监听被拦 | [`x-pvz2-listen-socket-blocked.md`](x-pvz2-listen-socket-blocked.md) | **分界线是「常驻监听」，不是线程、不是类加载、不是跨 dex**：同线程 `new ServerSocket(8099)` + 立刻 `close()` → **进程存活**；同样的 `ServerSocket` + 常驻 `accept()`（跑在 `Start()` 新起线程 / `run()` / 同类 `serveLoop()` 里都一样）→ `EXIT_SELF`。最后形态已做到**零新类零新字段**：`serveLoop()` 是本类 `private static`，`Start()` 用 `new Thread(p0, "FakeSrv")` 起第二线程，`run()` 按线程名分流——仍然死。**纯 Java 层到此封路**，只剩 native：`socketpair()` 顶替 `connect` 的 fd，不出现 LISTEN 端口 |
| ✖ 假联网已穷尽 | [`x-pvz2-inprocess-fake-network-exhausted.md`](x-pvz2-inprocess-fake-network-exhausted.md) | **结论：进程内假装联网这条路走完了**。存活/死亡分界：`fakeServe`（只读文件 + 立即 fire 回调）✓活 92 次；同线程 `ServerSocket` 绑 + 立即 `close` ✓活；**常驻监听** ✗；**真实 `connect()`** ✗（本轮新增实测）；**引用外部类** ✗；**新起线程** ✗。判定发生在第一次事务之前，所以无 Java 异常、无 crash 记录。**native `socketpair` 也救不了**：cloud/pvp 的 HTTP 走 Java `HttpURLConnection`（`AndroidHttpDriver` 回调为证），so 里的 `connect`/`send` 是 native 自有 TCP 栈，两套不通。**唯一稳定形态 = `pvz_netnr-GOOD`**（离线分支，商店可开可买，但签到/60倍返还/云端存档这些真需服务器的功能没有） |
| ✔ **帧格式已定** | [`v-pvz2-netmsg-frame-format.md`](v-pvz2-netmsg-frame-format.md) | **响应帧只有三键 `{i:req名, r:erro, e:数据体}`，全部实测确认**：`ProcessMsg`=0xF97354 按 `$.i`/`$.r`/`$.e` 取值（`$.e` 默认 `"none"`），`OnICloudRequstLogin`=**0xF93448**（erro 在 `data+4`），member-fn thunk=0xF90D54；喂 r=-1/0/45014 分别读回 -1/0/45014。喂 `{i:"V202",r:0,e:"<15字段JSON>"}` 后**「服务器通讯中」转圈消失**。队列链路：`PushAPacket`(0xF6F188) 加 4B 大端长度头，喂 61B 后读写指针各进 65 |
| ✘ **APK 内投递走不通** | [`x-pvz2-firendata-skipped-native-null.md`](x-pvz2-firendata-skipped-native-null.md) | **卡在 Java 侧**：`FireReceivedData` 开头 `if (mNativeTransaction == 0) return;`，而 fakeServe 跑的时候这个字段就是 0 → `HttpReceivedData` JNI **一次都没被调用**（frida 三处布点全 0，延迟 1 s 也一样）。所以补 native 的 `ReceivedMsgCallback` 没意义。**可行替代（已验证）**：patch 版 + `tools/pvz_login.py`（frida 直调）→ 点开始游戏发 151 个请求，登录链完整走通 |
| ✔ **卡点定位** | [`v-pvz2-netmsg-msg-never-assigned.md`](v-pvz2-netmsg-msg-never-assigned.md) | **根因只有一处：`ProcessMsg` 从不写 `NetWorkMsg.msg`**。frida 在 handler 入口把 `[&NetWorkMsg+0]` 指到 15 字段 JSON 后，客户端签名从恒定值变成 `e1f66cb7…` → **msg 是 offset0 的 char\*、字段短名全对、Serializable 只要拿到串就能解析**；`NetWorkMsg` = `this+0x1cc`，全函数只写 `+0x1D0`(erro)，`$.e` 的 lookup 结果被 `bl 0xF91EB0` 推进 `this+0x204/0x208` 队列。**下一步：补一处 `str` 把 e 写回 `[this+0x1cc]`** |
| ✖ **JSON 没吃进去** | [`v-pvz2-json-not-parsed.md`](v-pvz2-json-not-parsed.md) | **15 字段 JSON 五种结构、三组 uid/sk 全试过，客户端 server signature 恒为 `2639aedcc490…`** → `m_UserId`/`m_sk` 一直是空，`SerializeJson`(0xFABCB8 → 0x11E6EFC) 实测**返回 0**；erro=0 帧只是结束等待，身份从未建立。**新定位**：真正做签名比对的是 **0xF91F84**（不是 0xF7CFA0），`NetWorkMsg` 的 msg 是 **offset 0 的 char\***（erro 在 +4），下一步验 `[data+0]` 指针内容 |
| ✔ **投递必须延迟** | [`v-pvz2-fakehttp-delay-45s.md`](v-pvz2-fakehttp-delay-45s.md) | **App 内假服务器能用，但响应要延迟 45 秒再 fire**：立刻投递会在 native 进入等待态之前被丢（`HttpReceivedData` 拷进 +0x1C 后丢弃，无 `ReceivedMsgCallback`）；把 `obs_dec2` 树的 `fakeServe` 换成 v2 + `SystemClock.sleep(45000)` → 冷启动转圈消失，产物 `backup/pvz_fakev3-20261209.apk`。**`dec175f` 重编必 `EXIT_SELF`**（多一个 `FakeSrv.smali`），改用 `apktool d -r` 解 `pvz_fake-obs` 得到的 `work/obs_dec2` 才能跑。未通：点「开始游戏」不进地图、无新请求 |
| ✔ 存档已破 | [`v-pvz2-ppdat-save-crack.md`](v-pvz2-ppdat-save-crack.md) | **`pp.dat` 完全解开可改**：2 字节头 + **Rijndael-192 CBC**（key=`MD5("com_popcap_pvz2_magento_product_2013_05_05")` 的 hex、IV=key[4:28]、ZeroPadding），密文取 `raw[2:]`（**不是 `raw[2:-2]`，那会截断 24 字节**）。明文是 RTON（`RTON`+int32版本+对象+`DONE`）。货币 `g`(钻石)@`0x178`、`c`(金币)@`0xde`，**定长 INT32、值 = 真实值 << 13**，可原地改 4 字节；上限 262143。往返自检**与原文件逐字节一致**，改后 200000/200000 回读正常、其余 216 字段完好。**未解**：存档含 `csign`/`gs` 等 12 个 MD5 签名字段，1111 种拼接试探 0 命中，装机验证待做 |
| ✔ 金币钻石 | [`v-pvz2-money-hook-permanent.md`](v-pvz2-money-hook-permanent.md) | **⚠ 已被 `v-pvz2-recharge-chain.md` 部分推翻**：内存改法只改到「显示副本」，真消费按真值算。原记录的结构定位与 hook 方法仍有效（`[v][-1][v]`、`libSrc+0x97672c`、`r0-0x50`），但**不能当真无限用** |
| ✔ 工具 | [`v-pvz2-frida-gadget-works.md`](v-pvz2-frida-gadget-works.md) | **无 root 现在能 hook 了**：frida-gadget 17.30.2 android-arm 打进 `lib/armeabi/`，`TwApplication.onCreate` 里 `loadLibrary("gadget")`，config 用 `listen 127.0.0.1:27042 + on_load:resume`，`adb forward` 后 attach 名为 `Gadget`。顺带把 IDA 垃圾（`libSrc.id0/id1/id2/nam/til`、`libSrc.so.bak` 共 ~330 MB）移出解包树 → APK 217→155 MB、`apktool b` 10 s、install 6 s |
| [`v-pvz2-libsrc-network-stack.md`](v-pvz2-libsrc-network-stack.md) | **整条网络栈已静态定位**：socket+setsockopt+connect 全二进制唯一入口 `0xf6f358`，发送唯一入口 `0xf6f408`，接收是 `0xf6edf8` 的无限循环，协议为「大端 uint16 长度前缀帧」（上限 0x1FFE）；明文 TCP 无 TLS；`poll/ioctl/writev` 只导入从没被调用 → 之前 patch poll 无效的真正原因 |
| [`v-pvz2-network-chain-mapped.md`](v-pvz2-network-chain-mapped.md) | PLT stub↔import 名换算公式（`idx=(stub-.plt.va-20)/12`）与 35 个等待原语调用点清单（仍有效）；其中「这条链只 send 不 recv」**已被推翻**，修正见该文件 ⑦ 与上一条 |
| [`v-pvz2-libsrc-payment-map.md`](v-pvz2-libsrc-payment-map.md) | 支付侧引用点全解：`RequestPay`/`FirePaymentComplete` 是**日志文本**（不是协议键），真正的按名字分发是 `S2C_ICloud_*` 的 map 查找（0xfb288c/0xfb2940/0xfb2cd4/0xfb2e28）；本地判定看 `chargepay`(0x486fb4)、`Pay_SN`(0x11072ec)；上报表字段明文在 .rodata 0x17492a8 |

## 四、改 native 与操作手机
| 文件 | 一句话结论 |
|---|---|
| [`v-pvz2-native-hook-plt.md`](v-pvz2-native-hook-plt.md) | 四条注入路线只有「改 `.plt` stub 成 `mov r0,#0 ; bx lr`」可用（`stub[i]=.plt.va+20+i*12`，不动任何段）；wrap.sh 在此 ROM 必失败、`loadLibrary` 抢符号无效、lief 改 DT_NEEDED 会破坏 PT_DYNAMIC |
| [`v-pvz2-baseline-libsrc-stub-state.md`](v-pvz2-baseline-libsrc-stub-state.md) | **当前基线 so 的 patch 实况**（`dec175f/lib/armeabi/libSrc.so` = `f86f9df7…`，与 pvz_settimeout / pvz_fast 两个签名包内的一致）：4 个 stub 被改 — `usleep`/`connect`/`nanosleep` 恒返回 **0**，`pthread_cond_timedwait` 返回 **110(ETIMEDOUT)**；`backup` 里那份 patched so 的 connect 是 **-1**，差 1 字节，不是"现在用的那份" |
| [`v-pvz2-maafw-tap-dialog.md`](v-pvz2-maafw-tap-dialog.md) | MaaFw 接通参数（RawWithGzip + AdbShell）与双坐标空间换算（帧 1582×720 ↔ 设备 2760×1256，scale 0.5732）；**等待态的「跳过」按钮不消费事件**（同一弹窗的「设置」有效），别再在坐标上试 |
| [`q-pvz2-libsrc-unpacked-but-hard-to-locate.md`](q-pvz2-libsrc-unpacked-but-hard-to-locate.md) | `libSrc.so` **没加壳**（.text 就是有效 ARM 代码，不用脱壳）。~~但「60 秒等待」靠常量扫描和 `bl read` 扫描都定位不到 → 必须上 Ghidra/IDA~~ **已推翻**：不是工具不够，是寻址方式特殊，见下条 |
| [`pending-arm32-pie-xref.md`](pending-arm32-pie-xref.md) | **交叉引用已解决**：ARM32 PIE 用「literal pool 存相对偏移 + `add rX,pc,rX`」到 .rodata，按绝对地址搜必然 0 命中；改用 4 字节字直接匹配 ARM 编码即永不失步。工具 `tools/xref_arm.py` / `plt_callers.py` / `chain.py` / `context.py` / `disasm_range.py` |

## 五、待审草稿（等入全局库）

| 文件 | 一句话结论 |
|---|---|
| [`pending-zhiwu-android-toolchain.md`](pending-zhiwu-android-toolchain.md) | 本机 Android 工具链：adb 在 scrcpy 目录、JDK21 路径、apktool/uber-apk-signer 位置、Android 16 必须 v2+ 签名、改一行 smali 验证一轮约 6 分钟 |
| [`pending-arm32-pie-xref.md`](pending-arm32-pie-xref.md) | 跨项目通用：ARM32 PIE 交叉引用的正确做法（4 字节编码匹配、四种寻址形式、掩码表、失步原因与三方工具的封路点） |
| [`pending-dsh-next-craft-anything-cli.md`](pending-dsh-next-craft-anything-cli.md) | DSH NEXT 里 craft 插件误报「不是 profile 管理的安装」，根因是探测不到 DSH NEXT 的 CLI 入口；设 `CRAFT_ANYTHING_DSH_CLI` 指向 `resources\app\lib\desktop-cli.js` |

| ✘ **PC 服务器封死** | [`x-pvz2-pc-server-reverse-rejected.md`](x-pvz2-pc-server-reverse-rejected.md) | **「PC 假服务器 + `adb reverse`」不采用**：依赖链 = PC 进程常驻 + `adb reverse tcp:8099` + USB/无线调试在线 + URL 重写 smali，而本项目 USB **实测掉线两次**（12:10、16:00，都要人物理重插），掉了就整条断；`adb reverse` 在 adb server 重启/进程重启后不自动恢复；`zhiwu-portable` 的「解压即用」目标也直接冲突。**保留的投递面 = `tools/pvz_login.py`**（patch native + frida 直调 `ReceivedMsgCallback`），全程进程内 |

| ✘ **gadget 自加载封死** | [`x-pvz2-gadget-autoscript-blocked.md`](x-pvz2-gadget-autoscript-blocked.md) | **gadget 的 `script` 自加载不可用**：config 加 `"script":{"path":...}` 后，**空脚本 / 一行注释 / console.log+setInterval 全部 `EXIT_SELF`**（16:33 pid 7822、16:36 pid 9113、16:37 pid 9686）→ 检测的是「启动期加载脚本」这个行为，不是脚本内容。同一 APK 去掉 `script`、由 PC 运行期 attach 则完全正常（151 请求）。**所以「APK 内自带应答机、不连 PC」不成立** |

| ✘ **pvzfast 通道无效** | [`x-pvz2-pvzfast-so-never-loaded.md`](x-pvz2-pvzfast-so-never-loaded.md) | **`libpvzfast.so` 从没被加载过**：`TwApplication.onCreate` 的 `loadLibrary("pvzfast")` 被空 `catch Throwable` 包着，`run-as cat /proc/<pid>/maps` 同一次 dump 里 `libSrc`/`libgadget` 都在、**没有 pvzfast** → 「往 libpvzfast 塞代码」建立在错误前提上 |
| ？ **syscall-only so** | [`q-pvz2-syscall-only-so.md`](q-pvz2-syscall-only-so.md) | zig `-nostdlib` 能编出零外部符号的 side-car（全走 `svc #0`，靠 `/proc/self/maps` 找 base，inline hook `0xF798EC` 前 2 条无 PC 相对可照抄）——**已编成 21 KB，但未验证 linker 是否接受、`mprotect` RX 是否被 SEAndroid 拒** |
| ✔ **无设备可测** | [`v-host-side-test-harness.md`](v-host-side-test-harness.md) | **不开机也能验三件**：ELF 静态校验（`.init_array`=`pvzfast_init`、`.dynamic` tag 与原版对照、4 段 `PT_LOAD` align 一致）、maps 解析单测（同逻辑编 x86_64 在 WSL 跑，3 用例全过）、构建链（zig→swap_lib→签名）。**测不了**：ARM trampoline、SEAndroid 的 RX 授权、`loadLibrary` 真实失败原因 |
| ？ **side-car 能加载** | [`q-pvz2-sidecar-loads-maps-parse-fails.md`](q-pvz2-sidecar-loads-maps-parse-fails.md) | **`libpvzfast.so` 现在能加载了**（`-fno-builtin` + 自实现 `__clear_cache` 后 `UND symbols: none`，maps 里出现该 so）；**但 `find_libsrc()` 匹配不到 `libSrc.so`**：openat=108、read=262143、buffer[0]='0' 都对，`contains` 却返回 0，而同进程 frida 读同一份 maps 在偏移 82271 就能找到 |
## 已失效 / 别再试（写在这里防重犯）

- 用默认参数 `screencap_methods=-57` 走全量 speed_test → 本机必判死（见全局 `L-20261204-102935-ma01`）
- APK 内 `wrap.sh`（最小 `exec "$@"` 也一样）→ zygote 报 `Error reading pid from wrapped process`
- `AndroidGameApp.onMeasure` 里 `setScaleX` 拉宽消黑边 → 画面变宽但注入点击全失效
- `Util_GetElapsedRealtime` 乘系数加速 → 只加快加载条，转圈时长不变
| ✖ 四条全否 | [`v-pvz2-spinner-string-found.md](v-pvz2-spinner-string-found.md) | 转圈文案 = `assets/dynamic.rsb.smf 里的 [NET_CONNECTING]（`rsb.smf = 8 字节头 + zlib，可解）；但 connect / 域名解析 / Java SetTimeout / 拓维 30000ms 四个假设**逐条装机实测全部无效** → 这 25~30 秒是游戏自己的本地等待，不是任何网络超时；~~要再进一步必须 Frida 运行时 hook（本机无 root）~~ **已做到，见 [`v-pvz2-frida-gadget-works.md`](v-pvz2-frida-gadget-works.md)，结果见 [`x-pvz2-wait-is-java-not-native.md`](x-pvz2-wait-is-java-not-native.md)** |
| [pending-pvz-rsb-smf-unpack.md](pending-pvz-rsb-smf-unpack.md) | 跨项目通用：PopCap 系 `assets/*.rsb.smf = 8 字节头 + zlib，decompress(data[8:]) 得明文 [KEY]\n值\n\n 串表，找界面文案不用 Ghidra |

## 六、资源层（不改 APK 就能改）

| 文件 | 一句话结论 |
|---|---|
| [`v-pvz2-external-resources-editable.md](v-pvz2-external-resources-editable.md) | **游戏读的是 /sdcard/Android/data/com.popcap.pvz2cthd/files/*.rsb.smf，可直接改直接推回，不用改 APK、不用 root、不用重签**；已实测把「服务器通讯中」改成 ABCDEFGHIJKLMNOPQR 并成功显示；.rsb.tag.smf 不是本文件 MD5，改内容不撞校验；内含 507 个 .rton 配置（serverconfig.rton / GameFeatures.rton 等） |
| ✖ 封路 | [x-pvz2-no-timeout-config-in-resources.md](x-pvz2-no-timeout-config-in-resources.md) | 四个 .rsb 包里近 1.4 万个 RTON 键，**没有任何 timeout / 等待时长配置**；talkweb 的 HTTP 超时其实是 3 秒不是 30 秒；转圈资源键 IMAGE_UI_DIALOG_ASSET_NET_LOADING 在 libSrc 里 0 处代码引用（运行时按资源表解析） → **改配置缩短等待这条路封死**，那 25~30 秒在 native 加载状态机里 |

## 七、参考源码与无 root 注入（GitHub）

| 文件 | 一句话结论 |
|---|---|
| [`v-pvz2-decomp-reference.md](v-pvz2-decomp-reference.md) | **PvZ2 中国版有可读源码**：evilhack28/PvZ2C_Decomp（3.5.7/arm64，SexyAppFramework 匹配 80.5%）+ map220v/PvZ2CH_Headers（可编译的 C++ 头与 Android.mk）；已读到 Connectivity::IsConnected、NetworkStatusDecider::ShouldSendNetworkRequest、NetworkServiceManager 异步请求状态机 |
| [pending-android-no-root-native-hook.md](pending-android-no-root-native-hook.md) | 跨项目通用：**「没 root 就上不了 Frida」是错的**——ksg97031/frida-gadget 把 gadget 打进 APK（--arch arm）即可原生 hook；另有 PVZ2 专用的 joeyjurjens smali lib loader + Cydia Substrate 注入路线 |

## 八、项目自身的坑（非游戏问题）

| 文件 | 一句话结论 |
|---|---|
| [`v-zhiwu-stale-script-paths.md](v-zhiwu-stale-script-paths.md) | `tools/ 里 **10 个脚本路径写成 dec175\（目录其实叫 dec175f\）**，一跑就 FileNotFoundError → 记录里「试过不行」有一部分其实「没跑起来」；已批量修正 |
| ✖ 封路 | [x-pvz2-skip-sdk-init-exits.md](x-pvz2-skip-sdk-init-exits.md) | 跳过 talkweb onCreateInit → **游戏启动后立刻退出**（8 帧截屏全是桌面、无 popcap 进程），不是变快而是不能玩；已回退 smali 并装回可用版本 |