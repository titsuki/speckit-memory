# Spec Kit Memory

A Spec Kit extension that updates requirements, design, and optional documents in
`.specify/memory/`, using code as the primary source of evidence. The `specs/`
directory provides supporting material and is not required. The memory bank
serves as reference material for subsequent design and implementation work.

## Installation and usage

Requires Python 3.11 or later and Spec Kit 1.0.4 or later, below 2.0.
From the root of the project you want to synchronize, specify the local path to
this repository:

```bash
specify extension add /path/to/speckit-memory --dev
```

Run these commands in a coding agent with that project open:

```text
/speckit-memory-sync
/speckit-memory-read
```

| Command | Canonical name | Action |
| --- | --- | --- |
| `/speckit-memory-sync` | `speckit.memory.sync` | Update the memory bank from code and specs |
| `/speckit-memory-read` | `speckit.memory.read` | Load the memory bank into the current development session with sensitive information masked |

Depending on the agent's UI, use `$speckit-memory-sync` or `$speckit-memory-read`
instead. Skill registration for Codex and Claude, and command registration for
Gemini, have been tested.
To update an existing installation, use the same repository path:
`specify extension add /path/to/speckit-memory --dev --force`.

Reading hooks are registered for `before_plan` and `before_implement`, and a
synchronization hook is registered for `after_implement`. To disable automatic
execution of a hook, set its `enabled` field to `false` in the target project's
`.specify/extensions.yml`. Registration, reading, and synchronization do not
modify `constitution.md`.

## Reading knowledge during development

Memory is automatically loaded before Spec Kit planning and implementation
through the `before_plan` and `before_implement` hooks. You can also run
`/speckit-memory-read` at the start of a development session, during work outside
these hooks, or to reload updated memory.

```text
/speckit-memory-read
  → Discover required documents, plugin documents, and existing optional Markdown files
  → Mask sensitive information and load the content into the current agent's context
  → Identify relevant requirements, design decisions, and constraints
  → Use them in subsequent design and implementation, checking against the current code
```

Reading does not modify memory or code, collect code, or run synchronization.
It also works in projects that contain only memory documents. Missing documents
are reported as required or optional; missing knowledge is not invented. Run the
command again in a new session as needed. Reading alone does not guarantee that
the memory bank is up to date.

By default, all documents are read. To select specific optional documents, use a
command such as `/speckit-memory-read threat-modeling-stride.md`. `spec.md` and
`plan.md` are always included. The automatic hooks read all documents. Other
extensions can also call the canonical command `speckit.memory.read`; the core
already registers it for `before_plan` and `before_implement`.

## Documents updated

| Document | Behavior |
| --- | --- |
| `.specify/memory/spec.md` | Required. Distinguishes implemented behavior and requirements from intent found only in specs |
| `.specify/memory/plan.md` | Required. Describes the implemented architecture, interfaces, processing, and tests |
| `.specify/memory/**/*.md` | Updates existing optional documents according to their purpose and headings |
| Plugin `target` | Automatically added to the synchronization targets, even if the document does not exist yet |
| `constitution.md` | Excluded. Must never be modified at any directory level |

When code and specs conflict, the agent is instructed to prioritize code when
describing the current implementation and to distinguish unimplemented
requirements in specs as intent. The agent must verify supporting evidence to
ensure that the documents are semantically correct.

Memory must remain understandable without the specs directory, which may be
untracked. Useful intent is summarized in the document with its implementation
status. Specs are cited by evidence ID only: their file paths and links are
rejected, and the writer labels their evidence entries as supplementary intent
instead of appending source paths. Code references retain their relative paths.
References in preserved handwritten text must be revised manually before syncing.

Generated content goes inside the following markers. Handwritten content outside
the markers is preserved, but any detectable sensitive values in existing
handwritten content are also masked. If a document has no markers, its existing
content is preserved as handwritten text and a generated section is appended.

```markdown
<!-- speckit-memory:start -->
Generated documentation and a list of supporting source file references
<!-- speckit-memory:end -->
```

## Adding optional documents through plugins

