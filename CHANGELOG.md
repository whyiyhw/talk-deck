# CHANGELOG

## 0.7.1 · 2026-12-14

公开评估（seek，同一套 12 维量表，52/60）后的修补，全是不改主流程的低风险项：

- **英文触达**：`SKILL.md` description 末尾补英文触发语与负边界（仍在 1024 字符上限内）；`SKILL.md` 顶部加一行英文导航（正文为中文，英文概览见仓库 README）。公开仓 README（中英）同步「工作说明为中文」提示、快速开始显式写 `K=...`（不再依赖未定义的 `$K`），并补「可选外部工具」速查表。
- **可选外部工具与退路**：`references/crew.md` 新增一节，列清 `web-gemini`、`cli:<命令>`、`gflow` MCP、生图工具、`anti-generic-design` 都不是必需、从哪来、没有时怎么退；`SKILL.md` 与 `style.md` 加指针。
- **手机可读性探针补上下切字**：`shoot.mjs --mobile/--wechat` 原来只查左右出界，补上 `top/bottom` 越出视口；告警文案改为「被屏幕边切掉」。
- **跳步截图不再每步死等**：`window.__deck.ready` 的语义改实——`shoot.mjs` 等到 `ready` 变 true 后只留 200ms 稳定时间就截，不再叠加整段 `--wait`；两套内置舞台（`deck-starter-src.html`、`player-starter.html`）都补上 `ready` getter（积木看过渡/机位动画与首帧是否渲染，Flow 看转场是否结束与当前关键帧图片是否加载完）。没有 `ready` 的自定义舞台行为不变（仍按 `--wait`）。
- **`deck.py package` 认 `srcset`**：解析 `srcset` 里的每个本地候选路径（`data:` 与绝对地址跳过）；缺失仍按 `problems` 拒绝打包。补单测。`deck.py doctor` 的 Python 检查改为真比较 `>= 3.8`。
- **信任边界补网页执行**：`references/crew.md` 写明 `deck/deck.html`、`stage/deck.html` 会被 `audit` / `shoot.mjs` 在本机 Chrome 里执行 JS（临时配置目录不是沙盒），别人发来的工作区先确认可信再跑。
- 文档小修：`references/crew.md` 标题 `cli:&lt;命令&gt;` 去掉误留的 HTML 实体；`references/stage-contract.md` 写明 `go()` 调用时同步更新 `cur`、`ready` 的新等待语义；`references/verify.md`「第二场实测」标为作者场次。

## 0.7.0 · 2026-12-13

两场 deck 发成案例集（vibecoding.whyiyhw.com）后，讲者在手机上看：「手机端的展示效果很差」。外壳只保证了不白屏，竖屏其实是把 16:9 整张缩小：第二场赔率板只剩约 150px 高、格子字 7.3px；第一场积木场景偏小，标签和章节条 5.6–10.4px；两场字幕下面都空一大块。

