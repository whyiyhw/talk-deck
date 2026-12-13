# 发布

演讲当天按所选舞台在本地演播（积木等单文件网页舞台双击 `deck.html` 按 F 全屏；`flow-cinema` 带视频时建议在 `stage/` 目录起只绑本机的 HTTP 服务打开，见 `stages/flow-cinema/STAGE.md`）；若要发布成公开链接，适用于静态网页舞台，给台下会后看、给手机看。非网页舞台的演播与核查见本场 `stage/stage-guide.md`。

下面的命令都在这一场的目录里跑（`talks/<年-月>-<名字>/`）。

## 发布前

1. **讲者同意公开。** 如果要发布成公开链接，拿到地址的人都能打开（网页舞台按 N 还能看到口播全文）。第一次发布、换域名、改公开范围（比如新加了能点名的公司、新上屏的数字），先问，等他点头。同一个链接上的修订重发，他这一轮说过「发」就发，发完汇报。
2. **扫红线。** `redlines.txt` 里的词在成品里一个都不能有，口播 `n` 也算。纯文本/网页源码直接跑：
   ```bash
   python3 $K/scripts/deck.py scan <deck/deck-src.html 或 stage/deck.html> --redlines talk/redlines.txt --only redlines
   ```
   自定义舞台按 `stage/stage-guide.md` 对所有文本和出图资源扫一遍；点开会弹出的内容、图片里的字，人工看一遍。
3. **二维码**只留码本体，裁掉头像、地区和说明文字，网页舞台用 `deck.py datauri` 转成内联。
4. 网页舞台需要发手机看的，真手机模拟截图过了（`references/verify.md` 第 5 节）。

## Cloudflare 部署（静态网页舞台适用）

每场一个 `deploy/` 目录，网页放在 `public/` 子目录里：

```jsonc
// deploy/wrangler.jsonc
{"name":"<项目名>","compatibility_date":"<今天>","assets":{"directory":"./public"},
 "routes":[{"pattern":"<子域名>.<域名>","custom_domain":true}]}
```

配置文件、备份、清单都不放进 `public/`。第一场第一次部署把整个目录当成了站点根，配置文件能被外网访问到，改成子目录才对。

**打包**：不手工往 `public/` 里拷，用 `deck.py package`。它只收入口（改名 `index.html`）和入口里实际引用的本地文件（关键帧、视频、字体等），投拍表、简报、草稿、没用上的素材都不进包；入口引用了却不存在的文件会直接报错。

```bash
python3 $K/scripts/deck.py package --dry-run     # 先看会发哪些文件：积木舞台只有 index.html，Flow 舞台是入口 + media/ 里用到的
python3 $K/scripts/deck.py package               # 旧的 public/ 整包移到 deploy/backup/public-<时间>/，清单写 deploy/manifest.json
(cd deploy && wrangler deploy)
```

- 入口默认找 `deck/deck.html`（积木舞台，先 `deck.py build`），没有再找 `stage/deck.html`；别的用 `--entry` 指。
- 单文件超过 25 MiB 会提示（Cloudflare 静态资源上限）。带视频的 Flow 舞台先压视频，或给微信传播的链接加 `?lite=1` 走静图版。
- `wrangler` 不在 PATH 里：先看配置 `tools.wrangler`（`deck.py config`），没有就用 `npx wrangler`。
- 第一次用自定义域名，DNS 记录和证书由 Cloudflare 自动建。
- 绑了自定义域名，默认的 workers.dev 地址会被关掉；换域名时旧域名自动解绑。把这两点告诉讲者。
- 新建独立的 Worker，不动账号里别的项目。

## 部署后核对

```bash
python3 $K/scripts/deck.py livecheck https://<域名>/          # 清单里每个文件逐个下载比 sha256；wrangler.jsonc、manifest.json 应访问不到
node $K/scripts/shoot.mjs https://<域名>/ --wechat --from 1 --to 2 --out shots/live --prefix m-
```

第二条给的是线上地址，截的才是线上那一份。`livecheck` 全部一致（媒体也逐个比过）、配置文件访问不到、线上手机截图看过，才说「已部署」。

**回滚**：`package` 打印的那条命令——把 `deploy/backup/public-<时间>/` 整个拷回 `deploy/public/` 再部署一次（整包回滚，关键帧和视频跟着回去，不是只换首页）。回滚后同样跑一遍 `livecheck`，清单用备份旁边的 `public-<时间>.manifest.json` 换回 `deploy/manifest.json`。

