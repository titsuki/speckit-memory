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
