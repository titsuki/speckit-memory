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
Gemini, have been tested. The former `/speckit-memory` command has been removed.
To update an existing installation, use the same repository path:
`specify extension add /path/to/speckit-memory --dev --force`.

A synchronization hook is also registered for `after_implement`. To disable
automatic execution, set that hook's `enabled` field to `false` in the target
project's `.specify/extensions.yml`. Neither registration nor synchronization
modifies `constitution.md`.

## Reading knowledge during development

Run `/speckit-memory-read` at the start of a development session or before design
and implementation work.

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
`plan.md` are always included. No automatic pre-task hook is registered; other
extensions can call `speckit.memory.read` from `before_plan` or
`before_implement`.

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

Other extensions can integrate by including `memory-plugin.json` and a document
instruction file in their own root directory. No document registration or changes
to the core extension are needed.

```text
.specify/extensions/stride/
├── extension.yml
├── memory-plugin.json
└── instructions/stride.md
```

```json
{
  "schema_version": "1.0",
  "id": "stride",
  "documents": [
    {
      "target": "threat-modeling-stride.md",
      "instructions": "instructions/stride.md",
      "sources": ["**/*"]
    }
  ]
}
```

For project-local registrations, place manifests in
`.specify/memory-plugins/*.json`. Instruction file paths are relative to the
directory containing each JSON manifest.

The [working STRIDE extension example](examples/stride-extension/) calls
`speckit.memory.sync` from an `after_plan` hook to update the entire memory bank,
including the STRIDE document.

```bash
specify extension add /path/to/speckit-memory/examples/stride-extension --dev
python3 .specify/extensions/memory/scripts/speckit_memory.py plugins
```

See the [Plugin API](docs/plugin-api.md) for interfaces, hook configuration, and
compatibility rules, and the [JSON Schema](schemas/memory-plugin.schema.json) for
the machine-readable definition.

## Handling sensitive information

Synchronization has three stages: local collection, agent drafting, and
validation before saving. The agent is instructed to read only the masked
material produced by collection.

- Excludes `.env` files, authentication files, private keys, logs, hidden
  directories, build output, and similar sources. In Git repositories, uses
  `git ls-files` and also excludes untracked files covered by Git ignore rules.
- Masks known key formats, authentication values, assignment lines containing
  account details and similar information, email addresses, common phone number
  formats, URLs, some domains, IP addresses, local absolute paths, and the current
  user's username and hostname, among other values.
- Rechecks generated content and final documents. Nothing is saved if validation
  fails, targets are missing, evidence IDs are fabricated, or sources have changed.
- Reads plugins as declarative data without importing Python code or running
  external commands. Plugins cannot disable collection, exclusions, or validation.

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
send data over the network. If you use a cloud-based agent, that agent receives
the masked material.

## CLI and operational limits

The CLI collects material, validates it, and writes files. The coding agent
handles summarization and design reasoning according to the slash command
instructions; the CLI does not infer or generate documentation on its own.

```bash
python3 .specify/extensions/memory/scripts/speckit_memory.py read
# Read selected optional documents (also includes the two required documents)
python3 .specify/extensions/memory/scripts/speckit_memory.py read --document threat-modeling-stride.md
python3 .specify/extensions/memory/scripts/speckit_memory.py prepare
# Read the returned context and create drafts for every target under drafts/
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
registration of both commands and hooks; STRIDE discovery; and CLI saving and
reading without a `specs/` directory. Actual agent reasoning and automatic hook
execution are outside the scope of these tests.

Design reference: [Spec Kit Extension API](https://github.github.com/spec-kit/extensions/api.html).
The current state, derived from code rather than documentation, is summarized in
the [memory spec](.specify/memory/spec.md) and
[memory plan](.specify/memory/plan.md).
