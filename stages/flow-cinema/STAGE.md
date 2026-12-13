# 舞台：Google Flow 电影分镜（`flow-cinema`）

第二套内置高表现力舞台，面向 `deck.py new --stage flow-cinema`。用 Google Flow（`gflow` MCP，0.116.0+）生成统一美术基线的无字 2K 关键帧和少量首尾帧转场视频，再套极薄的 HTML 播放器负责中文字幕、精准数字、场上标签与原生 2D 证据展板。

## 1. 定位、三档梯度与能力边界（分镜前必读）

- **三档做法（默认按 L2 规划，来不及退 L1）**：
  - **L1（零 Veo 额度，只花每日生图配额）**：全片统一画风的 16:9 无字 2K 关键帧（`gflow_generate_image` + `gflow_upscale_image(scale="2k")`）+ HTML 字幕/数字/标签叠层 + 轻微推镜过渡。
  - **L2（推荐甜点档，少量 Veo 额度）**：在 L1 基础上，挑 **4–8 处**章节切换或「问题 → 解法」对照跳拍，用 `gflow_generate_video(mode="i2v", aspect="16:9", initial_frame=上一拍关键帧, end_frame=下一拍关键帧, duration=4..6, max_credits=...)` 生成首尾帧过渡短片；讲者按下一页先播过渡再像素级定格在下一拍静图（支持随时按键打断直接到位）；可选配 `gflow` 音效。
  - **L3（高规格大会混编）**：同一播放器内，故事/隐喻拍用 Flow 关键帧与视频，真实产品/代码/数据拍通过每步 `evidence` 字段直接切入原生 2D 高清证据展板（真 UI 截图、高亮代码 diff、SVG 图表）；会后同一份分镜素材可另行接 `gflow_voice_tts` + `gflow_video_assemble` 剪成回顾视频。
- **硬铁律**：
  1. **Flow 只画无字画面**：禁止让生图/视频模型画中文字、精准数字、代码或 UI 截图；字、数字、标签与真 UI 截图全部交给 HTML 叠层或 `evidence`。
  2. **先静态闭环，最后才生视频**：必须等逻辑拍板 → 文案冻结 → 全片静态关键帧出图并过完 `deck.py audit`、`shoot.mjs` 联系表与静音观众读图 → 讲者认可静态构图与预算后，才调用 `gflow_generate_video`。
  3. **留白**：生图提示词明确保留左下角相对平静的暗区或留白，给左下字幕让位；需要放右半屏 `evidence` 的拍，主视觉偏左中。
  4. **只用在役模型**：调用前先查 `gflow_list_models`，只选 `retires_on` 为 `null` 的模型（如生图 `nano3`/`nano2`，视频 `omni_1_2_flash`〔带 `end_frame` 最长 10 秒〕或 `veo_3_1_lite`），不用已退役模型。
  5. **额度与防双扣**：付费视频生成前必先跑 `gflow_auth_status` / `gflow_get_credits`、向讲者报预算并等确认、调用必带 `max_credits`；若失败信封 `charged` 为 `maybe` 或 `yes`（`next_action: reconcile`），**绝不自动重发**，先核 Flow 项目防双扣。
  6. **只用注册 MCP 工具**：调 `gflow_*` MCP 工具而非 shell `gflow`；`out_file` 落允许输出目录后再移入本场 `stage/media/`。
- **保底版降级**：时间或额度不够时，整场停在 **L1（纯 2K 无字静帧 + HTML 叠层 + 推镜）**，不生转场视频。

## 2. 施工步骤与目录约定

1. 跑 `python3 $K/scripts/deck.py new <场目录> --stage flow-cinema --title 标题 --speaker 讲者 --desc 一句话简介`，生成 `stage/deck.html`（来自 `stages/flow-cinema/player-starter.html`）与 `stage/media/`。
2. **定美术锚点**：出 1–3 张基线印象图（如需固定人物，先在 Flow 建好 `@Character`），并排给讲者认可。
3. **写投拍表并出静帧**：按 `stages/flow-cinema/templates/shotlist-brief.md` 写出 `stage/shotlist.md`；用同一 Flow 项目管理素材（借助 `@Name` / `reference_images` 保持人物与材质一致），批量生成 16:9 无字静帧，必要时跑 2K 免费直连放大，存进 `stage/media/s01.jpg`…。
4. **装进播放器并做静态验收**：把每拍的 `ch`、`bg`、`tone`、`say`、`tags`、`evidence` 和口播 `n` 填进 `stage/deck.html` 的 `STEPS`；跑完 `audit`、`shoot.mjs`、静音观众读图，讲者看过静帧联系表并确认。
5. **生成少量首尾帧转场（L2/L3）**：只对核准的那 4–8 对拍用 `i2v`（`initial_frame` + `end_frame`）出 MP4 存 `stage/media/t03to04.mp4`，填入对应步的 `transFromPrev`，再用 `shoot.mjs --trans` 看中途帧。

