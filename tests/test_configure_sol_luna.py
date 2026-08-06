import subprocess
import sys
import tempfile
from pathlib import Path
import shutil
import tomllib
import unittest


REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = (
    REPO_ROOT
    / "plugins"
    / "sol-luna-orchestrator"
    / "skills"
    / "sol-luna-orchestrator"
)
SCRIPT = SKILL_ROOT / "scripts" / "configure_sol_luna.py"


class ConfigureSolLunaTests(unittest.TestCase):
    def run_script(self, codex_home: Path, *arguments: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--codex-home",
                str(codex_home),
                *arguments,
            ],
            check=False,
            capture_output=True,
            text=True,
        )

    def test_fresh_install_and_check(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            codex_home = Path(temporary) / ".codex"
            install = self.run_script(codex_home)
            self.assertEqual(install.returncode, 0, install.stdout + install.stderr)

            config = tomllib.loads(
                (codex_home / "config.toml").read_text(encoding="utf-8")
            )
            self.assertEqual(config["model"], "gpt-5.6-sol")
            self.assertEqual(config["model_reasoning_effort"], "max")
            self.assertTrue(config["features"]["default_mode_request_user_input"])
            self.assertTrue(config["agents"]["enabled"])
            self.assertEqual(
                config["agents"]["default_subagent_model"], "gpt-5.6-luna"
            )
            self.assertEqual(
                config["agents"]["default_subagent_reasoning_effort"], "max"
            )

            agent = tomllib.loads(
                (codex_home / "agents" / "luna-worker.toml").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(agent["name"], "luna_worker")
            self.assertEqual(agent["model"], "gpt-5.6-luna")
            self.assertEqual(agent["model_reasoning_effort"], "max")

            check = self.run_script(codex_home, "--check")
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_preserves_unrelated_values_and_creates_backups(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            codex_home = Path(temporary) / ".codex"
            agents = codex_home / "agents"
            agents.mkdir(parents=True)
            config_path = codex_home / "config.toml"
            agent_path = agents / "luna-worker.toml"
            config_path.write_text(
                'model = "old-root"  # keep this comment\n'
                'custom_value = 42\n'
                "\n"
                "[features]\n"
                "unrelated_feature = true\n"
                "\n"
                "[other]\n"
                'label = "preserve-me"\n',
                encoding="utf-8",
            )
            agent_path.write_text('name = "old_worker"\n', encoding="utf-8")

            install = self.run_script(codex_home)
            self.assertEqual(install.returncode, 0, install.stdout + install.stderr)

            rendered = config_path.read_text(encoding="utf-8")
            config = tomllib.loads(rendered)
            self.assertEqual(config["custom_value"], 42)
            self.assertTrue(config["features"]["unrelated_feature"])
            self.assertEqual(config["other"]["label"], "preserve-me")
            self.assertIn("# keep this comment", rendered)
            self.assertEqual(
                len(list(codex_home.glob("config.toml.backup-*"))), 1
            )
            self.assertEqual(
                len(list(agents.glob("luna-worker.toml.backup-*"))), 1
            )

    def test_second_run_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            codex_home = Path(temporary) / ".codex"
            first = self.run_script(codex_home)
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            second = self.run_script(codex_home)
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertIn("[UNCHANGED]", second.stdout)
            self.assertFalse(list(codex_home.glob("*.backup-*")))
            self.assertFalse(list((codex_home / "agents").glob("*.backup-*")))

    def test_dry_run_does_not_write(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            codex_home = Path(temporary) / ".codex"
            preview = self.run_script(codex_home, "--dry-run")
            self.assertEqual(preview.returncode, 0, preview.stdout + preview.stderr)
            self.assertIn("gpt-5.6-sol", preview.stdout)
            self.assertFalse(codex_home.exists())

    def test_preserves_existing_lf_line_endings(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            codex_home = Path(temporary) / ".codex"
            codex_home.mkdir()
            config_path = codex_home / "config.toml"
            original = (
                'model = "gpt-5.6-sol"\n'
                'model_reasoning_effort = "max"\n'
                "\n"
                "[features]\n"
                "default_mode_request_user_input = true\n"
                "\n"
                "[agents]\n"
                "enabled = true\n"
                'default_subagent_model = "gpt-5.6-luna"\n'
                'default_subagent_reasoning_effort = "max"\n'
            ).encode("utf-8")
            config_path.write_bytes(original)

            install = self.run_script(codex_home)
            self.assertEqual(install.returncode, 0, install.stdout + install.stderr)
            self.assertEqual(config_path.read_bytes(), original)

    def test_reuses_existing_luna_worker_filename(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            codex_home = Path(temporary) / ".codex"
            first = self.run_script(codex_home)
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            canonical = codex_home / "agents" / "luna-worker.toml"
            alternate = codex_home / "agents" / "luna_worker.toml"
            canonical.replace(alternate)

            second = self.run_script(codex_home)
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertTrue(alternate.is_file())
            self.assertFalse(canonical.exists())

    def test_duplicate_luna_worker_roles_fail_safely(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            codex_home = Path(temporary) / ".codex"
            first = self.run_script(codex_home)
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            canonical = codex_home / "agents" / "luna-worker.toml"
            duplicate = codex_home / "agents" / "luna_worker.toml"
            shutil.copy2(canonical, duplicate)

            check = self.run_script(codex_home, "--check")
            self.assertEqual(check.returncode, 1)
            self.assertIn("Duplicate luna_worker", check.stdout)

    def test_invalid_toml_is_not_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            codex_home = Path(temporary) / ".codex"
            codex_home.mkdir()
            config_path = codex_home / "config.toml"
            original = "[features\ninvalid = true\n"
            config_path.write_text(original, encoding="utf-8")

            install = self.run_script(codex_home)
            self.assertEqual(install.returncode, 2)
            self.assertEqual(config_path.read_text(encoding="utf-8"), original)
            self.assertFalse(list(codex_home.glob("config.toml.backup-*")))


if __name__ == "__main__":
    unittest.main()