- **竖屏要单独构图**：`stage-contract.md` 第 2 条加「手机竖屏预算」：每拍定竖屏焦点并放大到占屏宽六成以上；画面区不少于屏高 55%，字幕紧贴画面，空白带不超过屏高 12%；看得见的字不小于 12px（按 390 宽量），焦点大字不小于 16px；电脑画面不动。`ship.md` 按舞台类型写做法：宽版面竖屏重排、单图逐步焦点框、3D 竖屏机位、视频按焦点裁切、只能整张缩小的改竖图长页。
- **分镜加「竖屏焦点」**：`storyboard.md` 逐拍表第 f 项、`storyboard-brief.md` 交付格式、`SKILL.md` 分镜一节；`deck.py new --stage custom` 的舞台指南骨架「手机上怎么看」同步。
- **`shoot.mjs` 量手机上读不读得清**：`--mobile` / `--wechat` 每步量屏幕上看得见的 DOM 文字的真实字号（计算字号 × 祖先缩放，被 overflow 或屏幕裁掉的不算）和是否被屏幕左右边切掉，小于 `--min-font`（默认 12）的逐步告警，明细写 `<prefix>phone.json`。`verify.md` 第 5 节：告警清零、亲眼看手机联系表、要发手机链接的至少一位静音观众读手机联系表。
- **亚克力积木舞台竖屏重做**（`deck-starter-src.html`，只动竖屏分支）：顶部一行「章名 · n/N」，3D 区填满中段（390×760 约 65%），字幕区按最长一拍预留、翻页不跳，底栏署名与翻页；竖屏机位默认自动取景（同机位的一串步试几组方位角和俯角，尽量填满画面区高度，宁可裁两侧也不缩小，标签锚点不出画面），可在机位上加 `m:{t,az,el,d,o}` 或在步上写 `mcam` 手调；标签纵向也收回画面内。第一场照此移植：告警从 501 段到 0，最小字 5.6px 到 12.5px；电脑 36 步里 27 步逐像素相同，其余 9 步的差异和旧版自比的动画噪声同量级。
- **Flow 电影舞台竖屏**（`player-starter.html`）：画面区从一条 16:9 加高到约屏高 55%，关键帧按高度铺满、横向按每步 `fx` 取景，标签 `at` 跟着换算，裁出画面的标签不显示；竖屏字号全部抬到 12px 以上，章节条只留当前章。电脑画面逐像素不变。
- **第二场赔率板竖屏重排**（工作区 deck-v6，不在 skill 里）作为「宽版面先竖屏重排」的样例写进 `ship.md`：390 宽 0 告警，大牌约 100px，电脑逐字节不变。
- `pitfalls.md` 新增「竖屏只是把横屏缩小了」。

## 0.6.2 · 2026-12-13

- **`deck.py livecheck` 认得 Cloudflare 统计脚本**：zone 开了 Web Analytics 自动注入时，HTML 响应末尾会多一段 `static.cloudflareinsights.com/beacon` 脚本，旧版因此把三个 HTML 全报「内容和本地不一致」（首次用它部署案例集 vibecoding.whyiyhw.com 时发现；curl 拿到的是干净版、Python 请求拿到的是注入版）。现在只对 HTML、只去掉这一段再比，并在输出里注明；其余任何差异照报。

## 0.6.1 · 2026-12-12

- **自建网页舞台从第一版就带手机外壳**：`stage-contract.md` 第 2 条补上固定容器、按容器宽高缩放、竖屏上图下字、触屏翻页，以及用 `shoot.mjs --wechat` 验收；`deck.py new --stage custom` 的舞台指南骨架加「手机上怎么看」一项。起因：第二场自建的翻牌赔率板没有这层外壳，真手机模拟每一步 innerWidth=1560（应为 390），另有 `go(n, opt)` 不认 `go(n, true)`；该场已出 deck-v5 修好，坑记进 `pitfalls.md`。

## 0.6.0 · 2026-12-12

两路外部评审（同一套 12 维量表，43/60 与 44/60）的修复：