## 手机和微信（静态网页舞台）

默认积木模板已经带了这些，改引擎或自建网页舞台时照着守：

- 画面关在一个和屏幕一样大的固定容器里（`#vp`，`position:fixed; overflow:hidden`），尺寸按容器的真实宽度算，禁止缩放。少了它，手机浏览器会把缩放前的宽画布当成页面宽度，越算越大，整页白屏。
- 竖屏时画面在上、文字在下，标签自动收回屏幕内并错开；竖屏按下面的预算单独构图，不把横屏整张缩小。
- 轻点右侧下一步、左侧三分之一上一步，左右滑动翻页，底部有翻页按钮。
- 关掉了数字自动识别，日期和大数字不会被变成电话链接。
- 内核太旧跑不动时，提示「点右上角选在浏览器打开」。

### 手机竖屏预算

会后发链接，看的人大多竖着拿手机，也听不到口播。16:9 的画面缩到 390 宽只有 220px 高，1920 画布上 40px 的字只剩 8px。所以竖屏要另做构图，按舞台类型这样做：

| 舞台 | 竖屏怎么构图 |
|---|---|
| DOM / SVG / 2D canvas（翻牌板、图表、展板） | **宽版面先竖屏重排**：横板上并排的几块（顶栏、表格、右侧大牌）在竖屏改成上下摆，每块原样搬过去、只改位置和整体缩放（格子、字号、动画都是同一套），翻页时只把这一步亮着的那块挪到可视区中间。第二场翻牌赔率板就这么做：390 宽时最小字 12.4px，大牌约 52px，电脑上逐像素不变。**单张大图、图表用逐步焦点框**：每步在画布坐标里给一个矩形（分镜的「竖屏焦点」），竖屏只看这个框，按宽度放大、居中，翻页时焦点跟着平移缩放（约 0.6 秒），`go(n, true)` 瞬时到位。一个框装不下的拍，拆成前后两步，或者竖屏只看最要紧的那半边，另一半交给字幕 |
| 3D（积木） | **竖屏机位**：竖屏画面区更高，机位更近，目标对准焦点；默认机位看不全的那几拍，单独给竖屏机位；场景里的标签在竖屏放大。横向铺得很宽的场景，竖屏改从更高的俯角看，或者只看主角那一侧 |
| 视频 / 关键帧（Flow） | 可以保留「画面在上、展板在下」，但画面区按焦点裁成更高的画幅（关键帧按焦点的横向位置裁）；展板字号照下面的规定 |
| 只能整张缩小的（Keynote 导出图等） | 手机版改成一拍一张的竖图长页（大字结论 + 画面局部截图），不做翻页舞台 |

版面：画面区不少于屏高的 55%；字幕紧贴画面下方；页码和翻页按钮在底部；中间不留大块空白，任何一段都不超过屏高的 12%。字号（按 390 宽量）：看得见的字都不小于 12px；焦点那件东西如果是大字、大数字，不小于 16px。

怎么验：先让 `shoot.mjs --wechat --sheet` 的可读性告警（字号、切字）清零；再亲眼看手机联系表，挡住每格的字幕，看还认不认得出这一拍讲的是哪件事，认不出就是焦点没放大。静音观众至少要有一位看手机联系表（`references/verify.md` 第 5 节）。

没法替讲者保证的：转发到微信的卡片缩略图（要公众号和备案域名）、未备案域名偶尔出现的风险提示。

## 收尾

- 填这一场的 `docs/retro.md`（`deck.py new` 已经放好了空表）：所用舞台、最后的结构、版本、讲者拍板过的口径、线上地址、备份在哪、踩到的坑、还没修的小问题。
- 为盘点素材在别的机器上开的会话和工作区，按精确 id 清掉。
- **仅限维护这个 skill 的人**：新踩的通用坑补进 `references/pitfalls.md`，舞台专属坑补进 `stages/<舞台>/STAGE.md`；这一场的 `custom` 舞台值得复用的，收进 `stages/<舞台名>/STAGE.md` 并同步模板；跑 `python3 -m unittest discover -s $K/scripts -p 'test_*.py'`，bump 版本，走 skill 源仓库的提交流程。装来用的人不改 skill 目录（下次更新会被覆盖），坑留在 `docs/retro.md`。
