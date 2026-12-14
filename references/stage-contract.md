# 舞台适配契约

`talk-deck` 分两层：

- **上半场（导演与编剧，舞台无关）**：立项 → 试讲原话 → 逻辑稿 → 口播文案与冻结字幕 → 通用分镜原则 + 通用验收（红线扫描、静音读图、讲者试讲）。
- **下半场（视觉舞台，可替换）**：负责把每一拍演出来。

## 定位与取舍

本 skill **只做令人印象深刻的演讲**，不试图兼容所有日常汇报型 PPT。下半场只接能撑起连续舞台感、可控视觉表达的工具（3D 场景、2D 交互网页、Keynote、Remotion 等）。如果某个场合只想要传统静态翻页 `.pptx`，上半场交出定稿讲稿和分镜意图即可，不为静态翻页工具改造验证链路。

## 接入任意舞台只写清 3 件事

新开一场走 `--stage custom` 时，`deck.py new` 会在本场目录建好 `stage/stage-guide.md` 空骨架，写完这三节即可开工；经真实场次验证值得长期复用的舞台，收尾时沉淀进 `stages/<舞台名>/STAGE.md`：

1. **能力一页纸**（供第 3 步分镜稿读）：
   - 擅长演什么、明确不擅长什么；
   - 现成视觉原语与限制（画幅比例、最小字号、交互边界、能否真手机看）；
   - 保底版降级方式（来不及做全量时每拍降成什么）。

2. **逐拍出图方式**（供第 5 步肉眼看图与静音观众 `agents/talk-blind-reader.md` 读）：
   - **任意网页舞台**（HTML / Three.js / SVG / Canvas / Slidev 等）：只要页面挂上这一行接口，就能直接复用 `scripts/shoot.mjs`（真 GPU 逐步截图、拼联系表、`--trans` 过渡中途帧、`--mobile`/`--wechat` 手机模拟）：
     ```js
     window.__deck = { go, get cur(){ return cur; }, steps: N };   // 可选再加 get ready(){ … }
     ```
     `shoot.mjs` 实际依赖的行为（两套内置舞台都这样实现，照抄即可）：
     - **步号从 1 开始**，`steps` 是总步数；`cur` 是当前步号的 getter。
     - **`go(n, instant)`**：跳到第 n 步并把 `cur` 改成 n（调用时同步更新，不等过渡结束；`--trans` 靠它判断过渡是否发生）；`instant` 为真时不播过渡、直接到位（逐步截图用它跳步），为假时播过渡（`--trans` 用它看中途帧）。越界的 n 收进 `1..steps`。
     - **地址里的 `#N` 决定首屏**：页面加载时读 `location.hash`，初始化到第 N 步（越界收进范围）；`hashchange` 时也 `go(N, true)`。`--reload` 模式和过渡帧的起点靠它。
     - **`window.__deck` 在首屏渲染好之后再挂上**（`shoot.mjs` 以它出现为「页面跑起来了」，15 秒内没出现就报错）。
     - **可选 `ready`**：有入场动画、加载慢的舞台，提供一个布尔 getter，`go()` 里同步置为 false、动画/图片加载落定时为 true；`shoot.mjs` 等到它变 true 后再留约 200ms 稳定时间就截图（不再叠加 `--wait` 的整段等待）。没有 `ready` 才按 `--wait` 固定等。两套内置舞台都提供 `ready`。
     
     接好后跑 `node $K/scripts/shoot.mjs <入口> --from 1 --to 3 --out shots/contract --prefix j-`，再加 `--reload --prefix r-` 截一次，两组逐张一样才算契约对上。

     如果再按约定输出 `?audit=1`（控制台打 `AUDIT steps=N bad=... warn=...`）和 `?autoplay=1`（打 `AUTOPLAY_DONE`），还能直接复用 `scripts/deck.py audit`。
   - **非网页工具**（Keynote / Figma / Remotion / 视频剪辑等）：写明如何按拍导出 PNG 序列到 `shots/vN/`（`s-01.png`…，可选拼联系表），直接接进静音读图和试讲回环。

   - **网页舞台要能发到手机上看的，从第一版就带手机外壳**（内置两套舞台已带，自建的照抄）：画面关在和屏幕一样大的固定容器里（`position:fixed; overflow:hidden`），缩放按容器真实宽高算，不按 `innerWidth`；viewport 禁缩放；竖屏时画面在上、字幕大字在下；触屏左侧上一页、右侧下一页、能左右滑、有翻页按钮。细则见 `references/ship.md`「手机和微信」。验收用 `shoot.mjs --wechat`，它断言 `innerWidth` 等于设备宽度，过不了就是没关住。

   - **竖屏要单独构图，不能把横屏缩小了放上去**。外壳关住了只说明不白屏；把 16:9 整张缩到 390 宽，画面只剩一条，字只有 7–10px，下面空一大块，手机上照样看不了。竖屏预算（`references/ship.md`「手机竖屏预算」有细则和各类舞台的做法）：
     1. 每拍先定「手机上看哪一块」，也就是分镜逐拍表的「竖屏焦点」：观众不听口播要看懂的那件东西，手机上要把它放大到占屏宽六成以上。
     2. 画面区不少于屏高的 55%，字幕紧贴在画面下面，翻页控件放在底部；整屏任何一段空白不超过屏高的 12%；顶部章节条放不下时收成一行「当前章 · n/N」。
     3. 屏幕上看得见的字都不小于 12px（按 390 宽量），焦点那件东西如果是大字、大数字，不小于 16px，不被屏幕边切掉。`shoot.mjs --wechat` 每步都量 DOM 文字，告警清零才算过；故意保留的装饰小字写进施工报告。画进 canvas 的字量不到，靠眼看手机联系表。
     4. 横屏手机和电脑不动：改竖屏前后，电脑上截的图要一致。

3. **演播准备与红线复扫**：
   - 现场本地离线怎么打开、全屏与翻页方式；
   - 红线词怎么复扫（纯文本源码直接跑 `python3 $K/scripts/deck.py scan <文件> --redlines talk/redlines.txt --only redlines`；非文本工具列明人工核查步骤）；
   - 是否需要发布成公开链接及部署方式。

## 当前舞台选项

| `--stage` | 说明 | 入口 |
|---|---|---|
| `acrylic-bricks`（默认） | 内置 Three.js 亚克力乐高单文件舞台 | `stages/acrylic-bricks/STAGE.md` |
| `flow-cinema` | 内置 Google Flow 电影分镜舞台（2K 无字静帧 + Veo 首尾帧转场 + HTML 活字/证据展板） | `stages/flow-cinema/STAGE.md` |
| `custom` | 本场自适配其他高表现力工具 | 本场 `stage/stage-guide.md` |
| `none` | 只要讲稿、没有屏幕，跳过下半场 | — |