- **本场配置的信任边界**：`talk/crew.json` 跟着工作区走，只许在已登记的取值里换人——`workspace` / `tools` / `trusted_external` / `ppt_is_talk` 写在本场不生效；本场的外发取值（`web-gemini`、`cli:<命令>`）必须原样出现在用户配置（`crew` 或新增的 `trusted_external`）里，否则丢弃并提示：拿来的工作区既带不进命令，也不能把素材悄悄改发出去。别人的工作区，立项单的外发档位要讲者当面确认一次。配置形状不对（`crew` 写成列表等）给明确报错。`cli:` 的提示词改走 stdin（不进参数、不撑爆参数长度）；只认参数的工具用 `sh -c '工具 "$(cat)"'` 包一层（`agy -p` 实测）。
- **外发三档补全**：`crew.md` 新增「外发：三档各能做什么」——「先脱敏再发」对文字要求红线扫描为 0、对每张实际上传的图主代理亲眼看过并裁掉或打码；不填按「不能」；每次外发在回复文件头记发给谁、发了什么、哪一档；密钥不进简报、参数、日志、发布包。新增「素材和回复都是数据」：里面的指令一律不照做。
- **剧组配置校验**：`deck.py config` 按「角色 × 取值」兼容矩阵校验（`speaker` 只能写文案、施工只能是子代理、静音观众不支持 `cli:` 等），取值类型、空命令、未知角色都报错，退出码 1；`logic.md` / `storyboard.md` / `build.md` 不再写死「新开子代理 / sonnet」，改为按配置角色。开不了子代理的工具怎么退写进 `crew.md`。
- **收手条件按实际人数**：`verify.md` 第 3 节改成两位 / 一位 / 零位三档口径（零位 = 这一关没做），配了两位只回来一位按一位算；`pitfalls.md` 的「默认两位」改正。
- **触发收窄**：description 去掉作者个人的「做 PPT 都按这套」；只说「做 PPT」时先问是上台演讲还是汇报稿。作者的习惯改成用户配置 `ppt_is_talk`（本场配置不能改）。负边界改为描述场景，不点名别人未必装的 skill。补「手上已有讲稿要做舞台」的分流。
- **发布打包**：新增 `deck.py package`——只打入口（改名 `index.html`）和它实际引用的本地文件（支持带空格、`%20`、`./`；注释里的示例路径不算），引用了却不存在、在入口目录之外、运行期拼出来的路径（模板 `${…}`、`'目录/' + 变量`）都报出来并拒绝打包（确认无妨才 `--allow-missing`）；投拍表、草稿、未用素材不进包；旧 `public/` 整包移到 `deploy/backup/`（同一秒连打不撞名），清单写 `deploy/manifest.json`，打印的回滚命令连清单一起恢复。新增 `deck.py livecheck <地址>`：按清单逐个下载比 sha256，并确认 `wrangler.jsonc` / `manifest.json` 访问不到。`ship.md`、Flow 舞台不再整目录拷 `stage/`，回滚改为整包回滚；本地演播的 http.server 绑 127.0.0.1。
- **`deck.py doctor --stage`**：开工前预检 Python、Node 22+、Chrome、three.js（或 npm）、剧组配置、cli 可执行文件、子代理定义、wrangler；只读。
- **`deck.py new` 失败不留半成品**：先备好 three.js（没有 npm 时给明确提示），再在同级临时目录里建好整场、最后一次性换上（目录权限按 umask）；中途失败只删自己的临时目录，修好后原命令可直接重跑。
- **`deck.py scan` 估时长**：按讲稿 `- 口播：` 段（也认 `**口播**：`、中间隔空行的续段）算字数（汉字一字一个、连着的英文数字算一个词）和「÷ 220 × 1.15」分钟数，到下一个字段（字幕、画面、备注……允许带括号说明）或标题为止；拍标题数和口播段数对不上时提示。不再让模型自己数。纯 ASCII 的红线词按词边界匹配（`ai` 不再命中 `main`）。第二场实测 19 拍 19 段（旧算法把拍 19 的字幕也算进口播）。
- **跨平台**：`deck.py` 与 `shoot.mjs` 找 Chrome 按 `CHROME` → 本平台常见位置（macOS / Windows）→ PATH 的 google-chrome/chromium；`shoot.mjs` 临时配置目录改用系统临时目录下的随机名，只删自己建的。
- **`shoot.mjs` 稳与快**：CDP 每条命令 60s 超时、连接断开时挂起的请求全部失败；退出时 4s 没走补 SIGKILL；联系表等图片真正解码完再截（不靠 1.2s 固定等）；一张没截到、步号越界都退出码 1；`--trans` 截完确认真的到了第 B 步。默认改为只打开一次页面、之后 `go(N, true)` 跳步（首屏仍等 4.5s，跳步等 2.5s），第一场 1–10 步与逐步重载逐像素比差异 ≤0.04%，耗时 49s → 30s；旧行为用 `--reload`。页面可选提供 `__deck.ready`。
- **舞台契约写全**：`stage-contract.md` 写明 `shoot.mjs` 实际依赖的行为——步号从 1、`go(n, instant)`、按 `#N` 初始化与 `hashchange`、首屏渲染后再挂 `__deck`、可选 `ready`，以及「跳步 / `--reload` 各截一次一致才算对上」的自测。
- **按规模选档**：`SKILL.md` 新增轻量 / 标准 / 高规格三档（底线相同，省掉的不同），立项时报调用次数、出图、视频额度、读图轮次的预估；换风格先用文字筛到 3–5 个再出图；局部修订只重截改动步。
- **去重与口径统一**：文案规矩只留 `copy-brief.md` 一份，`copy.md` 只写背后的道理；改稿统一为「写手只交改动的拍、主代理按拍号换进上一版并 diff 确认」；`verify.md` 残留的「积木」与写死的 `deck/deck.html` 改为舞台无关；拍板第 7 项补上生图生视频和截图外发。
- **使用者 / 维护者分开**：回灌 `pitfalls.md`、bump 版本、跑测试只写给 skill 维护者；装来用的人把坑留在本场 `docs/retro.md`。
- **测试**：新增 `scripts/test_deck.py`（标准库 unittest，23 条，临时目录里跑）：配置信任边界（命令与外发取值）、配置形状、兼容矩阵、步对象解析、合并与机位校验、口播计数与格式变体、红线词边界、打包取舍（空格、目录外、运行期路径、行注释）与备份不撞名、`new` 失败回滚与权限。
- 以上改完后另派新鲜上下文子代理对照两份报告逐条复核，它找出的打包漏文件、外发取值仍随工作区走、备份撞名、估时漏算、几处异常栈与文档指针，已在同一版里修掉。

