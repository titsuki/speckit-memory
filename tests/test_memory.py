import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from speckit_memory import core
from speckit_memory.cli import main
from speckit_memory.privacy import Privacy


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.write("src/app.py", "def greet(name):\n    return 'Hello ' + name\n")

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def plugin(self, pid="stride", target="threat-modeling-stride.md", base=None, **extra):
        base = base or f".specify/extensions/{pid}"
        self.write(f"{base}/instructions.md", "Describe trust boundaries using evidence IDs.")
        entry = {"target": target, "instructions": "instructions.md", **extra}
        return self.write(f"{base}/memory-plugin.json", json.dumps({"schema_version": "1.0", "id": pid, "documents": [entry]}))

    def prepared(self):
        run = core.prepare(self.root)
        context = json.loads((self.root / run["context"]).read_text())
        for doc in context["documents"]:
            evidence = doc["evidence"][0] if doc["evidence"] else "E99999"
            self.write(f'{run["drafts"]}/{doc["target"]}', f'# {doc["target"]}\n\nObserved greeting behavior ({evidence}).\n')
        return run, context

    def test_code_only_commit_and_idempotency(self):
        run, ctx = self.prepared()
        self.assertFalse((self.root / "specs").exists())
        self.assertEqual({d["target"] for d in ctx["documents"]}, {"spec.md", "plan.md"})
        self.assertEqual(core.commit(self.root, run["run"], check=True)["valid"], True)
        self.assertFalse((self.root / core.MEMORY).exists())
        self.assertEqual(len(core.commit(self.root, run["run"])["written"]), 2)
        self.assertFalse((self.root / run["context"]).exists())
        run, _ = self.prepared()
        self.assertEqual(core.commit(self.root, run["run"])["written"], [])

    def test_git_ignores_and_runtime_files_do_not_invalidate_run(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.write(".gitignore", "ignored.py\n")
        self.write("ignored.py", "this must not become evidence")
        run, ctx = self.prepared()
        self.assertNotIn("ignored.py", [s["path"] for s in ctx["sources"]])
        core.commit(self.root, run["run"])

    def test_specs_are_supplementary_and_optional(self):
        self.write("specs/001-feature/spec.md", "The greeting shall be localized.")
        _, ctx = self.prepared()
        kinds = {s["path"]: s["kind"] for s in ctx["sources"]}
        self.assertEqual(kinds["src/app.py"], "code")
        self.assertEqual(kinds["specs/001-feature/spec.md"], "spec")

    def test_long_spec_paths_reach_plugins_without_exposing_paths_in_memory(self):
        paths = ["specs/003-current-implementation/design-review.en.md",
                 "specs/042-inventory-search/contracts/order-status.md"]
        for path in paths:
            self.write(path, "Review " + "a1" * 20)
        self.plugin(sources=["specs/**/*.md"])
        run, ctx = self.prepared()
        plugin = next(doc for doc in ctx["documents"] if doc["plugin"] == "stride")
        specs = [s for s in ctx["sources"] if s["id"] in plugin["evidence"]]
        self.assertEqual([s["path"] for s in specs], paths)
        for source in specs:
            self.assertEqual(source["kind"], "spec")
            self.assertEqual(source["content"], "Review [REDACTED]")
        core.commit(self.root, run["run"])
        saved = (self.root / core.MEMORY / plugin["target"]).read_text()
        self.assertIn(specs[0]["id"], saved)
        self.assertNotIn("specs/", saved)

    def test_long_spec_paths_still_respect_sensitive_names_and_exclusions(self):
        base = "specs/042-inventory-search/"
        self.write(".specify/memory-sync.toml", 'exclude = ["specs/*/excluded.md"]')
        self.write(f"{core.STATE}/local.toml", 'redact_literals = ["search/private"]')
        for name in ("excluded.md", "private.md", "sk-" + "x" * 18 + ".md",
                     "a1" * 20 + ".md", "home/person/notes.md"):
            self.write(base + name, "DO_NOT_COLLECT")
        self.write("misc/042-inventory-search/contracts/order-status.md", "DO_NOT_COLLECT")
        _, ctx = self.prepared()
        self.assertEqual([s["path"] for s in ctx["sources"]], ["src/app.py"])

    def test_spec_intent_is_saved_without_source_paths(self):
        self.write("specs/001-feature/spec.md", "The greeting shall be localized.")
        run, ctx = self.prepared()
        spec_id = next(s["id"] for s in ctx["sources"] if s["kind"] == "spec")
        code_id = next(s["id"] for s in ctx["sources"] if s["path"] == "src/app.py")
        self.write(f'{run["drafts"]}/spec.md',
                   f"Greeting exists ({code_id}). Localization is intended but not implemented ({spec_id}).")
        core.commit(self.root, run["run"])
        text = (self.root / core.MEMORY / "spec.md").read_text()
        self.assertIn("Localization is intended but not implemented", text)
        self.assertIn(f"{spec_id}: Supplementary intent", text)
        self.assertIn(f"{code_id}: `src/app.py`", text)
        self.assertNotIn("specs/", text)

    def test_spec_paths_rejected_even_without_collected_specs(self):
        run, _ = self.prepared()
        for reference in ("specs/001-feature/spec.md", "[requirements](../specs/old/spec.md)",
                          r"specs\old\spec.md"):
            with self.subTest(reference=reference):
                self.write(f'{run["drafts"]}/spec.md', f"See {reference} (E00001)")
                with self.assertRaisesRegex(core.MemoryError, "must not reference specs"):
                    core.commit(self.root, run["run"], check=True)
                self.assertFalse((self.root / core.MEMORY).exists())

    def test_manual_spec_reference_blocks_save_without_deleting_manual_text(self):
        manual = "Handwritten requirement: see specs/old/spec.md."
        path = self.write(f"{core.MEMORY}/spec.md", manual)
        run, _ = self.prepared()
        with self.assertRaisesRegex(core.MemoryError, "must not reference specs"):
            core.commit(self.root, run["run"])
        self.assertEqual(path.read_text(), manual)
        self.assertFalse((self.root / core.MEMORY / "plan.md").exists())

    def test_auto_discovery_and_generic_documents(self):
        self.plugin()
        self.write(".specify/memory/architecture/decisions.md", "# Decisions\nKeep this manual decision.")
        constitution = self.write(".specify/memory/constitution.md", "Immutable governance.")
        run, ctx = self.prepared()
        self.assertEqual(len(ctx["documents"]), 4)
        core.commit(self.root, run["run"])
        self.assertEqual(constitution.read_text(), "Immutable governance.")
        self.assertIn("Keep this manual decision.", (self.root / core.MEMORY / "architecture/decisions.md").read_text())

    def test_many_plugins_without_core_changes(self):
        for i in range(100):
            self.plugin(f"doc-{i}", f"custom/doc-{i}.md")
        run, ctx = self.prepared()
        self.assertEqual(len(ctx["documents"]), 102)
        self.assertEqual(len(core.commit(self.root, run["run"])["written"]), 102)

    def test_local_manifest_folder(self):
        self.write(".specify/memory-plugins/guide.md", "Document behavior.")
        self.write(".specify/memory-plugins/custom.json", json.dumps({"schema_version": "1.0", "id": "custom", "documents": [{"target": "custom.md", "instructions": "guide.md"}]}))
        _, ctx = self.prepared()
        self.assertIn("custom.md", [d["target"] for d in ctx["documents"]])

    def test_filters_and_local_redactions(self):
        self.write(".env", "DO_NOT_READ=private-value")
        self.write("secrets.json", '{"private": "DO_NOT_READ"}')
        self.write("deploy/runtime.py", "DO_NOT_READ")
        self.write(".specify/memory-sync.toml", 'exclude = ["deploy/**"]\n')
        self.write(".specify/memory-sync/local.toml", 'redact_literals = ["private-person", "private-machine"]\n')
        sensitive = "API_KEY=arbitrary-value\nuser@example.org\nhttps://prod.example.org/path\n192.168.1.2\n/home/private-person/work\nprivate-person private-machine\n"
        self.write("src/private.py", sensitive)
        run, ctx = self.prepared()
        serialized = (self.root / run["context"]).read_text()
        for value in ["DO_NOT_READ", "arbitrary-value", "user@example.org", "prod.example.org", "192.168.1.2", "private-person", "private-machine"]:
            self.assertNotIn(value, serialized)
        self.assertEqual(len(ctx["sources"]), 2)

    def test_entire_output_checked_before_any_write(self):
        old = self.write(".specify/memory/plan.md", "Manual design.")
        run, _ = self.prepared()
        self.write(f'{run["drafts"]}/spec.md', "# Bad\nContact person@example.org (E00001)")
        with self.assertRaises(core.MemoryError):
            core.commit(self.root, run["run"])
        self.assertEqual(old.read_text(), "Manual design.")
        self.assertFalse((self.root / core.MEMORY / "spec.md").exists())

    def test_old_manual_secrets_redacted_and_manual_text_preserved(self):
        self.write(".specify/memory/spec.md", "# Manual\nDecision: keep greetings.\nAPI_KEY=old-secret\n")
        run, _ = self.prepared()
        core.commit(self.root, run["run"])
        text = (self.root / core.MEMORY / "spec.md").read_text()
        self.assertIn("Decision: keep greetings.", text)
        self.assertNotIn("old-secret", text)
        self.assertIn("[REDACTED]", text)

    def test_stale_sources_memory_config_and_guidance_rejected(self):
        self.plugin()
        changes = [("src/app.py", "changed source"), (".specify/memory/spec.md", "manual edit"),
                   (".specify/memory-sync.toml", 'exclude = ["deploy/**"]'),
                   (".specify/extensions/stride/instructions.md", "Changed guidance")]
        for name, value in changes:
            with self.subTest(name=name):
                run, _ = self.prepared()
                self.write(name, value)
                with self.assertRaisesRegex(core.MemoryError, "changed"):
                    core.commit(self.root, run["run"])

    def test_extra_missing_and_fabricated_evidence_rejected(self):
        run, _ = self.prepared()
        extra = self.write(f'{run["drafts"]}/unexpected.md', "E00001")
        with self.assertRaises(core.MemoryError):
            core.commit(self.root, run["run"])
        extra.unlink()
        (self.root / run["drafts"] / "spec.md").unlink()
        with self.assertRaises(core.MemoryError):
            core.commit(self.root, run["run"])
        self.write(f'{run["drafts"]}/spec.md', "Unfounded claim E99999")
        with self.assertRaises(core.MemoryError):
            core.commit(self.root, run["run"])

    def test_plugin_evidence_restricted(self):
        self.plugin(sources=["specs/**/*.md"])
        run, ctx = self.prepared()
        custom = next(d for d in ctx["documents"] if d["plugin"] == "stride")
        self.assertEqual(custom["evidence"], [])
        with self.assertRaisesRegex(core.MemoryError, "evidence"):
            core.commit(self.root, run["run"])

    def test_duplicate_reserved_and_invalid_plugins_fail(self):
        path = self.plugin()
        original = json.loads(path.read_text())
        for target in ("spec.md", "plan.md", "../outside.md", "constitution.md", "nested/constitution.md", "/absolute.md", "../x.md", "hidden/.x.md"):
            with self.subTest(target=target):
                doc = json.loads(json.dumps(original))
                doc["documents"][0]["target"] = target
                path.write_text(json.dumps(doc))
                with self.assertRaises(core.MemoryError):
                    core.prepare(self.root)
        path.write_text(json.dumps(original))
        self.plugin("other")
        with self.assertRaisesRegex(core.MemoryError, "same memory"):
            core.prepare(self.root)

    def test_no_symlink_reads_or_writes(self):
        outside = self.root / "outside.py"
        outside.write_text("external evidence")
        link = self.root / "src/link.py"
        link.symlink_to(outside)
        run, ctx = self.prepared()
        self.assertNotIn("src/link.py", [s["path"] for s in ctx["sources"]])
        (self.root / core.MEMORY).mkdir(parents=True)
        (self.root / core.MEMORY / "spec.md").symlink_to(outside)
        with self.assertRaises(core.MemoryError):
            core.commit(self.root, run["run"])
        self.assertEqual(outside.read_text(), "external evidence")

    def test_symlinked_drafts_and_plugin_instructions_rejected(self):
        run, _ = self.prepared()
        draft = self.root / run["drafts"] / "spec.md"
        draft.unlink()
        draft.symlink_to(self.root / "src/app.py")
        with self.assertRaises(core.MemoryError):
            core.commit(self.root, run["run"])
        self.plugin()
        instruction = self.root / ".specify/extensions/stride/instructions.md"
        instruction.unlink()
        instruction.symlink_to(self.root / "src/app.py")
        with self.assertRaises(core.MemoryError):
            core.prepare(self.root)

    def test_malformed_markers_rejected(self):
        self.write(".specify/memory/spec.md", core.START + "broken")
        with self.assertRaises(core.MemoryError):
            core.prepare(self.root)

    def test_case_collisions_and_overlapping_target_paths_rejected(self):
        manifest = self.plugin(target="Spec.md")
        with self.assertRaisesRegex(core.MemoryError, "collide"):
            core.prepare(self.root)
        manifest.unlink()
        self.plugin("one", "custom.md")
        self.plugin("between", "custom.md-other.md")
        self.plugin("two", "custom.md/nested.md")
        with self.assertRaisesRegex(core.MemoryError, "collide"):
            core.prepare(self.root)

    def test_rollback_on_write_failure(self):
        original = self.write(".specify/memory/plan.md", "Manual original")
        run, _ = self.prepared()
        real = core.atomic
        calls = []

        def fail_second(path, data):
            calls.append(path)
            if len(calls) == 2:
                raise OSError("private OS failure")
            return real(path, data)

        with patch.object(core, "atomic", side_effect=fail_second):
            with self.assertRaisesRegex(core.MemoryError, "rolled back"):
                core.commit(self.root, run["run"])
        self.assertEqual(original.read_text(), "Manual original")
        self.assertFalse((self.root / core.MEMORY / "spec.md").exists())

    def test_lock_and_clean_errors(self):
        self.write(f"{core.STATE}/lock", "")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["--root", str(self.root), "prepare"])
        self.assertEqual(code, 1)
        self.assertIn("lock", err.getvalue())
        self.assertNotIn(str(self.root), err.getvalue())

    def test_empty_or_large_corpus_handling(self):
        (self.root / "src/app.py").unlink()
        with self.assertRaisesRegex(core.MemoryError, "No eligible"):
            core.prepare(self.root)
        self.write("large.py", "x" * (core.LIMIT + 1))
        self.write("ok.py", "print('ok')")
        run, ctx = self.prepared()
        self.assertEqual(ctx["skipped"]["oversize"], 1)
        core.commit(self.root, run["run"])

    def test_context_larger_than_single_file_limit(self):
        for i in range(3):
            self.write(f"src/large{i}.py", "# plain evidence\n" * 6000)
        run, _ = self.prepared()
        self.assertGreater((self.root / run["context"]).stat().st_size, core.LIMIT)
        core.commit(self.root, run["run"])


