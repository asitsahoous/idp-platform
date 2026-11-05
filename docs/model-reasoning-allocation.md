# Model and Reasoning Allocation

This repository follows the user-supplied model-allocation policy for future implementation work.

| Work type | Model and reasoning | Examples |
|---|---|---|
| Core graph architecture, state mechanics, deterministic routing, HITL, checkpoints, resume, persistence safety | GPT-6.1 Sol with very high effort | `StateGraph` topology, reducers, interrupt/resume semantics, `PostgresSaver`, leases and fencing |
| Platform execution and integration code | GPT-6.1 Terra with high effort | graph node functions, model/parser gateways, API and infrastructure glue, strict tool schemas, context assembly |
| Repetitive bounded leaf work | GPT-6 Luna with low effort | fixture seeds, static manifests, boilerplate, small documentation/comment edits |

The allocation follows the risk of the change. A task that looks mechanical but alters graph state, routing, durable execution, permissions, or promotion safety is treated as core architecture and receives the highest allocation. The main agent records material decisions in `BUILD_LOG.md` regardless of allocation.
