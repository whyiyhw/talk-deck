# talk-deck

**Direct a live talk like a short film — beat-by-beat spoken script, visual storyboard, and an expressive web stage (desktop + true portrait mobile) as an AI Agent Skill.**

<p align="center">
  <img src="https://img.shields.io/badge/license-MIT-f5a623?style=flat-square" alt="MIT License">
  <img src="https://img.shields.io/badge/version-0.7.1-2ea043?style=flat-square" alt="v0.7.1">
  <img src="https://img.shields.io/badge/agent--skill-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Cursor-2b2b32?style=flat-square" alt="Agent Skill">
  &nbsp;·&nbsp; <a href="./README.zh.md">简体中文</a>
</p>

> **Live demos built with this skill:** **[vibecoding.whyiyhw.com](https://vibecoding.whyiyhw.com)** (try it on both desktop and mobile!)

> **Note:** the skill's working instructions (`SKILL.md`, `references/`, `stages/`) are written in Chinese — your agent reads them directly. The frontmatter description carries English triggers; this README covers the English overview.

Most "AI slide generators" jump straight to bullet-point templates. **`talk-deck` reverses the order**: lock what the speaker actually says first, lock the single visual idea per beat next, verify it with silent blind-readers who only see screenshots, and only then ship.

---

## Live Showcase

Two real talks produced end-to-end with `talk-deck` — desktop 16:9 presentation + independently composed mobile portrait layout (not a shrunken horizontal slide):

| Talk & Stage | Desktop (16:9) | Mobile Portrait (390px) |
|---|---|---|
| **[From Vibe Coding to Vibe Working](https://vibecoding.whyiyhw.com/vibe-working/)**<br>Built-in `acrylic-bricks` 3D stage (Three.js single-file HTML) | <img src="docs/media/vibe-working-desktop.jpg" alt="Vibe Working desktop 3D acrylic bricks stage" width="460"> | <img src="docs/media/vibe-working-mobile.jpg" alt="Vibe Working mobile portrait layout" width="190"> |
| **[Solo Derby 2026](https://vibecoding.whyiyhw.com/solo-derby/)**<br>`custom` 2D interactive split-flap odds board stage | <img src="docs/media/solo-derby-desktop.jpg" alt="Solo Derby desktop split-flap board" width="460"> | <img src="docs/media/solo-derby-mobile.jpg" alt="Solo Derby mobile portrait layout" width="190"> |

---

## What It Does (and Doesn't)

- **Built for:** Live tech talks, conference keynotes, demos, and storytelling decks where you want a memorable stage and a natural spoken script.
- **Not for:** Routine corporate `.pptx` reports, polishing an existing essay, or cutting final narrated videos.

### Two-Layer Architecture

1. **First Half — Director & Writer (stage-agnostic)**
   `Brief → Spoken Rehearsal → Logic Outline → Beat-by-Beat Script & Frozen Subtitles → Visual Storyboard`
   Strict ordering: never start building visuals before the speaker approves the words.
2. **Second Half — Pluggable Visual Stage**
   - **`acrylic-bricks`** (built-in): Single-file Three.js acrylic LEGO-style 3D stage with auto-framed portrait cameras.
   - **`flow-cinema`** (built-in): Text-free 2K keyframes + optional image-to-video transitions + native HTML typography & evidence panels.
   - **`custom`**: Bring your own interactive 2D web stage, Keynote, or Remotion — implement `window.__deck` to inherit the full screenshot, mobile audit, and blind-reading pipeline.
   - **`none`**: Script-only mode when presenting without a screen.

### Built-in Quality Gates

- **Role separation ("Crew"):** Logic, copywriting, storyboarding, building, and blind-reading are separated into independent contexts — the author never grades their own slides. Configurable across `subagent`, `speaker`, external CLIs (`cli:<cmd>`), or web models via `~/.config/talk-deck/config.json`. Works out of the box with zero config (all `subagent`).
- **Silent blind-reading:** Fresh reviewers (`agents/talk-blind-reader.md`) see *only* screenshots — no script — and report what they think each beat means, exposing visual metaphors that don't land.
- **Real-GPU capture & portrait font gate (`scripts/shoot.mjs`):** Drives real Chrome/Chromium via CDP to render desktop frames, transition mid-frames, and WeChat/mobile viewports — mechanically checking rendered font sizes (`>= 12px`) and clipping at any screen edge (left/right/top/bottom) on every step.
- **Clean packaging & live verification (`scripts/deck.py`):** Packages only the entry HTML and actually referenced local assets (keeping drafts and notes out), creates timestamped rollback backups, and verifies deployed files by SHA-256 (`livecheck`).

---

## Install

### Option 1: via `skills` CLI (recommended)

```bash
npx skills add whyiyhw/talk-deck
```

### Option 2: Direct `git clone`

Clone directly into your agent's skills directory (e.g., Claude Code, Codex, Cursor, or Antigravity):

```bash
# Claude Code
git clone https://github.com/whyiyhw/talk-deck.git ~/.claude/skills/talk-deck

# Or shared agent skills directory
git clone https://github.com/whyiyhw/talk-deck.git ~/.agents/skills/talk-deck
```

Optional (Claude Code): install the bundled silent blind-reader subagent definition into `~/.claude/agents/`:

```bash
python3 ~/.claude/skills/talk-deck/scripts/deck.py agents
```

---

## Quick Start

1. **Check your environment** (read-only preflight for Python, Node 22+, Chrome/Chromium, Three.js, and crew config):

   ```bash
   # K = the installed skill directory (change if you installed it elsewhere)
   K=~/.claude/skills/talk-deck
   python3 "$K/scripts/deck.py" doctor --stage acrylic-bricks
   ```

2. **Just ask your coding agent** to start a talk:

   > "Use talk-deck to prepare a 20-minute talk on *\<your topic\>*."

   The agent will scaffold a talk workspace (default `~/talk-deck/talks/YYYY-MM-slug/`), walk you through the brief and a quick spoken rehearsal, draft logic → script → storyboard, build the stage, run automated screenshots + silent blind-reading, and prepare the deployment bundle.

### Core CLI Commands

```bash
K=~/.claude/skills/talk-deck   # adjust if installed elsewhere

# Scaffold a new talk (--stage: acrylic-bricks | flow-cinema | custom | none)
python3 $K/scripts/deck.py new 2026-12-my-talk --stage acrylic-bricks --title "Title" --speaker "Name"

# Inspect effective workspace & crew config
python3 $K/scripts/deck.py config

# Scan script for redline words, unresolved placeholders, and spoken duration estimate
python3 $K/scripts/deck.py scan talk/script-v1.md

# Build single-file HTML (acrylic-bricks stage)
python3 $K/scripts/deck.py build deck/deck-src.html

# Audit & shoot desktop + mobile portrait contact sheets
python3 $K/scripts/deck.py audit deck/deck.html
node $K/scripts/shoot.mjs deck/deck.html --out shots/v1 --sheet
node $K/scripts/shoot.mjs deck/deck.html --wechat --out shots/m --prefix m- --sheet

# Package minimal deploy bundle & verify live deployment
python3 $K/scripts/deck.py package --dry-run
python3 $K/scripts/deck.py livecheck https://your-domain.example/
```

---

## Requirements

- **Python 3.8+** (standard library only — zero pip dependencies)
- **Node.js 22+** (built-in WebSocket/CDP — zero npm dependencies for `shoot.mjs`)
- **Chrome or Chromium** (for web stage audit & real-GPU screenshot capture; auto-detected via `CHROME` env, standard macOS/Windows paths, or `PATH`)
- **Three.js** (only needed for `acrylic-bricks`; `deck.py` resolves or fetches it via `npm` automatically)

---

## Optional External Tools (none required)

The skill works out of the box with zero configuration (all roles use `subagent`, default stage is `acrylic-bricks`). Everything below is an optional extra — the full table with fallbacks lives in [`references/crew.md`](./references/crew.md) ("可选外部工具与退路"):

| Tool / integration | Used for | If you don't have it |
|---|---|---|
| `subagent` (default) | All five crew roles | Built into your agent tool; no setup needed |
| `web-gemini` skill | External model for writing / silent blind-reading (browser Gemini) | Use `subagent`, or configure any `cli:<cmd>` of your own |
| `cli:<cmd>` | Any headless CLI as an external model (e.g. `claude -p`, `codex exec -`) | Use `subagent` |
| `gflow` MCP (0.116.0+) | Only for `flow-cinema` keyframes and transition videos | Use `--stage acrylic-bricks` (default), `custom`, or `none` |
| Image-gen tools (`gflow` `nano3`/`nano2`, `codex-imagegen`, etc.) | Optional style impression images during style exploration | Skip impression images and build a sample directly |
| `anti-generic-design` skill | Optional style-diversity guidance | Follow the three hard requirements + banned list in `references/style.md` |

---

## Repository Structure

```text
.
├── SKILL.md                  # Main skill instructions & workflow
├── CHANGELOG.md              # Release history
├── agents/                   # Bundled silent blind-reader subagent definition
├── assets/                   # Config example & brief/script/storyboard templates
├── references/               # Guides: logic, copy, storyboard, style, crew, stage-contract, verify, ship, pitfalls
├── scripts/
│   ├── deck.py               # Scaffolding, config, doctor, scan, build, merge, audit, package, livecheck
│   ├── shoot.mjs             # Headless Chrome CDP screenshotter + mobile font/overflow checker
│   └── test_deck.py          # Standard-library unit test suite
└── stages/
    ├── acrylic-bricks/       # Built-in 3D acrylic brick stage starter & templates
    └── flow-cinema/          # Built-in Google Flow cinema stage player & templates
```

---

## License

[MIT](./LICENSE) © 2026 whyiyhw
