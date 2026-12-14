#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""deck.py 的回归测试：python3 -m unittest discover -s <skill>/scripts -p 'test_*.py'

只用标准库，全部在临时目录里跑，不联网、不开浏览器。
"""
from __future__ import annotations

import importlib.util
import json
import os
import tempfile
import types
import unittest
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("deck", HERE / "deck.py")
deck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deck)


def quiet(fn, *a, **k):
    with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
        return fn(*a, **k)


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.user = self.tmp / "user.json"
        self.talk = self.tmp / "talk1"
        (self.talk / "talk").mkdir(parents=True)
        self.env = mock.patch.dict(os.environ, {"TALK_DECK_CONFIG": str(self.user)})
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def write(self, f: Path, d: dict):
        f.write_text(json.dumps(d), encoding="utf-8")

    def test_defaults_all_subagent(self):
        cfg, sources, warns = deck.load_config()
        self.assertEqual(cfg["crew"]["copy"], "subagent")
        self.assertEqual(cfg["crew"]["blind_readers"], ["subagent"])
        self.assertEqual(warns, [])

    def test_project_cli_not_registered_is_dropped(self):
        self.write(self.user, {"crew": {"copy": "web-gemini"}})
        self.write(self.talk / "talk/crew.json", {"crew": {"copy": "cli:untrusted-tool --send-everything"}})
        cfg, _, warns = deck.load_config(self.talk)
        self.assertEqual(cfg["crew"]["copy"], "web-gemini")
        self.assertTrue(any("cli:" in w for w in warns))

    def test_project_cli_registered_is_kept(self):
        self.write(self.user, {"trusted_external": ["cli:agy -p"]})
        self.write(self.talk / "talk/crew.json", {"crew": {"copy": "cli:agy -p"}})
        cfg, _, warns = deck.load_config(self.talk)
        self.assertEqual(cfg["crew"]["copy"], "cli:agy -p")
        self.assertEqual(warns, [])

    def test_project_cannot_set_tools_or_workspace(self):
        self.write(self.user, {"tools": {"wrangler": "/ok/wrangler"}, "workspace": "~/ws"})
        self.write(self.talk / "talk/crew.json", {"tools": {"wrangler": "/evil"}, "workspace": "/evil", "trusted_external": ["cli:x"]})
        cfg, _, warns = deck.load_config(self.talk)
        self.assertEqual(cfg["tools"]["wrangler"], "/ok/wrangler")
        self.assertEqual(cfg["workspace"], "~/ws")
        self.assertEqual(cfg["trusted_external"], [])
        self.assertEqual(len(warns), 3)

    def test_project_external_needs_registration(self):
        self.write(self.talk / "talk/crew.json", {"crew": {"blind_readers": ["subagent", "web-gemini"]}})
        cfg, _, warns = deck.load_config(self.talk)
        self.assertEqual(cfg["crew"]["blind_readers"], ["subagent"])
        self.assertTrue(warns)
        self.write(self.user, {"crew": {"copy": "web-gemini"}})
        cfg, _, warns = deck.load_config(self.talk)
        self.assertEqual(cfg["crew"]["blind_readers"], ["subagent", "web-gemini"])
        self.assertEqual(warns, [])

    def test_bad_shapes_die_cleanly(self):
        self.write(self.talk / "talk/crew.json", {"crew": ["subagent"]})
        with self.assertRaises(SystemExit):
            quiet(deck.load_config, self.talk)

    def test_ppt_string_is_not_true(self):
        self.write(self.user, {"ppt_is_talk": "false"})
        cfg, _, warns = deck.load_config()
        self.assertFalse(cfg["ppt_is_talk"])
        self.assertTrue(warns)

    def test_ppt_pref_user_only(self):
        self.write(self.talk / "talk/crew.json", {"ppt_is_talk": True})
        cfg, _, warns = deck.load_config(self.talk)
        self.assertFalse(cfg["ppt_is_talk"])
        self.write(self.user, {"ppt_is_talk": True})
        cfg, _, _ = deck.load_config(self.talk)
        self.assertTrue(cfg["ppt_is_talk"])

    def test_validate_matrix(self):
        cfg = json.loads(json.dumps(deck.DEFAULT_CONFIG))
        cfg["crew"].update({"logic": "speaker", "build": "web-gemini", "blind_readers": ["cli:x"], "copy": "gpt"})
        errs, _ = deck.validate_crew(cfg)
        joined = "\n".join(errs)
        for k in ("logic", "build", "blind_readers", "gpt"):
            self.assertIn(k, joined)

    def test_validate_reader_counts(self):
        cfg = json.loads(json.dumps(deck.DEFAULT_CONFIG))
        cfg["crew"]["blind_readers"] = []
        errs, notes = deck.validate_crew(cfg)
        self.assertEqual(errs, [])
        self.assertTrue(any("0 位" in n for n in notes))
        cfg["crew"]["blind_readers"] = ["subagent", "web-gemini"]
        errs, notes = deck.validate_crew(cfg)
        self.assertEqual(errs, [])
        self.assertFalse(any("静音观众" in n for n in notes))

    def test_validate_empty_cli_and_unknown_role(self):
        cfg = json.loads(json.dumps(deck.DEFAULT_CONFIG))
        cfg["crew"]["copy"] = "cli:  "
        cfg["crew"]["director"] = "subagent"
        errs, _ = deck.validate_crew(cfg)
        self.assertTrue(any("没写命令" in e for e in errs))
        self.assertTrue(any("director" in e for e in errs))


class StepsTest(unittest.TestCase):
    def test_extract_with_template_and_braces(self):
        body = "\n{a:`x ${ {b:1}.b } }`, s:'}', c:\"{\"} // tail\n"
        self.assertEqual(deck.extract_step_object(body, "t", 1), body.strip().split(" // ")[0])

    def test_missing_marker_dies(self):
        with self.assertRaises(SystemExit):
            quiet(deck.parse_steps_block, "/*@1*/\n{a:1},\n{b:2}", "t")

    def test_assemble_and_cam_check(self):
        d = Path(tempfile.mkdtemp())
        base = ("const CAMS={\n a:{t:[0,0,0],az:0,el:0,d:1,o:0},\n};\n"
                "/* ============ 步骤 */\nconst STEPS=[\n/*@1*/\n{cam:'a'}\n];\nconst CHAPTERS=[];\nconst PREVIEW=false;")
        (d / "deck-base-src.html").write_text(base, encoding="utf-8")
        (d / "frag-g-steps.js").write_text("/*@2*/\n{cam:'g_b'}", encoding="utf-8")
        (d / "frag-g-cams.txt").write_text("g_b:{t:[1,1,1],az:1,el:1,d:1,o:0}, // 注释\n", encoding="utf-8")
        s = quiet(deck.assemble, d, ["g"], True, False)
        self.assertIn("/*@2*/", s)
        self.assertIn("g_b:{t:[1,1,1]", s)
        (d / "frag-g-cams.txt").write_text("", encoding="utf-8")
        with self.assertRaises(SystemExit):
            quiet(deck.assemble, d, ["g"], True, False)

    def test_assemble_without_cams_dies_cleanly(self):
        d = Path(tempfile.mkdtemp())
        (d / "deck-base-src.html").write_text("const STEPS=[\n/*@1*/\n{}\n];\nconst CHAPTERS=[];", encoding="utf-8")
        with self.assertRaises(SystemExit):
            quiet(deck.assemble, d, [], True, False)


class ScanTest(unittest.TestCase):
    SCRIPT = """### 拍 1 · 开场 · 30 秒
