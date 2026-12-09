---
summary: **Dobby 支持 ARM32 且能预编译下载**：`jmpews/Dobby` README 写明「Multiple architecture support(X86, X86-64, ARM, ARM64)」、Android 平台在列、且提供 "download latest library" 预编译产物 —— 这是本项目「不用 frida、不用 PC」做进程内 inline hook 的现成方案
confidence: observed
detail: 触发条件是四条投递面（APK 内 fakeServe、进程内 ServerSocket、PC 服务器、gadget 自加载 script）全部封死之后，需要一条纯 native 的进程内 hook 通道。来源是 GitHub 仓库 `jmpews/Dobby`，README 原文列出多平台（Windows/macOS/iOS/Android/Linux）与多架构（X86/X86-64/ARM/ARM64）支持，并有 `docs/compile.md` 与 "download latest library" 两处编译入口。正确做法：把 Dobby 编成 armeabi 的 so 或静态链进现有 `libpvzfast.so`（该 so 已在本项目 APK 内、由 `TwApplication.onCreate` 的 `loadLibrary("pvzfast")` 加载、实测不触发 `EXIT_SELF`），用 `DobbyHook(libSrc_base + 0xF798EC, proxy, &orig)` 挂 `HttpRequest::StartRequest`，在 proxy 里读出 req 名并由 `ReceivedMsgCallback`(base+0xF79EE0) 投递自造响应。试过但不行：无（本条只确认能力，落地未做）。
evidence: $ https://github.com/search?q=dobby+in%3Aname+stars%3A%3E100&type=repositories → 3 results，首条 `jmpews/Dobby`；$ https://github.com/jmpews/Dobby → README 原文 `Multiple architecture support(X86, X86-64, ARM, ARM64)` / `Multi-platform support(Windows/macOS/iOS/Android/Linux)` / `Compile docs/compile.md` / `Download download latest library`
---

见 [`../INDEX.md`](../INDEX.md)。支撑「进程内 native hook」这条替代路线，绕开 `fact/x-pvz2-gadget-autoscript-blocked.md`。
