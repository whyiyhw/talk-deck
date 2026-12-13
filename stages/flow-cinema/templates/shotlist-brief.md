# Flow 投拍表与制作简报

把已定稿的 `talk/storyboard-v<N>.md` 拆成可送给 `gflow` 的关键帧清单与少量首尾帧转场清单。写完存成 `<场目录>/stage/shotlist.md`。

## 1. 全局美术锚点（全场锁死，不逐拍乱改）

- **真实参照物**：<从 style/ 认可的基线抄，如：1970s 实拍建筑模型棚拍，浅暖灰纸板质感，柔光顶灯>
- **固定色调与镜头**：<4-6 个主色 / 35mm-50mm 镜头语言 / 构图留白规则：左下 1/3 留相对平静暗区或留白给字幕>
- **全局负向约束（每条 prompt 结尾固定附带）**：`no text, no words, no letters, no numbers, no logos, no UI overlays, calm darker negative space at bottom-left`

## 2. 角色与资产登记表（同项目作用域内复用）

| 代号 / `@Name` | 是什么（去标签长相） | Flow project_id | Flow character/entity_id | 基准图路径 |
|---|---|---|---|---|
| `@Hero` | | | | |

## 3. 逐拍 16:9 无字关键帧清单（L1，先全量出图过静音读图）

模型优先用 `gflow_list_models` 里 `retires_on: null` 的在役模型（如 `nano3` 或 `nano2`），生成后必要时走 `gflow_upscale_image(scale="2k")` 免费直连放大。

| 步号 | 目标文件 (`stage/media/`) | 参考图 / `@角色` | 16:9 无字英文 Prompt | `tone` (`dark`/`light`) | `evidence` 展板? | HTML 叠加标签（`tags`） |
|---|---|---|---|---|---|---|
| 1 | `s01.jpg` | 基线锚图 | | `dark` | 无 | 无（封面标题） |
| 2 | `s02.jpg` | | | `dark` | 无 | |

## 4. Veo 首尾帧转场清单（L2/L3，最后一步、预算确认后再抽）

**前置条件**：全片静态关键帧已过 `deck.py audit`、`shoot.mjs` 联系表与静音观众读图，讲者认可静态构图。

| 起止步号 | 目标文件 (`stage/media/`) | 首帧 (`initial_frame`) | 尾帧 (`end_frame`) | 镜头与运动描述（4–6 秒英文 prompt） | 模型与预估额度 |
|---|---|---|---|---|---|
| 2 → 3 | `t02to03.mp4` | `s02.jpg` | `s03.jpg` | | `omni_1_2_flash` / `veo_3_1_lite` |

> **注意**：`gflow_generate_video(mode="i2v")` 严禁同时传 `reference_images` 或 `reference_entities`（参数互斥）；生成前先调 `gflow_auth_status` / `gflow_get_credits`，向讲者报预算并等确认后再跑，调用必传 `max_credits`。