Other extensions can own document generation by including `memory-plugin.json`
and a Python generator in their root directory. The core calls the plugin with
sanitized evidence, validates its returned Markdown, and saves it through the
common writer. No changes to the core extension are needed.

```text
.specify/extensions/stride/
├── extension.yml
├── memory-plugin.json
├── instructions/stride.md
└── scripts/generate.py
```

```json
{
  "schema_version": "2.0",
  "id": "stride",
  "documents": [
    {
      "target": "threat-modeling-stride.md",
      "generator": {"path": "scripts/generate.py"},
      "instructions": "instructions/stride.md",
      "sources": ["**/*"]
    }
  ]
}
```

For project-local registrations, place manifests in
`.specify/memory-plugins/*.json`. Generator, dependency and instruction file paths
are relative to the directory containing each JSON manifest. API 2.0 requires a
generator; instructions are optional. Existing API 1.0 plugins continue to use
agent generation from their required instruction files.

Each generator reads one UTF-8 JSON request from stdin and writes one JSON
response containing `schema_version`, `target` and Markdown `content` to stdout.
The request includes only the document's eligible, masked sources, previous
content and guidance. Add imported local modules and templates to the generator's
`dependencies` array so changes invalidate existing runs. The
[Plugin API](docs/plugin-api.md) describes the full protocol.

The [working STRIDE extension example](examples/stride-extension/) calls
`speckit.memory.sync` from an `after_plan` hook to update the entire memory bank,
including the STRIDE document. Its plugin-owned implementation extracts Python
call sites as review points and produces a STRIDE table with explicit unknowns;
it does not infer vulnerabilities or effective mitigations from call names alone.

```bash
specify extension add /path/to/speckit-memory/examples/stride-extension --dev
python3 .specify/extensions/memory/scripts/speckit_memory.py plugins
```

See the [Plugin API](docs/plugin-api.md) for interfaces, hook configuration, and
compatibility rules, and the [JSON Schema](schemas/memory-plugin.schema.json) for
the machine-readable definition.

## Handling sensitive information

Synchronization collects local material, runs plugin generators, drafts the
remaining documents with the agent, and validates everything before saving. The
agent and generators are instructed to use only masked material from collection.

- Excludes `.env` files, authentication files, private keys, logs, hidden
  directories, build output, and similar sources. In Git repositories, uses
  `git ls-files` and also excludes untracked files covered by Git ignore rules.
- Masks known key formats, authentication values, assignment lines containing
  account details and similar information, email addresses, common phone number
  formats, URLs, some domains, IP addresses, local absolute paths, and the current
  user's username and hostname, among other values.
- For source paths under `specs/`, checks each directory and filename separately
  for long opaque tokens. This keeps numbered feature paths eligible even when
  their combined length exceeds the token threshold. Known patterns and custom
  redactions still apply to the full path. File contents use the usual filters.
- Rechecks generated content and final documents. Nothing is saved if validation
  fails, targets are missing, evidence IDs are fabricated, or sources have changed.
- Discovers plugins without executing them. The explicit `generate` stage runs
  API 2.0 implementations as child processes with filtered input; all returned
  drafts pass the same privacy, path and evidence checks.

API 2.0 generator code must be trusted. Child processes run with the user's OS
permissions; they are not sandboxed against filesystem or network access. They
must not read raw project files, bypass filtering or write memory directly. The
core uses an empty temporary working directory, forwards only a standard `PATH`,
and does not relay plugin stderr or invalid responses to the user.

Regular expressions cannot reliably identify every person's name in arbitrary
prose or every custom identifier. Use additional exclusions and exact-match
masking for project-specific information, and review drafts as well. The filters
are conservative and may also mask ordinary URLs or long identifiers.

Shared settings can be placed in `.specify/memory-sync.toml`:

```toml
exclude = ["fixtures/**", "deploy/**", "*.tfvars", "**/*.tfvars"]
```

Store sensitive literal values only in `.specify/memory-sync/local.toml`. The
first `prepare` run creates a `.gitignore` that excludes this directory from Git.
If you create the directory manually beforehand, configure Git to ignore it too.

```toml
redact_literals = ["name to redact", "unique account identifier", "environment-specific endpoint"]
```

