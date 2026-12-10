---
summary: MaaFw 自带的 Pipeline（JSON 里写 recognition + action + next）能替掉手写 while/sleep/颜色阈值，Python 侧只需 resource.post_bundle + tasker.post_task
confidence: inferred
detail: 触发条件：现在的 tools/pvz_auto.py 是 while 循环 + sleep(3) + 颜色掩码找按钮，判定和重试都写死在 Python 里。来源：MaaXYZ/MaaFramework 官方 sample/python/demo1.py 与 docs/。正确做法：resource 目录里用 pipeline JSON 描述"什么界面做什么"，识别器用 TemplateMatch / ColorMatch / OCR，动作写 Click / Swipe / Custom，用 next 串流程、timeout 兜底；Python 只绑定 AdbController + Tasker 并 post_task，改流程不用改代码。注意包名是 maafw（demo1.py 注释明确说"要安装的包不是 maa"），本项目现装的 maa binding 也能用 controller/tasker，但上 Pipeline 前先确认版本。未实测：本项目还没跑过 bundle。
evidence: $ blob/sample/python/demo1.py @ MaaXYZ/MaaFramework → Toolkit.init_option / AdbController(...) / resource.post_bundle(resource_path) / tasker.bind(resource, controller) / tasker.post_task("MyCustomEntry", pipeline_override)；$ repo:MaaXYZ/MaaFramework path:docs → 39 files，含 docs/zh_cn/1.1-快速开始.md 等
---

见 [../INDEX.md](../INDEX.md)。
