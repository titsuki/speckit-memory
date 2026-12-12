import io
import json
import os
import shutil
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from speckit_memory import core, generators
from speckit_memory.cli import main
import test_memory


class GeneratorTests(unittest.TestCase):
    setUp = test_memory.MemoryTests.setUp
    write = test_memory.MemoryTests.write
    plugin = test_memory.MemoryTests.plugin

    def executable(self, pid="custom", target="custom/report.md", body=None, sources=None, dependencies=None):
        base = f".specify/extensions/{pid}"
        if body is None:
            body = 'reply["content"] = "# Owned by plugin\\n" + request["sources"][0]["id"]'
        script = 'import json, sys\nrequest = json.load(sys.stdin)\nreply = {"schema_version": "2.0", "target": request["document"]["target"], "content": ""}\n'
        script += body + '\njson.dump(reply, sys.stdout)\n'
        self.write(f"{base}/generate.py", script)
        generator = {"path": "generate.py"}
        if dependencies is not None:
            generator["dependencies"] = dependencies
        entry = {"target": target, "generator": generator}
        if sources is not None:
            entry["sources"] = sources
        return self.write(f"{base}/memory-plugin.json", json.dumps({"schema_version": "2.0", "id": pid, "documents": [entry]}))

    def agent_drafts(self, run):
        ctx = json.loads((self.root / run["context"]).read_text())
        for doc in ctx["documents"]:
            if doc["target"] in run["agent_documents"]:
                self.write(f'{run["drafts"]}/{doc["target"]}', "# Agent draft\n" + doc["evidence"][0])

    def test_core_invokes_owners_and_commits_mixed_providers(self):
        self.executable()
        self.executable("second", "other.md")
        self.plugin("legacy", "legacy.md")
        self.write(f"{core.MEMORY}/existing.md", "Manual notes.")
        run = core.prepare(self.root)
        self.assertEqual(run["plugin_documents"], ["custom/report.md", "other.md"])
        self.agent_drafts(run)
        agent_path = self.root / run["drafts"] / "spec.md"
        before = agent_path.read_bytes()
        generated = core.generate(self.root, run["run"])
        self.assertEqual(generated["generated"], run["plugin_documents"])
        self.assertEqual(generated["agent_documents"], run["agent_documents"])
        self.assertEqual(agent_path.read_bytes(), before)
        self.assertTrue(core.commit(self.root, run["run"], check=True)["valid"])
        self.assertEqual(len(core.commit(self.root, run["run"])["written"]), 6)
        self.assertIn("Owned by plugin", (self.root / core.MEMORY / "custom/report.md").read_text())
        self.assertFalse((self.root / run["context"]).exists())

    def test_request_contains_only_sanitized_eligible_evidence(self):
        self.write("specs/request.md", "Contact someone@example.org. SecretPerson")
        self.write("deploy/private.py", "EXCLUDED_VALUE")
        self.write(".env", "RAW_SECRET_VALUE")
        self.write(".specify/memory-sync.toml", 'exclude = ["deploy/**"]')
        self.write(f"{core.STATE}/local.toml", 'redact_literals = ["SecretPerson"]')
        self.write(f"{core.MEMORY}/custom/report.md", "Old someone@example.org SecretPerson")
        self.executable(sources=["specs/**"], body='''import os
assert "DO_NOT_FORWARD_CREDENTIAL" not in os.environ
assert set(request) == {"schema_version", "plugin", "policy", "document", "sources"}
assert request["schema_version"] == "2.0" and request["plugin"] == "custom"
assert set(request["document"]) == {"target", "guidance", "existing", "evidence"}
assert [source["path"] for source in request["sources"]] == ["specs/request.md"]
assert request["document"]["evidence"] == [request["sources"][0]["id"]]
for forbidden in ("someone@example.org", "SecretPerson", "EXCLUDED_VALUE", "RAW_SECRET_VALUE", "src/app.py"):
    assert forbidden not in json.dumps(request)
reply["content"] = "# Filtered\\n" + request["sources"][0]["id"]''')
        run = core.prepare(self.root)
        with patch.dict(os.environ, {"DO_NOT_FORWARD_CREDENTIAL": "credential"}):
            core.generate(self.root, run["run"])

    def test_discovery_prepare_read_and_commit_do_not_execute_scripts(self):
        self.executable(body='raise RuntimeError("must not run")')
        with patch.object(generators, "invoke", side_effect=AssertionError("must not run")):
            run = core.prepare(self.root)
            core.read_memory(self.root)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--root", str(self.root), "plugins"]), 0)
            self.agent_drafts(run)
            self.write(f'{run["drafts"]}/custom/report.md', "Manual protocol client E00001")
            core.commit(self.root, run["run"])

    def test_legacy_only_generate_is_noop(self):
        self.plugin()
        run = core.prepare(self.root)
        with patch.object(generators, "invoke", side_effect=AssertionError("must not run")):
            result = core.generate(self.root, run["run"])
        self.assertEqual(result["generated"], [])
        self.assertEqual(result["agent_documents"], run["documents"])

    def test_no_evidence_stops_before_execution(self):
        self.executable(sources=["specs/**"])
        run = core.prepare(self.root)
        with patch.object(generators, "invoke", side_effect=AssertionError("must not run")):
            with self.assertRaisesRegex(core.MemoryError, "no eligible evidence"):
                core.generate(self.root, run["run"])

    def test_failure_does_not_save_partial_drafts_or_memory(self):
        self.executable("first", "first.md")
        self.executable("second", "second.md", body='raise RuntimeError("private-error@example.org")')
        self.write(f"{core.MEMORY}/spec.md", "Keep manual text")
        run = core.prepare(self.root)
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = main(["--root", str(self.root), "generate", "--run", run["run"]])
        self.assertEqual(status, 1)
        self.assertEqual(out.getvalue(), "")
        self.assertNotIn("private-error", err.getvalue())
        self.assertNotIn(str(self.root), err.getvalue())
        self.assertEqual(list((self.root / run["drafts"]).rglob("*")), [])
        self.assertEqual((self.root / core.MEMORY / "spec.md").read_text(), "Keep manual text")

    def test_invalid_responses_and_content_are_rejected(self):
        bodies = [
            'sys.stdout.write("not JSON"); sys.exit(0)',
            'sys.stdout.buffer.write(b"\\xff"); sys.exit(0)',
            'reply["schema_version"] = "1.0"',
            'reply["target"] = "spec.md"',
            'reply["extra"] = "unknown"',
            'reply["content"] = ["E00001"]',
            'reply["content"] = ""',
            'reply["content"] = "No references"',
            'reply["content"] = "E99999"',
            'reply["content"] = "E00001 person@example.org"',
            'reply["content"] = "E00001\\x00"',
            'reply["content"] = "E00001\\ud800"',
            'reply["content"] = "E00001 <!-- speckit-memory:start -->"',
            'reply["content"] = "E00001 (specs/old/spec.md)"',
            f'reply["content"] = "E00001 " + "a" * {core.LIMIT}',
        ]
        for body in bodies:
            with self.subTest(body=body):
                self.executable(body=body)
                run = core.prepare(self.root)
                with self.assertRaises(core.MemoryError):
                    core.generate(self.root, run["run"])
                self.assertFalse((self.root / run["drafts"] / "custom/report.md").exists())
                self.assertFalse((self.root / core.MEMORY).exists())

    def test_valid_but_ineligible_citation_rejected(self):
        self.write("specs/request.md", "Additional intent")
        self.executable(sources=["specs/**"], body='reply["content"] = "E00002"')
        run = core.prepare(self.root)
        context = json.loads((self.root / run["context"]).read_text())
        self.assertIn("E00002", [s["id"] for s in context["sources"]])
        self.assertNotIn("E00002", next(d for d in context["documents"] if d["plugin"] == "custom")["evidence"])
        with self.assertRaisesRegex(core.MemoryError, "evidence IDs"):
            core.generate(self.root, run["run"])

    def test_timeout_and_output_limit(self):
        self.executable(body="import time; time.sleep(5)")
        run = core.prepare(self.root)
        with patch.object(generators, "TIMEOUT", 0.05):
            with self.assertRaisesRegex(core.MemoryError, "timed out"):
                core.generate(self.root, run["run"])
        self.assertFalse((self.root / core.STATE / "lock").exists())
        self.executable()
        run = core.prepare(self.root)
        with patch.object(generators, "OUTPUT_LIMIT", 10):
            with self.assertRaisesRegex(core.MemoryError, "size limit"):
                core.generate(self.root, run["run"])

    def test_implementation_and_dependencies_invalidate_prepared_runs(self):
        self.executable(dependencies=["helpers.py"])
        self.write(".specify/extensions/custom/helpers.py", "INITIAL = 1")
        for file in ("generate.py", "helpers.py"):
            for stage in (core.generate, core.commit):
                with self.subTest(file=file, stage=stage.__name__):
                    run = core.prepare(self.root)
                    path = self.root / ".specify/extensions/custom" / file
                    path.write_text(path.read_text() + "\n# implementation changed\n")
                    with self.assertRaisesRegex(core.MemoryError, "changed"):
                        stage(self.root, run["run"])

    def test_dependencies_can_be_imported_from_plugin_directory(self):
        self.write(".specify/extensions/custom/helpers.py", 'HEADING = "# From helper\\n"')
        self.executable(dependencies=["helpers.py"], body='from helpers import HEADING\nreply["content"] = HEADING + request["sources"][0]["id"]')
        run = core.prepare(self.root)
        core.generate(self.root, run["run"])
        self.assertIn("From helper", (self.root / run["drafts"] / "custom/report.md").read_text())
        self.assertFalse((self.root / ".specify/extensions/custom/__pycache__").exists())

    def test_changes_during_generation_are_rejected(self):
        source = self.root / "src/app.py"
        self.executable(body=f'from pathlib import Path\nPath({str(source)!r}).write_text("changed")\nreply["content"] = "E00001"')
        run = core.prepare(self.root)
        with self.assertRaisesRegex(core.MemoryError, "changed"):
            core.generate(self.root, run["run"])
        self.assertFalse((self.root / run["drafts"] / "custom/report.md").exists())

    def test_invalid_generator_declarations_and_paths(self):
        manifest = self.executable()
        original = json.loads(manifest.read_text())
        for generator in ("generate.py", {}, {"path": "../outside.py"}, {"path": "/absolute.py"},
                          {"path": "missing.py"}, {"path": "generate.py", "command": "ignored"},
                          {"path": "generate.py", "dependencies": "helpers.py"},
                          {"path": "generate.py", "dependencies": ["../outside.py"]},
                          {"path": "generate.py", "dependencies": ["missing.py"]}):
            with self.subTest(generator=generator):
                doc = json.loads(json.dumps(original))
                doc["documents"][0]["generator"] = generator
                manifest.write_text(json.dumps(doc))
                with self.assertRaises(core.MemoryError):
                    core.prepare(self.root)
        manifest.write_text(json.dumps(original))
        script = self.root / ".specify/extensions/custom/generate.py"
        script.unlink()
        script.symlink_to(self.root / "src/app.py")
        with self.assertRaisesRegex(core.MemoryError, "Symlinks"):
            core.prepare(self.root)
        script.unlink()
        self.executable(dependencies=["helper.py"])
        (script.parent / "helper.py").symlink_to(self.root / "src/app.py")
        with self.assertRaisesRegex(core.MemoryError, "Symlinks"):
            core.prepare(self.root)

    def test_version_contract_and_required_generator(self):
        manifest = self.executable()
        original = json.loads(manifest.read_text())
        for version in ("1.0", "3.0", {}):
            doc = {**original, "schema_version": version}
            manifest.write_text(json.dumps(doc))
            with self.assertRaises(core.MemoryError):
                core.prepare(self.root)
        original["documents"][0].pop("generator")
        original["documents"][0]["instructions"] = "generate.py"
        manifest.write_text(json.dumps(original))
        with self.assertRaises(core.MemoryError):
            core.prepare(self.root)

    def test_example_generates_review_points_and_unknowns_from_code(self):
        example = Path(__file__).resolve().parents[1] / "examples/stride-extension"
        shutil.copytree(example, self.root / ".specify/extensions/stride")
        self.write("src/app.py", 'def greet():\n    print(input("Name?"))\n')
        self.write("specs/intent.md", "Greeting intent is supplementary.")
        run = core.prepare(self.root)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["--root", str(self.root), "generate", "--run", run["run"]]), 0)
        self.assertEqual(json.loads(out.getvalue())["generated"], ["threat-modeling-stride.md"])
        content = (self.root / run["drafts"] / "threat-modeling-stride.md").read_text()
        self.assertIn("外部入力の呼び出し", content)
        self.assertIn("出力の呼び出し", content)
        self.assertIn("未確認", content)
        context = json.loads((self.root / run["context"]).read_text())
        code_id = next(s["id"] for s in context["sources"] if s["path"] == "src/app.py")
        self.assertIn(f"{code_id} (src/app.py)", content)
        self.assertNotIn("specs/", content)
        self.agent_drafts(run)
        core.commit(self.root, run["run"])
        self.assertNotIn("specs/", (self.root / core.MEMORY / "threat-modeling-stride.md").read_text())


if __name__ == "__main__":
    unittest.main()
