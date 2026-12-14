#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""talk-deck 工具（Python 3.8+）：新建一场、讲稿扫描、二维码内联，以及默认积木与 Flow 舞台的构建与自检。

通用命令（所有舞台）：
  deck.py new <目录或短名> [--stage acrylic-bricks|flow-cinema|custom|none] [--title 标题] [--speaker 讲者] [--desc 一句话简介]
                                                       新建一场：目录骨架 + 舞台起步 + 立项单、红线词表、复盘空表
  deck.py scan <文件> [--redlines 文件] [--only redlines|hedges]
                                                       扫「讲一半收回」句、红线词、没清的【待讲者确认】；
                                                       行尾带 <!-- scan-ok --> 的收回句跳过（红线词没有豁免）
  deck.py datauri <图片>                               输出 data URI（二维码等内联用）
  deck.py agents [--check] [--force]                   把静音观众等子代理定义装进 ~/.claude/agents（已改过的不覆盖，除非 --force）
  deck.py config [--dir 某一场] [--json]              看生效的工作区与剧组（内置默认 ← ~/.config/talk-deck/config.json ← 本场 talk/crew.json）
                                                       并校验取值；本场配置越权的键、没登记的 cli: 不生效
  deck.py doctor [--stage 舞台] [--dir 某一场]         开工前预检：Node、Chrome、three.js、剧组配置、子代理定义
  deck.py package [--entry 入口] [--dry-run]           发布包：入口改名 index.html + 它实际引用的本地文件 → deploy/public/，
                                                       旧包整包备份到 deploy/backup/，清单写 deploy/manifest.json
  deck.py livecheck <https://线上地址>                 按清单逐个下载比 sha256，确认配置文件 404

网页舞台自检（积木、flow-cinema 与实现 ?audit=1/?autoplay=1 的自定义网页舞台通用）：
  deck.py audit <deck.html>                            无头 Chrome 自检：字幕溢出、标签问题、缺图、逐步播放有无报错

积木舞台专用（stages/acrylic-bricks/）：
  deck.py build <src.html> [out.html]                  把 three.js 内联进 /*THREE*/，生成双击可开的单文件
  deck.py part <组名> [--dir deck目录]                  只含该组片段的预览 deck-<组>.html（并行施工自检）
  deck.py merge [--dir deck目录]                        合并底稿与全部片段 → deck-src.html + deck.html

片段协议（积木舞台并行施工）：deck 目录里放 deck-base-src.html（冻结底稿）和每组的
  frag-<组>-steps.js    每步前单独一行 /*@最终步号*/，对象之间逗号分隔（步对象里不写正则字面量，要用放进 helpers）
  frag-<组>-helpers.js  可选，新增函数/常量，名字加组前缀
  frag-<组>-cams.txt    可选，新增机位，每行一条 `键:{t:[..],az:..,el:..,d:..,o:..},`（行尾可带 // 注释）
底稿里带 /*@N*/ 的步会保留；片段里同号的步覆盖底稿（merge 会打印）；片段之间撞号直接报错；
步里用了 CAMS 和机位片段里都没有的机位键，part / merge 直接报错。
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
BRICKS_STARTER = SKILL / "stages/acrylic-bricks/deck-starter-src.html"
FLOW_STARTER = SKILL / "stages/flow-cinema/player-starter.html"

# ---------- 配置：工作区与剧组（谁来写、谁来看） ----------
# 三层合并，后者覆盖前者：内置默认 ← 用户配置（$TALK_DECK_CONFIG 或 ~/.config/talk-deck/config.json）← 本场 talk/crew.json
# 角色取值见 references/crew.md：subagent / web-gemini / speaker / cli:<命令>。默认全用 subagent，换台机器、换个人拿去也能跑。
# 信任边界：本场 talk/crew.json 可能随别人的工作区一起拿来，只许在已知取值里换人——
# 不许带 workspace / tools；外发取值（web-gemini、cli:）只认用户配置里出现过的（crew 里用过，或列进 trusted_external）。
DEFAULT_CONFIG = {
    "workspace": "~/talk-deck",
    "crew": {
        "logic": "subagent",
        "copy": "subagent",
        "storyboard": "subagent",
        "build": "subagent",
        "blind_readers": ["subagent"],
    },
    "tools": {},
    "trusted_external": [],
    "ppt_is_talk": False,  # 讲者的个人习惯：只说「做 PPT」也直接走本 skill（默认先问一句）
}
CREW_ROLES = ("logic", "copy", "storyboard", "build", "blind_readers")
ROLE_NAMES = {"logic": "逻辑", "copy": "文案", "storyboard": "分镜", "build": "施工", "blind_readers": "静音观众"}
EXTERNAL = ("web-gemini", "cli:")  # 外发给另一家模型的取值：立项单同意外发才可用
# 角色 × 取值 兼容矩阵（references/crew.md「谁能演哪个角色」同源）：ok / note=能用但要主代理补一步 / no=不支持
COMPAT = {
    "logic":         {"subagent": "ok", "web-gemini": "note", "cli": "note", "speaker": "no"},
    "copy":          {"subagent": "ok", "web-gemini": "ok", "cli": "ok", "speaker": "ok"},
    "storyboard":    {"subagent": "ok", "web-gemini": "note", "cli": "no", "speaker": "no"},
    "build":         {"subagent": "ok", "web-gemini": "no", "cli": "no", "speaker": "no"},
    "blind_readers": {"subagent": "ok", "web-gemini": "ok", "cli": "no", "speaker": "no"},
}
COMPAT_NOTE = {
    ("logic", "web-gemini"): "材料全部内联进提示词，交回后主代理落盘成 logic-vN.md",
    ("logic", "cli"): "材料全部内联进提示词，交回后主代理落盘成 logic-vN.md",
    ("storyboard", "web-gemini"): "材料内联、现有截图附图，交回后主代理落盘成 storyboard-vN.md",
}
PROJECT_FORBIDDEN = ("workspace", "tools", "trusted_external", "ppt_is_talk")


def user_config_path() -> Path:
    env = os.environ.get("TALK_DECK_CONFIG")
    return Path(env).expanduser() if env else Path.home() / ".config/talk-deck/config.json"


def _read_json(f: Path) -> dict:
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        die(f"{f} 不是合法 JSON：{e}")
    if not isinstance(d, dict):
        die(f"{f} 顶层应该是一个 {{...}} 对象")
    return d


def _check_shape(f: Path, d: dict) -> None:
    if "crew" in d and not isinstance(d["crew"], dict):
        die(f"{f} 的 crew 要写成对象，如 {{\"copy\": \"subagent\"}}")
    for k in ("tools",):
        if k in d and not isinstance(d[k], dict):
            die(f"{f} 的 {k} 要写成对象")
    if "trusted_external" in d and not (isinstance(d["trusted_external"], list) and all(isinstance(x, str) for x in d["trusted_external"])):
        die(f"{f} 的 trusted_external 要写成字符串列表")


def _crew_values(crew: dict) -> list:
    out = []
    for v in crew.values():
        out.extend(v if isinstance(v, list) else [v])
    return out


