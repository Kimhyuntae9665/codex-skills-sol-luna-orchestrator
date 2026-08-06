import json
from pathlib import Path
import re
import tomllib
import unittest


REPO_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ROOT = REPO_ROOT / "plugins" / "sol-luna-orchestrator"
SKILL_ROOT = PLUGIN_ROOT / "skills" / "sol-luna-orchestrator"


class RepositoryLayoutTests(unittest.TestCase):
    def test_plugin_manifest(self) -> None:
        manifest = json.loads(
            (PLUGIN_ROOT / ".codex-plugin" / "plugin.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(manifest["name"], "sol-luna-orchestrator")
        self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+$")
        self.assertEqual(manifest["skills"], "./skills/")
        self.assertTrue((PLUGIN_ROOT / manifest["skills"]).is_dir())

    def test_marketplace_entry_resolves(self) -> None:
        path = REPO_ROOT / ".agents" / "plugins" / "marketplace.json"
        marketplace = json.loads(path.read_text(encoding="utf-8"))
        entry = marketplace["plugins"][0]
        self.assertEqual(entry["name"], "sol-luna-orchestrator")
        relative = entry["source"]["path"].removeprefix("./")
        self.assertEqual((REPO_ROOT / relative).resolve(), PLUGIN_ROOT.resolve())

    def test_skill_has_complete_frontmatter(self) -> None:
        content = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("TODO", content)
        match = re.match(r"^---\n(.*?)\n---\n", content, re.DOTALL)
        self.assertIsNotNone(match)
        frontmatter = match.group(1)
        self.assertIn("name: sol-luna-orchestrator", frontmatter)
        self.assertIn("description:", frontmatter)

    def test_agent_asset_is_valid_toml(self) -> None:
        asset = tomllib.loads(
            (SKILL_ROOT / "assets" / "luna-worker.toml").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(asset["name"], "luna_worker")
        self.assertEqual(asset["model"], "gpt-5.6-luna")
        self.assertEqual(asset["model_reasoning_effort"], "max")


if __name__ == "__main__":
    unittest.main()
