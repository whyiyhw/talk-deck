# 舞台：亚克力积木（`acrylic-bricks`）

默认内置的高表现力舞台，面向 `deck.py new --stage acrylic-bricks`（缺省即选它）。整场是一个连续的 Three.js 三维场景，讲者按一下走一拍，镜头推拉摇移，半透明亚克力砖落下、平移、倒下、变色。

## 1. 定位与能力边界（分镜前必读）

- **擅长**：连续 3D 场景与镜头运动、架构与流程演进、问题↔解法同机位对照（只改一处）、有名字的概念固定造型（台阶、黄线、拱门、拦杆）、面积占比表达（砖田）、单文件离线 HTML 兼顾桌面投屏与微信竖屏（竖屏单独构图：顶条一行、机位自动取景、字幕带固定）。
- **不擅长**：高密度真实产品 UI 截图、长段代码 diff、复杂多系列图表或明细表。遇到这类内容，立项时改选 `--stage custom` 用 2D 交互网页或其他高表现力工具，不用积木硬搭。
- **视觉基线（冻结）**：亚克力透射材质、棚拍打光、`#F4F6F9` 浅灰底、Avenir Next 配 PingFang SC、左下字幕 + 右上主舞台 + 顶部章节条；七色唯一语义（黄=我和人的动作，蓝=干活 AI，品红=验收 AI，深灰=机器和程序机关，绿=通过/解法，红=错/问题，磨砂/透明=中性）。材质参数（`setMat`、`makeMat`、打光）不动，调优遵循 `references/style.md` 基线并排规矩。
- **保底版降级**：来不及或升级做不完的拍，降成「字幕大字 + 简单积木 + 现成机位」，保证到点能演、能过 `audit`。

## 2. 施工与工具

动手前读 `stages/acrylic-bricks/build.md`。起步模板在 `stages/acrylic-bricks/deck-starter-src.html`；两阶段并行施工用 `stages/acrylic-bricks/templates/vocab-brief.md`（第一阶段冻结 `deck-base-src.html`）和 `stages/acrylic-bricks/templates/group-brief.md`（第二阶段分组写 `frag-<组>-*`）。

three.js r168 不随 skill 入库，放工作区 `<工作区>/vendor/three.module.min.js`（工作区见 `deck.py config`），缺失时 `deck.py` 用 npm 取。

```bash
python3 $K/scripts/deck.py new <年-月>-<短名> --title 标题 --speaker 讲者 --desc 一句话简介
python3 $K/scripts/deck.py build deck/deck-src.html      # 内联 three.js，生成双击可开的 deck.html
python3 $K/scripts/deck.py part <组> --dir deck           # 并行施工：生成只含该组的预览 deck-<组>.html
python3 $K/scripts/deck.py merge --dir deck               # 合并底稿与全部片段 → deck-src.html + deck.html
python3 $K/scripts/deck.py datauri <图片>                 # 致谢二维码等图片转 data URI 内联
```

## 3. 舞台专属验证与发布

在 `references/verify.md` 通用验证（肉眼看图、静音观众读图、基线并排、讲者试讲）之外，本舞台额外跑：

```bash
python3 $K/scripts/deck.py audit deck/deck.html                                       # 1600×900 版面 + WebGL + 逐步播放
node $K/scripts/shoot.mjs deck/deck.html --out shots/vN --sheet                       # 桌面 1600×900 真 GPU 截图 + 联系表
node $K/scripts/shoot.mjs deck/deck.html --trans 3:4 --out shots/trans --sheet        # 成对拍过渡中途帧（不覆盖整场联系表）
node $K/scripts/shoot.mjs deck/deck.html --wechat --out shots/m --prefix m- --sheet   # 微信真手机模拟（断言 innerWidth）
```

部署走 `references/ship.md` 的 Cloudflare 静态站点方案（网页放 `deploy/public/`，配置文件不入 `public/`，发布后线上逐字节比对与手机截图）。

## 4. 本舞台踩过的坑

- **沿着自己的技术诊断调材质。** 诊断「透射材质像肥皂」后连调几轮，丢失透射柔光，讲者看完说不如原来的。→ 基线放对比图第一格，讲者认可新方向前不开第二轮。
- **验收色和干活色分不开。** 透射材质下紫色容易偏蓝。→ 相近颜色先出并排测试图。
- **合并后才露出来的过程穿帮。** 立板还没倒地上的影子先红了、致谢页接着上一步转出画面。→ 逐步截图是瞬时到位的，接缝和成对拍必用 `shoot.mjs --trans` 截中途帧；引擎层面问题改在底稿 `deck-base-src.html` 里再重合并。
- **合并脚本或写错键导致的语法/运行错。** 新机位行尾带注释被直接往后拼会语法错误；写错机位键、颜色键以前只报「读不到 az」。→ `part`、`merge` 已静态查机位键与步号标记，自检逐步报出出错的键名；合并后仍必跑 `audit`。
- **手机适配只把视口改小截图就发布，真机整页白屏。** 缩放前的宽画布撑大视野，尺寸计算越算越大。→ 舞台锁进 `#vp` 固定容器，验证必用 `shoot.mjs --mobile` 或 `--wechat` 并断言 `innerWidth`。
- **全屏 16:10 没铺满。** 固定按 16:9 缩放时 MacBook 会留边。→ 引擎已按屏幕实际比例铺满，更方屏幕自动放宽视角，验证时多截几个屏幕比例。
- **手机竖屏把横屏缩小了放上去，等于没做。** 第一场竖屏时 16:9 画面缩在上半屏一小块，标签 10px、章节条 8 个章名挤成两行，字幕下面空一大块。→ 竖屏单独构图：顶条一行、画面区 ≥55%、字幕带按最长那拍预留、机位自动取景（细节见 `build.md`「机位」）；验收看 `shoot.mjs --wechat` 告警清零，再遮住字幕看手机联系表。
- **自动取景按一段步的合集取景，内容差别大的步会被带小。** 一段里后面的步长出更多东西时，前面的步只占画面一角。→ 给前面那几步加 `mcam` 单独取景；问题拍和解法拍这种要对照的，保持同一段。