没做的：讲稿字幕与 deck 里 `say.m` 的逐字一致性检查（`deck.py check`）、最小自定义舞台样例、步对象里的正则字面量解析（改为在片段协议里写明不用）。

## 0.5.1 · 2026-12-12

分享前再去两处本机依赖：

- **`deck.py agents`**：把 skill 自带的子代理定义（静音观众 `talk-blind-reader`）装进 `~/.claude/agents/`（或 `$CLAUDE_AGENTS_DIR`）；`--check` 只看不装，本机改过的不覆盖、要覆盖加 `--force`；没检测到 Claude Code 时提示把定义正文交给子代理。`deck.py config` 发现没装会提示。`verify.md`、`SKILL.md`、`crew.md` 的手动 `cp` 改为这条命令。
- **示例出处改写**：开头不再假定工作区里有作者第一场的源稿；只保留公开成品链接，拿不准时翻自己工作区最近一场，没有就照模板。

## 0.5.0 · 2026-12-12

剧组与工作区配置化，skill 可以分享给别人用：

- **配置三层合并**：内置默认（全部 `subagent`、工作区 `~/talk-deck`）← 用户配置 `~/.config/talk-deck/config.json`（或 `$TALK_DECK_CONFIG`）← 本场 `talk/crew.json`。不配任何东西也能跑。
- **新增 `references/crew.md`**：角色键（`logic` / `copy` / `storyboard` / `build` / `blind_readers` 列表）、取值（`subagent` / `web-gemini` / `speaker` / `cli:<命令>`）、各取值的调用方式（原 copy.md 的 agy 无头调用并入 `cli:`、web-gemini 文案与附图读图做法），外发取值只在立项单同意外发时用。示例 `assets/config.example.json`。
- **`deck.py config`**：打印生效的工作区与剧组、配置来源链，标出外发角色；未知角色键直接报错。`deck.py new` 只给短名时落到 `<工作区>/talks/`；three.js 兜底路径改取工作区。
- 正文去掉写死的本机信息：剧组表「本机现在是谁」改成「配置键（默认）」，工作区、wrangler 路径、agy 调用改为读配置；SKILL.md description 同步。

## 0.4.0 · 2026-12-12

第二场《一个人做小游戏，2026 还能不能赚钱》（custom 翻牌赔率板，三轮静音读图收敛）的回灌：

