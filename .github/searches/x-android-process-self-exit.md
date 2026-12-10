---
summary: `EXIT_SELF`（Android 进程自杀）在 GitHub issues 里搜不到可用线索：`EXIT_SELF android process` 66 条、`android serversocket loopback` 67 条，均为无关项目（游戏崩溃、端口冲突、SSH 转发等），**前 5 条无一命中「进程内起监听端口被系统或应用自身拒绝」这个语义**。
confidence: inferred
detail: 触发条件是「进程在 APK 内起 `ServerSocket` 常驻监听后自行退出，`ApplicationExitInfo` 报 `reason=1 (EXIT_SELF)`，crash buffer 为空、Java 无异常」。试图在 issue 维度找同类现象：`EXIT_SELF android process` 返回 66 条，头部是 `manufact-test/nomusic#41`（自签名安装失败）、`denialwm/droidloom#64`（Clash Royale ARM 崩溃）、`jhaizhou-ops/S2Arm#2662`（着色器 MISSING_FACT 中止）等，语义全不匹配；`android serversocket loopback` 返回 67 条，头部是 `mobile-dev-inc/Maestro#3684`（host 选端口 / device 绑端口冲突）、`wordpress-mobile/GutenbergKit#894`（并发上传）等，也无关。正确做法：这个语义在 issue 维度不存在，别再换词重搜（试过 `EXIT_SELF android process`、`android serversocket loopback` 两条，均 60+ 结果全无关）；结论只能靠本机对照实验得出——最终定位是「常驻 LISTEN socket 被拦」，见 `fact/x-pvz2-listen-socket-blocked.md`。试过但不行：两条 issue 查询都未产出可用条目，按技能 §2 本应再换 `in:name`/`topic:` 重试，但该现象属于运行时行为而非开源项目/工具，仓库维度也无命中对象。
evidence: $ https://github.com/search?q=EXIT_SELF+android+process&type=issues → 66 results，头部 `manufact-test/nomusic#41`、`stacksjs/tipami#150`、`denialwm/droidloom#64`、`ccch1mneyyy/dsh-Go#2438`、`jhaizhou-ops/S2Arm#2662`；$ https://github.com/search?q=android+serversocket+loopback&type=issues → 67 results，头部 `mobile-dev-inc/Maestro#3684`、`alanua/Skeleton#5003`、`wordpress-mobile/GutenbergKit#894`、`fgna/pocketdev#89`
---

见 [`../INDEX.md`](../INDEX.md)。→ `fact/x-pvz2-listen-socket-blocked.md`
