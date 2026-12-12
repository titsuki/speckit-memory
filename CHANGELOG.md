# New in 2.0.0:

+ Improvements:
    + Preserve API 1.0 compatibility while routing API 2.0 document generation to plugin-owned implementations. [482aa39]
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