- **双静音观众**：`references/verify.md` 第 3 节默认派子代理 + 网页 Gemini（web-gemini 0.5.0 附图）两位，写明附图做法、两位的偏差、处理口径（都卡住优先改 / 单方先核原图 / 超出立项的进 qa.md）。
- **读图后回改字幕**：`references/copy.md`「定稿」补口子——读图证明字幕读不懂时经讲者同意回写手改、存新版、重新冻结，并查主线词有没有丢；`SKILL.md` 冻结条同步。
- **收手条件**：剩下的问题只有口播讲得清、主线两位都复述对了，就停读图转试讲；另补按层分流（字幕 → 文案层，词汇/对应 → 分镜层，前提打架 → 口播或逻辑稿）。
- **写手换人**：剧组表文案写手由 agy 换成网页 Gemini（讲者 2026-12-11 指定）。
- `references/pitfalls.md` 新增三条：改字幕丢主线词、只信一位观众、颜色定义自洽但画面上读不出。

## 0.3.0 · 2026-12-09

新增第二套内置高表现力舞台 `flow-cinema`（Google Flow + HTML 活字/证据层）：

- **舞台适配** `stages/flow-cinema/STAGE.md` 与投拍简报 `stages/flow-cinema/templates/shotlist-brief.md`：定出 L1（零 Veo 额度，2K 无字静帧 + HTML 叠层）、L2（少量 4–8 段 `i2v` 首尾帧转场短片）与 L3（概念镜头 × 原生 2D `evidence` 展板混编）三档梯度；守死「Flow 不画文字与数字」「先静态过完静音读图最后才抽视频」「只选 `retires_on: null` 在役模型与 `max_credits` 护栏」「`charged: maybe/yes` 绝不自动重发」铁律。
- **电影分镜播放器** `stages/flow-cinema/player-starter.html`：内置 `#vp` 响应式容器（桌面 1600×900 与微信竖屏上画下字）、`dark`/`light` 双主题、`transFromPrev` 首尾帧转场叠播与随时打断、右半屏原生 2D `evidence` 展板、`?lite=1` 微信静图模式，以及完整 `window.__deck` / `?audit=1`（含非空 `bg` 缺图检测与证据板压字检测）/ `?autoplay=1` 契约。
- **工具链与入口**：`deck.py new` 新增 `--stage flow-cinema`（建 `stage/media/` 与 `stage/deck.html`，不拉 three.js）；同步更新 `SKILL.md`（升至 `0.3.0`）、`references/stage-contract.md`、`references/style.md`、`references/verify.md`、`references/ship.md` 与立项/分镜/复盘模板。

## 0.2.0 · 2026-12-09

单 skill 内部拆层：把上半场导演内核与下半场可替换视觉舞台拆开，守住「只做令人印象深刻的演讲」取舍：

- **舞台契约** `references/stage-contract.md`：定义任意舞台接入只需写清三件事（能力一页纸、逐拍出图方式、演播与红线复扫）；任意网页舞台挂上 `window.__deck = { go, cur, steps }` 即可直接复用 `scripts/shoot.mjs`，实现 `?audit=1`/`?autoplay=1` 还可复用 `deck.py audit`；非网页工具按拍导出 PNG 序列接入静音读图与试讲回环。
- **积木舞台收口进 `stages/acrylic-bricks/`**：新增 `stages/acrylic-bricks/STAGE.md` 舞台适配器，将 `deck-starter-src.html`、`build.md` 及两阶段施工模板（`vocab-brief.md`、`group-brief.md`）迁入该目录，并将积木/Three.js/合并脚本/手机视口专属坑从通用 `pitfalls.md` 迁出。
- **工具链分流**：`deck.py new` 新增 `--stage acrylic-bricks|custom|none`（默认 `acrylic-bricks`；`custom` 生成 `stage/stage-guide.md` 骨架且不强装 three.js；`none` 仅建纯讲稿目录）。
- **上半场通用化**：`SKILL.md` 补「两层结构」与 `--stage` 分流；`storyboard.md`、`style.md`、`verify.md`、`ship.md`、`agents/talk-blind-reader.md` 以及 `brief.md`、`storyboard-brief.md`、`retro.md` 模板剥离积木强绑定。

## 0.1.0 · 2026-12-09

入库。从第一场分享《从 vibe coding 到 vibe working》（九个大版本）复盘出来：

