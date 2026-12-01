import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import cowboy  # noqa: E402


def _make_dir_link(src: pathlib.Path, dst: pathlib.Path) -> None:
    """Create a Windows Directory Junction (no admin needed) or POSIX symlink."""
    if os.name == "nt":
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", f"New-Item -ItemType Junction -Path '{dst}' -Target '{src}' | Out-Null"],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"Failed creating Junction {dst} -> {src}: {proc.stderr}")
    else:
        os.symlink(src, dst)


def _unlink_dir_link(path: pathlib.Path) -> None:
    if os.name == "nt":
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", f"[System.IO.Directory]::Delete('{path}', $false)"],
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

            # 1) Direct token injection into memory/learned.json
            learned = skill_dst / "memory" / "learned.json"
            data = json.loads(learned.read_text(encoding="utf-8"))
            data["learned_axes"] = ["token=sk-test123456"]
            learned.write_text(json.dumps(data) + "\n", encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cowboy.cmd_verify(skill_dst, skill_dst)
            self.assertEqual(rc, 1)
            self.assertIn("Secret/token pattern found", buf.getvalue())

            # 2) Email injection via a linked/junctioned memory directory
            data["learned_axes"] = []
            learned.write_text(json.dumps(data) + "\n", encoding="utf-8")
            linked_mem = tmp_path / "external_memory"
            shutil.copytree(skill_dst / "memory", linked_mem)
            shutil.rmtree(skill_dst / "memory")
            _make_dir_link(linked_mem, skill_dst / "memory")
            try:
                ext_learned = linked_mem / "learned.json"
                ext_data = json.loads(ext_learned.read_text(encoding="utf-8"))
                ext_data["learned_axes"] = ["contact user@example.com"]
                ext_learned.write_text(json.dumps(ext_data) + "\n", encoding="utf-8")

                buf2 = io.StringIO()
                with redirect_stdout(buf2):
                    rc2 = cowboy.cmd_verify(skill_dst, skill_dst)
                self.assertEqual(rc2, 1)
                self.assertIn("Email PII found", buf2.getvalue())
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
                (linked_refs / "leak.md").write_text("Plan: " + "$" + "49/month", encoding="utf-8")
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = cowboy.cmd_verify(skill_dst, skill_dst)
                self.assertEqual(rc, 1)
                self.assertIn("Price pattern found", buf.getvalue())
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
        self.assertEqual(cowboy.normalize_query("المهارة الذكية"), "المهاره الذكيه")

        skill_dir = REPO_ROOT / "skills" / "prompt-cowboy"
        for q, expected_id in (("برومبت كاوبوي", "prompt-cowboy"), ("أوديو بن", "audiopen")):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cowboy.cmd_search(skill_dir, q, asks=None, oss=None, claude=None)
            self.assertEqual(rc, 0)
            self.assertIn(f"[{expected_id}]", buf.getvalue())

    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell"), "Windows PowerShell installer test")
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

            fake_agy_root = tmp_path / "fake_agy_skills"
            installer = fake_repo / "scripts" / "install.ps1"

            def run_ps(*extra_args: str) -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    [
                        "powershell",
                        "-NoProfile",
                        "-ExecutionPolicy",
                        "Bypass",
                        "-File",
                        str(installer),
                        "-AntigravityRoot",
                        str(fake_agy_root),
                        *extra_args,
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )

            # 1) Install with -Link (default)
            p1 = run_ps("-Link")
            self.assertEqual(p1.returncode, 0, msg=p1.stdout + p1.stderr)
            installed_dir = fake_agy_root / "prompt-cowboy"
            for sub in ("memory", "library", "references"):
                sub_path = installed_dir / sub
                self.assertTrue(sub_path.exists())
                # Verify it resolves to fake_repo, NOT standalone copy
                self.assertEqual(
                    sub_path.resolve(),
                    (fake_repo / "skills" / "prompt-cowboy" / sub).resolve(),
                )
            # data/ and scripts/ are copied, NOT linked to fake_repo/data
            self.assertNotEqual((installed_dir / "data").resolve(), (fake_repo / "data").resolve())

            # 2) Write sentinel through installed path and confirm repo sees it immediately
            repo_learned = fake_repo / "skills" / "prompt-cowboy" / "memory" / "learned.json"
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

            # 5) Uninstall must leave fake_repo learned.json and SKILL.md completely untouched
            pu = run_ps("-Uninstall")
            self.assertEqual(pu.returncode, 0, msg=pu.stdout + pu.stderr)
            self.assertFalse(installed_dir.exists())
            self.assertTrue((fake_repo / "skills" / "prompt-cowboy" / "SKILL.md").is_file())
            self.assertEqual(json.loads(repo_learned.read_text(encoding="utf-8"))["learned_axes"], ["SENTINEL_V11"])

            # 6) Install with -Copy, write COPY_SENTINEL + custom template, reinstall -Copy -> both survive
            pc1 = run_ps("-Copy")
            self.assertEqual(pc1.returncode, 0, msg=pc1.stdout + pc1.stderr)
            copy_learned = installed_dir / "memory" / "learned.json"
            cp_payload = json.loads(copy_learned.read_text(encoding="utf-8"))
            cp_payload["learned_axes"] = ["COPY_SENTINEL"]
            copy_learned.write_text(json.dumps(cp_payload) + "\n", encoding="utf-8")
            custom_tpl = installed_dir / "library" / "user-templates" / "my-note.md"
            custom_tpl.parent.mkdir(parents=True, exist_ok=True)
            custom_tpl.write_text("# My Saved Note\n", encoding="utf-8")

            pc2 = run_ps("-Copy")
            self.assertEqual(pc2.returncode, 0, msg=pc2.stdout + pc2.stderr)
            self.assertEqual(json.loads(copy_learned.read_text(encoding="utf-8"))["learned_axes"], ["COPY_SENTINEL"])
            self.assertTrue(custom_tpl.is_file())

    def test_v12_guards_schema_and_skill_invariants(self) -> None:
        skill_dir = REPO_ROOT / "skills" / "prompt-cowboy"
        settings = json.loads((skill_dir / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(settings.get("version"), "1.2.0")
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
        ):
            self.assertIn(token, skill_text)

        standalone_text = (REPO_ROOT / "prompts" / "STANDALONE-COWBOY-PROMPT.md").read_text(encoding="utf-8")
        self.assertIn("<regression_guards>", standalone_text)


if __name__ == "__main__":
    unittest.main()
