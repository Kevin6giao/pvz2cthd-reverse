---
summary: MaaFw 的 input_methods 换成 Maatouch 后单次点击 55-62 ms（AdbShell 118-142 ms），且 Maatouch 是唯一支持 touch_down/move/up 的输入法
confidence: observed
detail: 触发条件：用 MaaFramework Python binding 操作真机（Android 16 / PLJ110 / 1256x2760），嫌 adb shell input tap 慢或要拖拽。来源：本机实测 + MaaFramework 源码 source/MaaAdbControlUnit/Input/AdbShellInput.cpp（click 直传 `input tap {X} {Y}`，无旋转换算；touch_down/move/up 全部 LogError not supports）。正确做法：input_methods=int(MaaAdbInputMethodEnum.Maatouch)，坐标直接给设备像素（横屏时 2760x1256），MaaFw 不做旋转转换，帧坐标必须自己 /scale。MaaTouch 走 InputManager.injectInputEvent 反射（MaaAssistantArknights/MaaTouch），不碰 /dev/input，所以 Android 16 可用。试过但不行：① minitouch（openstf/minitouch）写 /dev/input，Android 10+ 起 SELinux 阻断（issue #41），不要在这条路上花时间；② AdbShell 的 click 每次 fork 一个 app_process，118 ms 且有上限。
evidence: $ python tools/maa_bench.py → Maatouch click_ms=61/62；AdbShell click_ms=118；$ tools/tap_test.py Maatouch 2442 1151 → 游戏星系界面成功打开（截图 shots/g_maa.png）；$ tools/tap_test.py AdbShell 2442 1151 → 同样打开；$ 源码 blob/source/MaaAdbControlUnit/Input/AdbShellInput.cpp @ MaaXYZ/MaaFramework → kDefaultClickArgv 为 input tap {X} {Y}，touch_* 报 not supports
---

见 [../INDEX.md](../INDEX.md)。
