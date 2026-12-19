"""Exercise the maintainer skill in disposable local Git repositories."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / ".agents/skills/bump-version/scripts/release.py"


class ReleaseTests(unittest.TestCase):
    def test_repository_version(self):
        subprocess.run([sys.executable, HELPER, "check"], cwd=ROOT, capture_output=True, check=True)

    def project(self):
        self.repo = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.manifest = self.repo / "extension.yml"
        self.metadata = self.repo / "pyproject.toml"
        self.runtime = self.repo / "speckit_memory/__init__.py"
        self.runtime.parent.mkdir()
        self.changelog = self.repo / "CHANGELOG.md"
        self.manifest.write_text(
            'schema_version: "1.0"\nextension:\n  id: memory\n  version: "1.2.9"\n'
            'requires:\n  speckit_version: ">=1.0.4,<2.0.0"\n  tools:\n    - name: python3\n      version: ">=3.11"\n'
        )
        self.metadata.write_text(
            '[project]\nname = "speckit-memory"\nversion = "1.2.9"\nrequires-python = ">=3.11"\n'
            '\n[tool.example]\nversion = "1.2.9"\n'
        )
        self.runtime.write_text('__version__ = "1.2.9"\n')
        self.changelog.write_text(
            "# New in 1.2.9:\n\nInitial draft.\n\n"
            "https://github.com/titsuki/speckit-memory/tree/1.2.9\n"
        )
        self.git("init", "-q", "-b", "main")
        self.git("add", "extension.yml", "pyproject.toml", "speckit_memory/__init__.py", "CHANGELOG.md")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "Initial version")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True)

    def run_helper(self, *args, error=None):
        result = subprocess.run([sys.executable, HELPER, *args], cwd=self.repo, text=True, capture_output=True)
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def test_first_release_reuses_draft(self):
        self.project()
        self.git("switch", "-c", "bump-1.3.0")
        self.run_helper("prepare", "1.3.0")
        self.assertEqual(self.run_helper("check"), "1.3.0")
        self.assertEqual(self.run_helper("notes", "1.3.0"), "Initial draft.")
        self.assertNotIn("1.2.9", self.changelog.read_text())

    def test_bump_preserves_history_and_other_versions(self):
        self.project()
        old_entry = self.changelog.read_text()
        old_manifest = self.manifest.read_text()
        old_metadata = self.metadata.read_text()
        self.git("tag", "1.2.9")
        self.git("switch", "-c", "bump-1.2.10")
        self.run_helper("prepare", "1.2.10")
        self.assertEqual(self.manifest.read_text(), old_manifest.replace('"1.2.9"', '"1.2.10"'))
        self.assertEqual(self.metadata.read_text(), old_metadata.replace('"1.2.9"', '"1.2.10"', 1))
        self.assertEqual(self.runtime.read_text(), '__version__ = "1.2.10"\n')
        self.assertTrue(self.changelog.read_text().endswith(old_entry))
        self.run_helper("check", error="Write the release notes")
        self.changelog.write_text(self.changelog.read_text().replace("None.", "Improve reports. [abc1234]", 1))
        self.assertEqual(self.run_helper("check", "1.2.10"), "1.2.10")
        notes = self.run_helper("notes", "1.2.10")
        self.assertIn("Improve reports.", notes)
        self.assertNotIn("Initial draft.", notes)
        self.run_helper("check", "1.2.9", error="Expected 1.2.9")
        self.changelog.write_text(old_entry)
        self.run_helper("check", error="must start with")

    def test_reject_inconsistent_package_versions_before_writing(self):
        self.project()
        self.git("switch", "-c", "bump-1.3.0")
        for path in (self.metadata, self.runtime):
            with self.subTest(path=path):
                original = path.read_text()
                path.write_text(original.replace("1.2.9", "1.2.8", 1))
                self.run_helper("check", error=path.name)
                self.run_helper("prepare", "1.3.0", error=path.name)
                path.write_text(original)
                self.git("diff", "--exit-code")

    def test_reject_invalid_bumps_without_edits(self):
        self.project()
        self.run_helper("prepare", "1.3.0", error="Switch to bump-1.3.0")
        self.run_helper("prepare", "v1.3.0", error="Expected X.Y.Z")
        self.git("tag", "1.2.9")
        self.git("switch", "-c", "bump-1.2.9")
        self.run_helper("prepare", "1.2.9", error="already tagged")
        self.git("switch", "-c", "bump-1.2.8")
        self.run_helper("prepare", "1.2.8", error="older than")
        self.git("diff", "--exit-code")
        self.changelog.write_text(self.changelog.read_text().replace("tree/1.2.9", "tree/main"))
        self.run_helper("check", error="tree URL")