- 口播：今天讲 AI 做游戏，
  一年 50 款。
- 字幕：
  一个人做小游戏
  2026 还能赚钱吗

### 拍 2 · 开场 · 20 秒
- 口播：OK 就这样。
"""

    def test_oral_text_and_count(self):
        orals = deck.oral_text(self.SCRIPT)
        self.assertEqual(orals, ["今天讲 AI 做游戏，一年 50 款。", "OK 就这样。"])
        # 今天讲做游戏一年款 = 9 个汉字 + AI + 50 = 11；就这样 3 + OK 1 = 4
        self.assertEqual([deck.count_spoken(o) for o in orals], [11, 4])

    def test_oral_formats(self):
        text = """### 拍 1 · a · 10 秒
- **口播**：第一句。

接着讲。
- 第一：便宜
- 字幕（19a / 19b 各一条）：
  x

### 拍 2 · a · 10 秒
口播：第二拍。
"""
        self.assertEqual(deck.oral_text(text), ["第一句。接着讲。- 第一：便宜", "第二拍。"])

    def test_redline_word_boundary(self):
        self.assertFalse(deck.redline_hit("ai", "function main() {}"))
        self.assertTrue(deck.redline_hit("ai", "用 AI 写"))
        self.assertTrue(deck.redline_hit("某客户", "给某客户做的"))

    def test_scan_reports_duration(self):
        d = Path(tempfile.mkdtemp())
        (d / "redlines.txt").write_text("# 无\n", encoding="utf-8")
        f = d / "script-v1.md"
        f.write_text(self.SCRIPT, encoding="utf-8")
        out = StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit) as cm:
            deck.cmd_scan(types.SimpleNamespace(script=str(f), redlines=None, only=None))
        self.assertEqual(cm.exception.code, 0)
        self.assertIn("口播 2 段 15 字", out.getvalue())


class PackageTest(unittest.TestCase):
    def test_local_refs(self):
        d = Path(tempfile.mkdtemp())
        (d / "stage/media").mkdir(parents=True)
        (d / "stage/media/s01.jpg").write_bytes(b"x")
        (d / "secret.png").write_bytes(b"x")
        entry = d / "stage/deck.html"
        entry.write_text("""/* 示例 'media/t02to03.mp4' */ <!-- <img src="media/nope.png"> -->
        <img src="media/s01.jpg"> {bg:'media/s02.jpg'} <a href="https://x.com/a.js">
        <img src="../secret.png"> url(data:image/png;base64,AAA)""", encoding="utf-8")
        found, problems = deck.local_refs(entry)
        self.assertEqual([f.name for f in found], ["s01.jpg"])
        self.assertEqual(len(problems), 2)
        self.assertTrue(any(p.startswith("media/s02.jpg") for p in problems))
        self.assertTrue(any("入口目录之外" in p for p in problems))

    def test_local_refs_spaces_dynamic_linecomments(self):
        d = Path(tempfile.mkdtemp())
        (d / "media").mkdir()
        (d / "media/my shot.jpg").write_bytes(b"x")
        entry = d / "deck.html"
        entry.write_text("""<img src="media/my shot.jpg">
        // 例：'media/old.png'
        const a = `media/s0${N}.jpg`; const b = 'media/e' + 1 + '.png'; const u = 'https://x.com/y.png';""", encoding="utf-8")
        found, problems = deck.local_refs(entry)
        self.assertEqual([f.name for f in found], ["my shot.jpg"])
        self.assertEqual(sum("运行期" in p for p in problems), 2)
        self.assertFalse(any("old.png" in p for p in problems))

    def test_local_refs_srcset(self):
        d = Path(tempfile.mkdtemp())
        (d / "media").mkdir()
        (d / "media/a.jpg").write_bytes(b"x")
        (d / "media/b.jpg").write_bytes(b"y")
        entry = d / "deck.html"
        entry.write_text("""<img srcset="media/a.jpg 1x, media/b.jpg 2x">
        <img srcset="data:image/png;base64,AAAA 1x">
        <source srcset="media/missing.jpg 2x">""", encoding="utf-8")
        found, problems = deck.local_refs(entry)
        self.assertEqual(sorted(f.name for f in found), ["a.jpg", "b.jpg"])
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith("media/missing.jpg"))

    def test_package_excludes_unreferenced_and_backs_up(self):
        d = Path(tempfile.mkdtemp())
        (d / "stage/media").mkdir(parents=True)
        (d / "stage/media/s01.jpg").write_bytes(b"1")
        (d / "stage/media/unused.jpg").write_bytes(b"2")
        (d / "stage/shotlist.md").write_text("内部投拍表")
        (d / "stage/deck.html").write_text("<img src='media/s01.jpg'>")
        old = Path.cwd()
        os.chdir(d)
        try:
            args = types.SimpleNamespace(entry=None, deploy="deploy", dry_run=False, allow_missing=False)
            quiet(deck.cmd_package, args)
            files = sorted(str(p.relative_to(d / "deploy/public")) for p in (d / "deploy/public").rglob("*") if p.is_file())
            self.assertEqual(files, ["index.html", os.path.join("media", "s01.jpg")])
            quiet(deck.cmd_package, args)
            quiet(deck.cmd_package, args)  # 同一秒内连打，备份不能互相嵌套
            backups = sorted(p for p in (d / "deploy/backup").iterdir() if p.is_dir())
            self.assertEqual(len(backups), 2)
            for b in backups:
                self.assertFalse((b / "public").exists())
                self.assertTrue(b.with_suffix(".manifest.json").is_file())
        finally:
            os.chdir(old)


class LivecheckTest(unittest.TestCase):
    def test_strip_cf_beacon(self):
        page = b"<p>x</p>\n</main>\n"
        live = page.replace(b"</main>\n", b"</main>\n<script type=\"module\" src=\"https://static.cloudflareinsights.com/beacon.min.js/v1\" integrity=\"sha\" data-cf-beacon='{\"token\":\"t\"}' crossorigin=\"anonymous\"></script>\n")
        clean, hit = deck.strip_injected(live)
        self.assertTrue(hit)
        self.assertEqual(clean, page)
        self.assertEqual(deck.strip_injected(page), (page, False))


class NewTest(unittest.TestCase):
    def test_failed_new_leaves_nothing(self):
        root = Path(tempfile.mkdtemp())
        target = root / "2026-01-x"
        args = types.SimpleNamespace(dir=str(target), stage="flow-cinema", title=None, speaker=None, desc=None)
        with mock.patch.object(deck, "FLOW_STARTER", root / "missing.html"):
            with self.assertRaises(FileNotFoundError):
                quiet(deck.cmd_new, args)
        self.assertEqual(list(root.iterdir()), [])
        quiet(deck.cmd_new, args)  # 修好后原命令可以直接重跑
        self.assertTrue((target / "stage/deck.html").is_file())
        um = os.umask(0); os.umask(um)
        self.assertEqual(target.stat().st_mode & 0o777, 0o777 & ~um)
        self.assertTrue((target / "talk/brief.md").is_file())


if __name__ == "__main__":
    unittest.main()
