import io
import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import cowboy  # noqa: E402

_PS_BIN = shutil.which("powershell") or shutil.which("pwsh")
_GIT_BASH = pathlib.Path(r"C:\Program Files\Git\bin\bash.exe")
_BASH_BIN = shutil.which("bash") or (str(_GIT_BASH) if _GIT_BASH.is_file() else None)


def _make_dir_link(src: pathlib.Path, dst: pathlib.Path) -> None:
    """Create a Windows Directory Junction (no admin needed) or POSIX symlink."""
    if os.name == "nt":
        if not _PS_BIN:
            raise RuntimeError("PowerShell or pwsh executable required on Windows")
        proc = subprocess.run(
            [_PS_BIN, "-NoProfile", "-Command", f"New-Item -ItemType Junction -Path '{dst}' -Target '{src}' | Out-Null"],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"Failed creating Junction {dst} -> {src}: {proc.stderr}")
    else:
        os.symlink(src, dst)


def _unlink_dir_link(path: pathlib.Path) -> None:
    if os.name == "nt" and _PS_BIN:
        subprocess.run(
            [_PS_BIN, "-NoProfile", "-Command", f"[System.IO.Directory]::Delete('{path}', $false)"],
            capture_output=True,
            text=True,
        )
    elif path.is_symlink():
        path.unlink()


def _build_standalone_copy(tmp_path: pathlib.Path) -> pathlib.Path:
    skill_dst = tmp_path / "standalone_skill"
    shutil.copytree(REPO_ROOT / "skills" / "prompt-cowboy", skill_dst)
    (skill_dst / "data").mkdir(parents=True, exist_ok=True)
    (skill_dst / "scripts").mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / "data" / "catalog.json", skill_dst / "data" / "catalog.json")
    shutil.copy2(REPO_ROOT / "scripts" / "cowboy.py", skill_dst / "scripts" / "cowboy.py")
    return skill_dst


def _to_bash_path(win_or_posix: pathlib.Path) -> str:
    if os.name != "nt":
        return str(win_or_posix)
    s = win_or_posix.resolve().as_posix()
    if len(s) >= 2 and s[1] == ":":
        return f"/{s[0].lower()}{s[2:]}"
    return s