Arrays from shared and local settings are combined. The collector does not
enumerate all environment variables, read Git remotes or user configuration, or
send data over the network. Plugin implementations must follow the same input
contract. If you use a cloud-based agent, that agent receives the masked material.

## CLI and operational limits

The CLI collects material, invokes plugin-owned generation, validates drafts and
writes files. The coding agent handles the required documents, generic documents
and API 1.0 plugins. API 2.0 plugins implement their own generation logic.

```bash
python3 .specify/extensions/memory/scripts/speckit_memory.py read
# Read selected optional documents (also includes the two required documents)
python3 .specify/extensions/memory/scripts/speckit_memory.py read --document threat-modeling-stride.md
python3 .specify/extensions/memory/scripts/speckit_memory.py prepare
python3 .specify/extensions/memory/scripts/speckit_memory.py generate --run RUN_ID
# Read context and create only the returned agent_documents under drafts/
python3 .specify/extensions/memory/scripts/speckit_memory.py commit --run RUN_ID --check
python3 .specify/extensions/memory/scripts/speckit_memory.py commit --run RUN_ID
```

Place `--root` before the subcommand. `--check` does not update memory. Run state
is stored in `.specify/memory-sync/`, and successful runs are removed. After
reviewing a failed or interrupted run, you can delete its `runs/RUN_ID/`
directory. A lock prevents concurrent synchronization. If a process exits
abnormally and leaves a lock behind, confirm that no synchronization is running
before deleting `.specify/memory-sync/lock`.

Only UTF-8 text is supported. Limits are 256 KB per file, 8 MB of collected
sources in total, and 32 MB for context. The CLI reports the number of large and
non-text files excluded; exceeding the total limit produces an error asking you
to narrow the scope. Without Git, collection falls back to ordinary directory
traversal: `.gitignore` rules are not applied, but built-in exclusions and
`exclude` settings still apply. Symbolic links are rejected for both input and
output.

Plugin generation has a 60-second timeout per document. Returned Markdown is
limited to 256 KB and the JSON response to about 1.54 MB. Generator scripts and
declared dependency files also have the 256 KB per-file limit. Generator failures
stop the workflow without falling back to agent generation. Changes to declared
implementations invalidate prepared runs just like changes to source evidence.

The `read` command allows up to 256 KB per document and 8 MB in total. Select
fewer documents if these limits are exceeded. It creates no temporary state and
asks you to retry if synchronization is in progress or documents change while
being read.

All documents are validated before they are saved using atomic replacement of
individual files. Ordinary write errors trigger restoration of files already
changed. Atomicity across multiple files in the event of forced process
termination, and complete isolation from concurrent edits by external processes,
are not provided.

## Development and validation

```bash
python3 -m unittest discover -s tests -v
```

The tests run with the Python standard library only. If Spec Kit is on `PATH`,
they also verify actual local installation for Codex, Claude, and Gemini;
registration of both commands and hooks; STRIDE discovery and plugin generation;
and CLI saving and reading without a `specs/` directory. Actual agent reasoning
and automatic hook execution are outside the scope of these tests.

Design reference: [Spec Kit Extension API](https://github.github.com/spec-kit/extensions/api.html).
The current state, derived from code rather than documentation, is summarized in
the [memory spec](.specify/memory/spec.md) and
[memory plan](.specify/memory/plan.md).

## Releases

Maintainers can use the [`$bump-version` skill](.agents/skills/bump-version/SKILL.md)
to prepare a release. For example, `$bump-version prepare 2.0.4` updates the
extension manifest, Python package metadata, runtime version and [changelog](CHANGELOG.md)
on the `bump-2.0.4` branch. Run `python3 .agents/skills/bump-version/scripts/release.py check`
to verify that the versions match.

Local preparation needs no credentials. For remote writes, follow the
[release instructions](.agents/skills/bump-version/SKILL.md#release-credentials)
and supply `SPECKIT_MEMORY_RELEASE_TOKEN` only to the process making the request.

## License

This project is licensed under the Apache License, Version 2.0.
See [LICENSE](LICENSE) for the full license text.
