---
summary: PVZ2 的游戏内界面没有可用的 accessibility 节点（uiautomator dump 仅 1895 B、无 clickable），元素级自动化只对原生 Activity 有效
confidence: observed
detail: 触发条件：想用 uiautomator2 / Appium 的元素定位替掉"截图 + 算坐标"。来源：本机 `adb shell uiautomator dump` 对照。正确做法：游戏画面（com.popcap.pvz2cthd/com.popcap.pvz2cmhd.SexyAppActivity，SurfaceView 渲染）只能靠模板匹配 / 颜色阈值 + 坐标点击；反过来，原生界面（登录页、权限弹窗、系统对话框、第三方 App 表单）有完整树（实测 com.max.xiaoheihe 一屏 50 KB，带 resource-id/text/bounds），那里用 u2 的 selector 比截图算坐标稳。试过但不行：① 直接对游戏界面做元素定位 —— 树里只有 FrameLayout/LinearLayout 三层骨架。
evidence: $ adb shell uiautomator dump /sdcard/pvz.xml → UI hierchary dumped；wc -c → 1895，head -c 1200 → 只有 FrameLayout/LinearLayout/android:id/content，无 clickable=true；对照：当前台为 com.max.xiaoheihe 时同命令 → 50525 字节且带 resource-id/bounds；$ dumpsys window → mCurrentFocus=com.popcap.pvz2cthd/com.popcap.pvz2cmhd.SexyAppActivity
---

见 [../INDEX.md](../INDEX.md)。
