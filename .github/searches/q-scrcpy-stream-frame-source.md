---
summary: 要突破 adb 截图 430 ms 只能换成 scrcpy 的 H.264 持续流做帧源；本机 scrcpy 5.0.1 已验证能连 Android 16，Python 侧可参考 pyscrcpy（on_frame + control.touch）
confidence: inferred
detail: 触发条件：MaaFw 逐帧轮询太慢，需要 30-60 fps 的帧源。来源：本机 scrcpy 5.0.1 连真机成功 + GitHub 现成库。正确做法：让 scrcpy 起一个常驻流（客户端自己解 H.264），帧取最新一帧而不是每次 adb 抓；控制侧仍回到 Maatouch 或 scrcpy 自己的 control socket。Python 现成封装：yixinNB/pyscrcpy（提供 Client(on_frame=...)、client.control.touch(x, y)，README 要求 python3.12+）、LostXine/naive-scrcpy-client、openatx/adbutils（纯 Python adb 库，可自己拼 scrcpy server 拉起）。未实测：帧延迟数字本机还没量；pyscrcpy 的内置 server 版本与 scrcpy 5.0.1 是否匹配未验证。试过但不行：minicap 路线（见 x-android16-adb-screencap-ceiling）。
evidence: $ scrcpy 5.0.1 --no-window --no-audio --time-limit=5 -s SERIAL → 推送 scrcpy-server 成功、日志 Device: [OPPO] OPPO PLJ110 (Android 16)、Time limit reached；$ https://github.com/search?q=scrcpy+in%3Aname&type=repositories → 1.7k 结果，Genymobile/scrcpy ★157k；$ pyscrcpy in:name → 3 结果，yixinNB/pyscrcpy ★25（README 给出 on_frame + control.touch 示例）
---

见 [../INDEX.md](../INDEX.md)。