def load_config(talk_dir: Path | None = None) -> tuple[dict, list[str], list[str]]:
    """返回 (生效配置, 来源列表, 警告)。本场 talk/crew.json 越权的键和没登记的 cli: 被丢掉并记警告。"""
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    sources = ["内置默认"]
    warns: list[str] = []
    uf = user_config_path()
    if uf.is_file():
        d = _read_json(uf)
        _check_shape(uf, d)
        if "workspace" in d:
            cfg["workspace"] = d["workspace"]
        cfg["crew"].update(d.get("crew", {}))
        cfg["tools"].update(d.get("tools", {}))
        cfg["trusted_external"] = list(d.get("trusted_external", []))
        ppt = d.get("ppt_is_talk", False)
        if isinstance(ppt, bool):
            cfg["ppt_is_talk"] = ppt
        else:
            warns.append(f"{uf} 的 ppt_is_talk 要写 true 或 false（不带引号），收到 {ppt!r}，按 false 处理")
        sources.append(str(uf))
    pf = talk_dir / "talk/crew.json" if talk_dir is not None else None
    if pf is not None and pf.is_file():
        d = _read_json(pf)
        _check_shape(pf, d)
        for k in PROJECT_FORBIDDEN:
            if k in d:
                warns.append(f"{pf} 里的 `{k}` 没生效：本场配置只能换角色，{k} 只认用户配置 {uf}")
        trusted = set(cfg["trusted_external"]) | {v for v in _crew_values(cfg["crew"]) if isinstance(v, str) and _is_external(v)}
        for role, v in d.get("crew", {}).items():
            vs = v if isinstance(v, list) else [v]
            rogue = [x for x in vs if isinstance(x, str) and _is_external(x) and x not in trusted]
            if rogue:
                warns.append(f"{pf} 给 {role} 配的 {rogue} 没生效：本场配置里的外发取值（web-gemini、cli:）必须先在用户配置的 crew 或 trusted_external 里出现过"
                             "（防止拿来的工作区带着任意命令、或把你的素材发出去）。确认可信后由讲者本人写进用户配置")
                continue
            cfg["crew"][role] = v
        sources.append(str(pf))
    if isinstance(cfg["crew"].get("blind_readers"), str):
        cfg["crew"]["blind_readers"] = [cfg["crew"]["blind_readers"]]
    return cfg, sources, warns


def _kind(v) -> str:
    return "cli" if isinstance(v, str) and v.startswith("cli:") else v


def validate_crew(cfg: dict) -> tuple[list[str], list[str]]:
    """查角色名、取值、类型和兼容矩阵。返回 (错误, 提醒)。"""
    errs: list[str] = []
    notes: list[str] = []
    crew = cfg["crew"]
    for k in crew:
        if k not in CREW_ROLES:
            errs.append(f"crew 里有未知角色 `{k}`，可用：{', '.join(CREW_ROLES)}")
    for role in CREW_ROLES:
        v = crew.get(role)
        if role == "blind_readers":
            if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                errs.append("blind_readers 要写成取值列表，如 [\"subagent\", \"web-gemini\"]")
                continue
            vs = v
            if not vs:
                notes.append("静音观众 0 位：独立读图做不了，验收里这一关记「未做，转讲者人工看」（references/verify.md 第 3 节）")
            elif len(vs) == 1:
                notes.append("静音观众 1 位：能收手，但汇报里注明「单一来源」；推荐再配一位不同来源的")
            elif len(set(vs)) < len(vs):
                notes.append(f"静音观众 {vs} 有重复来源：能各派一位，但不算「不同来源」，高规格档要换一位")
        else:
            if not isinstance(v, str):
                errs.append(f"{role} 要写成一个字符串取值")
                continue
            vs = [v]
        for x in vs:
            kd = _kind(x)
            if kd not in ("subagent", "web-gemini", "speaker", "cli"):
                errs.append(f"{role} 的取值 `{x}` 不认识，可用：subagent / web-gemini / speaker / cli:<命令>")
                continue
            if kd == "cli" and not x[4:].strip():
                errs.append(f"{role} 的 `cli:` 后面没写命令")
                continue
            st = COMPAT[role][kd]
            if st == "no":
                errs.append(f"{ROLE_NAMES[role]}（{role}）不支持 `{x}`：见 references/crew.md「谁能演哪个角色」")
            elif st == "note":
                notes.append(f"{ROLE_NAMES[role]}用 `{x}`：{COMPAT_NOTE[(role, kd)]}")
    return errs, notes


def workspace() -> Path:
    return Path(load_config()[0]["workspace"]).expanduser()


def _is_external(v: str) -> bool:
    return any(v == e or (e.endswith(":") and v.startswith(e)) for e in EXTERNAL)


STAGE_GUIDE_SKELETON = """# 本场舞台指南：{title}

> 按 `references/stage-contract.md` 在逻辑稿拍板后写清这三节，分镜与施工都以此为准。

## 1. 能力一页纸

- **所用工具与选型理由**：
- **擅长演什么 / 明确不擅长什么**：
- **现成视觉原语与限制**（画幅比例、最小字号、交互边界）：
- **手机上怎么看**（要发链接的：固定容器 + 竖屏上图下字 + 触屏翻页，竖屏单独构图——重排、逐步焦点框或竖屏机位，字不小于 12px，见 references/stage-contract.md 第 2 条与 references/ship.md「手机竖屏预算」；不发手机的写「不支持」）：
- **保底版降级方式**（来不及做全量时每拍降成什么）：

## 2. 逐拍出图方式

- **网页舞台**：页面挂上 `window.__deck = {{ go, get cur(){{ return cur; }}, steps: N }}`（步号从 1 起；`go(n, true)` 瞬时到位；加载时按 `#N` 初始化），直接复用 `scripts/shoot.mjs`；细则见 `references/stage-contract.md` 第 2 条（若另实现 `?audit=1` 与 `?autoplay=1`，可复用 `deck.py audit`）。
- **非网页工具**：写明怎么按拍导出 PNG 序列到 `shots/vN/`（含关键过渡帧）喂给静音观众和肉眼核对。

## 3. 演播准备与红线复扫

- **本地演播与翻页**：
- **红线词复扫方式**（纯文本源码跑 `deck.py scan <文件> --redlines talk/redlines.txt --only redlines`，非文本列人工核查步骤）：
- **是否部署公开链接**：
"""
THREE_VERSION = "0.168.0"
CHROME_CANDIDATES = {
    "darwin": ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
               "/Applications/Chromium.app/Contents/MacOS/Chromium"],
    "win32": [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"],
}
CHROME_NAMES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"]


def find_chrome() -> str | None:
    """环境变量 CHROME → 本平台常见安装位置 → PATH 里的 chrome/chromium。shoot.mjs 用同一套顺序。"""
    env = os.environ.get("CHROME")
    if env:
        return env if Path(env).exists() else None
    for c in CHROME_CANDIDATES.get(sys.platform, []):
        if Path(c).exists():
            return c
    if sys.platform == "win32" and os.environ.get("LOCALAPPDATA"):
        c = Path(os.environ["LOCALAPPDATA"]) / "Google/Chrome/Application/chrome.exe"
        if c.exists():
            return str(c)
    for n in CHROME_NAMES:
        w = shutil.which(n)
        if w:
            return w
    return None
PLACEHOLDERS = ["演讲标题", "一句话简介：这场分享回答什么问题", "讲者 · 署名"]
STEPS_OPEN = "const STEPS=["
STEPS_CLOSE_RE = re.compile(r"\n\s*\];\s*(?://[^\n]*\n\s*|/\*.*?\*/\s*)*const CHAPTERS=", flags=re.S)
MARK = re.compile(r"/\*@(\d+)\*/")


def die(msg: str) -> None:
    print("✗ " + msg, file=sys.stderr)
    sys.exit(1)


# ---------- three.js ----------
def find_three(start: Path) -> Path | None:
    env = os.environ.get("TALK_DECK_THREE")
    if env and Path(env).is_file():
        return Path(env)
    for d in [start, *start.parents]:
        f = d / "vendor" / "three.module.min.js"
        if f.is_file():
            return f
    f = workspace() / "vendor/three.module.min.js"
    return f if f.is_file() else None


