---
summary: adb 截图在 Android 16 真机上是 430-500 ms 硬底，与目标缩放尺寸无关；Minicap / RawByNetcat 在 Android 16 全部起不来
confidence: observed
detail: 触发条件：MaaFw 逐帧轮询时单帧 420-520 ms，想靠缩小截图尺寸提速。根因：耗时在 `screencap` 抓帧 + 传输本体，不在解码缩放。实测 long_side 从 720 降到 360，shot_ms 反而在 364-489 之间乱跳，没有趋势；裸 `adb exec-out screencap -p` 460-484 ms，比 MaaFw RawWithGzip 还慢。正确做法：adb 路线就地封顶，要低延迟只能换持续流（scrcpy H.264）。试过但不行：① MaaAdbScreencapMethodEnum.RawByNetcat / MinicapStream / MinicapDirect 三种在 Android 16 上 connect 即 No available screencap method（日志 ScreencapAgent.cpp speed_test cannot find any method），因为 minicap 需要 push 对应 ABI 二进制且 Android 10+ 起不可用；② 缩小 long side 无效。
evidence: $ python tools/maa_shot_bench.py → long_side=720 shot=364ms / 540→431 / 480→489 / 360→400；adb exec-out screencap -p → 484/466/460 ms；$ python tools/maa_bench.py → screencap=RawByNetcat/Minichap* 全部 note=screencap job failed
---

见 [../INDEX.md](../INDEX.md)。
