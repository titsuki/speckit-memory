"""Optional real Spec Kit smoke tests. No coding agent or network is invoked."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which("specify"), "Spec Kit CLI is not installed")
class ExtensionIntegrationTests(unittest.TestCase):
    def assert_memory_hooks(self, root):
        hooks = (root / ".specify/extensions.yml").read_text()
        for event, command in (
            ("before_plan", "speckit.memory.read"),
            ("before_implement", "speckit.memory.read"),
            ("after_implement", "speckit.memory.sync"),
        ):
            with self.subTest(event=event):
                block = re.search(rf"(?ms)^  {event}:\n(.*?)(?=^  \w+:|^\S|\Z)", hooks)
                self.assertIsNotNone(block, hooks)
                entry = block.group(1)
                self.assertIn("extension: memory", entry)
                self.assertEqual(entry.count(f"command: {command}\n"), 1, entry)
                self.assertIn("enabled: true", entry)
                self.assertIn("optional: false", entry)

    def test_upgrade_removes_old_alias_and_registers_memory_hooks(self):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "project"
            root.mkdir()
            old = base / "old-extension"
            (old / "commands").mkdir(parents=True)
            (old / "commands/sync.md").write_text("---\ndescription: Previous sync command\n---\nOld command.")
            (old / "extension.yml").write_text('''schema_version: "1.0"
extension:
  id: memory
  name: Spec Kit Memory
  version: "0.1.0"
  description: Previous version
requires:
  speckit_version: ">=1.0.4,<2.0.0"
provides:
  commands:
    - name: speckit.memory.sync
      file: commands/sync.md
      aliases: [memory, speckit-memory]
''')

            def run(*command):
                result = subprocess.run(command, cwd=root, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return result.stdout

            run("specify", "init", "--here", "--non-interactive", "--integration", "codex", "--ignore-agent-tools")
            run("specify", "extension", "add", str(old), "--dev")
            self.assertTrue((root / ".agents/skills/speckit-memory/SKILL.md").is_file())
            run("specify", "extension", "add", str(repo), "--dev", "--force")
            self.assertFalse((root / ".agents/skills/speckit-memory/SKILL.md").exists())
            self.assertTrue((root / ".agents/skills/speckit-memory-sync/SKILL.md").is_file())
            self.assertTrue((root / ".agents/skills/speckit-memory-read/SKILL.md").is_file())

            self.assert_memory_hooks(root)

    def test_install_alias_hooks_plugin_and_code_only_commit(self):
        repo = Path(__file__).resolve().parents[1]
        for integration in ("codex", "claude", "gemini"):
            with self.subTest(integration=integration), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)

                def run(*command):
                    result = subprocess.run(command, cwd=root, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    return result.stdout

                run("specify", "init", "--here", "--non-interactive", "--integration", integration, "--ignore-agent-tools")
                constitution = root / ".specify/memory/constitution.md"
                previous = constitution.read_bytes()
                run("specify", "extension", "add", str(repo), "--dev")
                run("specify", "extension", "add", str(repo / "examples/stride-extension"), "--dev")
                skills = list(root.rglob("SKILL.md"))
                if integration == "gemini":
                    self.assertTrue((root / ".gemini/commands/speckit-memory-sync.toml").is_file())
                    self.assertTrue((root / ".gemini/commands/speckit-memory-read.toml").is_file())
                    self.assertFalse((root / ".gemini/commands/speckit-memory.toml").exists())
                else:
                    self.assertTrue(any(p.parent.name == "speckit-memory-sync" for p in skills))
                    self.assertTrue(any(p.parent.name == "speckit-memory-read" for p in skills))
                    self.assertFalse(any(p.parent.name == "speckit-memory" for p in skills))
                hooks = (root / ".specify/extensions.yml").read_text()
                self.assert_memory_hooks(root)
                self.assertIn("after_plan:", hooks)
                self.assertIn("command: speckit.stride.refresh", hooks)
                (root / "app.py").write_text('def greet():\n    return "Hello"\n')
                runtime = str(root / ".specify/extensions/memory/scripts/speckit_memory.py")
                missing = json.loads(run(sys.executable, runtime, "read"))
                self.assertEqual(missing["documents"], [])
                self.assertEqual(len(missing["missing"]), 3)
                prepared = json.loads(run(sys.executable, runtime, "prepare"))
                self.assertEqual(set(prepared["documents"]), {"spec.md", "plan.md", "threat-modeling-stride.md"})
                generated = json.loads(run(sys.executable, runtime, "generate", "--run", prepared["run"]))
                self.assertEqual(generated["generated"], ["threat-modeling-stride.md"])
                self.assertEqual(set(generated["agent_documents"]), {"spec.md", "plan.md"})
                plugin_draft = root / prepared["drafts"] / "threat-modeling-stride.md"
                self.assertIn("STRIDE threat model", plugin_draft.read_text())
                context = json.loads((root / prepared["context"]).read_text())
                for doc in context["documents"]:
                    if doc["target"] not in generated["agent_documents"]:
                        continue
                    path = root / prepared["drafts"] / doc["target"]
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("# Observed behavior\n\nGreeting " + doc["evidence"][0])
                json.loads(run(sys.executable, runtime, "commit", "--run", prepared["run"], "--check"))
                result = json.loads(run(sys.executable, runtime, "commit", "--run", prepared["run"]))
                self.assertEqual(len(result["written"]), 3)
                knowledge = json.loads(run(sys.executable, runtime, "read"))
                self.assertEqual({d["target"] for d in knowledge["documents"]}, set(prepared["documents"]))
                self.assertEqual(knowledge["missing"], [])
                self.assertEqual(constitution.read_bytes(), previous)
                self.assertFalse((root / "specs").exists())
