# New in 2.0.5:

+ Improvements:
    + None.
+ Removals:
    + None.
+ Additions:
    + None.
+ Fixes:
    + Fix a bug that excluded numbered feature files under `specs/` when the full path looked like a long token. Token detection now checks each directory and filename separately. Known patterns and custom redactions still apply to the full path, and file contents use the same filters as before. [02f75d3]

https://github.com/titsuki/speckit-memory/tree/2.0.5

# New in 2.0.4:

+ Improvements:
    + None.
+ Removals:
    + None.
+ Additions:
    + Add the `$bump-version` skill for maintainers to update and verify the extension, Python package, and runtime versions together with the changelog. The skill is excluded from extension installations. [cbd59bc]
+ Fixes:
    + None.

https://github.com/titsuki/speckit-memory/tree/2.0.4

# New in 2.0.3:

This release is identical to 2.0.2 in functionality and behavior. It only corrects
the outdated 0.3.0 version in the extension manifest, Python package metadata, and
runtime version to 2.0.3, including the version displayed by Spec Kit.

https://github.com/titsuki/speckit-memory/tree/2.0.3

# New in 2.0.2:

+ Improvements:
    + Automatically load memory before planning and implementation by registering `speckit.memory.read` with the `before_plan` and `before_implement` hooks. Each hook can be disabled in the target project's `.specify/extensions.yml`; manual reading remains available. [4a0bc76]
    + Update the README, Plugin API documentation, and memory documents to describe automatic reading and hook configuration. [4a0bc76]
+ Removals:
    + None.
+ Additions:
    + Verify enabled, mandatory read hook registration in installation tests for Codex, Claude, and Gemini, and in the upgrade test. [4a0bc76]
+ Fixes:
    + Remove misleading migration notes about commands and aliases that were never included in a release. [4340514]

https://github.com/titsuki/speckit-memory/tree/2.0.2

# New in 2.0.1:

+ Improvements:
    + Keep memory understandable without the specs directory by summarizing supplementary intent and its implementation status, citing spec evidence by ID only, and omitting spec source paths from evidence references. [4715bab]
+ Removals:
    + None.
+ Additions:
    + None.
+ Fixes:
    + Reject specs file paths and links in drafts and final documents, including preserved handwritten text, before saving memory. Handwritten references must be revised manually. [4715bab]
    + Update the STRIDE generator example and Plugin API documentation to cite spec evidence without source paths. [4715bab]

https://github.com/titsuki/speckit-memory/tree/2.0.1

# New in 2.0.0:

+ Improvements:
    + [NON-BREAKING API CHANGE] Delegate API 2.0 document generation to plugins. [482aa39]
    + Translate the Plugin API documentation to English. [43bb42a]
+ Removals:
    + None.
+ Additions:
    + Add API 2.0 Python generators with a JSON input/output protocol and the `generate --run` command. [482aa39]
    + Add generator timeouts, response validation, and change detection for implementations and declared dependencies. [482aa39]
    + Add a plugin-owned STRIDE generator and subprocess and installation integration tests. [482aa39]
    + License the project under Apache License 2.0 and include the license in Python distributions and the standalone STRIDE example. [6bcf730]
+ Fixes:
    + None.

Version 2.0.0 is backward compatible with 1.0.0 for document plugins. Existing API
1.0 manifests and instruction files continue to work unchanged with agent-based
generation. Plugin-owned generation is opt-in through `schema_version` set to
`"2.0"`.

https://github.com/titsuki/speckit-memory/tree/2.0.0

# New in 1.0.0:

+ Improvements:
    + Translate the README to English. [f4ebb56]
+ Removals:
    + None.
+ Additions:
    + Introduce API 1.0 declarative document plugins with automatic manifest discovery, instruction files, source selection, and a JSON Schema. [f5ae3bd]
    + Add memory synchronization and reading commands, Spec Kit hooks, and a STRIDE extension example. [f5ae3bd]
    + Add privacy-filtered evidence collection, citation validation, stale-draft detection, and managed-region storage with rollback. [f5ae3bd]
    + Add unit tests, local installation integration tests, and CI for Python 3.11, 3.12, and 3.14. [f5ae3bd]
+ Fixes:
    + None.

https://github.com/titsuki/speckit-memory/tree/1.0.0