## 3. 验证、演播与发布取舍

播放器已内置 `window.__deck`、`?audit=1`（同时检查每步非空 `bg` 关键帧图片是否加载成功）、`?autoplay=1`、`?notes=1`、`?touch=1` 与 `?lite=1`（微信轻量静图模式，跳过视频只看静帧）：

```bash
python3 $K/scripts/deck.py audit stage/deck.html                                       # 1600×900 版面 + 缺图检测 + 逐步播放
python3 $K/scripts/deck.py scan stage/deck.html --redlines talk/redlines.txt --only redlines
node $K/scripts/shoot.mjs stage/deck.html --out shots/vN --sheet                       # 桌面 1600×900 联系表
node $K/scripts/shoot.mjs stage/deck.html --wechat --out shots/m --prefix m- --sheet   # 微信真手机模拟
node $K/scripts/shoot.mjs stage/deck.html --trans 2:3 --out shots/trans --sheet        # 转场中途帧
```

- **本地演播**：无视频（L1）直接双击打开 `stage/deck.html`；带多段 MP4（L2/L3）推荐在本场 `stage/` 目录起 `python3 -m http.server 8765 --bind 127.0.0.1`（只绑本机，制作目录不暴露给同一 Wi-Fi 的人）后浏览器全屏打开 `http://127.0.0.1:8765/deck.html`（保证视频 Seek/Range 流畅）。
- **会后公开链接取舍**：带视频的整场通常 20–100MB，不强压进单个 HTML。部署静态站点时**不要整目录拷 `stage/`**（`shotlist.md` 投拍表、生图提示词、没用上的素材会一起公开），用 `deck.py package`：只打入口和 `STEPS` 里实际引用的关键帧与视频，旧包整包备份，部署后 `deck.py livecheck` 逐个核对（`references/ship.md`）。给微信传播的链接可加 `?lite=1` 走极速静图版。

## 4. 本舞台踩过的坑

- **让 AI 在图里直接画中文字或数字。** 必然出现错字、篡改数字且改字只能重抽。→ 文字、数字、标签与真实截图全部走 HTML 叠层或 `evidence`。
- **构图未定就先抽 Veo 视频。** 一改分镜或删一拍，视频额度全浪费。→ 必须等静态关键帧过完静音读图并由讲者确认构图后，最后一步才抽视频。
- **`i2v` 首尾帧混传 `reference_images` 或 `reference_entities`。** 会被 `gflow` 校验直接拒绝（两者互斥）。→ 角色与画风一致性在静帧阶段通过 `nano3`/`nano2` + `@Character` 锁定，拿到定稿首尾两张静帧后再纯用 `initial_frame` + `end_frame` 做 `i2v`。
- **生成报错或超时盲目重试导致双倍扣费。** 失败信封带 `charged: maybe/yes` 与 `next_action: reconcile` 时，Flow 可能已经接单。→ 绝不自动重发，先查 Flow 项目列表确认媒体是否已生成。
- **转场视频结尾与下一拍静图不接或黑闪。** 只传 `initial_frame` 不传 `end_frame` 时结尾不可控。→ 转场必传 `end_frame`，播放器在下层先预加载 `bg` 静图再结束视频层，讲者也可随时按键跳过。
- **为手机竖屏单独重抽一套 9:16 视频。** 成本翻倍且维护两套资产。→ 复用同一套横屏素材：竖屏画面区加高到约屏高 55%，关键帧按高度铺满、横向按每步的 `fx` 取景（0 靠左、50 居中、100 靠右，就是分镜的「竖屏焦点」），标签的 `at` 自动换算，裁到画面外的标签不显示；下方字幕与展板。
- **竖屏只放一条 16:9 画幅**（0.7.0 前的模板）。390 宽只有 220px 高，占屏高不到三成，标签和展板字 6.5–10px。→ 按 `references/ship.md`「手机竖屏预算」：主体偏在一侧的拍写 `fx`，`shoot.mjs --wechat` 的字号告警清零。