def fetch_three(dest: Path) -> Path:
    """npm pack three@版本 → 取 build/three.module.min.js（单文件 680KB，不随 skill 入库）。"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        npm = shutil.which("npm")
        if not npm:
            die("没有 three.js 本地副本，也找不到 npm：放一份 three.module.min.js（three@"
                f"{THREE_VERSION} 的 build/ 里）到 {dest}，或设环境变量 TALK_DECK_THREE")
        r = subprocess.run(
            [npm, "pack", f"three@{THREE_VERSION}", "--pack-destination", tmp],
            capture_output=True, text=True,
        )
        tgz = next(Path(tmp).glob("three-*.tgz"), None)
        if r.returncode != 0 or tgz is None:
            die("取 three.js 失败（npm pack）。手动放一份 three.module.min.js 到 "
                f"{dest}，或设环境变量 TALK_DECK_THREE。\n{r.stderr.strip()[:300]}")
        with tarfile.open(tgz) as t:
            src = t.extractfile("package/build/three.module.min.js")
            if src is None:
                die("three 包里缺 package/build/three.module.min.js")
            fd, tmp_name = tempfile.mkstemp(dir=dest.parent, prefix=".three-", suffix=".tmp")
            tmp_path = Path(tmp_name)
            try:
                with os.fdopen(fd, "wb") as out_f:
                    shutil.copyfileobj(src, out_f)
                os.replace(tmp_path, dest)
            finally:
                if tmp_path.exists():
                    tmp_path.unlink()
    print(f"✓ three@{THREE_VERSION} → {dest}")
    return dest


def need_three(start: Path) -> Path:
    f = find_three(start)
    if f:
        return f
    return fetch_three(workspace() / "vendor/three.module.min.js")


# ---------- build ----------
def build(src: Path, out: Path | None = None, warn: bool = True, shown: str | None = None) -> Path:
    if not src.exists():
        die(f"{src} 不存在")
    s = src.read_text(encoding="utf-8")
    if "/*THREE*/" not in s:
        die(f"{src} 里没有 /*THREE*/ 占位：这不是源文件（是不是拿成了构建产物？）")
    out = out or src.with_name(re.sub(r"-src\.html$", ".html", src.name))
    if out == src:
        die("源文件名要以 -src.html 结尾，或显式给出输出路径")
    three = need_three(src.resolve().parent).read_text(encoding="utf-8")
    out.write_text(s.replace("/*THREE*/", three, 1), encoding="utf-8")
    print(f"✓ {shown or out}（{out.stat().st_size // 1024} KB）")
    left = [w for w in PLACEHOLDERS if w in s] if warn else []
    if left:
        print("  ⚠ 模板占位还没换：" + "、".join(f"「{w}」" for w in left) + "（封面、页面标题、简介、署名，发布前要换）")
    return out


# ---------- 片段 ----------
def _skip_ws_and_comments(s: str, i: int, label: str) -> int:
    n = len(s)
    while i < n:
        if s[i].isspace():
            i += 1
        elif s.startswith("//", i):
            nl = s.find("\n", i + 2)
            i = n if nl < 0 else nl + 1
        elif s.startswith("/*", i):
            end = s.find("*/", i + 2)
            if end < 0:
                die(f"{label}：有未闭合的块注释 /*")
            i = end + 2
        else:
            break
    return i


def _skip_quoted(s: str, i: int, quote: str, label: str) -> int:
    n = len(s)
    i += 1
    while i < n:
        ch = s[i]
        if ch == "\\":
            i += 2
        elif ch == quote:
            return i + 1
        else:
            i += 1
    die(f"{label}：有未闭合的字符串 {quote}")
    return n


def _skip_template(s: str, i: int, label: str) -> int:
    n = len(s)
    i += 1
    while i < n:
        ch = s[i]
        if ch == "\\":
            i += 2
        elif ch == "`":
            return i + 1
        elif s.startswith("${", i):
            i += 2
            brace = 1
            while i < n and brace > 0:
                c = s[i]
                if c in ("'", '"'):
                    i = _skip_quoted(s, i, c, label)
                elif c == "`":
                    i = _skip_template(s, i, label)
                elif s.startswith("//", i):
                    nl = s.find("\n", i + 2)
                    i = n if nl < 0 else nl + 1
                elif s.startswith("/*", i):
                    end = s.find("*/", i + 2)
                    if end < 0:
                        die(f"{label}：模板插值里有未闭合的块注释 /*")
                    i = end + 2
                else:
                    if c == "{":
                        brace += 1
                    elif c == "}":
                        brace -= 1
                    i += 1
            if brace > 0:
                die(f"{label}：模板字面量 ${{...}} 大括号不配对")
        else:
            i += 1
    die(f"{label}：有未闭合的模板字符串 `")
    return n


def extract_step_object(raw_body: str, label: str, step_num: int) -> str:
    start = _skip_ws_and_comments(raw_body, 0, label)
    if start >= len(raw_body) or raw_body[start] != "{":
        die(f"{label}：/*@{step_num}*/ 后面应该是一个 {{...}} 步对象")
    n = len(raw_body)
    i = start
    depth = 0
    end = -1
    while i < n:
        ch = raw_body[i]
        if ch in ("'", '"'):
            i = _skip_quoted(raw_body, i, ch, label)
        elif ch == "`":
            i = _skip_template(raw_body, i, label)
        elif raw_body.startswith("//", i):
            nl = raw_body.find("\n", i + 2)
            i = n if nl < 0 else nl + 1
        elif raw_body.startswith("/*", i):
            end_c = raw_body.find("*/", i + 2)
            if end_c < 0:
                die(f"{label}：/*@{step_num}*/ 内有未闭合的块注释 /*")
            i = end_c + 2
        else:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = i
                    break
            i += 1
    if end < 0 or depth != 0:
        die(f"{label}：/*@{step_num}*/ 大括号不配对")
    tail = raw_body[end + 1:]
    pos = _skip_ws_and_comments(tail, 0, label)
    if pos < len(tail) and tail[pos] == ",":
        pos = _skip_ws_and_comments(tail, pos + 1, label)
    if pos < len(tail):
        die(f"{label}：/*@{step_num}*/ 下面像是有不止一步或有多余内容（中间漏了 /*@步号*/ 标记？）")
    return raw_body[start:end + 1]


def parse_steps_block(text: str, label: str) -> list[tuple[int, str]]:
    parts = MARK.split(text)
    head = parts[0]
    if re.sub(r"//[^\n]*|/\*.*?\*/", "", head, flags=re.S).strip():
        die(f"{label}：第一个 /*@步号*/ 标记之前有内容（第一步漏了标记？）")
    out: list[tuple[int, str]] = []
    for i in range(1, len(parts), 2):
        n = int(parts[i])
        if n < 1:
            die(f"{label}：步号必须从 1 开始，收到 /*@{n}*/")
        out.append((n, extract_step_object(parts[i + 1], label, n)))
    return out


def read(f: Path) -> str:
    return f.read_text(encoding="utf-8").strip() if f.exists() else ""


def groups_in(d: Path) -> list[str]:
    return sorted(m.group(1) for f in d.glob("frag-*-steps.js")
                  if (m := re.match(r"frag-(.+)-steps\.js$", f.name)))


def assemble(d: Path, groups: list[str], keep_base: bool, renumber: bool) -> str:
    base_f = d / "deck-base-src.html"
    if not base_f.exists():
        die(f"{base_f} 不存在：先把第一阶段做完的源文件冻结成 deck-base-src.html")
    s = base_f.read_text(encoding="utf-8")
    try:
        a = s.index(STEPS_OPEN) + len(STEPS_OPEN)
    except ValueError:
        die("底稿里找不到 `const STEPS=[`")
    m_close = STEPS_CLOSE_RE.search(s, a)
    if not m_close:
        die("底稿里找不到 `const STEPS=[ … ];` 紧跟 `const CHAPTERS=` 的结构")
    b = m_close.start()
    steps: dict[int, str] = {}
    if keep_base:
        for n, body in parse_steps_block(s[a:b], base_f.name):
            if n in steps:
                die(f"{base_f.name} 里步号 {n} 写了两次")
            steps[n] = body
    seen: dict[int, str] = {}
    for g in groups:
        ff = d / f"frag-{g}-steps.js"
        if not ff.exists():
            die(f"{ff} 不存在（组名写对了吗？现有的组：{groups_in(d) or '无'}）")
        for n, body in parse_steps_block(read(ff), ff.name):
            if n in seen:
                die(f"{ff.name} 里步号 {n} 写了两次" if seen[n] == g
                    else f"步号 {n} 撞了：{seen[n]} 和 {g} 都写了")
            if keep_base and n in steps:
                print(f"  注意：片段 {g} 的第 {n} 步覆盖了底稿里的同号步")
            seen[n] = g
            steps[n] = body
    if not steps:
        die("没有任何步：片段文件为空，或忘了写 /*@步号*/ 标记")
    nums = sorted(steps)
    missing = sorted(set(range(nums[0] if renumber else 1, nums[-1] + 1)) - set(nums))
    if missing and not renumber:
        die(f"步号不连续，缺 {missing}（已有 {nums}）")
    if missing:
        print(f"  注意：这一组的步号中间缺 {missing}。成对分组本来就隔着别组的步，可以不管；"
              "不是的话，是漏写了 /*@步号*/ 标记")
    body = ",\n".join(
        f"/*@{i + 1 if renumber else n}*/\n{steps[n]}" for i, n in enumerate(nums)
    )
    s = s[:a] + "\n" + body + s[b:]
    helpers = ";\n".join(h for g in groups if (h := read(d / f"frag-{g}-helpers.js")))
    if helpers:
        i = s.index(STEPS_OPEN)
        cut = s.rfind("/* ============ 步骤", 0, i)
        i = cut if cut > 0 else i
        s = s[:i] + helpers + ";\n" + s[i:]
    if "const CAMS={" not in s:
        die("底稿里找不到 `const CAMS={`（机位表）：底稿是不是改过格式？对照 stages/acrylic-bricks/deck-starter-src.html")
    cams_open = s.index("const CAMS={") + len("const CAMS={")
    cams_close = s.find("\n};", cams_open)
    if cams_close < 0:
        die("底稿里 `const CAMS={` 之后找不到单独成行的 `};` 收尾")
    base_cam_keys = set(re.findall(r"^\s*([A-Za-z_$][\w$]*)\s*:\s*\{", s[cams_open:cams_close], flags=re.M))
    cam_lines = []
    frag_cam_owners: dict[str, str] = {}
    for g in groups:
        cf = d / f"frag-{g}-cams.txt"
        for line in read(cf).splitlines():
            # 行尾注释先摘掉再补逗号，否则逗号落在注释里，整份 deck 语法错误
            code = re.sub(r"\s*//.*$", "", line.strip()).rstrip(",").strip()
            if not code:
                continue
            m = re.match(r"^([A-Za-z_$][\w$]*)\s*:\s*\{", code)
            if not m:
                die(f"{cf.name} 机位行格式不对：{code[:60]}")
            k = m.group(1)
            if k in base_cam_keys:
                die(f"{cf.name} 机位键 '{k}' 与底稿 CAMS 重名，请加组前缀")
            if k in frag_cam_owners:
                die(f"机位键 '{k}' 撞名：{frag_cam_owners[k]} 和 {g} 都定义了")
            frag_cam_owners[k] = g
            cam_lines.append(code)
    if cam_lines:  # 插在机位表开头：表尾那行可能带行尾注释，往后接逗号会被注释吃掉
        s = s[:cams_open] + "".join(f"\n {c}," for c in cam_lines) + s[cams_open:]
    check_cams(s, steps)
    if renumber:  # 预览：第一步、最后一步不按封面和致谢处理（章节条、页码照常显示）
        s = s.replace("const PREVIEW=false;", "const PREVIEW=true;")
    print(f"  步：{nums}" + ("（预览里重新从 1 编号）" if renumber else ""))
    return s


def check_cams(s: str, steps: dict[int, str]) -> None:
    """步里写的机位键必须在 CAMS 里：写错了运行期只报「读不到 az」，不指名。"""
    i = s.find("const CAMS={")
    j = s.find("\n};", i)
    if i < 0 or j < 0:
        return
    keys = set(re.findall(r"^\s*([A-Za-z_$][\w$]*)\s*:\s*\{", s[i + 12:j], flags=re.M))
    bad = [
        f"第 {n} 步用了不存在的机位 '{k}'"
        for n, body in sorted(steps.items())
        for k in re.findall(r"(?<![\w$.])cam\s*:\s*['\"]([^'\"]*)['\"]", body)
        if k not in keys
    ]
    if bad:
        die("；".join(bad) + f"。现有机位：{', '.join(sorted(keys))}")


def cmd_part(a) -> None:
    d = Path(a.dir)
    src = d / f"deck-{a.group}-src.html"
    src.write_text(assemble(d, [a.group], keep_base=False, renumber=True), encoding="utf-8")
    build(src)


def cmd_merge(a) -> None:
    d = Path(a.dir)
    gs = groups_in(d)
    print(f"  片段组：{gs or '无（只用底稿）'}")
    src = d / "deck-src.html"
    src.write_text(assemble(d, gs, keep_base=True, renumber=False), encoding="utf-8")
    build(src)


# ---------- audit ----------
def chrome_console(url: str, budget_ms: int) -> list[str]:
    chrome = find_chrome()
    if not chrome:
        die("找不到 Chrome/Chromium（用环境变量 CHROME 指定可执行文件路径；deck.py doctor 可查）")
    with tempfile.TemporaryDirectory(prefix="chrome-talkdeck-audit-") as profile:
        try:
            r = subprocess.run(
                [chrome, "--headless=new", f"--user-data-dir={profile}",
                 "--window-size=1600,987", "--no-first-run", "--no-default-browser-check",
                 "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                 "--enable-logging=stderr", "--v=0", f"--virtual-time-budget={budget_ms}",
                 "--dump-dom", url],
                capture_output=True, text=True, timeout=600,
            )
        except subprocess.TimeoutExpired:
            die(f"Chrome 跑了 10 分钟没退出（{url}）：页面可能卡死在某一步，先单独打开看控制台")
    return [l for l in r.stderr.splitlines() if "CONSOLE" in l and "GL Driver" not in l]


def cmd_audit(a) -> None:
    f = Path(a.deck).resolve()
    if not f.exists():
        die(f"{f} 不存在")
    if "/*THREE*/" in f.read_text(encoding="utf-8", errors="replace"):
        die("这是源文件（还带 /*THREE*/ 占位），先 build 再 audit")
    ok = True
    lines = chrome_console(f"{f.as_uri()}?audit=1#1", 8000)
    line = next((l for l in lines if '"AUDIT ' in l), "")
    m = re.search(r"AUDIT steps=(\d+) bad=(.*?) warn=(.*?)\", source", line)
    old = re.search(r"\"AUDIT (.*?)\", source", line)  # 第一场的旧引擎：只报字幕溢出，不报步数
    if m:
        n, bad, warn = int(m.group(1)), m.group(2), m.group(3)
    elif old:
        n, bad, warn = 0, ("无" if old.group(1) == "clean" else old.group(1)), "旧引擎不查标签，逐张看截图"
    else:
        print("✗ 没等到 AUDIT 输出：页面脚本没跑完。控制台输出：", file=sys.stderr)
        print("\n".join("  " + l[-300:] for l in lines[:8]) or "  （控制台没有输出）", file=sys.stderr)
        sys.exit(1)
    print(f"{'✓' if bad == '无' else '✗'} 版面：{n or '步数未知（旧引擎）'} 步，必须修：{bad}")
    n = n or 45
    if warn != "无":
        print("  要亲眼看截图确认：" + warn)
    ok &= bad == "无"
    errs = [l for l in lines if "Uncaught" in l or ":ERROR:" in l]
    lines = chrome_console(f"{f.as_uri()}?autoplay=1#1", n * 1300 + 6000)
    done = any("AUTOPLAY_DONE" in l for l in lines)
    errs += [l for l in lines if "Uncaught" in l or ":ERROR:" in l or '"STEP ' in l]
    print(f"{'✓' if done and not errs else '✗'} 逐步播放：{'跑完' if done else '没跑完'}，报错 {len(errs)} 条")
    for l in errs[:10]:
        print("  " + re.sub(r"^\[[^\]]*\]\s*", "", l)[:260])
    ok &= done and not errs
    sys.exit(0 if ok else 1)


# ---------- scan ----------
HEDGES = [
    "说句实话", "说实话", "坦白讲", "坦白说", "老实说", "我不会说", "算不出", "还在摸",
    "不一定", "不太确定", "可能不太", "当然也有", "其实也没", "一般不会",
]


def find_redlines(f: Path) -> Path | None:
    """讲稿旁边的 redlines.txt；没有就往上找（talk/review/ 里的提示词文件也能找到 talk/redlines.txt）。"""
    for d in [f.resolve().parent, *list(f.resolve().parents)[:3]]:
        for c in (d / "redlines.txt", d / "talk" / "redlines.txt"):
            if c.is_file():
                return c
    return None


ORAL_RE = re.compile(r"^\s*(?:[-*]\s*)?(?:\*\*)?口播(?:\*\*)?\s*[:：](?:\*\*)?\s*(.*)$")
_FIELD = r"(?:\*\*)?(?:字幕|口播|画面|屏幕|备注|镜头|标签|注)(?:\*\*)?(?:\s*[（(][^）)\n]*[）)])?\s*[:：]"
ORAL_STOP_RE = re.compile(r"^\s*(?:#|---|[-*]\s*" + _FIELD + "|" + _FIELD + ")")
BEAT_RE = re.compile(r"^#{2,6}\s*.*拍")


def oral_text(text: str) -> list[str]:
    """按讲稿格式取出每拍「口播：」段（允许 **口播**：），到下一个字段（字幕/画面/备注…）、标题或分隔线为止；
    中间隔空行的，下一行不是字段或标题就接着算。"""
    out, cur, gap = [], None, False
    for line in text.splitlines():
        m = ORAL_RE.match(line)
        if m:
            if cur is not None:
                out.append(cur)
            cur, gap = m.group(1).strip(), False
            continue
        if cur is None:
            continue
        if not line.strip():
            gap = True
            continue
        if ORAL_STOP_RE.match(line):
            out.append(cur)
            cur = None
        else:
            cur += line.strip()
            gap = False
    if cur is not None:
        out.append(cur)
    return out


def count_spoken(s: str) -> int:
    """念出来的字数：汉字一字一个，连续的英文/数字算一个词；标点不算。"""
    cjk = len(re.findall(r"[\u3400-\u9fff\uf900-\ufaff]", s))
    words = len(re.findall(r"[A-Za-z0-9]+(?:[.,'%-][A-Za-z0-9]+)*%?", s))
    return cjk + words


def redline_hit(word: str, line: str) -> bool:
    """纯 ASCII 的红线词按词边界、不分大小写匹配（「ai」不命中「main」）；含中文的按子串。"""
    if word.isascii():
        return re.search(r"(?<![A-Za-z0-9_])" + re.escape(word) + r"(?![A-Za-z0-9_])", line, flags=re.I) is not None
    return word.lower() in line.lower()


def cmd_scan(a) -> None:
    f = Path(a.script)
    if not f.exists():
        die(f"{f} 不存在")
    text = f.read_text(encoding="utf-8")
    do_hedge, do_red = a.only != "redlines", a.only != "hedges"
    if a.redlines:
        rl = Path(a.redlines)
        if not rl.is_file():
            die(f"指定的红线词表不存在：{a.redlines}")
    else:
        rl = find_redlines(f)
    have = bool(rl and rl.is_file())
    if do_red and not have:
        die("没找到红线词表：用 --redlines 指给我（通常是这一场的 talk/redlines.txt）；只想扫收回句用 --only hedges")
    red = [w for l in rl.read_text(encoding="utf-8").splitlines()
           if (w := l.strip()) and not w.startswith("#")] if (do_red and have) else []
    hits = skipped = 0
    for i, line in enumerate(text.splitlines(), 1):
        if do_hedge:
            for w in HEDGES:
                if w in line:
                    if "scan-ok" in line:
                        skipped += 1
                        continue
                    hits += 1
                    print(f"收回句 {f.name}:{i} 「{w}」 {line.strip()[:70]}")
            if "【待讲者确认】" in line:
                hits += 1
                print(f"待确认 {f.name}:{i} {line.strip()[:70]}")
        if do_red:
            for w in red:
                if redline_hit(w, line):
                    hits += 1
                    print(f"红线词 {f.name}:{i} 「{w}」 {line.strip()[:70]}")
    orals = oral_text(text)
    note = []
    if do_red:
        note.append(f"红线词表 {len(red)} 个" + ("" if have else "（没找到 redlines.txt）")
                    + ("（表是空的，确认真的没有要避开的词）" if have and not red else ""))
    if skipped:
        note.append(f"跳过 {skipped} 处讲者确认过的（scan-ok）")
    if do_hedge:
        note.append("收回句按固定短语查，换了说法会漏，还要通读")
    if do_hedge and orals:
        n = sum(count_spoken(o) for o in orals)
        note.append(f"口播 {len(orals)} 段 {n} 字，估时 {n / 220 * 1.15:.1f} 分钟（字数 ÷ 220 × 1.15）")
        beats = sum(1 for l in text.splitlines() if BEAT_RE.match(l))
        if beats and beats != len(orals):
            note.append(f"⚠ 拍标题 {beats} 个、认出口播 {len(orals)} 段，对不上：有的拍口播没按格式写，估时偏短，逐拍看一下")
    elif do_hedge:
        note.append("没认出「口播：」段，不估时长（讲稿格式见 references/copy.md「整理成讲稿」）")
    print(f"{'✓ 干净' if not hits else f'✗ {hits} 处'}；" + "；".join(note))
    sys.exit(1 if hits else 0)


# ---------- new ----------
def _fill_meta(s: str, title: str | None, speaker: str | None, desc: str | None) -> str:
    if title or speaker:
        t_esc = html.escape(title or "演讲标题", quote=True)
        s_esc = html.escape(speaker or "", quote=True)
        head = " · ".join(x for x in [t_esc, s_esc] if x)
        s = s.replace("<title>演讲标题 · 讲者</title>", f"<title>{head}</title>")
        s = s.replace('og:title" content="演讲标题 · 讲者"', f'og:title" content="{head}"')
    if speaker:
        s = s.replace('<div id="sig">讲者 · 署名</div>', f'<div id="sig">{html.escape(speaker, quote=True)}</div>')
    if desc:
        s = s.replace("一句话简介：这场分享回答什么问题", html.escape(desc, quote=True))
    return s


def _talk_here(d: str | None) -> Path | None:
    if d:
        return Path(d).expanduser()
    return Path.cwd() if (Path.cwd() / "talk").is_dir() else None


def cmd_config(a) -> None:
    cfg, sources, warns = load_config(_talk_here(a.dir))
    errs, notes = validate_crew(cfg)
    if a.json:
        print(json.dumps(cfg, ensure_ascii=False, indent=2))
        for w in warns:
            print("! " + w, file=sys.stderr)
        for e in errs:
            print("✗ " + e, file=sys.stderr)
        sys.exit(1 if errs else 0)
    print("配置来源（后者覆盖前者）：" + " ← ".join(sources))
    print(f"工作区：{Path(cfg['workspace']).expanduser()}")
    for k in CREW_ROLES:
        v = cfg["crew"].get(k)
        vs = v if isinstance(v, list) else [v]
        ext = [x for x in vs if isinstance(x, str) and _is_external(x)]
        note = "  ← 外发：按立项单外发档位（能 / 先脱敏再发 / 不能）用，见 references/crew.md" if ext else ""
        print(f"  {ROLE_NAMES[k]:<6}{' + '.join(map(str, vs)) or '（无）'}{note}")
    if cfg["tools"]:
        print("工具：" + ", ".join(f"{k}={v}" for k, v in cfg["tools"].items()))
    if cfg["trusted_external"]:
        print("登记过的外发取值：" + "、".join(cfg["trusted_external"]))
    print("只说「做 PPT」时：" + ("直接走本 skill（ppt_is_talk）" if cfg["ppt_is_talk"] else "先问是上台演讲还是常规汇报稿"))
    miss = [f.name for f, _, st in agents_state() if st != "same"] if (Path.home() / ".claude").is_dir() else []
    if miss:
        print(f"! 静音观众等子代理定义未装或不同：{', '.join(miss)} → 跑 deck.py agents")
    for w in warns:
        print("! " + w)
    for n in notes:
        print("· " + n)
    for e in errs:
        print("✗ " + e, file=sys.stderr)
    print("各取值怎么调用：references/crew.md")
    sys.exit(1 if errs else 0)


def agents_dir() -> Path:
    env = os.environ.get("CLAUDE_AGENTS_DIR")
    return Path(env).expanduser() if env else Path.home() / ".claude/agents"


def agents_state() -> list[tuple[Path, Path, str]]:
    """skill 自带的子代理定义（静音观众等）在 Claude Code 里装没装：missing / same / outdated。"""
    dest = agents_dir()
    out = []
    for f in sorted((SKILL / "agents").glob("*.md")):
        t = dest / f.name
        st = "missing" if not t.exists() else ("same" if t.read_bytes() == f.read_bytes() else "outdated")
        out.append((f, t, st))
    return out


def cmd_agents(a) -> None:
    if not (Path.home() / ".claude").is_dir() and not os.environ.get("CLAUDE_AGENTS_DIR"):
        print("没检测到 Claude Code（~/.claude 不存在）。别的工具里：把 agents/*.md 的定义正文（frontmatter 以下）当提示词交给新开的子代理，效果一样。")
        return
    for f, t, st in agents_state():
        if st == "same":
            print(f"✓ {f.name} 已装（{t}）")
        elif a.check:
            print(f"✗ {f.name} {'未装' if st == 'missing' else '与 skill 版本不同'}（{t}）")
        elif st == "missing" or a.force:
            t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, t)
            print(f"✓ {f.name} → {t}（新会话生效）")
        else:
            print(f"! {f.name} 与 skill 版本不同，没覆盖（可能本机改过）；确认要用 skill 版本加 --force（{t}）")


def cmd_new(a) -> None:
    d = Path(a.dir).expanduser()
    if len(d.parts) == 1 and not a.dir.startswith((".", "~", "/")):
        d = workspace() / "talks" / a.dir  # 只给短名时落到工作区 talks/ 下
    if d.exists() and any(d.iterdir()):
        die(f"{d} 已存在且非空")
    if a.stage == "acrylic-bricks":
        need_three(d.parent if d.parent.exists() else Path.cwd())  # 先备好依赖：取不到就什么都不建，修好后原命令重跑
    d.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=f".{d.name}.new-", dir=d.parent))
    um = os.umask(0)
    os.umask(um)
    tmp.chmod(0o777 & ~um)  # mkdtemp 建的是 0700，换上后按普通目录的权限
    try:
        _populate(tmp, a, d)
        if d.exists():
            d.rmdir()  # 只会是空目录（上面查过）
        os.replace(tmp, d)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)  # 只删本次建的临时目录
        raise
    hint = {
        "acrylic-bricks": "样片：浏览器打开 deck/deck.html",
        "flow-cinema": "播放器样片：浏览器打开 stage/deck.html",
        "custom": "逻辑稿拍板后填写 stage/stage-guide.md",
        "none": "纯讲稿，不建舞台目录",
    }[a.stage]
    print(f"✓ 新建 {d}（舞台：{a.stage}）\n  先填 talk/brief.md 和 talk/redlines.txt；{hint}")


def _populate(d: Path, a, final: Path) -> None:
    for sub in ["talk/material", "talk/review", "docs"]:
        (d / sub).mkdir(parents=True, exist_ok=True)
    for name in ["brief.md", "redlines.txt"]:
        shutil.copy(SKILL / "assets/templates" / name, d / "talk" / name)
    retro = (SKILL / "assets/templates/retro.md").read_text(encoding="utf-8")
    (d / "docs/retro.md").write_text(
        retro.replace("<题目>", a.title or "<题目>").replace("<舞台>", a.stage),
        encoding="utf-8",
    )
    if a.stage == "acrylic-bricks":
        for sub in ["deck", "shots", "deploy/public", "style"]:
            (d / sub).mkdir(parents=True, exist_ok=True)
        s = _fill_meta(BRICKS_STARTER.read_text(encoding="utf-8"), a.title, a.speaker, a.desc)
        (d / "deck/deck-src.html").write_text(s, encoding="utf-8")
        build(d / "deck/deck-src.html", warn=False, shown=str(final / "deck/deck.html"))
    elif a.stage == "flow-cinema":
        for sub in ["stage/media", "shots", "deploy/public", "style"]:
            (d / sub).mkdir(parents=True, exist_ok=True)
        s = _fill_meta(FLOW_STARTER.read_text(encoding="utf-8"), a.title, a.speaker, a.desc)
        (d / "stage/deck.html").write_text(s, encoding="utf-8")
    elif a.stage == "custom":
        for sub in ["stage", "shots", "deploy/public", "style"]:
            (d / sub).mkdir(parents=True, exist_ok=True)
        (d / "stage/stage-guide.md").write_text(
            STAGE_GUIDE_SKELETON.format(title=a.title or "<题目>"),
            encoding="utf-8",
        )


# ---------- doctor ----------
def _ver(cmd: list[str]) -> str | None:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (r.stdout or r.stderr).strip().splitlines()[0] if r.returncode == 0 and (r.stdout or r.stderr).strip() else None


def cmd_doctor(a) -> None:
    """开工前预检：按舞台查依赖、截图能力、剧组配置。只读，不装任何东西。"""
    bad = 0

    def row(ok: bool | None, label: str, detail: str) -> None:
        nonlocal bad
        mark = {True: "✓", False: "✗", None: "!"}[ok]
        bad += ok is False
        print(f"{mark} {label:<10}{detail}")

    web = a.stage in ("acrylic-bricks", "flow-cinema", "custom")
    row(sys.version_info >= (3, 8), "Python", sys.version.split()[0] + "（要 3.8+）")
    nv = _ver(["node", "--version"])
    if web:
        major = int(re.match(r"v?(\d+)", nv).group(1)) if nv and re.match(r"v?(\d+)", nv) else 0
        row(major >= 22, "Node", (nv or "没找到") + "（截图脚本 shoot.mjs 要 22+）")
        ch = find_chrome()
        row(bool(ch), "Chrome", ch or "没找到：装 Chrome/Chromium，或用环境变量 CHROME 指可执行文件")
    if a.stage == "acrylic-bricks":
        t = find_three(Path.cwd())
        npm = shutil.which("npm")
        row(bool(t) or (None if npm else False), "three.js",
            str(t) if t else ("没有本地副本，deck.py new/build 会用 npm 现取（要联网）" if npm else "没有本地副本也没有 npm：放一份 three.module.min.js 到 <工作区>/vendor/ 或设 TALK_DECK_THREE"))
    if a.stage == "flow-cinema":
        row(None, "gflow", "Flow 舞台出图要 gflow MCP（0.116.0+）；本脚本查不了 MCP，开工前在当前工具里调一次 gflow_auth_status")
    cfg, _, warns = load_config(_talk_here(a.dir))
    errs, notes = validate_crew(cfg)
    row(not errs, "剧组配置", "；".join(errs) if errs else "角色取值都支持（deck.py config 看详情）")
    for w in warns:
        row(None, "本场配置", w)
    vals = _crew_values(cfg["crew"])
    if any(v == "web-gemini" for v in vals if isinstance(v, str)):
        row(None, "web-gemini", "配了网页 Gemini：要装 web-gemini skill（静音观众附图要 0.5.0+），浏览器里登录 gemini.google.com")
    for v in sorted({v for v in vals if isinstance(v, str) and v.startswith("cli:")}):
        exe = v[4:].strip().split()[0] if v[4:].strip() else ""
        row(bool(exe and shutil.which(exe)), "cli", f"{v} → {shutil.which(exe) or '找不到可执行文件'}")
    if (Path.home() / ".claude").is_dir() or os.environ.get("CLAUDE_AGENTS_DIR"):
        miss = [f.name for f, _, st in agents_state() if st != "same"]
        row(None if miss else True, "子代理定义", f"未装或不同：{', '.join(miss)} → deck.py agents" if miss else "静音观众已装")
    else:
        row(None, "子代理定义", "不是 Claude Code：静音观众把 agents/talk-blind-reader.md 正文当提示词交给新开的子代理")
    w = cfg["tools"].get("wrangler")
    if w:
        row(Path(w).expanduser().exists(), "wrangler", w)
    elif web:
        row(None, "wrangler", "只有要发布公开链接时才需要：PATH 里的 wrangler 或 npx wrangler" + ("（PATH 里有）" if shutil.which("wrangler") else ""))
    print(f"{'✓ 可以开工' if not bad else f'✗ {bad} 项必须先修'}（舞台 {a.stage}）")
    sys.exit(1 if bad else 0)


# ---------- package / livecheck ----------
_EXT = r"\.(?:jpe?g|png|webp|gif|svg|avif|mp4|webm|mov|m4a|mp3|wav|ogg|woff2?|ttf|otf|css|js|json|glb|gltf|html?)"
_PATH = r"((?:\.\.?/)*[\w%][\w./% -]*?" + _EXT + r")"
REF_RE = re.compile(r"(?:src|href|poster)\s*=\s*[\"']" + _PATH + r"[\"'#?]|url\(\s*[\"']?" + _PATH + r"|[\"'`]" + _PATH + r"[\"'`]", re.I)
SRCSET_RE = re.compile(r"\bsrcset\s*=\s*[\"']([^\"']+)[\"']", re.I)
# 运行期才拼出来的路径：模板里带 ${…} 且像文件名，或 '目录/前缀' + 变量
DYN_RE = re.compile(r"`[^`\n]*\$\{[^`\n]*" + _EXT + r"[^`\n]*`|[\"']((?:\.\.?/)?[\w-]+/[\w./-]*)[\"']\s*\+", re.I)
COMMENT_RE = re.compile(r"/\*.*?\*/|<!--.*?-->|(?:^|(?<=[\s;{}(,]))//[^\n]*", re.S | re.M)


def local_refs(entry: Path) -> tuple[list[Path], list[str]]:
    """入口 HTML 里引用的本地文件。返回 (要打包的, 有问题的引用)。

    有问题的：引用了但不存在、在入口目录之外（发布包装不进去）、运行期拼出来的路径（静态看不出要哪些文件）。
    外链、data:、站点绝对路径不管。注释（/* */、<!-- -->、行首或空白后的 //）里的示例路径不算引用。
    srcset 里的每个候选路径也收（data: 与绝对地址跳过）。
    """
    from urllib.parse import unquote
    root = entry.parent.resolve()
    s = COMMENT_RE.sub("", entry.read_text(encoding="utf-8", errors="replace"))
    found: dict[Path, None] = {}
    problems: list[str] = []

    def add_ref(ref: str) -> None:
        ref = ref.strip()
        if not ref or re.match(r"^(?:[a-z][a-z0-9+.-]*:|//|/)", ref, flags=re.I):
            return
        f = (root / unquote(ref)).resolve()
        try:
            f.relative_to(root)
        except ValueError:
            problems.append(f"{ref}（在入口目录之外，发布包装不进去：挪进 {root.name}/ 里再引用）")
            return
        if f.is_file():
            found[f] = None
        else:
            problems.append(f"{ref}（不存在）")

    for m in REF_RE.finditer(s):
        add_ref(next(g for g in m.groups() if g))
    for m in SRCSET_RE.finditer(s):
        for cand in m.group(1).split(","):
            parts = cand.strip().split()
            if parts and re.fullmatch(_PATH, parts[0]):
                add_ref(parts[0])
    for m in DYN_RE.finditer(s):
        problems.append(f"{m.group(0)[:80]}（运行期拼出来的路径，静态看不出要哪些文件：改成逐个写死的路径，或确认这些文件都在后加 --allow-missing 并在发布后人工点开核对）")
    return list(found), sorted(set(problems))


def _sha(f: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(f, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cmd_package(a) -> None:
    """只把入口和它真正引用的本地文件打进 deploy/public/（入口改名 index.html），旧的整包备份到 deploy/backup/。"""
    talk = Path.cwd()
    if a.entry:
        entry = Path(a.entry)
    elif (talk / "deck/deck.html").is_file():
        entry = talk / "deck/deck.html"
    elif (talk / "stage/deck.html").is_file():
        entry = talk / "stage/deck.html"
    else:
        die("找不到入口：积木舞台是 deck/deck.html（先 build），Flow/自定义网页舞台是 stage/deck.html；别的用 --entry 指")
    if not entry.is_file():
        die(f"{entry} 不存在")
    if "/*THREE*/" in entry.read_text(encoding="utf-8", errors="replace"):
        die(f"{entry} 还带 /*THREE*/ 占位，是源文件：先 deck.py build")
    refs, problems = local_refs(entry)
    for m in problems:
        print(f"  ! {m}")
    if problems and not a.allow_missing:
        die(f"入口里有 {len(problems)} 处引用打不进包（见上）。修好再打；确认无妨才加 --allow-missing，并在汇报里写明哪几处没核")
    deploy = Path(a.deploy)
    pub = deploy / "public"
    deploy.mkdir(parents=True, exist_ok=True)
    stage_tmp = Path(tempfile.mkdtemp(prefix=".public-new-", dir=deploy))  # 同盘，最后原子换上
    try:
        shutil.copy2(entry, stage_tmp / "index.html")
        root = entry.parent.resolve()
        for f in refs:
            rel = f.relative_to(root)
            (stage_tmp / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, stage_tmp / rel)
        files = sorted(p for p in stage_tmp.rglob("*") if p.is_file())
        manifest = {str(p.relative_to(stage_tmp)).replace(os.sep, "/"): {"sha256": _sha(p), "bytes": p.stat().st_size} for p in files}
        big = [k for k, v in manifest.items() if v["bytes"] > 25 * 1024 * 1024]
        if big:
            print(f"  ! 超过 25 MiB 的单文件（Cloudflare 静态资源上限）：{', '.join(big)}")
        if a.dry_run:
            print(f"（试跑）会打包 {len(manifest)} 个文件，共 {sum(v['bytes'] for v in manifest.values()) // 1024} KB：")
            for k in manifest:
                print("  " + k)
            return
        backup = None
        if pub.is_dir() and any(pub.iterdir()):
            import time
            (deploy / "backup").mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("public-%Y%m%d-%H%M%S")
            backup = deploy / "backup" / stamp
            k = 1
            while backup.exists() or backup.with_suffix(".manifest.json").exists():
                k += 1
                backup = deploy / "backup" / f"{stamp}-{k}"
            os.replace(pub, backup)
            old_m = deploy / "manifest.json"
            if old_m.is_file():
                shutil.copy2(old_m, backup.with_suffix(".manifest.json"))
        elif pub.is_dir():
            pub.rmdir()
        os.replace(stage_tmp, pub)
        stage_tmp = None
    finally:
        if stage_tmp is not None:
            shutil.rmtree(stage_tmp, ignore_errors=True)
    (deploy / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"✓ 打包 {len(manifest)} 个文件 → {pub}（清单 {deploy / 'manifest.json'}，不在 public/ 里）")
    if backup:
        bm = backup.with_suffix(".manifest.json")
        restore_m = f" && cp {bm} {deploy / 'manifest.json'}" if bm.exists() else ""
        print(f"  上一版整包备份在 {backup}\n  回滚：rm -rf {pub} && cp -R {backup} {pub}{restore_m}，再部署一次、再跑 livecheck")


# Cloudflare Web Analytics（自动注入）会往 HTML 响应里塞一段统计脚本，内容不是我们发的，比对前去掉
CF_BEACON_RE = re.compile(rb'<script[^>]*static\.cloudflareinsights\.com/beacon[^>]*>\s*</script>\s*', re.I)


def strip_injected(body: bytes) -> tuple[bytes, bool]:
    out, n = CF_BEACON_RE.subn(b"", body)
    return out, n > 0


def cmd_livecheck(a) -> None:
    """按 deploy/manifest.json 逐个下载线上文件比 sha256，再确认配置文件与清单不在线上。"""
    import urllib.error
    import urllib.request
    mf = Path(a.deploy) / "manifest.json"
    if not mf.is_file():
        die(f"{mf} 不存在：先 deck.py package")
    manifest = json.loads(mf.read_text(encoding="utf-8"))
    base = a.url.rstrip("/") + "/"
    bad = 0

    def get(u: str) -> tuple[int, bytes]:
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "talk-deck-livecheck"}), timeout=60) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, b""
        except (urllib.error.URLError, OSError) as e:
            die(f"连不上 {u}：{getattr(e, 'reason', e)}（地址对吗？本机代理拦了 loopback 时设 NO_PROXY）")
    import hashlib
    injected = []
    for rel, meta in manifest.items():
        u = base + ("" if rel == "index.html" else urllib.request.pathname2url(rel).lstrip("/"))
        code, body = get(u)
        ok = code == 200 and hashlib.sha256(body).hexdigest() == meta["sha256"]
        if code == 200 and not ok and rel.lower().endswith((".html", ".htm")):
            clean, hit = strip_injected(body)
            if hit and hashlib.sha256(clean).hexdigest() == meta["sha256"]:
                ok = True
                injected.append(rel)
        bad += not ok
        if not ok or a.verbose:
            print(f"{'✓' if ok else '✗'} {rel}  HTTP {code}{'' if ok else '，内容和本地不一致' if code == 200 else ''}"
                  f"{'（去掉 Cloudflare 统计脚本后一致）' if rel in injected else ''}")
    if injected:
        print(f"  注：{len(injected)} 个 HTML 被 Cloudflare Web Analytics 注入了统计脚本，去掉这一段后与本地逐字节一致（不想要就在 CF 控制台关掉自动注入）")
    for leak in ("wrangler.jsonc", "wrangler.toml", "manifest.json"):
        code, _ = get(base + leak)
        if code == 200:
            bad += 1
            print(f"✗ {leak} 在线上能访问（HTTP 200）：配置文件进了站点根")
    print(f"✓ 线上和本地打包逐个一致（{len(manifest)} 个文件），配置文件访问不到" if not bad else f"✗ {bad} 处不对")
    sys.exit(1 if bad else 0)


def cmd_datauri(a) -> None:
    f = Path(a.image)
    if not f.is_file():
        die(f"{f} 不存在")
    mime = mimetypes.guess_type(f.name)[0] or "image/png"
    print(f"data:{mime};base64," + base64.b64encode(f.read_bytes()).decode())


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    x = sp.add_parser("new"); x.add_argument("dir"); x.add_argument("--stage", choices=["acrylic-bricks", "flow-cinema", "custom", "none"], default="acrylic-bricks"); x.add_argument("--title"); x.add_argument("--speaker"); x.add_argument("--desc"); x.set_defaults(fn=cmd_new)
    x = sp.add_parser("build"); x.add_argument("src"); x.add_argument("out", nargs="?")
    x.set_defaults(fn=lambda a: build(Path(a.src), Path(a.out) if a.out else None))
    x = sp.add_parser("part"); x.add_argument("group"); x.add_argument("--dir", default="."); x.set_defaults(fn=cmd_part)
    x = sp.add_parser("merge"); x.add_argument("--dir", default="."); x.set_defaults(fn=cmd_merge)
    x = sp.add_parser("audit"); x.add_argument("deck"); x.set_defaults(fn=cmd_audit)
    x = sp.add_parser("scan"); x.add_argument("script"); x.add_argument("--redlines")
    x.add_argument("--only", choices=["redlines", "hedges"]); x.set_defaults(fn=cmd_scan)
    x = sp.add_parser("config", help="看本机生效的工作区与剧组配置"); x.add_argument("--dir", help="某一场的目录（读它的 talk/crew.json）"); x.add_argument("--json", action="store_true"); x.set_defaults(fn=cmd_config)
    x = sp.add_parser("agents", help="把 skill 自带的子代理定义（静音观众）装进 ~/.claude/agents"); x.add_argument("--check", action="store_true"); x.add_argument("--force", action="store_true"); x.set_defaults(fn=cmd_agents)
    x = sp.add_parser("datauri"); x.add_argument("image"); x.set_defaults(fn=cmd_datauri)
    x = sp.add_parser("doctor", help="开工前预检：依赖、截图能力、剧组配置"); x.add_argument("--stage", choices=["acrylic-bricks", "flow-cinema", "custom", "none"], default="acrylic-bricks"); x.add_argument("--dir"); x.set_defaults(fn=cmd_doctor)
    x = sp.add_parser("package", help="打发布包：入口 + 实际引用的本地文件 → deploy/public/"); x.add_argument("--entry"); x.add_argument("--deploy", default="deploy"); x.add_argument("--dry-run", action="store_true"); x.add_argument("--allow-missing", action="store_true"); x.set_defaults(fn=cmd_package)
    x = sp.add_parser("livecheck", help="部署后按清单逐个核对线上文件"); x.add_argument("url"); x.add_argument("--deploy", default="deploy"); x.add_argument("--verbose", action="store_true"); x.set_defaults(fn=cmd_livecheck)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
