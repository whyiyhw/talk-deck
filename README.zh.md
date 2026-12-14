# talk-deck

**按拍电影的办法做一场现场演讲——逐拍口播稿、视觉分镜与高表现力网页舞台（桌面端 + 手机竖屏单独构图），打包成可直接安装的 Agent Skill。**

<p align="center">
  <img src="https://img.shields.io/badge/license-MIT-f5a623?style=flat-square" alt="MIT License">
  <img src="https://img.shields.io/badge/version-0.7.1-2ea043?style=flat-square" alt="v0.7.1">
  <img src="https://img.shields.io/badge/agent--skill-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Cursor-2b2b32?style=flat-square" alt="Agent Skill">
  &nbsp;·&nbsp; <a href="./README.md">English</a>
</p>

> **用本 skill 真实产出的公开案例集：** **[vibecoding.whyiyhw.com](https://vibecoding.whyiyhw.com)**（建议同时用电脑和手机打开体验）

> **说明：** skill 的工作说明（`SKILL.md`、`references/`、`stages/`）以中文写成，agent 可直接照做；`SKILL.md` 的 description 末尾附了英文触发语，方便英文场景命中。

多数「AI 做 PPT」一上来就套模板铺要点。**`talk-deck` 把顺序倒过来**：先定讲者嘴里真正会说的话，再定每一拍观众眼睛看到的唯一一件事，请不看讲稿的静音观众盲读截图验证，最后再打包上线。

---

## 线上成品展示

以下两场完整分享均由 `talk-deck` 从立项做到部署——桌面 16:9 演示与手机竖屏独立构图（不是把横屏整张缩小）：

| 分享与舞台 | 桌面端（16:9） | 手机竖屏（390px） |
|---|---|---|
| **[从 vibe coding 到 vibe working](https://vibecoding.whyiyhw.com/vibe-working/)**<br>内置 `acrylic-bricks` 亚克力积木 3D 舞台（Three.js 单文件） | <img src="docs/media/vibe-working-desktop.jpg" alt="从 vibe coding 到 vibe working 桌面端" width="460"> | <img src="docs/media/vibe-working-mobile.jpg" alt="从 vibe coding 到 vibe working 手机竖屏" width="190"> |
| **[一人赛马场 · Solo Derby 2026](https://vibecoding.whyiyhw.com/solo-derby/)**<br>`custom` 自建 2D 翻牌赔率板交互舞台 | <img src="docs/media/solo-derby-desktop.jpg" alt="一人赛马场 桌面端" width="460"> | <img src="docs/media/solo-derby-mobile.jpg" alt="一人赛马场 手机竖屏" width="190"> |

---

## 适合与不适合

- **适合**：要上台讲的技术分享、大会演讲、产品演示、公开传播的网页舞台与讲稿。
- **不适合**：常规可编辑 `.pptx` 汇报材料、纯文章润色、剪辑成片视频。

### 两层结构

1. **上半场（导演与编剧，舞台无关）**
   `立项 → 试讲原话 → 逻辑稿 → 逐拍口播与冻结字幕 → 视觉分镜`
   顺序不能倒：上一层讲者没认可，不开下一层。
2. **下半场（视觉舞台，可替换）**
   - **`acrylic-bricks`**（内置）：亚克力乐高 3D 单文件引擎，支持竖屏自动取景机位。
   - **`flow-cinema`**（内置）：无字 2K 电影关键帧 + 少量首尾帧转场视频 + HTML 活字与证据展板。
   - **`custom`**：自建 2D 交互网页、Keynote、Remotion 等任意高表现力舞台；网页舞台只要挂上 `window.__deck` 契约，即可直接复用整套截图、手机字号检查与静音读图流程。
   - **`none`**：只要讲稿、没有屏幕。

### 内置质量关卡

- **剧组角色分离（可配置）**：逻辑、文案、分镜、施工、静音观众各用独立上下文——写的人不自验。通过 `~/.config/talk-deck/config.json` 可自由指派 `subagent`、`speaker`、外部 CLI（`cli:<命令>`）或网页模型；**零配置也能直接跑**（默认全用 `subagent`）。
- **静音观众盲读**：全新上下文的静音观众（`agents/talk-blind-reader.md`）**只看截图、不给讲稿**，逐拍复述自己看懂了什么，提前暴露「自己觉得很妙、观众根本看不懂」的画面。
- **真 GPU 截图与手机字号机械闸（`scripts/shoot.mjs`）**：直连本机 Chrome/Chromium（CDP）逐拍截图、截转场中途帧、模拟微信/手机竖屏，并机械检查每一拍屏上实际渲染字号（`≥ 12px`）及是否被屏幕四边裁切。
- **最小化发布打包与线上核验（`scripts/deck.py`）**：`package` 只打入口与实际引用的本地资源（草稿与素材不进包）并自动备份旧包；`livecheck` 部署后按清单逐个下载比对 SHA-256。

---

## 安装

### 方式一：通过 `skills` CLI（推荐）

```bash
npx skills add whyiyhw/talk-deck
```

### 方式二：直接 `git clone`

克隆到你所用 Agent 工具的 skills 目录（Claude Code / Codex / Cursor / Antigravity 均支持）：

```bash
# Claude Code
git clone https://github.com/whyiyhw/talk-deck.git ~/.claude/skills/talk-deck

# 或通用 skills 目录
git clone https://github.com/whyiyhw/talk-deck.git ~/.agents/skills/talk-deck
```

可选（Claude Code 用户）：把内置的静音观众子代理定义安装到 `~/.claude/agents/`：

```bash
python3 ~/.claude/skills/talk-deck/scripts/deck.py agents
```

---

## 快速开始

1. **开工前自检环境**（只读检查 Python、Node 22+、Chrome/Chromium、Three.js 与剧组配置）：

   ```bash
   # K = 已安装的 talk-deck 目录（装在别处就改这一行）
   K=~/.claude/skills/talk-deck
   python3 "$K/scripts/deck.py" doctor --stage acrylic-bricks
   ```

2. **直接对你的 Agent 说**：

   > 「用 talk-deck 帮我准备一场 20 分钟的分享，主题是 XXX。」

   Agent 会先建好本场工作区（默认 `~/talk-deck/talks/YYYY-MM-短名/`），带你过立项单和试讲原话，依次产出逻辑稿、讲稿、分镜稿，搭建舞台、跑截图和静音读图，最后打包上线。

### 常用命令

```bash
K=~/.claude/skills/talk-deck   # 装在别处就改这一行

# 新建一场分享（--stage 可选 acrylic-bricks | flow-cinema | custom | none）
python3 $K/scripts/deck.py new 2026-12-my-talk --stage acrylic-bricks --title 标题 --speaker 讲者

# 查看当前生效的工作区与剧组配置
python3 $K/scripts/deck.py config

# 扫描讲稿：红线词、未清【待讲者确认】、按口播段估算时长
python3 $K/scripts/deck.py scan talk/script-v1.md

# 构建单文件 HTML（积木舞台）
python3 $K/scripts/deck.py build deck/deck-src.html

# 自检并截取桌面端 + 手机竖屏联系表
python3 $K/scripts/deck.py audit deck/deck.html
node $K/scripts/shoot.mjs deck/deck.html --out shots/v1 --sheet
node $K/scripts/shoot.mjs deck/deck.html --wechat --out shots/m --prefix m- --sheet

# 最小化发布打包 & 部署后逐文件校验
python3 $K/scripts/deck.py package --dry-run
python3 $K/scripts/deck.py livecheck https://your-domain.example/
```

---

## 环境依赖

- **Python 3.8+**（仅用标准库，零 pip 依赖）
- **Node.js 22+**（原生 WebSocket 直连 CDP，`shoot.mjs` 零 npm 依赖）
- **Chrome 或 Chromium**（网页舞台自检与真 GPU 截图；按 `CHROME` 环境变量 → 常见安装路径 → `PATH` 自动查找）
- **Three.js**（仅 `acrylic-bricks` 舞台需要，`deck.py` 自动定位或通过 `npm` 获取）

---

## 可选外部工具（都不是必需）

零配置即可直接跑（默认全用 `subagent`、默认舞台 `acrylic-bricks`）。下表是可选的增强项，完整清单与没有时的退路见 [`references/crew.md`](./references/crew.md)「可选外部工具与退路」：

| 工具 / 联动 | 用途 | 没有时 |
|---|---|---|
| `subagent`（默认） | 五个剧组角色都能演 | 当前 agent 自带，无需配置 |
| `web-gemini` skill | 外部模型写手 / 静音观众（浏览器 Gemini） | 用 `subagent` 或自配 `cli:<命令>` |
| `cli:<命令>` | 任意无头 CLI 当外部模型（如 `claude -p`、`codex exec -`） | 用 `subagent` |
| `gflow` MCP（0.116.0+） | 仅 `flow-cinema` 舞台出关键帧与转场视频 | 用默认 `--stage acrylic-bricks`、`custom` 或 `none` |
| 生图工具（`gflow` 的 `nano3`/`nano2`、`codex-imagegen` 等） | 换风格阶段出印象图 | 跳过印象图，用文字筛出的方向做样片 |
| `anti-generic-design` skill | 换风格时的多样性与去模板味参考 | 守 `references/style.md` 的三条硬要求与禁用清单 |

---

## 目录结构

```text
.
├── SKILL.md                  # Skill 主文档与全流程说明
├── CHANGELOG.md              # 版本记录
├── agents/                   # 内置静音观众子代理定义（talk-blind-reader）
├── assets/                   # 配置示例与立项/逻辑/文案/分镜/复盘模板
├── references/               # 完整指南：logic / copy / storyboard / style / crew / stage-contract / verify / ship / pitfalls
├── scripts/
│   ├── deck.py               # 建场、配置、自检、扫描、构建、合并、审计、打包、线上校验
│   ├── shoot.mjs             # 真 GPU Chrome 截图与手机字号/溢出机械检查
│   └── test_deck.py          # 标准库单元测试
└── stages/
    ├── acrylic-bricks/       # 内置亚克力积木 3D 舞台起手式与模板
    └── flow-cinema/          # 内置 Google Flow 电影分镜播放器与模板
```

---

## 开源协议

[MIT](./LICENSE) © 2026 whyiyhw
