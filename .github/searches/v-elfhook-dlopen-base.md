---
summary: **ElfHook 的两条注释正好覆盖「拦 dlopen 拿 base」与「SEAndroid 下改页权限」两个坑**：`asLody/ElfHook` README 明确说「after hook dlopen function, how to get base_addr from return value of old dlopen in new dlopen function」，并警告「修改 page 的读写权限时，在 SEAndroid 上 PROT_EXEC 和 PROT_WRITE 同时设置可能会导致异常」
confidence: observed
detail: 触发条件是 native 侧要在 `libSrc.so` 加载完成后才拿得到 base（0xF798EC / 0xF79EE0 都是相对偏移），而加载由游戏自己触发。来源是 `asLody/ElfHook` README（参考 `boyliang/AllHookInOne`，修了 AllHookInOne 的若干问题）。正确做法：要么用 `android_dlopen_ext` 的 PLT hook 在加载后取 base（README 里那条注释描述的就是这个套路）；要么不拦 dlopen，直接在 `constructor` 里用 `dlopen("libSrc.so", RTLD_NOLOAD)` 轮询 + `usleep`，拿到 handle 后用 `dlinfo(handle, RTLD_DI_LINKMAP, ...)` 取 base —— 后者不需要 PLT hook，代码量小。改页权限时要单独处理 SEAndroid（不要同时置 PROT_EXEC|PROT_WRITE，先改 RW 写完再改回 RX）。试过但不行：无（本条是外部材料，本机未复现）。
evidence: $ https://github.com/asLody/ElfHook → README 原文 `after hook "dlopen" function, how to get base_addr from return value of old dlopen in new dlopen function.` 与 `替换函数时，修改page的读写权限时，在SEAndroid上PROT_EXEC和PROT_WRITE同时设置可能会导致异常`；$ 同页列出参考 `boyliang/AllHookInOne`（搜索 `AllHookInOne in:name` → 1 result 确认可达）
---

见 [`../INDEX.md`](../INDEX.md)。给 `v-dobby-arm32-inline-hook.md` 补「怎么拿 base」与「写内存权限」两处细节。
