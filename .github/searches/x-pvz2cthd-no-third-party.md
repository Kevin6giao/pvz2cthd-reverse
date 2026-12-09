---
summary: **`pvz2cthd` 在整个 GitHub 上只有本项目自己的仓库**：搜 `pvz2cthd`（repositories）只出 1 条 `Kevin6giao/pvz2cthd-reverse`，即本项目镜像，没有第三方针对 1.7.5 失落之城高清版的材料
confidence: observed
detail: 触发条件是要确认「有没有别人已经解过这个版本的投递问题」。做法：`type=repositories` 搜 `pvz2cthd`（包名精确匹配）。结果 1 条，就是本项目。旁证：`pvz2 hack in:readme` 只有 6 条且全是国际版 mod（`BreakfastBrainz2/PVZ2ExampleMod`、`BlazeyLol/PVZ2ExpansionMod` 等），`pvz2 mod in:name` 24 条同样全是国际版 mod SDK，没有一条针对中国版 1.7.5 / arm32 / talkweb 壳。正确做法：不要再在这个版本上找现成方案，只能靠本项目的 `fact/` 累积；国际版 mod 生态（`PVZ2ExampleMod` 那套）可借的是「怎么把 native so 塞进 APK 并让 `loadLibrary` 拉起」的形态，不是网络层实现。试过但不行：`pvz2 mod in:name`（24，全国际版）、`pvz2 hack in:readme`（6，全国际版）、`inline hook arm32 in:name`（0，长句陷阱）。
evidence: $ https://github.com/search?q=pvz2cthd&type=repositories → 1 result `Kevin6giao/pvz2cthd-reverse`；$ https://github.com/search?q=pvz2+mod+in%3Aname&type=repositories → 24 results，首条 `BreakfastBrainz2/PVZ2ExampleMod`；$ https://github.com/search?q=pvz2+hack+in%3Areadme&type=repositories → 6 results，全部国际版
---

见 [`../INDEX.md`](../INDEX.md)。与 `fact/x-pvz2-gadget-autoscript-blocked.md` 并列：既然没有第三方材料，替代方案只能自己用通用 hook 框架拼。