class TestCowboyCLI(unittest.TestCase):
    def test_repo_verify_passes(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cowboy.cmd_verify(REPO_ROOT, REPO_ROOT / "skills" / "prompt-cowboy")
        self.assertEqual(rc, 0, msg=buf.getvalue())
        self.assertIn("Zero-Price-Gate=CLEAN", buf.getvalue())
        self.assertIn("Zero-Secret-Gate=CLEAN", buf.getvalue())

    def test_standalone_verify_passes_without_git(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_dst = _build_standalone_copy(pathlib.Path(tmp))
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cowboy.cmd_verify(skill_dst, skill_dst)
            self.assertEqual(rc, 0, msg=buf.getvalue())
            self.assertIn("Zero-Secret-Gate=CLEAN", buf.getvalue())

    def test_zero_secret_and_pii_gate_blocks_tokens_and_emails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            skill_dst = _build_standalone_copy(tmp_path)

            # 1) Direct token injection into memory/learned.json (must redact secret value)
            secret_val = "sk-" + "test123456"
            learned = skill_dst / "memory" / "learned.json"
            data = json.loads(learned.read_text(encoding="utf-8"))
            data["learned_axes"] = [f"token={secret_val}"]
            learned.write_text(json.dumps(data) + "\n", encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cowboy.cmd_verify(skill_dst, skill_dst)
            self.assertEqual(rc, 1)
            self.assertIn("Secret/token pattern found", buf.getvalue())
            self.assertNotIn(secret_val, buf.getvalue())

            # 2) Email injection via a linked/junctioned memory directory (must redact email)
            email_val = "user" + "@" + "example.com"
            data["learned_axes"] = []
            learned.write_text(json.dumps(data) + "\n", encoding="utf-8")
            linked_mem = tmp_path / "external_memory"
            shutil.copytree(skill_dst / "memory", linked_mem)
            shutil.rmtree(skill_dst / "memory")
            _make_dir_link(linked_mem, skill_dst / "memory")
            try:
                ext_learned = linked_mem / "learned.json"
                ext_data = json.loads(ext_learned.read_text(encoding="utf-8"))
                ext_data["learned_axes"] = [f"contact {email_val}"]
                ext_learned.write_text(json.dumps(ext_data) + "\n", encoding="utf-8")

                buf2 = io.StringIO()
                with redirect_stdout(buf2):
                    rc2 = cowboy.cmd_verify(skill_dst, skill_dst)
                self.assertEqual(rc2, 1)
                self.assertIn("Email PII found", buf2.getvalue())
                self.assertNotIn(email_val, buf2.getvalue())

                # 3) Escaped unicode \u0040 inside JSON must still fail decoded check (redacted)
                raw_escaped = (
                    '{\n  "schema_version": "1.0",\n  "learned_axes": '
                    '["contact user\\u0040example.com"],\n  "notes": "x"\n}\n'
                )
                ext_learned.write_text(raw_escaped, encoding="utf-8")
                buf3 = io.StringIO()
                with redirect_stdout(buf3):
                    rc3 = cowboy.cmd_verify(skill_dst, skill_dst)
                self.assertEqual(rc3, 1)
                self.assertIn("Email PII found", buf3.getvalue())
                self.assertIn("decoded JSON", buf3.getvalue())
                self.assertNotIn(email_val, buf3.getvalue())
            finally:
                _unlink_dir_link(skill_dst / "memory")

    def test_zero_price_gate_across_junction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            skill_dst = _build_standalone_copy(tmp_path)
            linked_refs = tmp_path / "external_refs"
            shutil.copytree(skill_dst / "references", linked_refs)
            shutil.rmtree(skill_dst / "references")
            _make_dir_link(linked_refs, skill_dst / "references")
            try:
                price_txt = "$" + "49/month"
                (linked_refs / "leak.md").write_text(f"Plan: {price_txt}", encoding="utf-8")
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = cowboy.cmd_verify(skill_dst, skill_dst)
                self.assertEqual(rc, 1)
                self.assertIn("Price pattern found", buf.getvalue())
                self.assertNotIn(price_txt, buf.getvalue())
            finally:
                _unlink_dir_link(skill_dst / "references")

    def test_duplicate_catalog_id_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_dst = _build_standalone_copy(pathlib.Path(tmp))
            cat_file = skill_dst / "data" / "catalog.json"
            cat = json.loads(cat_file.read_text(encoding="utf-8"))
            cat["tools"].append(dict(cat["tools"][0]))
            cat_file.write_text(json.dumps(cat, ensure_ascii=False), encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cowboy.cmd_verify(skill_dst, skill_dst)
            self.assertEqual(rc, 1)
            self.assertIn("Duplicate tool id", buf.getvalue())

    def test_normalize_query_and_aliases_search(self) -> None:
        self.assertEqual(cowboy.normalize_query("  أُودِيوـبِنّ  "), "اوديوبن")
        self.assertEqual(cowboy.normalize_query("Prompt-Cowboy_360"), "prompt cowboy 360")

        skill_dir = REPO_ROOT / "skills" / "prompt-cowboy"
        for q, expected_id in (("برومبت كاوبوي", "prompt-cowboy"), ("أوديو بن", "audiopen")):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cowboy.cmd_search(skill_dir, q, asks=None, oss=None, claude=None)
            self.assertEqual(rc, 0)
            self.assertIn(f"[{expected_id}]", buf.getvalue())

    @unittest.skipUnless(_PS_BIN is not None, "PowerShell or pwsh executable required")
    def test_powershell_installer_link_reinstall_uninstall_and_copy_safety(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            fake_repo = tmp_path / "fake_repo"
            shutil.copytree(REPO_ROOT / "skills" / "prompt-cowboy", fake_repo / "skills" / "prompt-cowboy")
            (fake_repo / "data" / "sources").mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO_ROOT / "data" / "catalog.json", fake_repo / "data" / "catalog.json")
            # Deliberate dummy gist archive containing price string outside skill/data copy target
            (fake_repo / "data" / "sources" / "prompt-cowboy--5.md").write_text(
                "Legacy price: " + "$" + "99/month\n", encoding="utf-8"
            )
            (fake_repo / "scripts").mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO_ROOT / "scripts" / "cowboy.py", fake_repo / "scripts" / "cowboy.py")
            shutil.copy2(REPO_ROOT / "scripts" / "install.ps1", fake_repo / "scripts" / "install.ps1")
            shutil.copytree(REPO_ROOT / "commands", fake_repo / "commands")

            fake_agy_root = tmp_path / "fake_agy_skills"
            fake_oc_root = tmp_path / "oc" / "skills"
            fake_claude_root = tmp_path / "cl" / "skills"
            installer = fake_repo / "scripts" / "install.ps1"

            def run_ps(*extra_args: str) -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    [
                        _PS_BIN,
                        "-NoProfile",
                        "-ExecutionPolicy",
                        "Bypass",
                        "-File",
                        str(installer),
                        "-AntigravityRoot",
                        str(fake_agy_root),
                        "-OpenCodeRoot",
                        str(fake_oc_root),
                        "-ClaudeRoot",
                        str(fake_claude_root),
                        *extra_args,
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )

            installed_dir = fake_agy_root / "prompt-cowboy"
            repo_learned = fake_repo / "skills" / "prompt-cowboy" / "memory" / "learned.json"
            agy_wf_dir = fake_agy_root.parent / "workflows"
            oc_cmd_dir = fake_oc_root.parent / "commands"
            cl_cmd_dir = fake_claude_root.parent / "commands"
            agy_wf_dir.mkdir(parents=True, exist_ok=True)
            oc_cmd_dir.mkdir(parents=True, exist_ok=True)
            existing_wf = agy_wf_dir / "00-existing.md"
            existing_oc_cmd = oc_cmd_dir / "new.md"
            existing_wf.write_text("# Keep me\n", encoding="utf-8")
            existing_oc_cmd.write_text("# Keep OpenCode cmd\n", encoding="utf-8")

            if os.name == "nt":
                # 1) Install with -Link (default) installs Junctions + Antigravity workflows slash commands
                p1 = run_ps("-Link")
                self.assertEqual(p1.returncode, 0, msg=p1.stdout + p1.stderr)
                self.assertTrue((agy_wf_dir / "cowboy.md").is_file())
                self.assertTrue((agy_wf_dir / "cowboy-save.md").is_file())
                for sub in ("memory", "library", "references"):
                    sub_path = installed_dir / sub
                    self.assertTrue(sub_path.exists())
                    self.assertEqual(
                        sub_path.resolve(),
                        (fake_repo / "skills" / "prompt-cowboy" / sub).resolve(),
                    )
                self.assertNotEqual((installed_dir / "data").resolve(), (fake_repo / "data").resolve())

                # 2) Write sentinel through installed path and confirm repo sees it immediately
                inst_learned = installed_dir / "memory" / "learned.json"
                payload = json.loads(inst_learned.read_text(encoding="utf-8"))
                payload["learned_axes"] = ["SENTINEL_V11"]
                inst_learned.write_text(json.dumps(payload) + "\n", encoding="utf-8")
                self.assertEqual(json.loads(repo_learned.read_text(encoding="utf-8"))["learned_axes"], ["SENTINEL_V11"])

                # 3) Standalone verify inside linked install must succeed without scanning data/sources/prompt-cowboy--5.md
                vp = subprocess.run(
                    [sys.executable, "-X", "utf8", str(installed_dir / "scripts" / "cowboy.py"), "verify"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                self.assertEqual(vp.returncode, 0, msg=vp.stdout + vp.stderr)
                self.assertIn("Zero-Price-Gate=CLEAN", vp.stdout)

                # 4) Reinstall -Link (twice) and verify sentinel survives AND backup pruning <= 2
                self.assertEqual(run_ps("-Link").returncode, 0)
                self.assertEqual(run_ps("-Link").returncode, 0)
                self.assertEqual(run_ps("-Link").returncode, 0)
                self.assertEqual(json.loads(repo_learned.read_text(encoding="utf-8"))["learned_axes"], ["SENTINEL_V11"])
                backups = list((fake_agy_root / ".backups").glob("prompt-cowboy_*"))
                self.assertLessEqual(len(backups), 2)

                # 5) Uninstall must leave fake_repo learned.json, SKILL.md, and existing sibling workflows untouched
                pu = run_ps("-Uninstall")
                self.assertEqual(pu.returncode, 0, msg=pu.stdout + pu.stderr)
                self.assertFalse(installed_dir.exists())
                self.assertFalse((agy_wf_dir / "cowboy.md").exists())
                self.assertTrue(existing_wf.is_file())
                self.assertTrue((fake_repo / "skills" / "prompt-cowboy" / "SKILL.md").is_file())
                self.assertEqual(json.loads(repo_learned.read_text(encoding="utf-8"))["learned_axes"], ["SENTINEL_V11"])
            else:
                # Non-Windows OS running pwsh must fail cleanly on -Link instead of pretending to link
                p_nonwin = run_ps("-Link")
                self.assertNotEqual(p_nonwin.returncode, 0)

            # 6) Install with -Copy (-Antigravity explicit), add nested template + local profile
            pc1 = run_ps("-Copy", "-Antigravity")
            self.assertEqual(pc1.returncode, 0, msg=pc1.stdout + pc1.stderr)
            copy_learned = installed_dir / "memory" / "learned.json"
            cp_payload = json.loads(copy_learned.read_text(encoding="utf-8"))
            cp_payload["learned_axes"] = ["COPY_SENTINEL"]
            copy_learned.write_text(json.dumps(cp_payload) + "\n", encoding="utf-8")

            local_prof = installed_dir / "memory" / "user-profile.local.json"
            local_prof.write_text('{"custom_local_pref": true}\n', encoding="utf-8")
            custom_tpl = installed_dir / "library" / "user-templates" / "my-note.md"
            nested_tpl = installed_dir / "library" / "user-templates" / "sub" / "deep-note.md"
            nested_tpl.parent.mkdir(parents=True, exist_ok=True)
            custom_tpl.write_text("# My Saved Note\n", encoding="utf-8")
            nested_tpl.write_text("# Deep Nested Note\n", encoding="utf-8")

            pc2 = run_ps("-Copy", "-Antigravity")
            self.assertEqual(pc2.returncode, 0, msg=pc2.stdout + pc2.stderr)
            self.assertEqual(json.loads(copy_learned.read_text(encoding="utf-8"))["learned_axes"], ["COPY_SENTINEL"])
            self.assertTrue(local_prof.is_file())
            self.assertTrue(custom_tpl.is_file())
            self.assertTrue(nested_tpl.is_file())

            # -NoCommands skips command wrappers cleanly; default installs them on all 3 targets
            pc_nocmd = run_ps("-Copy", "-OpenCode", "-Claude", "-NoCommands")
            self.assertEqual(pc_nocmd.returncode, 0, msg=pc_nocmd.stdout + pc_nocmd.stderr)
            self.assertFalse((oc_cmd_dir / "cowboy.md").exists())
            self.assertFalse((cl_cmd_dir / "cowboy-save.md").exists())

            pc_all = run_ps("-Copy", "-All")
            self.assertEqual(pc_all.returncode, 0, msg=pc_all.stdout + pc_all.stderr)
            self.assertTrue((agy_wf_dir / "cowboy.md").is_file())
            self.assertTrue((oc_cmd_dir / "cowboy.md").is_file())
            self.assertTrue((cl_cmd_dir / "cowboy-save.md").is_file())

            pu_cmd = run_ps("-Uninstall", "-OpenCode", "-Claude")
            self.assertEqual(pu_cmd.returncode, 0)
            self.assertFalse((oc_cmd_dir / "cowboy.md").exists())
            self.assertTrue(existing_oc_cmd.is_file())

            if os.name == "nt":
                # Switching -Copy -> -Link must emit explicit .backups warning
                p_switch = run_ps("-Link", "-Antigravity")
                self.assertEqual(p_switch.returncode, 0, msg=p_switch.stdout + p_switch.stderr)
                self.assertIn(".backups", p_switch.stdout + p_switch.stderr)
                self.assertEqual(run_ps("-Uninstall", "-Antigravity").returncode, 0)

    def test_v12_guards_schema_and_skill_invariants(self) -> None:
        skill_dir = REPO_ROOT / "skills" / "prompt-cowboy"
        settings = json.loads((skill_dir / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(settings.get("version"), "1.3.0")
        self.assertIs(settings.get("coaching_tip_enabled"), True)
        self.assertEqual(
            settings.get("blast_radius_guard"),
            {
                "enabled": True,
                "require_test_if_touched": True,
                "forbid_unrelated_edits": True,
            },
        )
        self.assertEqual(
            settings.get("verification_triggers"),
            [
                "touches_working_code",
                "file_changed_since_last_read",
                "another_agent_edited_same_file",
                "sensitive_path",
            ],
        )

        profile = json.loads((skill_dir / "memory" / "user-profile.json").read_text(encoding="utf-8"))
        self.assertNotIn("learned_axes", profile)
        self.assertIs(profile["engineering_defaults"].get("prefer_clean_root_cause_no_patchwork"), True)
        self.assertTrue((skill_dir / "memory" / "learned.json").read_bytes().endswith(b"\n"))

        skill_text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(skill_text.splitlines()), 100)
        phase2_section = skill_text.split("### Phase 2", 1)[1].split("### Phase 3", 1)[0]
        self.assertIn("Never write", phase2_section)
        for token in (
            "risk_files",
            "untouched_working_guards",
            "LastWriteTime",
            "mtime",
            "blast_radius_guard",
            "verification_triggers",
            "coaching_tip_enabled",
            "cowboy.py save",
        ):
            self.assertIn(token, skill_text)

        standalone_text = (REPO_ROOT / "prompts" / "STANDALONE-COWBOY-PROMPT.md").read_text(encoding="utf-8")
        self.assertIn("<regression_guards>", standalone_text)
        portable_tpl = (skill_dir / "library" / "templates" / "portable-super-prompt.md").read_text(encoding="utf-8")
        self.assertIn("<regression_guards>", portable_tpl)
        router_txt = (skill_dir / "references" / "frameworks-router.md").read_text(encoding="utf-8")
        self.assertIn("<regression_guards>", router_txt)
        feature_tpl = (skill_dir / "library" / "templates" / "feature-spec-360.md").read_text(encoding="utf-8")
        self.assertIn("risk_files", feature_tpl)
        self.assertIn("untouched_working_guards", feature_tpl)

    def test_v13_verify_fault_injections_and_sources_scan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            skill_dst = _build_standalone_copy(tmp_path)

            # 1) Plain comma numbers like 2026,12 or 12,982 stars must NOT trigger false price hits
            ref_note = skill_dst / "references" / "ok-numbers.md"
            ref_note.write_text("Release 2026,12 and 12,982 stars with 1,00 ratio.\n", encoding="utf-8")
            self.assertEqual(cowboy.cmd_verify(skill_dst, skill_dst), 0)

            # 2) EGP / Arabic pound + AWS AKIA + Slack xoxb must fail cleanly with redacted output
            akia = "AKIA" + "IOSFODNN7EXAMPLE"
            slack = "xoxb-" + "1234567890-abcdef"
            ref_note.write_text(f"Budget: EGP 250 or 500 جنيه\nKey: {akia}\nSlack: {slack}\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cowboy.cmd_verify(skill_dst, skill_dst)
            self.assertEqual(rc, 1)
            out = buf.getvalue()
            self.assertIn("Price pattern found", out)
            self.assertIn("Secret/token pattern found", out)
            self.assertNotIn(akia, out)
            self.assertNotIn(slack, out)
            ref_note.unlink()

            # 3) Disallowed frontmatter key (argument-hint) must fail
            skill_md = skill_dst / "SKILL.md"
            orig_skill = skill_md.read_text(encoding="utf-8")
            skill_md.write_text(orig_skill.replace("license: MIT\n", "license: MIT\nargument-hint: foo\n", 1), encoding="utf-8")
            buf_fm = io.StringIO()
            with redirect_stdout(buf_fm):
                rc_fm = cowboy.cmd_verify(skill_dst, skill_dst)
            self.assertEqual(rc_fm, 1)
            self.assertIn("disallowed key", buf_fm.getvalue())
            skill_md.write_text(orig_skill, encoding="utf-8")

            # 4) Malformed user-profile.local.json must fail
            local_prof = skill_dst / "memory" / "user-profile.local.json"
            local_prof.write_text("{invalid json", encoding="utf-8")
            buf_lp = io.StringIO()
            with redirect_stdout(buf_lp):
                rc_lp = cowboy.cmd_verify(skill_dst, skill_dst)
            self.assertEqual(rc_lp, 1)
            self.assertIn("Invalid JSON", buf_lp.getvalue())
            local_prof.unlink()

            # 5) Invalid catalog status & missing url must fail
            cat_file = skill_dst / "data" / "catalog.json"
            cat = json.loads(cat_file.read_text(encoding="utf-8"))
            cat["tools"][0]["status"] = "broken_status"
            cat["tools"][1]["url"] = ""
            cat_file.write_text(json.dumps(cat, ensure_ascii=False) + "\n", encoding="utf-8")
            buf_cat = io.StringIO()
            with redirect_stdout(buf_cat):
                rc_cat = cowboy.cmd_verify(skill_dst, skill_dst)
            self.assertEqual(rc_cat, 1)
            self.assertIn("invalid status", buf_cat.getvalue())
            self.assertIn("missing non-empty url", buf_cat.getvalue())

            # 6) Repo layout collect_price_scan_targets must include data/sources/_all_urls.txt
            fake_repo = tmp_path / "fake_repo_scan"
            (fake_repo / "data" / "sources").mkdir(parents=True, exist_ok=True)
            all_urls = fake_repo / "data" / "sources" / "_all_urls.txt"
            all_urls.write_text("https://example.com\n", encoding="utf-8")
            targets = cowboy.collect_price_scan_targets(fake_repo, skill_dst)
            self.assertIn(all_urls.resolve(), targets)

            # 7) _rel_to_repo_or_err catches ValueError cleanly
            errs: list[str] = []
            rel_res = cowboy._rel_to_repo_or_err(tmp_path.parent.resolve(), tmp_path.resolve(), "paths.save_profile", errs)
            self.assertIsNone(rel_res)
            self.assertEqual(len(errs), 1)
            self.assertIn("outside repository root", errs[0])

    def test_atomic_save_command_and_guards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            skill_dst = _build_standalone_copy(tmp_path)

            # 1) Save --axis deduplicated with trailing newline
            for _ in range(2):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = cowboy.cmd_save(skill_dst, axis="Prefer small atomic PRs")
                self.assertEqual(rc, 0, msg=buf.getvalue())
            learned_path = skill_dst / "memory" / "learned.json"
            self.assertTrue(learned_path.read_bytes().endswith(b"\n"))
            self.assertEqual(json.loads(learned_path.read_text(encoding="utf-8"))["learned_axes"], ["Prefer small atomic PRs"])

            # 2) Save --local to user-profile.local.json
            buf_loc = io.StringIO()
            with redirect_stdout(buf_loc):
                rc_loc = cowboy.cmd_save(skill_dst, axis="Local workspace preference", local_only=True)
            self.assertEqual(rc_loc, 0, msg=buf_loc.getvalue())
            loc_file = skill_dst / "memory" / "user-profile.local.json"
            self.assertTrue(loc_file.is_file())
            self.assertEqual(json.loads(loc_file.read_text(encoding="utf-8"))["learned_axes"], ["Local workspace preference"])

            # 3) Save --template and verify recursive cmd_library discovery
            src_tpl = tmp_path / "src-tpl.md"
            src_tpl.write_text("# Saved User Template\n- Step 1\n", encoding="utf-8")
            buf_tpl = io.StringIO()
            with redirect_stdout(buf_tpl):
                rc_tpl = cowboy.cmd_save(skill_dst, template_src=str(src_tpl), name="custom-flow")
            self.assertEqual(rc_tpl, 0, msg=buf_tpl.getvalue())
            nested_tpl = skill_dst / "library" / "user-templates" / "nested" / "sub-flow.md"
            nested_tpl.parent.mkdir(parents=True, exist_ok=True)
            nested_tpl.write_text("# Nested\n", encoding="utf-8")

            buf_lib = io.StringIO()
            with redirect_stdout(buf_lib):
                self.assertEqual(cowboy.cmd_library(skill_dst), 0)
            self.assertIn("[user:custom-flow]", buf_lib.getvalue())
            self.assertIn("[user:nested/sub-flow]", buf_lib.getvalue())
            self.assertEqual(cowboy.cmd_verify(skill_dst, skill_dst), 0)

            # 4) Reject secrets, emails, prices, and bad slugs without modifying learned.json or leaking value
            before = learned_path.read_text(encoding="utf-8")
            bad_tok = "sk-" + "saveleak999"
            bad_mail = "leak" + "@" + "example.com"
            bad_price = "$" + "79/month"
            for payload in (bad_tok, bad_mail, bad_price):
                buf_bad = io.StringIO()
                with redirect_stdout(buf_bad):
                    rc_bad = cowboy.cmd_save(skill_dst, axis=f"bad {payload}")
                self.assertEqual(rc_bad, 1)
                self.assertNotIn(payload, buf_bad.getvalue())
            self.assertEqual(learned_path.read_text(encoding="utf-8"), before)
            self.assertEqual(cowboy.cmd_save(skill_dst, template_src=str(src_tpl), name="../evil"), 1)
            self.assertEqual(cowboy.cmd_save(skill_dst, template_src=str(src_tpl), name=".gitkeep"), 1)

    def test_ssrf_guard_blocks_loopback_private_and_bad_schemes(self) -> None:
        for bad_url in (
            "file:///etc/passwd",
            "ftp://example.com/file",
            "http://127.0.0.1:8080/admin",
            "http://[::1]/",
            "http://169.254.169.254/latest/meta-data/",
            "https://user:pass@example.com/",
        ):
            with self.assertRaises(ValueError, msg=f"Should reject {bad_url}"):
                cowboy.validate_public_http_url(bad_url)

        fake_priv = [(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("10.0.0.5", 80))]
        with mock.patch("cowboy.socket.getaddrinfo", return_value=fake_priv):
            with self.assertRaises(ValueError):
                cowboy.validate_public_http_url("http://internal-rebind.example/test")
            req = cowboy.urllib.request.Request("https://example.com/start")
            with self.assertRaises(ValueError):
                cowboy.SafeRedirectHandler().redirect_request(
                    req, None, 302, "Found", {}, "http://internal-rebind.example/meta"
                )

    @unittest.skipUnless(_BASH_BIN is not None, "Bash executable required")
    def test_bash_installer_flags_copy_preservation_and_msys_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            fake_home = tmp_path / "home"
            fake_xdg = tmp_path / "xdg"
            fake_home.mkdir()
            fake_xdg.mkdir()
            env = dict(os.environ)
            env["HOME"] = _to_bash_path(fake_home)
            env["XDG_CONFIG_HOME"] = _to_bash_path(fake_xdg)
            script_posix = _to_bash_path(REPO_ROOT / "scripts" / "install.sh")

            def run_sh(*flags: str) -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    [_BASH_BIN, script_posix, *flags],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    env=env,
                )

            # 1) Copy mode with --no-commands keeps commands/workflows clean; default installs them
            agy_wf = fake_home / ".gemini" / "config" / "workflows"
            oc_cmds = fake_xdg / "opencode" / "commands"
            agy_wf.mkdir(parents=True, exist_ok=True)
            oc_cmds.mkdir(parents=True, exist_ok=True)
            (agy_wf / "existing-wf.md").write_text("# Keep\n", encoding="utf-8")
            (oc_cmds / "existing-oc.md").write_text("# Keep\n", encoding="utf-8")

            res_no_cmd = run_sh("--copy", "--opencode", "--no-commands")
            self.assertEqual(res_no_cmd.returncode, 0, msg=res_no_cmd.stdout + res_no_cmd.stderr)
            self.assertFalse((oc_cmds / "cowboy.md").exists())

            for flag in ("--antigravity", "--opencode", "--claude"):
                res = run_sh("--copy", flag)
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)

            # 2) Copy preservation of learned.json, user-profile.local.json, and nested user-templates + default slash adapters
            agy_skill = fake_home / ".gemini" / "config" / "skills" / "prompt-cowboy"
            loc_prof = agy_skill / "memory" / "user-profile.local.json"
            loc_prof.write_text('{"bash_local": true}\n', encoding="utf-8")
            nested_tpl = agy_skill / "library" / "user-templates" / "deep" / "sub.md"
            nested_tpl.parent.mkdir(parents=True, exist_ok=True)
            nested_tpl.write_text("# Bash Sub Template\n", encoding="utf-8")

            res_re = run_sh("--copy", "--all")
            self.assertEqual(res_re.returncode, 0, msg=res_re.stdout + res_re.stderr)
            self.assertTrue(loc_prof.is_file())
            self.assertTrue(nested_tpl.is_file())
            self.assertTrue((agy_wf / "cowboy.md").is_file())
            self.assertTrue((agy_wf / "cowboy-save.md").is_file())
            self.assertTrue((oc_cmds / "cowboy.md").is_file())
            self.assertTrue((fake_home / ".claude" / "commands" / "cowboy-save.md").is_file())

            # 3) Uninstall removes ONLY cowboy wrappers (keeps existing siblings) + empty-target uninstall returns 0
            res_un = run_sh("--uninstall", "--all")
            self.assertEqual(res_un.returncode, 0, msg=res_un.stdout + res_un.stderr)
            self.assertFalse((agy_wf / "cowboy.md").exists())
            self.assertFalse((oc_cmds / "cowboy.md").exists())
            self.assertTrue((agy_wf / "existing-wf.md").is_file())
            self.assertTrue((oc_cmds / "existing-oc.md").is_file())
            res_empty = run_sh("--uninstall", "--all")
            self.assertEqual(res_empty.returncode, 0, msg=res_empty.stdout + res_empty.stderr)

            # 4) Link behavior: block silent copy on MSYS/Windows; succeed + preserve/warn on real POSIX
            if os.name == "nt":
                res_msys = run_sh("--link")
                self.assertNotEqual(res_msys.returncode, 0)
                self.assertIn("install.ps1", res_msys.stderr)
            else:
                res_link = run_sh("--all")
                self.assertEqual(res_link.returncode, 0, msg=res_link.stdout + res_link.stderr)
                self.assertTrue((agy_skill / "memory").is_symlink())
                self.assertTrue((agy_wf / "cowboy.md").is_file())
                self.assertEqual(run_sh("--uninstall", "--all").returncode, 0)


if __name__ == "__main__":
    unittest.main()