class ReadTests(unittest.TestCase):
    setUp = MemoryTests.setUp
    write = MemoryTests.write
    plugin = MemoryTests.plugin

    def tree(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() if p.is_file() else None
                for p in self.root.rglob("*")}

    def test_empty_bank_reports_missing_without_creating_files(self):
        before = self.tree()
        result = core.read_memory(self.root)
        self.assertEqual(result["documents"], [])
        self.assertEqual(result["missing"], [{"target": "spec.md", "required": True}, {"target": "plan.md", "required": True}])
        self.assertEqual(before, self.tree())

    def test_memory_only_reads_required_optional_and_plugin_targets(self):
        (self.root / "src/app.py").unlink()
        self.plugin()
        self.write(".specify/memory/spec.md", "# Requirements\nA greeting is supported.")
        self.write(".specify/memory/plan.md", "# Design\nA single greeting function.")
        self.write(".specify/memory/custom.md", "# Decisions\nKeep a small interface.")
        self.write(".specify/memory/constitution.md", "Do not load governance as memory.")
        before = self.tree()
        with patch.object(core, "collect", side_effect=AssertionError("must not collect code")):
            result = core.read_memory(self.root)
        self.assertEqual([d["target"] for d in result["documents"]], ["spec.md", "plan.md", "custom.md"])
        self.assertEqual(result["missing"], [{"target": "threat-modeling-stride.md", "required": False}])
        self.assertEqual(before, self.tree())

    def test_reader_masks_existing_manual_values_without_changing_files(self):
        self.write(".specify/memory-sync/local.toml", 'redact_literals = ["PrivatePerson"]')
        path = self.write(".specify/memory/spec.md", "# Manual\nPrivatePerson\nAPI_KEY=private-value\nreader@example.org\n")
        raw = path.read_bytes()
        result = core.read_memory(self.root)
        serialized = json.dumps(result)
        for value in ("PrivatePerson", "private-value", "reader@example.org"):
            self.assertNotIn(value, serialized)
        self.assertTrue(result["documents"][0]["redacted"])
        self.assertEqual(path.read_bytes(), raw)

    def test_selection_always_includes_required_documents(self):
        for name in ("spec.md", "plan.md", "selected.md", "omitted.md"):
            self.write(f".specify/memory/{name}", "# Knowledge\nPublic design decision.")
        result = core.read_memory(self.root, ["selected.md"])
        self.assertEqual([d["target"] for d in result["documents"]], ["spec.md", "plan.md", "selected.md"])
        for name in ("unknown.md", "../outside.md", "constitution.md"):
            with self.subTest(name=name), self.assertRaises(core.MemoryError):
                core.read_memory(self.root, [name])

    def test_active_sync_and_symlinked_memory_rejected(self):
        lock = self.write(f"{core.STATE}/lock", "")
        with self.assertRaisesRegex(core.MemoryError, "progress"):
            core.read_memory(self.root)
        lock.unlink()
        bank = self.root / core.MEMORY
        bank.mkdir(parents=True)
        (bank / "spec.md").symlink_to(self.root / "src/app.py")
        with self.assertRaisesRegex(core.MemoryError, "Symlinks"):
            core.read_memory(self.root)

    def test_memory_changing_during_read_is_rejected(self):
        path = self.write(".specify/memory/spec.md", "Original knowledge.")
        original = core.discover
        calls = []

        def change_on_recheck(*args):
            calls.append(True)
            if len(calls) == 2:
                path.write_text("Changed knowledge.")
            return original(*args)

        with patch.object(core, "discover", side_effect=change_on_recheck):
            with self.assertRaisesRegex(core.MemoryError, "changed"):
                core.read_memory(self.root)

    def test_reader_limits_and_non_text_fail_without_partial_output(self):
        self.write(".specify/memory/spec.md", "a" * 80)
        self.write(".specify/memory/plan.md", "b" * 80)
        with patch.object(core, "TOTAL_LIMIT", 100):
            with self.assertRaisesRegex(core.MemoryError, "8 MB"):
                core.read_memory(self.root)
        self.write(".specify/memory/plan.md", "\x00binary")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = main(["--root", str(self.root), "read"])
        self.assertEqual(status, 1)
        self.assertEqual(out.getvalue(), "")
        self.assertNotIn(str(self.root), err.getvalue())

    def test_cli_read_document_option(self):
        self.write(".specify/memory/custom.md", "# Optional knowledge")
        out = io.StringIO()
        with redirect_stdout(out):
            status = main(["--root", str(self.root), "read", "--document", "custom.md"])
        self.assertEqual(status, 0)
        result = json.loads(out.getvalue())
        self.assertEqual(result["documents"][0]["target"], "custom.md")


class PrivacyTests(unittest.TestCase):
    def test_credentials_identities_and_environment_patterns(self):
        privacy = Privacy(["ExactPrivateName"])
        values = ["ghp_" + "A" * 30, "sk-" + "Z" * 30, "AKIA" + "A" * 16,
                  "eyJabc.defgh.ijklmn", "Bearer abcde", "username: personal-name",
                  '"api_key": "anything-secret"', "person@example.org", "https://host.example.org",
                  "10.20.30.40", "2001:db8::1", "/Users/person/code", "C:\\Users\\person\\code",
                  "prod-db.internal", "123456789012", "ExactPrivateName",
                  "prod.example.com", "090-1234-5678", "+81 90 1234 5678", "user_id: person-42", "region=ap-northeast-1",
                  "-----BEGIN PRIVATE KEY-----\nPRIVATE\n-----END PRIVATE KEY-----"]
        for value in values:
            with self.subTest(value=value):
                self.assertFalse(privacy.safe(value))
                self.assertTrue(privacy.safe(privacy.clean(value)))


if __name__ == "__main__":
    unittest.main()