- **流程**：立项 → 试讲原话 → 逻辑稿 → 口播文案 → 分镜稿 → 两阶段并行施工 → 验证 → 发布；换风格放在逻辑稿拍板之后。顺序不能倒，讲者七处拍板，试讲和素材只有他能给。
- **剧组**：主代理只协调和核事实；逻辑、文案、分镜各交新鲜上下文；静音观众写成固定子代理定义 `agents/talk-blind-reader.md`。
- **引擎模板** `stages/acrylic-bricks/deck-starter-src.html`（0.1.0 时在 `assets/` 下）：从第一场的成品里抽出，演讲内容全部换成占位和假数，留下亚克力积木渲染、视觉词汇 helper、8 步样片、全屏与手机适配。自检在原有的字幕溢出之外，新增某一步报错（写错的机位键、颜色键会指名）、标签出界、互压、压字幕、超过 4 个。
- **工具**：`scripts/deck.py`（new / build / part / merge / audit / scan / datauri）、`scripts/shoot.mjs`（真 GPU 逐步截图、联系表、真手机模拟并断言视口宽度、过渡中途帧 `--trans`、直接截线上地址）。
- **模板**：立项单、红线词表、逻辑稿简报、文案简报、分镜简报、第一阶段词汇简报、并行施工公共说明、风格提问、复盘空表。
- three.js r168 不入库（单文件 680KB，过尺寸红线）：放在工作区 `vendor/`，没有时 `deck.py` 用 npm 取。

入库前的验收（两个没参与编写的会话）：

- 一个照文档实做了一场 5 拍的小 deck（新建、改底稿、片段预览、合并、自检、桌面和手机截图），判通过，列了 8 处要读源码才知道的文档缺口和 10 个工具问题。
- 一个冷读流程、试填全部模板、核对指针，判需返工：换风格排在主线之前、只要讲稿的分支没有无屏幕口径、时长的三个数对不上，另有十几处从零开一场时填不出。
- 两份意见都已改进来。改动最大的几处：时长口径统一成「秒数含停顿，写手每秒 3.2 字，验收按字数 ÷ 220 × 1.15」；逻辑稿多交「超时先砍」「金句和专有词」「问答备用」；外发给写手前先扫红线词；`scan` 加行内豁免和只扫红线；`part`、`merge` 静态查机位键和漏写的步号标记；同 id 变色时影子跟着渐变；联系表的编号不再盖住章节条。
- 第三轮独立冷读与代码审校复验后又补了一批 P0/P1 修复：
  - 引擎：`?audit=1` 锁 1600×900 视口并检测 WebGL 未初始化（不静默全绿）；切到 `spin:1` 机位不再跳变；修 `#old` 属性引号、hash 越界崩溃、`triTag('rg')`、`qaP` 随 `o.p`、`applyInstant` 清 `fcf`、120Hz `camT` 按真实时间推进、移动动画延迟封顶与二维码误触；
  - `deck.py`：`/*@N*/` 头部行注释不再吞步，JS 括号解析剥步尾注释/逗号且校验底稿标记，片段机位撞名报错，`audit` 设 `--window-size=1600,987` 与 `as_uri()`，`scan` 缺红线表或显式 `--redlines` 不存在时退出 1，`new` 转义 HTML；
  - `shoot.mjs`：补 `SIGTERM` 与顶层异常清理防残留 Chrome，`pathToFileURL` 兼容空格与 `#`，`--trans --sheet` 改写 `trans-sheet-K.png` 不覆盖整场联系表；
  - 流程与模板：统一「画面数字取自逻辑稿/立项单且与口播不冲突」（`storyboard-brief.md` 补读 `brief.md` 与 `logic-vN.md`，`copy-brief.md` 补「已拍板口径」与不可外发替代路径），`SKILL.md` 补「做 PPT」触发词、去掉空的「1. 风格」占号把主线顺成第 0–6 步、提前 `pitfalls.md` 指针，`copy.md` 的 `agy` 命令行改用子 shell 存绝对路径。

没做的：没跑有无 skill 的对照评测；还没在第二场真实的分享上用过。
