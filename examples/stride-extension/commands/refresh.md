---
description: Refresh memory including the registered STRIDE document
---

Invoke `speckit.memory.sync` in this agent session and wait for successful completion.
Use the installed memory extension's complete `commands/sync.md` workflow if the
session cannot invoke commands by name. If memory is not installed, report that
`specify extension add /path/to/speckit-memory --dev` is required and stop.
Do not write memory directly or modify constitution.md. Do not invoke
`speckit.stride.refresh` or `after_plan` hooks again from the sync workflow.
